import { act } from "react";
import { readFileSync } from "node:fs";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
const state=vi.hoisted(()=>({user:{id:"student",name:"Student",level:"C2"},rows:[] as any[],failed:false,defer:null as null|Promise<any>}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:state.user})}));
vi.mock("../src/lib/chapters",()=>({listChapters:async()=>[],combineChapters:(rows:any[])=>rows}));
vi.mock("../src/lib/supabase",()=>({supabase:{from:(table:string)=>{
  const filters:Record<string,unknown>={};const captured=[...state.rows];const pending=state.defer;
  if(table==="practice_sessions")state.defer=null;
  const result=()=>({data:table==="materials"?[{id:"material",title:"Saved material"}]:captured.filter(r=>Object.entries(filters).every(([k,v])=>r[k]===v)),error:state.failed?{message:"PRIVATE_DB_ERROR"}:null});
  const q:any={select:()=>q,eq:(k:string,v:unknown)=>{filters[k]=v;return q;},not:()=>q,in:()=>q,order:()=>q,
    then:(resolve:any,reject:any)=>(pending&&table==="practice_sessions"?pending:Promise.resolve(result())).then(resolve,reject)};
  return q;
}}}));
vi.mock("recharts",()=>{const C=({children}:any)=><div>{children}</div>;return {ResponsiveContainer:C,LineChart:({data}:any)=><div data-testid="weekly-trend" data-points={JSON.stringify(data)}/>,Line:()=>null,XAxis:()=>null,YAxis:()=>null,CartesianGrid:()=>null,Tooltip:()=>null};});
import { currentLevelSessions } from "../src/lib/level-progress";
import Dashboard from "../src/pages/student/Dashboard";
import Progress from "../src/pages/student/Progress";
import History from "../src/pages/student/History";
import UniversityLogo from "../src/components/UniversityLogo";
import ResultExperience from "../src/components/ResultExperience";
import type { EvaluateResponse } from "../src/lib/backend";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>|undefined;
const session=(level:string|null,score:number|null,skill="reading")=>({id:crypto.randomUUID(),student_id:"student",material_id:"material",cefr_level_at_session:level,score,skill,created_at:"2026-10-28T12:00:00Z"});
beforeEach(()=>{
 Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});state.user={id:"student",name:"Student",level:"C2"};
 state.rows=[];state.failed=false;state.defer=null;host=document.createElement("div");document.body.append(host);root=createRoot(host);
 vi.stubGlobal("fetch",vi.fn(()=>{throw new Error("REAL_NETWORK_FORBIDDEN");}));
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();router=undefined;host.remove();vi.unstubAllGlobals();});
async function mount(Page:typeof Dashboard|typeof Progress|typeof History){
 router=createMemoryRouter([{path:"/test",element:<Page/>}],{initialEntries:["/test"]});
 await act(async()=>root.render(<RouterProvider router={router!}/>));
}

