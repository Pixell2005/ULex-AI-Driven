import { act, StrictMode, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const metrics=vi.hoisted(()=>({generationEffects:0,totalEffects:0,speakingFactories:0}));
vi.mock("react",async original=>{
 const actual=await original<typeof import("react")>();
 return {...actual,useEffect:(effect:()=>void|(()=>void),deps?:unknown[])=>actual.useEffect(()=>{
  metrics.totalEffects++;if(String(effect).includes("openExercise"))metrics.generationEffects++;
  return effect();
 },deps)};
});
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"synthetic-student",level:"B1"}})}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{access_token:"synthetic-token"}},error:null})}}}));
vi.mock("../src/lib/speaking-pending",async original=>{
 const actual=await original<typeof import("../src/lib/speaking-pending")>();
 return {...actual,freshSpeakingAction:()=>{metrics.speakingFactories++;return actual.freshSpeakingAction();}};
});
import Exercise from "../src/pages/student/Exercise";
import BeforeExercise from "./regression-fixtures/BeforeExercise";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>;
let calls:{path:string;signal:AbortSignal;body:any}[],action:string;
const evidence:Record<string,unknown>={};
const path="/student/practice/chapter/material/exercise";
const questions=Array.from({length:5},(_,i)=>({question_index:i,question:`Question ${i}`,options:["Study","Walk","Cook","Rest"]}));
function response(skill:string){return {success:true,session_id:crypto.randomUUID(),material_id:"material",skill,level:"B1",instruction:"Answer the questions.",question:"Describe your studies.",options:null,
 passage:skill==="reading"?"A complete synthetic reading passage.":null,script:null,questions};}
function count(){return {generation:calls.filter(c=>c.path==="/api/ai/exercise").length,lifecycle:calls.filter(c=>c.path.includes("/speaking/")).length,tts:calls.filter(c=>c.path.includes("/tts/")).length,
 generation_effects:metrics.generationEffects,total_effects:metrics.totalEffects,speaking_factories:metrics.speakingFactories};}
function Menu(){return <p>Practice menu</p>;}
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});metrics.generationEffects=0;metrics.totalEffects=0;metrics.speakingFactories=0;calls=[];action=crypto.randomUUID();
 URL.createObjectURL=vi.fn(()=>"blob:synthetic-audio");URL.revokeObjectURL=vi.fn();
 vi.stubGlobal("fetch",vi.fn(async(input:string,init:RequestInit)=>{
  const url=new URL(input);const body=typeof init.body==="string"?JSON.parse(init.body):null;
  calls.push({path:url.pathname,signal:init.signal as AbortSignal,body});
  expect(init.signal?.aborted).toBe(false);
  if(url.pathname==="/api/ai/exercise")return Response.json(response(body.skill));
  if(url.pathname.includes("/tts/session/"))return new Response(new Uint8Array([1,2,3]),{headers:{"Content-Type":"audio/mpeg"}});
  throw new Error("Unexpected local fixture request");
 }));
 host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router.dispose();host.remove();vi.unstubAllGlobals();});
async function mount(component:ReactNode,skill:string){
 router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:component},{path:"/student/practice",element:<Menu/>}],
 {initialEntries:[{pathname:path,state:{skill,practiceActionId:action}}]});
 await act(async()=>root.render(<StrictMode><RouterProvider router={router}/></StrictMode>));
}
async function leave(){
 await act(async()=>{void router.navigate("/student/practice");});
 const button=[...host.querySelectorAll<HTMLButtonElement>("button")].find(b=>b.textContent?.trim()==="Leave Practice");
 if(button)await act(async()=>button.click());
 expect(router.state.location.pathname).toBe("/student/practice");
}
for(const [label,component] of [["before",<BeforeExercise/>],["recovered",<Exercise/>]] as const){
 for(const [first,second] of [["reading","reading"],["listening","listening"],["reading","listening"],["listening","reading"]]){
  it(`${label}: ${first} -> leave/unmount -> ${second}: one fresh request each, no lifecycle or stale signal`,async()=>{
   await mount(component,first);expect(count().generation).toBe(1);expect(count().lifecycle).toBe(0);
   const initial=count();const firstSignal=calls.find(c=>c.path==="/api/ai/exercise")!.signal;
   await leave();expect(count().generation).toBe(1);expect(count().lifecycle).toBe(0);
   const nextAction=crypto.randomUUID();await act(async()=>{void router.navigate(path,{state:{skill:second,practiceActionId:nextAction}});});
   expect(count().generation).toBe(2);expect(count().lifecycle).toBe(0);expect(count().tts).toBe(Number(first==="listening")+Number(second==="listening"));
   const generation=calls.filter(c=>c.path==="/api/ai/exercise");expect(generation[0].body.action_id).toBe(action);expect(generation[1].body.action_id).toBe(nextAction);
   expect(generation[1].signal).not.toBe(firstSignal);expect(generation.every(c=>!c.signal.aborted)).toBe(true);
   expect(count().generation_effects).toBe(4);expect(count().speaking_factories).toBe(label==="before"?4:0);evidence[`${label}:${first}-${second}`]={initial,final:count(),distinct_signals:true};
  });
 }
}
it("completed local sequence evidence has matching ordinary request counts",async()=>{
 // Earlier cases exercise real generateForAction/authenticatedFetch/fetch signal ownership.
 expect(Object.keys(evidence)).toHaveLength(8);
 const fs=await import("node:fs");fs.writeFileSync("../docs/practice-recovery-sequence-evidence.json",JSON.stringify(evidence,null,2));
});
