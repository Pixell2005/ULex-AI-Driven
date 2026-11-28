import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
const db=vi.hoisted(()=>({ profiles:[] as any[],members:[] as any[],capacity:20,failed:"",ranges:[] as number[],enroll:vi.fn(),rpc:vi.fn(),classStatus:"Active" as string | null }));
vi.mock("../src/lib/backend",()=>({changeStudentEnrollment:db.enroll}));
vi.mock("../src/lib/supabase",()=>({supabase:{rpc:db.rpc,from:(table:string)=>{
  let filters:Record<string,unknown>={};
  const rows=()=>{
    const all=table==="classes" ? (db.classStatus ? [{id:"c1",name:"Class One",description:null,teacher_id:"t",status:db.classStatus,capacity:db.capacity,class_students:[{count:db.members.filter(x=>x.class_id==="c1").length}]}] : []) : table==="profiles" ? db.profiles : db.members;
    return all.filter(row=>Object.entries(filters).every(([key,value])=>row[key]===value));
  };
  const result=(start=0,end=100000)=>({data:rows().slice(start,end+1),error:db.failed===table?{message:"PRIVATE_DATABASE_ERROR"}:null});
  const query:any={select:()=>query,eq:(key:string,value:unknown)=>{filters[key]=value;return query;},order:()=>query,
    range:async(start:number,end:number)=>{db.ranges.push(start);return result(start,end);},then:(resolve:any)=>Promise.resolve(result()).then(resolve)};
  return query;
}}}));
import Classes from "../src/pages/admin/Classes";
import { loadClassMembers } from "../src/lib/admin-class-members";
let host:HTMLDivElement,root:Root;
const profile=(id:string,status="Active",role="student")=>({id,name:"Person "+id,email:id+"@fixture.invalid",role,status});
beforeEach(()=>{
  Object.assign(globalThis,{IS_REACT_ACT_ENVIRONMENT:true});
  db.profiles=[profile("s1"),profile("s2"),profile("inactive","Needs Attention"),profile("t","Active","teacher")];
  db.members=[{student_id:"s1",class_id:"c1"}];db.capacity=20;db.failed="";db.ranges=[];
  db.classStatus = "Active";
  db.rpc.mockReset().mockImplementation(async (_name, args) => {
    if (args.p_action === "delete") db.classStatus = null;
    else db.classStatus = args.p_action === "archive" ? "Archived" : "Active";
    return { data: args.p_class_id, error: null };
  });
  db.enroll.mockReset().mockImplementation(async(studentId,classId)=>{
    db.members.push({student_id:studentId,class_id:classId});return {success:true};
  });
  vi.stubGlobal("fetch",vi.fn(()=>{throw new Error("EXTERNAL_NETWORK_FORBIDDEN");}));
  host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.unstubAllGlobals();});
async function click(text:string){
 const button=[...host.querySelectorAll("button")].find(b=>b.textContent?.includes(text)||b.getAttribute("aria-label")===text);
 if(!button)throw new Error("Missing "+text);
 await act(async()=>button.click());
}
async function start(){await act(async()=>root.render(<Classes/>));await click("Class One");}
async function confirmClassAction(label: string) {
  const dialog = host.querySelector('[role="dialog"]')!;
  const confirm = [...dialog.querySelectorAll("button")].find((button) => button.textContent === label)!;
  await act(async () => confirm.click());
}

it("admin can archive and restore an enrolled class, preserving the students", async () => {
  await start();
  expect(host.textContent).not.toContain("Delete Empty Class");
  await click("Archive Class");
  await confirmClassAction("Archive Class");
  expect(db.rpc).toHaveBeenCalledWith("manage_class_lifecycle", { p_class_id: "c1", p_action: "archive" });
  expect(host.textContent).toContain("Class archived.");
  await click("Active Classes");
  expect(host.textContent).not.toContain("Class One");
  await click("Archived Classes");
  await click("Class One");
  expect(host.textContent).toContain("Person s1");
  expect([...host.querySelectorAll("button")].find((button) => button.textContent?.includes("Add Student"))!.disabled).toBe(true);
  await click("Restore Class");
  await confirmClassAction("Restore Class");
  expect(db.rpc).toHaveBeenCalledWith("manage_class_lifecycle", { p_class_id: "c1", p_action: "restore" });
  expect(host.textContent).toContain("Class restored.");
  expect(host.textContent).toContain("Class One");
});

