"""Pydantic schemas for operational DBMS read, update, and analytics endpoints."""

from datetime import datetime
from typing import Annotated, Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from backend.app.models.enums import (
    DeviceStatus,
    EventType,
    OperationStatus,
    ResolutionStatus,
    SessionStatus,
    TaskPriority,
    TaskStatus,
)


class SessionNotes(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    notes: str = Field(min_length=1, max_length=500)


class CreateDemoSession(SessionNotes):
    seed: int = Field(default=42, ge=0, le=2147483647)


class SessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    environment: str
    session_status: SessionStatus
    notes: Optional[str] = None
    provenance: str
    created_at: datetime
    updated_at: datetime


class TaskSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: str
    session_id: str
    task_type: str
    target_description: Optional[str] = None
    priority: TaskPriority
    creation_time: datetime
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    task_status: TaskStatus
    provenance: str
    created_at: datetime
    updated_at: datetime


class OperationItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    operation_id: str
    task_id: str
    device_id: str
    operation_type: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    operation_status: OperationStatus
    result: Optional[str] = None
    provenance: str
    created_at: datetime
    updated_at: datetime


class DecisionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    decision_id: str
    session_id: str
    task_id: Optional[str] = None
    decision_time: datetime
    decision_type: str
    selected_action: str
    rationale: str
    input_reference: Optional[Any] = None
    provenance: str
    created_at: datetime


class SessionDetail(SessionSummary):
    task_count: int = 0
    operation_count: int = 0
    decision_count: int = 0
    detection_count: int = 0
    tasks: List[TaskSummary] = Field(default_factory=list)
    decisions: List[DecisionItem] = Field(default_factory=list)


class TaskDetail(TaskSummary):
    operations: List[OperationItem] = Field(default_factory=list)
    decision: Optional[DecisionItem] = None


class BoundingBoxSchema(BaseModel):
    ymin: float
    xmin: float
    ymax: float
    xmax: float


class DetectionItem(BaseModel):
    detection_id: str
    session_id: str
    model_id: str
    device_id: str
    detection_time: datetime
    class_label: str
    confidence_score: float
    bounding_box: BoundingBoxSchema
    frame_reference: str
    extra_metadata: Optional[Dict[str, Any]] = None
    provenance: str = "SIMULATED"
    created_at: Optional[datetime] = None


class SystemEventItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: str
    device_id: str
    operation_id: Optional[str] = None
    event_time: datetime
    event_type: EventType
    description: str
    resolution_status: ResolutionStatus
    provenance: str
    created_at: datetime
    updated_at: datetime


class SystemEventPatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resolution_status: ResolutionStatus


class DeviceItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: str
    device_name: str
    device_type: str
    device_status: DeviceStatus
    description: Optional[str] = None
    provenance: str
    created_at: datetime


class AIModelItem(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    model_id: str
    model_name: str
    model_version: str
    configuration: Optional[Any] = None
    provenance: str
    created_at: datetime


class RecentActivityItem(BaseModel):
    item_type: str  # "TASK" | "SYSTEM_EVENT"
    item_id: str
    title: str
    status: str
    timestamp: datetime
    context: Optional[str] = None
    provenance: str = "SIMULATED"


class AnalyticsOverview(BaseModel):
    total_sessions: int
    active_sessions: int
    total_tasks: int
    active_tasks: int
    completed_tasks: int
    failed_tasks: int
    total_operations: int
    completed_operations: int
    open_system_events: int
    total_system_events: int
    total_detections: int
    avg_detection_confidence: Optional[float] = None
    overall_success_rate: Optional[float] = None
    avg_operation_duration_seconds: Optional[float] = None
    recent_activity: List[RecentActivityItem] = Field(default_factory=list)
    provenance: str = "SIMULATED"


class ProduceClassMetric(BaseModel):
    class_label: str
    count: int
    avg_confidence: Optional[float] = None


class ProduceClassesResponse(BaseModel):
    items: List[ProduceClassMetric] = Field(default_factory=list)
    total_detections: int = 0
    provenance: str = "SIMULATED"


class OperationStatusMix(BaseModel):
    name: str
    count: int


class OperationTypeOutcome(BaseModel):
    operation_type: str
    success: int
    failure: int
    timeout: int
    in_progress: int
    avg_duration_seconds: Optional[float] = None


class BatchSuccessTrend(BaseModel):
    session_id: str
    batch: str
    total_operations: int
    success_rate: float


class OperationOutcomesResponse(BaseModel):
    by_status: List[OperationStatusMix] = Field(default_factory=list)
    by_type: List[OperationTypeOutcome] = Field(default_factory=list)
    batch_trends: List[BatchSuccessTrend] = Field(default_factory=list)
    provenance: str = "SIMULATED"


SummaryText = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)
]
SummaryPoints = Annotated[List[SummaryText], Field(min_length=1, max_length=5)]


class GeminiSummary(BaseModel):
    """Only the narrative can come from the provider."""

    model_config = ConfigDict(extra="forbid", strict=True)

    headline: SummaryText
    overview: SummaryText
    positives: SummaryPoints
    concerns: SummaryPoints
    recommendations: SummaryPoints


class AnalyticsSnapshot(BaseModel):
    sessions: int
    operations: int
    detections: int
    open_events: int
    success_rate: Optional[float]


class AnalyticsAISummaryResponse(GeminiSummary):
    model_config = ConfigDict(protected_namespaces=())

    provider: Literal["Google Gemini"] = "Google Gemini"
    model_name: str
    generated_at: datetime
    data_snapshot: AnalyticsSnapshot
    provenance: Literal["SIMULATED"] = "SIMULATED"
