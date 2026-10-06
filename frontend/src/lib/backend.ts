/**
 * ULex — FastAPI backend client helper.
 *
 * Mirrors the pattern of src/lib/supabase.ts.
 * The backend URL is read from VITE_BACKEND_URL (never hardcoded).
 * The OpenAI API key lives only on the server — it is never sent here.
 */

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
  const { data, error } = await supabase.auth.getSession();
  const accessToken = data?.session?.access_token;
  if (error || !accessToken) {
    throw new Error("Authentication required");
  }

  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${accessToken}`);

  return fetch(`${BACKEND_URL}${path}`, { ...init, headers });
}

function _jsonInit(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

async function _handleJson<T>(res: Response): Promise<T> {

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const json = await res.json();
      detail = json?.detail ?? detail;
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(`Backend error ${res.status}: ${detail}`);
  }

  return res.json() as Promise<T>;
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
  return _handleJson<ExerciseResponse>(res);
}

export interface EvaluateRequest {
  session_id: string;
  /** Writing/Speaking text; legacy one-question objective compatibility. */
  answer?: string;
  /** Optional submit-time metadata stored on the same practice_sessions row. */
  duration_seconds?: number;
  answers?: Record<string, unknown>;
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
}

/**
 * POST /api/ai/evaluate
 * Evaluates a submitted answer for an existing practice session.
 * Score is always computed server-side — correct_index is never sent to the browser.
 * Throws an Error with a human-readable message on any failure.
 */
export async function evaluateExercise(body: EvaluateRequest): Promise<EvaluateResponse> {
  const res = await authenticatedFetch("/api/ai/evaluate", _jsonInit(body));
  return _handleJson<EvaluateResponse>(res);
}

export interface TranscribeResponse {
  success: boolean;
  transcript: string;
  filename: string;
  size_bytes: number;
}

/**
 * POST /api/ai/transcribe
 * Sends an audio Blob to the backend for Whisper transcription.
 * Uses multipart/form-data — never application/json.
 * The OpenAI API key stays server-side only.
 * Throws an Error with a human-readable message on any failure.
 */
export async function transcribeAudio(audioBlob: Blob, filename = "recording.webm"): Promise<TranscribeResponse> {
  const form = new FormData();
  form.append("audio", audioBlob, filename);

  const res = await authenticatedFetch("/api/ai/transcribe", {
    method: "POST",
    body: form,
    // Do NOT set Content-Type — browser sets it with the correct boundary automatically.
  });

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const json = await res.json();
      detail = json?.detail ?? detail;
    } catch {
      // ignore
    }
    throw new Error(`Transcription error ${res.status}: ${detail}`);
  }

  return res.json() as Promise<TranscribeResponse>;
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

  if (!res.ok) {
    let detail = res.statusText;
    try {
      const json = await res.json();
      detail = json?.detail ?? detail;
    } catch {
      // ignore — response may not be JSON when it's an audio error
    }
    throw new Error(`TTS error ${res.status}: ${detail}`);
  }

  // Response is audio/mpeg binary — read as Blob, not JSON.
  return res.blob();
}

/** Fetch Listening audio by owned session; the script never enters application state. */
export async function generateSessionAudio(sessionId: string): Promise<Blob> {
  const res = await authenticatedFetch(`/api/ai/tts/session/${sessionId}`, { method: "POST" });
  if (!res.ok) throw new Error(`Audio generation failed (${res.status}). Please try again.`);
  return res.blob();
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
  const data = await _handleJson<SignedUrlResponse>(res);
  return data.url;
}

export async function uploadMaterial(form: FormData): Promise<void> {
  const res = await authenticatedFetch("/api/materials", { method: "POST", body: form });
  await _handleJson(res);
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
  const data = await _handleJson<SignedUrlResponse>(res);
  return data.url;
}

export async function reviewLevelRecommendation(id: string, decision: "approve" | "reject") {
  const res = await authenticatedFetch(`/api/admin/recommendations/${id}/review`, _jsonInit({ decision }));
  const data = await _handleJson<{ success: boolean; id: string; status: string; cefr_level: string | null }>(res);
  if (data.success !== true || data.id !== id || data.status !== (decision === "approve" ? "Approved" : "Rejected")) {
    throw new Error("Review could not be confirmed. Reload the recommendation before retrying.");
  }
  return data;
}
