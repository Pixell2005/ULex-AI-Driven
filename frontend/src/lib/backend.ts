/**
 * ULex — FastAPI backend client helper.
 *
 * Mirrors the pattern of src/lib/supabase.ts.
 * The backend URL is read from VITE_BACKEND_URL (never hardcoded).
 * The OpenAI API key lives only on the server — it is never sent here.
 */

import { UserSafeError, safeError } from "./errors";
import { validReview } from "./review";
import { validPublicWritingTask } from "./writing-task-validation";
import { speakingSavedData } from "./speaking-review";
import { listeningReviewData } from "./listening-evidence";
import { supabase } from "./supabase";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL as string;

if (!BACKEND_URL) {
  throw new Error("Missing environment variable: VITE_BACKEND_URL");
}

// ── Types ─────────────────────────────────────────────────────────────────────

export interface AITestRequest {
  topic: string;
  level: string;
}

export interface AITestResponse {
  success: boolean;
  model: string;
  question: string;
}

export interface ExerciseRequest {
  action_id: string;
  material_id: string;
  level: string;
  skill: string;
}

export interface ExerciseQuestion {
  question_index: number;
  question: string;
  options: string[];
}

export interface ExerciseResponse {
  reading_task?: { version: 1; kind: "MODEL_PARAPHRASE"; objective: string };
  writing_task?: import("./writing-v3").WritingTask;
  success: boolean;
  /** practice_sessions row created by the backend for this exercise. */
  session_id: string;
  material_id: string;
  level: string;
  skill: string;
  instruction: string;
  question: string;
  options: string[] | null;
  passage: string | null;
  script: string | null;
  questions?: ExerciseQuestion[];
  speaking_context?: { text: string; kind?: "MODEL_PARAPHRASE" } | null;
}

// ── Shared fetch helpers ──────────────────────────────────────────────────────

/**
 * fetch() against the FastAPI backend with the current Supabase session's
 * access token as `Authorization: Bearer <token>`.
 *
 * - The session is read at request time (Supabase handles refresh); nothing is cached.
 * - With no session, throws "Authentication required" and sends NO request.
 * - Content-Type is never set here, so FormData keeps its multipart boundary.
 * - The token is never logged or included in error messages.
 */
export async function authenticatedFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const controller = new AbortController();
  const timeout = /^\/api\/ai\/(exercise|evaluate|transcribe|tts)/.test(path) ? 240000 : 30000;
  let timer: ReturnType<typeof setTimeout>;
  let cancel: () => void = () => {};
  const deadline = new Promise<never>((_, reject) => {
    timer = setTimeout(() => { controller.abort(); reject(new UserSafeError("TIMEOUT")); }, timeout);
    cancel = () => { controller.abort(); reject(new UserSafeError("NETWORK")); };
    if (init.signal?.aborted) cancel();
    else init.signal?.addEventListener("abort", cancel, { once: true });
  });
  try {
    return await Promise.race([deadline, (async () => {
      const { data, error } = await supabase.auth.getSession();
      if (controller.signal.aborted) throw new UserSafeError("TIMEOUT");
      const accessToken = data?.session?.access_token;
      if (error || !accessToken) throw new UserSafeError("ACCESS_DENIED");
      const headers = new Headers(init.headers);
      headers.set("Authorization", `Bearer ${accessToken}`);
      const response = await fetch(`${BACKEND_URL}${path}`, { ...init, headers, signal: controller.signal });
      // Deadline covers body consumption as well as headers/session retrieval.
      const bytes = await response.arrayBuffer();
      return new Response(response.status === 204 ? null : bytes, { status: response.status, statusText: response.statusText, headers: response.headers });
    })()]);
  } catch (error) { throw safeError(error instanceof UserSafeError ? error : new TypeError("Network failure")); }
  finally { clearTimeout(timer!); init.signal?.removeEventListener("abort", cancel); }
}

