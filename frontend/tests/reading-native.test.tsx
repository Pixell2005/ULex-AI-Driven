// Public fixtures from actual offline ASGI Reading generation/completion/GET.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixture from "./reading-native-fixtures.json";
const api=vi.hoisted(()=>({generate:vi.fn(),evaluate:vi.fn(),review:vi.fn(),audio:vi.fn(),stt:vi.fn()}));
vi.mock("../src/lib/backend",()=>({generateExercise:api.generate,evaluateExercise:api.evaluate,getPracticeReview:api.review,generateSessionAudio:api.audio,transcribeAudio:api.stt}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"11111111-1111-4111-8111-111111111111",level:"B1"}})}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{user:{id:"11111111-1111-4111-8111-111111111111"}}}})},from:(table:string)=>{
  const query:any={};for(const method of ["select","eq"])query[method]=()=>query;
  query.maybeSingle=async()=>({data:table==="materials"?{title:"Synthetic plants"}:{id:fixture.result.session_id,material_id:fixture.exercise.material_id,skill:"reading",score:100,cefr_level_at_session:"B1",created_at:"2026-10-26",feedback:fixture.result.feedback}});
  return query;
}}}));
import { safeError } from "../src/lib/errors";
import Exercise from "../src/pages/student/Exercise";
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>,sequence=0,currentAction="";
beforeEach(()=>{
  Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});
  api.generate.mockReset().mockResolvedValue(fixture.exercise);api.evaluate.mockReset().mockResolvedValue(fixture.result);api.review.mockReset().mockResolvedValue(fixture.history);
  api.audio.mockReset();api.stt.mockReset();vi.stubGlobal("fetch",vi.fn(()=>{throw new Error("Real network forbidden");}));
  host=document.createElement("div");document.body.append(host);root=createRoot(host);currentAction=`reading-${++sequence}`;
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();host.remove();vi.restoreAllMocks();vi.unstubAllGlobals();});
async function mount(mode="exercise"){
  router=createMemoryRouter([{path:"/student/practice/:chapterId/:materialId/exercise",element:<Exercise/>},{path:"/student/result",element:<Result/>},{path:"/student/history/:id",element:<PracticeDetail/>},{path:"/student/practice",element:<p>Practice list</p>}],{initialEntries:[mode==="exercise"?{pathname:`/student/practice/chapter/${fixture.exercise.material_id}/exercise`,state:{skill:"reading",practiceActionId:currentAction}}:mode==="result"?`/student/result?session=${fixture.result.session_id}`:`/student/history/${fixture.result.session_id}`]});
  await act(async()=>{root.render(<RouterProvider router={router}/>);await new Promise(r=>setTimeout(r,30));});
}
function button(text:string){return [...host.querySelectorAll("button")].find(b=>b.textContent?.includes(text))!;}
async function choose(index=0){await act(async()=>{(host.querySelectorAll(".reading-option")[index] as HTMLButtonElement).click();});}
async function answerAll(){for(let i=0;i<5;i++){await choose();if(i<4)await act(async()=>button("Next").click());}}
it("renders the exact public passage, numbering/options and honest paraphrase label without keys or audio",async()=>{
  await mount();expect(host.querySelector('.reading-passage-text')?.textContent).toBe(fixture.exercise.passage);
  expect(host.textContent).toContain("Question 1 of 5");expect(host.textContent).toContain("not a direct quotation");
  expect(host.querySelectorAll('.reading-option')).toHaveLength(4);expect(button("Next").disabled).toBe(true);
  expect(host.textContent).not.toMatch(/correct_index|ULEX_READING_NATIVE|correct_explanation/);
  expect(api.audio).not.toHaveBeenCalled();expect(api.stt).not.toHaveBeenCalled();expect(fetch).not.toHaveBeenCalled();
});
it("keeps selections while moving between questions and permits intentional changes before submit",async()=>{
  await mount();await choose(1);await act(async()=>button("Next").click());await choose(2);
  await act(async()=>button("Previous").click());expect(host.querySelectorAll('.reading-option')[1].getAttribute('aria-pressed')).toBe('true');
  await choose(0);await act(async()=>button("Next").click());expect(host.querySelectorAll('.reading-option')[2].getAttribute('aria-pressed')).toBe('true');
  expect(api.evaluate).not.toHaveBeenCalled();
});
it("submits actual complete selections only once and loads the identical saved result",async()=>{
  await mount();await answerAll();await act(async()=>{button("Submit Practice").click();button("Submit Practice")?.click();await new Promise(r=>setTimeout(r,20));});
  expect(api.evaluate).toHaveBeenCalledTimes(1);expect(api.evaluate.mock.calls[0][0].answers).toEqual({"0":0,"1":0,"2":0,"3":0,"4":0});
  expect(api.review).toHaveBeenCalledExactlyOnceWith(fixture.result.session_id);expect(host.textContent).toContain("100%");
  expect(host.querySelector('[aria-label="Saved Reading passage"]')?.textContent).toBe(fixture.exercise.passage);
});
it.each(["result","history"])("%s shows the same saved passage and explanation without generation or TTS",async mode=>{
  await mount(mode);expect(host.textContent).toContain("100%");expect(host.textContent).toContain(fixture.result.reading_context.objective);
  expect(host.textContent).toContain(fixture.result.review.question_reviews[0].explanation);
  expect(host.querySelector('[aria-label="Saved Reading passage"]')?.textContent).toBe(fixture.exercise.passage);
  expect(api.generate).not.toHaveBeenCalled();expect(api.audio).not.toHaveBeenCalled();expect(api.evaluate).not.toHaveBeenCalled();expect(fetch).not.toHaveBeenCalled();
});
it("same-action remount recovers the same passage and avoids a second generation dispatch",async()=>{
  await mount();await act(async()=>root.render(<p>Leaving task</p>));router.dispose();await mount();
  expect(api.generate).toHaveBeenCalledTimes(1);expect(host.querySelector('.reading-passage-text')?.textContent).toBe(fixture.exercise.passage);
});
it("evaluation failure keeps the task and selections for an explicit same-session retry",async()=>{
  api.evaluate.mockRejectedValueOnce(new Error("Synthetic failure"));await mount();await answerAll();
  await act(async()=>button("Submit Practice").click());expect(host.textContent).toContain("evaluation failed");
  expect(host.querySelector('.reading-passage-text')?.textContent).toBe(fixture.exercise.passage);
  expect(host.querySelector('.reading-option[aria-pressed="true"]')).not.toBeNull();
  await act(async()=>{button("Submit Practice").click();await new Promise(r=>setTimeout(r,20));});
  expect(api.evaluate).toHaveBeenCalledTimes(2);expect(api.evaluate.mock.calls[1][0].session_id).toBe(fixture.exercise.session_id);
});
it("generation failure gives an explicit retry with the same action",async()=>{
  api.generate.mockRejectedValueOnce(new Error("Synthetic failure"));await mount();expect(host.textContent).toContain("Could not generate exercise");
  await act(async()=>button("Retry").click());expect(api.generate).toHaveBeenCalledTimes(2);
  expect(api.generate.mock.calls[0][0].action_id).toBe(api.generate.mock.calls[1][0].action_id);
});
it("returns to Practice after a rejected exercise without repeating generation", async () => {
  api.generate.mockRejectedValueOnce(safeError({ detail: { code: "generation_invalid", reason_code: "CEFR_TOO_EASY" } }, 422));
  await mount();
  expect(host.textContent).toContain("too easy");
  expect(button("Retry")).toBeUndefined();
  await act(async () => button("Back to Practice").click());
  expect(host.textContent).toContain("Practice list");
  expect(api.generate).toHaveBeenCalledTimes(1);
});
it("zero score remains zero on the authenticated saved result",async()=>{
  api.review.mockResolvedValue({...fixture.history,score:0,score_breakdown:{comprehension:0},review:null});await mount("result");expect(host.textContent).toContain("0%");
});
it("failed saved review never renders route-state assessment details",async()=>{
  api.review.mockRejectedValue(new Error("Unavailable review"));await mount("result");expect(host.textContent).toContain("No result available");
  expect(host.textContent).not.toContain(fixture.result.reading_context.objective);expect(host.querySelector('[aria-label="Saved Reading passage"]')).toBeNull();
});
