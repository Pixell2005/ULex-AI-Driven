import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { beforeEach, afterEach, it, expect } from "vitest";
import fixtures from "./writing-ai-first-fixtures.json";
import controls from "./writing-feedback-safeguards-fixtures.json";
import LearningReview from "../src/components/LearningReview";
import { validReview } from "../src/lib/review";
let host: HTMLDivElement, root: Root;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); host.remove(); });
for (const level of ["A1","A2","B1","B2","C1","C2"]) it(`${level}: excerpt labels and practice scope preserve the actual data`, async () => {
 const f = fixtures.find(x => x.level === level && x.case === "strong")!;
 const review: any = structuredClone(f.review);expect(validReview(review)).toBe(true);const before=JSON.stringify(review);
 await act(async () => root.render(<LearningReview review={review}/>));
 expect(host.textContent).toContain("Original excerpt");expect(host.textContent).toContain("Suggested corrected excerpt");
 expect(host.textContent).toContain("check that it keeps your meaning");
 expect(host.textContent).toContain("Additional examples and other comments are from AI, not quotations from your answer");
 expect(host.textContent).not.toContain("Suggested corrected excerpt:");
 expect(host.textContent).not.toContain("These may paraphrase your ideas or add examples");
 for (const row of Object.values(review.ai_assessment.criteria) as any[]) for(const c of row.corrections){
  expect([...host.querySelectorAll("[data-writing-original]")].some(p=>p.textContent===c.evidence.text)).toBe(true);
  expect([...host.querySelectorAll("[data-writing-ai-comment]")].some(p=>p.textContent?.includes(c.corrected_text))).toBe(true);
 }
 expect(host.querySelector("textarea")).toBeNull();expect(host.querySelector("button")).toBeNull();expect(JSON.stringify(review)).toBe(before);
});

it("historical corrections and semantic concerns retain exact text with clear excerpt labels", async () => {
 const review: any=structuredClone(controls[0].review);expect(validReview(review)).toBe(true);const before=JSON.stringify(review);
 await act(async () => root.render(<LearningReview review={review}/>));
 expect(host.textContent).toContain("Original excerpt:");expect(host.textContent).toContain("Suggested corrected excerpt:");
 expect(host.textContent).toContain("it is not a list of all errors");
 for(const r of Object.values(review.ai_assessment.criteria) as any[]) for(const c of r.corrections){
  expect([...host.querySelectorAll("[data-writing-original]")].some(p=>p.textContent===c.evidence.text)).toBe(true);
  expect([...host.querySelectorAll("[data-writing-ai-comment]")].some(p=>p.textContent?.includes(c.corrected_text))).toBe(true);
 }
 expect(JSON.stringify(review)).toBe(before); // Display correctness is not semantic approval of this negative control.
});
