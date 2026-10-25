import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { beforeEach, afterEach, it, expect } from "vitest";
import fixtures from "./writing-feedback-safeguards-fixtures.json";
import levels from "./writing-generalization-fixtures.json";
import LearningReview from "../src/components/LearningReview";
import { validReview } from "../src/lib/review";

let host: HTMLDivElement, root: Root;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });

for (const fixture of fixtures) it(`${fixture.control}: separates AI claims from verified originals without pretending to detect semantic errors`, async () => {
  const review: any = structuredClone(fixture.review);
  const before = JSON.stringify(review);
  // This acceptance is an explicit known academic limit, not an expected quality grade.
  expect(validReview(review)).toBe(true);
  await act(async () => root.render(<LearningReview review={review}/>));
  expect(host.textContent).toContain("Additional examples and other comments are from AI, not quotations from your answer");
  const originals = [...host.querySelectorAll("[data-writing-original]")];
  expect(originals.length).toBeGreaterThanOrEqual(4);
  const allowed = Object.values(review.ai_assessment.criteria).flatMap((r: any) => [r.evidence.text, ...r.corrections.map((c: any) => c.evidence.text)])
    .concat(review.ai_assessment.coverage.filter((c: any) => c.evidence).map((c: any) => c.evidence.text));
  for (const original of originals) {
    expect(allowed).toContain(original.textContent);
    expect(review.answer_text).toContain(original.textContent);
    expect(original.closest("[data-writing-ai-comment]")).toBeNull();
  }
  const claimed: Record<string, string> = {
    wrong_grammar_rule: "After a modal verb, always add s to the next verb.",
    irrelevant_observation: "You explain a lunar landing with clear measurements.",
    invented_quoted_phrase: "interstellar physiology",
    invented_strength: "You compare ocean currents in a clear table.",
  };
  expect([...host.querySelectorAll("[data-writing-ai-comment]")].some(p => p.textContent?.includes(claimed[fixture.control]))).toBe(true);
  for (const original of originals) expect(original.textContent).not.toContain(claimed[fixture.control]);
  expect(JSON.stringify(review)).toBe(before);
});

for (const level of ["A1", "A2", "B1", "B2", "C1", "C2"]) it(`${level}: strengths retain criterion context and goals retain supplied task-specific guidance`, async () => {
  const data: any = structuredClone(levels.find(f => f.level === level)!);
  expect(validReview(data.review)).toBe(true);
  await act(async () => root.render(<LearningReview review={data.review}/>));
  const summary = host.querySelector('[aria-label="Writing feedback summary"]')!;
  const well = summary.querySelector("div")!;
  for (const link of well.querySelectorAll("a")) {
    const target = document.getElementById(link.getAttribute("href")!.slice(1))!;
    expect(target.tagName).toBe("DETAILS");
    expect(target.textContent).toContain("Your words:");
    expect(target.textContent).toContain("AI comments and suggestions");
  }
  expect(well.textContent).toContain("AI-identified strength");
  expect(well.textContent).toContain("No local error identified");
  const active = Object.values(data.review.ai_assessment.criteria).filter((r: any) => r.guidance || r.corrections.length) as any[];
  if (active.length) {
    // Summary chooses up to two actual priorities, rather than generating new advice.
    expect(active.some(r => summary.textContent?.includes(r.guidance))).toBe(true);
    for (const correction of active.flatMap(r => r.corrections)) {
      expect(host.textContent).toContain(correction.evidence.text);
      expect(host.textContent).toContain(correction.corrected_text);
    }
  } else expect(summary.textContent).toContain(data.review.task.objective);
});

it("does not relabel a strength as proof of an error-free criterion or hide its issues", async () => {
  const review: any = structuredClone(fixtures[0].review);
  review.ai_assessment.criteria.grammar.strength = "Some sentences have clear word order.";
  // Force summary selection through absence of other optional strengths, without changing scores.
  for (const name of ["content", "vocabulary", "organization"]) {
    review.ai_assessment.criteria[name].strength = null;
  }
  expect(validReview(review)).toBe(true);
  await act(async () => root.render(<LearningReview review={review}/>));
  const grammar = [...host.querySelectorAll('[aria-label="Writing criterion scores"] > details')].find(d => d.querySelector("summary")?.textContent?.startsWith("Grammar"))!;
  expect(grammar.textContent).toContain("Suggested corrected excerpt:");
  expect(grammar.textContent).toContain("Some sentences have clear word order.");
  expect(grammar.textContent).not.toContain("No local error requiring correction was identified");
});

it("invalid original text is rejected rather than relabelled or repaired", async () => {
  const review: any = structuredClone(fixtures[0].review);
  review.ai_assessment.criteria.grammar.evidence.text = "fabricated original";
  expect(validReview(review)).toBe(false);
  await act(async () => root.render(<LearningReview review={review}/>));
  expect(host.querySelector("[data-writing-original]")).toBeNull();
  expect(host.textContent).not.toContain("fabricated original");
});
