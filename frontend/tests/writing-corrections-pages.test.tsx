import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { webcrypto } from "node:crypto";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
const state=vi.hoisted(()=>({owner:"synthetic-owner",row:null as any}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:state.owner}})}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{access_token:"offline-only"}},error:null})},
  from:(table:string)=>{const q:any={};q.select=q.eq=()=>q;q.maybeSingle=async()=>({data:table==="materials"?{title:"Synthetic material"}:state.row,error:null});return q;}}}));
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import { correctionFixture } from "./writing-corrections-fixture";
import type { EvaluateResponse } from "../src/lib/backend";
let root:Root,host:HTMLDivElement,router:ReturnType<typeof createMemoryRouter>,transport:ReturnType<typeof vi.fn>;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});vi.stubGlobal("crypto",webcrypto);state.owner="synthetic-owner";host=document.createElement("div");document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();host.remove();vi.unstubAllGlobals();});
async function mount(data:EvaluateResponse){
  state.row={id:data.session_id,skill:"writing",score:data.score,score_breakdown:data.score_breakdown,cefr_level_at_session:"B1",duration_seconds:60,created_at:"2026-11-07",material_id:data.review!.task!.material_id};
  transport=vi.fn(async (_url:string,init:any)=>{expect(init?.method??"GET").toBe("GET");return new Response(JSON.stringify(data),{status:200,headers:{"Content-Type":"application/json"}});});vi.stubGlobal("fetch",transport);
  router=createMemoryRouter([{path:"/result",element:<Result/>},{path:"/history/:id",element:<PracticeDetail/>}],{initialEntries:[`/result?session=${data.session_id}`]});
  await act(async()=>root.render(<RouterProvider router={router}/>));await act(async()=>{await new Promise(r=>setTimeout(r,40));});
}
it("Result and History render the same saved findings and unchanged original, using GET only",async()=>{
  const data=await correctionFixture(10,true);await mount(data);
  const answer=()=>host.querySelector('[aria-label="Original Writing answer"]')!.textContent;
  const highlights=()=>[...host.querySelectorAll<HTMLButtonElement>("[data-writing-highlight]")].map(el=>[el.textContent,el.dataset.issues]);
  expect(highlights()).toHaveLength(10);const first=highlights();expect(answer()).toBe(data.review!.answer_text);
  await act(async()=>router.navigate(`/history/${data.session_id}`));await act(async()=>{await new Promise(r=>setTimeout(r,40));});
  expect(highlights()).toEqual(first);expect(answer()).toBe(data.review!.answer_text);expect(transport).toHaveBeenCalledTimes(2);
  expect(host.textContent).toContain("Back to History");expect(host.textContent).toContain(`${data.score}%`);
});
it("legacy saved Writing without sidecar is available on both routes without reevaluation",async()=>{
  const data=await correctionFixture(0);delete data.writing_corrections;await mount(data);
  expect(host.textContent).toContain("Your Writing Assessment");expect(host.querySelector("[data-writing-highlight]")).toBeNull();
  await act(async()=>router.navigate(`/history/${data.session_id}`));await act(async()=>{await new Promise(r=>setTimeout(r,30));});
  expect(host.textContent).toContain("Your Writing Assessment");expect(host.querySelector("[data-writing-highlight]")).toBeNull();expect(transport).toHaveBeenCalledTimes(2);
});
it("a foreign owner binding never creates highlights or changes the saved score",async()=>{
  const data=await correctionFixture(5);(data.writing_corrections as any).binding.owner_id="other-student";await mount(data);
  expect(host.querySelector("[data-writing-highlight]")).toBeNull();expect(host.textContent).toContain(`${data.score}%`);
  await act(async()=>router.navigate(`/history/${data.session_id}`));await act(async()=>{await new Promise(r=>setTimeout(r,30));});
  expect(host.querySelector("[data-writing-highlight]")).toBeNull();expect(host.textContent).toContain("Your Writing Assessment");
});
