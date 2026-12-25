import apiClient from "./client";
import type { SessionItem } from "../types/api";

const sessions = "/api/v1/sessions";
export const initialNotes = "Initial inspection";
export const updatedNotes = "Inspection verified";

export function requestStep(step: number, id: string, seed: number) {
  if (step === 0) {
    return apiClient.post<SessionItem>(sessions, { seed, notes: initialNotes });
  }
  if (!/^crud-[a-f0-9]{30}$/.test(id)) throw new Error("Unknown demo session.");
  const path = sessions + "/" + id;
  if (step === 2) return apiClient.patch<SessionItem>(path, { notes: updatedNotes });
  if (step === 4) {
    return apiClient.delete<SessionItem>(path, { params: { confirm_delete: true } });
  }
  return apiClient.get<SessionItem>(path, {
    validateStatus: (code) => code === 200 || (step === 5 && code === 404),
  });
}
