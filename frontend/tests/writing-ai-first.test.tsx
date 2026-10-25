import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixtures from "./writing-ai-first-fixtures.json";
const db = vi.hoisted(() => ({ row: null as any }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "synthetic-owner" } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: { getSession: async () => ({ data: { session: { access_token: "offline-only" } }, error: null }) },
  from: (table: string) => { const q: any = {}; q.select = q.eq = () => q;
    q.maybeSingle = async () => ({ data: table === "materials" ? { title: "Synthetic material" } : db.row, error: null }); return q; },
} }));
import LearningReview from "../src/components/LearningReview";
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import { getPracticeReview, type EvaluateResponse, type LearningReview as Review } from "../src/lib/backend";
import { validReview } from "../src/lib/review";
import { resultExperience } from "../src/lib/resultExperience";
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter> | undefined;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); router = undefined; host.remove(); vi.unstubAllGlobals(); });
for (const fixture of fixtures) it(`${fixture.level}/${fixture.case}: truthful structured v5 feedback renders`, async () => {
  const data = fixture as unknown as EvaluateResponse;
  expect(validReview(data.review)).toBe(true);
  await act(async () => root.render(<LearningReview review={data.review} />));
  expect(host.textContent).toContain("Your Writing Assessment");
  expect(host.textContent).toContain("25%"); expect(host.textContent).toContain("awaiting Teacher validation");
  for (const r of Object.values(fixture.review.ai_assessment.criteria)) {
    expect(host.textContent).toContain(r.explanation); expect(host.textContent).toContain(r.evidence.text);
    if (r.guidance) expect(host.textContent).toContain(r.guidance);
  }
  const model = resultExperience({ ...data, feedback: "UNTRUSTED", strengths: ["UNTRUSTED"], improvements: ["UNTRUSTED"] });
  expect(JSON.stringify([model.well, model.priorities, model.summary])).not.toContain("UNTRUSTED");
  if (fixture.case === "unavailable") expect(host.textContent).toContain("safe local correction was not supplied");
});
const sample = fixtures.find(x => x.level === "B1" && x.case === "strong")!;
for (const [name, edit] of Object.entries({
  version: (r: any) => r.version = 6, rubric: (r: any) => r.rubric_id = "foreign",
  score: (r: any) => r.ai_assessment.score = 0, breakdown: (r: any) => r.ai_assessment.score_breakdown.grammar = 0,
  bool_score: (r: any) => r.ai_assessment.criteria.grammar.score = true,
  evidence: (r: any) => r.ai_assessment.criteria.grammar.evidence.text = "fiction",
  offset: (r: any) => r.ai_assessment.criteria.grammar.evidence.start = -1,
  policy: (r: any) => r.ai_assessment.criteria.grammar.score = 70,
  uncertain: (r: any) => r.ai_assessment.criteria.grammar.confidence = "MATERIAL_UNCERTAINTY",
  omission: (r: any) => r.ai_assessment.coverage[0].status = "NOT_FULFILLED",
  extra: (r: any) => r.ai_assessment.criteria.grammar.operation = {},
})) it(`rejects ${name} corruption without raw fallback`, async () => {
  const data: any = structuredClone(sample); edit(data.review);
  expect(validReview(data.review)).toBe(false);
  data.feedback = "UNTRUSTED"; data.strengths = ["UNTRUSTED"]; data.improvements = ["UNTRUSTED"];
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(data), { status: 200 })));
  const safe = await getPracticeReview(data.session_id);
  expect(safe.review).toBeNull(); expect(safe.feedback).not.toContain("UNTRUSTED");
  const model = resultExperience(data);
  expect(JSON.stringify([model.well, model.priorities, model.summary])).not.toContain("UNTRUSTED");
});
it("rejects response score inconsistent with trusted review", async () => {
  const data: any = structuredClone(sample); data.score = 0;
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(data), { status: 200 })));
  expect((await getPracticeReview(data.session_id)).review).toBeNull();
});
it("renders natural corrections as text, never HTML", async () => {
  const r: any = structuredClone(sample.review), g = r.ai_assessment.criteria.grammar;
  g.finding = "ISSUE_IDENTIFIED"; g.focus = "GRAMMAR_CONTROL"; g.guidance = "Check verb forms.";
  g.corrections = [{ evidence: structuredClone(g.evidence), corrected_text: "<img src=x onerror=alert(1)>", explanation: "A synthetic suggestion." }];
  expect(validReview(r)).toBe(true);
  await act(async () => root.render(<LearningReview review={r as Review} />));
  expect(host.textContent).toContain("Suggested corrected excerpt:"); expect(host.querySelector("img")).toBeNull();
});
for (const page of ["Result", "History"]) it(`${page} loads the same trusted v5 endpoint feedback`, async () => {
  const data: any = structuredClone(sample);
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(data), { status: 200 })));
  db.row = { id: data.session_id, student_id: "synthetic-owner", skill: "writing", score: data.score,
    cefr_level_at_session: "B1", feedback: "UNTRUSTED", strengths: ["UNTRUSTED"], improvements: ["UNTRUSTED"],
    score_breakdown: data.score_breakdown, material_id: "synthetic-material", created_at: "2026-01-01T00:00:00Z", duration_seconds: 100 };
  router = createMemoryRouter([{ path: "/result", element: <Result /> }, { path: "/history/:id", element: <PracticeDetail /> }],
    { initialEntries: [page === "Result" ? `/result?session=${data.session_id}` : `/history/${data.session_id}`] });
  await act(async () => { root.render(<RouterProvider router={router!} />); await new Promise(resolve => setTimeout(resolve, 30)); });
  expect(host.textContent).toContain("Your Writing Assessment");
  expect(host.textContent).toContain(data.review.ai_assessment.criteria.grammar.explanation);
  expect(host.textContent).not.toContain("UNTRUSTED");
});
