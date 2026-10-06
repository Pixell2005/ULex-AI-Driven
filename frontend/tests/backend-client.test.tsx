import { afterEach, beforeEach, expect, it, vi } from "vitest";

const auth = vi.hoisted(() => ({ getSession: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: { auth } }));
import { authenticatedFetch, generateExercise, generateSessionAudio, evaluateExercise, generateTTS, transcribeAudio, reviewLevelRecommendation, getPaymentProofUrl, getMaterialDownloadUrl, testAIQuestion, uploadMaterial, deleteMaterial } from "../src/lib/backend";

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
  ["developer AI", () => testAIQuestion({ topic: "English", level: "B1" }), "/api/ai/test"],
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

it("material upload uses authenticated backend multipart without browser Storage", async () => {
  const form = new FormData();
  form.append("file", new Blob(["%PDF fixture"], { type: "application/pdf" }), "fixture.pdf");
  await uploadMaterial(form);
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/materials$/);
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
  expect(init.headers.has("Content-Type")).toBe(false);
  expect(init.body).toBe(form);
});
it("material delete uses authenticated backend and propagates rejection", async () => {
  fetchMock.mockResolvedValue({ ok: false, status: 403, json: async () => ({ detail: "Forbidden" }) });
  await expect(deleteMaterial("material")).rejects.toThrow("403: Forbidden");
  expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/materials\/material$/);
  expect(fetchMock.mock.calls[0][1].method).toBe("DELETE");
  expect(fetchMock.mock.calls[0][1].headers.get("Authorization")).toBe("Bearer test-only-token");
});
it("transcription preserves browser multipart boundaries", async () => {
  await transcribeAudio(new Blob(["test"], { type: "audio/webm" }));
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/ai\/transcribe$/);
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
  expect(init.headers.has("Content-Type")).toBe(false);
  expect(init.body).toBeInstanceOf(FormData);
});

it("Admin review sends only decision and verified JWT to trusted backend", async () => {
  fetchMock.mockResolvedValue({ ok: true, json: async () => ({ success: true, id: "rec", status: "Approved", cefr_level: "A2" }) });
  await reviewLevelRecommendation("rec", "approve");
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/admin\/recommendations\/rec\/review$/);
  expect(JSON.parse(init.body)).toEqual({ decision: "approve" });
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
});
it("Admin review refuses unconfirmed partial-success response", async () => {
  fetchMock.mockResolvedValue({ ok: true, json: async () => ({ id: "rec", status: "Approved", success: false }) });
  await expect(reviewLevelRecommendation("rec", "approve")).rejects.toThrow("could not be confirmed");
});
it.each([["proof", getPaymentProofUrl], ["material", getMaterialDownloadUrl]] as const)("private %s signing uses authenticated backend", async (_kind, call) => {
  fetchMock.mockResolvedValue({ ok: true, json: async () => ({ url: "test-signed-url", expires_in: 300 }) });
  expect(await call("id")).toBe("test-signed-url");
  expect(fetchMock.mock.calls[0][1].headers.get("Authorization")).toBe("Bearer test-only-token");
});

it("session audio sends only the owned session locator with current JWT", async () => {
  await generateSessionAudio("owned-session");
  const [url,init]=fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/ai\/tts\/session\/owned-session$/);
  expect(init.method).toBe("POST");expect(init.body).toBeUndefined();
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
});
it("session audio cannot send a request while logged out", async () => {
  auth.getSession.mockResolvedValue({data:{session:null},error:null});
  await expect(generateSessionAudio("owned-session")).rejects.toThrow("Authentication required");expect(fetchMock).not.toHaveBeenCalled();
});
it("session audio failure is propagated without transcript data", async () => {
  fetchMock.mockResolvedValue({ok:false,status:403});
  await expect(generateSessionAudio("owned-session")).rejects.toThrow("403");
});
