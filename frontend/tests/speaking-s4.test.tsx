import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const fixture=vi.hoisted(()=>({review:vi.fn(),user:{id:"student"},row:null as any,queries:[] as any[],history:[] as any[]}));
vi.mock("../src/lib/backend",()=>({getPracticeReview:fixture.review}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:fixture.user})}));
vi.mock("../src/lib/supabase",()=>({supabase:{from:(table:string)=>{
  const record:any={table,filters:[]};fixture.queries.push(record);const q:any={};
  for(const method of ["select","eq","not","order","in"]) q[method]=(...args:any[])=>{record.filters.push([method,...args]);return q;};
  q.maybeSingle=async()=>({data:table==="practice_sessions"?fixture.row:{title:"Saved Material"},error:null});
  q.then=(resolve:any,reject:any)=>Promise.resolve({data:table==="practice_sessions"?fixture.history.filter(r=>r.score!==null):[{id:"material",title:"Saved Material"}],error:null}).then(resolve,reject);
  return q;
}}}));
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import History from "../src/pages/student/History";
import { computeProgress } from "../src/pages/student/Progress";
import SpeakingSavedResult from "../src/components/SpeakingSavedResult";
import { speakingContext,speakingSavedData } from "../src/lib/speaking-review";
import { UserSafeError } from "../src/lib/errors";
const saved=()=>({success:true,session_id:"owned",skill:"speaking",score:0,feedback:"Exact saved feedback, with no generic praise.",
  strengths:["One saved strength."],improvements:["One saved improvement."],score_breakdown:{content:0,grammar:0,vocabulary:0,organization:0},
  speaking_context:{version:1 as const,prompt:"Explain the role of sunlight in plant growth.",transcript:"Plants use sunlight to make food.\nThis helps growth.",
    transcript_origin:"server" as const,level:"B1",material_title:"Saved Material",created_at:"2026-10-13T12:00:00Z",practice_seconds:37},
  review:{version:1 as const,basis:"Transcript only",improved_version:"Sunlight allows plants to make food for growth.",criteria_reviews:
    ["content","grammar","vocabulary","organization"].map(criterion=>({criterion,score:0,what_was_good:"Saved observation.",issue:null,evidence_from_student_answer:null,
      correction:null,explanation:"Saved explanation.",improved_example:null,practice_tip:"Saved tip."}))}});
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>|undefined;
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});fixture.user={id:"student"};fixture.review.mockReset().mockResolvedValue(saved());fixture.queries=[];
  fixture.row={id:"owned",skill:"speaking",score:0,feedback:"Basic saved feedback.",strengths:null,improvements:null,score_breakdown:null,cefr_level_at_session:"B1",duration_seconds:37,created_at:"2026-10-13",material_id:"material"};
  fixture.history=[];host=document.createElement("div");document.body.append(host);root=createRoot(host);vi.stubGlobal("fetch",vi.fn(()=>{throw new Error("No provider or write request allowed");}));});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();host.remove();vi.unstubAllGlobals();});
