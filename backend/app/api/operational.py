"""FastAPI router for operational read, update, registry, and analytics endpoints."""

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Response
from pymongo.database import Database
from sqlalchemy.orm import Session

from backend.app.core.security import (
    AuthenticatedPrincipal,
    get_current_user,
    require_roles,
)
from backend.app.database.mongodb import check_mongodb_connection, get_mongo_db
from backend.app.database.mysql import get_db
from backend.app.models.enums import (
    DeviceStatus,
    EventType,
    OperationStatus,
    ResolutionStatus,
    SessionStatus,
    TaskPriority,
    TaskStatus,
    UserRole,
)
from backend.app.schemas.operational import (
    AIModelItem,
    AnalyticsAISummaryResponse,
    AnalyticsOverview,
    CreateDemoSession,
    SessionNotes,
    DecisionItem,
    DetectionItem,
    DeviceItem,
    OperationItem,
    OperationOutcomesResponse,
    ProduceClassesResponse,
    SessionDetail,
    SessionSummary,
    SystemEventItem,
    SystemEventPatchRequest,
    TaskDetail,
    TaskSummary,
)
from backend.app.services import ai_summary_service, operational_service

router = APIRouter(prefix="/api/v1", tags=["Operational DBMS & Analytics"])


def get_optional_mongo_db() -> Optional[Database]:
    """Yield MongoDB database handle when reachable, or None when offline."""
    if not check_mongodb_connection():
        return None
    return get_mongo_db()


