"""SQLAlchemy repository functions for MySQL operational and registry queries."""

from datetime import datetime
from typing import List, Optional, Tuple
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from backend.app.models import (
    AIModel,
    Decision,
    Device,
    Operation,
    Session as SessionModel,
    SystemEvent,
    Task,
)
from backend.app.models.enums import (
    DeviceStatus,
    EventType,
    OperationStatus,
    ResolutionStatus,
    SessionStatus,
    TaskPriority,
    TaskStatus,
)


def list_sessions(
    db: Session,
    *,
    status: Optional[SessionStatus] = None,
    environment: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[SessionModel], int]:
    query = db.query(SessionModel)
    if status is not None:
        query = query.filter(SessionModel.session_status == status)
    if environment:
        query = query.filter(SessionModel.environment.ilike(f"%{environment.strip()}%"))
    if date_from is not None:
        query = query.filter(SessionModel.start_time >= date_from)
    if date_to is not None:
        query = query.filter(SessionModel.start_time <= date_to)

    total = query.count()
    items = (
        query.order_by(SessionModel.start_time.desc()).offset(offset).limit(limit).all()
    )
    return items, total


def lock_session(db: Session, session_id: str) -> Optional[SessionModel]:
    return (
        db.query(SessionModel)
        .filter(SessionModel.session_id == session_id)
        .with_for_update()
        .one_or_none()
    )


def save_session(db: Session, row: SessionModel) -> SessionModel:
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def delete_session(db: Session, row: SessionModel) -> None:
    db.delete(row)
    db.commit()


def get_session_by_id(db: Session, session_id: str) -> Optional[SessionModel]:
    return db.query(SessionModel).filter(SessionModel.session_id == session_id).first()


def get_session_related_counts(db: Session, session_id: str) -> Tuple[int, int, int]:
    task_count = db.query(Task).filter(Task.session_id == session_id).count()
    op_count = (
        db.query(Operation)
        .join(Task, Operation.task_id == Task.task_id)
        .filter(Task.session_id == session_id)
        .count()
    )
    decision_count = (
        db.query(Decision).filter(Decision.session_id == session_id).count()
    )
    return task_count, op_count, decision_count


def list_tasks(
    db: Session,
    *,
    session_id: Optional[str] = None,
    task_status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    task_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Task], int]:
    query = db.query(Task)
    if session_id:
        query = query.filter(Task.session_id == session_id.strip())
    if task_status is not None:
        query = query.filter(Task.task_status == task_status)
    if priority is not None:
        query = query.filter(Task.priority == priority)
    if task_type:
        query = query.filter(Task.task_type.ilike(f"%{task_type.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Task.task_id.ilike(term),
                Task.session_id.ilike(term),
                Task.target_description.ilike(term),
                Task.task_type.ilike(term),
            )
        )

    total = query.count()
    items = (
        query.order_by(Task.creation_time.desc(), Task.task_id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return items, total


def get_task_by_id(db: Session, task_id: str) -> Optional[Task]:
    return db.query(Task).filter(Task.task_id == task_id).first()


def list_operations(
    db: Session,
    *,
    task_id: Optional[str] = None,
    device_id: Optional[str] = None,
    operation_status: Optional[OperationStatus] = None,
    operation_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Operation], int]:
    query = db.query(Operation)
    if task_id:
        query = query.filter(Operation.task_id.ilike(f"%{task_id.strip()}%"))
    if device_id:
        query = query.filter(Operation.device_id.ilike(f"%{device_id.strip()}%"))
    if operation_status is not None:
        query = query.filter(Operation.operation_status == operation_status)
    if operation_type:
        query = query.filter(
            Operation.operation_type.ilike(f"%{operation_type.strip()}%")
        )

    total = query.count()
    items = (
        query.order_by(Operation.start_time.desc()).offset(offset).limit(limit).all()
    )
    return items, total


def list_decisions(
    db: Session,
    *,
    session_id: Optional[str] = None,
    task_id: Optional[str] = None,
    decision_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[Decision], int]:
    query = db.query(Decision)
    if session_id:
        query = query.filter(Decision.session_id.ilike(f"%{session_id.strip()}%"))
    if task_id:
        query = query.filter(Decision.task_id.ilike(f"%{task_id.strip()}%"))
    if decision_type:
        query = query.filter(Decision.decision_type.ilike(f"%{decision_type.strip()}%"))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Decision.selected_action.ilike(term),
                Decision.rationale.ilike(term),
                Decision.session_id.ilike(term),
                Decision.task_id.ilike(term),
            )
        )

    total = query.count()
    items = (
        query.order_by(Decision.decision_time.desc()).offset(offset).limit(limit).all()
    )
    return items, total


