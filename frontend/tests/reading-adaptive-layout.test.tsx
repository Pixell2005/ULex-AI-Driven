import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import ReadingWorkspace, { Passage, readingLayout } from "../src/components/ReadingWorkspace";
import { cases, navigationQuestions } from "./reading-layout-fixtures";
let host: HTMLDivElement, root: Root;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
for (const fixture of cases) it(`preserves exact content and options: ${fixture.name}`, async () => {
  const before = JSON.stringify(fixture);
  await act(async () => root.render(<ReadingWorkspace passage={fixture.passage} instruction="Read carefully." questions={fixture.questions}
    current={0} disabled={false} onSelect={() => {}} navigation={<button>Next</button>} />));
  expect(host.querySelector(".reading-passage-text")?.textContent).toBe(fixture.passage);
  expect(host.querySelector(".reading-question")?.textContent).toBe(fixture.questions[0].question);
  expect([...host.querySelectorAll(".reading-option > :last-child")].map(el => el.textContent)).toEqual(fixture.questions[0].options);
  expect(JSON.stringify(fixture)).toBe(before);
});
it("assigns bounded priorities for opposing and balanced demands", () => {
  const [short, passage, question, both] = cases;
  expect(readingLayout(short.passage, short.questions, 0, "Read").workspace).toBe("compact");
  expect(readingLayout(passage.passage, passage.questions, 0, "Read").priority).toBe("passage");
  expect(readingLayout(question.passage, question.questions, 0, "Read").priority).toBe("question");
  expect(readingLayout(both.passage, both.questions, 0, "Read").workspace).toBe("extended");
  expect(readingLayout(both.passage, both.questions, 0, "Read").priority).toBe("balanced");
});
it("marks speakers and lists without altering mixed wording or separators", async () => {
  const text = "A normal paragraph.\r\n\r\nMira: Hello there.\r\nNoah: Welcome!\r\n\r\n- First item\r\n2. Another item\r\nAn uncertain: prose line.";
  await act(async () => root.render(<Passage text={text} />));
  expect(host.textContent).toBe(text);
  expect([...host.querySelectorAll("strong")].map(el => el.textContent)).toEqual(["Mira:", "Noah:"]);
  expect(host.querySelectorAll(".reading-list-line")).toHaveLength(2);
});
it("keeps workspace mode stable across five different question lengths", () => {
  const layouts = navigationQuestions.map((_, i) => readingLayout(cases[4].passage, navigationQuestions, i, "Read"));
  expect(new Set(layouts.map(l => l.workspace)).size).toBe(1);
});
it("selection remains an accessible native button and resets only question scroll", async () => {
  const chosen: number[] = [];
  const render = (current: number, selected?: number) => <ReadingWorkspace passage={cases[4].passage} instruction="Read"
    questions={navigationQuestions} current={current} selected={selected} disabled={false} onSelect={i => chosen.push(i)} navigation={<button>Next</button>} />;
  await act(async () => root.render(render(0)));
  const passageBody = host.querySelector('[aria-label="Passage text"]')!;
  const questionBody = host.querySelector('[aria-label="Question and options"]')!;
  passageBody.scrollTop = 40; questionBody.scrollTop = 90;
  await act(async () => (host.querySelectorAll(".reading-option")[2] as HTMLButtonElement).click());
  expect(chosen).toEqual([2]);
  await act(async () => root.render(render(0, 2)));
  expect(host.querySelectorAll(".reading-option")[2].getAttribute("aria-pressed")).toBe("true");
  await act(async () => root.render(render(1)));
  expect(questionBody.scrollTop).toBe(0); expect(passageBody.scrollTop).toBe(40);
});
