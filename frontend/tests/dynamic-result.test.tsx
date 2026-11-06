import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import ResultExperience from "../src/components/ResultExperience";
import { performance, questionFeedback, questionFocus, resultExperience } from "../src/lib/resultExperience";
import { resultFixture, prompts } from "./dynamic-result-fixtures";
let host: HTMLDivElement, root: Root;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const scores = [0,20,40,60,80,100];
const labels = ["Needs focused practice","Needs focused practice","Needs more practice","Developing","Strong","Excellent"];
for (const skill of ["reading","listening","writing","speaking"]) it.each(scores)(`${skill} score %i uses coherent header, strengths, priorities and summary`, async score => {
  const data = resultFixture(score, skill), model = resultExperience(data);
  await act(async () => root.render(<ResultExperience data={data} onNavigate={() => {}} />));
  // This fixture's legacy Writing review has no pinned academic rubric; do not infer a global band.
  expect(model.band.label).toBe(skill === "writing" ? "Saved Writing score" : labels[scores.indexOf(score)]);
  expect(host.querySelector("h1")?.textContent).toBe(skill === "speaking" ? "Speaking Practice" : model.band.heading);
  expect(host.textContent).toContain(`${score}%`); expect(host.textContent).toContain(skill === "speaking" ? data.feedback : model.summary);
  expect(host.textContent?.replace('Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.', "")).not.toMatch(/stored correct|evidence ID|correct_index|You improved|getting better/i);
  if (skill !== "speaking") expect(host.textContent?.replace('Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.', "")).not.toMatch(/Good comprehension/i);
  expect(model.priorities.length).toBeLessThanOrEqual(3);
  if (model.rows) { expect(host.textContent).toContain(`${score/20} of 5 correct`); expect(model.well.join(" ")).toContain(score ? `You answered ${score/20}` : "completed all 5"); }
  if (skill === "reading") expect(host.textContent?.replace('Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.', "")).not.toMatch(/audio|replay|transcript/i);
  if (skill === "speaking") { expect(host.textContent).toContain("Audio features are not assessed"); expect(host.textContent?.replace('Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.', "")).not.toMatch(/pronunciation|accent|intonation|speed|audio quality/i); }
});
it.each(prompts.map((q,i) => [q, ["Detail","Main Idea","Vocabulary","Cause & Effect","Inference"][i]]))("%s gets cautious type-aware feedback for both outcomes", (question, focus) => {
  expect(questionFocus(question)).toBe(focus);
  for (const is_correct of [true,false]) { const q = resultFixture(0).review!.question_reviews![0]; const f = questionFeedback({...q, question, is_correct});
    expect(f.focus).toBe(focus); expect(f.explanation).toContain(q.correct_answer); expect(f.tip).toBeTruthy(); expect(f.explanation).not.toMatch(/not supported|can be inferred because|stored correct/); }
});
it.each([0,60,100])("score %i keeps correctness and selected answer visible; missed details start open", async score => {
  await act(async () => root.render(<ResultExperience data={resultFixture(score)} onNavigate={() => {}} />));
  expect(host.querySelectorAll("article")).toHaveLength(5);
  expect(host.querySelectorAll("article details[open]")).toHaveLength(5-score/20);
  expect(host.querySelectorAll("article > p")).toHaveLength(10+5-score/20);
  expect(host.querySelectorAll("summary")).toHaveLength(5);
});
it("does not fabricate categories for ambiguous question wording or contradictory score", () => {
  expect(questionFocus("Question one")).toBe("Question review");
  const data=resultFixture(60); data.score=0; const model=resultExperience(data); expect(model.rows).toBeNull(); expect(model.review).toBeNull(); expect(model.breakdown).toEqual([]);
});
it("multiple questions per focus report counts; single questions do not get precision bars", () => {
  const data=resultFixture(40); data.review!.question_reviews!.forEach(q => {q.question=prompts[0];});
  expect(resultExperience(data).breakdown).toEqual([{name:"Detail",correct:2,total:5}]);
});
it("skill substitutions preserve the word context", () => {
  const q = {...resultFixture(0).review!.question_reviews![0], question:prompts[2], question_index:0, is_correct:true};
  expect(questionFeedback(q).tip).toContain("context");
  expect(resultExperience(resultFixture(40)).priorities.join(" ")).toContain("context");
});
it("long content renders as text and navigation only uses existing safe routes", async () => {
  const navigate=vi.fn(), data=resultFixture(40,"reading",true); data.review!.question_reviews![0].selected_answer="<script>unsafe()</script>";
  await act(async () => root.render(<ResultExperience data={data} onNavigate={navigate} />));
  expect(host.querySelector("script")).toBeNull(); expect(host.textContent).toContain("<script>unsafe()</script>");
  const buttons=host.querySelectorAll("nav button"); await act(async()=>{buttons[0].click();buttons[1].click();});
  expect(navigate.mock.calls).toEqual([["/student/practice"],["/student/history"]]);
});
