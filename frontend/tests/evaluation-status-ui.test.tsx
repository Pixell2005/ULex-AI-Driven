import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UserSafeError } from "../src/lib/errors";

const identity = vi.hoisted(() => ({ id: "student-one", level: "B1" }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: identity }) }));
vi.mock("../src/lib/supabase", () => ({
  supabase: { auth: { getSession: async () => ({ data: { session: { access_token: "synthetic-auth" } } }) } },
}));
vi.mock("../src/lib/speaking-recorder", () => ({
  useSpeakingRecorder: () => ({ status: "ready", blob: new Blob(["fixture"], { type: "audio/webm" }), seconds: 10 }),
  recordingFilename: () => "fixture.webm",
}));

import Exercise from "../src/pages/student/Exercise";
import { getEvaluationStatus, storeEvaluationDraft } from "../src/lib/evaluation-status";
import { evaluateResumedSpeaking } from "../src/lib/speaking-pending";

const sessionId = "11111111-1111-4111-8111-111111111111";
const ticket = "22222222-2222-4222-8222-222222222222";
const receipt = "33333333-3333-4333-8333-333333333333";
let action: string;
const material = "material";
const path = "/student/practice/chapter/material/exercise";
const answer = "  I studied after dinner and took notes on what I read. After that I shared my notes with a friend.  ";
const transcript = "I studied after dinner and then called a friend.";
const posts = () => requests.filter(request => request.method === "POST" && request.path.startsWith("/api/ai/evaluate"));
const checks = () => requests.filter(request => request.path.startsWith("/api/ai/evaluation-status/"));

function exercise(skill: string) {
  return { success: true, session_id: sessionId, material_id: material, skill, level: "B1",
    instruction: "Give an example.", question: "Describe a study routine.",
    options: null, passage: null, script: null, speaking_context: null };
}
function result(skill: string) {
  return { success: true, session_id: sessionId, skill, score: 70, feedback: "fixture",
    strengths: null, improvements: null, score_breakdown: null, review: null };
}
const json = (body: unknown, status = 200, headers?: HeadersInit) => new Response(JSON.stringify(body), { status, headers });
const problem = (code: string, status: number, headers?: HeadersInit) =>
  json({ detail: { code, message: "private message must never appear" } }, status, headers);

type RequestEntry = { path: string; method: string; retry: string | null; body: BodyInit | null; auth: string | null };
let requests: RequestEntry[];
let evaluate: () => Response | Promise<Response>;
let status: () => Response | Promise<Response>;
let pendingSession: string;
let sttVersion: number;
let mounts: Array<{ root: Root; router: ReturnType<typeof createMemoryRouter>; host: HTMLDivElement }>;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  identity.id = "student-one";
  action = crypto.randomUUID();
  sessionStorage.clear();
  requests = [];
  mounts = [];
  pendingSession = sessionId;
  sttVersion = 1;
  evaluate = () => json(result("writing"));
  status = () => json({ status: "UNCERTAIN" });
  vi.stubGlobal("fetch", vi.fn((url: string, init: RequestInit) => {
    const requestPath = new URL(url).pathname;
    const headers = new Headers(init.headers);
    requests.push({ path: requestPath, method: init.method ?? "GET", retry: headers.get("X-Evaluation-Retry"),
      auth: headers.get("Authorization"), body: init.body ?? null });
    if (requestPath.startsWith("/api/ai/evaluation-status/")) return status();
    if (requestPath.startsWith("/api/ai/evaluate")) return evaluate();
    if (requestPath === "/api/ai/exercise") return json(exercise(JSON.parse(String(init.body)).skill));
    if (requestPath.includes("/start-new/")) return json({ success: true, action_id: action });
    if (requestPath === "/api/ai/transcribe" || requestPath.startsWith("/api/ai/transcribe/session/")) {
      return json({ success: true, session_id: sessionId, version: sttVersion, completed: false, receipt, transcript });
    }
    if (requestPath.includes("/speaking/pending/")) return json({ success: true, pending: {
      ...exercise("speaking"), session_id: pendingSession, evaluation_state: "pending", transcript,
    } });
    throw new Error("Unexpected request " + requestPath);
  }));
});

