import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { inflateSync } from "node:zlib";
import LearningReview from "../src/components/LearningReview";
import { resultFixture } from "./dynamic-result-fixtures";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8").replace(/\r\n/g, "\n");
// Source-only historical comparison; current v3 components are tested directly.
function beforeWritingV3(name:string,raw:Buffer) {
  const speaking=JSON.parse(read("../../backend/tests/speaking_native_preservation.json")).changes[name];
  if(speaking && createHash("sha256").update(raw).digest("hex")===speaking.new) {
    raw=inflateSync(Buffer.from(speaking.before_zlib,"base64"));
    expect(createHash("sha256").update(raw).digest("hex")).toBe(speaking.old);
  }
  const visible=JSON.parse(read("../../backend/tests/writing_answerability_preservation.json")).changes[name];
  if(visible && createHash("sha256").update(raw).digest("hex")===visible.new) {
    raw=inflateSync(Buffer.from(visible.before_zlib,"base64"));
    expect(createHash("sha256").update(raw).digest("hex")).toBe(visible.old);
  }
  const ai=JSON.parse(read("../../backend/tests/writing_ai_first_preservation.json")).changes[name];
  if(ai) {
    expect(createHash("sha256").update(raw).digest("hex")).toBe(ai.new);
    raw=inflateSync(Buffer.from(ai.before_zlib,"base64"));
    expect(createHash("sha256").update(raw).digest("hex")).toBe(ai.old);
  }
  // Strip only the hash-pinned approved v4 delta for this static comparison.
  // Runtime tests above/below still import the actual current components.
  const v4=JSON.parse(read("../../backend/tests/writing_v4_preservation.json")).changes[name];
  if(v4) {
    expect(createHash("sha256").update(raw).digest("hex")).toBe(v4.new);
    raw=inflateSync(Buffer.from(v4.before_zlib,"base64"));
    expect(createHash("sha256").update(raw).digest("hex")).toBe(v4.old);
  }
  const manifest=JSON.parse(read("../../backend/tests/writing_v3_preservation.json"));
  const delta=manifest.changes[name];
  if(!delta)return raw;
  expect(createHash("sha256").update(raw).digest("hex")).toBe(delta.new);
  const old=inflateSync(Buffer.from(delta.before_zlib,"base64"));
  expect(createHash("sha256").update(old).digest("hex")).toBe(delta.old);
  return old;
}
it("rejects unknown changes outside the exact AI-first presentation delta", () => {
  const path="../src/components/LearningReview.tsx";
  const raw=readFileSync(new URL(path,import.meta.url));
  expect(() => beforeWritingV3("frontend/src/components/LearningReview.tsx", Buffer.concat([raw,Buffer.from("\n// unapproved\n")]))).toThrow();
});
it("rejects unknown Exercise edits outside the exact visible-context delta", () => {
  const path="../src/pages/student/Exercise.tsx";
  const raw=readFileSync(new URL(path,import.meta.url));
  expect(() => beforeWritingV3("frontend/src/pages/student/Exercise.tsx",Buffer.concat([raw,Buffer.from("\n// UNKNOWN\n")]))).toThrow();
});
const exercise = read("../src/pages/student/Exercise.tsx");
const match = /  function fmt\(s: number\) \{([\s\S]*?)\n  \}/;
const format = new Function("s", exercise.match(match)![1]) as (s: number) => string;
it.each([[0,"00:00"],[5,"00:05"],[65,"01:05"],[76.312,"01:16"],[3599.9,"59:59"],
  [NaN,"00:00"],[Infinity,"00:00"],[-Infinity,"00:00"],[-5,"00:00"]])("duration %s displays %s", (value, expected) => {
  expect(format(value as number)).toBe(expected);
});
it("changes only the existing display formatter, preserving media and navigation behavior", () => {
  // Reverse only the independently tested Writing policy presentation delta
  // for this historical source comparison. Runtime tests render current code.
  const remediation=JSON.parse(read("../../backend/tests/generalization_remediation_preservation.json"));
  const delta=remediation.changes["frontend/src/pages/student/Exercise.tsx"];
  const sourcePath="../src/pages/student/Exercise.tsx";
  const raw=beforeWritingV3("frontend/src/pages/student/Exercise.tsx",readFileSync(new URL(sourcePath,import.meta.url)));
  expect(createHash("sha256").update(raw).digest("hex")).toBe(delta.new);
  const original=inflateSync(Buffer.from(delta.before_zlib,"base64"));
  expect(createHash("sha256").update(original).digest("hex")).toBe(delta.old);
  const historicalExercise=original.toString("utf8").replace(/\r\n/g,"\n");
  const before = read("../../docs/final-stabilization-before-frontend__src__pages__student__Exercise.tsx.txt");
  const message = '            skill === "writing"\n' +
    '              ? "Writing evaluation failed. Your answer has not been saved as a completed practice. You can retry while remaining on this page. Leaving may lose your unsaved text."\n' +
    '              : `Exercise saved but evaluation failed: ${msg}. ` +';
  expect(historicalExercise.split(message)).toHaveLength(2);
  expect(historicalExercise.replace(message, '            `Exercise saved but evaluation failed: ${msg}. ` +')
    .replace(match, before.match(match)![0])).toBe(before);
});
it("preserves prior review styling after exact approved Writing v2 presentation changes", () => {
  const before = read("../../docs/final-stabilization-before-frontend__src__components__LearningReview.tsx.txt");
  // This is a historical source assertion only. The Writing and objective
  // behavior tests below render the actual current component, never this source.
  const manifest = JSON.parse(read("../../backend/tests/architecture_repair_preservation.json"));
  const approved = manifest.changes["frontend/src/components/LearningReview.tsx"];
  const sourcePath = "../src/components/LearningReview.tsx";
  const actual = beforeWritingV3("frontend/src/components/LearningReview.tsx",readFileSync(new URL(sourcePath, import.meta.url)));
  expect(createHash("sha256").update(actual).digest("hex")).toBe(approved.new);
  const original = inflateSync(Buffer.from(approved.before_zlib, "base64"));
  expect(createHash("sha256").update(original).digest("hex")).toBe(approved.old);
  const current = original.toString("utf8").replace(/\r\n/g, "\n")
    .replace(' open={!q.is_correct} className="mt-4 border-t border-gray-100 pt-4"', ' open={!q.is_correct}')
    .replace('className="mt-3 min-w-0 rounded-xl border border-brand-100 bg-brand-50 p-4 space-y-3 break-words"', 'className="mt-3 space-y-3"');
  expect(current).toBe(before);
});

