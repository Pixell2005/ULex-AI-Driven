import { authenticatedFetch, type ExerciseResponse } from "./backend";
import { safeError, UserSafeError } from "./errors";
import { canonicalWritingUuid, validPublicWritingTask } from "./writing-task-validation";

const draftPrefix = "ulex:evaluation:";

export type EvaluationStatus =
  | { status: "AVAILABLE" | "BUSY" | "UNCERTAIN" | "COMPLETED" }
  | { status: "RETRY_REQUIRED"; retry_ticket: string };

export async function getEvaluationStatus(sessionId: string, signal?: AbortSignal): Promise<EvaluationStatus> {
  const response = await authenticatedFetch(`/api/ai/evaluation-status/${encodeURIComponent(sessionId)}`, { cache: "no-store", signal });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw safeError(data, response.status);
  if (data && typeof data === "object" && !Array.isArray(data)) {
    const keys = Object.keys(data);
    switch (data.status) {
      case "RETRY_REQUIRED":
        if (keys.length === 2 && canonicalWritingUuid(data.retry_ticket)) {
          return { status: data.status, retry_ticket: data.retry_ticket };
        }
        break;
      case "AVAILABLE": case "BUSY": case "UNCERTAIN": case "COMPLETED":
        if (keys.length === 1) return { status: data.status };
    }
  }
  throw new UserSafeError("TEMPORARY_SERVICE");
}

export type EvaluationDraft = { checkAfter?: number } & (
  | { skill: "speaking"; sessionId: string; transcriptVersion: number }
  | { skill: "writing"; sessionId: string; answer: string; duration: number; exercise: ExerciseResponse }
);

export function readEvaluationDraft(scope: string, skill: string, materialId: string | undefined, level: string): EvaluationDraft | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(draftPrefix + scope) ?? "null");
    if (value?.skill !== skill || typeof value?.sessionId !== "string" || !value.sessionId) return null;
    const checkAfter = Number.isSafeInteger(value.checkAfter) && value.checkAfter > Date.now() &&
      value.checkAfter - Date.now() <= 2147483647 ? value.checkAfter : undefined;
    if (value.skill === "speaking") {
      return Number.isInteger(value.transcriptVersion) && value.transcriptVersion > 0 && value.transcriptVersion <= 1000
        ? { skill: "speaking", sessionId: value.sessionId, transcriptVersion: value.transcriptVersion, checkAfter } : null;
    }
    if (value.skill !== "writing" || typeof value.answer !== "string" || !value.answer.trim() ||
        Array.from(value.answer).length > 10000 || !Number.isInteger(value.duration) ||
        value.duration < 0 || value.duration > 86400) return null;
    const e = value.exercise;
    if (!e || e.session_id !== value.sessionId || e.skill !== skill || e.material_id !== materialId ||
        e.level !== level || typeof e.question !== "string" || typeof e.instruction !== "string") return null;
    return { skill: "writing", sessionId: e.session_id, answer: value.answer, duration: value.duration, checkAfter,
      exercise: writingSnapshot(e) };
  } catch { return null; }
}

export function writingSnapshot(exercise: ExerciseResponse): ExerciseResponse {
  const { session_id, material_id, level, question, instruction, writing_task } = exercise;
  return { success: true, session_id, material_id, level, skill: "writing", question, instruction,
    options: null, passage: null, script: null,
    ...(writing_task && validPublicWritingTask(writing_task) && writing_task.material_id === material_id && writing_task.level === level
      ? { writing_task } : {}) };
}

export function storeEvaluationDraft(scope: string, draft: EvaluationDraft | null) {
  try {
    const key = draftPrefix + scope;
    if (draft) sessionStorage.setItem(key, JSON.stringify(draft));
    else sessionStorage.removeItem(key);
  } catch { /* Tab storage may be disabled; the mounted page retains its draft. */ }
}

export function updateEvaluationDraftDeadline(scope: string, checkAfter: number) {
  try {
    const key = draftPrefix + scope;
    const saved = sessionStorage.getItem(key);
    // A late response must not recreate a draft cleared during sign-out.
    if (saved) sessionStorage.setItem(key, JSON.stringify({ ...JSON.parse(saved), checkAfter }));
  } catch { /* The active page still enforces the delay. */ }
}

export function clearEvaluationDrafts() {
  try {
    for (let index = sessionStorage.length - 1; index >= 0; index--) {
      const key = sessionStorage.key(index);
      if (key?.startsWith(draftPrefix)) sessionStorage.removeItem(key);
    }
  } catch { /* Tab storage may be unavailable. */ }
}