afterEach(async () => {
  for (const { root, router, host } of mounts) {
    await act(async () => root.unmount());
    router.dispose();
    host.remove();
  }
  sessionStorage.clear();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function SavedResult() {
  const location = useLocation();
  return <output>{location.state ? "Unexpected transient result" : location.search}</output>;
}

async function mount(skill: "writing" | "speaking", practiceActionId = action) {
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  const router = createMemoryRouter([
    { path: "/student/practice/:chapterId/:materialId/exercise", element: <Exercise /> },
    { path: "/student/result", element: <SavedResult /> },
    { path: "/student/history", element: <p>Saved History</p> },
  ], { initialEntries: [{ pathname: path, state: { skill, practiceActionId } }] });
  mounts.push({ root, router, host });
  await act(async () => root.render(<RouterProvider router={router} />));
  return { host, root, router };
}

const button = (host: HTMLElement, label: string) =>
  [...host.querySelectorAll("button")].find(item => item.textContent?.trim() === label);

async function click(host: HTMLElement, label: string) {
  const item = button(host, label);
  expect(item, label).toBeDefined();
  expect(item!.disabled, label).toBe(false);
  await act(async () => item!.click());
}

async function write(host: HTMLElement) {
  const input = host.querySelector("textarea")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(input, answer);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
  return input;
}

function draftScope(skill: string, practiceActionId = action) {
  return JSON.stringify([identity.id, practiceActionId, material, skill, identity.level]);
}

describe("productive evaluation recovery on Exercise", () => {
  it("deduplicates rapid Submit and observes BUSY + Retry-After without scheduling GET or POST", async () => {
    vi.useFakeTimers();
    let settle!: (response: Response) => void;
    evaluate = () => new Promise(resolve => { settle = resolve; });
    const { host } = await mount("writing");
    const input = await write(host);
    expect(checks()).toHaveLength(0);
    const submit = button(host, "Submit Answer")!;
    await act(async () => { submit.click(); submit.click(); });
    expect(posts()).toHaveLength(1);
    expect(JSON.parse(String(posts()[0].body)).answer).toBe(answer);
    expect(button(host, "Evaluating…")?.disabled).toBe(true);
    await act(async () => settle(problem("evaluation_in_progress", 409, { "Retry-After": "2" })));
    expect(host.textContent).toContain("Evaluation in progress");
    expect(button(host, "Check Status")?.disabled).toBe(true);
    expect(input.value).toBe(answer);
    expect(input.readOnly).toBe(true);
    await act(async () => vi.advanceTimersByTimeAsync(1999));
    expect(button(host, "Check Status")?.disabled).toBe(true);
    await act(async () => vi.advanceTimersByTimeAsync(1));
    expect(checks()).toHaveLength(0);
    expect(posts()).toHaveLength(1);
    status = () => json({ status: "BUSY" });
    await click(host, "Check Status");
    expect(button(host, "Check Status")?.disabled).toBe(true);
    expect(checks().map(x => [x.method, x.auth])).toEqual([["GET", "Bearer synthetic-auth"]]);
    expect(posts()).toHaveLength(1);
  });

  it("retains exact Writing after network failure and recovers completed acknowledgement through a GET", async () => {
    evaluate = () => Promise.reject(new TypeError("private timeout"));
    const first = await mount("writing");
    await write(first.host);
    await click(first.host, "Submit Answer");
    expect(first.host.textContent).toContain("We could not confirm whether your evaluation was saved.");
    expect(first.host.textContent).not.toContain("private timeout");
    expect(button(first.host, "Retry Evaluation")).toBeUndefined();
    expect(button(first.host, "Submit Answer")).toBeUndefined();
    await act(async () => first.root.unmount());
    status = () => json({ status: "COMPLETED" });
    const second = await mount("writing");
    expect(second.host.querySelector("output")?.textContent).toBe("?session=" + sessionId);
    expect(second.router.state.location.state).toBeNull();
    expect(second.router.state.historyAction).toBe("REPLACE");
    expect(sessionStorage.length).toBe(0);
    expect(posts()).toHaveLength(1);
    expect(checks()).toHaveLength(1);
    expect(requests.filter(r => r.path === "/api/ai/exercise")).toHaveLength(1);
  });

  it("does not bypass Retry-After on refresh", async () => {
    vi.useFakeTimers();
    evaluate = () => problem("evaluation_in_progress", 409, { "Retry-After": "3" });
    const first = await mount("writing");
    await write(first.host);
    await click(first.host, "Submit Answer");
    await act(async () => first.root.unmount());
    const { host } = await mount("writing");
    expect(host.textContent).toContain("Evaluation in progress");
    expect(button(host, "Check Status")?.disabled).toBe(true);
    expect(checks()).toHaveLength(0);
    await act(async () => vi.advanceTimersByTimeAsync(3000));
    expect(checks()).toHaveLength(0);
    await click(host, "Check Status");
    expect(checks()).toHaveLength(1);
    expect(posts()).toHaveLength(1);
    expect(host.querySelector("textarea")?.value).toBe(answer);
  });

  it("treats a browser deadline as uncertain without resending, then checks the saved session", async () => {
    vi.useFakeTimers();
    evaluate = () => new Promise(() => {});
    const { host } = await mount("writing");
    await write(host);
    await click(host, "Submit Answer");
    await act(async () => vi.advanceTimersByTimeAsync(240000));
    expect(host.textContent).toContain("Evaluation status is uncertain");
    expect(host.querySelector("textarea")?.value).toBe(answer);
    await click(host, "Check Status");
    expect(posts()).toHaveLength(1);
    expect(checks()).toHaveLength(1);
  });

  it("can check after canceling an in-flight submission through navigation, without resending", async () => {
    evaluate = () => new Promise(() => {});
    const first = await mount("writing");
    await write(first.host);
    await click(first.host, "Submit Answer");
    await act(async () => first.root.unmount());
    const second = await mount("writing");
    expect(second.host.textContent).toContain("Evaluation status is uncertain");
    expect(second.host.querySelector("textarea")?.value).toBe(answer);
    expect(checks()).toHaveLength(1);
    expect(posts()).toHaveLength(1);
  });

  it("continues an AVAILABLE Writing draft only through deliberate controls and sends the exact original body", async () => {
    evaluate = () => problem("evaluation_recovery_required", 409);
    const first = await mount("writing");
    await write(first.host);
    await click(first.host, "Submit Answer");
    await act(async () => first.root.unmount());
    status = () => json({ status: "AVAILABLE" });
    const second = await mount("writing");
    expect(second.host.querySelector("textarea")?.value).toBe(answer);
    expect(posts()).toHaveLength(1);
    await click(second.host, "Continue to Submit");
    expect(posts()).toHaveLength(1);
    evaluate = () => json(result("writing"));
    await click(second.host, "Submit Answer");
    expect(posts().map(r => r.body)).toEqual([posts()[0].body, posts()[0].body]);
    expect(posts()[1].retry).toBeNull();
    expect(second.host.querySelector("output")?.textContent).toBe("?session=" + sessionId);
  });

  it.each(["invalid", "expired", "replayed", "foreign"])("does not retry automatically if the server rejects a %s ticket", async kind => {
    evaluate = () => problem("evaluation_retry_required", 409);
    const { host } = await mount("writing");
    await write(host);
    await click(host, "Submit Answer");
    expect(button(host, "Retry Evaluation")).toBeUndefined();
    status = () => json({ status: "RETRY_REQUIRED", retry_ticket: ticket });
    await click(host, "Check Status");
    expect(posts()).toHaveLength(1);
    expect(JSON.stringify(sessionStorage)).not.toContain(ticket);
    evaluate = () => kind === "invalid" ? json({ detail: "Invalid evaluation retry ticket." }, 400)
      : problem("evaluation_retry_required", 409);
    await click(host, "Retry Evaluation");
    expect(posts().map(x => x.retry)).toEqual([null, ticket]);
    expect(button(host, "Retry Evaluation")).toBeUndefined();
    expect(host.textContent).not.toContain(ticket);
    expect(host.textContent).not.toContain("private message");
    expect(button(host, "Check Status")?.disabled).toBe(false);
    expect(host.querySelector("textarea")?.value).toBe(answer);
  });

  it.each([
    ["timeout", () => Promise.reject(new UserSafeError("TIMEOUT")), "Evaluation status is uncertain"],
    ["HTTP 500", () => json({}, 500), "Evaluation status is uncertain"],
    ["HTTP 503", () => problem("evaluation_coordination_unavailable", 503), "Evaluation status unavailable"],
    ["HTTP 409", () => json({ detail: "Already completed with a different answer" }, 409), "Submission could not be confirmed"],
    ["HTTP 401", () => json({}, 401), "Evaluation status could not be opened"],
    ["HTTP 403", () => json({}, 403), "Evaluation status could not be opened"],
  ] as const)("handles %s as a safe status, without a new POST", async (_label, failure, text) => {
    evaluate = failure;
    const { host } = await mount("writing");
    await write(host);
    await click(host, "Submit Answer");
    expect(host.textContent).toContain(text);
    expect(button(host, "Retry Evaluation")).toBeUndefined();
    status = () => problem("evaluation_coordination_unavailable", 503);
    await click(host, "Check Status");
    expect(posts()).toHaveLength(1);
    expect(host.textContent).toContain("Evaluation status unavailable");
    expect(host.querySelector("textarea")?.value).toBe(answer);
  });

  it("restores Speaking through authenticated reads and uses the saved-transcript resume endpoint only on explicit retry", async () => {
    evaluate = () => problem("evaluation_recovery_required", 409);
    const first = await mount("speaking");
    await click(first.host, "Transcribe Recording");
    await click(first.host, "Submit Answer");
    expect(JSON.parse(String(posts()[0].body))).toEqual({ session_id: sessionId, transcription_receipt: receipt });
    expect(JSON.stringify(sessionStorage)).not.toContain(transcript);
    expect(JSON.stringify(sessionStorage)).not.toContain(receipt);
    await act(async () => first.root.unmount());
    status = () => json({ status: "RETRY_REQUIRED", retry_ticket: ticket });
    const second = await mount("speaking");
    expect(second.host.textContent).toContain(transcript);
    expect(button(second.host, "Record Again")?.disabled).toBe(true);
    expect(posts()).toHaveLength(1);
    evaluate = () => json(result("speaking"));
    await click(second.host, "Retry Evaluation");
    expect(posts()[1]).toMatchObject({ path: "/api/ai/evaluate/speaking-resume/" + sessionId, retry: ticket,
      body: JSON.stringify({ transcription_receipt: receipt }) });
    expect(requests.filter(r => r.path === "/api/ai/transcribe")).toHaveLength(1);
    expect(requests.filter(r => r.path.includes("/start-new/"))).toHaveLength(1);
    expect(second.host.querySelector("output")?.textContent).toBe("?session=" + sessionId);
  });

  it.each(["session", "transcript version"])("does not expose a different Speaking %s on refresh", async variant => {
    storeEvaluationDraft(draftScope("speaking"), { skill: "speaking", sessionId, transcriptVersion: 1 });
    if (variant === "session") pendingSession = ticket;
    else sttVersion = 2;
    status = () => json({ status: "RETRY_REQUIRED", retry_ticket: ticket });
    const { host } = await mount("speaking");
    expect(host.textContent).not.toContain(transcript);
    expect(button(host, "Retry Evaluation")).toBeUndefined();
    expect(posts()).toHaveLength(0);
    expect(requests.filter(r => r.method === "POST")).toHaveLength(0);
  });

  it("uses the confirmed receipt after another tab changes the transcript and handles stale resume", async () => {
    storeEvaluationDraft(draftScope("speaking"), { skill: "speaking", sessionId, transcriptVersion: 1 });
    status = () => json({ status: "RETRY_REQUIRED", retry_ticket: ticket });
    const { host } = await mount("speaking");
    expect(host.textContent).toContain(transcript);
    sttVersion = 2;
    const transcriptReads = requests.filter(r => r.path.startsWith("/api/ai/transcribe/session/")).length;
    evaluate = () => json({ detail: "Speaking transcript changed. Reload before retrying." }, 409);
    await click(host, "Retry Evaluation");
    expect(host.textContent).toContain("Submission could not be confirmed");
    expect(host.textContent).toContain(transcript);
    expect(button(host, "Retry Evaluation")).toBeUndefined();
    expect(posts()).toHaveLength(1);
    expect(posts()[0]).toMatchObject({ path: "/api/ai/evaluate/speaking-resume/" + sessionId, retry: ticket,
      body: JSON.stringify({ transcription_receipt: receipt }) });
    expect(requests.filter(r => r.path.startsWith("/api/ai/transcribe/session/"))).toHaveLength(transcriptReads);
    expect(requests.some(r => r.path === "/api/ai/transcribe")).toBe(false);
  });

  it("does not render a stored answer on a 403 or a different signed-in identity", async () => {
    storeEvaluationDraft(draftScope("writing"), { skill: "writing", sessionId, answer, duration: 4, exercise: exercise("writing") });
    status = () => json({}, 403);
    const first = await mount("writing");
    expect(first.host.querySelector("textarea")).toBeNull();
    expect(first.host.textContent).not.toContain(answer.trim());
    expect(button(first.host, "Retry Evaluation")).toBeUndefined();
    await act(async () => first.root.unmount());
    identity.id = "student-two";
    const second = await mount("writing");
    expect(second.host.querySelector("textarea")?.value).toBe("");
    expect(checks()).toHaveLength(1);
    expect(posts()).toHaveLength(0);
  });

  it("ignores a late GET after leaving the session and never abandons recovery", async () => {
    let settle!: (response: Response) => void;
    status = () => new Promise(resolve => { settle = resolve; });
    storeEvaluationDraft(draftScope("writing"), { skill: "writing", sessionId, answer, duration: 5, exercise: exercise("writing") });
    const { host } = await mount("writing");
    await click(host, "Open History");
    expect(host.querySelector('[role="dialog"]')?.textContent).toContain("return to this practice in this tab");
    await click(host, "Leave Practice");
    await act(async () => settle(json({ status: "RETRY_REQUIRED", retry_ticket: ticket })));
    expect(host.textContent).toBe("Saved History");
    expect(requests.every(r => r.method === "GET")).toBe(true);
  });
});

describe("authenticated Evaluation status transport", () => {
  it.each([
    { status: "RETRY_REQUIRED", retry_ticket: ticket.toUpperCase().replace("2222", "AAAA") },
    { status: "RETRY_REQUIRED", retry_ticket: ticket + "\n" },
    { status: "RETRY_REQUIRED" },
    { status: "BUSY", retry_ticket: ticket },
    { status: "COMPLETED", review: {} },
    { status: "UNEXPECTED" },
  ])("rejects an invalid status envelope without exposing private metadata", async payload => {
    status = () => json(payload);
    await expect(getEvaluationStatus(sessionId)).rejects.toMatchObject({ code: "TEMPORARY_SERVICE" });
    expect(posts()).toHaveLength(0);
  });

  it("recognizes BUSY on the Speaking resume transport and passes through the header delay", async () => {
    evaluate = () => problem("evaluation_in_progress", 409, { "Retry-After": "3" });
    await expect(evaluateResumedSpeaking(sessionId, receipt, { retryTicket: ticket })).rejects.toMatchObject({
      code: "EVALUATION_BUSY", retryAfterMs: 3000,
    });
    expect(posts()[0]).toMatchObject({ retry: ticket, auth: "Bearer synthetic-auth" });
  });
});
