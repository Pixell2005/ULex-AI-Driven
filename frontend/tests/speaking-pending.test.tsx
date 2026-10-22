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

it("old resume query is ignored and cannot restore private unfinished transcript",async()=>{
 api.pending.mockResolvedValue({transcript:"OLD PRIVATE TRANSCRIPT"});await mount(true,"?skill=speaking&resume=old-session");
 expect(api.pending).not.toHaveBeenCalled();expect(api.recover).not.toHaveBeenCalled();expect(api.generate).toHaveBeenCalledOnce();
 expect(host.textContent).not.toContain("OLD PRIVATE TRANSCRIPT");expect(host.textContent).not.toContain("Retry Evaluation");
});
it("fresh address-bar Speaking preserves skill without Resume UX",async()=>{
 await mount(true);expect(host.textContent).toContain("Start Recording");expect(host.textContent).not.toContain("Unfinished Speaking Practice");
 expect(api.evaluate).not.toHaveBeenCalled();expect(api.transcribe).not.toHaveBeenCalled();
});
it("a later mount obtains a fresh preparation, never cached transcript recovery",async()=>{
 await mount(true);await act(async()=>root.unmount());router.dispose();root=createRoot(host);action=crypto.randomUUID();api.fresh.mockResolvedValue(action);
 await mount(true);expect(api.fresh).toHaveBeenCalledTimes(2);expect(api.generate).toHaveBeenCalledTimes(2);expect(api.recover).not.toHaveBeenCalled();
});
it("new session context is rendered from generation, never the pending endpoint",async()=>{
 api.generate.mockResolvedValue({success:true,session_id:crypto.randomUUID(),skill:"speaking",level:"B1",question:"Explain your choices.",instruction:"Give an example.",speaking_context:{text:"Exact new visible context."}});
 await mount(true);expect(host.textContent).toContain("Exact new visible context.");expect(api.pending).not.toHaveBeenCalled();
});
