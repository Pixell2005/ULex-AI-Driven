import {act} from "react";
import {createRoot,type Root} from "react-dom/client";
import {createMemoryRouter,RouterProvider} from "react-router";
import {beforeEach,afterEach,it,expect,vi} from "vitest";
const api=vi.hoisted(()=>({fresh:vi.fn(),generate:vi.fn(),pending:vi.fn(),evaluate:vi.fn(),transcribe:vi.fn(),recover:vi.fn()}));
vi.mock("../src/lib/speaking-pending",()=>({freshSpeakingAction:()=>{let p:Promise<string>|undefined;return (id:string)=>{if(!p){p=api.fresh(id);p!.catch(()=>{p=undefined;});}return p!;};},abandonSpeaking:vi.fn(),getPendingSpeaking:api.pending}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,evaluateExercise:api.evaluate,transcribeAudio:api.transcribe,getSpeakingTranscript:api.recover,generateSessionAudio:vi.fn()}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
vi.mock("../src/lib/supabase",()=>({supabase:{}}));
import Exercise from "../src/pages/student/Exercise";
import GeneratePractice from "../src/pages/student/GeneratePractice";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>,action:string;
const wait=()=>new Promise(r=>setTimeout(r,20));
const button=(text:string)=>[...host.querySelectorAll<HTMLButtonElement>("button")].find(b=>b.textContent?.trim()===text)!;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});vi.clearAllMocks();action=crypto.randomUUID();api.fresh.mockResolvedValue(action);
 api.generate.mockResolvedValue({success:true,session_id:crypto.randomUUID(),skill:"speaking",level:"B1",question:"Describe your studies.",instruction:"Speak in English.",options:null,passage:null,script:null});
 host=document.createElement("div");document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());router.dispose();host.remove();});
async function mount(direct=false,search="?skill=speaking"){
 router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/generate",element:<GeneratePractice/>},{path:"/student/practice/:chapterId/:materialId/exercise",element:<Exercise/>}],
 {initialEntries:[{pathname:`/student/practice/chapter/material/${direct?"exercise":"generate"}`,search,state:{skill:"speaking"}}]});
 await act(async()=>{root.render(<RouterProvider router={router}/>);await wait();});
}
async function click(text:string){await act(async()=>{button(text).click();await wait();});}

it("Start Practice directly prepares fresh action without pending choice",async()=>{
 await mount();expect(api.fresh).not.toHaveBeenCalled();await click("Start Practice");
 expect(api.fresh).toHaveBeenCalledExactlyOnceWith("material");expect(api.pending).not.toHaveBeenCalled();
 expect(host.textContent).not.toContain("Resume Practice");expect(host.textContent).toContain("Start Recording");
});
it("fresh preparation completes before one normal generation",async()=>{
 await mount();await click("Start Practice");expect(api.generate).toHaveBeenCalledOnce();
 expect(api.generate.mock.calls[0][0].action_id).toBe(action);expect(api.fresh.mock.invocationCallOrder[0]).toBeLessThan(api.generate.mock.invocationCallOrder[0]);
});
it("failed stale cleanup fails closed before generation",async()=>{
 api.fresh.mockRejectedValue(new Error("Unavailable"));await mount();await click("Start Practice");
 expect(api.generate).not.toHaveBeenCalled();expect(host.textContent).toContain("Could not generate exercise");
});
it("double Start Practice opens one lifecycle preparation",async()=>{
 await mount();await act(async()=>{button("Start Practice").click();button("Start Practice").click();await wait();});
 expect(api.fresh).toHaveBeenCalledOnce();expect(api.generate).toHaveBeenCalledOnce();
});
it("direct link also cleans stale work before generating",async()=>{
 await mount(true);expect(api.fresh).toHaveBeenCalledOnce();expect(api.generate).toHaveBeenCalledOnce();expect(api.pending).not.toHaveBeenCalled();
});
it("failed normal generation retries same authorized action without new retirement",async()=>{
 api.generate.mockRejectedValueOnce(new Error("Unavailable")).mockResolvedValueOnce({success:true,session_id:crypto.randomUUID(),skill:"speaking",level:"B1",question:"Describe your studies.",instruction:"Speak in English."});
 await mount(true);await click("Retry");expect(api.fresh).toHaveBeenCalledOnce();expect(api.generate).toHaveBeenCalledTimes(2);
 expect(api.generate.mock.calls[0][0].action_id).toBe(api.generate.mock.calls[1][0].action_id);
});
