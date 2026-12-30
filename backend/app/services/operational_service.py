"""Business service layer orchestrating MySQL and MongoDB operational queries."""

import re
from uuid import uuid4
from datetime import datetime
from typing import List, Optional, Tuple
from fastapi import HTTPException, status
from pymongo.database import Database
from pymongo.errors import PyMongoError
from sqlalchemy.orm import Session

from simulator.generators.data_generator import SimulationGenerator
from backend.app.models import Session as SessionModel
from backend.app.models.enums import (
    DeviceStatus,
    EventType,
    OperationStatus,
    ResolutionStatus,
    SessionStatus,
    TaskPriority,
    TaskStatus,
)
from backend.app.repositories import mongo_repository, mysql_repository
from backend.app.schemas.operational import (
    AIModelItem,
    AnalyticsOverview,
    BatchSuccessTrend,
    DecisionItem,
    DetectionItem,
    DeviceItem,
    OperationItem,
    OperationOutcomesResponse,
    OperationStatusMix,
    OperationTypeOutcome,
    ProduceClassesResponse,
    ProduceClassMetric,
    RecentActivityItem,
    SessionDetail,
    SessionSummary,
    SystemEventItem,
    TaskDetail,
    TaskSummary,
)


def _compute_duration(
    start: Optional[datetime], end: Optional[datetime]
) -> Optional[float]:
    if start is not None and end is not None and end >= start:
        return round((end - start).total_seconds(), 2)
    return None


