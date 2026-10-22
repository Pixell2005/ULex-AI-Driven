import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixtures from "./writing-v4-fixtures.json";
import oldFixtures from "./writing-v3-fixtures.json";
const db = vi.hoisted(() => ({ row: null as any }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "synthetic-owner" } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: { getSession: async () => ({ data: { session: { access_token: "offline-only" } }, error: null }) },
  from: (table: string) => { const q: any = {}; q.select = q.eq = () => q;
    q.maybeSingle = async () => ({ data: table === "materials" ? { title: "Synthetic material" } : db.row, error: null }); return q; },
} }));
import LearningReview from "../src/components/LearningReview";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import Result from "../src/pages/student/Result";
import { getPracticeReview, type EvaluateResponse, type LearningReview as Review } from "../src/lib/backend";
import { validReview } from "../src/lib/review";
import { resultExperience } from "../src/lib/resultExperience";
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter> | undefined;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); router = undefined; host.remove(); vi.unstubAllGlobals(); });
for (const sample of fixtures) it(`${sample.level}/${sample.case}: renders trusted explanation and base v3 assessment`, async () => {
  const data = sample as unknown as EvaluateResponse;
  expect(validReview(data.review)).toBe(true);
  await act(async () => root.render(<LearningReview review={data.review} />));
  expect(host.textContent).toContain("Your Writing Score Explained");
  expect(host.textContent).toContain("25%"); expect(host.textContent).toContain("awaiting Teacher validation");
  for (const x of sample.review.score_explanations) {
    expect(host.textContent).toContain(x.interpretation); expect(host.textContent).toContain(x.guidance);
    expect(host.textContent).toContain(x.basis[0].evidence.text);
  }
  const model = resultExperience({ ...data, feedback: "UNTRUSTED", strengths: ["UNTRUSTED"], improvements: ["UNTRUSTED"] });
  expect(JSON.stringify([model.well, model.priorities, model.summary])).not.toContain("UNTRUSTED");
  for (const [i, row] of sample.review.assessment.criteria.entries()) {
    if (row.mode !== "NO_ISSUE") expect(model.well).not.toContain(`${row.criterion}: ${sample.review.score_explanations[i].observations.join(" ")}`);
  }
});
const sample = fixtures.find(x => x.level === "B1" && x.case === "secure")!;
for (const [name, edit] of Object.entries({
  rubric: (r: any) => r.rubric_id = "foreign",
  reason: (r: any) => r.score_explanations[0].basis[0].code = "INVENTED",
  criterion: (r: any) => r.score_explanations[0].criterion = "grammar",
  band: (r: any) => r.score_explanations[0].band = "MINIMAL",
  total: (r: any) => r.assessment.score = 0,
  offset: (r: any) => r.score_explanations[0].basis[0].evidence.start = -1,
  quotation: (r: any) => r.score_explanations[0].basis[0].evidence.text = "Invented event.",
  prose: (r: any) => r.score_explanations[0].interpretation = "Invented student experience.",
  missing: (r: any) => r.score_explanations.pop(),
  unknown: (r: any) => r.extra = "untrusted",
  contradiction: (r: any) => r.assessment.coverage[0].status = "NOT_FULFILLED",
})) it(`rejects ${name} corruption without raw fallback`, async () => {
  const data: any = structuredClone(sample); edit(data.review);
  expect(validReview(data.review)).toBe(false);
  Object.assign(data, { feedback: "UNTRUSTED", strengths: ["UNTRUSTED"], improvements: ["UNTRUSTED"] });
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(data), { status: 200 })));
  const safe = await getPracticeReview(data.session_id);
  expect(safe.review).toBeNull(); expect(safe.strengths).toEqual([]); expect(safe.feedback).not.toContain("UNTRUSTED");
});
it("actual Result and History use the same v4 presentation and exclude raw row prose", async () => {
  const data = structuredClone(sample);
  db.row = { id: data.session_id, skill: "writing", score: data.score, score_breakdown: data.score_breakdown,
    cefr_level_at_session: "B1", material_id: "synthetic-material", created_at: "2026-10-19", duration_seconds: 30,
    feedback: "UNTRUSTED", strengths: ["UNTRUSTED"], improvements: ["UNTRUSTED"] };
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(data), { status: 200 })));
  router = createMemoryRouter([{ path: "/result", element: <Result /> }, { path: "/history/:id", element: <PracticeDetail /> }],
    { initialEntries: [`/result?session=${data.session_id}`] });
  await act(async () => root.render(<RouterProvider router={router!} />));
  for (const x of data.review.score_explanations) expect(host.textContent).toContain(x.interpretation);
  await act(async () => router!.navigate(`/history/${data.session_id}`));
  expect(host.textContent).toContain("Your Writing Score Explained"); expect(host.textContent).not.toContain("UNTRUSTED");
  for (const x of data.review.score_explanations) expect(host.textContent).toContain(x.interpretation);
});
it("does not invent explanations for historical v3", async () => {
  expect(validReview(oldFixtures[0].review)).toBe(true);
  await act(async () => root.render(<LearningReview review={oldFixtures[0].review as unknown as Review} />));
  expect(host.textContent).not.toContain("Your Writing Score Explained"); expect(host.textContent).toContain("Writing Review");
});
it("rejects top-level score mismatch but accepts score-breakdown key reordering", async () => {
  const data: any = structuredClone(sample);
  data.score_breakdown = Object.fromEntries(Object.entries(data.score_breakdown).reverse());
  const response = () => new Response(JSON.stringify(data), { status: 200 });
  vi.stubGlobal("fetch", vi.fn(async () => response()));
  expect((await getPracticeReview(data.session_id)).review?.version).toBe(4);
  data.score = 0; expect((await getPracticeReview(data.session_id)).review).toBeNull();
});
