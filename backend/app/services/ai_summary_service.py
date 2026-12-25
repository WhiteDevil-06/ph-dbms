"""Cloud LLM (Google Gemini) operational analytics summarization service.

Collects live aggregated operational metrics from MySQL and MongoDB and generates
a balanced executive summary covering both operational strengths and concerns.
"""

from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
import httpx
from pymongo.database import Database
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.enums import ResolutionStatus
from backend.app.schemas.operational import AnalyticsAISummaryResponse
from backend.app.services import operational_service

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
_PLACEHOLDER_KEYS = {
    "",
    "your_google_ai_studio_api_key_here",
    "change_me",
    "placeholder",
}

_RESPONSE_SCHEMA: Dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "headline": {"type": "STRING"},
        "overview": {"type": "STRING"},
        "positives": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
        "concerns": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
        "recommendations": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
        },
    },
    "required": ["headline", "overview", "positives", "concerns", "recommendations"],
}


def _clean_string_list(values: Any, *, max_items: int = 5) -> List[str]:
    if not isinstance(values, list):
        return []
    cleaned = [str(item).strip() for item in values if str(item).strip()]
    return cleaned[:max_items]


def _extract_json_payload(raw_text: str) -> Dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def _build_metrics_payload(
    db: Session,
    *,
    mongo_db: Optional[Database] = None,
) -> Dict[str, Any]:
    overview = operational_service.get_analytics_overview(db, mongo_db=mongo_db)
    produce_classes = operational_service.get_produce_classes_analytics(
        mongo_db=mongo_db
    )
    outcomes = operational_service.get_operation_outcomes_analytics(db)
    open_events, open_events_total = operational_service.get_system_events(
        db,
        resolution_status=ResolutionStatus.OPEN,
        limit=5,
        offset=0,
    )

    total_detections = produce_classes.total_detections
    produce_breakdown = []
    for item in produce_classes.items:
        share_pct = (
            round((item.count / total_detections) * 100.0, 1)
            if total_detections > 0
            else 0.0
        )
        produce_breakdown.append(
            {
                "class_label": item.class_label,
                "count": item.count,
                "share_pct": share_pct,
                "avg_confidence": item.avg_confidence,
            }
        )

    return {
        "provenance": overview.provenance,
        "overview": {
            "total_sessions": overview.total_sessions,
            "active_sessions": overview.active_sessions,
            "total_tasks": overview.total_tasks,
            "active_tasks": overview.active_tasks,
            "completed_tasks": overview.completed_tasks,
            "failed_tasks": overview.failed_tasks,
            "total_operations": overview.total_operations,
            "completed_operations": overview.completed_operations,
            "overall_success_rate_pct": overview.overall_success_rate,
            "avg_operation_duration_seconds": overview.avg_operation_duration_seconds,
            "total_detections": overview.total_detections,
            "avg_detection_confidence": overview.avg_detection_confidence,
            "open_system_events": overview.open_system_events,
            "total_system_events": overview.total_system_events,
        },
        "produce_quality_distribution": produce_breakdown,
        "operation_status_mix": [item.model_dump() for item in outcomes.by_status],
        "operation_type_performance": [item.model_dump() for item in outcomes.by_type],
        "batch_success_trends_recent": [
            item.model_dump() for item in outcomes.batch_trends[-12:]
        ],
        "total_batch_count": len(outcomes.batch_trends),
        "sample_open_system_events": {
            "total_open": open_events_total,
            "recent_items": [
                {
                    "event_type": ev.event_type.value,
                    "device_id": ev.device_id,
                    "description": ev.description,
                }
                for ev in open_events
            ],
        },
    }


