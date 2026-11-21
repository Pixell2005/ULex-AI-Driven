vi.mock("../src/lib/speaking-pending",()=>({getPendingSpeaking:vi.fn(async()=>null),evaluateResumedSpeaking:vi.fn(),startNewSpeaking:vi.fn(async(_m,_s,action)=>action),freshSpeakingAction:()=>{const action=crypto.randomUUID();return async()=>action;},abandonSpeaking:vi.fn(async()=>{})}));
import {act} from "react";
import {createRoot,type Root} from "react-dom/client";
import {createMemoryRouter,RouterProvider} from "react-router";
import {beforeEach,afterEach,it,expect,vi} from "vitest";
const api=vi.hoisted(()=>({generate:vi.fn(),recover:vi.fn(),transcribe:vi.fn(),evaluate:vi.fn()}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,getSpeakingTranscript:api.recover,transcribeAudio:api.transcribe,evaluateExercise:api.evaluate,generateSessionAudio:vi.fn()}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{user:{id:"student"}}},error:null})}}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
import Exercise from "../src/pages/student/Exercise";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>,sequence=0;
let stops:ReturnType<typeof vi.fn>[],getMedia:ReturnType<typeof vi.fn>,now:ReturnType<typeof vi.spyOn>;
const instances:MockRecorder[]=[];
class MockRecorder {
  static isTypeSupported(mime:string){return mime==="audio/webm;codecs=opus";}
  state="inactive";mimeType="audio/webm;codecs=opus";
  ondataavailable:((event:{data:Blob})=>void)|null=null;onstop:(()=>void)|null=null;onerror:(()=>void)|null=null;
  constructor(){instances.push(this);}
  start(){this.state="recording";}
  stop(){this.state="inactive";this.ondataavailable?.({data:new Blob(["invented recorded bytes"])});this.onstop?.();}
}
function stream(){const stop=vi.fn();stops.push(stop);return {getTracks:()=>[{stop,onended:null}]} as unknown as MediaStream;}
beforeEach(()=>{
  Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});instances.length=0;stops=[];
  api.generate.mockReset().mockResolvedValue({success:true,session_id:"owned-speaking",skill:"speaking",level:"B1",question:"Describe your studies.",instruction:"Speak in English.",options:null,passage:null,script:null});
  api.recover.mockReset().mockResolvedValue({success:true,session_id:"owned-speaking",transcript:null,receipt:null,version:0,completed:false});
  api.transcribe.mockReset().mockResolvedValue({success:true,session_id:"owned-speaking",transcript:"I study English every evening.",receipt:"new-receipt",version:1,completed:false});
  api.evaluate.mockReset().mockResolvedValue({score:75});
  getMedia=vi.fn().mockImplementation(async()=>stream());Object.defineProperty(navigator,"mediaDevices",{value:{getUserMedia:getMedia},configurable:true});vi.stubGlobal("MediaRecorder",MockRecorder);
  URL.createObjectURL=vi.fn(()=>"blob:owned-recording");URL.revokeObjectURL=vi.fn();
  vi.spyOn(HTMLMediaElement.prototype,"pause").mockImplementation(()=>{});vi.spyOn(HTMLMediaElement.prototype,"load").mockImplementation(()=>{});vi.spyOn(HTMLMediaElement.prototype,"play").mockResolvedValue();
  now=vi.spyOn(performance,"now").mockReturnValue(0);
  host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();host.remove();vi.restoreAllMocks();vi.unstubAllGlobals();});
async function mount(){router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<Exercise/>},{path:"/student/result",element:<p>Saved result</p>}],{initialEntries:[{pathname:"/student/practice/chapter/material/exercise",state:{skill:"speaking",practiceActionId:`s2-${++sequence}`}}]});await act(async()=>{root.render(<RouterProvider router={router}/>);await new Promise(r=>setTimeout(r,20));});}
function button(label:string){return [...host.querySelectorAll("button")].find(b=>b.textContent?.includes(label)) as HTMLButtonElement;}
async function record(){now.mockReturnValue(0);await act(async()=>button("Start Recording").click());now.mockReturnValue(2500);await act(async()=>button("Stop Recording").click());}