it("admin can delete a confirmed empty class", async () => {
  db.members = [];
  await start();
  await click("Delete Empty Class");
  expect(db.rpc).not.toHaveBeenCalled();
  await confirmClassAction("Delete Empty Class");
  expect(db.rpc).toHaveBeenCalledWith("manage_class_lifecycle", { p_class_id: "c1", p_action: "delete" });
  expect(host.textContent).toContain("Empty class deleted.");
  expect(host.textContent).not.toContain("Class One");
});

it("when a class without students has related records, deletion suggests archiving", async () => {
  db.members = [];
  db.rpc.mockResolvedValueOnce({ data: null, error: { code: "23503", message: "PRIVATE" } });
  await start();
  await click("Delete Empty Class");
  await confirmClassAction("Delete Empty Class");
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("Archive it instead.");
  expect(host.textContent).not.toContain("PRIVATE");
  expect(host.textContent).toContain("Class One");
});

it("actual enrolled Student details include name email status and matching count",async()=>{
 await start();expect(host.textContent).toContain("Person s1");expect(host.textContent).toContain("s1@fixture.invalid");
 expect(host.querySelectorAll("li")).toHaveLength(1);expect(host.textContent).toContain("1 / 20");
 expect([...host.querySelectorAll("button")].find(b=>b.textContent?.includes("Add Student"))!.disabled).toBe(false);
});
it("Add Student selects existing active accounts and excludes duplicates inactive and Teacher",async()=>{
 await start();await click("Add Student");const dialog=host.querySelector('[role="dialog"]')!;
 expect(dialog.textContent).toContain("Person s2");expect(dialog.textContent).not.toContain("Person s1");
 expect(dialog.textContent).not.toContain("Person inactive");expect(dialog.textContent).not.toContain("Person t");
});
it("successful enrollment immediately reloads actual membership and card count",async()=>{
 await start();await click("Add Student");await click("Person s2");await click("Add to Class");
 expect(db.enroll).toHaveBeenCalledExactlyOnceWith("s2","c1");
 expect(host.querySelectorAll("li")).toHaveLength(2);expect(host.textContent).toContain("Student added to this class.");
 expect(host.textContent).toContain("2 / 20");await click("Back to classes");expect(host.textContent).toContain("2 / 20");
});
it("empty class has a true empty state and allows eligible Student enrollment",async()=>{
 db.members=[];await start();expect(host.textContent).toContain("No students enrolled yet.");
 await click("Add Student");expect(host.querySelector('[role="dialog"]')?.textContent).toContain("Person s1");
});
it("full class disables Add Student without a write",async()=>{
 db.capacity=1;await start();expect(host.textContent).toContain("Class is full.");
 expect([...host.querySelectorAll("button")].find(b=>b.textContent?.includes("Add Student"))!.disabled).toBe(true);
 expect(db.enroll).not.toHaveBeenCalled();
});
it("database/RLS membership failure is an error not a fake empty class",async()=>{
 db.failed="class_students";await start();expect(host.querySelector('[role="alert"]')?.textContent).toContain("Could not load enrolled Students");
 expect(host.textContent).not.toContain("No students enrolled yet.");expect(host.textContent).not.toContain("PRIVATE_DATABASE_ERROR");
});
it("membership failure supports retry and recovers real Students",async()=>{
 db.failed="class_students";await start();db.failed="";await click("Retry");expect(host.querySelectorAll("li")).toHaveLength(1);
});
it("duplicate/capacity conflict never shows success and reconciles memberships",async()=>{
 db.enroll.mockRejectedValue(new Error("PRIVATE_DB_CONFLICT"));
 await start();await click("Add Student");await click("Person s2");await click("Add to Class");
 expect(host.querySelector('[role="alert"]')?.textContent).toContain("Enrollment was not confirmed");
 expect(host.textContent).not.toContain("PRIVATE_DB_CONFLICT");expect(host.textContent).not.toContain("Student added");
 expect(host.querySelectorAll("li")).toHaveLength(1);
});
it("double submit is disabled while the enrollment request is pending",async()=>{
 let resolve:(value:unknown)=>void=()=>{};db.enroll.mockImplementation(()=>new Promise(r=>{resolve=r;}));
 await start();await click("Add Student");await click("Person s2");await click("Add to Class");
 expect([...host.querySelectorAll("button")].find(b=>b.textContent==="Adding…")!.disabled).toBe(true);
 expect(db.enroll).toHaveBeenCalledTimes(1);await act(async()=>resolve({success:true}));
});
it("inactive enrolled Student stays visible and counts toward capacity",async()=>{
 db.members=[{student_id:"inactive",class_id:"c1"}];await start();expect(host.textContent).toContain("Needs Attention");
 expect(host.querySelectorAll("li")).toHaveLength(1);expect(host.textContent).toContain("1 / 20");
});
it("missing enrolled profile is not silently hidden",async()=>{
 db.members=[{student_id:"missing",class_id:"c1"}];await start();expect(host.querySelector('[role="alert"]')).not.toBeNull();
 expect(host.textContent).not.toContain("No students enrolled yet.");
});
it("pagination retains all 501 enrolled Students beyond first Supabase page",async()=>{
 db.profiles=Array.from({length:501},(_,i)=>profile("s"+i));
 db.members=db.profiles.map(p=>({student_id:p.id,class_id:"c1"}));
 const loaded=await loadClassMembers("c1");expect(loaded.enrolled).toHaveLength(501);
 expect(loaded.available).toHaveLength(0);expect(db.ranges).toContain(500);
});
it("cancel and no-eligible state never write enrollment",async()=>{
 db.profiles=[profile("s1"),profile("t","Active","teacher")];await start();await click("Add Student");
 expect(host.textContent).toContain("No eligible Students found");await click("Cancel");expect(db.enroll).not.toHaveBeenCalled();
});