def _session_to_summary(row) -> SessionSummary:
    return SessionSummary(
        session_id=row.session_id,
        start_time=row.start_time,
        end_time=row.end_time,
        duration_seconds=_compute_duration(row.start_time, row.end_time),
        environment=row.environment,
        session_status=row.session_status,
        notes=row.notes,
        provenance=row.provenance,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _task_to_summary(row) -> TaskSummary:
    return TaskSummary(
        task_id=row.task_id,
        session_id=row.session_id,
        task_type=row.task_type,
        target_description=row.target_description,
        priority=row.priority,
        creation_time=row.creation_time,
        start_time=row.start_time,
        end_time=row.end_time,
        duration_seconds=_compute_duration(row.start_time, row.end_time),
        task_status=row.task_status,
        provenance=row.provenance,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _operation_to_item(row) -> OperationItem:
    return OperationItem(
        operation_id=row.operation_id,
        task_id=row.task_id,
        device_id=row.device_id,
        operation_type=row.operation_type,
        start_time=row.start_time,
        end_time=row.end_time,
        duration_seconds=_compute_duration(row.start_time, row.end_time),
        operation_status=row.operation_status,
        result=row.result,
        provenance=row.provenance,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def create_demo_session(db: Session, seed: int, notes: str) -> SessionSummary:
    # Only the seeded session is persisted. Each run gets its own identity.
    data = SimulationGenerator(seed=seed, scale="small").generate().sessions[0]
    row = SessionModel(
        session_id=f"crud-{uuid4().hex[:30]}",
        start_time=data["start_time"],
        end_time=data["end_time"],
        session_status=data["session_status"],
        environment=data["environment"],
        notes=notes,
        provenance="SIMULATED",
    )
    return _session_to_summary(mysql_repository.save_session(db, row))


def _lock_demo(db: Session, session_id: str) -> SessionModel:
    row = mysql_repository.lock_session(db, session_id)
    if row is None:
        raise HTTPException(404, "Session not found.")
    if (
        row.provenance != "SIMULATED"
        or row.session_id != session_id
        or not re.fullmatch(r"crud-[0-9a-f]{30}", row.session_id)
    ):
        raise HTTPException(409, "Only CRUD demo sessions can be changed.")
    return row


def update_demo_session(db: Session, session_id: str, notes: str) -> SessionSummary:
    row = _lock_demo(db, session_id)
    row.notes = notes
    return _session_to_summary(mysql_repository.save_session(db, row))


def delete_demo_session(
    db: Session, session_id: str, confirmed: bool, mongo_db: Optional[Database]
) -> None:
    if not confirmed:
        raise HTTPException(400, "Set confirm_delete=true to delete this demo.")
    row = _lock_demo(db, session_id)
    if any(mysql_repository.get_session_related_counts(db, session_id)):
        raise HTTPException(409, "Session has linked operational records.")
    try:
        if mongo_repository.has_session_references(session_id, mongo_db):
            raise HTTPException(409, "Session has linked MongoDB records.")
    except PyMongoError as exc:
        raise HTTPException(503, "Cannot verify session references.") from exc
    mysql_repository.delete_session(db, row)


def get_sessions(
    db: Session,
    *,
    status_filter: Optional[SessionStatus] = None,
    environment: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[SessionSummary], int]:
    rows, total = mysql_repository.list_sessions(
        db,
        status=status_filter,
        environment=environment,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    return [_session_to_summary(r) for r in rows], total


def get_session_detail(
    db: Session,
    session_id: str,
    *,
    mongo_db: Optional[Database] = None,
) -> SessionDetail:
    session_obj = mysql_repository.get_session_by_id(db, session_id)
    if session_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found.",
        )
    task_count, op_count, decision_count = mysql_repository.get_session_related_counts(
        db, session_id
    )
    try:
        detection_count = mongo_repository.count_detections_for_session(
            session_id, mongo_db=mongo_db
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Session detection count unavailable. Check MongoDB and retry.",
        ) from exc
    tasks, _ = mysql_repository.list_tasks(
        db, session_id=session_id, limit=100, offset=0
    )
    decisions, _ = mysql_repository.list_decisions(
        db, session_id=session_id, limit=100, offset=0
    )

    base = _session_to_summary(session_obj)
    return SessionDetail(
        **base.model_dump(),
        task_count=task_count,
        operation_count=op_count,
        decision_count=decision_count,
        detection_count=detection_count,
        tasks=[_task_to_summary(t) for t in tasks],
        decisions=[DecisionItem.model_validate(d) for d in decisions],
    )


def get_tasks(
    db: Session,
    *,
    session_id: Optional[str] = None,
    task_status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    task_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[TaskSummary], int]:
    rows, total = mysql_repository.list_tasks(
        db,
        session_id=session_id,
        task_status=task_status,
        priority=priority,
        task_type=task_type,
        search=search,
        limit=limit,
        offset=offset,
    )
    return [_task_to_summary(r) for r in rows], total


def get_task_detail(db: Session, task_id: str) -> TaskDetail:
    task_obj = mysql_repository.get_task_by_id(db, task_id)
    if task_obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' not found.",
        )
    ops, _ = mysql_repository.list_operations(db, task_id=task_id, limit=100, offset=0)
    decs, _ = mysql_repository.list_decisions(db, task_id=task_id, limit=1, offset=0)

    base = _task_to_summary(task_obj)
    return TaskDetail(
        **base.model_dump(),
        operations=[_operation_to_item(op) for op in ops],
        decision=DecisionItem.model_validate(decs[0]) if decs else None,
    )


def get_detections(
    *,
    session_id: Optional[str] = None,
    class_label: Optional[str] = None,
    min_confidence: Optional[float] = None,
    model_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    mongo_db: Optional[Database] = None,
) -> Tuple[List[DetectionItem], int]:
    try:
        docs, total = mongo_repository.list_detections(
            session_id=session_id,
            class_label=class_label,
            min_confidence=min_confidence,
            model_id=model_id,
            limit=limit,
            offset=offset,
            mongo_db=mongo_db,
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Detections are unavailable. Check MongoDB and retry.",
        ) from exc
    return [DetectionItem.model_validate(doc) for doc in docs], total


def get_detection_detail(
    detection_id: str,
    *,
    mongo_db: Optional[Database] = None,
) -> DetectionItem:
    try:
        doc = mongo_repository.get_detection_by_id(detection_id, mongo_db=mongo_db)
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Detections are unavailable. Check MongoDB and retry.",
        ) from exc
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Detection '{detection_id}' not found.",
        )
    return DetectionItem.model_validate(doc)


def get_operations(
    db: Session,
    *,
    task_id: Optional[str] = None,
    device_id: Optional[str] = None,
    operation_status: Optional[OperationStatus] = None,
    operation_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[OperationItem], int]:
    rows, total = mysql_repository.list_operations(
        db,
        task_id=task_id,
        device_id=device_id,
        operation_status=operation_status,
        operation_type=operation_type,
        limit=limit,
        offset=offset,
    )
    return [_operation_to_item(r) for r in rows], total


def get_decisions(
    db: Session,
    *,
    session_id: Optional[str] = None,
    task_id: Optional[str] = None,
    decision_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[DecisionItem], int]:
    rows, total = mysql_repository.list_decisions(
        db,
        session_id=session_id,
        task_id=task_id,
        decision_type=decision_type,
        search=search,
        limit=limit,
        offset=offset,
    )
    return [DecisionItem.model_validate(r) for r in rows], total


