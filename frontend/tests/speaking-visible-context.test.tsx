vi.mock("../src/lib/speaking-pending",()=>({getPendingSpeaking:vi.fn(async()=>null),evaluateResumedSpeaking:vi.fn(),startNewSpeaking:vi.fn(async(_m,_s,action)=>action),freshSpeakingAction:()=>{const action=crypto.randomUUID();return async()=>action;},abandonSpeaking:vi.fn(async()=>{})}));
import {act} from "react";
import {createRoot,type Root} from "react-dom/client";
import {createMemoryRouter,RouterProvider} from "react-router";
import {afterEach,beforeEach,it,expect,vi} from "vitest";
const api=vi.hoisted(()=>({generate:vi.fn(),recover:vi.fn()}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,getSpeakingTranscript:api.recover,transcribeAudio:vi.fn(),evaluateExercise:vi.fn(),generateSessionAudio:vi.fn()}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{user:{id:"student"}}},error:null})}}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
import Exercise from "../src/pages/student/Exercise";
import SpeakingSavedResult from "../src/components/SpeakingSavedResult";
import {speakingContext} from "../src/lib/speaking-review";
import type {EvaluateResponse} from "../src/lib/backend";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>|undefined,seq=0;
const stimulus="Maria studies in the afternoon and visits her family at weekends.";
beforeEach(()=>{
  Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});
  host=document.createElement("div");document.body.append(host);root=createRoot(host);
  api.generate.mockReset().mockResolvedValue({success:true,session_id:"owned",material_id:"material",level:"B1",skill:"speaking",
    question:"Compare Maria's routine with your own.",instruction:"Explain your comparison.",options:null,passage:null,script:null,speaking_context:{text:stimulus}});
  api.recover.mockReset().mockResolvedValue({success:true,session_id:"owned",transcript:null,receipt:null,version:0,completed:false});
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();router=undefined;host.remove();vi.restoreAllMocks();});
async function mount(){
  router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<Exercise/>}],
    {initialEntries:[{pathname:"/student/practice/chapter/material/exercise",state:{skill:"speaking",practiceActionId:`visible-${++seq}`}}]});
  await act(async()=>{root.render(<RouterProvider router={router}/>);await new Promise(r=>setTimeout(r,20));});
}
it("shows source stimulus before prompt and recorder without provider/audio actions",async()=>{
  await mount();const content=host.textContent!;
  expect(content).toContain(stimulus);expect(content.indexOf("Speaking Context")).toBeLessThan(content.indexOf("Speaking prompt"));
  expect(content.indexOf("Speaking prompt")).toBeLessThan(content.indexOf("Start Recording"));
  expect(host.querySelector('[aria-label="Speaking context text"]')?.className).toContain("whitespace-pre-wrap");
});
it("self-contained and legacy tasks do not render an empty context card",async()=>{
  api.generate.mockResolvedValue({...(await api.generate()),speaking_context:null,question:"Describe your own daily routine."});
  await mount();expect(host.textContent).not.toContain("Speaking Context");expect(host.textContent).toContain("Describe your own daily routine.");
});
it("saved Result/PracticeDetail component displays exact stimulus separately from transcript",async()=>{
  const context={version:1 as const,prompt:"Compare the routines.",transcript:"My routine is different.",transcript_origin:"server" as const,
    level:"B1",material_title:"Daily Routine",created_at:null,practice_seconds:20,text:stimulus,instruction:"Give one reason for your comparison.",expected_response_context:"PRIVATE_EXPECTED"};
  const data={success:true,session_id:"owned",skill:"speaking",score:75,feedback:"Saved feedback.",strengths:null,improvements:null,
    score_breakdown:null,review:null,speaking_context:context} as EvaluateResponse;
  await act(async()=>root.render(<SpeakingSavedResult data={data} onNavigate={vi.fn()}/>));
  const content=host.textContent!;expect(content).toContain(stimulus);expect(content).toContain("Your Transcript");expect(content).not.toContain("PRIVATE");
  expect(content).toContain("Give one reason for your comparison.");
  expect(content.indexOf("Speaking Context")).toBeLessThan(content.indexOf("Speaking Task"));
  expect(speakingContext(context)).not.toHaveProperty("expected_response_context");
});
it("saved legacy context stays valid and excessive stimulus is rejected",()=>{
  const legacy={version:1,prompt:"Old task.",transcript:null,transcript_origin:"unavailable",level:"B1",material_title:null,created_at:null,practice_seconds:null};
  expect(speakingContext(legacy)).not.toBeNull();expect(speakingContext({...legacy,text:"x".repeat(1201)})).toBeNull();
});