async function mount(entry:any="/student/result?session=owned"){
  router=createMemoryRouter([{path:"/student/result",element:<Result/>},{path:"/student/history/:id",element:<PracticeDetail/>},{path:"/student/history",element:<History/>}],{initialEntries:[entry]});
  await act(async()=>root.render(<RouterProvider router={router!}/>));
}
it("direct Result reconstructs exact saved task, full transcript, zero and criteria without route state",async()=>{
  await mount();expect(host.textContent).toContain(saved().speaking_context.prompt);expect(host.textContent).toContain(saved().speaking_context.transcript);
  expect(host.textContent).toContain("0%");expect(host.textContent).toContain("Practice Time: 0:37");expect(host.textContent).toContain("audio features are not assessed");
  expect(host.textContent).toContain(saved().feedback);expect(host.textContent).toContain("One saved strength.");expect(host.textContent).toContain("One saved improvement.");
  expect(host.textContent).toContain("Improved Example");expect(host.querySelectorAll("details")).toHaveLength(4);expect(host.querySelector("audio")).toBeNull();
  expect(host.textContent?.replace('Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.', "")).not.toMatch(/Recording Duration|Speaking Duration|Pronunciation|Accent|Intonation|Replay your recording|Great work/);
  expect(fixture.review).toHaveBeenCalledTimes(1);expect(globalThis.fetch).not.toHaveBeenCalled();
});
it("forged navigation score and transcript are ignored",async()=>{
  await mount({pathname:"/student/result",search:"?session=owned",state:{sessionId:"other",score:100,transcript:"FORGED TRANSCRIPT",prompt:"FORGED PROMPT"}});
  expect(host.textContent).toContain("0%");expect(host.textContent?.replace('Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.', "")).not.toMatch(/FORGED|100%/);expect(fixture.review).toHaveBeenCalledWith("owned");
});
it.each(["/student/result?session=owned","/student/history/owned"])("no-local-issue uses a neutral assessment label at low scores on %s",async(entry)=>{
  const data=saved();
  data.review.criteria_reviews.forEach(c=>{c.explanation="The answer does not explain the requested reasons.";});
  fixture.review.mockResolvedValue(data);await mount(entry);
  expect(host.textContent).toContain("0%");expect(host.textContent).toContain("Assessment: ");
  expect(host.textContent).toContain("does not explain the requested reasons");
  expect(host.textContent).not.toContain("Handled well:");
  expect(globalThis.fetch).not.toHaveBeenCalled();
});
it("refresh remount loads the saved result without evaluation or STT",async()=>{
  await mount();await act(async()=>root.unmount());router?.dispose();root=createRoot(host);await mount();
  expect(host.textContent).toContain(saved().speaking_context.transcript);expect(fixture.review).toHaveBeenCalledTimes(2);expect(globalThis.fetch).not.toHaveBeenCalled();
});
it("PracticeDetail renders the same complete owned Speaking review",async()=>{
  await mount("/student/history/owned");expect(host.textContent).toContain("Speaking Task");expect(host.textContent).toContain("Your Transcript");
  expect(host.textContent).toContain(saved().speaking_context.prompt);expect(host.textContent).toContain(saved().speaking_context.transcript);expect(host.textContent).toContain("Improved Example");
  expect(fixture.queries[0].filters).toContainEqual(["eq","student_id","student"]);expect(globalThis.fetch).not.toHaveBeenCalled();
});
it("pending transcription is not a completed zero result",async()=>{
  fixture.row.score=null;await mount("/student/history/owned");expect(host.textContent).toContain("Practice not completed");expect(host.textContent).not.toContain("0%");fixture.review.mock.calls.forEach(()=>{throw new Error("No completed review read expected");});
});
it.each([[409,"not been completed"],[403,"permission"],[404,"not found"],[502,"could not be loaded"]])("Result safely distinguishes HTTP %i",async(status,message)=>{
  fixture.review.mockRejectedValue(new UserSafeError(status===403?"ACCESS_DENIED":status===404?"NOT_FOUND":"TEMPORARY_SERVICE",status));await mount();
  expect(host.textContent).toContain(message);expect(host.textContent).not.toContain("0%");
});
it("legacy transcript is visible without claiming server STT certification",async()=>{
  const data=saved();data.speaking_context.transcript_origin="legacy" as any;data.review=null as any;fixture.review.mockResolvedValue(data);await mount();
  expect(host.textContent).toContain(data.speaking_context.transcript);expect(host.textContent).toContain("transcription details are unavailable");
  expect(host.textContent).not.toContain("server-generated");expect(host.textContent).not.toContain("Improved Example");
});
it("missing transcript/task/review safely keeps saved zero feedback",async()=>{
  const data=saved();data.speaking_context=null as any;data.review={version:99} as any;fixture.review.mockResolvedValue(data);await mount();
  expect(host.textContent).toContain("Transcript unavailable");expect(host.textContent).toContain("Task unavailable");expect(host.textContent).toContain("0%");expect(host.textContent).toContain(data.feedback);
});
it("malformed and contradictory detail scores do not override the persisted total",async()=>{
  const data=saved();data.review.criteria_reviews[0].score=99;fixture.review.mockResolvedValue(data);await mount();
  expect(host.textContent).toContain("0%");expect(host.querySelectorAll("details")).toHaveLength(0);expect(host.textContent).not.toContain("99%");
});
it("native criterion toggles add no requests and long transcripts wrap as safe text",async()=>{
  const data=saved();data.speaking_context.transcript="<script>not executable</script>"+"longword".repeat(900);fixture.review.mockResolvedValue(data);await mount();
  expect(host.querySelector("script")).toBeNull();expect(host.textContent).toContain(data.speaking_context.transcript);
  expect(host.innerHTML).toContain("overflow-wrap:anywhere");host.querySelector("details")!.open=true;
  expect(fixture.review).toHaveBeenCalledTimes(1);expect(globalThis.fetch).not.toHaveBeenCalled();
});
it("Speaking context/model drops all unknown private fields and invalid optional JSON",()=>{
  const data={...saved(),answers:{private:"PRIVATE"},speaking_context:{...saved().speaking_context,expected_response_context:"PRIVATE",receipt:"PRIVATE"}};
  const clean=speakingSavedData(data);expect(JSON.stringify(clean)).not.toContain("PRIVATE");
  expect(speakingContext({...data.speaking_context,transcript_origin:"server",transcript:null})).toBeNull();
  expect(speakingContext({...data.speaking_context,practice_seconds:-1})).toBeNull();
  expect(speakingContext({...data.speaking_context,transcript:"x".repeat(10001)})).toBeNull();
});
it("History remains a lightweight completed list preserving Speaking zero and actual attempt link",async()=>{
  fixture.history=[{...fixture.row,created_at:"2026-10-13",score:0},{...fixture.row,id:"pending",score:null}];await mount("/student/history");
  expect(host.textContent).toContain("0%");expect(fixture.queries[0].filters).toContainEqual(["not","score","is",null]);expect(host.textContent).not.toContain("Your Transcript");
  const row=host.querySelector("tbody tr") as HTMLElement;expect(row).not.toBeNull();await act(async()=>row.click());
  expect(router!.state.location.pathname).toBe("/student/history/owned");
  expect(fixture.review).toHaveBeenCalledTimes(1);expect(globalThis.fetch).not.toHaveBeenCalled();
});
it("Progress only counts completed Speaking scores and review reads cannot change aggregates",()=>{
  const rows=[{skill:"speaking",score:0,created_at:"2026-10-13"},{skill:"speaking",score:null,created_at:"2026-10-13"},{skill:"speaking",score:80,created_at:"2026-10-13"}];
  const before=computeProgress(rows);speakingSavedData(saved());expect(computeProgress(rows)).toEqual(before);
  expect(before.totalSessions).toBe(2);expect(before.overall).toBe(40);expect(before.skills.speaking).toBe(40);
});
it("missing PracticeDetail session is safe and does not read review",async()=>{fixture.row=null;await mount("/student/history/missing");expect(host.textContent).toContain("not found");expect(fixture.review).not.toHaveBeenCalled();});
it("late PracticeDetail read cannot replace context after changing the session",async()=>{
  let resolve:(data:any)=>void=()=>{};fixture.review.mockImplementationOnce(()=>new Promise(r=>{resolve=r;}));
  await mount("/student/history/owned");
  fixture.row={...fixture.row,id:"other"};fixture.review.mockResolvedValue({...saved(),session_id:"other",speaking_context:{...saved().speaking_context,prompt:"Second saved task"}});
  await act(async()=>router!.navigate("/student/history/other"));await act(async()=>resolve(saved()));
  expect(host.textContent).toContain("Second saved task");expect(host.textContent).not.toContain(saved().speaking_context.prompt);
});
it("PracticeDetail authorization failure hides saved content",async()=>{
  fixture.review.mockRejectedValue(new UserSafeError("ACCESS_DENIED",403));await mount("/student/history/owned");expect(host.textContent).toContain("permission");expect(host.textContent).not.toContain("Basic saved feedback");
});
it("malformed numeric score is rejected instead of rendering a forged result",async()=>{
  fixture.row.score="100";await mount("/student/history/owned");expect(host.textContent).toContain("Saved score could not be confirmed");expect(host.textContent).not.toContain("100%");expect(fixture.review).not.toHaveBeenCalled();
});
