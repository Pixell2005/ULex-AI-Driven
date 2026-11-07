vi.mock("../src/lib/speaking-pending",()=>({getPendingSpeaking:vi.fn(async()=>null),evaluateResumedSpeaking:vi.fn(),startNewSpeaking:vi.fn(async(_m,_s,action)=>action),freshSpeakingAction:()=>{const action=crypto.randomUUID();return async()=>action;},abandonSpeaking:vi.fn(async()=>{})}));
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const api=vi.hoisted(()=>({generate:vi.fn(),recover:vi.fn(),evaluate:vi.fn(),transcribe:vi.fn()}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,getSpeakingTranscript:api.recover,
  evaluateExercise:api.evaluate,transcribeAudio:api.transcribe,generateSessionAudio:vi.fn()}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{user:{id:"student"}}},error:null})}}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
vi.mock("../src/lib/speaking-recorder",()=>({useSpeakingRecorder:()=>({status:"ready",seconds:4,blob:new Blob(["synthetic recording"],{type:"audio/webm"}),start:vi.fn(),reset:vi.fn(),stop:vi.fn()}),recordingFilename:()=>"recording.webm"}));
import Exercise from "../src/pages/student/Exercise";

let host:HTMLDivElement, root:Root, router:ReturnType<typeof createMemoryRouter>, sequence=0;
beforeEach(()=>{
  Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});
  api.generate.mockReset().mockResolvedValue({success:true,session_id:"owned-speaking",level:"B1",skill:"speaking",instruction:"Describe your studies.",question:"When do you study?",options:null,passage:null,script:null});
  api.recover.mockReset().mockResolvedValue({success:true,session_id:"owned-speaking",transcript:"I study English in the evening.",receipt:"server-receipt",version:1,completed:false});
  api.evaluate.mockReset().mockResolvedValue({success:true,session_id:"owned-speaking",skill:"speaking",score:75,
    feedback:"Saved feedback",strengths:null,improvements:null,score_breakdown:null,review:null});
  api.transcribe.mockReset().mockResolvedValue({transcript:"I study English in the evening.",receipt:"server-receipt",version:1});
  host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();host.remove();});
async function mount(){
  router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<Exercise/>},
    {path:"/student/result",element:<p>Saved result</p>}],{initialEntries:[{pathname:"/student/practice/chapter/material/exercise",state:{skill:"speaking",practiceActionId:`speaking-s1-${++sequence}`}}]});
  await act(async()=>{root.render(<RouterProvider router={router}/>);await new Promise(r=>setTimeout(r,30));});
}
function button(label:string){return [...host.querySelectorAll("button")].find(b=>b.textContent?.includes(label)) as HTMLButtonElement;}

it("fresh start never restores an older authoritative transcript",async()=>{
  await mount();expect(api.recover).not.toHaveBeenCalled();
  expect(host.textContent).not.toContain("I study English in the evening.");
  expect(api.transcribe).not.toHaveBeenCalled();expect(api.evaluate).not.toHaveBeenCalled();
});

it("submits only session and receipt, never transcript or recording claims",async()=>{
  await mount();await act(async()=>button("Transcribe Recording").click());await act(async()=>button("Submit").click());
  expect(api.evaluate).toHaveBeenCalledExactlyOnceWith({session_id:"owned-speaking",transcription_receipt:"server-receipt"},
    {signal:expect.any(AbortSignal),retryTicket:undefined});
  expect(host.textContent).toContain("Saved result");
});
it("editing displayed text cannot change the scoring request",async()=>{
  await mount();await act(async()=>button("Transcribe Recording").click());const paragraph=[...host.querySelectorAll("p")].find(p=>p.textContent==="I study English in the evening.")!;
  paragraph.textContent="Forged perfect response.";
  await act(async()=>button("Submit").click());
  expect(api.evaluate.mock.calls[0][0]).not.toHaveProperty("answer");
  expect(api.evaluate.mock.calls[0][0].transcription_receipt).toBe("server-receipt");
});
it("no server transcript means no submit or automatic STT",async()=>{
  api.recover.mockResolvedValue({success:true,session_id:"owned-speaking",transcript:null,receipt:null,version:0,completed:false});
  await mount();expect(host.textContent).toContain("Transcribe Recording");expect(button("Submit")).toBeUndefined();
  expect(api.transcribe).not.toHaveBeenCalled();
});
it("failed recovery does not silently offer scoring",async()=>{
  api.recover.mockRejectedValue(new Error("Recovery unavailable"));await mount();
  expect(button("Submit")).toBeUndefined();expect(api.evaluate).not.toHaveBeenCalled();
});
