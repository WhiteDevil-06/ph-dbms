import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import axios from "axios";
import { getApiErrorMessage } from "../api/client";
import { initialNotes, requestStep, updatedNotes } from "../api/sessionDemo";
import type { SessionItem } from "../types/api";

export const steps = [
  ["Create", "POST", 201, "Save one simulated session"],
  ["Read", "GET", 200, "Check the original notes"],
  ["Update", "PATCH", 200, "Change only the notes"],
  ["Verify update", "GET", 200, "Read the saved change"],
  ["Delete", "DELETE", 204, "Remove this demo session"],
  ["Verify deletion", "GET", 404, "Confirm the session is absent"],
] as const;

interface Result {
  status?: number;
  ms: number;
  error?: string;
}

export function useSessionDemo(userId: string) {
  const storageKey = "ph-demo-" + userId;
  const cache = useQueryClient();
  const lock = useRef(false);
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<Result[]>([]);
  const [before, setBefore] = useState<SessionItem>();
  const [after, setAfter] = useState<SessionItem>();
  const [id, setId] = useState(() => sessionStorage.getItem(storageKey) ?? "");
  const [next, setNext] = useState(id ? 1 : 0);

  const startOver = () => {
    setResults([]);
    setBefore(undefined);
    setAfter(undefined);
    setId("");
    setNext(0);
  };

  const run = async (seed: number, all: boolean) => {
    if (lock.current || next >= steps.length) return;
    lock.current = true;
    setBusy(true);
    let current = id;
    try {
      for (let i = next; i < (all ? steps.length : next + 1); i++) {
        const started = performance.now();
        let status: number | undefined;
        let error: string | undefined;
        try {
          const response = await requestStep(i, current, seed);
          status = response.status;
          const row = response.data;
          if (status !== steps[i][2]) throw new Error("Unexpected HTTP status " + status);
          if (i < 4) {
            if (row.provenance !== "SIMULATED" || !/^crud-[0-9a-f]{30}$/.test(row.session_id)
                || (i > 0 && row.session_id !== current)) {
              throw new Error("The API returned a different session.");
            }
            if (i === 0) {
              current = row.session_id;
              setId(current);
              sessionStorage.setItem(storageKey, current);
            }
            // A refreshed tab may resume after the update.
            if (row.notes !== (i < 2 ? initialNotes : updatedNotes)
                && !(i === 1 && !before && row.notes === updatedNotes)) {
              throw new Error("The saved notes did not match.");
            }
            if (i < 2 && row.notes === initialNotes) setBefore(row);
            else setAfter(row);
          }
          if (i === 4) sessionStorage.removeItem(storageKey);
          setNext(i + 1);
        } catch (cause) {
          if (axios.isAxiosError(cause)) {
            status = cause.response?.status;
            error = getApiErrorMessage(cause);
            if (status === 404) {
              sessionStorage.removeItem(storageKey);
              setId("");
            }
          } else {
            error = cause instanceof Error ? cause.message : "Request failed.";
          }
        }
        const result = { status, ms: Math.round(performance.now() - started), error };
        setResults((previous) => {
          const copy = [...previous];
          copy[i] = result;
          return copy;
        });
        if (error) break;
      }
    } finally {
      lock.current = false;
      setBusy(false);
      for (const key of ["operational", "analytics", "simulation"]) {
        void cache.invalidateQueries({ queryKey: [key] });
      }
    }
  };
  return { busy, results, before, after, id, next, run, startOver };
}
