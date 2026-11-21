import { afterEach, beforeEach, expect, it, vi } from "vitest";

const auth = vi.hoisted(() => ({ getSession: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: { auth } }));
import { authenticatedFetch, generateExercise, generateSessionAudio, evaluateExercise, getPracticeReview, generateTTS, transcribeAudio, reviewLevelRecommendation, getPaymentProofUrl, getMaterialDownloadUrl, testAIQuestion, uploadMaterial, deleteMaterial, editAdminAccount, setInitialLevel, setAdminAccountStatus, resetAdminAccountPassword, changeStudentEnrollment } from "../src/lib/backend";

const fetchMock = vi.fn();
const result = {success:true,session_id:"owned-session",material_id:"m",level:"B1",skill:"reading",instruction:"Read",question:"",passage:"Passage",script:null,options:null,questions:Array.from({length:5},(_,i)=>({question_index:i,question:"Question "+i,options:["A","B","C","D"]})),score:0,feedback:"Saved",strengths:null,improvements:null,score_breakdown:null,transcript:"Real speech",filename:"recording.webm",size_bytes:20,id:"material"};
const jsonResponse = (value: unknown, status=200) => new Response(JSON.stringify(value), {status,headers:{"content-type":"application/json"}});
const audioResponse = () => new Response(new Uint8Array([73,68,51,4,0,0,0,0,0,0,1]),{headers:{"content-type":"audio/mpeg"}});
it.each([
  ["profile", () => editAdminAccount("student", "owned", { name: "Student", phone: null, nim: "123" }), "/api/admin/accounts/student/owned", "PATCH"],
  ["initial level", () => setInitialLevel("owned", "B1"), "/api/admin/accounts/student/owned/initial-level", "POST"],
  ["status", () => setAdminAccountStatus("teacher", "owned", "Needs Attention"), "/api/admin/accounts/teacher/owned/status", "POST"],
  ["reset", () => resetAdminAccountPassword("student", "owned"), "/api/admin/accounts/student/owned/password-reset", "POST"],
  ["enroll", () => changeStudentEnrollment("owned", "class"), "/api/admin/accounts/student/owned/classes/class", "PUT"],
  ["remove enrollment", () => changeStudentEnrollment("owned", "class", true), "/api/admin/accounts/student/owned/classes/class", "DELETE"],
] as const)("Admin %s uses JWT-authenticated backend", async (_name, call, path, method) => {
  await call(); const [url, init] = fetchMock.mock.calls[0];
  expect(url.endsWith(path)).toBe(true); expect(init.method).toBe(method);
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
});
it("completed review uses the current JWT and a GET without client answers", async () => {
  await getPracticeReview("owned-session");
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/ai\/review\/owned-session$/);
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
  expect(init.body).toBeUndefined();
});
it("completed review sends no request without a session", async () => {
  auth.getSession.mockResolvedValue({ data: { session: null }, error: null });
  await expect(getPracticeReview("owned-session")).rejects.toThrow("permission");
  expect(fetchMock).not.toHaveBeenCalled();
});
it("unfinished review error is surfaced rather than returning a transcript", async () => {
  fetchMock.mockResolvedValue(jsonResponse({detail:"Review is unavailable until evaluation is completed."},409));
  await expect(getPracticeReview("owned-session")).rejects.toThrow("check the information");
});
beforeEach(() => {
  auth.getSession.mockReset();
  auth.getSession.mockResolvedValue({ data: { session: { access_token: "test-only-token" } }, error: null });
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (url: string) => url.includes("/tts") ? audioResponse() : jsonResponse(result));
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

it("missing session sends no request", async () => {
  auth.getSession.mockResolvedValue({ data: { session: null }, error: null });
  await expect(authenticatedFetch("/protected")).rejects.toThrow("permission");
  expect(fetchMock).not.toHaveBeenCalled();
});
it("session lookup error sends no request", async () => {
  auth.getSession.mockResolvedValue({ data: { session: null }, error: new Error("unavailable") });
  await expect(authenticatedFetch("/protected")).rejects.toThrow("permission");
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
  fetchMock.mockResolvedValue(jsonResponse({detail:"Forbidden"},403));
  await expect(deleteMaterial("material")).rejects.toThrow("permission");
  expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/materials\/material$/);
  expect(fetchMock.mock.calls[0][1].method).toBe("DELETE");
  expect(fetchMock.mock.calls[0][1].headers.get("Authorization")).toBe("Bearer test-only-token");
});
it("transcription preserves browser multipart boundaries", async () => {
  fetchMock.mockResolvedValue(jsonResponse({success:true,session_id:"owned-session",transcript:"Real speech",receipt:"receipt",version:1,completed:false}));
  await transcribeAudio(new Blob(["test"], { type: "audio/webm" }), "owned-session", "request");
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/ai\/transcribe$/);
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
  expect(init.headers.has("Content-Type")).toBe(false);
  expect(init.body).toBeInstanceOf(FormData);
  expect(init.body.get("session_id")).toBe("owned-session");
  expect(init.body.get("request_id")).toBe("request");
});

it("Admin review sends only decision and verified JWT to trusted backend", async () => {
  fetchMock.mockResolvedValue(jsonResponse({ success: true, id: "rec", status: "Approved", cefr_level: "A2" }));
  await reviewLevelRecommendation("rec", "approve");
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/admin\/recommendations\/rec\/review$/);
  expect(JSON.parse(init.body)).toEqual({ decision: "approve" });
  expect(init.headers.get("Authorization")).toBe("Bearer test-only-token");
});
it("Admin review refuses unconfirmed partial-success response", async () => {
  fetchMock.mockResolvedValue(jsonResponse({ id: "rec", status: "Approved", success: false }));
  await expect(reviewLevelRecommendation("rec", "approve")).rejects.toThrow("could not be confirmed");
});
it.each([["proof", getPaymentProofUrl], ["material", getMaterialDownloadUrl]] as const)("private %s signing uses authenticated backend", async (_kind, call) => {
  fetchMock.mockResolvedValue(jsonResponse({url:"https://fixture.invalid/signed",expires_in:300}));
  expect(await call("id")).toBe("https://fixture.invalid/signed");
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
  await expect(generateSessionAudio("owned-session")).rejects.toThrow("permission");expect(fetchMock).not.toHaveBeenCalled();
});
it("session audio failure is propagated without transcript data", async () => {
  fetchMock.mockResolvedValue(jsonResponse({},403));
  await expect(generateSessionAudio("owned-session")).rejects.toThrow("permission");
});
