import {act} from "react";
import {createRoot,type Root} from "react-dom/client";
import {createMemoryRouter,RouterProvider} from "react-router";
import {it,expect,vi,beforeEach,afterEach} from "vitest";
const fixture=vi.hoisted(()=>({review:vi.fn(),level:"C2",row:null as any,filters:[] as any[]}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"synthetic-student",level:fixture.level}})}));
vi.mock("../src/lib/backend",()=>({getPracticeReview:fixture.review}));
vi.mock("../src/lib/supabase",()=>({supabase:{from:(table:string)=>{
 const q:any={};for(const method of ["select","eq","not","order","in"])q[method]=(...args:any[])=>{fixture.filters.push([table,method,...args]);return q;};
 q.maybeSingle=async()=>({data:table==="practice_sessions"?fixture.row:{title:"Synthetic science material"},error:null});
 q.then=(resolve:any)=>Promise.resolve({data:table==="practice_sessions"?[fixture.row]:[{id:"material-science",title:"Synthetic science material"}],error:null}).then(resolve);
 return q;
}}}));
import History from "../src/pages/student/History";
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>;
const levels=["A1","A2","B1","B2","C1","C2"];
function saved(version:1|2){return {version,basis:"Submitted writing text",improved_version:null,
 ...(version===2?{skill:"writing",task_reference:"Explain a science observation.",answer_word_count:30}:{}),
 criteria_reviews:["content","grammar","vocabulary","organization"].map(criterion=>({criterion,score:70,
 what_was_good:"An understandable response.",issue:null,evidence_from_student_answer:null,correction:null,improved_example:null,
 explanation:"The response is understandable.",practice_tip:"Check the response against the task.",
 ...(version===2?{feedback_mode:"NO_ISSUE",development_kind:null,guidance:null,hypothetical_example:null}:{})}))};}
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});fixture.filters=[];fixture.level="C2";
 fixture.row={id:"owned",student_id:"synthetic-student",skill:"writing",score:70,cefr_level_at_session:"A1",created_at:"2026-10-17",material_id:"material-science",feedback:"Saved feedback"};
 fixture.review.mockReset();host=document.createElement("div");document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());router.dispose();host.remove();});
async function mount(Page:any){router=createMemoryRouter([{path:"/history",element:<Page/>},{path:"/detail/:id",element:<Page/>},{path:"/result",element:<Page/>}],
 {initialEntries:[Page===History?"/history":Page===Result?"/result?session=owned":"/detail/owned"]});await act(async()=>root.render(<RouterProvider router={router}/>));}
for(const level of levels)for(const skill of ["reading","listening","writing","speaking"])it(`History preserves ${level} for ${skill} after profile level changes`,async()=>{
 fixture.level=level==="C2"?"A1":"C2";Object.assign(fixture.row,{skill,cefr_level_at_session:level});await mount(History);
 const rows=host.querySelectorAll("tbody tr");expect(rows).toHaveLength(1);expect(rows[0].textContent).toContain(level);
 expect(rows[0].textContent).toContain("Synthetic science material");expect(rows[0].textContent).toContain("70%");
 expect(fixture.filters).toContainEqual(["practice_sessions","eq","student_id","synthetic-student"]);
 expect(fixture.filters).toContainEqual(["practice_sessions","not","score","is",null]);
});
for(const level of levels)for(const version of [1,2] as const)for(const Page of [Result,PracticeDetail])it(`${Page.name} reopens Writing v${version} at historical ${level}`,async()=>{
 fixture.row.cefr_level_at_session=level;fixture.review.mockResolvedValue({success:true,session_id:"owned",skill:"writing",score:70,feedback:"Saved feedback",review:saved(version)});
 await mount(Page);expect(fixture.review).toHaveBeenCalledWith("owned");expect(host.querySelectorAll("details")).toHaveLength(4);
 expect(host.textContent).toContain("70%");expect(host.textContent).toContain("Handled well:");
 if(Page===PracticeDetail)expect(host.textContent).toContain(level);
 if(version===2)expect(host.textContent).toContain("Explain a science observation.");
});