@router.post("/sessions", status_code=201, response_model=SessionSummary)
def create_demo_session(
    payload: CreateDemoSession,
    _admin: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    return operational_service.create_demo_session(db, payload.seed, payload.notes)


@router.patch("/sessions/{session_id}", response_model=SessionSummary)
def update_demo_session(
    session_id: str,
    payload: SessionNotes,
    _admin: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    return operational_service.update_demo_session(db, session_id, payload.notes)


@router.delete("/sessions/{session_id}", status_code=204)
def delete_demo_session(
    session_id: str,
    confirm_delete: bool = False,
    _admin: AuthenticatedPrincipal = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
    mongo_db: Optional[Database] = Depends(get_optional_mongo_db),
):
    operational_service.delete_demo_session(db, session_id, confirm_delete, mongo_db)
    return Response(status_code=204)


@router.get("/sessions", response_model=List[SessionSummary])
def list_sessions(
    response: Response,
    status: Optional[SessionStatus] = Query(default=None),
    environment: Optional[str] = Query(default=None, max_length=100),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = operational_service.get_sessions(
        db,
        status_filter=status,
        environment=environment,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session_detail(
    session_id: str,
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
    mongo_db: Optional[Database] = Depends(get_optional_mongo_db),
):
    return operational_service.get_session_detail(db, session_id, mongo_db=mongo_db)


@router.get("/tasks", response_model=List[TaskSummary])
def list_tasks(
    response: Response,
    session_id: Optional[str] = Query(default=None, max_length=36),
    task_status: Optional[TaskStatus] = Query(default=None),
    priority: Optional[TaskPriority] = Query(default=None),
    task_type: Optional[str] = Query(default=None, max_length=50),
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = operational_service.get_tasks(
        db,
        session_id=session_id,
        task_status=task_status,
        priority=priority,
        task_type=task_type,
        search=search,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def get_task_detail(
    task_id: str,
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return operational_service.get_task_detail(db, task_id)


@router.get("/detections", response_model=List[DetectionItem])
def list_detections(
    response: Response,
    session_id: Optional[str] = Query(default=None, max_length=36),
    class_label: Optional[str] = Query(default=None, max_length=80),
    min_confidence: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    model_id: Optional[str] = Query(default=None, max_length=36),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    mongo_db: Optional[Database] = Depends(get_optional_mongo_db),
):
    items, total = operational_service.get_detections(
        session_id=session_id,
        class_label=class_label,
        min_confidence=min_confidence,
        model_id=model_id,
        limit=limit,
        offset=offset,
        mongo_db=mongo_db,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/detections/{detection_id}", response_model=DetectionItem)
def get_detection_detail(
    detection_id: str,
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    mongo_db: Optional[Database] = Depends(get_optional_mongo_db),
):
    return operational_service.get_detection_detail(detection_id, mongo_db=mongo_db)


@router.get("/operations", response_model=List[OperationItem])
def list_operations(
    response: Response,
    task_id: Optional[str] = Query(default=None, max_length=36),
    device_id: Optional[str] = Query(default=None, max_length=36),
    operation_status: Optional[OperationStatus] = Query(default=None),
    operation_type: Optional[str] = Query(default=None, max_length=50),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = operational_service.get_operations(
        db,
        task_id=task_id,
        device_id=device_id,
        operation_status=operation_status,
        operation_type=operation_type,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/decisions", response_model=List[DecisionItem])
def list_decisions(
    response: Response,
    session_id: Optional[str] = Query(default=None, max_length=36),
    task_id: Optional[str] = Query(default=None, max_length=36),
    decision_type: Optional[str] = Query(default=None, max_length=50),
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = operational_service.get_decisions(
        db,
        session_id=session_id,
        task_id=task_id,
        decision_type=decision_type,
        search=search,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/system-events", response_model=List[SystemEventItem])
def list_system_events(
    response: Response,
    event_type: Optional[EventType] = Query(default=None),
    resolution_status: Optional[ResolutionStatus] = Query(default=None),
    device_id: Optional[str] = Query(default=None, max_length=36),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, total = operational_service.get_system_events(
        db,
        event_type=event_type,
        resolution_status=resolution_status,
        device_id=device_id,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.patch("/system-events/{event_id}", response_model=SystemEventItem)
def patch_system_event(
    event_id: str,
    payload: SystemEventPatchRequest,
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return operational_service.patch_system_event(
        db,
        event_id,
        resolution_status=payload.resolution_status,
    )


@router.get("/devices", response_model=List[DeviceItem])
def list_devices(
    device_type: Optional[str] = Query(default=None, max_length=50),
    device_status: Optional[DeviceStatus] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=100),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return operational_service.get_devices(
        db,
        device_type=device_type,
        device_status=device_status,
        search=search,
    )


@router.get("/models", response_model=List[AIModelItem])
def list_ai_models(
    search: Optional[str] = Query(default=None, max_length=100),
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return operational_service.get_ai_models(db, search=search)


@router.get("/analytics/overview", response_model=AnalyticsOverview)
def analytics_overview(
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
    mongo_db: Optional[Database] = Depends(get_optional_mongo_db),
):
    return operational_service.get_analytics_overview(db, mongo_db=mongo_db)


@router.get("/analytics/produce-classes", response_model=ProduceClassesResponse)
def analytics_produce_classes(
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    mongo_db: Optional[Database] = Depends(get_optional_mongo_db),
):
    return operational_service.get_produce_classes_analytics(mongo_db=mongo_db)


@router.get("/analytics/operation-outcomes", response_model=OperationOutcomesResponse)
def analytics_operation_outcomes(
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return operational_service.get_operation_outcomes_analytics(db)


@router.post(
    "/analytics/ai-summary",
    response_model=AnalyticsAISummaryResponse,
    responses={
        400: {"description": "Empty simulation dataset"},
        401: {"description": "Authentication required"},
        429: {"description": "Gemini rate limit reached"},
        502: {"description": "Gemini failed or returned an invalid summary"},
        503: {"description": "Gemini or detection analytics unavailable"},
        504: {"description": "Gemini request timed out"},
    },
)
def analytics_ai_summary(
    _principal: AuthenticatedPrincipal = Depends(get_current_user),
    db: Session = Depends(get_db),
    mongo_db: Optional[Database] = Depends(get_optional_mongo_db),
):
    return ai_summary_service.generate_analytics_ai_summary(db, mongo_db=mongo_db)
