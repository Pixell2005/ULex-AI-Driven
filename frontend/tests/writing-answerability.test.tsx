import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import WritingTaskContext from "../src/components/WritingTaskContext";
import LearningReview from "../src/components/LearningReview";
import ResultExperience from "../src/components/ResultExperience";
import { validReview } from "../src/lib/review";
import { validPublicWritingTask } from "../src/lib/writing-task-validation";
import fixtures from "./writing-v5-policy-fixtures.json";

let host: HTMLDivElement, root: ReturnType<typeof createRoot>;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
const context = "Synthetic teaching passage: plants need water and light.\nÉcole 水 🌿. Same. Same.";
const sample = () => {
  const data: any = structuredClone(fixtures.find(x => x.level === "B1" && x.criterion === "grammar" && x.band === "DEVELOPING")!);
  Object.assign(data.review.task, { version: 2, category: "SOURCE_DEPENDENT", context });
  return data;
};

it("new public task and historical task validate without exposing private source", () => {
  const d = sample(); expect(validPublicWritingTask(d.review.task)).toBe(true); expect(validReview(d.review)).toBe(true);
  const old = structuredClone(d.review); old.task.version = 1; delete old.task.context; delete old.task.category;
  expect(validReview(old)).toBe(true);
  for (const value of [null, "", " ", "x".repeat(5001), 2, {}]) {
    const invalid = structuredClone(d.review); invalid.task.context = value;
    expect(validReview(invalid)).toBe(false); expect(validPublicWritingTask(invalid.task)).toBe(false);
  }
  const extra = structuredClone(d.review); extra.task.owner_id = "PRIVATE"; expect(validReview(extra)).toBe(false);
});

it("self-contained task has no empty context section", async () => {
  const d = sample(); Object.assign(d.review.task, { category: "SELF_CONTAINED", context: null });
  expect(validReview(d.review)).toBe(true);
  await act(async () => root.render(<WritingTaskContext task={d.review.task}/>));
  expect(host.textContent).toBe("");
  d.review.task.context = "Unexpected passage"; expect(validReview(d.review)).toBe(false);
});

for (const width of [360, 1280]) it(`context readable at ${width}: exact text, keyboard scrolling, no HTML injection`, async () => {
  const d = sample(); d.review.task.context += " <script>unsafe()</script>";
  Object.defineProperty(window, "innerWidth", { configurable: true, value: width });
  await act(async () => root.render(<WritingTaskContext task={d.review.task}/>));
  const region = host.querySelector('[aria-label="Reading passage text"]') as HTMLElement;
  expect(region.textContent).toBe(d.review.task.context); expect(region.tabIndex).toBe(0);
  expect(region.className).toContain("overflow-y-auto"); expect(region.className).toContain("whitespace-pre-wrap");
  expect(host.querySelector("script")).toBeNull(); expect(host.textContent).toContain("not a direct quotation");
});

it("Result and History shared trusted component preserve identical context, score and review", async () => {
  const d = sample(); const before = JSON.stringify(d.review);
  await act(async () => root.render(<ResultExperience data={d} onNavigate={() => {}}/>));
  const result = host.querySelector('[aria-label="Reading passage text"]')?.textContent;
  expect(result).toBe(context);
  await act(async () => root.render(<LearningReview review={d.review}/>));
  expect(host.querySelector('[aria-label="Reading passage text"]')?.textContent).toBe(result);
  expect(host.textContent).toContain("What went well"); expect(host.textContent).toContain("Next learning goal");
  expect(JSON.stringify(d.review)).toBe(before);
});
