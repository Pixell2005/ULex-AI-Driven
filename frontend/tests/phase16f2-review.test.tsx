import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const fixture = vi.hoisted(() => ({ review: vi.fn(), row: null as any, queries: [] as string[] }));
vi.mock("../src/lib/backend", () => ({ getPracticeReview: fixture.review }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "student" } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: { from: (table: string) => {
  fixture.queries.push(table); const q: any = {};
  for (const k of ["select", "eq"]) q[k] = () => q;
  q.maybeSingle = async () => ({ data: table === "practice_sessions" ? fixture.row : { title: "Material" }, error: null }); return q;
} } }));
import LearningReview from "../src/components/LearningReview";
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
const objective = {
  version: 1 as const, correct_count: 3, total_questions: 5, transcript: "PRIVATE TRANSCRIPT REVIEW FIXTURE",
  question_reviews: Array.from({ length: 5 }, (_, i) => ({ question_index: i, question: `Question text ${i}`,
    selected_option: i < 3 ? 0 : 1, selected_answer: i < 3 ? "5:30 AM" : "6:00 AM", correct_answer: "5:30 AM",
    is_correct: i < 3, explanation: "The sentence includes the answer.", evidence: "Maria wakes at 5:30 AM.", tip: i < 3 ? null : "Listen for time expressions." })),
};
const productive = {
  version: 1 as const, basis: "Whisper transcript text only; no audio assessment.",
  criteria_reviews: [{ criterion: "grammar", score: 70, what_was_good: "Your idea is clear.", issue: "Missing to.",
    evidence_from_student_answer: "I go campus.", correction: "I go to campus.", explanation: "Use go to + place.",
    improved_example: "I go to campus every day.", practice_tip: "Practice destinations." },
    { criterion: "content", score: 80, what_was_good: "You answered the question.", issue: null,
      evidence_from_student_answer: null, correction: null, explanation: "Handled well.", improved_example: null, practice_tip: "Keep sharing clear ideas." }],
  improved_version: "I go to campus.",
};
for (const criterion of ["vocabulary", "organization"]) productive.criteria_reviews.push({...productive.criteria_reviews[1], criterion});
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter>;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  fixture.review.mockReset().mockResolvedValue({ session_id: "owned", skill: "listening", score: 0, feedback: "Saved feedback", review: { ...objective, correct_count: 0, question_reviews: objective.question_reviews.map(q => ({ ...q, is_correct: false, selected_option: 1, selected_answer: "6:00 AM" })) } });
  fixture.row = { id: "owned", skill: "listening", score: 0, feedback: "Saved feedback", created_at: "2026-10-01", material_id: "material" };
  fixture.queries = []; host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); });
async function mount(element: React.ReactNode, entry: any = "/test") {
  router = createMemoryRouter([{ path: "/test", element }, { path: "/detail/:id", element }], { initialEntries: [entry] });
  await act(async () => root.render(<RouterProvider router={router} />));
}
it("all five objective reviews include both correct and wrong explanations and evidence", async () => {
  await mount(<LearningReview review={objective} skill="listening" audioReviewAvailable />);
  expect(host.querySelectorAll("article")).toHaveLength(5); expect(host.textContent).toContain("3 of 5 correct");
  expect(host.textContent).toContain("Your answer: 6:00 AM"); expect(host.textContent).toContain("Correct answer: 5:30 AM");
  expect(host.querySelectorAll("blockquote")).toHaveLength(5); expect(host.textContent).toContain("Replay the relevant audio");
});
it.each([Result, PracticeDetail])("%s completed zero transcript defaults hidden and toggles", async Page => {
  await mount(<Page />, Page === Result ? "/test?session=owned" : "/detail/owned");
  expect(host.textContent).toContain("0%"); expect(host.textContent).not.toContain(objective.transcript);
  const toggle = host.querySelector<HTMLButtonElement>('button[aria-expanded="false"]')!;
  expect(toggle.textContent).toBe("Show Transcript"); await act(async () => toggle.click());
  expect(host.textContent).toContain(objective.transcript); expect(toggle.textContent).toBe("Hide Transcript");
  await act(async () => toggle.click()); expect(host.textContent).not.toContain(objective.transcript);
  expect(fixture.queries).not.toContain("exercise_questions");
});
it("unfinished PracticeDetail does not request review or reveal stale transcript", async () => {
  fixture.row.score = null; await mount(<PracticeDetail />, "/detail/owned");
  expect(fixture.review).not.toHaveBeenCalled(); expect(host.textContent).toContain("Practice not completed");
  expect(host.textContent).not.toContain("Show Transcript"); expect(host.textContent).not.toContain(objective.transcript);
});
it.each(["writing", "speaking"])("%s criterion correction explains exact words and clearly labels AI example", async skill => {
  fixture.review.mockResolvedValue({ session_id: "owned", skill, score: skill === "speaking" ? 78 : 70, review: productive });
  await mount(<Result />, "/test?session=owned");
  expect(host.querySelectorAll("details")).toHaveLength(4); expect(host.textContent).toContain("Your words: “I go campus.”");
  expect(host.textContent).toContain("Correction: I go to campus."); expect(host.textContent).toContain("Use go to + place.");
  expect(host.textContent).toContain(skill === "speaking" ? "Improved Example" : "Improved version — AI learning example");
  expect(host.textContent?.replace('Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.', "")).not.toMatch(/pronunciation|accent|intonation|speech rate|audio quality/i);
  expect(host.textContent).toContain(skill === "speaking" ? "Assessment:" : "Handled well:");
});
it.each([Result, PracticeDetail])("%s historical session keeps original feedback without fabricating review", async Page => {
  fixture.review.mockResolvedValue({ session_id: "owned", skill: "reading", score: 60, feedback: "Historical feedback", strengths: ["Original strength"], review: null });
  fixture.row = { ...fixture.row, skill: "reading", score: 60, feedback: "Historical feedback", strengths: ["Original strength"] };
  await mount(<Page />, Page === Result ? "/test?session=owned" : "/detail/owned");
  expect(host.textContent).toContain("60%"); expect(host.textContent).toContain("Historical feedback");
  expect(host.textContent).toContain("Original strength"); expect(host.textContent).not.toContain("Answer Review");
});
it("historical navigation-only Result without a session locator stays empty", async () => {
  await mount(<Result />, { pathname: "/test", state: { skill: "reading", score: 0, feedback: "Original feedback" } });
  expect(host.textContent).toContain("No result available"); expect(host.textContent).not.toContain("Original feedback"); expect(fixture.review).not.toHaveBeenCalled();
});
it("review failure preserves saved PracticeDetail feedback and reports retry limitation", async () => {
  fixture.review.mockRejectedValue(new Error("offline")); await mount(<PracticeDetail />, "/detail/owned");
  expect(host.textContent).toContain("Saved feedback"); expect(host.textContent).toContain("Detailed review could not be loaded");
});
it("refresh recovers Result by session query without navigation state", async () => {
  await mount(<Result />, "/test?session=owned"); expect(fixture.review).toHaveBeenCalledWith("owned");
  expect(host.textContent).toContain("You answered 0 of 5 questions correctly."); expect(host.textContent).toContain("Answer Review");
});
