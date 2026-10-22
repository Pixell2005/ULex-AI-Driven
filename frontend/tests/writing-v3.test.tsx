import { act } from "react";
import { createRoot,type Root } from "react-dom/client";
import { beforeEach,afterEach,it,expect,vi } from "vitest";
import fixtures from "./writing-v3-fixtures.json";
import LearningReview from "../src/components/LearningReview";
import { validReview } from "../src/lib/review";
import { resultExperience } from "../src/lib/resultExperience";
import { safeError } from "../src/lib/errors";
import type { EvaluateResponse,LearningReview as Review } from "../src/lib/backend";
let root:Root,host:HTMLDivElement;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});host=document.createElement("div");document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.unstubAllGlobals();});
for(const fixture of fixtures){
 it(`${fixture.review.task.level} ${fixture.review.assessment.relevance.status}: v3 display and fallback use the same safe assessment`,async()=>{
  const data=fixture as unknown as EvaluateResponse;
  expect(validReview(data.review)).toBe(true);
  await act(async()=>root.render(<LearningReview review={data.review}/>));
  expect(host.textContent).toContain("not independently verified facts");
  expect(host.textContent).toContain(fixture.review.task.requirements[0].text);
  expect(host.textContent).toContain("Validated local edit:");
  expect(host.textContent).not.toContain("Handled well:");
  const safe=resultExperience({...data,feedback:"You won a fictional award.",strengths:["You visited Lisbon."],improvements:["You met Elena."]});
  expect(JSON.stringify([safe.summary,safe.well,safe.priorities])).not.toMatch(/fictional|Lisbon|Elena/);
  expect(safe.summary).toContain(fixture.review.assessment.relevance.status.replace(/_/g," "));
 });
}
it("rejects fabricated saved prose, unknown IDs, material uncertainty and inconsistent Content",()=>{
 const edits=[(r:any)=>r.criteria_reviews[1].explanation="You visited Lisbon.",
  (r:any)=>r.criteria_reviews[0].what_was_good="You won an award.",
  (r:any)=>r.assessment.coverage[0].id="R99",(r:any)=>r.assessment.coverage[0].evidence="A fictional quotation.",
  (r:any)=>r.assessment.relevance.status="UNCERTAIN",(r:any)=>r.assessment.criteria[1].confidence="MATERIAL_UNCERTAINTY",
  (r:any)=>r.assessment.coverage[0].status="NOT_FULFILLED"];
 for(const edit of edits){const review=structuredClone(fixtures[0].review);edit(review);expect(validReview(review)).toBe(false);}
});
it("an invalid v3 review never falls back to unchecked root factual claims",async()=>{
 const data=structuredClone(fixtures[0]) as unknown as EvaluateResponse;
 data.review!.assessment!.relevance.status="UNCERTAIN";data.feedback="You traveled to Lisbon.";
 data.strengths=["You won an award."];data.improvements=["You spoke with Elena."];
 const model=resultExperience(data);
 expect(model.summary).toContain("could not be confirmed");expect(model.well).toEqual([]);expect(model.priorities).toEqual([]);
 await act(async()=>root.render(<LearningReview review={data.review}/>));expect(host.textContent).toBe("");
});
it("controlled uncertainty failure is described as an incomplete evaluation, not Student failure",()=>{
 const error=safeError({detail:"Evaluation parse error: Writing assessment could not be completed reliably. Please retry."},422);
 expect(error.message).toContain("could not be completed reliably");expect(error.message).toContain("Your text is still here");
 expect(error.message).not.toContain("OFF_TOPIC");
});
it("valid v3 data remains readable after a Result/History JSON round trip",()=>{
 const stored=JSON.parse(JSON.stringify(fixtures[0].review)) as Review;
 expect(validReview(stored)).toBe(true);expect(stored).toEqual(fixtures[0].review);
});
it("quote lengths use Unicode code points like the backend, while word counts remain shared",()=>{
 const review=structuredClone(fixtures[0].review);
 const quote="🌿".repeat(150);
 review.answer_text+=" "+quote;review.answer_word_count+=1;
 review.assessment.criteria[0].observation=quote;review.criteria_reviews[0].evidence_from_student_answer=quote;
 expect(validReview(review)).toBe(true);
});