def list_system_events(
    db: Session,
    *,
    event_type: Optional[EventType] = None,
    resolution_status: Optional[ResolutionStatus] = None,
    device_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[SystemEvent], int]:
    query = db.query(SystemEvent)
    if event_type is not None:
        query = query.filter(SystemEvent.event_type == event_type)
    if resolution_status is not None:
        query = query.filter(SystemEvent.resolution_status == resolution_status)
    if device_id:
        query = query.filter(SystemEvent.device_id.ilike(f"%{device_id.strip()}%"))

    total = query.count()
    items = (
        query.order_by(SystemEvent.event_time.desc()).offset(offset).limit(limit).all()
    )
    return items, total


def get_system_event_by_id(db: Session, event_id: str) -> Optional[SystemEvent]:
    return db.query(SystemEvent).filter(SystemEvent.event_id == event_id).first()


def update_system_event_status(
    db: Session,
    event: SystemEvent,
    *,
    resolution_status: ResolutionStatus,
) -> SystemEvent:
    event.resolution_status = resolution_status
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def list_devices(
    db: Session,
    *,
    device_type: Optional[str] = None,
    device_status: Optional[DeviceStatus] = None,
    search: Optional[str] = None,
) -> List[Device]:
    query = db.query(Device)
    if device_type:
        query = query.filter(Device.device_type == device_type.strip())
    if device_status is not None:
        query = query.filter(Device.device_status == device_status)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Device.device_id.ilike(term),
                Device.device_name.ilike(term),
                Device.device_type.ilike(term),
                Device.description.ilike(term),
            )
        )
    return query.order_by(Device.device_id.asc()).all()


def list_ai_models(db: Session, *, search: Optional[str] = None) -> List[AIModel]:
    query = db.query(AIModel)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                AIModel.model_id.ilike(term),
                AIModel.model_name.ilike(term),
                AIModel.model_version.ilike(term),
            )
        )
    return query.order_by(AIModel.model_id.asc()).all()


def _simulated_tasks(db: Session):
    return (
        db.query(Task)
        .join(SessionModel, Task.session_id == SessionModel.session_id)
        .filter(Task.provenance == "SIMULATED", SessionModel.provenance == "SIMULATED")
    )


def _simulated_operations(db: Session):
    return (
        _simulated_tasks(db)
        .join(Operation, Operation.task_id == Task.task_id)
        .filter(Operation.provenance == "SIMULATED")
    )


def get_overview_sql_metrics(db: Session) -> dict:
    sessions = db.query(SessionModel).filter_by(provenance="SIMULATED")
    tasks = _simulated_tasks(db)
    events = db.query(SystemEvent).filter_by(provenance="SIMULATED")
    total_sessions = sessions.count()
    active_sessions = sessions.filter(
        SessionModel.session_status.in_(
            [SessionStatus.INITIALIZING, SessionStatus.ACTIVE, SessionStatus.PAUSED]
        )
    ).count()

    total_tasks = tasks.count()
    active_tasks = tasks.filter(
        Task.task_status.in_([TaskStatus.PENDING, TaskStatus.IN_PROGRESS])
    ).count()
    completed_tasks = tasks.filter(Task.task_status == TaskStatus.COMPLETED).count()
    failed_tasks = tasks.filter(Task.task_status == TaskStatus.FAILED).count()

    operations = (
        _simulated_operations(db)
        .with_entities(
            Operation.operation_status, Operation.start_time, Operation.end_time
        )
        .all()
    )
    total_operations = len(operations)
    completed_operations = sum(
        1 for row in operations if row.operation_status == OperationStatus.SUCCESS
    )
    durations = [
        (row.end_time - row.start_time).total_seconds()
        for row in operations
        if row.start_time and row.end_time and row.end_time >= row.start_time
    ]
    avg_op_duration = round(sum(durations) / len(durations), 2) if durations else None
    overall_success_rate = (
        round((completed_operations / total_operations) * 100.0, 1)
        if total_operations > 0
        else None
    )

    total_system_events = events.count()
    open_system_events = events.filter(
        SystemEvent.resolution_status.in_(
            [ResolutionStatus.OPEN, ResolutionStatus.ACKNOWLEDGED]
        )
    ).count()

    recent_tasks = tasks.order_by(Task.creation_time.desc()).limit(5).all()
    recent_events = events.order_by(SystemEvent.event_time.desc()).limit(5).all()

    return {
        "total_sessions": total_sessions,
        "active_sessions": active_sessions,
        "total_tasks": total_tasks,
        "active_tasks": active_tasks,
        "completed_tasks": completed_tasks,
        "failed_tasks": failed_tasks,
        "total_operations": total_operations,
        "completed_operations": completed_operations,
        "open_system_events": open_system_events,
        "total_system_events": total_system_events,
        "overall_success_rate": overall_success_rate,
        "avg_operation_duration_seconds": avg_op_duration,
        "recent_tasks": recent_tasks,
        "recent_events": recent_events,
    }


