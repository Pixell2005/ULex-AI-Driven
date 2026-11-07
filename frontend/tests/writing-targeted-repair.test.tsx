import { act, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, Link } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const api=vi.hoisted(()=>({generate:vi.fn(),evaluate:vi.fn(),status:vi.fn(),audio:vi.fn(),prepare:vi.fn(),abandon:vi.fn(),transcribe:vi.fn(),pending:vi.fn(),record: {blob:null as Blob|null}}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,evaluateExercise:api.evaluate,generateSessionAudio:api.audio,transcribeAudio:api.transcribe}));
vi.mock("../src/lib/evaluation-status",async importOriginal=>({
 ...await importOriginal<typeof import("../src/lib/evaluation-status")>(),getEvaluationStatus:api.status,
}));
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
 api.prepare.mockResolvedValue(crypto.randomUUID());api.abandon.mockResolvedValue(undefined);
 api.evaluate.mockImplementation(async ({session_id})=>({success:true,session_id,skill:"writing",score:80,
  feedback:"Saved feedback",strengths:null,improvements:null,score_breakdown:null,review:null}));
 api.audio.mockResolvedValue(new Blob(["fake audio"],{type:"audio/mpeg"}));
 api.record.blob=new Blob(["fake recording"],{type:"audio/webm"});
 api.transcribe.mockResolvedValue({transcript:"I study in the evening.",receipt:"owned-receipt"});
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
it("Writing with uncertain completion retains text and requires Check Status",async()=>{
 await mount("writing");await typeAnswer();api.evaluate.mockRejectedValue(new Error("Unavailable"));await click("Submit Answer");
 expect(host.textContent).toContain("We could not confirm whether your evaluation was saved.");
 expect(host.textContent).not.toContain("Your answer has not been saved");
 expect(host.textContent).not.toContain("Exercise saved but evaluation failed");
 expect(host.textContent).not.toContain("Your session (");
 expect((host.querySelector("textarea") as HTMLTextAreaElement).value).toBe(answer);
 expect(router.state.location.pathname).toBe(path);
 expect(button("Check Status").disabled).toBe(false);
 expect(button("Retry Evaluation")).toBeUndefined();
 expect(button("Submit Answer")).toBeUndefined();expect(api.evaluate).toHaveBeenCalledOnce();
});
it("Writing retries the original answer only with a status ticket and opens saved Result",async()=>{
 await mount("writing");await typeAnswer();api.evaluate.mockRejectedValueOnce(new Error("Unavailable"));await click("Submit Answer");
 const ticket=crypto.randomUUID();
 api.status.mockResolvedValue({status:"RETRY_REQUIRED",retry_ticket:ticket});
 expect(button("Retry Evaluation")).toBeUndefined();
 await click("Check Status");expect(api.evaluate).toHaveBeenCalledOnce();
 expect(api.status.mock.calls[0][0]).toBe(api.evaluate.mock.calls[0][0].session_id);
 await click("Retry Evaluation");expect(api.evaluate).toHaveBeenCalledTimes(2);
 expect(api.evaluate.mock.calls[1][0].answer).toBe(answer);
 expect(api.evaluate.mock.calls[1][1].retryTicket).toBe(ticket);
 expect(router.state.location.pathname).toBe("/student/result");
 expect(router.state.location.state).toBeNull();
});
it("Writing failure preserves the existing leave guard and Stay retains text",async()=>{
 await mount("writing");await typeAnswer();api.evaluate.mockRejectedValue(new Error("Unavailable"));await click("Submit Answer");
 await go("/student/history");expect(host.textContent).toContain("Leave this practice?");await click("Stay");
 expect((host.querySelector("textarea") as HTMLTextAreaElement).value).toBe(answer);
 expect(api.abandon).not.toHaveBeenCalled();
 await go("/student/history");await click("Leave Practice");expect(router.state.location.pathname).toBe("/student/history");
});
it("Writing success navigates without an unfinished-practice warning",async()=>{
 await mount("writing");await typeAnswer();await click("Submit Answer");
 expect(router.state.location.pathname).toBe("/student/result");expect(host.querySelector('[role="dialog"]')).toBeNull();
});
for(const skill of ["reading","listening"]){
 it(`${skill} keeps its previous evaluation error`,async()=>{
  await mount(skill);await act(async()=>buttons().find(b=>b.textContent?.includes("A.Study"))!.click());
  api.evaluate.mockRejectedValue(new Error("Unavailable"));await click("Submit Practice");
  expect(host.textContent).toContain("Exercise saved but evaluation failed");
  expect(host.textContent).not.toContain("Writing evaluation failed");
 });
}
