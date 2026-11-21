import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixtures from "./writing-generalization-fixtures.json";
const db=vi.hoisted(()=>({row:null as any}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"10000000-0000-4000-8000-000000000002"}})}));
vi.mock("../src/lib/supabase",()=>({supabase:{
  auth:{getSession:async()=>({data:{session:{access_token:"offline-only"}},error:null})},
  from:(table:string)=>{const q:any={};q.select=q.eq=()=>q;q.maybeSingle=async()=>({data:table==="materials"?{title:"Synthetic material"}:db.row,error:null});return q;},
}}));
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import { validReview } from "../src/lib/review";
import { getPracticeReview } from "../src/lib/backend";

let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>|undefined;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});host=document.createElement("div");document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();router=undefined;host.remove();vi.unstubAllGlobals();});

for(const f of fixtures)for(const page of ["Result","History"])it(`${page}: ${f.level}/${f.domain}/${f.case} uses the same trusted review and specific goal`,async()=>{
 const data:any=structuredClone(f);expect(validReview(data.review)).toBe(true);
 data.feedback="UNTRUSTED";data.strengths=["UNTRUSTED"];data.improvements=["UNTRUSTED"];
 vi.stubGlobal("fetch",vi.fn(async(_url,options)=>{
  expect(options?.method??"GET").toBe("GET");return new Response(JSON.stringify(data),{status:200});
 }));
 db.row={id:data.session_id,skill:"writing",score:data.score,cefr_level_at_session:data.level,
  material_id:data.review.task.material_id,created_at:"2026-01-01T00:00:00Z",duration_seconds:20,
  feedback:"UNTRUSTED",strengths:["UNTRUSTED"],improvements:["UNTRUSTED"],score_breakdown:data.score_breakdown};
 router=createMemoryRouter([{path:"/result",element:<Result/>},{path:"/history/:id",element:<PracticeDetail/>}],
  {initialEntries:[page==="Result"?`/result?session=${data.session_id}`:`/history/${data.session_id}`]});
 await act(async()=>{root.render(<RouterProvider router={router!}/>);await new Promise(r=>setTimeout(r,20));});
 expect(host.textContent).not.toContain("UNTRUSTED");
 for(const heading of ["What went well","What to improve","Next learning goal"])
  expect([...host.querySelectorAll("h3")].filter(h=>h.textContent===heading)).toHaveLength(1);
 expect(host.textContent).not.toContain("detailed review unavailable");
 const summary=host.querySelector('[aria-label="Writing feedback summary"]')!;
 const goal=[...summary.querySelectorAll("div")].find(d=>d.querySelector(":scope > h3")?.textContent==="Next learning goal")!;
 const active=Object.values(data.review.ai_assessment.criteria).filter((r:any)=>r.guidance||r.corrections.length) as any[];
 if(active.length){
  expect(goal.textContent).toContain(active[0].guidance);
  if(active[0].corrections.length)expect(goal.textContent).toContain(active[0].corrections[0].corrected_text);
  else expect(goal.textContent).toContain(active[0].performance_basis.task_expectation);
 }else{
  expect(goal.textContent).toContain(data.review.task.objective);
  expect(goal.textContent).toContain(data.review.task.requirements[0].text);
 }
 const first=host.querySelector('[aria-label="Writing criterion scores"] details') as HTMLDetailsElement;
 expect(first.open).toBe(false);await act(async()=>first.querySelector("summary")!.click());expect(first.open).toBe(true);
 await act(async()=>first.querySelector("summary")!.click());expect(first.open).toBe(false);
 for(const row of active)expect(host.textContent!.split(row.guidance).length-1).toBe(1);
 for(const row of Object.values(data.review.ai_assessment.criteria) as any[])expect(host.textContent).toContain(row.explanation);
});

for(const [name,edit]of Object.entries({
 fake_evidence:(r:any)=>r.ai_assessment.criteria.grammar.evidence.text="not from the answer",
 wrong_total:(r:any)=>r.ai_assessment.score=1,
 invalid_data:(r:any)=>r.ai_assessment.criteria.content.strength=42,
 unknown_basis:(r:any)=>r.ai_assessment.criteria.vocabulary.performance_basis.code="UNKNOWN",
}))it(`${name}: corrupt response remains suppressed`,async()=>{
 const data:any=structuredClone(fixtures[0]);edit(data.review);expect(validReview(data.review)).toBe(false);
 data.feedback="UNTRUSTED";data.strengths=["UNTRUSTED"];
 vi.stubGlobal("fetch",vi.fn(async()=>new Response(JSON.stringify(data),{status:200})));
 const safe=await getPracticeReview(data.session_id);expect(safe.review).toBeNull();expect(safe.feedback).not.toContain("UNTRUSTED");
});
