import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import ResultExperience from "../src/components/ResultExperience";
import { resultExperience, questionFeedback } from "../src/lib/resultExperience";
import { resultFixture } from "./dynamic-result-fixtures";
import writingFixtures from "./writing-v3-fixtures.json";
import { validReview } from "../src/lib/review";

let host: HTMLDivElement, root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("Unexpected live request"); }));
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals(); });

for (const skill of ["reading", "listening"]) it.each([0, 20, 40, 60, 80, 100])(`${skill} %i stays proportional and uses available features`, async score => {
  const data = resultFixture(score, skill);
  data.improvements = ["Review the passage or replay the audio and focus on the question details."];
  if (skill === "listening") data.listening_context = { version: 1, objective: "Understand this saved announcement.", level: "C2", audio_review_available: false };
  const before = JSON.stringify(data);
  await act(async () => root.render(<ResultExperience data={data} onNavigate={() => {}} />));
  expect(host.textContent).toContain(`${score / 20} of 5 correct`);
  expect(host.textContent).not.toContain("Good comprehension");
  expect(host.textContent).not.toMatch(/replay|prepare review audio/i);
  if (skill === "reading") expect(host.textContent).not.toMatch(/audio|transcript/i);
  if (score === 20) {
    const model = resultExperience(data);
    expect(model.well.join(" ")).toContain("Question 1");
    expect(model.summary).not.toMatch(/excellent|strong result|mastery/i);
  }
  if (score === 100) expect(host.textContent).not.toContain("Needs more practice");
  expect(JSON.stringify(data)).toBe(before);
  expect(fetch).not.toHaveBeenCalled();
});

it.each(["reading", "listening"])("%s legacy fallback never repeats mixed-skill canned advice", async skill => {
  const data = resultFixture(20, skill);
  data.review = null;
  data.feedback = "Good comprehension. Review the passage or replay the audio.";
  data.improvements = ["Review the passage or replay the audio."];
  await act(async () => root.render(<ResultExperience data={data} onNavigate={() => {}} />));
  expect(host.textContent).toContain("20%");
  expect(host.textContent).not.toMatch(/Good comprehension|replay/i);
  expect(host.textContent).toMatch(/unavailable|could not be confirmed/);
});

it("Listening replay guidance is conditional on the saved capability", async () => {
  const data = resultFixture(20, "listening");
  data.listening_context = { version: 1, objective: "Understand this saved announcement.", level: "B1", audio_review_available: true };
  await act(async () => root.render(<ResultExperience data={data} onNavigate={() => {}} />));
  expect(host.textContent).toMatch(/replay/i);
  expect(host.textContent).toContain("Prepare review audio");
  expect(fetch).not.toHaveBeenCalled();
  expect(questionFeedback(data.review!.question_reviews![0], true).tip).not.toMatch(/replay/i);
});

it("Writing v3 never puts an erroneous quoted fragment under strengths", () => {
  const data: any = structuredClone(writingFixtures.find((f: any) => f.review.criteria_reviews.some((c: any) => c.issue))!);
  expect(validReview(data.review)).toBe(true);
  const model = resultExperience(data);
  for (const row of data.review.criteria_reviews.filter((c: any) => c.issue && c.evidence_from_student_answer)) {
    expect(model.well.join(" ")).not.toContain(`Your words: “${row.evidence_from_student_answer}”`);
  }
});

for (const skill of ["speaking", "writing"]) it.each([20, 60, 90])(`${skill} %i retains criterion scores without objective templates`, async score => {
  const data = resultFixture(score, skill);
  data.strengths = ["Your response includes one relevant daily activity."];
  data.improvements = ["Develop the explanation required by the task."];
  await act(async () => root.render(<ResultExperience data={data} onNavigate={() => {}} />));
  expect(host.textContent).toContain(`${score}%`);
  expect(host.textContent).toMatch(/content/i);
  expect(host.textContent).not.toMatch(/Good comprehension|replay|Review the passage/i);
  expect(fetch).not.toHaveBeenCalled();
});
