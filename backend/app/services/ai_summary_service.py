"""Cloud LLM (Google Gemini) operational analytics summarization service.

Collects aggregated simulated metrics from MySQL and MongoDB and generates
a balanced executive summary covering both operational strengths and concerns.
"""

from datetime import datetime, timezone
import json
import logging
from typing import Any, Dict, Optional
from fastapi import HTTPException, status
import httpx
from pymongo.database import Database
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.schemas.operational import AnalyticsAISummaryResponse, GeminiSummary
from backend.app.services import operational_service
from simulator.scenarios.profiles import OPERATION_TYPES, PRODUCE_CLASSES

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


def _parse_summary(body: Any) -> GeminiSummary:
    candidate = body["candidates"][0]
    if candidate.get("finishReason", "STOP") != "STOP":
        raise ValueError("Incomplete Gemini response")
    parts = candidate["content"]["parts"]
    raw_text = "".join(part["text"] for part in parts if not part.get("thought"))
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return GeminiSummary.model_validate_json(text)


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
    total_detections = produce_classes.total_detections
    produce_breakdown = []
    # Only catalog labels can cross the provider boundary. Unknown labels
    # still contribute to the overall totals, never to named categories.
    for item in produce_classes.items:
        if item.class_label not in PRODUCE_CLASSES:
            continue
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
        "operation_type_performance": [
            item.model_dump(
                include={
                    "operation_type",
                    "success",
                    "failure",
                    "timeout",
                    "in_progress",
                    "avg_duration_seconds",
                }
            )
            for item in outcomes.by_type
            if item.operation_type in OPERATION_TYPES
        ],
        "batch_success_trends_recent": [
            item.model_dump(include={"total_operations", "success_rate"})
            for item in outcomes.batch_trends[-12:]
        ],
        "total_batch_count": len(outcomes.batch_trends),
    }


def _build_prompt(metrics_payload: Dict[str, Any]) -> str:
    return (
        "Summarize these SIMULATED post-harvest metrics for packhouse operators.\n"
        "Use only supplied figures. Never imply real hardware observations.\n"
        "Cover produce quality, failure and timeout rates, average cycle times, "
        "and unresolved events (open or acknowledged) when supported. "
        "Named categories may be partial. Recent batches run oldest to newest.\n"
        "Give a one-sentence headline and a two- or three-sentence overview. "
        "Provide one to four concise points each for positives, concerns, and "
        "recommendations. State limitations when evidence is insufficient.\n"
        "AGGREGATED METRICS JSON:\n" + json.dumps(metrics_payload, allow_nan=False)
    )


def generate_analytics_ai_summary(
    db: Session,
    *,
    mongo_db: Optional[Database] = None,
) -> AnalyticsAISummaryResponse:
    """
    Generate a structured operational analytics summary using the Google Gemini API.
    """
    if not settings.GEMINI_CLOUD_APPROVED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini summaries require project-lead approval on this server.",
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

    metrics_payload = _build_metrics_payload(db, mongo_db=mongo_db)
    ov = metrics_payload["overview"]

    if (
        ov["total_sessions"] == 0
        and ov["total_operations"] == 0
        and ov["total_detections"] == 0
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Generate a simulated dataset before requesting a summary.",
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
            detail="Gemini timed out. Please try again.",
        )
    except httpx.HTTPError as exc:
        logger.warning("Gemini API transport error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not reach Gemini. Check connectivity and retry.",
        )

    if response.status_code in (401, 403):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini rejected the configured API key.",
        )
    if response.status_code == 429:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Gemini API rate limit reached. Wait a moment and try again.",
        )
    if response.status_code != 200:
        logger.warning("Gemini API returned HTTP %s", response.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini could not generate the summary. Please retry.",
        )

    try:
        narrative = _parse_summary(response.json())
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        logger.warning("Invalid Gemini summary response (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Gemini returned an invalid summary. Please try again.",
        ) from exc

    return AnalyticsAISummaryResponse(
        **narrative.model_dump(),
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