it("Remove from Class names the Student and requires confirmation; cancel does not write",async()=>{
 await start();await click("Remove Person s1 from class");
 expect(host.querySelector('[role="dialog"]')?.textContent).toContain("Remove Person s1 from Class One?");
 expect(host.textContent).toContain("History will remain");expect(db.enroll).not.toHaveBeenCalled();
 await click("Cancel");expect(host.querySelector('[role="dialog"]')).toBeNull();expect(db.enroll).not.toHaveBeenCalled();
});
it("confirmed removal deletes only selected membership and refreshes list/detail/card count",async()=>{
 db.members.push({student_id:"s1",class_id:"other"});
 db.enroll.mockImplementation(async(id,classId,remove)=>{
   expect(remove).toBe(true);db.members=db.members.filter(m=>m.student_id!==id||m.class_id!==classId);return {success:true};
 });
 await start();await click("Remove Person s1 from class");await click("Confirm Removal");
 expect(db.enroll).toHaveBeenCalledExactlyOnceWith("s1","c1",true);
 expect(host.textContent).toContain("Student removed from this class");expect(host.textContent).toContain("No students enrolled yet.");
 expect(host.textContent).toContain("0 / 20");expect(db.members).toEqual([{student_id:"s1",class_id:"other"}]);
 await click("Back to classes");expect(host.textContent).toContain("0 / 20");
});
it("failed removal preserves membership and never reports success",async()=>{
 db.enroll.mockRejectedValue(new Error("PRIVATE_ERROR"));
 await start();await click("Remove Person s1 from class");await click("Confirm Removal");
 expect(host.querySelector('[role="alert"]')?.textContent).toContain("Removal was not confirmed");
 expect(host.textContent).not.toContain("Student removed");expect(host.textContent).not.toContain("PRIVATE_ERROR");
 expect(host.querySelectorAll("li")).toHaveLength(1);
});
it("pending removal prevents duplicate submit and cancellation",async()=>{
 let resolve:(v:unknown)=>void=()=>{};db.enroll.mockImplementation(()=>new Promise(r=>{resolve=r;}));
 await start();await click("Remove Person s1 from class");await click("Confirm Removal");
 const dialog=host.querySelector('[role="dialog"]')!;
 expect([...dialog.querySelectorAll("button")].every(b=>b.disabled)).toBe(true);
 expect(db.enroll).toHaveBeenCalledTimes(1);await act(async()=>resolve({success:true}));
});
it("inactive enrolled account can be removed without deactivating or deleting the account",async()=>{
 db.members=[{student_id:"inactive",class_id:"c1"}];await start();await click("Remove Person inactive from class");await click("Confirm Removal");
 expect(db.enroll).toHaveBeenCalledExactlyOnceWith("inactive","c1",true);
 expect(db.profiles.find(p=>p.id==="inactive")?.status).toBe("Needs Attention");
});