it("native replay is functional and performs no STT/evaluation request",async()=>{
  await mount();await record();const audio=host.querySelector("audio")!;
  expect(audio.controls).toBe(true);expect(audio.getAttribute("src")).toBe("blob:owned-recording");expect(audio.getAttribute("aria-label")).toContain("Replay");
  await audio.play();audio.pause();await audio.play();expect(api.transcribe).not.toHaveBeenCalled();expect(api.evaluate).not.toHaveBeenCalled();
  expect(host.querySelector(".w-2\\/3")).toBeNull();expect(stops[0]).toHaveBeenCalledTimes(1);
});
it("Record Again clears local Blob/URL without server transcription mutation",async()=>{
  await mount();await record();await act(async()=>button("Record Again").click());
  expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:owned-recording");expect(host.querySelector("audio")).toBeNull();expect(api.transcribe).not.toHaveBeenCalled();
});
it("same recording retry retains request ID and double click produces one request",async()=>{
  await mount();await record();api.transcribe.mockRejectedValueOnce(new Error("network unavailable"));
  await act(async()=>{button("Transcribe Recording").click();button("Transcribe Recording").click();});
  expect(api.transcribe).toHaveBeenCalledTimes(1);
  await act(async()=>button("Transcribe Recording").click());expect(api.transcribe).toHaveBeenCalledTimes(2);
  const first=api.transcribe.mock.calls[0],second=api.transcribe.mock.calls[1];expect(first[2]).toBe(second[2]);expect(first[0]).toBe(second[0]);expect(first[4]).toBe("recording.webm");
});
it("a second recording retains this session's receipt but uses a fresh operation ID",async()=>{
  await mount();await record();await act(async()=>button("Transcribe Recording").click());
  const oldId=api.transcribe.mock.calls[0][2];
  await act(async()=>button("Record Again").click());await record();await act(async()=>button("Transcribe Recording").click());
  expect(api.transcribe.mock.calls[1][2]).not.toBe(oldId);expect(api.transcribe.mock.calls[1][3]).toBe("new-receipt");
  expect(api.recover).not.toHaveBeenCalled();
});

it("component unmount while permission is pending closes the late stream",async()=>{
  let resolve!:(value:MediaStream)=>void;getMedia.mockImplementation(()=>new Promise(r=>resolve=r));
  await mount();await act(async()=>button("Start Recording").click());expect(host.textContent).toContain("Opening microphone");
  await act(async()=>root.unmount());await act(async()=>resolve(stream()));expect(stops[0]).toHaveBeenCalledTimes(1);expect(instances).toHaveLength(0);
});
it("component unmount during recording stops hardware",async()=>{
  await mount();await act(async()=>button("Start Recording").click());await act(async()=>root.unmount());expect(stops[0]).toHaveBeenCalledTimes(1);
});
it("session replacement cancels recording and starts with fresh local state",async()=>{
  await mount();await act(async()=>button("Start Recording").click());
  await act(async()=>router.navigate("/student/practice/chapter/other/exercise",{state:{skill:"speaking",practiceActionId:`s2-next-${++sequence}`}}));
  expect(stops[0]).not.toHaveBeenCalled();await act(async()=>button("Leave Practice").click());
  expect(stops[0]).toHaveBeenCalledTimes(1);expect(button("Start Recording")).toBeDefined();expect(host.querySelector("audio")).toBeNull();
});
it("navigation aborts an in-flight STT and ignores its late response",async()=>{
  let resolve!:(value:unknown)=>void;api.transcribe.mockImplementation(()=>new Promise(r=>resolve=r));
  await mount();await record();await act(async()=>button("Transcribe Recording").click());const signal=api.transcribe.mock.calls[0][5] as AbortSignal;
  await act(async()=>router.navigate("/student/practice/chapter/other/exercise",{state:{skill:"speaking",practiceActionId:`s2-nav-${++sequence}`}}));
  expect(signal.aborted).toBe(false);await act(async()=>button("Leave Practice").click());
  expect(signal.aborted).toBe(true);await act(async()=>resolve({transcript:"STALE RESPONSE",receipt:"stale"}));expect(host.textContent).not.toContain("STALE RESPONSE");
});
