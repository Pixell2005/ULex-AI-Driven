import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const auth = vi.hoisted(() => ({ getSession: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: { auth } }));
import { authenticatedFetch, generateExercise, evaluateExercise, getPracticeReview, setInitialLevel, transcribeAudio } from "../src/lib/backend";
import { safeError, userError } from "../src/lib/errors";
import LearningReview from "../src/components/LearningReview";
const json = (data: unknown, status=200) => new Response(JSON.stringify(data), {status,headers:{"content-type":"application/json"}});
beforeEach(() => {
  auth.getSession.mockReset().mockResolvedValue({data:{session:{access_token:"synthetic-only"}},error:null});
  Object.assign(globalThis, {IS_REACT_ACT_ENVIRONMENT:true});
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });
it.each(["/api/admin/action", "/api/ai/exercise"])("deadline %s aborts and a subsequent request can succeed", async path => {
  vi.useFakeTimers(); let signal: AbortSignal;
  const fetch = vi.fn((_url, init) => {signal=init.signal;return new Promise<Response>(()=>{});});
  vi.stubGlobal("fetch", fetch);
  const request = authenticatedFetch(path);
  const rejection = expect(request).rejects.toMatchObject({code:"TIMEOUT"});
  await vi.advanceTimersByTimeAsync(path.includes("/ai/") ? 240001 : 30001);
  await rejection; expect(signal!.aborted).toBe(true); expect(fetch).toHaveBeenCalledTimes(1);
  fetch.mockImplementation(async()=>json({success:true}));
  expect((await authenticatedFetch(path)).ok).toBe(true);
});
it("deadline also covers a stalled body", async () => {
  vi.useFakeTimers();
  const response = json({}); vi.spyOn(response,"arrayBuffer").mockImplementation(()=>new Promise(()=>{}));
  vi.stubGlobal("fetch",vi.fn(async()=>response));
  const rejected = expect(authenticatedFetch("/normal")).rejects.toMatchObject({code:"TIMEOUT"});
  await vi.advanceTimersByTimeAsync(30001); await rejected;
});
it("session lookup deadline does not send a late request", async () => {
  vi.useFakeTimers(); let resolve: (value: any)=>void;
  auth.getSession.mockImplementation(()=>new Promise(r=>{resolve=r;}));
  const fetch=vi.fn();vi.stubGlobal("fetch",fetch);
  const rejected=expect(authenticatedFetch("/normal")).rejects.toMatchObject({code:"TIMEOUT"});
  await vi.advanceTimersByTimeAsync(30001);await rejected;
  resolve!({data:{session:{access_token:"synthetic-only"}}});await Promise.resolve();
  expect(fetch).not.toHaveBeenCalled();
});
it("caller cancellation aborts without replay", async () => {
  const controller=new AbortController(); const fetch=vi.fn(()=>new Promise<Response>(()=>{})); vi.stubGlobal("fetch",fetch);
  const request=authenticatedFetch("/normal",{signal:controller.signal});
  const rejection=expect(request).rejects.toMatchObject({code:"NETWORK"});controller.abort();await rejection;
  expect(fetch.mock.calls.length).toBeLessThanOrEqual(1);
});
it.each(["generation", "evaluation", "review", "account"])("rejects HTTP200 {} for %s", async kind => {
  vi.stubGlobal("fetch",vi.fn(async()=>json({})));
  const action=kind==="generation"?generateExercise({action_id:"a",material_id:"m",skill:"reading",level:"B1"}):kind==="evaluation"?evaluateExercise({session_id:"s",answer:"text"}):kind==="review"?getPracticeReview("s"):setInitialLevel("s","B1");
  await expect(action).rejects.toMatchObject({code:"TEMPORARY_SERVICE"});
});
it("valid aggregate response omits corrupt review details", async () => {
  vi.stubGlobal("fetch",vi.fn(async()=>json({success:true,session_id:"s",skill:"writing",score:0,feedback:"Saved feedback",strengths:["Saved strength"],improvements:[],score_breakdown:null,review:{version:1,criteria_reviews:"bad"}})));
  const result=await getPracticeReview("s");expect(result.score).toBe(0);
  expect(result.feedback).toBe("Detailed Writing assessment could not be confirmed. Please reload the saved result.");
  expect(result.review).toBeNull();expect(result.score_breakdown).toBeNull();
  expect(result.strengths).toEqual([]);expect(result.improvements).toEqual([]);
});
it.each([null, "", "   ", 42, {}, "(No speech detected)"])("rejects invalid successful transcription %j", async transcript => {
  vi.stubGlobal("fetch",vi.fn(async()=>json({success:true,transcript,filename:"r.webm",size_bytes:20})));
  await expect(transcribeAudio(new Blob(["fixture"]), "owned-session", "request")).rejects.toMatchObject({code:"TEMPORARY_SERVICE"});
});
it.each([null, {version:2}, {version:1,criteria_reviews:"bad"}, {version:1,criteria_reviews:[]}, {version:1,question_reviews:[null]}, {version:1,question_reviews:{}}, {version:1,criteria_reviews:[{criterion:"content",what_was_good:null}]}])("malformed review %j never crashes React", async review => {
  const host=document.createElement("div");const root=createRoot(host);
  try {await act(async()=>root.render(<LearningReview review={review as any}/>));expect(host.textContent).toBe("");}
  finally {await act(async()=>root.unmount());}
});
it.each([400,401,403,404,409,422,429,500,502])("HTTP %i hides diagnostics across critical endpoints", async status => {
  vi.stubGlobal("fetch",vi.fn(async()=>json({detail:"PostgREST RuntimeError stack OpenAI {secret} https://private.invalid/object"},status)));
  try {await getPracticeReview("s");throw new Error("Expected rejection");}
  catch(error) {const message=userError(error);expect(message).not.toMatch(/PostgREST|RuntimeError|OpenAI|secret|https:|stack/);}
});
it("specific actionable product states survive sanitization", () => {
  for(const [input,expected] of [["Your CEFR level must be assigned before practice.","level has not been assigned"],["Class capacity exceeded","class is full"],["NIM already in use","identifier is already in use"],["Practice already completed with different submission","already completed"],["No speech was detected","record your answer again"]]) expect(userError(new Error(input))).toContain(expected);
  expect(safeError(null,403).code).toBe("ACCESS_DENIED");expect(safeError(null,404).code).toBe("NOT_FOUND");expect(safeError(null,422).code).toBe("VALIDATION");expect(safeError(null,503).code).toBe("TEMPORARY_SERVICE");expect(safeError(new TypeError("private diagnostic")).code).toBe("NETWORK");
});