function _jsonInit(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

const object = (v: any) => v && typeof v === "object" && !Array.isArray(v);
const text = (v: any) => typeof v === "string" && !!v.trim();
const strings = (v: any) => v === null || (Array.isArray(v) && v.every((x: any) => typeof x === "string"));
const skills = ["reading", "writing", "listening", "speaking"];
const invalid = () => new UserSafeError("TEMPORARY_SERVICE", undefined, "The response could not be confirmed. Reload before retrying.");
async function _handleJson<T>(res: Response, guard: (v: any) => boolean = v => object(v) && v.success === true): Promise<T> {
  let value: any;
  try { value = await res.json(); } catch { throw res.ok ? invalid() : safeError(null, res.status); }
  if (!res.ok) throw safeError(value, res.status, res.headers?.get("Retry-After"));
  if (!guard(value)) throw invalid();
  return value as T;
}
function exerciseShape(v: any): boolean {
  if (!object(v) || "correct_index" in v || v.success !== true || !["session_id", "material_id", "level", "instruction"].every(k => text(v[k])) || !skills.includes(v.skill)) return false;
  if (v.skill === "speaking") return text(v.question) && (v.speaking_context == null ||
    (object(v.speaking_context) && Object.keys(v.speaking_context).every(k => ["text", "kind"].includes(k)) &&
      (v.speaking_context.kind === undefined || v.speaking_context.kind === "MODEL_PARAPHRASE") &&
      text(v.speaking_context.text) && Array.from(v.speaking_context.text).length <= 1200));
  if (v.skill === "writing") return text(v.question) && (v.writing_task == null ||
    (validPublicWritingTask(v.writing_task) && v.writing_task.material_id === v.material_id && v.writing_task.level === v.level &&
      v.question === v.writing_task.objective + "\n\nRequirements:\n" + v.writing_task.requirements.map((r: any, i: number) => `${i + 1}. ${r.text}`).join("\n")));
  return Array.isArray(v.questions) && v.questions.length === 5 && v.questions.every((q: any, i: number) => object(q) && q.question_index === i && text(q.question) && Array.isArray(q.options) && q.options.length === 4 && q.options.every(text) && new Set(q.options).size === 4 && !("correct_index" in q)) &&
    (v.skill === "reading" ? text(v.passage) && (v.reading_task == null ||
      (object(v.reading_task) && Object.keys(v.reading_task).length === 3 && v.reading_task.version === 1 &&
        v.reading_task.kind === "MODEL_PARAPHRASE" && text(v.reading_task.objective) && Array.from(v.reading_task.objective).length <= 400)) : v.script === null);
}
function evaluationShape(v: any): boolean {
  return object(v) && v.success === true && text(v.session_id) && skills.includes(v.skill) && Number.isInteger(v.score) && v.score >= 0 && v.score <= 100 && typeof v.feedback === "string" && strings(v.strengths) && strings(v.improvements) &&
    (v.score_breakdown === null || (object(v.score_breakdown) && Object.values(v.score_breakdown).every(x => Number.isInteger(x) && (x as number) >= 0 && (x as number) <= 100)));
}
const writingCriteria = ["content", "grammar", "vocabulary", "organization"];
function writingFamily(review: any): boolean {
  return object(review) && (review.skill === "writing" || [2, 3, 4, 5].includes(review.version) ||
    (review.version === 1 && review.basis === "Submitted writing text"));
}
function writingBasic(data: EvaluateResponse): EvaluateResponse {
  return { success: true, session_id: data.session_id, skill: "writing", score: data.score,
    feedback: "Detailed Writing assessment could not be confirmed. Please reload the saved result.",
    strengths: [], improvements: [], score_breakdown: null, review: null };
}
async function evaluationResponse(res: Response, expectedSession: string): Promise<EvaluateResponse> {
  const data = listeningReviewData(await _handleJson<EvaluateResponse>(res, evaluationShape));
  // A Writing review cannot be relabelled as another skill. Legacy v1 has no
  // universal skill tag; only its explicit Writing basis identifies that family.
  if (writingFamily(data.review) && data.skill !== "writing") throw invalid();
  if (data.skill === "writing") {
    if (data.session_id !== expectedSession) throw invalid();
    if (data.review == null) {
      // B1 basic-only results are legitimate; a breakdown without detail cannot
      // be corroborated here. Never reconstruct it from another source.
      return data.score_breakdown === null ? { ...data, review: null } : writingBasic(data);
    }
    if (!validReview(data.review)) return writingBasic(data);
    const review = data.review;
    const modern = [3, 4, 5].includes(review.version);
    const assessment = review.version === 5 ? review.ai_assessment : review.assessment;
    const scores = modern ? assessment?.score_breakdown : review.criteria_reviews &&
      Object.fromEntries(review.criteria_reviews.map(row => [row.criterion, row.score]));
    const breakdown = data.score_breakdown;
    const matchingBreakdown = breakdown !== null && Object.keys(breakdown).length === 4 &&
      writingCriteria.every(name => Object.prototype.hasOwnProperty.call(breakdown, name) && breakdown[name] === scores?.[name]);
    // v3 owns its supplied total. v4/v5 aggregation remains in their existing
    // validators. Legacy v1/v2 have no Review total: never invent an aggregate.
    if (modern ? data.score !== assessment?.score || !matchingBreakdown
      : !review.criteria_reviews || (breakdown !== null && !matchingBreakdown)) return writingBasic(data);
    return data;
  }
  const assessment = data.review?.version === 5 ? data.review.ai_assessment : data.review?.assessment;
  if (!validReview(data.review) || ([4, 5].includes(data.review?.version ?? 0) && (data.score !== assessment?.score || (Object.keys(data.score_breakdown ?? {}).length !== 4 || ["content", "grammar", "vocabulary", "organization"].some(k => data.score_breakdown?.[k] !== assessment?.score_breakdown[k]))))) {
    if (data.skill === "writing" && ([3, 4, 5].includes((data.review as any)?.version) || data.review?.ai_assessment)) {
      data.feedback = "Detailed Writing assessment could not be confirmed. Please reload the saved result.";
      data.strengths = []; data.improvements = [];
    }
    data.review = null;
  }
  return data;
}
// ── Public API ────────────────────────────────────────────────────────────────

/**
 * POST /api/ai/test
 * Asks the backend to generate one practice question for the given topic + CEFR level.
 * Throws an Error with a human-readable message on any failure.
 */
export async function testAIQuestion(body: AITestRequest): Promise<AITestResponse> {
  const res = await authenticatedFetch("/api/ai/test", _jsonInit(body));
  return _handleJson<AITestResponse>(res);
}

/**
 * POST /api/ai/exercise
 * Generates one structured CEFR-aligned exercise from a real PDF material.
 * The OpenAI API key never reaches the browser.
 * Throws an Error with a human-readable message on any failure.
 */
export async function generateExercise(body: ExerciseRequest): Promise<ExerciseResponse> {
  const res = await authenticatedFetch("/api/ai/exercise", _jsonInit(body));
  return _handleJson<ExerciseResponse>(res, exerciseShape);
}

export interface EvaluateRequest {
  session_id: string;
  /** Writing text; optional Speaking compatibility assertion, never authority. */
  answer?: string;
  /** Optional submit-time metadata stored on the same practice_sessions row. */
  duration_seconds?: number;
  answers?: Record<string, unknown>;
  transcription_receipt?: string;
}

export interface EvaluateResponse {
  success: boolean;
  session_id: string;
  skill: string;
  score: number;
  feedback: string;
  strengths: string[] | null;
  improvements: string[] | null;
  score_breakdown: Record<string, number> | null;
  review?: LearningReview | null;
  writing_corrections?: unknown;
  writing_corrections_notice?: string | null;
  speaking_context?: import("./speaking-review").SpeakingReviewContext | null;
  speaking_corrections?: unknown;
  speaking_corrections_notice?: string | null;
  listening_context?: { version: 1; objective: string; level: string; audio_review_available: boolean } | null;
  reading_context?: { version: 1; kind: "MODEL_PARAPHRASE"; objective: string; passage: string; level: string } | null;
}

export interface LearningReview {
  version: 1 | 2 | 3 | 4 | 5;
  ai_assessment?: import("./writing-ai-first").AIAssessment;
  rubric_id?: string;
  score_explanations?: import("./writing-v4").ScoreExplanation[];
  task?: import("./writing-v3").WritingTask;
  answer_text?: string;
  assessment?: import("./writing-v3").WritingAssessment;
  skill?: "writing";
  task_reference?: string;
  answer_word_count?: number;
  correct_count?: number;
  total_questions?: number;
  transcript?: string | null;
  question_reviews?: {
    question_index: number; question: string; selected_option: number;
    selected_answer: string; correct_answer: string; is_correct: boolean;
    explanation: string; evidence: string | null; tip: string | null;
    legacy_review?: boolean;
    listening_native?: boolean;
    question_type?: string;
    selected_explanation?: string | null;
    question_id?: string;
    reading_evidence?: unknown;
    listening_evidence?: unknown;
  }[];
  criteria_reviews?: {
    criterion: string; score: number; what_was_good: string; issue: string | null;
    evidence_from_student_answer: string | null; correction: string | null;
    explanation: string; improved_example: string | null; practice_tip: string;
    feedback_mode?: "NO_ISSUE" | "LOCAL_CORRECTION" | "DEVELOPMENTAL_FEEDBACK";
    development_kind?: string | null;
    guidance?: string | null;
    hypothetical_example?: string | null;
  }[];
  improved_version?: string | null;
  basis?: string;
}

export async function getPracticeReview(sessionId: string): Promise<EvaluateResponse> {
  const res = await authenticatedFetch(`/api/ai/review/${encodeURIComponent(sessionId)}`);
  const data = await evaluationResponse(res, sessionId);
  return data.skill === "speaking" ? speakingSavedData(data) : data;
}

export type AccountRole = "student" | "teacher";
const accountPath = (role: AccountRole, id: string) => `/api/admin/accounts/${role}/${encodeURIComponent(id)}`;
export async function editAdminAccount(role: AccountRole, id: string, fields: { name: string; phone: string | null; nim?: string }) {
  return _handleJson(await authenticatedFetch(accountPath(role, id), { ..._jsonInit(fields), method: "PATCH" }));
}
export async function setInitialLevel(id: string, level: string) {
  return _handleJson(await authenticatedFetch(`${accountPath("student", id)}/initial-level`, _jsonInit({ level })));
}
export async function setAdminAccountStatus(role: AccountRole, id: string, status: "Active" | "Needs Attention") {
  return _handleJson(await authenticatedFetch(`${accountPath(role, id)}/status`, _jsonInit({ status })));
}
export async function resetAdminAccountPassword(role: AccountRole, id: string) {
  return _handleJson(await authenticatedFetch(`${accountPath(role, id)}/password-reset`, { method: "POST" }));
}
export async function changeStudentEnrollment(id: string, classId: string, remove = false) {
  return _handleJson(await authenticatedFetch(`${accountPath("student", id)}/classes/${encodeURIComponent(classId)}`, { method: remove ? "DELETE" : "PUT" }));
}

/**
 * POST /api/ai/evaluate
 * Evaluates a submitted answer for an existing practice session.
 * Score is always computed server-side — correct_index is never sent to the browser.
 * Throws an Error with a human-readable message on any failure.
 */
export interface EvaluationRequestOptions {
  signal?: AbortSignal;
  retryTicket?: string;
}

export async function evaluateExercise(body: EvaluateRequest, options?: EvaluationRequestOptions): Promise<EvaluateResponse> {
  const init = _jsonInit(body);
  if (options?.signal) init.signal = options.signal;
  if (options?.retryTicket) {
    const headers = new Headers(init.headers);
    headers.set("X-Evaluation-Retry", options.retryTicket);
    init.headers = headers;
  }
  const res = await authenticatedFetch("/api/ai/evaluate", init);
  return evaluationResponse(res, body.session_id);
}

export interface TranscribeResponse {
  success: boolean;
  session_id: string;
  transcript: string | null;
  receipt: string | null;
  version: number;
  completed: boolean;
}

function validTranscription(value: unknown, sessionId: string) {
  if (!object(value)) return false;
  const v = value as Partial<TranscribeResponse>;
  return v.success === true && v.session_id === sessionId && typeof v.completed === "boolean" &&
    ((v.version === 0 && v.transcript === null && v.receipt === null) ||
      (typeof v.version === "number" && Number.isInteger(v.version) && v.version > 0 && v.version <= 1000 &&
       typeof v.receipt === "string" && text(v.receipt) && typeof v.transcript === "string" && text(v.transcript) &&
       !/^\(?no speech detected\)?$/i.test(v.transcript.trim())));
}

export async function getSpeakingTranscript(sessionId: string, signal?: AbortSignal): Promise<TranscribeResponse> {
  return _handleJson<TranscribeResponse>(await authenticatedFetch(`/api/ai/transcribe/session/${encodeURIComponent(sessionId)}`, signal ? { cache: "no-store", signal } : undefined),
    v => validTranscription(v, sessionId));
}

/**
 * POST /api/ai/transcribe
 * Sends an audio Blob to the backend for Whisper transcription.
 * Uses multipart/form-data — never application/json.
 * The OpenAI API key stays server-side only.
 * Throws an Error with a human-readable message on any failure.
 */
export async function transcribeAudio(audioBlob: Blob, sessionId: string, requestId: string,
  expectedReceipt: string | null = null, filename = "recording.webm", signal?: AbortSignal): Promise<TranscribeResponse> {
  const form = new FormData();
  form.append("audio", audioBlob, filename);
  form.append("session_id", sessionId);
  form.append("request_id", requestId);
  if (expectedReceipt) form.append("expected_receipt", expectedReceipt);

  const res = await authenticatedFetch("/api/ai/transcribe", {
    method: "POST",
    body: form,
    signal,
    // Do NOT set Content-Type — browser sets it with the correct boundary automatically.
  });

  return _handleJson<TranscribeResponse>(res, v => validTranscription(v, sessionId) && object(v) && text(v.receipt) && text(v.transcript));
}

/**
 * POST /api/ai/tts
 * Converts a listening script to MP3 audio using OpenAI TTS on the backend.
 * Returns the raw audio as a Blob (audio/mpeg) — NOT JSON.
 * The OpenAI API key stays server-side only; it never reaches the browser.
 *
 * Usage:
 *   const blob = await generateTTS({ text: script, level: "B1" });
 *   const url  = URL.createObjectURL(blob);
 *   // ...
 *   URL.revokeObjectURL(url); // call when done to avoid memory leaks
 *
 * Throws an Error with a human-readable message on any failure.
 */
export async function generateTTS(body: { text: string; level: string }): Promise<Blob> {
  const res = await authenticatedFetch("/api/ai/tts", _jsonInit(body));

  return audioResponse(res);
}

/** Fetch Listening audio by owned session; the script never enters application state. */
export async function generateSessionAudio(sessionId: string): Promise<Blob> {
  const res = await authenticatedFetch(`/api/ai/tts/session/${sessionId}`, { method: "POST" });
  return audioResponse(res);
}

async function audioResponse(res: Response): Promise<Blob> {
  if (!res.ok) { await _handleJson(res); throw invalid(); }
  const blob = await res.blob();
  const bytes = new Uint8Array(await blob.arrayBuffer());
  if (!blob.type.startsWith("audio/mpeg") || bytes.length < 10 || !(bytes[0] === 73 && bytes[1] === 68 && bytes[2] === 51 && [2,3,4].includes(bytes[3]) && bytes.slice(6,10).every(x => x < 128) || bytes[0] === 255 && (bytes[1] & 224) === 224 && (bytes[1] & 6) !== 0)) throw new UserSafeError("TEMPORARY_SERVICE", undefined, "Audio could not be prepared right now. Please try again.");
  return blob;
}

// ── Signed URL helpers (Phase 16A.2) ──────────────────────────────────────────

interface SignedUrlResponse {
  url: string;
  expires_in: number;
}

/**
 * GET /api/materials/{id}/download-url
 * Fetches a short-lived signed URL for a private material PDF.
 */
export async function getMaterialDownloadUrl(materialId: string): Promise<string> {
  const res = await authenticatedFetch(`/api/materials/${materialId}/download-url`);
  const data = await _handleJson<SignedUrlResponse>(res, v => object(v) && text(v.url) && /^https?:\/\//.test(v.url) && Number.isInteger(v.expires_in) && v.expires_in > 0);
  return data.url;
}

export async function uploadMaterial(form: FormData): Promise<void> {
  const res = await authenticatedFetch("/api/materials", { method: "POST", body: form });
  await _handleJson(res, v => object(v) && text(v.id));
}

export async function deleteMaterial(materialId: string): Promise<void> {
  const res = await authenticatedFetch(`/api/materials/${materialId}`, { method: "DELETE" });
  await _handleJson(res);
}

/**
 * GET /api/storage/proof/{registrationId}
 * Fetches a short-lived signed URL for a private payment proof image.
 * Admin-only.
 */
export async function getPaymentProofUrl(registrationId: string): Promise<string> {
  const res = await authenticatedFetch(`/api/storage/proof/${registrationId}`);
  const data = await _handleJson<SignedUrlResponse>(res, v => object(v) && text(v.url) && /^https?:\/\//.test(v.url) && Number.isInteger(v.expires_in) && v.expires_in > 0);
  return data.url;
}

export async function reviewLevelRecommendation(id: string, decision: "approve" | "reject", reason?: string) {
  const res = await authenticatedFetch(
    `/api/admin/recommendations/${id}/review`,
    _jsonInit(decision === "reject" ? { decision, reason } : { decision }),
  );
  const data = await _handleJson<{ success: boolean; id: string; status: string; cefr_level: string | null }>(res);
  if (data.success !== true || data.id !== id || data.status !== (decision === "approve" ? "Approved" : "Rejected")) {
    throw invalid();
  }
  return data;
}

export type TeacherAIReviewStatus = "valid" | "needs_revision";

export interface TeacherAIReviewDecision {
  status: TeacherAIReviewStatus;
  notes: string | null;
  reviewed_at: string;
}

export interface TeacherAIReviewSummary {
  session_id: string;
  student_id: string;
  material_id: string;
  material_title: string;
  class_name: string;
  skill: "reading" | "listening" | "writing" | "speaking";
  level: string | null;
  created_at: string;
  score: number;
  review: TeacherAIReviewDecision | null;
}

export interface TeacherAIReviewDetail extends TeacherAIReviewSummary {
  student_name: string;
  source_text: string | null;
  prompt: string | null;
  answer: string | null;
  questions: (ExerciseQuestion & { correct_index: number | null; student_index: number | null })[];
  feedback: string | null;
  strengths: string[];
  improvements: string[];
  score_breakdown: Record<string, number>;
}

const nullableString = (value: unknown) => value === null || typeof value === "string";
const percent = (value: unknown) => typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 100;
const dateString = (value: unknown) => typeof value === "string" && Number.isFinite(Date.parse(value));

function reviewDecisionShape(value: any): boolean {
  return object(value) && (value.status === "valid" || value.status === "needs_revision")
    && nullableString(value.notes) && dateString(value.reviewed_at);
}

function teacherReviewSummaryShape(value: any): boolean {
  return object(value)
    && [value.session_id, value.student_id, value.material_id].every(text)
    && typeof value.material_title === "string" && typeof value.class_name === "string"
    && skills.includes(value.skill) && nullableString(value.level)
    && dateString(value.created_at) && percent(value.score)
    && (value.review === null || reviewDecisionShape(value.review));
}

function teacherReviewQuestionShape(value: any): boolean {
  if (!object(value) || !Number.isInteger(value.question_index) || value.question_index < 0
      || typeof value.question !== "string" || !Array.isArray(value.options) || !strings(value.options)) return false;
  return [value.correct_index, value.student_index].every((index: any) =>
    index === null || (Number.isInteger(index) && index >= 0 && index < value.options.length));
}

export async function listTeacherAIReviews(studentId: string, offset: number, signal?: AbortSignal) {
  const res = await authenticatedFetch(
    "/api/teacher/students/" + encodeURIComponent(studentId) + "/ai-reviews?offset=" + offset,
    { cache: "no-store", signal },
  );
  return _handleJson<{ items: TeacherAIReviewSummary[]; has_more: boolean }>(res, value =>
    object(value) && Array.isArray(value.items) && typeof value.has_more === "boolean"
    && value.items.every((item: any) => teacherReviewSummaryShape(item) && item.student_id === studentId));
}

export async function getTeacherAIReview(studentId: string, sessionId: string, signal?: AbortSignal) {
  const res = await authenticatedFetch("/api/teacher/ai-reviews/" + encodeURIComponent(sessionId), { cache: "no-store", signal });
  return _handleJson<TeacherAIReviewDetail>(res, value => teacherReviewSummaryShape(value)
    && value.student_id === studentId && value.session_id === sessionId && typeof value.student_name === "string"
    && [value.source_text, value.prompt, value.answer, value.feedback].every(nullableString)
    && Array.isArray(value.questions) && value.questions.every(teacherReviewQuestionShape)
    && Array.isArray(value.strengths) && strings(value.strengths)
    && Array.isArray(value.improvements) && strings(value.improvements)
    && object(value.score_breakdown) && Object.values(value.score_breakdown).every(percent));
}

export async function saveTeacherAIReview(sessionId: string, status: TeacherAIReviewStatus, notes: string | null, signal?: AbortSignal) {
  const res = await authenticatedFetch("/api/teacher/ai-reviews/" + encodeURIComponent(sessionId), {
    ..._jsonInit({ status, notes }), method: "PUT", signal,
  });
  return _handleJson<{ review: TeacherAIReviewDecision }>(res, value =>
    object(value) && reviewDecisionShape(value.review) && value.review.status === status && value.review.notes === notes);
}