const integrationTape = process.env.ULEX_MOCK_AI_TAPE;
it.skipIf(!integrationTape)("renders disposable API results and persisted History and Progress for all 24 cases", async () => {
 const tape = JSON.parse(readFileSync(integrationTape!, "utf8")) as {
  owner: string;
  rows: { level: string; skill: string; session: Record<string, unknown>; saved: EvaluateResponse }[];
 };
 expect(tape.rows).toHaveLength(24);
 expect(new Set(tape.rows.map(row => `${row.skill}/${row.level}`)).size).toBe(24);
 state.user = { id: tape.owner, name: "Fixture Student", level: "A2" };
 state.rows = tape.rows.map(row => row.session);
 await mount(History);
 expect(host.querySelectorAll("tbody tr")).toHaveLength(24);
 await act(async()=>root.render(<div/>));
 router?.dispose();
 for (const level of ["A1","A2","B1","B2","C1","C2"]) {
  state.user = {...state.user, level};
  const cohort = tape.rows.filter(row => row.level === level);
  expect(cohort).toHaveLength(4);
  const overall = Math.round(cohort.reduce((total,row) => total + row.saved.score, 0) / cohort.length);
  for (const Page of [Dashboard, Progress]) {
   await mount(Page);
   expect(host.textContent).toContain(`${overall}%`);
   await act(async()=>root.render(<div/>));
   router?.dispose();
  }
 }
 router=undefined;
 for (const row of tape.rows) {
  await act(async()=>root.render(<ResultExperience data={row.saved} onNavigate={()=>{}} />));
  expect(host.textContent).toContain(`${row.saved.score}%`);
 }
});
it.each(["A1","A2","B1","B2","C1","C2"])("cohort %s contains only its own completed scored sessions",level=>{
 const rows=[...["A1","A2","B1","B2","C1","C2"].map(l=>session(l,80)),session(level,null),session(null,100)];
 const original=JSON.stringify(rows);expect(currentLevelSessions(rows,level)).toHaveLength(1);expect(JSON.stringify(rows)).toBe(original);
});
it("unknown or unassigned levels never inherit another cohort",()=>{
 expect(currentLevelSessions([session("B1",90)],undefined)).toEqual([]);
 expect(currentLevelSessions([session("B1",90)],"C3")).toEqual([]);
});
it.each([Dashboard,Progress])("new C2 shows 0 percent without deleting B1 results",async Page=>{
 state.rows=[session("B1",90)];await mount(Page);
 expect(host.textContent).toContain("0%");expect(host.textContent).toContain("C2");expect(host.textContent).toContain("History");
 if(Page===Dashboard)expect(host.textContent).toContain("Saved material");
 expect(state.rows).toHaveLength(1);expect(state.rows[0].score).toBe(90);
});
it.each([Dashboard,Progress])("C2 averages exclude B1 and include a genuine zero",async Page=>{
 state.rows=[session("B1",100),session("C2",0),session("C2",80),session("C2",null)];await mount(Page);
 expect(host.textContent).toContain("40%");expect(host.textContent).not.toContain("60%");
});
it.each([Dashboard,Progress])("keeps productive-skill weeks from different years separate",async Page=>{
 state.rows=[
  {...session("C2",40,"writing"),created_at:new Date(2025,0,5,12).toISOString()},
  {...session("C2",80,"writing"),created_at:new Date(2031,0,5,12).toISOString()},
  {...session("C2",60,"speaking"),created_at:new Date(2024,11,29,12).toISOString()},
  {...session("C2",100,"speaking"),created_at:new Date(2025,0,1,12).toISOString()},
 ];
 await mount(Page);
 if(Page===Dashboard){
  const expand=[...host.querySelectorAll("button")].find(button=>button.textContent?.includes("See more"));
  await act(async()=>expand!.click());
 }
 const chart=host.querySelector('[data-testid="weekly-trend"]');
 expect(JSON.parse(chart?.getAttribute("data-points")??"[]")).toEqual([
  {label:"Dec 29, 2024",listening:null,speaking:80,reading:null,writing:null},
  {label:"Jan 5, 2025",listening:null,speaking:null,reading:null,writing:40},
  {label:"Jan 5, 2031",listening:null,speaking:null,reading:null,writing:80},
 ]);
});
it("History continues to show completed sessions from both B1 and C2",async()=>{
 state.rows=[session("B1",90),session("C2",80)];await mount(History);
 expect(host.textContent).toContain("B1");expect(host.textContent).toContain("C2");
 expect(host.textContent).toContain("90%");expect(host.textContent).toContain("80%");
});
it("progress read failure is an error, not a false reset",async()=>{
 state.failed=true;await mount(Dashboard);
 expect(host.querySelector('[role="alert"]')?.textContent).toContain("Could not load progress");
 expect(host.querySelector('[data-testid="current-level-progress"]')?.textContent).not.toContain("No completed practice at");
 expect(host.textContent).not.toContain("PRIVATE_DB_ERROR");
});
it("level change while mounted recalculates without reusing old progress",async()=>{
 state.user={...state.user,level:"B1"};state.rows=[session("B1",90)];await mount(Dashboard);
 expect(host.querySelector('[data-testid="current-level-progress"]')?.textContent).toContain("90%");
 state.user={...state.user,level:"C2"};await act(async()=>root.render(<RouterProvider router={router!}/>));
 // Re-render the route element as a context change would do in production.
 await act(async()=>router!.navigate("/test",{state:{refresh:1}}));
 expect(host.querySelector('[data-testid="current-level-progress"]')?.textContent).toContain("0%");
 expect(host.querySelector('[data-testid="current-level-progress"]')?.textContent).not.toContain("90%");
});
it("late prior-level response cannot overwrite the new level cohort",async()=>{
 let finish:(value:any)=>void=()=>{};state.user={...state.user,level:"B1"};
 const old=[session("B1",90)];state.defer=new Promise(resolve=>{finish=resolve;});
 await mount(Dashboard);state.user={...state.user,level:"C2"};state.rows=[];
 await act(async()=>router!.navigate("/test",{state:{refresh:1}}));
 await act(async()=>finish({data:old,error:null}));
 expect(host.querySelector('[data-testid="current-level-progress"]')?.textContent).not.toContain("90%");
});
it("brand uses the local transparent crest with descriptive alternative text",async()=>{
 await act(async()=>root.render(<UniversityLogo/>));
 const img=host.querySelector("img")!;expect(img.getAttribute("src")).toBe("/images/unklab-logo.png");
 expect(img.alt).toBe("Universitas Klabat");
});
