import apiClient from "./client";
import type {
  AIModelItem,
  AnalyticsAISummaryResponse,
  AnalyticsOverview,
  DecisionItem,
  DetectionItem,
  DeviceItem,
  OperationItem,
  OperationOutcomesResponse,
  PaginatedResult,
  ProduceClassesResponse,
  ResolutionStatus,
  SessionDetail,
  SessionItem,
  SystemEventItem,
  TaskDetail,
  TaskItem,
} from "../types/api";

function parseTotalHeader(headers: unknown, fallbackLength: number): number {
  if (headers && typeof headers === "object") {
    const raw = (headers as Record<string, unknown>)["x-total-count"];
    const parsed = Number(raw);
    if (Number.isFinite(parsed) && parsed >= 0) {
      return parsed;
    }
  }
  return fallbackLength;
}

export async function getSessions(params: {
  status?: string;
  environment?: string;
  date_from?: string;
  date_to?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResult<SessionItem>> {
  const res = await apiClient.get<SessionItem[]>("/api/v1/sessions", { params });
  return {
    items: res.data,
    total: parseTotalHeader(res.headers, res.data.length),
  };
}

export async function getSessionDetail(sessionId: string): Promise<SessionDetail> {
  const { data } = await apiClient.get<SessionDetail>(`/api/v1/sessions/${sessionId}`);
  return data;
}

export async function getTasks(params: {
  session_id?: string;
  task_status?: string;
  priority?: string;
  task_type?: string;
  search?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResult<TaskItem>> {
  const res = await apiClient.get<TaskItem[]>("/api/v1/tasks", { params });
  return {
    items: res.data,
    total: parseTotalHeader(res.headers, res.data.length),
  };
}

export async function getTaskDetail(taskId: string): Promise<TaskDetail> {
  const { data } = await apiClient.get<TaskDetail>(`/api/v1/tasks/${taskId}`);
  return data;
}

export async function getDetections(params: {
  session_id?: string;
  class_label?: string;
  min_confidence?: number;
  model_id?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResult<DetectionItem>> {
  const res = await apiClient.get<DetectionItem[]>("/api/v1/detections", { params });
  return {
    items: res.data,
    total: parseTotalHeader(res.headers, res.data.length),
  };
}

export async function getOperations(params: {
  task_id?: string;
  device_id?: string;
  operation_status?: string;
  operation_type?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResult<OperationItem>> {
  const res = await apiClient.get<OperationItem[]>("/api/v1/operations", { params });
  return {
    items: res.data,
    total: parseTotalHeader(res.headers, res.data.length),
  };
}

export async function getDecisions(params: {
  session_id?: string;
  task_id?: string;
  decision_type?: string;
  search?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResult<DecisionItem>> {
  const res = await apiClient.get<DecisionItem[]>("/api/v1/decisions", { params });
  return {
    items: res.data,
    total: parseTotalHeader(res.headers, res.data.length),
  };
}

export async function getSystemEvents(params: {
  event_type?: string;
  resolution_status?: string;
  device_id?: string;
  limit?: number;
  offset?: number;
}): Promise<PaginatedResult<SystemEventItem>> {
  const res = await apiClient.get<SystemEventItem[]>("/api/v1/system-events", { params });
  return {
    items: res.data,
    total: parseTotalHeader(res.headers, res.data.length),
  };
}

export async function updateSystemEventStatus(
  eventId: string,
  resolution_status: ResolutionStatus,
): Promise<SystemEventItem> {
  const { data } = await apiClient.patch<SystemEventItem>(
    `/api/v1/system-events/${eventId}`,
    { resolution_status },
  );
  return data;
}

export async function getDevices(params: {
  device_type?: string;
  device_status?: string;
  search?: string;
}): Promise<DeviceItem[]> {
  const { data } = await apiClient.get<DeviceItem[]>("/api/v1/devices", { params });
  return data;
}

export async function getAIModels(params: { search?: string }): Promise<AIModelItem[]> {
  const { data } = await apiClient.get<AIModelItem[]>("/api/v1/models", { params });
  return data;
}

export async function getAnalyticsOverview(): Promise<AnalyticsOverview> {
  const { data } = await apiClient.get<AnalyticsOverview>("/api/v1/analytics/overview");
  return data;
}

export async function getProduceClassesAnalytics(): Promise<ProduceClassesResponse> {
  const { data } = await apiClient.get<ProduceClassesResponse>("/api/v1/analytics/produce-classes");
  return data;
}

export async function getOperationOutcomesAnalytics(): Promise<OperationOutcomesResponse> {
  const { data } = await apiClient.get<OperationOutcomesResponse>(
    "/api/v1/analytics/operation-outcomes",
  );
  return data;
}

export async function generateAnalyticsAISummary(): Promise<AnalyticsAISummaryResponse> {
  const { data } = await apiClient.post<AnalyticsAISummaryResponse>(
    "/api/v1/analytics/ai-summary",
    undefined,
    { timeout: 45_000 },
  );
  return data;
}
