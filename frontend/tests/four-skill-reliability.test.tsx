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
async function savedEvaluation(){
 const exercise=await api.generate.mock.results.at(-1)!.value;
 return {success:true,session_id:exercise.session_id,skill:exercise.skill,score:80,feedback:"Saved feedback",
  strengths:null,improvements:null,score_breakdown:null,review:null};
}
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});vi.clearAllMocks();
 api.prepare.mockImplementation(async()=>crypto.randomUUID());api.abandon.mockResolvedValue(undefined);api.evaluate.mockImplementation(savedEvaluation);
 api.audio.mockResolvedValue(new Blob(["fake audio"],{type:"audio/mpeg"}));
 api.record.blob=new Blob(["fake recording"],{type:"audio/webm"});
 api.transcribe.mockResolvedValue({transcript:"I study in the evening.",receipt:"owned-receipt",version:1});
 URL.createObjectURL=vi.fn(()=>"blob:audio");URL.revokeObjectURL=vi.fn();
 host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router.dispose();host.remove();});
async function mount(skill:string,search=""){
 api.generate.mockResolvedValue({success:true,session_id:crypto.randomUUID(),skill,level:"B1",question:"Describe your studies.",instruction:"Speak in English.",
 passage:skill==="reading"?"A short reading passage.":null,script:null,options:null,speaking_context:null,
 questions:skill==="reading"||skill==="listening"?[{question_index:0,question:"Choose a habit.",options:["Study","Walk","Cook","Rest"]}]:undefined});
 router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<><nav><Link to="/student/history">History menu</Link><Link to="/student/profile">Profile menu</Link></nav><Exercise/></>},
 {path:"/student/:page?",element:<p>Destination</p>}],{initialEntries:["/student",{pathname:path,search,state:{skill,practiceActionId:crypto.randomUUID()}}]});
 await act(async()=>{root.render(<StrictMode><RouterProvider router={router}/></StrictMode>);await wait();});
}

const answer = "I study English every morning and practice writing simple sentences about my daily activities. I also read short stories and discuss the ideas with my friends after class.";
async function typeAnswer() {
 const input=host.querySelector("textarea")!;
 await act(async()=>{
  Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value")!.set!.call(input,answer);
  input.dispatchEvent(new Event("input",{bubbles:true}));
  input.dispatchEvent(new Event("change",{bubbles:true}));
 });
}

const skills=["reading","listening","writing","speaking"];
async function progress(skill:string){
 if(skill==="writing")await typeAnswer();
 else if(skill==="speaking")await click("Transcribe Recording");
 else await act(async()=>buttons().find(b=>b.textContent?.includes("A.Study"))!.click());
}
async function submit(skill:string){await click(skill==="reading"||skill==="listening"?"Submit Practice":"Submit Answer");}
async function fresh(skill:string,iteration:number){
 api.generate.mockResolvedValue({success:true,session_id:crypto.randomUUID(),skill,level:"B1",question:`Describe your studies ${iteration}.`,instruction:"Respond in English.",
 passage:skill==="reading"?`A new passage ${iteration}.`:null,script:null,options:null,speaking_context:null,
 questions:skill==="reading"||skill==="listening"?[{question_index:0,question:`Choose a habit ${iteration}.`,options:["Study","Walk","Cook","Rest"]}]:undefined});
 await act(async()=>{void router.navigate(path,{state:{skill,practiceActionId:crypto.randomUUID()}});await wait();});
 expect(api.pending).not.toHaveBeenCalled();expect(host.textContent).not.toContain("Resume Practice");
 if(skill==="writing")expect(host.querySelector("textarea")!.value).toBe("");
}
for(const [position,skill] of skills.entries()){
 for(let sequence=0;sequence<5;sequence++){
 it(`seed 16162026 ${skill} repeated lifecycle ${sequence}`,async()=>{
  await mount(skill);await progress(skill);
  const partial=host.textContent;
  await go("/student/history");expect(host.textContent).toContain("Leave this practice?");await click("Stay");
  expect(host.textContent).toBe(partial);if(skill==="writing")expect(host.querySelector("textarea")!.value).toBe(answer);
  await go("/student/history");await click("Leave Practice");expect(api.evaluate).not.toHaveBeenCalled();
  expect(router.state.location.pathname).toBe("/student/history");
  await fresh(skill,sequence);await progress(skill);await submit(skill);
  expect(router.state.location.pathname).toBe("/student/result");expect(api.evaluate).toHaveBeenCalledTimes(1);
  // Alternate skills in the same mounted application; repeated actions are new.
  const next=skills[(position+sequence+1)%skills.length];
  await fresh(next,sequence+10);await progress(next);
  if(sequence%2===0){
   await go("/student/profile");await click("Leave Practice");
   await fresh(next,sequence+20);await progress(next);
  }
  await submit(next);expect(router.state.location.pathname).toBe("/student/result");
  expect(api.evaluate).toHaveBeenCalledTimes(2);expect(api.pending).not.toHaveBeenCalled();
  expect(api.evaluate.mock.calls[0][0].session_id).not.toBe(api.evaluate.mock.calls[1][0].session_id);
 });
 }
}

for(const skill of skills){
 it(`${skill} pending generation cannot populate a different route`,async()=>{
  let resolve!:(value:unknown)=>void;
  api.generate.mockImplementationOnce(()=>new Promise(r=>resolve=r));
  await mount(skill);expect(api.generate).toHaveBeenCalledOnce();
  await go("/student/history");expect(router.state.location.pathname).toBe("/student/history");
  await act(async()=>{resolve({success:true,session_id:crypto.randomUUID(),skill,level:"B1",question:"Late task.",instruction:"Respond.",questions:[]});await wait();});
  expect(router.state.location.pathname).toBe("/student/history");expect(host.textContent).not.toContain("Late task");
  expect(api.evaluate).not.toHaveBeenCalled();expect(api.audio).not.toHaveBeenCalled();
 });
 it(`${skill} Stay during evaluation retains submission until completion`,async()=>{
  await mount(skill);await progress(skill);
  let resolve!:(value:unknown)=>void;api.evaluate.mockImplementationOnce(()=>new Promise(r=>resolve=r));
  await submit(skill);await go("/student/history");expect(host.textContent).toContain("Leave this practice?");await click("Stay");
  expect(router.state.location.pathname).toBe(path);
  await act(async()=>{resolve(await savedEvaluation());await wait();});
  expect(router.state.location.pathname).toBe("/student/result");expect(api.evaluate).toHaveBeenCalledOnce();
 });
}
