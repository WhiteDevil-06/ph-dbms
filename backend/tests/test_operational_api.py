"""Tests for operational read, update, registry, analytics, and AI model alignment."""

from datetime import timedelta
import json
import re
from typing import Any, Dict, List
from unittest.mock import Mock
import httpx
from pymongo.errors import PyMongoError
import pytest
from fastapi.testclient import TestClient

from backend.app.api.operational import get_optional_mongo_db
from backend.app.core.config import settings
from backend.app.database.mysql import get_db
from backend.app.main import app
from backend.app.models import (
    AIModel,
    Decision,
    Device,
    Operation,
    Session as SessionModel,
    SystemEvent,
    Task,
)
from backend.app.services import ai_summary_service
from simulator.generators.data_generator import SimulationGenerator


class FakeCursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = list(docs)

    def sort(self, field: str, direction: int):
        reverse = direction < 0
        self._docs.sort(key=lambda d: d.get(field), reverse=reverse)
        return self

    def skip(self, count: int):
        self._docs = self._docs[count:]
        return self

    def limit(self, count: int):
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class FakeCollection:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = docs

    def _matches(self, doc: Dict[str, Any], query: Dict[str, Any]) -> bool:
        for key, cond in query.items():
            val = doc.get(key)
            if isinstance(cond, dict):
                if "$gte" in cond and (val is None or val < cond["$gte"]):
                    return False
                if "$regex" in cond:
                    if val is None or not re.search(cond["$regex"], str(val), re.I):
                        return False
            elif val != cond:
                return False
        return True

    def count_documents(self, query: Dict[str, Any]) -> int:
        return sum(1 for doc in self._docs if self._matches(doc, query))

    def find(
        self, query: Dict[str, Any], _projection: Dict[str, int] | None = None
    ) -> FakeCursor:
        return FakeCursor(
            [dict(doc) for doc in self._docs if self._matches(doc, query)]
        )

    def find_one(
        self, query: Dict[str, Any], _projection: Dict[str, int] | None = None
    ):
        for doc in self._docs:
            if self._matches(doc, query):
                return dict(doc)
        return None

    def aggregate(self, pipeline: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        docs = self._docs
        if "$match" in pipeline[0]:
            docs = [doc for doc in docs if self._matches(doc, pipeline[0]["$match"])]
            pipeline = pipeline[1:]
        group_stage = pipeline[0]["$group"]
        group_key = group_stage["_id"]
        if group_key is None:
            if not docs:
                return []
            avg_conf = sum(float(d["confidence_score"]) for d in docs) / len(docs)
            return [{"_id": None, "count": len(docs), "avg_conf": avg_conf}]

        field_name = group_key.lstrip("$")
        buckets: Dict[Any, List[float]] = {}
        for doc in docs:
            k = doc.get(field_name)
            buckets.setdefault(k, []).append(float(doc["confidence_score"]))
        rows = [
            {
                "_id": k,
                "count": len(vals),
                "avg_confidence": sum(vals) / len(vals),
            }
            for k, vals in buckets.items()
        ]
        rows.sort(key=lambda r: (-r["count"], str(r["_id"])))
        return rows


class FakeMongoDatabase:
    def __init__(self, detections: List[Dict[str, Any]]):
        self._collections = {
            "detections": FakeCollection(detections),
            "telemetry_logs": FakeCollection([]),
        }

    def __getitem__(self, name: str) -> FakeCollection:
        return self._collections[name]


@pytest.fixture()
def operational_client(api_db, monkeypatch):
    dataset = SimulationGenerator(seed=42, scale="small").generate()
    with api_db() as seed_db:
        for d in dataset.devices:
            seed_db.add(Device(**d))
        for m in dataset.models:
            seed_db.add(AIModel(**m))
        for s in dataset.sessions:
            seed_db.add(SessionModel(**s))
        for t in dataset.tasks:
            seed_db.add(Task(**t))
        for dec in dataset.decisions:
            seed_db.add(Decision(**dec))
        for op in dataset.operations:
            seed_db.add(Operation(**op))
        for ev in dataset.system_events:
            seed_db.add(SystemEvent(**ev))
        seed_db.commit()

    fake_mongo = FakeMongoDatabase(dataset.detections)

    monkeypatch.setitem(
        app.dependency_overrides, get_optional_mongo_db, lambda: fake_mongo
    )
    with TestClient(app) as client:
        yield client, dataset


def _auth_headers(client: TestClient) -> Dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": settings.DEFAULT_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_operational_endpoints_require_jwt(operational_client):
    client, _dataset = operational_client
    for path in [
        "/api/v1/sessions",
        "/api/v1/tasks",
        "/api/v1/detections",
        "/api/v1/operations",
        "/api/v1/decisions",
        "/api/v1/system-events",
        "/api/v1/devices",
        "/api/v1/models",
        "/api/v1/analytics/overview",
        "/api/v1/analytics/produce-classes",
        "/api/v1/analytics/operation-outcomes",
    ]:
        assert client.get(path).status_code == 401


def test_sessions_tasks_operations_decisions_and_details(operational_client):
    client, dataset = operational_client
    headers = _auth_headers(client)

    sess_res = client.get("/api/v1/sessions", headers=headers)
    assert sess_res.status_code == 200
    assert sess_res.headers["X-Total-Count"] == str(len(dataset.sessions))
    sessions = sess_res.json()
    assert len(sessions) == len(dataset.sessions)
    assert sessions[0]["provenance"] == "SIMULATED"

    sess_id = sessions[0]["session_id"]
    sess_detail = client.get(f"/api/v1/sessions/{sess_id}", headers=headers)
    assert sess_detail.status_code == 200
    assert sess_detail.json()["task_count"] == len(dataset.tasks)
    assert sess_detail.json()["detection_count"] == len(dataset.detections)

    tasks_res = client.get("/api/v1/tasks", headers=headers)
    assert tasks_res.status_code == 200
    assert len(tasks_res.json()) == len(dataset.tasks)

    task_id = tasks_res.json()[0]["task_id"]
    task_detail = client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert task_detail.status_code == 200
    assert task_detail.json()["decision"] is not None
    assert len(task_detail.json()["operations"]) > 0

    ops_res = client.get("/api/v1/operations", headers=headers)
    assert ops_res.status_code == 200
    assert len(ops_res.json()) == len(dataset.operations)

    dec_res = client.get("/api/v1/decisions", headers=headers)
    assert dec_res.status_code == 200
    assert len(dec_res.json()) == len(dataset.decisions)

    assert (
        client.get("/api/v1/sessions/nonexistent-id", headers=headers).status_code
        == 404
    )
    assert (
        client.get("/api/v1/tasks/nonexistent-id", headers=headers).status_code == 404
    )


def test_detections_ai_models_and_analytics_alignment(operational_client):
    client, dataset = operational_client
    headers = _auth_headers(client)

    models_res = client.get("/api/v1/models", headers=headers)
    assert models_res.status_code == 200
    models = {m["model_id"]: m for m in models_res.json()}
    assert "model-yolov8-grading-v1" in models
    assert "model-defect-detect-v2" in models
    yolo_classes = set(models["model-yolov8-grading-v1"]["configuration"]["classes"])

    det_res = client.get("/api/v1/detections?limit=200", headers=headers)
    assert det_res.status_code == 200
    detections = det_res.json()
    assert len(detections) == len(dataset.detections)

    # Every detection class_label must exist in YOLOv8 grading configuration
    for det in detections:
        assert det["class_label"] in yolo_classes
        assert 0.0 <= det["confidence_score"] <= 1.0

    # Verify detection detail endpoint
    first_det_id = detections[0]["detection_id"]
    one_det = client.get(f"/api/v1/detections/{first_det_id}", headers=headers)
    assert one_det.status_code == 200
    assert one_det.json()["detection_id"] == first_det_id

    # Verify analytics endpoints
    ov_res = client.get("/api/v1/analytics/overview", headers=headers)
    assert ov_res.status_code == 200
    ov = ov_res.json()
    assert ov["total_sessions"] == len(dataset.sessions)
    assert ov["total_tasks"] == len(dataset.tasks)
    assert ov["total_detections"] == len(dataset.detections)
    assert 0.0 <= ov["avg_detection_confidence"] <= 1.0

    classes_res = client.get("/api/v1/analytics/produce-classes", headers=headers)
    assert classes_res.status_code == 200
    assert classes_res.json()["total_detections"] == len(dataset.detections)

    outcomes_res = client.get("/api/v1/analytics/operation-outcomes", headers=headers)
    assert outcomes_res.status_code == 200
    assert len(outcomes_res.json()["by_type"]) > 0
    assert len(outcomes_res.json()["batch_trends"]) == len(dataset.sessions)


def test_system_events_patch_and_devices_registry(operational_client):
    client, dataset = operational_client
    headers = _auth_headers(client)

    devices_res = client.get("/api/v1/devices", headers=headers)
    assert devices_res.status_code == 200
    assert len(devices_res.json()) == len(dataset.devices)

    events_res = client.get("/api/v1/system-events", headers=headers)
    assert events_res.status_code == 200
    events = events_res.json()
    assert len(events) == len(dataset.system_events)

    target_id = events[0]["event_id"]
    patch_res = client.patch(
        f"/api/v1/system-events/{target_id}",
        json={"resolution_status": "RESOLVED"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["resolution_status"] == "RESOLVED"

    assert (
        client.patch(
            "/api/v1/system-events/nonexistent-evt",
            json={"resolution_status": "RESOLVED"},
            headers=headers,
        ).status_code
        == 404
    )


SUMMARY_URL = "/api/v1/analytics/ai-summary"
NARRATIVE = {
    "headline": "Simulated operations completed.",
    "overview": "Simulated throughput remained consistent.",
    "positives": ["High success rate.", "Stable confidence."],
    "concerns": ["Blemished produce.", "Unresolved events."],
    "recommendations": ["Review events.", "Review grading."],
}


def _reply(payload):
    parts = [{"text": json.dumps(payload)}]
    return {"candidates": [{"content": {"parts": parts}}]}


@pytest.fixture()
def gemini(monkeypatch):
    post = Mock(return_value=httpx.Response(200, json=_reply(NARRATIVE)))
    monkeypatch.setattr(ai_summary_service.httpx, "post", post)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "mock-only")
    monkeypatch.setattr(settings, "GEMINI_CLOUD_APPROVED", True)
    return post


def test_analytics_ai_summary_auth_config_and_gemini_response(
    operational_client, monkeypatch, gemini
):
    client, dataset = operational_client
    assert client.post(SUMMARY_URL).status_code == 401
    op_login = client.post(
        "/api/v1/auth/login",
        json={"username": "operator", "password": settings.DEFAULT_OPERATOR_PASSWORD},
    )
    assert op_login.status_code == 200
    headers = {"Authorization": f"Bearer {op_login.json()['access_token']}"}

    with monkeypatch.context() as config:
        config.setattr(settings, "GEMINI_CLOUD_APPROVED", False)
        assert client.post(SUMMARY_URL, headers=headers).status_code == 503
    with monkeypatch.context() as config:
        config.setattr(settings, "GEMINI_API_KEY", "")
        missing = client.post(SUMMARY_URL, headers=headers)
        assert missing.status_code == 503
        assert "GEMINI_API_KEY" in missing.json()["detail"]
    gemini.assert_not_called()

    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.1-flash-lite")
    response = client.post(SUMMARY_URL, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "Google Gemini"
    assert body["model_name"] == settings.GEMINI_MODEL
    assert body["provenance"] == "SIMULATED"
    assert all(body[key] == value for key, value in NARRATIVE.items())
    assert body["data_snapshot"]["sessions"] == len(dataset.sessions)
    assert body["data_snapshot"]["detections"] == len(dataset.detections)
    assert gemini.call_args.kwargs["headers"]["x-goog-api-key"] == "mock-only"
    assert "gemini-3.1-flash-lite:generateContent" in gemini.call_args.args[0]

    gemini.return_value = httpx.Response(403, text="mock-only")
    denied = client.post(SUMMARY_URL, headers=headers)
    assert denied.status_code == 502
    assert "mock-only" not in denied.text


def test_gemini_receives_only_simulated_aggregates(operational_client, gemini):
    client, dataset = operational_client
    headers = _auth_headers(client)
    dataset.detections.append(
        dict(dataset.detections[0], provenance="MANUAL_TEST", class_label="PRIVATE")
    )
    dataset.detections[0]["class_label"] = "UNKNOWN_LABEL"
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        for row in db.query(SystemEvent):
            row.resolution_status = "RESOLVED"
        for state in ("ACKNOWLEDGED", "OPEN", "RESOLVED"):
            db.add(
                SystemEvent(
                    **dict(
                        dataset.system_events[0],
                        event_id=state,
                        resolution_status=state,
                        description="Private event text",
                    )
                )
            )
        db.add(
            SystemEvent(
                **dict(
                    dataset.system_events[0],
                    event_id="manual",
                    resolution_status="OPEN",
                    provenance="MANUAL_TEST",
                )
            )
        )
        # Even a simulated child must not pull a manual parent into analytics.
        for idx in range(1, 22):
            session = dict(dataset.sessions[0], session_id=f"private-{idx}")
            shift = timedelta(days=idx)
            session["start_time"] += shift
            session["end_time"] += shift
            if idx == 21:
                session["provenance"] = "MANUAL_TEST"
            db.add(SessionModel(**session))
            task = dict(
                dataset.tasks[0],
                task_id=f"task-{idx}",
                session_id=session["session_id"],
            )
            db.add(Task(**task))
            db.add(
                Operation(
                    **dict(
                        dataset.operations[0],
                        operation_id=f"op-{idx}",
                        task_id=task["task_id"],
                        operation_type="PRIVATE_TYPE",
                        operation_status="FAILURE" if idx == 20 else "SUCCESS",
                    )
                )
            )
        db.add(
            Operation(
                **dict(
                    dataset.operations[0],
                    operation_id="manual",
                    provenance="MANUAL_TEST",
                )
            )
        )
        db.commit()
    finally:
        db_gen.close()

    result = client.post(SUMMARY_URL, headers=headers)
    assert result.status_code == 200
    snapshot = result.json()["data_snapshot"]
    assert snapshot["sessions"] == 21
    assert snapshot["open_events"] == 2
    assert snapshot["operations"] == len(dataset.operations) + 20
    assert snapshot["detections"] == len(dataset.detections) - 1
    prompt = gemini.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"]
    for private in (
        "PRIVATE",
        "UNKNOWN_LABEL",
        "Private event text",
        "private-",
        "session_id",
        "device_id",
        dataset.sessions[0]["session_id"],
        dataset.system_events[0]["device_id"],
    ):
        assert private not in prompt
    metrics = json.loads(prompt.split("AGGREGATED METRICS JSON:")[1])
    assert metrics["overview"]["open_system_events"] == 2
    assert metrics["total_batch_count"] == 21
    trends = metrics["batch_success_trends_recent"]
    assert len(trends) == 12
    assert trends[-1] == {"success_rate": 0, "total_operations": 1}


def test_mongo_outage_blocks_gemini(operational_client, gemini, monkeypatch):
    client, _ = operational_client
    headers = _auth_headers(client)
    failures = Mock(side_effect=PyMongoError("private error"))
    monkeypatch.setattr(FakeCollection, "aggregate", failures)
    for path in ("overview", "produce-classes"):
        assert (
            client.get(f"/api/v1/analytics/{path}", headers=headers).status_code == 503
        )
    response = client.post(SUMMARY_URL, headers=headers)
    assert response.status_code == 503
    assert "private error" not in response.text
    gemini.assert_not_called()


def test_gemini_errors_are_sanitized(operational_client, gemini):
    client, _ = operational_client
    headers = _auth_headers(client)
    for body in (
        [],
        {},
        {"candidates": [None]},
        _reply(None),
        _reply([]),
        _reply({"headline": "missing fields"}),
        _reply(dict(NARRATIVE, headline=None)),
        _reply(dict(NARRATIVE, overview="  ")),
        _reply(dict(NARRATIVE, positives=[None])),
        _reply(dict(NARRATIVE, concerns="private error")),
        _reply(dict(NARRATIVE, recommendations=[])),
        _reply(dict(NARRATIVE, provenance="MANUAL_TEST")),
    ):
        gemini.return_value = httpx.Response(200, json=body)
        response = client.post(SUMMARY_URL, headers=headers)
        assert response.status_code == 502
        assert "private error" not in response.text
    gemini.return_value = httpx.Response(429)
    assert client.post(SUMMARY_URL, headers=headers).status_code == 429
    gemini.side_effect = httpx.ReadTimeout("private error")
    assert client.post(SUMMARY_URL, headers=headers).status_code == 504


def test_demo_session_lifecycle(operational_client):
    client, dataset = operational_client
    headers = _auth_headers(client)
    path = "/api/v1/sessions"
    create = {"seed": 42, "notes": " Initial "}
    assert client.post(path, json=create).status_code == 401
    for invalid in ({"seed": True}, {"notes": " "}, {"provenance": "MANUAL_TEST"}):
        response = client.post(path, headers=headers, json=create | invalid)
        assert response.status_code == 422
    created = client.post(path, headers=headers, json=create)
    assert created.status_code == 201
    row = created.json()
    assert row["provenance"] == "SIMULATED"
    assert row["environment"] == dataset.sessions[0]["environment"]
    assert row["notes"] == "Initial"
    url = f"{path}/{row['session_id']}"
    assert client.get(url, headers=headers).json()["task_count"] == 0
    assert client.delete(url, headers=headers).status_code == 400
    updated = client.patch(url, headers=headers, json={"notes": "Checked"})
    assert updated.status_code == 200
    assert client.get(url, headers=headers).json()["notes"] == "Checked"
    assert (
        client.delete(url + "?confirm_delete=true", headers=headers).status_code == 204
    )
    assert client.get(url, headers=headers).status_code == 404
    protected = f"{path}/{dataset.sessions[0]['session_id']}"
    assert (
        client.delete(protected + "?confirm_delete=true", headers=headers).status_code
        == 409
    )


def test_demo_delete_fails_closed(operational_client, monkeypatch):
    client, dataset = operational_client
    headers = _auth_headers(client)
    path = "/api/v1/sessions"
    mongo = app.dependency_overrides[get_optional_mongo_db]()
    ids = []
    for kind in ("tasks", "decisions", "detections", "telemetry_logs", "offline"):
        created = client.post(path, headers=headers, json={"notes": kind})
        session_id = created.json()["session_id"]
        ids.append(session_id)
        url = f"{path}/{session_id}"
        if kind in ("tasks", "decisions"):
            db_gen = app.dependency_overrides[get_db]()
            db = next(db_gen)
            try:
                if kind == "tasks":
                    db.add(
                        Task(
                            **dict(
                                dataset.tasks[0],
                                session_id=session_id,
                                task_id="linked-task",
                            )
                        )
                    )
                else:
                    db.add(
                        Decision(
                            **dict(
                                dataset.decisions[0],
                                session_id=session_id,
                                task_id=None,
                                decision_id="linked-decision",
                            )
                        )
                    )
                db.commit()
            finally:
                db_gen.close()
        elif kind == "offline":
            monkeypatch.setitem(
                app.dependency_overrides, get_optional_mongo_db, lambda: None
            )
        else:
            mongo[kind]._docs.append(
                {"session_id": session_id, "provenance": "SIMULATED"}
            )
        result = client.delete(url + "?confirm_delete=true", headers=headers)
        assert result.status_code == (503 if kind == "offline" else 409)
        monkeypatch.setitem(
            app.dependency_overrides, get_optional_mongo_db, lambda: mongo
        )
        assert client.get(url, headers=headers).status_code == 200
    assert len(set(ids)) == len(ids)


def test_detection_filter_is_literal(operational_client):
    client, dataset = operational_client
    headers = _auth_headers(client)
    url = "/api/v1/detections"
    for value in (".*", ".*("):
        response = client.get(url, headers=headers, params={"session_id": value})
        assert response.status_code == 200
        assert response.json() == []
        assert response.headers["X-Total-Count"] == "0"
    prefix = dataset.detections[0]["session_id"][:15].upper()
    response = client.get(url, headers=headers, params={"session_id": prefix})
    assert response.status_code == 200
    assert response.json()
    assert all(prefix in item["session_id"].upper() for item in response.json())


def test_detection_outage_is_not_an_empty_result(operational_client, monkeypatch):
    client, dataset = operational_client
    headers = _auth_headers(client)

    def unavailable(*args, **kwargs):
        raise PyMongoError("internal error details")

    monkeypatch.setattr(FakeCollection, "count_documents", unavailable)
    monkeypatch.setattr(FakeCollection, "find_one", unavailable)
    for suffix in ("", "/" + dataset.detections[0]["detection_id"]):
        response = client.get("/api/v1/detections" + suffix, headers=headers)
        assert response.status_code == 503
        assert "internal error details" not in response.text
    session_id = dataset.sessions[0]["session_id"]
    response = client.get(f"/api/v1/sessions/{session_id}", headers=headers)
    assert response.status_code == 503
