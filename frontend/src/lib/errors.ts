export type ErrorCode = "ACTION_REQUIRED" | "ACCESS_DENIED" | "NOT_FOUND" | "VALIDATION" | "TEMPORARY_SERVICE" | "NETWORK" | "TIMEOUT"
  | "GENERATION_REJECTED" | "EVALUATION_BUSY" | "EVALUATION_UNCERTAIN" | "EVALUATION_RETRY_REQUIRED" | "EVALUATION_UNAVAILABLE" | "EVALUATION_CONFLICT";
const messages: Record<ErrorCode, string> = {
  ACTION_REQUIRED: "Your English level has not been assigned yet. Please contact your administrator before starting practice.",
  ACCESS_DENIED: "You do not have permission to access this resource.",
  NOT_FOUND: "This item is no longer available.",
  VALIDATION: "Please check the information and try again.",
  GENERATION_REJECTED: "Could not prepare a valid exercise from this material. Start a new practice or ask your teacher to check the material.",
  TEMPORARY_SERVICE: "We couldn't complete this right now. Please try again.",
  NETWORK: "Unable to connect. Check your connection and try again.",
  TIMEOUT: "This is taking longer than expected. Please try again.",
  EVALUATION_BUSY: "Your evaluation is still being processed.",
  EVALUATION_UNCERTAIN: "We could not confirm whether your evaluation was saved.",
  EVALUATION_RETRY_REQUIRED: "Check evaluation status before trying again.",
  EVALUATION_UNAVAILABLE: "Evaluation status is temporarily unavailable.",
  EVALUATION_CONFLICT: "This submission could not be confirmed for the current exercise.",
};
export class UserSafeError extends Error {
  constructor(public code: ErrorCode, public status?: number, message = messages[code], public readonly retryAfterMs?: number) { super(message); }
}
export const evaluationWaitMs = 5000;

function retryDelay(value?: string | null): number {
  if (value && /^\d+$/.test(value)) {
    const milliseconds = Number(value) * 1000;
    if (Number.isSafeInteger(milliseconds) && milliseconds <= 2147483647) return milliseconds;
  }
  return evaluationWaitMs;
}

