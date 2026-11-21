import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
const api = vi.hoisted(() => ({ review: vi.fn(), row: null as any }));
vi.mock("../src/lib/backend", () => ({ getPracticeReview: api.review }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "student" } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: { from: (table: string) => {
  const q: any = {}; for (const k of ["select", "eq"]) q[k] = () => q;
  q.maybeSingle = async () => ({ data: table === "practice_sessions" ? api.row : { title: "Material" }, error: null }); return q;
} } }));
import LearningReview from "../src/components/LearningReview";
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import { validReview } from "../src/lib/review";
import type { LearningReview as Review } from "../src/lib/backend";

function saved(): Review {
  return { version: 2, skill: "writing", basis: "Submitted writing text", task_reference: "Describe your morning routine.",
    answer_word_count: 9, improved_version: null, criteria_reviews: [
      { criterion: "content", score: 65, feedback_mode: "DEVELOPMENTAL_FEEDBACK", development_kind: "MISSING_DETAIL",
        what_was_good: "Your submitted response is available for revision.", issue: "Develop the supporting detail for this task.",
        evidence_from_student_answer: null, correction: null, improved_example: null,
        explanation: "Choose one point in your response and add a concrete detail or reason that is true for you. Connect it to the task.",
        guidance: "Choose one point in your response and add a concrete detail or reason that is true for you. Connect it to the task.",
        practice_tip: "After each main point, ask what relevant detail you can truthfully add.",
        hypothetical_example: "[Your point] because [a reason that is true for you]." },
      { criterion: "grammar", score: 70, feedback_mode: "LOCAL_CORRECTION", development_kind: null,
        what_was_good: "A clear sentence.", issue: "Missing destination preposition.", evidence_from_student_answer: "I go campus.",
        correction: "I go to campus.", improved_example: "I go to campus.", explanation: "Use to before the destination.",
        practice_tip: "Practice destinations.", guidance: null, hypothetical_example: null },
      ...["vocabulary", "organization"].map(criterion => ({ criterion, score: 80, feedback_mode: "NO_ISSUE" as const,
        development_kind: null, what_was_good: "Understandable wording.", issue: null, evidence_from_student_answer: null,
        correction: null, improved_example: null, explanation: "The wording supports this response.", practice_tip: "Keep expressing your own ideas.",
        guidance: null, hypothetical_example: null })),
    ] };
}
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter> | undefined;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  api.review.mockReset().mockResolvedValue({ success: true, session_id: "owned", skill: "writing", score: 74,
    feedback: "Develop your response.", review: saved() });
  api.row = { id: "owned", skill: "writing", score: 74, feedback: "Develop your response.", created_at: "2026-10-17", material_id: "material" };
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); router = undefined; host.remove(); });
async function mount(Page: typeof Result | typeof PracticeDetail) {
  router = createMemoryRouter([{ path: "/result", element: <Page /> }, { path: "/detail/:id", element: <Page /> }],
    { initialEntries: [Page === Result ? "/result?session=owned" : "/detail/owned"] });
  await act(async () => root.render(<RouterProvider router={router!} />));
}
it("Writing v2 developmental weakness is never a fictional correction or handled-well claim", async () => {
  expect(validReview(saved())).toBe(true);
  await act(async () => root.render(<LearningReview review={saved()} />));
  const details = [...host.querySelectorAll("details")]; expect(details).toHaveLength(4);
  const content = details[0].textContent!;
  expect(content).toContain("Development focus:"); expect(content).toContain("Suggested next step:");
  expect(content).not.toContain("Handled well:"); expect(content).not.toContain("Correction:"); expect(content).not.toContain("Your words:");
  expect(content).toContain("Hypothetical example — not your statement:");
  expect(details[1].textContent).toContain("Your words: “I go campus.”");
  expect(details[1].textContent).toContain("Correction: I go to campus.");
  expect(details[2].textContent).toContain("Handled well:");
});
it.each([Result, PracticeDetail])("%s displays completed Writing v2 through saved-review retrieval", async Page => {
  await mount(Page); expect(api.review).toHaveBeenCalledWith("owned");
  expect(host.textContent).toContain("74%"); expect(host.textContent).toContain("Development focus:");
  expect(host.textContent).toContain("Task: Describe your morning routine."); expect(host.querySelectorAll("details")).toHaveLength(4);
});
it("developmental evidence, when supplied, is shown without a correction comparison", async () => {
  const data = saved(); data.criteria_reviews![0].evidence_from_student_answer = "I study English.";
  await act(async () => root.render(<LearningReview review={data} />));
  const content = host.querySelector("details")!.textContent!;
  expect(content).toContain("Your words: “I study English.”"); expect(content).not.toContain("Correction:");
});
it.each([
  { correction: "I visited Paris." }, { improved_example: "I visited Paris." }, { feedback_mode: "NO_ISSUE" },
  { feedback_mode: "invented" }, { development_kind: "GRAMMAR" }, { criterion: "grammar" }, { score: 101 }, { score: true },
])("malformed developmental row %j cannot render", async changes => {
  const data = saved(); Object.assign(data.criteria_reviews![0], changes);
  expect(validReview(data)).toBe(false); await act(async () => root.render(<LearningReview review={data} />)); expect(host.textContent).toBe("");
});
it("v2 cannot change another skill contract or add a full invented answer", () => {
  expect(validReview({ ...saved(), skill: "speaking" })).toBe(false);
  expect(validReview({ ...saved(), improved_version: "I visited Paris." })).toBe(false);
  expect(validReview({ ...saved(), question_reviews: [] })).toBe(false);
});
it("historical v1 rows retain their existing meaning and display", async () => {
  const data = saved(); data.version = 1; delete data.skill; delete data.task_reference; delete data.answer_word_count;
  data.criteria_reviews = data.criteria_reviews!.slice(1);
  data.criteria_reviews.push({ ...data.criteria_reviews[1], criterion: "content" });
  for (const row of data.criteria_reviews) { delete row.feedback_mode; delete row.development_kind; delete row.guidance; delete row.hypothetical_example; }
  expect(validReview(data)).toBe(true); await act(async () => root.render(<LearningReview review={data} />));
  expect(host.textContent).toContain("Correction: I go to campus."); expect(host.textContent).toContain("Handled well:");
  expect(host.textContent).not.toContain("Development focus:");
});
