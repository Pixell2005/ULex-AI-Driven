import { authenticatedFetch, type ExerciseResponse, type EvaluateResponse, type EvaluationRequestOptions } from "./backend";
import { validReview } from "./review";
import { UserSafeError, safeError } from "./errors";

export interface PendingSpeaking extends ExerciseResponse {
  transcript: string | null;
  evaluation_state: "pending" | "generated";
}
const uuid = (v: unknown): v is string => typeof v === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
const text = (v: unknown, limit: number): v is string => typeof v === "string" && !!v.trim() && v.length <= limit;

export async function getPendingSpeaking(materialId: string, signal?: AbortSignal): Promise<PendingSpeaking | null> {
  const response = await authenticatedFetch(`/api/ai/speaking/pending/${encodeURIComponent(materialId)}`, signal ? { signal, cache: "no-store" } : undefined);
  if (!response.ok) throw safeError(null, response.status);
  const value = await response.json();
  if (value?.success !== true || !("pending" in value)) throw new UserSafeError("TEMPORARY_SERVICE");
  if (value.pending === null) return null;
  const v = value.pending;
  const context = v?.speaking_context;
  if (!uuid(v?.session_id) || v.material_id !== materialId || v.skill !== "speaking" ||
      !["A1", "A2", "B1", "B2", "C1", "C2"].includes(v.level) ||
      !text(v.question, 1000) || !text(v.instruction, 500) ||
      !(v.evaluation_state === "generated" ? v.transcript === null : v.evaluation_state === "pending" && text(v.transcript, 10000)) ||
      (context !== null && !text(context?.text, 1200))) {
    throw new UserSafeError("TEMPORARY_SERVICE");
  }
  // Explicit projection: no private envelope/receipt/metadata reaches UI state.
  return { success: true, session_id: v.session_id, material_id: materialId, skill: "speaking", level: v.level,
    question: v.question, instruction: v.instruction, transcript: v.transcript, evaluation_state: v.evaluation_state,
    speaking_context: context === null ? null : { text: context.text,
      ...(context.kind === "MODEL_PARAPHRASE" ? { kind: "MODEL_PARAPHRASE" } : {}) },
    options: null, passage: null, script: null };
}

export async function startNewSpeaking(materialId: string, expectedSessionId: string | null, actionId: string): Promise<string> {
  const response = await authenticatedFetch(`/api/ai/speaking/start-new/${encodeURIComponent(materialId)}`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_session_id: expectedSessionId, action_id: actionId }),
  });
  if (!response.ok) throw safeError(await response.json().catch(() => null), response.status, response.headers?.get("Retry-After"));
  const value = await response.json();
  if (value?.success !== true || !uuid(value.action_id)) throw new UserSafeError("TEMPORARY_SERVICE");
  return value.action_id;
}

export async function evaluateResumedSpeaking(sessionId: string, receipt: string, options?: EvaluationRequestOptions): Promise<EvaluateResponse> {
  const headers = new Headers({ "Content-Type": "application/json" });
  const init: RequestInit = { method: "POST", headers, body: JSON.stringify({ transcription_receipt: receipt }) };
  if (options?.signal) init.signal = options.signal;
  if (options?.retryTicket) headers.set("X-Evaluation-Retry", options.retryTicket);
  const response = await authenticatedFetch(`/api/ai/evaluate/speaking-resume/${encodeURIComponent(sessionId)}`, init);
  if (!response.ok) throw safeError(await response.json().catch(() => null), response.status, response.headers?.get("Retry-After"));
  const v = await response.json();
  if (v?.success !== true || v.session_id !== sessionId || v.skill !== "speaking" || !Number.isInteger(v.score) ||
      v.score < 0 || v.score > 100 || typeof v.feedback !== "string" ||
      ![v.strengths, v.improvements].every(x => x === null || (Array.isArray(x) && x.every(y => typeof y === "string"))) ||
      !(v.score_breakdown === null || (typeof v.score_breakdown === "object" && !Array.isArray(v.score_breakdown) &&
        Object.values(v.score_breakdown).every(x => Number.isInteger(x) && (x as number) >= 0 && (x as number) <= 100)))) {
    throw new UserSafeError("TEMPORARY_SERVICE");
  }
  return { success: true, session_id: sessionId, skill: "speaking", score: v.score, feedback: v.feedback,
    strengths: v.strengths, improvements: v.improvements, score_breakdown: v.score_breakdown,
    review: validReview(v.review) ? v.review : null };
}


// Fresh starts deliberately do not discover or expose pending Student work.
export async function prepareFreshSpeaking(materialId: string, actionId: string): Promise<string> {
  const response = await authenticatedFetch(`/api/ai/speaking/start-new/${encodeURIComponent(materialId)}`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action_id: actionId, fresh: true }),
  });
  if (!response.ok) throw safeError(await response.json().catch(() => null), response.status, response.headers?.get("Retry-After"));
  const value = await response.json();
  if (value?.success !== true || !uuid(value.action_id)) throw new UserSafeError("TEMPORARY_SERVICE");
  return value.action_id;
}

export async function abandonSpeaking(sessionId: string): Promise<void> {
  const response = await authenticatedFetch(`/api/ai/speaking/abandon/${encodeURIComponent(sessionId)}`, { method: "POST" });
  if (!response.ok) throw safeError(null, response.status);
  const value = await response.json();
  if (value?.success !== true) throw new UserSafeError("TEMPORARY_SERVICE");
}

// Mount-local owner of one fresh start; StrictMode/retry shares only this promise.
export function freshSpeakingAction() {
  let pending: Promise<string> | undefined;
  const action = crypto.randomUUID();
  return (materialId: string) => {
    if (!pending) {
      pending = prepareFreshSpeaking(materialId, action);
      pending.catch(() => { pending = undefined; });
    }
    return pending;
  };
}