// Output is always our own text, never an upstream diagnostic or URL.
export function safeError(error: unknown, status?: number, retryAfter?: string | null): UserSafeError {
  if (error instanceof UserSafeError) return error;
  const value = error as { message?: unknown; code?: unknown; detail?: unknown } | null;
  status ??= typeof (value as any)?.status === "number" ? (value as any).status : undefined;
  const detail = value?.detail;
  const backendCode = typeof (detail as any)?.code === "string" ? (detail as any).code : value?.code;
  if (status === 409 && backendCode === "evaluation_in_progress") return new UserSafeError("EVALUATION_BUSY", status, undefined, retryDelay(retryAfter));
  if (status === 409 && backendCode === "evaluation_recovery_required") return new UserSafeError("EVALUATION_UNCERTAIN", status);
  if (status === 409 && backendCode === "evaluation_retry_required") return new UserSafeError("EVALUATION_RETRY_REQUIRED", status);
  if (status === 422 && backendCode === "speaking_feedback_retryable") return new UserSafeError("EVALUATION_RETRY_REQUIRED", status, "Speaking feedback could not be verified. Your transcript is saved. Check evaluation status to retry.");
  if (status === 422 && backendCode === "generation_invalid") {
    const reason = (detail as { reason_code?: unknown })?.reason_code;
    switch (reason) {
      case "CEFR_TOO_EASY": return new UserSafeError("GENERATION_REJECTED", status, "The draft was too easy for your current level. Start a new practice or ask your teacher for suitable material.");
      case "CEFR_TOO_HARD": return new UserSafeError("GENERATION_REJECTED", status, "The draft was too difficult for your current level. Start a new practice or ask your teacher for suitable material.");
      case "CEFR_MISMATCH": return new UserSafeError("GENERATION_REJECTED", status, "The draft did not match your current level. Start a new practice or ask your teacher to check the material.");
      case "EVIDENCE_NOT_IN_PASSAGE": return new UserSafeError("GENERATION_REJECTED", status, "A Reading answer could not be supported by the displayed passage. Please start a new practice.");
      case "SCRIPT_INCOMPLETE_SENTENCE": return new UserSafeError("GENERATION_REJECTED", status, "The Listening script ended before it was complete. Please start a new practice.");
      case "SCRIPT_DIALOGUE_FORMAT": return new UserSafeError("GENERATION_REJECTED", status, "The Listening dialogue could not be prepared for audio. Please start a new practice.");
      case "QUESTION_REPAIR_FAILED": return new UserSafeError("GENERATION_REJECTED", status, "The replacement questions could not be verified. Please start a new practice.");
      default: return new UserSafeError("GENERATION_REJECTED", status);
    }
  }
  if (status === 409 && backendCode === "evaluation_context_changed") return new UserSafeError("EVALUATION_CONFLICT", status);
  if (status === 503 && backendCode === "evaluation_coordination_unavailable") return new UserSafeError("EVALUATION_UNAVAILABLE", status);
  if (status === 503 && backendCode === "panelist_saved_only") return new UserSafeError("TEMPORARY_SERVICE", status, "This demo only supports saved results. Open History to view completed practice.");
  if (status === 503 && backendCode === "staging_feature_disabled") return new UserSafeError("TEMPORARY_SERVICE", status, "AI provider actions are disabled in Full Staging.");
  if (status === 503 && backendCode === "staging_email_blocked") return new UserSafeError("TEMPORARY_SERVICE", status, "Staging email and account setup require separate approval.");
  if (status === 409 && backendCode === "generation_in_progress") return new UserSafeError("VALIDATION", status, "This exercise is already being prepared. Wait, then retry this same practice.");
  if (status === 409 && backendCode === "speaking_generation_recovery_required") return new UserSafeError("VALIDATION", status, "Speaking generation needs recovery. Check History for a saved result or contact support before starting another attempt.");
  if (status === 409 && backendCode === "speaking_generation_pending") return new UserSafeError("VALIDATION", status, "An unfinished Speaking practice exists. Choose Resume or Start New.");
  if (status === 409 && backendCode === "generation_recovery_required") return new UserSafeError("GENERATION_REJECTED", status, "This attempt cannot safely generate again. Check History, or return to Practice and explicitly start a new exercise.");
  if ((status === 503 || status === 504) && ["generation_coordination_unavailable", "generation_claim_lost", "generation_deadline"].includes(backendCode as string)) return new UserSafeError("TEMPORARY_SERVICE", status, "This attempt stopped safely. Check History, then retry the same practice to check its status. A new exercise must be started explicitly.");
  const message = typeof detail === "string" ? detail : typeof (detail as any)?.message === "string" ? (detail as any).message : typeof value?.message === "string" ? value.message : "";
  if (/writing assessment could not be completed reliably/i.test(message)) return new UserSafeError("TEMPORARY_SERVICE", status, "Your Writing evaluation could not be completed reliably. Your text is still here; please retry when you are ready.");
  if (/level.*(?:assign|missing)|cefr.*(?:assign|missing)/i.test(message)) return new UserSafeError("ACTION_REQUIRED", status);
  if (/class.*(?:full|capacity)|capacity.*class/i.test(message)) return new UserSafeError("VALIDATION", status, "This class is full. Please choose another class.");
  if (/nim.*(?:use|duplicate)|identifier.*(?:use|duplicate)/i.test(message)) return new UserSafeError("VALIDATION", status, "This Student identifier is already in use.");
  if (/already.*complet|completed.*different/i.test(message)) return new UserSafeError("VALIDATION", status, "This practice is already completed. Open the saved result; a different submission cannot replace it.");
  if (/no speech.*detect/i.test(message)) return new UserSafeError("VALIDATION", status, "No speech was detected. Please record your answer again.");
  if (/pending.*cleanup|cleanup.*pending/i.test(message)) return new UserSafeError("VALIDATION", status, "Material cleanup is pending. Reload and retry cleanup.");
  if (/practice history.*cannot.*delet|material.*used.*practice history/i.test(message)) return new UserSafeError("VALIDATION", status, "This material is used in practice history. Archive it instead.");
  if (status === 409 && message === "This material is archived. Choose another material.") return new UserSafeError("VALIDATION", status, "This material is archived. Choose another material.");
  if (status === 409 && message === "This class is archived. Choose another material.") return new UserSafeError("VALIDATION", status, "This class is archived. Choose another material.");
  if (status === 409 && message === "This chapter is archived. Choose another material.") return new UserSafeError("VALIDATION", status, "This chapter is archived. Choose another material.");
  if (status === 409 && message === "Restore the chapter before uploading materials.") return new UserSafeError("VALIDATION", status, "Restore the chapter before uploading materials.");
  if (status === 409 && message === "Registration already changed or has an existing approval attempt. Reload before retrying.") {
    return new UserSafeError("VALIDATION", status, message);
  }
  if (/reload before retry|could not be confirmed|review incomplete|approval.*not.*confirm|registration status update failed/i.test(message)) return new UserSafeError("TEMPORARY_SERVICE", status, "The change could not be confirmed. Reload before retrying.");
  if (status === 401 || status === 403 || /authentication required|unauthorized|forbidden|session.*expired|admin.*required|not.*active|permission|access denied/i.test(message)) return new UserSafeError("ACCESS_DENIED", status);
  if (status === 404) return new UserSafeError("NOT_FOUND", status);
  if (status !== undefined && status >= 400 && status < 429) return new UserSafeError("VALIDATION", status);
  if (error instanceof TypeError) return new UserSafeError("NETWORK", status);
  return new UserSafeError("TEMPORARY_SERVICE", status);
}
export const userError = (error: unknown): string => safeError(error).message;
