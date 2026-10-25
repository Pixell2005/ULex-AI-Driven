import {act} from "react";
import {createRoot,type Root} from "react-dom/client";
import {createMemoryRouter,RouterProvider} from "react-router";
import {it,expect,vi,beforeEach,afterEach} from "vitest";
const auth=vi.hoisted(()=>({row:null as any}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"synthetic-owner"}})}));
vi.mock("../src/lib/supabase",()=>({supabase:{auth:{getSession:async()=>({data:{session:{access_token:"synthetic-offline"}},error:null})},
 from:(table:string)=>{const q:any={};q.select=q.eq=()=>q;q.maybeSingle=async()=>({data:table==="materials"?{title:"Synthetic material"}:auth.row,error:null});return q;}}}));
import {getPracticeReview,evaluateExercise} from "../src/lib/backend";
import {validReview} from "../src/lib/review";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import v3 from "./writing-v3-fixtures.json";
import v4 from "./writing-v4-fixtures.json";
import v5 from "./writing-ai-first-fixtures.json";

function legacy(version:number){return {version,basis:"Submitted writing text",improved_version:null,
 ...(version===2?{skill:"writing",task_reference:"Describe a synthetic observation.",answer_word_count:25}:{}),
 criteria_reviews:["content","grammar","vocabulary","organization"].map(criterion=>({criterion,score:70,what_was_good:"Understandable response.",
 issue:null,evidence_from_student_answer:null,correction:null,improved_example:null,explanation:"An understandable response.",practice_tip:"Review the task.",
 ...(version===2?{feedback_mode:"NO_ISSUE",development_kind:null,guidance:null,hypothetical_example:null}:{})}))};}
function saved(version=5):any{
 const review:any=version<3?legacy(version):structuredClone(version===3?v3[0].review:version===4?v4[0].review:v5[0].review);
 const a=version===5?review.ai_assessment:review.assessment;
 return {success:true,session_id:"A",skill:"writing",score:a?.score??70,feedback:"Confirmed backend feedback",strengths:[],improvements:[],
  score_breakdown:a?.score_breakdown??Object.fromEntries(review.criteria_reviews.map((r:any)=>[r.criterion,r.score])),review};
}
const response=(v:any,status=200)=>new Response(JSON.stringify(v),{status,headers:{"Content-Type":"application/json"}});
const call=(method:string,id="A")=>method==="GET"?getPracticeReview(id):evaluateExercise({session_id:id,answer:"Synthetic submitted text."});
let host:HTMLDivElement,root:Root,router:any;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});host=document.createElement("div");document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();router=undefined;host.remove();vi.unstubAllGlobals();});

