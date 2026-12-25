"""Tests for operational read, update, registry, analytics, and AI model alignment."""

from typing import Any, Dict, List
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.operational import get_optional_mongo_db
from backend.app.core.config import settings
from backend.app.core.security import login_rate_limiter
from backend.app.database.base import Base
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
from backend.app.services.auth_service import ensure_auth_tables_and_seed_users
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
                    if val is None or cond["$regex"].lower() not in str(val).lower():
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
        group_stage = pipeline[0]["$group"]
        group_key = group_stage["_id"]
        if group_key is None:
            if not self._docs:
                return []
            avg_conf = sum(float(d["confidence_score"]) for d in self._docs) / len(
                self._docs
            )
            return [{"_id": None, "count": len(self._docs), "avg_conf": avg_conf}]

        field_name = group_key.lstrip("$")
        buckets: Dict[Any, List[float]] = {}
        for doc in self._docs:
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
        self._collections = {"detections": FakeCollection(detections)}

    def __getitem__(self, name: str) -> FakeCollection:
        return self._collections[name]


@pytest.fixture()
def operational_client():
    """
    TestClient seeded with deterministic simulation records in SQLite + fake MongoDB.
    """
    login_rate_limiter.reset_all()
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine
    )

    dataset = SimulationGenerator(seed=42, scale="small").generate()
    seed_db = TestingSessionLocal()
    ensure_auth_tables_and_seed_users(db_session=seed_db)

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
    seed_db.close()

    fake_mongo = FakeMongoDatabase(dataset.detections)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_optional_mongo_db] = lambda: fake_mongo

    try:
        with TestClient(app) as client:
            yield client, dataset
    finally:
        app.dependency_overrides.clear()
        login_rate_limiter.reset_all()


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


def test_analytics_ai_summary_auth_config_and_gemini_response(
    operational_client, monkeypatch
):
    client, dataset = operational_client

    # Unauthenticated request rejected
    assert client.post("/api/v1/analytics/ai-summary").status_code == 401

    # Authenticate as OPERATOR to verify both OPERATOR and ADMIN can trigger AI
    # summaries
    op_login = client.post(
        "/api/v1/auth/login",
        json={"username": "operator", "password": settings.DEFAULT_OPERATOR_PASSWORD},
    )
    assert op_login.status_code == 200
    op_headers = {"Authorization": f"Bearer {op_login.json()['access_token']}"}

    # Missing GEMINI_API_KEY returns 503 with clear guidance
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    missing_res = client.post("/api/v1/analytics/ai-summary", headers=op_headers)
    assert missing_res.status_code == 503
    assert "GEMINI_API_KEY" in missing_res.json()["detail"]

    # Mock a valid Gemini generateContent response
    captured: Dict[str, Any] = {}

    class FakeHttpResponse:
        def __init__(self, status_code: int, payload: Dict[str, Any]):
            self.status_code = status_code
            self._payload = payload

        def json(self) -> Dict[str, Any]:
            return self._payload

    def fake_post(
        url: str, headers: Dict[str, str], json: Dict[str, Any], timeout: float
    ):
        captured["url"] = url
        captured["headers"] = headers
        captured["body"] = json
        captured["timeout"] = timeout
        return FakeHttpResponse(
            200,
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": (
                                        '{"headline":"Strong throughput with minor defect pressure.",'
                                        '"overview":"Simulated operations ran smoothly overall with healthy completion rates.",'
                                        '"positives":["High overall operation success rate.","Consistent vision confidence across classes."],'
                                        '"concerns":["Blemished and reject produce shares need monitoring.","Open system events remain unresolved."],'
                                        '"recommendations":["Review open device alerts.","Audit slowest actuation stage."]}'
                                    )
                                }
                            ]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-fake-gemini-key")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.1-flash-lite")
    monkeypatch.setattr("backend.app.services.ai_summary_service.httpx.post", fake_post)

    ok_res = client.post("/api/v1/analytics/ai-summary", headers=op_headers)
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["provider"] == "Google Gemini"
    assert body["model_name"] == "gemini-3.1-flash-lite"
    assert body["provenance"] == "SIMULATED"
    assert len(body["positives"]) == 2
    assert len(body["concerns"]) == 2
    assert len(body["recommendations"]) == 2
    assert body["data_snapshot"]["sessions"] == len(dataset.sessions)
    assert body["data_snapshot"]["detections"] == len(dataset.detections)
    assert captured["headers"]["x-goog-api-key"] == "test-fake-gemini-key"
    assert "gemini-3.1-flash-lite:generateContent" in captured["url"]

    # Invalid API key from Gemini returns sanitized 502 without leaking key
    monkeypatch.setattr(
        "backend.app.services.ai_summary_service.httpx.post",
        lambda *_args, **_kwargs: FakeHttpResponse(
            403, {"error": {"message": "API key not valid"}}
        ),
    )
    bad_key_res = client.post("/api/v1/analytics/ai-summary", headers=op_headers)
    assert bad_key_res.status_code == 502
    assert "test-fake-gemini-key" not in bad_key_res.text
