export type Provenance = "SIMULATED" | "MANUAL_TEST";
export type SimulationScale = "small" | "medium" | "demo";

export interface HealthStatus {
  status: "healthy" | "degraded" | "unhealthy" | string;
  timestamp: string;
  version: string;
  data_source_mode: string;
  services: {
    mysql: string;
    mongodb: string;
  };
}

export interface SimulationCounts {
  sessions: number;
  tasks: number;
  operations: number;
  detections: number;
  decisions: number;
  system_events: number;
}

export interface SimulationStatus {
  mode: "SIMULATED" | string;
  active_seed: number;
  counts: SimulationCounts;
}

export interface SimulationGenerateRequest {
  seed: number;
  scale: SimulationScale;
  reset_first: boolean;
}

export interface SimulationGenerateResponse {
  message: string;
  seed: number;
  scale: SimulationScale;
  records_created: SimulationCounts;
  database_ingested?: Record<string, number>;
}

export interface SimulationResetRequest {
  confirm_purge: true;
  purge_target: "SIMULATED_ONLY";
}

export interface SimulationResetResponse {
  message: string;
  records_purged: Record<string, number>;
}

export interface APIError {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
    timestamp?: string;
  };
  detail?: string;
}

export interface PaginatedResult<T> {
  items: T[];
  total: number;
}

export type SessionStatus = "INITIALIZING" | "ACTIVE" | "PAUSED" | "COMPLETED" | "ABORTED";
export type TaskPriority = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
export type TaskStatus = "PENDING" | "IN_PROGRESS" | "COMPLETED" | "FAILED" | "CANCELLED";
export type OperationStatus = "IN_PROGRESS" | "SUCCESS" | "FAILURE" | "TIMEOUT";
export type EventType = "INFO" | "WARNING" | "ERROR" | "CRITICAL_FAULT";
export type ResolutionStatus = "OPEN" | "ACKNOWLEDGED" | "RESOLVED" | "IGNORED";
export type DeviceStatus = "ONLINE" | "OFFLINE" | "CALIBRATING" | "FAULT";

export interface SessionItem {
  session_id: string;
  start_time: string;
  end_time: string | null;
  duration_seconds: number | null;
  environment: string;
  session_status: SessionStatus;
  notes: string | null;
  provenance: Provenance | string;
  created_at: string;
  updated_at: string;
}

export interface TaskItem {
  task_id: string;
  session_id: string;
  task_type: string;
  target_description: string | null;
  priority: TaskPriority;
  creation_time: string;
  start_time: string | null;
  end_time: string | null;
  duration_seconds: number | null;
  task_status: TaskStatus;
  provenance: Provenance | string;
  created_at: string;
  updated_at: string;
}

export interface OperationItem {
  operation_id: string;
  task_id: string;
  device_id: string;
  operation_type: string;
  start_time: string;
  end_time: string | null;
  duration_seconds: number | null;
  operation_status: OperationStatus;
  result: string | null;
  provenance: Provenance | string;
  created_at: string;
  updated_at: string;
}

export interface DecisionItem {
  decision_id: string;
  session_id: string;
  task_id: string | null;
  decision_time: string;
  decision_type: string;
  selected_action: string;
  rationale: string;
  input_reference: Record<string, unknown> | null;
  provenance: Provenance | string;
  created_at: string;
}

export interface SessionDetail extends SessionItem {
  task_count: number;
  operation_count: number;
  decision_count: number;
  detection_count: number;
  tasks: TaskItem[];
  decisions: DecisionItem[];
}

export interface TaskDetail extends TaskItem {
  operations: OperationItem[];
  decision: DecisionItem | null;
}

export interface BoundingBox {
  ymin: number;
  xmin: number;
  ymax: number;
  xmax: number;
}

export interface DetectionItem {
  detection_id: string;
  session_id: string;
  model_id: string;
  device_id: string;
  detection_time: string;
  class_label: string;
  confidence_score: number;
  bounding_box: BoundingBox;
  frame_reference: string;
  extra_metadata: Record<string, unknown> | null;
  provenance: Provenance | string;
  created_at: string | null;
}

export interface SystemEventItem {
  event_id: string;
  device_id: string;
  operation_id: string | null;
  event_time: string;
  event_type: EventType;
  description: string;
  resolution_status: ResolutionStatus;
  provenance: Provenance | string;
  created_at: string;
  updated_at: string;
}

export interface DeviceItem {
  device_id: string;
  device_name: string;
  device_type: string;
  device_status: DeviceStatus;
  description: string | null;
  provenance: Provenance | string;
  created_at: string;
}

export interface AIModelItem {
  model_id: string;
  model_name: string;
  model_version: string;
  configuration: Record<string, unknown> | null;
  provenance: Provenance | string;
  created_at: string;
}

export interface RecentActivityItem {
  item_type: "TASK" | "SYSTEM_EVENT" | string;
  item_id: string;
  title: string;
  status: string;
  timestamp: string;
  context: string | null;
  provenance: string;
}

export interface AnalyticsOverview {
  total_sessions: number;
  active_sessions: number;
  total_tasks: number;
  active_tasks: number;
  completed_tasks: number;
  failed_tasks: number;
  total_operations: number;
  completed_operations: number;
  open_system_events: number;
  total_system_events: number;
  total_detections: number;
  avg_detection_confidence: number | null;
  overall_success_rate: number | null;
  avg_operation_duration_seconds: number | null;
  recent_activity: RecentActivityItem[];
  provenance: string;
}

export interface ProduceClassMetric {
  class_label: string;
  count: number;
  avg_confidence: number | null;
}

export interface ProduceClassesResponse {
  items: ProduceClassMetric[];
  total_detections: number;
  provenance: string;
}

export interface OperationStatusMix {
  name: string;
  count: number;
}

export interface OperationTypeOutcome {
  operation_type: string;
  success: number;
  failure: number;
  timeout: number;
  in_progress: number;
  avg_duration_seconds: number | null;
}

export interface BatchSuccessTrend {
  session_id: string;
  batch: string;
  total_operations: number;
  success_rate: number;
}

export interface OperationOutcomesResponse {
  by_status: OperationStatusMix[];
  by_type: OperationTypeOutcome[];
  batch_trends: BatchSuccessTrend[];
  provenance: string;
}

export interface AnalyticsAISummaryResponse {
  headline: string;
  overview: string;
  positives: string[];
  concerns: string[];
  recommendations: string[];
  provider: "Google Gemini";
  model_name: string;
  generated_at: string;
  data_snapshot: {
    sessions: number;
    operations: number;
    detections: number;
    open_events: number;
    success_rate: number | null;
  };
  provenance: "SIMULATED";
}