let host: HTMLDivElement, root: Root;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("Offline test: HTTP forbidden"); }));
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.unstubAllGlobals(); });
for (const skill of ["reading", "listening"]) it(`${skill} keeps native Review/Explore defaults, toggles, content and card ownership`, async () => {
  const data = resultFixture(40, skill), review = data.review!;
  const original = JSON.stringify(review);
  await act(async () => root.render(<LearningReview review={review} />));
  const articles = Array.from(host.querySelectorAll("article"));
  expect(articles).toHaveLength(5);
  for (const [index, article] of articles.entries()) {
    const q = review.question_reviews![index];
    const details = article.querySelector("details")!;
    const summary = details.querySelector("summary")!;
    const inner = details.querySelector("div")!;
    expect(details.open).toBe(!q.is_correct);
    expect(summary.textContent).toBe(q.is_correct ? "Explore this answer" : "Review this answer");
    expect(article.classList.contains("result-review")).toBe(true);
    expect(details.classList.contains("border-t")).toBe(true);
    for (const name of ["rounded-xl", "border", "bg-brand-50", "p-4", "min-w-0", "break-words"]) expect(inner.classList.contains(name)).toBe(true);
    const text = details.textContent;
    expect(text).toContain("Review focus:"); expect(text).toContain("Practice tip:");
    expect(article.textContent).toContain(q.selected_answer);
    await act(async () => summary.click()); expect(details.open).toBe(q.is_correct);
    expect(details.textContent).toBe(text);
    await act(async () => summary.click()); expect(details.open).toBe(!q.is_correct);
    expect(details.textContent).toBe(text);
  }
  expect(JSON.stringify(review)).toBe(original);
  expect(fetch).not.toHaveBeenCalled();
});