def get_operation_outcome_breakdowns(db: Session) -> dict:
    operations = _simulated_operations(db)
    ops = operations.with_entities(
        Operation.operation_type,
        Operation.operation_status,
        Operation.start_time,
        Operation.end_time,
    ).all()
    status_counts = {
        OperationStatus.SUCCESS: 0,
        OperationStatus.FAILURE: 0,
        OperationStatus.TIMEOUT: 0,
        OperationStatus.IN_PROGRESS: 0,
    }
    by_type_map: dict = {}

    for op in ops:
        status_counts[op.operation_status] = (
            status_counts.get(op.operation_status, 0) + 1
        )
        bucket = by_type_map.setdefault(
            op.operation_type,
            {
                "operation_type": op.operation_type,
                "success": 0,
                "failure": 0,
                "timeout": 0,
                "in_progress": 0,
                "durations": [],
            },
        )
        if op.operation_status == OperationStatus.SUCCESS:
            bucket["success"] += 1
        elif op.operation_status == OperationStatus.FAILURE:
            bucket["failure"] += 1
        elif op.operation_status == OperationStatus.TIMEOUT:
            bucket["timeout"] += 1
        else:
            bucket["in_progress"] += 1

        if op.start_time and op.end_time and op.end_time >= op.start_time:
            bucket["durations"].append((op.end_time - op.start_time).total_seconds())

    by_type = []
    for bucket in sorted(by_type_map.values(), key=lambda x: x["operation_type"]):
        durs = bucket.pop("durations")
        bucket["avg_duration_seconds"] = (
            round(sum(durs) / len(durs), 2) if durs else None
        )
        by_type.append(bucket)

    # Batch success trend ordered chronologically by session
    batches = (
        operations.with_entities(
            SessionModel.session_id,
            func.count(Operation.operation_id).label("total"),
            func.sum(
                case(
                    (Operation.operation_status == OperationStatus.SUCCESS, 1), else_=0
                )
            ).label("successes"),
        )
        .group_by(SessionModel.session_id, SessionModel.start_time)
        .order_by(SessionModel.start_time, SessionModel.session_id)
    )
    batch_trends = [
        {
            "session_id": row.session_id,
            "batch": f"S{idx} ({row.session_id[:8]})",
            "total_operations": row.total,
            "success_rate": round(row.successes * 100 / row.total, 1),
        }
        for idx, row in enumerate(batches, start=1)
    ]

    by_status = [
        {"name": "Success", "count": status_counts[OperationStatus.SUCCESS]},
        {"name": "Failure", "count": status_counts[OperationStatus.FAILURE]},
        {"name": "Timeout", "count": status_counts[OperationStatus.TIMEOUT]},
    ]
    if status_counts[OperationStatus.IN_PROGRESS] > 0:
        by_status.append(
            {"name": "In Progress", "count": status_counts[OperationStatus.IN_PROGRESS]}
        )

    return {
        "by_status": by_status,
        "by_type": by_type,
        "batch_trends": batch_trends,
    }
