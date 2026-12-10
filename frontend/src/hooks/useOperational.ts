import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  generateAnalyticsAISummary,
  getAIModels,
  getAnalyticsOverview,
  getDecisions,
  getDetections,
  getDevices,
  getOperationOutcomesAnalytics,
  getOperations,
  getProduceClassesAnalytics,
  getSessionDetail,
  getSessions,
  getSystemEvents,
  getTaskDetail,
  getTasks,
  updateSystemEventStatus,
} from "../api/operational";
import type { ResolutionStatus } from "../types/api";

export const operationalKeys = {
  all: ["operational"] as const,
  sessions: (params: Record<string, unknown>) => ["operational", "sessions", params] as const,
  sessionDetail: (id: string) => ["operational", "session-detail", id] as const,
  tasks: (params: Record<string, unknown>) => ["operational", "tasks", params] as const,
  taskDetail: (id: string) => ["operational", "task-detail", id] as const,
  detections: (params: Record<string, unknown>) => ["operational", "detections", params] as const,
  operations: (params: Record<string, unknown>) => ["operational", "operations", params] as const,
  decisions: (params: Record<string, unknown>) => ["operational", "decisions", params] as const,
  events: (params: Record<string, unknown>) => ["operational", "events", params] as const,
  devices: (params: Record<string, unknown>) => ["operational", "devices", params] as const,
  models: (params: Record<string, unknown>) => ["operational", "models", params] as const,
  overview: ["analytics", "overview"] as const,
  produceClasses: ["analytics", "produce-classes"] as const,
  operationOutcomes: ["analytics", "operation-outcomes"] as const,
};

export function useSessions(params: {
  status?: string;
  environment?: string;
  date_from?: string;
  date_to?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: operationalKeys.sessions(params),
    queryFn: () => getSessions(params),
  });
}

export function useSessionDetail(sessionId: string | null) {
  return useQuery({
    queryKey: operationalKeys.sessionDetail(sessionId ?? ""),
    queryFn: () => getSessionDetail(sessionId!),
    enabled: Boolean(sessionId),
  });
}

export function useTasks(params: {
  session_id?: string;
  task_status?: string;
  priority?: string;
  task_type?: string;
  search?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: operationalKeys.tasks(params),
    queryFn: () => getTasks(params),
  });
}

export function useTaskDetail(taskId: string | null) {
  return useQuery({
    queryKey: operationalKeys.taskDetail(taskId ?? ""),
    queryFn: () => getTaskDetail(taskId!),
    enabled: Boolean(taskId),
  });
}

export function useDetections(params: {
  session_id?: string;
  class_label?: string;
  min_confidence?: number;
  model_id?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: operationalKeys.detections(params),
    queryFn: () => getDetections(params),
  });
}

export function useOperations(params: {
  task_id?: string;
  device_id?: string;
  operation_status?: string;
  operation_type?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: operationalKeys.operations(params),
    queryFn: () => getOperations(params),
  });
}

export function useDecisions(params: {
  session_id?: string;
  task_id?: string;
  decision_type?: string;
  search?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: operationalKeys.decisions(params),
    queryFn: () => getDecisions(params),
  });
}

export function useSystemEvents(params: {
  event_type?: string;
  resolution_status?: string;
  device_id?: string;
  limit?: number;
  offset?: number;
}) {
  return useQuery({
    queryKey: operationalKeys.events(params),
    queryFn: () => getSystemEvents(params),
  });
}

export function useUpdateSystemEventStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      eventId,
      resolution_status,
    }: {
      eventId: string;
      resolution_status: ResolutionStatus;
    }) => updateSystemEventStatus(eventId, resolution_status),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: operationalKeys.all }),
        queryClient.invalidateQueries({ queryKey: operationalKeys.overview }),
      ]);
    },
  });
}

export function useDevices(params: {
  device_type?: string;
  device_status?: string;
  search?: string;
}) {
  return useQuery({
    queryKey: operationalKeys.devices(params),
    queryFn: () => getDevices(params),
  });
}

export function useAIModels(params: { search?: string }) {
  return useQuery({
    queryKey: operationalKeys.models(params),
    queryFn: () => getAIModels(params),
  });
}

export function useAnalyticsOverview() {
  return useQuery({
    queryKey: operationalKeys.overview,
    queryFn: getAnalyticsOverview,
    refetchInterval: 30_000,
  });
}

export function useProduceClassesAnalytics() {
  return useQuery({
    queryKey: operationalKeys.produceClasses,
    queryFn: getProduceClassesAnalytics,
  });
}

export function useOperationOutcomesAnalytics() {
  return useQuery({
    queryKey: operationalKeys.operationOutcomes,
    queryFn: getOperationOutcomesAnalytics,
  });
}

export function useGenerateAnalyticsAISummary() {
  return useMutation({
    mutationFn: generateAnalyticsAISummary,
  });
}
