import {act,useLayoutEffect,useSyncExternalStore} from "react";
import {createRoot,type Root} from "react-dom/client";
import {createMemoryRouter,RouterProvider} from "react-router";
import {it,expect,vi,beforeEach,afterEach} from "vitest";
const auth=vi.hoisted(()=>({id:"A" as string|null,listeners:new Set<()=>void>()}));
const db=vi.hoisted(()=>({requests:[] as any[]}));
vi.mock("../src/context/AppContext",async()=>{
 const {useSyncExternalStore}=await import("react");
 return {useApp:()=>{const id=useSyncExternalStore((f)=>{auth.listeners.add(f);return()=>{auth.listeners.delete(f);};},()=>auth.id);return {user:id?{id}:null};}};
});
vi.mock("../src/lib/supabase",()=>({supabase:{from:(table:string)=>{
 const filters:any[]=[];let columns="";
 const request=()=>new Promise((resolve,reject)=>db.requests.push({table,filters:[...filters],columns,resolve,reject}));
 const q:any={select:(s:string)=>{columns=s;return q;},eq:(...args:any[])=>{filters.push(["eq",...args]);return q;},
  not:(...args:any[])=>{filters.push(["not",...args]);return q;},
  order:(...args:any[])=>{filters.push(["order",...args]);return request();},
  in:(...args:any[])=>{filters.push(["in",...args]);return request();}};return q;
}}}));
import History from "../src/pages/student/History";
let host:HTMLDivElement,root:Root,router:ReturnType<typeof createMemoryRouter>,snapshots:{id:string|null,text:string}[];
function Observer(){
 const id=useSyncExternalStore(f=>{auth.listeners.add(f);return()=>{auth.listeners.delete(f);};},()=>auth.id);
 useLayoutEffect(()=>{snapshots.push({id,text:host.textContent??""});},[id]);
 return <History/>;
}
beforeEach(()=>{Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});auth.id="A";db.requests=[];snapshots=[];
 host=document.createElement("div");document.body.append(host);root=createRoot(host);vi.spyOn(console,"error").mockImplementation(()=>{});
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();host.remove();vi.restoreAllMocks();});
async function mount(){router=createMemoryRouter([{path:"/history",element:<Observer/>},{path:"/student/history/:id",element:<p>Detail destination</p>}],{initialEntries:["/history"]});await act(async()=>root.render(<RouterProvider router={router}/>));}
async function identity(id:string|null){await act(async()=>{auth.id=id;auth.listeners.forEach(f=>f());});}
async function resolve(index:number,data:any,error:any=null){await act(async()=>db.requests[index].resolve({data,error}));}
async function reject(index:number){await act(async()=>db.requests[index].reject(new Error("synthetic offline failure")));}
const row=(who="A",skill="writing",score=97)=>({id:`session-${who}-${skill}`,skill,score,material_id:`material-${who}`,created_at:"2026-01-01T00:00:00Z",cefr_level_at_session:"B1"});
const titles=(who="A")=>[{id:`material-${who}`,title:`PRIVATE_TITLE_${who}`}];
function absentA(){expect(host.textContent).not.toContain("97%");expect(host.textContent).not.toContain("PRIVATE_TITLE_A");}
async function loadedA(){await mount();await resolve(0,[row()]);await resolve(1,titles());expect(host.textContent).toContain("97%");}