for(const method of ["GET","POST"])it(`C1 original ${method}: basic 70 survives invalid Review and breakdown 97`,async()=>{
 const p=saved();p.score=70;p.review.ai_assessment.criteria.grammar.evidence.text="FABRICATED_EVIDENCE";
 p.score_breakdown={content:97,grammar:97,vocabulary:97,organization:97};p.feedback="UNVERIFIED_PROSE";p.strengths=["UNVERIFIED_STRENGTH"];p.improvements=["UNVERIFIED_IMPROVEMENT"];p.corrections=["UNVERIFIED_CORRECTION"];
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));const result=await call(method);
 expect(result.score).toBe(70);expect(result.review).toBeNull();expect(result.score_breakdown).toBeNull();expect(result.strengths).toEqual([]);expect(result.improvements).toEqual([]);
 expect(JSON.stringify(result)).not.toContain("UNVERIFIED");expect(JSON.stringify(result)).not.toContain("FABRICATED");
});
for(const version of [1,2,3,4,5])for(const method of ["GET","POST"])it(`valid v${version} ${method} retains exact backend values`,async()=>{
 const p=saved(version);expect(validReview(p.review)).toBe(true);vi.stubGlobal("fetch",vi.fn(async()=>response(p)));
 expect(await call(method)).toEqual(p);
});
for(const score of [0,70])for(const method of ["GET","POST"])it(`basic-only ${method} score ${score} is preserved`,async()=>{
 const p={...saved(),score,review:null,score_breakdown:null,feedback:"Detailed Writing assessment is temporarily unavailable. Your saved score is shown; please try loading the result again."};
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));expect(await call(method)).toEqual(p);
});
for(const version of [1,2,3,4,5])for(const problem of ["extra","missing","wrong_names","wrong_score"])it(`v${version} ${problem} breakdown is suppressed with detail`,async()=>{
 const p=saved(version);
 if(problem==="extra")p.score_breakdown.extra=97;
 if(problem==="missing")delete p.score_breakdown.grammar;
 if(problem==="wrong_names"){p.score_breakdown.arbitrary=p.score_breakdown.grammar;delete p.score_breakdown.grammar;}
 if(problem==="wrong_score")p.score_breakdown.grammar=(p.score_breakdown.grammar+1)%101;
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));const result=await call("GET");expect(result.score).toBe(p.score);expect(result.score_breakdown).toBeNull();expect(result.review).toBeNull();
});
for(const version of [3,4,5])it(`C2 original v${version}: envelope total mismatch does not replace basic score`,async()=>{
 const p=saved(version);p.score=13;expect(validReview(p.review)).toBe(true);
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));const result=await call("GET");expect(result.score).toBe(13);expect(result.review).toBeNull();expect(result.score_breakdown).toBeNull();
});
it("v3's own total remains valid without imposing v4 aggregation",async()=>{
 const p=saved(3);p.review.assessment.score=13;p.score=13;expect(validReview(p.review)).toBe(true);
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));expect(await call("GET")).toEqual(p);
});
for(const version of [1,2])it(`legacy v${version} total is not invented from criterion scores`,async()=>{
 const p=saved(version);p.score=13;p.score_breakdown=null;expect(validReview(p.review)).toBe(true);
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));expect(await call("GET")).toEqual(p);
});
for(const version of [1,2,3,4,5])for(const skill of ["reading","listening","speaking"])it(`C2 family ${skill} cannot carry Writing v${version}`,async()=>{
 const p={...saved(version),skill};vi.stubGlobal("fetch",vi.fn(async()=>response(p)));await expect(call("GET")).rejects.toMatchObject({code:"TEMPORARY_SERVICE"});
});
for(const method of ["GET","POST"])it(`C3 original ${method}: wrong returned session rejects entire packet`,async()=>{
 const p={...saved(),session_id:"B"};vi.stubGlobal("fetch",vi.fn(async()=>response(p)));await expect(call(method)).rejects.toMatchObject({code:"TEMPORARY_SERVICE"});
});
for(const method of ["GET","POST"])it(`C3 ${method}: basic-only wrong session also rejects`,async()=>{
 const p={...saved(),session_id:"B",review:null,score_breakdown:null};vi.stubGlobal("fetch",vi.fn(async()=>response(p)));await expect(call(method)).rejects.toMatchObject({code:"TEMPORARY_SERVICE"});
});
it("null or missing detail with uncorroborated breakdown cannot expose prose",async()=>{
 for(const absent of [null,undefined]){
  const p={...saved(),review:absent,feedback:"UNVERIFIED",score_breakdown:{arbitrary:97}};
  vi.stubGlobal("fetch",vi.fn(async()=>response(p)));const result=await call("GET");expect(result.score_breakdown).toBeNull();expect(result.review).toBeNull();expect(result.feedback).not.toContain("UNVERIFIED");
 }
});
it("safe missing optional review stays compatible when breakdown is null",async()=>{
 const p=saved();delete p.review;p.score_breakdown=null;vi.stubGlobal("fetch",vi.fn(async()=>response(p)));
 expect(await call("GET")).toEqual({...p,review:null});
});
it("concurrent delayed packets stay bound to each request",async()=>{
 const queue:((v:Response)=>void)[]=[];vi.stubGlobal("fetch",vi.fn(()=>new Promise<Response>(r=>queue.push(r))));
 const a=call("GET","A");const b=call("GET","B");await Promise.resolve();await Promise.resolve();
 queue[1](response({...saved(),session_id:"B"}));expect((await b).session_id).toBe("B");
 const rejected=expect(a).rejects.toMatchObject({code:"TEMPORARY_SERVICE"});queue[0](response({...saved(),session_id:"B"}));await rejected;
});
for(const skill of ["reading","listening","speaking"])it(`${skill}: basic non-Writing GET/POST compatibility is unchanged`,async()=>{
 const p={success:true,session_id:"B",skill,score:0,feedback:"Other skill",strengths:[],improvements:[],score_breakdown:null,review:null};
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));
 const get=await call("GET");expect(get.session_id).toBe("B");expect(get.skill).toBe(skill);expect(get.score).toBe(0);
 expect(await call("POST")).toEqual(p);
});
it("invalid required basic score rejects instead of fabricating zero",async()=>{
 vi.stubGlobal("fetch",vi.fn(async()=>response({...saved(),score:"70"})));await expect(call("GET")).rejects.toMatchObject({code:"TEMPORARY_SERVICE"});
});
it("History does not render either incoming or raw 97 after client rejects detail",async()=>{
 const p=saved();p.score=70;p.score_breakdown={content:97,grammar:97,vocabulary:97,organization:97};p.review.ai_assessment.criteria.grammar.evidence.text="FABRICATED";
 auth.row={id:"A",skill:"writing",score:70,cefr_level_at_session:"B1",created_at:"2026-01-01",material_id:"synthetic-material",score_breakdown:{content:97}};
 vi.stubGlobal("fetch",vi.fn(async()=>response(p)));router=createMemoryRouter([{path:"/detail/:id",element:<PracticeDetail/>}],{initialEntries:["/detail/A"]});
 await act(async()=>root.render(<RouterProvider router={router}/>));expect(host.textContent).toContain("70%");expect(host.textContent).not.toContain("97%");expect(host.textContent).not.toContain("Score Breakdown");
});
