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
 api.prepare.mockResolvedValue(crypto.randomUUID());api.abandon.mockResolvedValue(undefined);api.evaluate.mockResolvedValue({score:80});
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
for(const skill of ["reading","listening","speaking"]){
 it(`${skill}: Back shows confirmation; Stay preserves exact exercise`,async()=>{
  await mount(skill);const text=host.textContent;const audio=host.querySelector("audio");
  await click("Back");expect(host.textContent).toContain("Leave this practice?");
  await click("Stay");expect(router.state.location.pathname).toBe(path);expect(host.textContent).toBe(text);
  if(audio)expect(host.querySelector("audio")).toBe(audio);
  expect(api.abandon).not.toHaveBeenCalled();expect(api.generate).toHaveBeenCalledOnce();
 });
 it(`${skill}: explicit Leave navigates only after required transition`,async()=>{
  await mount(skill);await go("/student/history");await click("Leave Practice");
  expect(router.state.location.pathname).toBe("/student/history");
  if(skill==="speaking")expect(api.abandon).toHaveBeenCalledExactlyOnceWith(api.generate.mock.results[0].value ? (await api.generate.mock.results[0].value).session_id : "");
  else expect(api.abandon).not.toHaveBeenCalled();
 });
 it(`${skill}: incomplete beforeunload is warned without lifecycle IO`,async()=>{
  await mount(skill);const event=new Event("beforeunload",{cancelable:true});window.dispatchEvent(event);
  expect(event.defaultPrevented).toBe(true);expect(api.abandon).not.toHaveBeenCalled();
 });
}
for(const target of ["/student","/student/practice","/student/history","/student/profile"]){
 it(`Listening menu/navigation ${target} is blocked; Stay retains player`,async()=>{
  await mount("listening");const audio=host.querySelector("audio");
  await go(target);expect(host.querySelector('[role="dialog"]')).not.toBeNull();await click("Stay");
  expect(router.state.location.pathname).toBe(path);expect(host.querySelector("audio")).toBe(audio);expect(api.audio).toHaveBeenCalledOnce();
 });
}
it("Speaking abandonment failure remains on Exercise with safe error",async()=>{
 await mount("speaking");api.abandon.mockRejectedValue(new Error("PRIVATE DATABASE BODY"));
 await go("/student");await click("Leave Practice");expect(router.state.location.pathname).toBe(path);
 expect(host.querySelector('[role="alert"]')).not.toBeNull();expect(host.textContent).not.toContain("PRIVATE DATABASE BODY");
 await click("Stay");expect(host.textContent).toContain("Describe your studies.");
});
it("double Leave sends only one lifecycle request and waits for acknowledgement",async()=>{
 await mount("speaking");let resolve!:()=>void;api.abandon.mockImplementation(()=>new Promise<void>(r=>resolve=r));
 await go("/student/history");await act(async()=>{button("Leave Practice").click();button("Leave Practice").click();});
 expect(api.abandon).toHaveBeenCalledOnce();expect(router.state.location.pathname).toBe(path);
 await act(async()=>resolve());expect(router.state.location.pathname).toBe("/student/history");
});
for(const skill of ["reading","listening"]){
 it(`${skill}: successful evaluation bypasses warning and clears unload guard`,async()=>{
  await mount(skill);const answer=buttons().find(b=>b.textContent?.includes("A.Study"))!;await act(async()=>answer.click());await click("Submit Practice");
  expect(router.state.location.pathname).toBe("/student/result");expect(host.querySelector('[role="dialog"]')).toBeNull();
  const event=new Event("beforeunload",{cancelable:true});window.dispatchEvent(event);expect(event.defaultPrevented).toBe(false);
 });
}
async function failedEvaluation(){
 await mount("speaking");await click("Transcribe Recording");api.evaluate.mockRejectedValue(new Error("Unavailable"));await click("Submit Answer");
 expect(host.textContent).toContain("Evaluation status is uncertain");
 expect(api.evaluate).toHaveBeenCalledOnce();
}
it("uncertain Speaking evaluation + Stay retains transcript and requires Check Status",async()=>{
 await failedEvaluation();await go("/student/history");await click("Stay");
 expect(host.textContent).toContain("I study in the evening.");expect(button("Check Status").disabled).toBe(false);
 expect(button("Retry Evaluation")).toBeUndefined();expect(button("Record Again").disabled).toBe(true);
 expect(api.abandon).not.toHaveBeenCalled();expect(api.evaluate).toHaveBeenCalledOnce();expect(api.transcribe).toHaveBeenCalledOnce();
});
it("uncertain Speaking evaluation + Open History requires leave without abandonment",async()=>{
 await failedEvaluation();await click("Open History");expect(host.textContent).toContain("Leave this practice?");await click("Leave Practice");
 expect(api.abandon).not.toHaveBeenCalled();expect(router.state.location.pathname).toBe("/student/history");
 expect(api.evaluate).toHaveBeenCalledOnce();expect(api.transcribe).toHaveBeenCalledOnce();
});
it("Writing inherits only the shared leave guard",async()=>{
 await mount("writing");await go("/student/profile");expect(host.textContent).toContain("Leave this practice?");await click("Leave Practice");expect(api.abandon).not.toHaveBeenCalled();
});
it("browser Back POP is guarded",async()=>{
 await mount("reading");await act(async()=>{void router.navigate(-1);await wait();});expect(host.textContent).toContain("Leave this practice?");await click("Stay");expect(router.state.location.pathname).toBe(path);
});

it("confirmation mount adds no lifecycle/preparation or generation request",async()=>{
 await mount("reading");expect(api.generate).toHaveBeenCalledOnce();expect(api.prepare).not.toHaveBeenCalled();expect(api.abandon).not.toHaveBeenCalled();
});

it("Escape acts as Stay and keeps unfinished work intact",async()=>{
 await mount("reading");await go("/student/history");await act(async()=>document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true})));
 expect(host.querySelector('[role="dialog"]')).toBeNull();expect(router.state.location.pathname).toBe(path);
});
