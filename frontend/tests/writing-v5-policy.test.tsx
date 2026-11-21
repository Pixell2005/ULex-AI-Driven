import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixtures from "./writing-v5-policy-fixtures.json";
import previous from "./writing-ai-first-fixtures.json";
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

for (const f of fixtures) it(`${f.level}/${f.criterion}/${f.band}: structured NO_ISSUE performance basis`, async () => {
  const data = f as unknown as EvaluateResponse;
  expect(validReview(data.review)).toBe(true);
  await act(async () => root.render(<LearningReview review={data.review} />));
  expect(host.textContent).toContain("Limited demonstrated performance");
  expect(host.textContent).toContain("No local error requiring correction was identified");
  expect(host.textContent).toContain("Development target — not a correction");
  const r = f.review.ai_assessment.criteria[f.criterion as keyof typeof f.review.ai_assessment.criteria];
  expect(host.textContent).toContain(r.performance_basis.task_expectation);
  expect(host.textContent).toContain(r.performance_basis.level_descriptor);
  expect(host.textContent).toContain(r.performance_basis.observation);
  expect(host.textContent).toContain(r.performance_basis.task_relation);
  expect(host.textContent).not.toContain("Suggested corrected excerpt:");
  const model = resultExperience({ ...data, feedback: "UNTRUSTED", strengths: ["UNTRUSTED"], improvements: ["UNTRUSTED"] });
  expect(JSON.stringify([model.well, model.priorities, model.summary])).not.toContain("UNTRUSTED");
});
const sample = fixtures.find(x => x.level === "B1" && x.criterion === "grammar" && x.band === "DEVELOPING")!;
for (const [name, edit] of Object.entries({
  missing: (r: any) => delete r.ai_assessment.criteria.grammar.performance_basis,
  generic: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.observation = "Needs improvement.",
  empty: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.task_relation = " ",
  foreign_criterion: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.code = "CONTENT_LIMITED_DEVELOPMENT",
  wrong_band_basis: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.code = "GRAMMAR_ACHIEVEMENT",
  fabricated_issue: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.code = "GRAMMAR_OBSERVED_ISSUE",
  unknown_anchor: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.task_anchor = "R999",
  task: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.task_expectation = "Another task",
  level: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.level_descriptor = "Another level",
  copied_quote: (r: any) => r.ai_assessment.criteria.grammar.performance_basis.observation = r.ai_assessment.criteria.grammar.evidence.text,
  repeated: (r: any) => Object.values(r.ai_assessment.criteria).forEach((x: any) => x.performance_basis.observation = "The response could express its intended meaning more effectively."),
  explanation: (r: any) => r.ai_assessment.criteria.grammar.explanation = "Unrelated explanation",
  guidance: (r: any) => r.ai_assessment.criteria.grammar.guidance = null,
  version: (r: any) => r.policy_revision = true,
  downgrade: (r: any) => delete r.policy_revision,
  coverage: (r: any) => r.ai_assessment.coverage[0].status = "NOT_FULFILLED",
  uncertainty: (r: any) => r.ai_assessment.criteria.grammar.confidence = "MATERIAL_UNCERTAINTY",
  score: (r: any) => r.ai_assessment.score = 0,
})) it(`rejects ${name} without showing raw fallback`, async () => {
  const data: any = structuredClone(sample); edit(data.review);
  expect(validReview(data.review)).toBe(false);
  data.feedback = "UNTRUSTED"; data.strengths = ["UNTRUSTED"]; data.improvements = ["UNTRUSTED"];
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(data), { status: 200 })));
  const safe = await getPracticeReview(data.session_id);
  expect(safe.review).toBeNull(); expect(safe.feedback).not.toContain("UNTRUSTED");
});
it("keeps untagged v5 saved reviews readable under their original contract", async () => {
  for (const f of previous) expect(validReview(f.review)).toBe(true);
  await act(async () => root.render(<LearningReview review={previous[0].review as unknown as Review} />));
  expect(host.textContent).toContain("Your Writing Assessment");
});
for (const page of ["Result", "History"]) it(`${page} shows trusted revision-2 performance basis`, async () => {
  const data: any = structuredClone(sample);
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(data), { status: 200 })));
  db.row = { id: data.session_id, student_id: "synthetic-owner", skill: "writing", score: data.score,
    cefr_level_at_session: "B1", feedback: "UNTRUSTED", strengths: ["UNTRUSTED"], improvements: ["UNTRUSTED"],
    score_breakdown: data.score_breakdown, material_id: "synthetic-material", created_at: "2026-01-01T00:00:00Z", duration_seconds: 100 };
  router = createMemoryRouter([{ path: "/result", element: <Result /> }, { path: "/history/:id", element: <PracticeDetail /> }],
    { initialEntries: [page === "Result" ? `/result?session=${data.session_id}` : `/history/${data.session_id}`] });
  await act(async () => { root.render(<RouterProvider router={router!} />); await new Promise(resolve => setTimeout(resolve, 30)); });
  expect(host.textContent).toContain("Limited demonstrated performance");
  expect(host.textContent).toContain(data.review.ai_assessment.criteria.grammar.performance_basis.task_expectation);
  expect(host.textContent).not.toContain("UNTRUSTED");
});