for(const skill of ["reading","listening","speaking","writing"])it(`${skill}: normal owner history, filters and navigation remain intact`,async()=>{
 await mount();expect(db.requests[0].filters).toEqual([["eq","student_id","A"],["not","score","is",null],["order","created_at",{ascending:false}]]);
 await resolve(0,[row("A",skill,0)]);expect(db.requests[1].filters).toEqual([["in","id",["material-A"]]]);
 await resolve(1,titles());expect(host.textContent).toContain("0%");expect(host.textContent).toContain("PRIVATE_TITLE_A");
 await act(async()=>(host.querySelector("tbody tr") as HTMLElement).click());expect(host.textContent).toContain("Detail destination");
});
it("shared skill filters still select their own rows",async()=>{
 await mount();await resolve(0,["reading","listening","speaking","writing"].map((s,i)=>row("A",s,60+i)));await resolve(1,titles());
 expect(host.querySelectorAll("tbody tr")).toHaveLength(4);
 const writing=[...host.querySelectorAll("button")].find(b=>b.textContent==="Writing")!;
 await act(async()=>writing.click());expect(host.querySelectorAll("tbody tr")).toHaveLength(1);expect(host.textContent).toContain("63%");expect(host.textContent).not.toContain("60%");
});
it("original H1 reproduction: B empty wins before delayed A rows",async()=>{
 await mount();await identity("B");expect(db.requests).toHaveLength(2);await resolve(1,[]);await resolve(0,[row()]);
 // Resolve any improper old-user title query too, so the pre-fix fixture proves
 // actual stale display rather than merely stopping at the extra-query boundary.
 if(db.requests.length===3)await resolve(2,titles());
 absentA();expect(host.textContent).toContain("No completed practice sessions yet.");expect(db.requests).toHaveLength(2);
});
it("logout pending ignores rows, starts no title request, and cannot change loading",async()=>{
 await mount();await identity(null);expect(host.textContent).not.toContain("Loading history");await resolve(0,[row()]);
 absentA();expect(db.requests).toHaveLength(1);expect(host.textContent).not.toContain("Loading history");
});
it("loaded A rows disappear in layout phase on logout before passive effects",async()=>{
 await loadedA();await identity(null);const layout=snapshots.findLast(s=>s.id===null)!;
 expect(layout.text).not.toContain("97%");expect(layout.text).not.toContain("PRIVATE_TITLE_A");absentA();
});
it("loaded A rows disappear before B's effect and new request completes",async()=>{
 await loadedA();await identity("B");const layout=snapshots.findLast(s=>s.id==="B")!;
 expect(layout.text).not.toContain("97%");expect(layout.text).not.toContain("PRIVATE_TITLE_A");absentA();expect(host.textContent).toContain("Loading history");
 await resolve(2,[]);expect(host.textContent).toContain("No completed practice sessions yet.");
});
it("B rows and titles cannot be replaced by A's later result",async()=>{
 await mount();await identity("B");await resolve(1,[row("B","speaking",71)]);await resolve(2,titles("B"));await resolve(0,[row()]);
 absentA();expect(host.textContent).toContain("71%");expect(host.textContent).toContain("PRIVATE_TITLE_B");expect(db.requests).toHaveLength(3);
});
it("delayed A material title cannot replace completed B",async()=>{
 await mount();await resolve(0,[row()]);await identity("B");await resolve(2,[row("B","writing",71)]);await resolve(3,titles("B"));
 await resolve(1,titles());absentA();expect(host.textContent).toContain("PRIVATE_TITLE_B");expect(host.textContent).toContain("71%");
});
it("A material completion cannot finish loading for still-pending B",async()=>{
 await mount();await resolve(0,[row()]);await identity("B");await resolve(1,titles());
 absentA();expect(host.textContent).toContain("Loading history");expect(host.textContent).not.toContain("No completed practice");
 await resolve(2,[]);expect(host.textContent).toContain("No completed practice");
});
for(const mode of ["resolved","rejected"])it(`late A ${mode} row error cannot overwrite successful B`,async()=>{
 await mount();await identity("B");await resolve(1,[]);
 if(mode==="resolved")await resolve(0,null,{message:"synthetic failure"});else await reject(0);
 expect(host.textContent).not.toContain("Could not load");expect(host.textContent).toContain("No completed practice");
});
it("late A title rejection cannot finish loading or publish an error for B",async()=>{
 await mount();await resolve(0,[row()]);await identity("B");await reject(1);
 expect(host.textContent).toContain("Loading history");expect(host.textContent).not.toContain("Could not load");await resolve(2,[]);absentA();
});
it("stale completion cannot hide B's current error",async()=>{
 await mount();await identity("B");await resolve(1,null,{message:"synthetic error"});await resolve(0,[]);
 expect(host.textContent).toContain("Could not load practice history");expect(host.textContent).not.toContain("No completed practice");
});
it("rapid A-B-A uses the latest A request rather than identity equality alone",async()=>{
 await mount();await identity("B");await identity("A");await resolve(2,[row("A","writing",72)]);await resolve(3,[{id:"material-A",title:"LATEST_A_TITLE"}]);
 await resolve(0,[row()]);await resolve(1,[row("B","reading",71)]);
 expect(host.textContent).toContain("72%");expect(host.textContent).toContain("LATEST_A_TITLE");expect(host.textContent).not.toContain("97%");expect(host.textContent).not.toContain("71%");expect(db.requests).toHaveLength(4);
});
it("unmount/remount isolates pending requests even for the same user",async()=>{
 await mount();await act(async()=>root.unmount());router.dispose();root=createRoot(host);await mount();
 await resolve(1,[]);await resolve(0,[row()]);absentA();expect(host.textContent).toContain("No completed practice");expect(db.requests).toHaveLength(2);
});
it("current row request rejection gives a controlled error with no stuck loading",async()=>{
 await mount();await reject(0);expect(host.textContent).toContain("Could not load practice history");expect(host.textContent).not.toContain("Loading history");
});
it("old identity's error is hidden in layout phase before the new effect",async()=>{
 await mount();await reject(0);expect(host.textContent).toContain("Could not load practice history");
 await identity("B");expect(snapshots.findLast(s=>s.id==="B")!.text).not.toContain("Could not load practice history");
 expect(host.textContent).toContain("Loading history");await resolve(1,[]);
});
it("stale empty rows cannot finish loading for B",async()=>{
 await mount();await identity("B");await resolve(0,[]);expect(host.textContent).toContain("Loading history");
 expect(host.textContent).not.toContain("No completed practice");await resolve(1,[]);
});
it("resolved material lookup failure retains the existing title fallback",async()=>{
 await mount();await resolve(0,[row()]);await resolve(1,null,{message:"synthetic title failure"});expect(host.textContent).toContain("97%");expect(host.textContent).toContain("Practice Session");
});
it("current title promise rejection gives a controlled error",async()=>{
 await mount();await resolve(0,[row()]);await reject(1);expect(host.textContent).toContain("Could not load practice history");expect(host.textContent).not.toContain("Loading history");
});
