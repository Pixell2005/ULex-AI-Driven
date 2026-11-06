import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { beforeEach, afterEach, it, expect } from "vitest";
import fixtures from "./writing-v5-policy-fixtures.json";
import previous from "./writing-ai-first-fixtures.json";
import LearningReview from "../src/components/LearningReview";
import ResultExperience from "../src/components/ResultExperience";
import type { EvaluateResponse } from "../src/lib/backend";
import { validReview } from "../src/lib/review";

let host: HTMLDivElement, root: Root;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); host=document.createElement("div");document.body.append(host);root=createRoot(host); });
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const sample=fixtures.find(x=>x.level==="B1"&&x.criterion==="grammar"&&x.band==="DEVELOPING")!;

it("valid revision 2 has a truthful summary instead of detailed-review-unavailable",async()=>{
  const data:any=structuredClone(sample);const original=JSON.stringify(data.review);
  for(const row of Object.values(data.review.ai_assessment.criteria) as any[])row.strength=null;
  expect(validReview(data.review)).toBe(true);
  const before=JSON.stringify(data.review);
  await act(async()=>root.render(<ResultExperience data={data} onNavigate={()=>{}}/>));
  expect(host.textContent).toContain("What went well");expect(host.textContent).toContain("Next learning goal");
  expect(host.textContent).toContain("No separate strength was recorded");
  expect(host.textContent).not.toContain("From your score explanation");
  for(const row of Object.values(data.review.ai_assessment.criteria) as any[]) expect(host.textContent).toContain(row.explanation);
  expect(host.textContent).not.toContain("detailed review unavailable");
  expect(host.textContent).not.toContain("Detailed priorities are unavailable");
  expect(host.textContent).toContain("A skill to build — not an error");
  expect(JSON.stringify(data.review)).toBe(before);expect(original).toBeTruthy();
});

it("explicit strengths stay verbatim and raw response fallbacks stay hidden",async()=>{
  const data:any=structuredClone(sample);data.review.ai_assessment.criteria.content.strength="You link your ideas clearly to this task.";
  data.feedback="UNTRUSTED";data.strengths=["UNTRUSTED"];data.improvements=["UNTRUSTED"];
  expect(validReview(data.review)).toBe(true);
  await act(async()=>root.render(<ResultExperience data={data} onNavigate={()=>{}}/>));
  expect(host.textContent).toContain(data.review.ai_assessment.criteria.content.strength);
  expect(host.textContent).not.toContain("UNTRUSTED");
});

it("historical v5 without positive strength evidence does not invent praise",async()=>{
  const data:any=structuredClone(previous.find(x=>x.case==="strong")!);
  for(const row of Object.values(data.review.ai_assessment.criteria) as any[])row.strength=null;
  expect(validReview(data.review)).toBe(true);
  await act(async()=>root.render(<LearningReview review={data.review}/>));
  expect(host.textContent).toContain("No separate strength was recorded");
  expect(host.textContent).toContain("Optional:");
});

for(const level of ["A1","A2","B1","B2","C1","C2"])it(`${level}: native accessible details keep scores, task, evidence and rubric available`,async()=>{
  const data:any=structuredClone(fixtures.find(x=>x.level===level)!);
  await act(async()=>root.render(<LearningReview review={data.review}/>));
  const details=host.querySelectorAll("details");expect(details.length).toBeGreaterThanOrEqual(5);
  const first=details[0];expect(first.open).toBe(false);
  for(const d of details)expect(d.querySelector(":scope > summary")?.textContent).toBeTruthy();
  first.open=true;expect(first.open).toBe(true);
  for(const row of Object.values(data.review.ai_assessment.criteria) as any[]){expect(host.textContent).toContain(row.evidence.text);expect(host.textContent).toContain(row.explanation);}
  expect(host.innerHTML).toContain("min-w-0");expect(host.innerHTML).toContain("overflow-wrap:anywhere");
});

it("long trusted text remains complete, escaped and available without a fixed height",async()=>{
  const data:any=structuredClone(sample);data.review.ai_assessment.criteria.content.strength="A useful observation. ".repeat(40)+"<img src=x onerror=alert(1)>";
  expect(validReview(data.review)).toBe(true);
  await act(async()=>root.render(<LearningReview review={data.review}/>));
  expect(host.textContent).toContain("<img src=x onerror=alert(1)>");expect(host.querySelector("img")).toBeNull();
});

it("invalid provenance is still rejected and never produces a v5 summary",async()=>{
  const data:any=structuredClone(sample);data.review.ai_assessment.criteria.grammar.evidence.text="invented";
  expect(validReview(data.review)).toBe(false);
  await act(async()=>root.render(<ResultExperience data={data} onNavigate={()=>{}}/>));
  expect(host.textContent).not.toContain("From your score explanation");
  expect(host.textContent).not.toContain("invented");
});
