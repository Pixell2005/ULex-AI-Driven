import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixtures from "./writing-v3-fixtures.json";
const api = vi.hoisted(() => ({ row: null as any, user: "student" }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: api.user } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: { getSession: async () => ({ data: { session: { access_token: "synthetic-offline-token" } }, error: null }) },
  from: (table: string) => {
    const q: any = {}; for (const k of ["select", "eq"]) q[k] = () => q;
    q.maybeSingle = async () => ({ data: table === "materials" ? { title: "Synthetic material" } : api.row, error: null });
    return q;
  },
} }));
import PracticeDetail from "../src/pages/student/PracticeDetail";
import Result from "../src/pages/student/Result";
import { validReview } from "../src/lib/review";
const raw = ["FABRICATED_RAW_STRENGTH", "FABRICATED_RAW_IMPROVEMENT", "FABRICATED_RAW_FEEDBACK"];
const sample = fixtures.find(r => r.review.task.level === "B1")!;
const saved = () => ({ ...structuredClone(sample), success: true, session_id: "A", skill: "writing" });
const row = (id = "A", skill = "writing") => ({ id, skill, score: 70, cefr_level_at_session: "B1", created_at: "2026-10-18",
  duration_seconds: 30, material_id: "material", strengths: [raw[0]], improvements: [raw[1]], feedback: raw[2], score_breakdown: { content: 70 } });
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter>, transport: ReturnType<typeof vi.fn>;
const response = (data: any, status = 200) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
function absent() { for (const text of raw) expect(host.textContent).not.toContain(text); }
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>(r => { resolve = r; }); return { promise, resolve }; }
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); api.row = row(); api.user = "student";
  transport = vi.fn(async () => response(saved())); vi.stubGlobal("fetch", transport);
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); vi.unstubAllGlobals(); });
async function mount(entry = "/detail/A") {
  router = createMemoryRouter([{ path: "/detail/:id", element: <PracticeDetail /> }, { path: "/result", element: <Result /> }], { initialEntries: [entry] });
  await act(async () => root.render(<RouterProvider router={router} />));
}
it("reproduces the raw-field boundary: valid v3 uses backend review and excludes all raw claims", async () => {
  await mount(); absent(); expect(host.textContent).toContain("Writing Review"); expect(host.textContent).toContain(sample.review.task_reference);
  expect(host.textContent).toContain("70%"); expect(transport).toHaveBeenCalledTimes(1);
});
it("safe backend fallback is the only feedback source", async () => {
  transport.mockResolvedValue(response({ ...saved(), review: null, score_breakdown: null, feedback: "Safe backend fallback.", strengths: [], improvements: [] }));
  await mount(); absent(); expect(host.textContent).toContain("Safe backend fallback."); expect(host.textContent).not.toContain("Writing Review");
});
it("invalid v3 review cannot carry unsafe top-level prose through the real client", async () => {
  const data = saved(); data.review.criteria_reviews[0].what_was_good = "FABRICATED_REVIEW_CLAIM";
  Object.assign(data, { feedback: "UNSAFE_RESPONSE_FEEDBACK", strengths: ["UNSAFE_RESPONSE_STRENGTH"], improvements: ["UNSAFE_RESPONSE_IMPROVEMENT"] });
  await mountWith(data); absent();
  for (const text of ["FABRICATED_REVIEW_CLAIM", "UNSAFE_RESPONSE_FEEDBACK", "UNSAFE_RESPONSE_STRENGTH", "UNSAFE_RESPONSE_IMPROVEMENT"]) expect(host.textContent).not.toContain(text);
  expect(host.textContent).toContain("could not be confirmed");
});
for (const failure of ["http", "network"] as const) it(`${failure} failure never exposes raw session feedback`, async () => {
  if (failure === "http") transport.mockResolvedValue(response({ detail: "Unavailable" }, 502));
  else transport.mockRejectedValue(new TypeError("Synthetic offline transport failure"));
  await mount(); absent(); expect(host.textContent).toContain("Your writing feedback is temporarily unavailable"); expect(host.textContent).toContain("70%");
});
it("loading never flashes raw feedback", async () => {
  const pending = deferred<Response>(); transport.mockReturnValue(pending.promise); await mount(); absent(); expect(host.textContent).toContain("Loading session");
  await act(async () => pending.resolve(response(saved()))); absent(); expect(host.textContent).toContain("Writing Review");
});
for (const field of ["strengths", "improvements", "feedback"] as const) it(`never supplements backend ${field} with raw session data`, async () => {
  const data = { ...saved(), review: null, feedback: "", strengths: null, improvements: null }; await mountWith(data); absent();
});
async function mountWith(data: any) { transport.mockResolvedValue(response(data)); await mount(); }
it("missing optional review is supported without raw supplementation", async () => {
  const data: any = { ...saved(), score_breakdown: null, feedback: "Backend historical feedback.", strengths: null, improvements: null }; delete data.review;
  await mountWith(data); absent(); expect(host.textContent).toContain("Backend historical feedback.");
});
it("missing required API fields fails closed rather than using raw fallback", async () => {
  const data: any = { ...saved() }; delete data.strengths; await mountWith(data); absent(); expect(host.textContent).toContain("temporarily unavailable");
});
for (const version of [1, 2, 3]) it(`historical Writing v${version} uses supported backend compatibility`, async () => {
  let review: any = structuredClone(sample.review);
  if (version !== 3) review = { version, basis: "Submitted writing text", improved_version: null,
    ...(version === 2 ? { skill: "writing", task_reference: "Describe a synthetic observation.", answer_word_count: 25 } : {}),
    criteria_reviews: ["content", "grammar", "vocabulary", "organization"].map(criterion => ({ criterion, score: 70, what_was_good: "Understandable response.",
      issue: null, evidence_from_student_answer: null, correction: null, improved_example: null, explanation: "An understandable response.", practice_tip: "Review the task.",
      ...(version === 2 ? { feedback_mode: "NO_ISSUE", development_kind: null, guidance: null, hypothetical_example: null } : {}) })) };
  expect(validReview(review)).toBe(true); await mountWith({ ...saved(), review }); absent(); expect(host.querySelectorAll("details").length).toBeGreaterThanOrEqual(4);
});
it("Result and History display the same validated v3 task and assessment", async () => {
  await mount("/result?session=A"); absent(); const resultTask = host.textContent!.includes(sample.review.task_reference);
  expect(resultTask).toBe(true); await act(async () => router.navigate("/detail/A")); absent();
  expect(host.textContent).toContain(sample.review.task_reference); expect(host.textContent).toContain(sample.review.assessment.relevance.status.replace(/_/g, " "));
});
it("a late Session A response cannot replace Session B", async () => {
  const a = deferred<Response>(); transport.mockReturnValueOnce(a.promise).mockImplementation(async () => response({ ...saved(), session_id: "B", review: null, score_breakdown: null, feedback: "Trusted session B." }));
  await mount(); api.row = row("B"); await act(async () => router.navigate("/detail/B")); absent(); expect(host.textContent).toContain("Trusted session B.");
  await act(async () => a.resolve(response({ ...saved(), feedback: "Late session A." }))); absent(); expect(host.textContent).not.toContain("Late session A."); expect(host.textContent).toContain("Trusted session B.");
});
it("old trusted feedback disappears while the next session loads and fails", async () => {
  transport.mockResolvedValueOnce(response({ ...saved(), review: null, score_breakdown: null, feedback: "Trusted session A." })); await mount(); expect(host.textContent).toContain("Trusted session A.");
  const b = deferred<Response>(); transport.mockReturnValue(b.promise); api.row = row("B"); await act(async () => router.navigate("/detail/B"));
  absent(); expect(host.textContent).not.toContain("Trusted session A."); await act(async () => b.resolve(response({ detail: "Unavailable" }, 502)));
  absent(); expect(host.textContent).not.toContain("Trusted session A."); expect(host.textContent).toContain("temporarily unavailable");
});
it("changing Student identity discards the previous user's delayed review", async () => {
  const a = deferred<Response>(); transport.mockReturnValueOnce(a.promise); await mount();
  api.user = "another-student"; transport.mockRejectedValue(new TypeError("offline"));
  await act(async () => root.render(<RouterProvider router={router} />));
  await act(async () => a.resolve(response({ ...saved(), review: null, feedback: "PREVIOUS_USER_FEEDBACK" })));
  absent(); expect(host.textContent).not.toContain("PREVIOUS_USER_FEEDBACK"); expect(host.textContent).toContain("temporarily unavailable");
});
for (const mismatch of ["session", "skill"]) it(`rejects backend ${mismatch} mismatch`, async () => {
  await mountWith({ ...saved(), ...(mismatch === "session" ? { session_id: "B" } : { skill: "reading", review: null }) });
  absent(); expect(host.textContent).not.toContain("Writing Review"); expect(host.textContent).toContain("temporarily unavailable");
});
for (const skill of ["reading", "listening"]) it(`${skill} preserves its existing History fallback`, async () => {
  api.row = row("A", skill); transport.mockRejectedValue(new TypeError("offline")); await mount();
  for (const text of raw) expect(host.textContent).toContain(text);
});
it("unfinished Writing shows metadata without requesting feedback", async () => {
  api.row.score = null; await mount(); absent(); expect(host.textContent).toContain("Practice not completed"); expect(transport).not.toHaveBeenCalled();
});
