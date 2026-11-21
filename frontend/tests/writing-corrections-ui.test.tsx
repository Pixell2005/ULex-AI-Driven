import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { webcrypto } from "node:crypto";
import { writeFileSync } from "node:fs";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import ResultExperience from "../src/components/ResultExperience";
import { validWritingAIFirst } from "../src/lib/writing-ai-first";
import { verifiedWritingCorrections, writingSegments, writingDigest, type WritingCorrections } from "../src/lib/writing-corrections";
import { performance, resultExperience } from "../src/lib/resultExperience";
import { correctionFixture, owner } from "./writing-corrections-fixture";
import type { EvaluateResponse } from "../src/lib/backend";

let root: Root, host: HTMLDivElement;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("LIVE_NETWORK_FORBIDDEN"); }));
  host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async () => { await act(async()=>root.unmount());host.remove();vi.unstubAllGlobals(); });
async function render(data: EvaluateResponse, uid=owner) {
  await act(async()=>root.render(<ResultExperience data={data} ownerId={uid} onNavigate={()=>{}}/>));
  await act(async()=>{await new Promise(r=>setTimeout(r,30));});
}
const visibleDetails=()=>[...host.querySelectorAll<HTMLElement>("[data-writing-detail]")].filter(el=>!el.hidden);
it("matches Python canonical SHA-256 for Unicode, sorted keys and CRLF", async()=> {
  expect(await writingDigest({z:"é😀",a:[1,"\r\n"]})).toBe("1b1e2c4e397f97dd4d327e707c59c4f043fb44064be45f72feee6baf8716f512");
});
for (const count of [0,1,5,10,20]) it(`renders ${count} bound findings without changing the exact original`, async()=> {
  const data=await correctionFixture(count);expect(validWritingAIFirst(data.review)).toBe(true);
  expect(await verifiedWritingCorrections(data,owner)).not.toBeNull();await render(data);
  const answer=host.querySelector('[aria-label="Original Writing answer"]')!;
  expect(answer.textContent).toBe(data.review!.answer_text);
  expect(answer.querySelectorAll("[data-writing-highlight]")).toHaveLength(count);
  expect(visibleDetails()).toHaveLength(Math.min(count,5));
  if(count>5) {
    const toggle=[...host.querySelectorAll("button")].find(b=>b.textContent?.startsWith("Show All"))!;
    await act(async()=>toggle.click());expect(visibleDetails()).toHaveLength(count);expect(toggle.textContent).toBe("Show Less");
    await act(async()=>toggle.click());expect(visibleDetails()).toHaveLength(5);
  } else expect(host.textContent).not.toContain("Show All");
  expect(fetch).not.toHaveBeenCalled();
});
it("renders category groups, partial coverage, inert AI markup and stable card order",async()=>{
  const data=await correctionFixture(10,true),meta=data.writing_corrections as WritingCorrections;
  meta.coverage.status="PARTIAL";meta.coverage.limitation="OUTPUT_LIMIT";
  meta.items[1].suggestion='<img src=x onerror="alert(1)">';
  await render(data);
  expect(host.textContent).toContain("Partial review");expect(host.textContent).toContain("Mixed Language");
  expect(host.querySelector("img")).toBeNull();expect(host.textContent).toContain('<img src=x');
  const strengthTexts=[...host.querySelectorAll('[aria-label="Writing feedback summary"] > div:first-child [data-writing-ai-comment]')].map(el=>el.textContent);
  expect(new Set(strengthTexts).size).toBe(strengthTexts.length);
  expect([...host.querySelectorAll('[aria-label="Writing feedback summary"] > div > h3')].map(el=>el.textContent)).toEqual(["What went well","What to improve","Next learning goal"]);
  expect([...host.querySelector('.result-experience')!.children].map(el=>el.tagName)).toEqual(["HEADER","SECTION","SECTION","NAV"]);
  const answer=host.querySelector('[aria-label="Original Writing answer"]')!;
  expect(answer.textContent).toBe(data.review!.answer_text);
});
it("captures the offline synthetic layout with exact answer and selected correction",async()=>{
  const data=await correctionFixture(10,true),meta=data.writing_corrections as WritingCorrections;
  meta.coverage.status="PARTIAL";meta.coverage.limitation="OUTPUT_LIMIT";
  await render(data);await act(async()=>host.querySelector<HTMLButtonElement>('[data-issues="wc1"]')!.click());
  expect(host.querySelector('[aria-label="Original Writing answer"]')!.textContent).toBe(data.review!.answer_text);
  if(process.env.ULEX_UI_CAPTURE) writeFileSync(process.env.ULEX_UI_CAPTURE,host.innerHTML);
});
it("does not highlight a code-point-exact fragment that would split a combining grapheme",async()=>{
  const data=await correctionFixture(1),meta=data.writing_corrections as WritingCorrections;
  const start=Array.from(data.review!.answer_text!.slice(0,data.review!.answer_text!.indexOf('e\u0301'))).length;
  meta.items[0]={...meta.items[0],category:"VOCABULARY",criterion:"vocabulary",kind:"IMPROVEMENT",start,end:start+1,original:"e",suggestion:"é"};
  data.review!.ai_assessment!.criteria.grammar.corrections=[];data.review!.ai_assessment!.criteria.grammar.correction_unavailable_reason="NO_SAFE_LOCAL_CORRECTION";
  meta.legacy_projection={grammar_examples:0,grammar_findings:0,partial:false};meta.binding.review_sha256=await writingDigest(data.review);
  expect(validWritingAIFirst(data.review)).toBe(true);expect(await verifiedWritingCorrections(data,owner)).toBeNull();
  await render(data);expect(host.querySelector("[data-writing-highlight]")).toBeNull();
});
it("uses CP offsets and never resolves repeated phrases with first-match search",async()=>{
  const data=await correctionFixture(5),side=await verifiedWritingCorrections(data,owner);expect(side).not.toBeNull();
  const answer=data.review!.answer_text!;
  const r=side!.items[1];expect(answer.slice(r.start,r.end)).not.toBe(r.original);
  expect(Array.from(answer).slice(r.start,r.end).join("")).toBe(r.original);
  const segments=writingSegments(answer,side!.items);expect(segments.map(s=>s.text).join("")).toBe(answer);
  expect(segments.filter(s=>s.issueIds.length)).toHaveLength(5);
});
it("groups same-span findings and splits overlap without nested controls",async()=>{
  const data=await correctionFixture(2),side=data.writing_corrections as WritingCorrections;
  const first=side.items[0];side.items.push({...first,id:"wc3",kind:"IMPROVEMENT",category:"PUNCTUATION",explanation:"Optional alternative for the same phrase."});
  side.items.push({...side.items[1],id:"wc4",start:side.items[1].start+3,original:"go",suggestion:"goes",explanation:"Overlapping verb-only finding."});
  side.coverage.returned_count=4;
  const grammar=side.items.filter(r=>r.criterion==="grammar"&&r.kind==="ERROR");
  data.review!.ai_assessment!.criteria.grammar.corrections=grammar.map(r=>({evidence:{start:r.start,end:r.end,text:r.original},corrected_text:r.suggestion,explanation:r.explanation}));
  side.legacy_projection={grammar_examples:3,grammar_findings:3,partial:false};side.binding.review_sha256=await writingDigest(data.review);
  expect(await verifiedWritingCorrections(data,owner)).not.toBeNull();await render(data);
  expect(host.querySelector("button button")).toBeNull();
  const grouped=host.querySelector<HTMLButtonElement>('[data-issues="wc1 wc3"]')!;
  expect(grouped).not.toBeNull();await act(async()=>grouped.click());
  expect(document.activeElement).toBe(host.querySelector('[aria-label="Grammar detail 1"]'));
  expect(host.querySelector('[aria-label="Punctuation detail 3"]')!.className).toContain("border-brand-500");
});
it("supports native keyboard controls and two-way focus including findings outside the initial five",async()=>{
  const data=await correctionFixture(20);await render(data);
  const highlight=host.querySelector<HTMLButtonElement>('[data-issues="wc10"]')!;
  highlight.focus();expect(highlight.type).toBe("button");
  // Browser synthesizes this click for Enter/Space on a native button.
  await act(async()=>highlight.click());
  const detail=host.querySelector<HTMLElement>('[aria-label="Grammar detail 10"]')!;
  expect(detail.hidden).toBe(false);expect(document.activeElement).toBe(detail);
  await act(async()=>detail.querySelector("button")!.click());expect(document.activeElement).toBe(highlight);
  await act(async()=>highlight.click());
  await act(async()=>detail.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true})));
  expect(document.activeElement).toBe(highlight);expect(highlight.getAttribute("aria-pressed")).toBe("false");
});
it("falls back without metadata, owner, valid hash, trusted status or grapheme-safe boundary",async()=>{
  for(const mutate of [
    (d:EvaluateResponse)=>{delete d.writing_corrections;},
    (d:EvaluateResponse)=>{(d.writing_corrections as WritingCorrections).binding.owner_id="foreign";},
    (d:EvaluateResponse)=>{(d.writing_corrections as WritingCorrections).binding.answer_sha256="wrong";},
    (d:EvaluateResponse)=>{(d.writing_corrections as WritingCorrections).binding.review_sha256="wrong";},
    (d:EvaluateResponse)=>{(d.writing_corrections as any).semantic_status="VERIFIED";},
    (d:EvaluateResponse)=>{d.writing_corrections={version:999};(d as any).writing_corrections_notice={malformed:true};},
    (d:EvaluateResponse)=>{(d.writing_corrections as WritingCorrections).items[0].start++;},
  ]) {
    const data=await correctionFixture(1);mutate(data);await render(data);
    expect(host.querySelector("[data-writing-highlight]")).toBeNull();expect(host.textContent).toContain("Your Writing Assessment");
    expect(host.querySelector('[aria-label="Original Writing answer"]')!.textContent).toBe(data.review!.answer_text);
  }
  const data=await correctionFixture(1);await render(data,"foreign");expect(host.querySelector("[data-writing-highlight]")).toBeNull();
});
it("uses the saved Writing rubric at 75 and preserves all other skills' scales",async()=>{
  const data=await correctionFixture(0),a=data.review!.ai_assessment!;
  // A valid no-issue minimal demonstration at 75 requires the existing rubric basis.
  for(const row of Object.values(a.criteria)) {
    row.score=75;row.guidance="Build the demonstrated task skill further.";
    row.performance_basis!.code=row.performance_basis!.code.replace("DEMONSTRATED", "LIMITED");
  }
  // Use the actual allowed codes, rather than inventing a fixture policy.
  const policy=await import("../../backend/app/services/writing_ai_first_policy.json");
  for(const [name,row] of Object.entries(a.criteria)) row.performance_basis!.code=Object.entries(policy.default.codes).find(([,v])=>v.criterion===name&&v.kind==="LIMITED_DEMONSTRATION")![0];
  a.score=75;a.score_breakdown=Object.fromEntries(Object.keys(a.criteria).map(k=>[k,75]));data.score=75;data.score_breakdown={...a.score_breakdown};
  delete data.writing_corrections;
  expect(validWritingAIFirst(data.review)).toBe(true);expect(resultExperience(data).band.label).toBe("Developing");
  for(const skill of ["reading","listening","speaking"])expect(resultExperience({...data,skill,review:null}).band.label).toBe(performance(75).label);
  await render(data);expect(host.querySelector('[aria-label="Practice score"]')!.textContent).toContain("Developing");
});
it("maps only valid saved requirement statuses and keeps their exact evidence",async()=>{
  const data=await correctionFixture(0);delete data.writing_corrections;
  const row=data.review!.ai_assessment!.criteria.content;
  const policy=await import("../../backend/app/services/writing_ai_first_policy.json");
  row.finding="ISSUE_IDENTIFIED";row.focus="TASK_COVERAGE";row.guidance="Address the missing part of the task.";
  row.performance_basis!.code=Object.entries(policy.default.codes).find(([,v])=>v.criterion==="content"&&v.kind==="OBSERVED_ISSUE")![0];
  for(const [status,label] of [["FULFILLED","Met"],["PARTIALLY_FULFILLED","Partially met"],["NOT_FULFILLED","Not met"]]) {
    const current=structuredClone(data);current.review!.ai_assessment!.coverage[0].status=status;
    expect(validWritingAIFirst(current.review)).toBe(true);await render(current);
    const card=[...host.querySelectorAll("details")].find(el=>el.firstElementChild?.textContent==="Task requirements and how your score works")!;
    expect(card.textContent).toContain(label);expect(card.textContent).toContain(current.review!.ai_assessment!.coverage[0].evidence!.text);
  }
  const unassessable=structuredClone(data);unassessable.review!.ai_assessment!.coverage[0].status="UNCERTAIN";
  expect(validWritingAIFirst(unassessable.review)).toBe(false); // Current v5 fails closed; never invent a usable checklist.
});
