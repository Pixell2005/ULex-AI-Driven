import { act } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter,RouterProvider } from "react-router";
import { it,expect,vi } from "vitest";
import fixtures from "./writing-v3-fixtures.json";
import { safeError } from "../src/lib/errors";
const api=vi.hoisted(()=>({generate:vi.fn(),evaluate:vi.fn()}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,evaluateExercise:api.evaluate,generateSessionAudio:vi.fn(),transcribeAudio:vi.fn()}));
vi.mock("../src/lib/supabase",()=>({supabase:{}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",level:"B1"}})}));
import Exercise from "../src/pages/student/Exercise";
it("materially uncertain v3 evaluation retains Student text and requires Check Status before retry",async()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});
 const sample=fixtures.find(r=>r.review.task.level==="B1")!;
 api.generate.mockResolvedValue({success:true,session_id:sample.session_id,material_id:"material",skill:"writing",level:"B1",question:sample.review.task_reference,instruction:"Recommended: 80–120 words. Minimum to submit: 20 words.",options:null,passage:null,script:null});
 api.evaluate.mockRejectedValue(safeError({detail:"Writing assessment could not be completed reliably. Please retry."},422));
 const host=document.createElement("div");document.body.append(host);const root=createRoot(host);
 const path="/student/practice/chapter/material/exercise";
 const router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<Exercise/>},{path:"/student/result",element:<p>Result</p>}],{initialEntries:[{pathname:path,state:{skill:"writing",practiceActionId:crypto.randomUUID()}}]});
 try{
  await act(async()=>{root.render(<RouterProvider router={router}/>);await new Promise(r=>setTimeout(r,20));});
  const input=host.querySelector("textarea")!;const answer=sample.review.answer_text;
  await act(async()=>{Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,"value")!.set!.call(input,answer);input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}));});
  const submit=[...host.querySelectorAll("button")].find(b=>b.textContent==="Submit Answer")!;
  await act(async()=>submit.click());
  expect(api.evaluate).toHaveBeenCalledTimes(1);expect(input.value).toBe(answer);expect(input.readOnly).toBe(true);
  const controls=[...host.querySelectorAll("button")];
  expect(controls.find(b=>b.textContent==="Check Status")?.disabled).toBe(false);
  expect(controls.some(b=>["Submit Answer","Retry Evaluation"].includes(b.textContent??""))).toBe(false);
  expect(host.textContent).toContain("We could not confirm whether your evaluation was saved.");
  expect(router.state.location.pathname).toBe(path);expect(host.textContent).not.toContain("OFF_TOPIC");
 }finally{await act(async()=>root.unmount());router.dispose();host.remove();}
});