def get_system_events(
    db: Session,
    *,
    event_type: Optional[EventType] = None,
    resolution_status: Optional[ResolutionStatus] = None,
    device_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[SystemEventItem], int]:
    rows, total = mysql_repository.list_system_events(
        db,
        event_type=event_type,
        resolution_status=resolution_status,
        device_id=device_id,
        limit=limit,
        offset=offset,
    )
    return [SystemEventItem.model_validate(r) for r in rows], total


def patch_system_event(
    db: Session,
    event_id: str,
    *,
    resolution_status: ResolutionStatus,
) -> SystemEventItem:
    event = mysql_repository.get_system_event_by_id(db, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"System event '{event_id}' not found.",
        )
    updated = mysql_repository.update_system_event_status(
        db,
        event,
        resolution_status=resolution_status,
    )
    return SystemEventItem.model_validate(updated)


def get_devices(
    db: Session,
    *,
    device_type: Optional[str] = None,
    device_status: Optional[DeviceStatus] = None,
    search: Optional[str] = None,
) -> List[DeviceItem]:
    rows = mysql_repository.list_devices(
        db,
        device_type=device_type,
        device_status=device_status,
        search=search,
    )
    return [DeviceItem.model_validate(r) for r in rows]


def get_ai_models(db: Session, *, search: Optional[str] = None) -> List[AIModelItem]:
    rows = mysql_repository.list_ai_models(db, search=search)
    return [AIModelItem.model_validate(r) for r in rows]


def get_analytics_overview(
    db: Session,
    *,
    mongo_db: Optional[Database] = None,
) -> AnalyticsOverview:
    sql_metrics = mysql_repository.get_overview_sql_metrics(db)
    try:
        total_detections, avg_confidence = mongo_repository.get_detection_stats(
            mongo_db=mongo_db
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Detection analytics are unavailable. Check MongoDB and retry.",
        ) from exc

    activity: List[RecentActivityItem] = []
    for task in sql_metrics["recent_tasks"]:
        activity.append(
            RecentActivityItem(
                item_type="TASK",
                item_id=task.task_id,
                title=f"{task.task_type.replace('_', ' ')} ({task.priority.value})",
                status=task.task_status.value,
                timestamp=task.creation_time,
                context=task.target_description or task.session_id,
                provenance=task.provenance,
            )
        )
    for event in sql_metrics["recent_events"]:
        activity.append(
            RecentActivityItem(
                item_type="SYSTEM_EVENT",
                item_id=event.event_id,
                title=f"{event.event_type.value}: {event.device_id}",
                status=event.resolution_status.value,
                timestamp=event.event_time,
                context=event.description,
                provenance=event.provenance,
            )
        )
    activity.sort(key=lambda item: item.timestamp, reverse=True)

    return AnalyticsOverview(
        total_sessions=sql_metrics["total_sessions"],
        active_sessions=sql_metrics["active_sessions"],
        total_tasks=sql_metrics["total_tasks"],
        active_tasks=sql_metrics["active_tasks"],
        completed_tasks=sql_metrics["completed_tasks"],
        failed_tasks=sql_metrics["failed_tasks"],
        total_operations=sql_metrics["total_operations"],
        completed_operations=sql_metrics["completed_operations"],
        open_system_events=sql_metrics["open_system_events"],
        total_system_events=sql_metrics["total_system_events"],
        total_detections=total_detections,
        avg_detection_confidence=avg_confidence,
        overall_success_rate=sql_metrics["overall_success_rate"],
        avg_operation_duration_seconds=sql_metrics["avg_operation_duration_seconds"],
        recent_activity=activity[:10],
        provenance="SIMULATED",
    )


def get_produce_classes_analytics(
    *,
    mongo_db: Optional[Database] = None,
) -> ProduceClassesResponse:
    try:
        items, total = mongo_repository.get_produce_class_distribution(
            mongo_db=mongo_db
        )
    except PyMongoError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Detection analytics are unavailable. Check MongoDB and retry.",
        ) from exc
    return ProduceClassesResponse(
        items=[ProduceClassMetric(**item) for item in items],
        total_detections=total,
        provenance="SIMULATED",
    )


def get_operation_outcomes_analytics(db: Session) -> OperationOutcomesResponse:
    data = mysql_repository.get_operation_outcome_breakdowns(db)
    return OperationOutcomesResponse(
        by_status=[OperationStatusMix(**item) for item in data["by_status"]],
        by_type=[OperationTypeOutcome(**item) for item in data["by_type"]],
        batch_trends=[BatchSuccessTrend(**item) for item in data["batch_trends"]],
        provenance="SIMULATED",
    )
