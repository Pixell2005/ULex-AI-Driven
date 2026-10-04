import { afterEach, beforeEach, expect, it, vi } from "vitest";

const auth = vi.hoisted(() => ({ getSession: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: { auth } }));
import { authenticatedFetch, generateExercise, evaluateExercise, generateTTS, transcribeAudio } from "../src/lib/backend";

const fetchMock = vi.fn();
beforeEach(() => {
  auth.getSession.mockReset();
  auth.getSession.mockResolvedValue({ data: { session: { access_token: "test-only-token" } }, error: null });
  fetchMock.mockReset();
  fetchMock.mockResolvedValue({ ok: true, json: async () => ({ success: true }), blob: async () => new Blob(["test"]) });
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

it("missing session sends no request", async () => {
  auth.getSession.mockResolvedValue({ data: { session: null }, error: null });
  await expect(authenticatedFetch("/protected")).rejects.toThrow("Authentication required");
  expect(fetchMock).not.toHaveBeenCalled();
});
it("session lookup error sends no request", async () => {
  auth.getSession.mockResolvedValue({ data: { session: null }, error: new Error("unavailable") });
  await expect(authenticatedFetch("/protected")).rejects.toThrow("Authentication required");
  expect(fetchMock).not.toHaveBeenCalled();
});
it("reads the refreshed token on every call", async () => {
  await authenticatedFetch("/protected");
  auth.getSession.mockResolvedValue({ data: { session: { access_token: "refreshed-test-token" } }, error: null });
  await authenticatedFetch("/protected");
  expect(auth.getSession).toHaveBeenCalledTimes(2);
  expect(fetchMock.mock.calls[1][1].headers.get("Authorization")).toBe("Bearer refreshed-test-token");
});
it.each([
  ["generation", () => generateExercise({ material_id: "test", skill: "reading", level: "B1" }), "/api/ai/exercise"],
  ["evaluation", () => evaluateExercise({ session_id: "test", answer: "0" }), "/api/ai/evaluate"],
  ["TTS", () => generateTTS({ text: "Hello", level: "B1" }), "/api/ai/tts"],
] as const)("%s uses authenticated JSON requests", async (_name, call, path) => {
  await call();
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(new RegExp(`${path}$`));
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
  expect(init.headers.get("Content-Type")).toBe("application/json");
});
it("transcription preserves browser multipart boundaries", async () => {
  await transcribeAudio(new Blob(["test"], { type: "audio/webm" }));
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/ai\/transcribe$/);
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
  expect(init.headers.has("Content-Type")).toBe(false);
  expect(init.body).toBeInstanceOf(FormData);
});
