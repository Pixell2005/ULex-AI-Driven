import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const db=vi.hoisted(()=>({rows:{} as Record<string,any>,queries:[] as string[]}));
vi.mock("../src/lib/supabase",()=>({supabase:{from:(table:string)=>{
 db.queries.push(table);const q:any={};for(const k of ["select","eq","in","not","order","limit"])q[k]=()=>q;
 q.maybeSingle=async()=>({data:table==="profiles"?profile:db.rows[table]?.[0]??null,error:null});
 q.then=(resolve:any,reject:any)=>Promise.resolve({data:db.rows[table]??[],error:null}).then(resolve,reject);return q;
}}}));
vi.mock("../src/context/AppContext",()=>({useApp:()=>({user:{id:"student",name:"Student",level:"B1"}})}));
vi.mock("recharts",()=>{const component=({children}:any)=><div>{children}</div>;return {ResponsiveContainer:component,LineChart:component,Line:()=>null,BarChart:component,Bar:component,Cell:()=>null,XAxis:()=>null,YAxis:()=>null,CartesianGrid:()=>null,Tooltip:()=>null};});
import Progress,{computeProgress} from "../src/pages/student/Progress";
import Dashboard from "../src/pages/student/Dashboard";
import Profile from "../src/pages/student/Profile";
import TeacherDashboard from "../src/pages/teacher/Dashboard";
import Students from "../src/pages/teacher/Students";
import StudentAnalytics from "../src/pages/teacher/StudentAnalytics";
import {averageScore} from "../src/lib/scores";
const profile={id:"student",name:"Student",email:"fixture@example.invalid",status:"Active",cefr_level:"B1"};
let root:Root,host:HTMLDivElement,router:ReturnType<typeof createMemoryRouter>;
const session=(score:number|null,skill="reading",student_id="student")=>({id:crypto.randomUUID(),student_id,skill,score,created_at:"2026-10-01",material_id:"material",cefr_level_at_session:"B1",improvements:[],strengths:[]});
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});host=document.createElement("div");document.body.append(host);root=createRoot(host);db.queries=[];db.rows={classes:[{id:"class",name:"Class",capacity:10}],class_students:[{class_id:"class",student_id:"student",student:profile}],materials:[],chapters:[]};});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();host.remove();});
async function mount(page:React.ReactNode,path="/test/:id",entry="/test/student") {router=createMemoryRouter([{path,element:page}],{initialEntries:[entry]});await act(async()=>root.render(<RouterProvider router={router}/>));}
it.each([[ [0],0 ],[[0,80],40],[[],null],[[null],null],[[null,0,80],40]])("average %j is %s",(scores,expected)=>{expect(averageScore(scores as any)).toBe(expected);});
it("zero Reading remains a weak area and a real chart point; NULL excluded",()=>{const p=computeProgress([session(0),session(80,"writing"),session(null,"reading")]);expect(p.overall).toBe(40);expect(p.skills.reading).toBe(0);expect(p.skills.listening).toBeNull();expect(p.totalSessions).toBe(2);expect(p.trend[0].reading).toBe(0);expect(p.areasToImprove).toContain("Reading practice");});
it.each([Progress,Dashboard,Profile,TeacherDashboard,Students,StudentAnalytics])("%s renders actual zero as 0%%",async(Page)=>{db.rows.practice_sessions=[session(0),session(null)];await mount(<Page/>);expect(host.textContent).toContain("0%");expect(host.textContent).not.toContain("No completed practice sessions yet");expect(db.queries).not.toContain("exercise_questions");});
it.each([Progress,Dashboard,Profile,TeacherDashboard,Students,StudentAnalytics])("%s includes zero with positive scores",async(Page)=>{db.rows.practice_sessions=[session(0),session(80)];await mount(<Page/>);expect(host.textContent).toContain("40%");});
it.each([Progress,Dashboard,Profile,TeacherDashboard,Students,StudentAnalytics])("%s treats only NULL sessions as no scored data",async(Page)=>{db.rows.practice_sessions=[session(null)];await mount(<Page/>);if(Page===Progress||Page===Dashboard){expect(host.textContent).toContain("0%");expect(host.textContent).toContain("History");}else expect(host.textContent).not.toContain("0%");});
it("Teacher aggregate includes a class whose average is zero",async()=>{db.rows.classes.push({id:"second",name:"Second",capacity:10});db.rows.class_students.push({class_id:"second",student_id:"other",student:{...profile,id:"other"}});db.rows.practice_sessions=[session(0),session(100,"reading","other")];await mount(<TeacherDashboard/>);expect(host.textContent).toContain("50%");expect(host.textContent).toContain("0%");});

it.each([Progress,Dashboard,Profile,TeacherDashboard,Students,StudentAnalytics])("%s empty sessions are not a zero result",async(Page)=>{db.rows.practice_sessions=[];await mount(<Page/>);if(Page===Progress||Page===Dashboard){expect(host.textContent).toContain("0%");expect(host.textContent).toContain("History");}else expect(host.textContent).not.toContain("0%");});