def _build_prompt(metrics_payload: Dict[str, Any]) -> str:
    metrics_json = json.dumps(metrics_payload, indent=2, default=str)
    return (
        "You are an operational analytics assistant for a Post-Harvest Agricultural Material Handling DBMS.\n"
        "Analyze ONLY the aggregated JSON metrics below (from a SIMULATED post-harvest robotics dataset).\n"
        "Rules:\n"
        "- Never invent or hallucinate numbers, devices, or events not present in the JSON.\n"
        "- Clearly reference exact figures (counts, percentages, cycle times) from the JSON.\n"
        "- Provide a balanced operational assessment covering BOTH what is performing well and what needs attention.\n"
        "- Mention produce quality mix (including grade A/B vs blemished/reject shares), operation success/failure/timeout rates, "
        "slowest/fastest cycle times, batch success trends, and open system events where relevant.\n"
        "- Keep language crisp, clear, and useful for packhouse operators and engineers.\n\n"
        "Return JSON with:\n"
        "- headline: 1 concise sentence capturing overall operational health.\n"
        "- overview: 2-3 sentences summarizing simulated operational throughput, quality, and reliability.\n"
        "- positives: 3-4 concise bullet points on what is going well.\n"
        "- concerns: 3-4 concise bullet points on operational issues, bottlenecks, reject/defect volume, failures/timeouts, or open alerts.\n"
        "- recommendations: 2-3 actionable next steps for operators/engineers.\n\n"
        f"AGGREGATED METRICS JSON:\n{metrics_json}"
    )


def generate_analytics_ai_summary(
    db: Session,
    *,
    mongo_db: Optional[Database] = None,
) -> AnalyticsAISummaryResponse:
    """
    Generate a structured operational analytics summary using the Google Gemini API.
    """
    metrics_payload = _build_metrics_payload(db, mongo_db=mongo_db)
    ov = metrics_payload["overview"]

    if (
        ov["total_sessions"] == 0
        and ov["total_operations"] == 0
        and ov["total_detections"] == 0
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No simulated operational data available to summarize yet. Generate a simulation dataset first.",
        )

    api_key = settings.GEMINI_API_KEY.strip()
    if api_key.lower() in _PLACEHOLDER_KEYS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Gemini AI summary is not configured yet. "
                "Add GEMINI_API_KEY to your .env file and restart the backend."
            ),
        )

    model_name = settings.GEMINI_MODEL.strip() or "gemini-3.1-flash-lite"
    endpoint = f"{GEMINI_API_BASE}/{model_name}:generateContent"
    prompt = _build_prompt(metrics_payload)

    request_body = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 1024,
            "responseMimeType": "application/json",
            "responseSchema": _RESPONSE_SCHEMA,
        },
    }

    try:
        response = httpx.post(
            endpoint,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            json=request_body,
            timeout=settings.GEMINI_TIMEOUT_SECONDS,
        )
    except httpx.TimeoutException:
        logger.warning(
            "Gemini API request timed out after %.1fs", settings.GEMINI_TIMEOUT_SECONDS
        )
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="AI summary request timed out while contacting Gemini. Please try again.",
        )
    except httpx.HTTPError as exc:
        logger.warning("Gemini API transport error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not reach the Gemini API. Check network connectivity and try again.",
        )

    if response.status_code in (401, 403):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini API rejected the configured API key. Verify GEMINI_API_KEY in your .env file.",
        )
    if response.status_code == 429:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Gemini API rate limit reached. Wait a moment and try again.",
        )
    if response.status_code >= 400:
        logger.warning("Gemini API returned HTTP %s", response.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini API returned an error while generating the summary. Please try again.",
        )

    try:
        body = response.json()
        candidates = body.get("candidates") or []
        parts = candidates[0]["content"]["parts"]
        raw_text = "".join(str(part.get("text", "")) for part in parts)
        parsed = _extract_json_payload(raw_text)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.warning(
            "Failed to parse Gemini summary response: %s", type(exc).__name__
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Received an unexpected response format from Gemini. Please try again.",
        )

    headline = str(parsed.get("headline", "")).strip()
    overview_text = str(parsed.get("overview", "")).strip()
    positives = _clean_string_list(parsed.get("positives"))
    concerns = _clean_string_list(parsed.get("concerns"))
    recommendations = _clean_string_list(parsed.get("recommendations"))

    if not headline or not overview_text:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini returned an incomplete summary. Please try again.",
        )

    return AnalyticsAISummaryResponse(
        headline=headline,
        overview=overview_text,
        positives=positives,
        concerns=concerns,
        recommendations=recommendations,
        provider="Google Gemini",
        model_name=model_name,
        generated_at=datetime.now(timezone.utc),
        data_snapshot={
            "sessions": ov["total_sessions"],
            "operations": ov["total_operations"],
            "detections": ov["total_detections"],
            "open_events": ov["open_system_events"],
            "success_rate": ov["overall_success_rate_pct"],
        },
        provenance=metrics_payload["provenance"],
    )
