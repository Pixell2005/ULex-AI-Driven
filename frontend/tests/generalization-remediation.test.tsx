import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import { writingPolicy, writingWordCount } from "../src/lib/writing-policy";
import policy from "../../backend/app/services/writing_policy.json";
const api=vi.hoisted(()=>({generate:vi.fn(),evaluate:vi.fn(),audio:vi.fn(),transcribe:vi.fn()}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,evaluateExercise:api.evaluate,generateSessionAudio:api.audio,transcribeAudio:api.transcribe}));
vi.mock("../src/lib/supabase",()=>({supabase:{}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
import Exercise from "../src/pages/student/Exercise";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>|undefined;
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});vi.clearAllMocks();
 host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();router=undefined;host.remove();});
const wait=()=>new Promise(r=>setTimeout(r,15));
async function fill(count:number){
 const input=host.querySelector("textarea")!;
 await act(async()=>{
  Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value")!.set!.call(input,Array(count).fill("word").join(" "));
  input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}));await wait();
 });
}
for(const [level,target] of Object.entries(policy.recommended)){
 it(`${level}: backend-owned recommendation, minimum and no maximum on real Writing component`,async()=>{
  api.generate.mockResolvedValue({success:true,session_id:crypto.randomUUID(),material_id:"material",skill:"writing",level,
    question:"Describe your learning activities.",instruction:"Saved instruction remains available.",options:null,passage:null,script:null});
  router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<Exercise/>}],
   {initialEntries:[{pathname:"/student/practice/chapter/material/exercise",state:{skill:"writing",practiceActionId:crypto.randomUUID()}}]});
  await act(async()=>{root.render(<RouterProvider router={router!}/>);await wait();});
  expect(host.textContent).toContain(`Recommended: ${target[0]}–${target[1]} words`);
  expect(host.textContent).toContain("Minimum to submit: 20 words");
  expect(host.textContent).toContain("Saved instruction remains available.");
  const submit=()=>[...host.querySelectorAll("button")].find(b=>b.textContent==="Submit Answer")!;
  await fill(19);expect(submit().disabled).toBe(true);
  await fill(20);expect(submit().disabled).toBe(false);
  await fill(target[1]+1);expect(submit().disabled).toBe(false);
  await fill(600);expect(submit().disabled).toBe(false);
  expect(api.evaluate).not.toHaveBeenCalled();expect(writingPolicy(level).recommended).toEqual(target);
 });
}
for(const [text,count] of [["",0],[" \t\r\n",0],["don't re-enter café 東京 — !",6],
 ["one\u00a0two\ufeffthree\u2003four\u2028five",5],["one\u0085two",1]] as const){
 it(`counter parity synthetic case ${count}: ${JSON.stringify(text)}`,()=>expect(writingWordCount(text)).toBe(count));
}
