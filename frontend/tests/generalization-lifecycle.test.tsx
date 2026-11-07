import { act, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, Link } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const api=vi.hoisted(()=>({generate:vi.fn(),evaluate:vi.fn(),audio:vi.fn(),prepare:vi.fn(),abandon:vi.fn(),transcribe:vi.fn(),pending:vi.fn(),record: {blob:null as Blob|null}}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,evaluateExercise:api.evaluate,generateSessionAudio:api.audio,transcribeAudio:api.transcribe}));
vi.mock("../src/lib/speaking-pending",()=>({abandonSpeaking:api.abandon,freshSpeakingAction:()=>{let pending:Promise<string>|undefined;return (id:string)=>pending??=api.prepare(id);},getPendingSpeaking:api.pending}));
vi.mock("../src/lib/speaking-recorder",()=>({useSpeakingRecorder:()=>({status:"ready",seconds:5,blob:api.record.blob,url:"blob:record",start:vi.fn(),stop:vi.fn(),reset:vi.fn()}),recordingFilename:()=>"recording.webm"}));
vi.mock("../src/lib/supabase",()=>({supabase:{}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
import Exercise from "../src/pages/student/Exercise";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>;
const path="/student/practice/chapter/material/exercise";
const buttons=()=>[...host.querySelectorAll<HTMLButtonElement>("button")];
const button=(text:string)=>buttons().find(b=>b.textContent?.trim()===text)!;
const wait=()=>new Promise(r=>setTimeout(r,15));
async function click(text:string){await act(async()=>{button(text).click();await wait();});}
async function go(to:string){await act(async()=>{void router.navigate(to);await wait();});}
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});vi.clearAllMocks();
 api.prepare.mockImplementation(async()=>crypto.randomUUID());api.abandon.mockResolvedValue(undefined);
 api.evaluate.mockImplementation(async ()=>{
  const exercise=await api.generate.mock.results.at(-1)!.value;
  return {success:true,session_id:exercise.session_id,skill:exercise.skill,score:80,feedback:"Saved feedback",
   strengths:null,improvements:null,score_breakdown:null,review:null};
 });
 api.audio.mockResolvedValue(new Blob(["fake audio"],{type:"audio/mpeg"}));
 api.record.blob=new Blob(["fake recording"],{type:"audio/webm"});
 api.transcribe.mockResolvedValue({transcript:"I study in the evening.",receipt:"owned-receipt",version:1});
 URL.createObjectURL=vi.fn(()=>"blob:audio");URL.revokeObjectURL=vi.fn();
 host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router.dispose();host.remove();});
async function mount(skill:string,search=""){
 api.generate.mockImplementation(async(body:any)=>({success:true,session_id:crypto.randomUUID(),skill:body.skill,level:"B1",question:"Describe your studies.",instruction:"Speak in English.",
 passage:body.skill==="reading"?"A short reading passage.":null,script:null,options:null,speaking_context:null,
 questions:body.skill==="reading"||body.skill==="listening"?[{question_index:0,question:"Choose a habit.",options:["Study","Walk","Cook","Rest"]}]:undefined}));
 router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<><nav><Link to="/student/history">History menu</Link><Link to="/student/profile">Profile menu</Link></nav><Exercise/></>},
 {path:"/student/:page?",element:<p>Destination</p>}],{initialEntries:["/student",{pathname:path,search,state:{skill,practiceActionId:crypto.randomUUID()}}]});
 await act(async()=>{root.render(<StrictMode><RouterProvider router={router}/></StrictMode>);await wait();});
}

async function partial(skill:string){
 if(skill==="writing"){
  const input=host.querySelector("textarea")!;
  await act(async()=>{
   Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value")!.set!.call(input,"I study English every morning and review my notes after breakfast because careful preparation helps me understand the ideas in each lesson.");
   input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}));await wait();
  });
 }else if(skill==="speaking"){await click("Transcribe Recording");}
 else{const answer=buttons().find(b=>b.textContent?.includes("A.Study"))!;await act(async()=>answer.click());}
}
async function submit(skill:string){await click(skill==="reading"||skill==="listening"?"Submit Practice":"Submit Answer");}
async function fresh(skill:string,material="material"){
 await act(async()=>{void router.navigate(`/student/practice/chapter/${material}/exercise`,{state:{skill,practiceActionId:crypto.randomUUID()}});await wait();});
}
async function leave(){await go("/student/practice");if(host.querySelector('[role="dialog"]'))await click("Leave Practice");expect(router.state.location.pathname).toBe("/student/practice");}
for(const skill of ["reading","listening","writing","speaking"]){
 it(`${skill}: partial Stay Continue Complete then fresh Complete`,async()=>{
  await mount(skill);await partial(skill);const text=host.querySelector("textarea")?.value;
  await go("/student/history");expect(host.textContent).toContain("Leave this practice?");await click("Stay");
  expect(router.state.location.pathname).toBe(path);if(text)expect(host.querySelector("textarea")!.value).toBe(text);
  await submit(skill);expect(router.state.location.pathname).toBe("/student/result");
  await fresh(skill);await partial(skill);await submit(skill);
  expect(router.state.location.pathname).toBe("/student/result");expect(api.evaluate).toHaveBeenCalledTimes(2);
  expect(api.generate).toHaveBeenCalledTimes(2);expect(host.textContent).not.toContain("Resume");
 });
 it(`${skill}: two partial leaves create fresh generations without stale completions`,async()=>{
  await mount(skill);await partial(skill);await leave();await fresh(skill);await partial(skill);await leave();await fresh(skill);
  expect(api.generate).toHaveBeenCalledTimes(3);expect(api.evaluate).not.toHaveBeenCalled();
  const actions=api.generate.mock.calls.map(call=>call[0].action_id);expect(new Set(actions).size).toBe(3);
  expect(api.abandon).toHaveBeenCalledTimes(skill==="speaking"?2:0);expect(host.textContent).not.toContain("Resume");
 });
 it(`${skill}: failed evaluation keeps pending state and Leave cannot invent a result`,async()=>{
  await mount(skill);await partial(skill);api.evaluate.mockRejectedValue(new Error("Synthetic unavailable"));await submit(skill);
  expect(router.state.location.pathname).toBe(path);expect(api.evaluate).toHaveBeenCalledTimes(1);
  await go("/student/history");await click("Stay");expect(router.state.location.pathname).toBe(path);
  await leave();expect(api.evaluate).toHaveBeenCalledTimes(1);
 });
 it(`${skill}: change material and skill then return uses new actions`,async()=>{
  await mount(skill);await partial(skill);await leave();
  const other=skill==="reading"?"listening":"reading";await fresh(other,"second-material");await partial(other);await leave();await fresh(skill);
  const calls=api.generate.mock.calls.map(c=>c[0]);expect(calls).toHaveLength(3);
  expect(calls[1].material_id).toBe("second-material");expect(calls[1].skill).toBe(other);
  expect(calls[2].material_id).toBe("material");expect(calls[2].skill).toBe(skill);
  expect(new Set(calls.map(c=>c.action_id)).size).toBe(3);expect(api.evaluate).not.toHaveBeenCalled();
 });
}
