import { act, useSyncExternalStore } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const fixture=vi.hoisted(()=>({ id: "A" as string|null, listeners:new Set<()=>void>(), review:vi.fn() }));
vi.mock("../src/context/AppContext",()=>({useApp:()=>{
  const id=useSyncExternalStore(callback=>{fixture.listeners.add(callback);return()=>{fixture.listeners.delete(callback);};},()=>fixture.id);
  return {user:id?{id,role:"student"}:null,session:id?{user:{id}}:null,authLoading:false};
}}));
vi.mock("../src/lib/backend",()=>({getPracticeReview:fixture.review}));
import Result from "../src/pages/student/Result";
import RequireRole from "../src/components/auth/RequireRole";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>;
const privateReview={version:1,transcript:"A PRIVATE TRANSCRIPT",correct_count:0,total_questions:1,
 question_reviews:[{question_index:0,question:"A PRIVATE QUESTION",selected_option:1,evidence:null,tip:null,selected_answer:"Wrong",correct_answer:"A PRIVATE ANSWER",is_correct:false,explanation:"A explanation"}]};
const owned={success:true,session_id:"owned-A",skill:"listening",score:0,feedback:"A PRIVATE FEEDBACK",review:privateReview};
const stale={pathname:"/result",search:"?session=owned-A",state:{sessionId:"owned-A",...owned}};
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});fixture.id="A";fixture.review.mockReset().mockImplementation(async()=>{if(fixture.id!=="A")throw new Error("403");return owned;});
 host=document.createElement("div");document.body.append(host);root=createRoot(host);
 router=createMemoryRouter([{path:"/result",element:<RequireRole role="student"><Result/></RequireRole>},{path:"/login",element:<p>Login</p>},{path:"/other",element:<p>Other</p>}],{initialEntries:[stale]});
});
afterEach(async()=>{await act(async()=>root.unmount());router.dispose();host.remove();fixture.listeners.clear();});
async function mount(){await act(async()=>root.render(<RouterProvider router={router}/>));}
async function identity(id:string|null){await act(async()=>{fixture.id=id;for(const notify of fixture.listeners)notify();});}
function expectPrivateAbsent(){for(const content of ["A PRIVATE TRANSCRIPT","A PRIVATE FEEDBACK","A PRIVATE QUESTION","A PRIVATE ANSWER"])expect(host.textContent).not.toContain(content);expect(host.querySelector('button[aria-expanded]')).toBeNull();}
it("A owns result; B switch and stale Back cannot disclose; A can return after authorization",async()=>{
 await mount();expect(host.textContent).toContain("A PRIVATE QUESTION");expect(host.textContent).toContain("0%");
 await act(async()=>host.querySelector<HTMLButtonElement>('button[aria-expanded="false"]')!.click());expect(host.textContent).toContain("A PRIVATE TRANSCRIPT");
 await identity("B");expectPrivateAbsent();
 await act(async()=>router.navigate("/other"));await act(async()=>router.navigate(-1));expectPrivateAbsent();
 await identity("A");expect(host.textContent).toContain("A PRIVATE QUESTION");expect(host.textContent).not.toContain("A PRIVATE TRANSCRIPT");
});
it.each([401,403])("backend %i with stale private state never falls back",async status=>{
 fixture.review.mockRejectedValue(new Error(String(status)));await mount();expectPrivateAbsent();expect(host.textContent).toContain("No result available");
});
it("logout then Back remains hidden, login A requires fresh review retrieval",async()=>{
 await mount();await identity(null);expectPrivateAbsent();expect(host.textContent).toContain("Login");
 await act(async()=>router.navigate(-1));expectPrivateAbsent();
 await identity("A");await act(async()=>router.navigate("/result?session=owned-A",{state:stale.state}));expect(host.textContent).toContain("A PRIVATE QUESTION");
});
it("late A ownership response cannot repopulate result after B signs in",async()=>{
 let finish!:(value:any)=>void;fixture.review.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await mount();
 await identity("B");await act(async()=>finish(owned));expectPrivateAbsent();
});
