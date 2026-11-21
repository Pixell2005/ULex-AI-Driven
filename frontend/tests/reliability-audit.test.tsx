// Historical audit reproducers now assert the corrected Phase B behavior.
import { act, Component, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, afterAll, it, expect, vi } from "vitest";
import { writeFileSync } from "node:fs";
import { resolve } from "node:path";
vi.mock("../src/lib/supabase", () => ({ supabase: { auth: { getSession: async () => ({ data: { session: { access_token: "synthetic-test-token" } }, error: null }) } } }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "student-B", role: "student" }, session: { user: { id: "student-B" } }, authLoading: false }) }));
import RequireRole from "../src/components/auth/RequireRole";
import Result from "../src/pages/student/Result";
import LearningReview from "../src/components/LearningReview";
import { getPracticeReview, generateExercise, evaluateExercise, setInitialLevel } from "../src/lib/backend";
const observations: any[] = [];
const record = (caseId: string, verdict: string, observed: string, severity?: string) => observations.push({ case: caseId, verdict, observed, severity });
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter> | undefined;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); router = undefined; host.remove(); vi.unstubAllGlobals(); });
afterAll(() => writeFileSync(resolve(process.cwd(), "../docs/phase16f2b-frontend-evidence.json"), JSON.stringify({ method: "actual React components/route guard and backend helpers; synthetic identities; mocked transport", observations }, null, 2) + "\n"));
async function mount(entry: any) { router = createMemoryRouter([{ path: "/result", element: <RequireRole role="student"><Result /></RequireRole> }], { initialEntries: [entry] }); await act(async () => root.render(<RouterProvider router={router!} />)); }
it("blocks cached Student-A result under active Student-B on server 403", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "Forbidden" }), { status: 403 })));
  await mount({ pathname: "/result", search: "?session=student-A-session", state: { sessionId: "student-A-session", skill: "listening", score: 80, feedback: "Synthetic A feedback", review: { version: 1, transcript: "Synthetic A private transcript" } } });
  expect(host.textContent).not.toContain("Synthetic A feedback");
  expect(host.querySelector('button[aria-expanded]')).toBeNull();
  expect(host.textContent).not.toContain("Synthetic A private transcript");
  record("result/cross_identity_cached_state", "PASS", "Backend denial discards all private navigation-state fallback.");
});
it("denied result without cached state safely renders empty", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 403 }))); await mount("/result?session=other");
  expect(host.textContent).toContain("No result available"); record("result/denied_without_state", "PASS", "No cached result: 403 renders safe empty state.");
});
class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> { state = { failed: false }; static getDerivedStateFromError() { return { failed: true }; } render() { return this.state.failed ? <p>Audit caught render failure</p> : this.props.children; } }
it("malformed version-1 persisted review is omitted safely", async () => {
  const spy = vi.spyOn(console, "error").mockImplementation(() => {});
  try { await act(async () => root.render(<Boundary><LearningReview review={{ version: 1, criteria_reviews: "corrupt" } as any} /></Boundary>)); expect(host.textContent).not.toContain("Audit caught render failure"); }
  finally { spy.mockRestore(); }
  record("review/malformed_shape", "PASS", "Malformed version-1 review omitted safely.", "P2");
});
it.each([400, 401, 403, 404, 409, 422, 429, 500])("HTTP %i rejects instead of reporting success with a safe error", async status => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ detail: "synthetic upstream diagnostic" }), { status })));
  for (const action of [() => getPracticeReview("fixture"), () => evaluateExercise({ session_id: "fixture", answers: { "0": 0 } }), () => setInitialLevel("fixture", "B1")]) await expect(action()).rejects.toThrow();
  await expect(generateExercise({ material_id: "fixture", skill: "reading", level: "B1", action_id: "synthetic-action" })).rejects.toThrow();
  record(`network/http_${status}`, "PASS", "Review/generation/evaluation/account helpers reject non-success HTTP.");
});
it.each(["offline", "connection reset"])("network %s rejects safely", async reason => {
  vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError(reason); })); await expect(getPracticeReview("fixture")).rejects.toThrow("Unable to connect");
  record(`network/${reason}`, "PASS", "Transport rejection is propagated; no result returned.");
});
it("malformed and wrong-shape success JSON both rejected", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 200 }))); await expect(getPracticeReview("fixture")).rejects.toThrow();
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 200 }))); await expect(getPracticeReview("fixture")).rejects.toThrow("could not be confirmed");
  record("network/success_shape", "PASS", "Both empty and wrong-shape successful JSON rejected.", "P2");
});
it("pending transport times out and Result exits loading", async () => {
  vi.useFakeTimers();
  try {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    await mount("/result?session=fixture");
    expect(host.textContent).toContain("Loading saved result");
    await act(async () => vi.advanceTimersByTimeAsync(30001));
    expect(host.textContent).toContain("No result available");
    record("network/timeout", "PASS", "Result exits loading after deadline; no automatic replay.");
  } finally { vi.useRealTimers(); }
});
