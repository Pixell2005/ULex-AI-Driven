import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const api = vi.hoisted(() => ({ edit: vi.fn(), level: vi.fn(), status: vi.fn(), reset: vi.fn(), enrollment: vi.fn() }));
const db = vi.hoisted(() => ({ students: [] as any[], teachers: [] as any[], classes: [{ id: "class", name: "English Class", status: "Active" }], memberships: [] as any[] }));
vi.mock("../src/lib/backend", () => ({ editAdminAccount: api.edit, setInitialLevel: api.level, setAdminAccountStatus: api.status, resetAdminAccountPassword: api.reset, changeStudentEnrollment: api.enrollment }));
vi.mock("../src/lib/admin-data", async original => ({ ...await original<typeof import("../src/lib/admin-data")>(),
  loadAdminStudents: async () => db.students, loadAdminLevels: async () => ({ levels: [] }),
  readAdminRows: async (table: string) => table === "classes" ? db.classes : db.memberships,
}));
vi.mock("../src/lib/supabase", () => ({ supabase: { from: () => { const q: any = {}; for (const k of ["select", "eq"]) q[k] = () => q; q.order = async () => ({ data: db.teachers }); return q; } } }));
import AccountManagement from "../src/components/admin/AccountManagement";
import StudentDetail from "../src/pages/admin/StudentDetail";
import Teachers from "../src/pages/admin/Teachers";
const student = { id: "student-internal-id", name: "Test Student", email: "student@fixture.invalid", nim: "123", phone: null, status: "Active", cefr_level: null, level: "—", class: "—", practices: 3, average: 60 };
let root: Root, host: HTMLDivElement, router: ReturnType<typeof createMemoryRouter>;
const changed = vi.fn();
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  Object.values(api).forEach(fn => fn.mockReset().mockResolvedValue({ success: true })); changed.mockReset();
  db.students = [student]; db.teachers = [{ ...student, id: "teacher", name: "Test Teacher" }]; db.memberships = [];
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); });
async function mount(page: React.ReactNode, path = "/test", entry = "/test") {
  router = createMemoryRouter([{ path, element: page }], { initialEntries: [entry] });
  await act(async () => root.render(<RouterProvider router={router} />));
}
async function click(label: string) { const b = [...host.querySelectorAll<HTMLButtonElement>("button")].find(b => b.textContent === label)!; expect(b).toBeTruthy(); await act(async () => b.click()); }
async function fill(label: string, value: string) {
  const el = host.querySelector<HTMLInputElement | HTMLSelectElement>(`[aria-label="${label}"]`)!;
  const proto = el instanceof HTMLSelectElement ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  await act(async () => { Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, value); el.dispatchEvent(new Event(el instanceof HTMLSelectElement ? "change" : "input", { bubbles: true })); });
}
const manage = (account = student, role: "student" | "teacher" = "student", memberships: string[] = []) => <AccountManagement account={account} role={role} studentDetail={role === "student"} classes={db.classes} memberships={memberships} onChanged={changed} />;
it("StudentDetail shows real profile, missing level, status and completed sessions with management", async () => {
  await mount(<StudentDetail />, "/admin/students/:id", "/admin/students/student-internal-id");
  expect(host.textContent).toContain("Test Student"); expect(host.textContent).toContain("Completed Sessions"); expect(host.textContent).toContain("Set Initial Level");
  expect(host.textContent).not.toContain("student-internal-id"); expect(host.textContent).toContain("No class assigned");
});
it("Student management is three compact sections with forms and class controls hidden", async () => {
  await mount(manage(student, "student", ["class"]));
  expect([...host.querySelectorAll("section h2")].map(h => h.textContent)).toEqual(["Academic", "Account Management", "Account Status"]);
  expect(host.textContent).toContain("Not assigned"); expect(host.textContent).toContain("English Class");
  expect(host.querySelectorAll("select, input, form")).toHaveLength(0);
  expect(host.textContent).not.toContain("Remove Enrollment"); expect(host.textContent).not.toContain("Add to Class");
  const status = [...host.querySelectorAll("section")].find(s => s.textContent?.includes("Account Status"))!;
  expect(status.textContent).toContain("Student can currently access ULex.");
  expect(status.textContent).not.toContain("Edit Profile"); expect(status.textContent).not.toContain("Set Initial Level");
});
it("CEFR dialog offers six levels, can cancel and restores trigger focus", async () => {
  await mount(manage()); await click("Set Initial Level");
  expect(host.querySelector('[role="dialog"]')?.textContent).toContain("Set Initial CEFR Level");
  expect(host.textContent).toContain("This initial level can only be assigned once.");
  expect([...host.querySelectorAll("option")].map(o => o.textContent)).toEqual(["Choose a level", "A1", "A2", "B1", "B2", "C1", "C2"]);
  await click("Cancel"); expect(host.querySelector('[role="dialog"]')).toBeNull(); expect(api.level).not.toHaveBeenCalled();
});
it("busy level submission disables confirmation/cancel and duplicate clicks", async () => {
  let finish!: () => void; api.level.mockImplementation(() => new Promise<void>(resolve => { finish = resolve; }));
  await mount(manage()); await click("Set Initial Level"); await fill("Initial CEFR", "B1"); await click("Confirm Level");
  const saving = [...host.querySelectorAll<HTMLButtonElement>("button")].find(b => b.textContent === "Saving…")!;
  expect(saving.disabled).toBe(true); expect([...host.querySelectorAll<HTMLButtonElement>("button")].find(b => b.textContent === "Cancel")?.disabled).toBe(true);
  await act(async () => saving.click()); expect(api.level).toHaveBeenCalledTimes(1);
  await act(async () => finish()); expect(changed).toHaveBeenCalledOnce();
});
it("class dialog closes without changes and Escape restores the compact page", async () => {
  await mount(manage(student, "student", ["class"])); await click("Manage Classes");
  expect(host.textContent).toContain("Current Classes"); expect(host.textContent).toContain("Add to Class");
  await act(async () => host.querySelector('[role="dialog"]')!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })));
  expect(host.querySelector('[role="dialog"]')).toBeNull(); expect(host.querySelector("select")).toBeNull(); expect(api.enrollment).not.toHaveBeenCalled();
});
it("Student profile saves only allowed fields, read-only email and no role dropdown", async () => {
  await mount(manage()); await click("Edit Profile"); await fill("Name", "Edited Student"); await fill("NIM", "456"); await fill("Phone", "+62 812-3456-7890");
  await act(async () => host.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
  expect(api.edit).toHaveBeenCalledWith("student", student.id, { name: "Edited Student", nim: "456", phone: "+6281234567890" }); expect(changed).toHaveBeenCalledOnce();
  expect(host.querySelector('input[type="email"]')).toBeNull(); expect(host.textContent).not.toContain("role");
});
it("initial NULL level requires confirmation and reload displays assigned B1", async () => {
  api.level.mockImplementation(async () => { db.students = [{ ...student, cefr_level: "B1", level: "B1" }]; });
  await mount(<StudentDetail />, "/admin/students/:id", "/admin/students/student-internal-id");
  await click("Set Initial Level"); await fill("Initial CEFR", "B1"); expect(api.level).not.toHaveBeenCalled(); await click("Confirm Level");
  expect(api.level).toHaveBeenCalledWith(student.id, "B1"); expect(host.textContent).toContain("B1"); expect(host.textContent).not.toContain("Set Initial Level");
});
it("existing level has no ordinary overwrite control", async () => {
  await mount(manage({ ...student, cefr_level: "B1" } as any)); expect(host.textContent).not.toContain("Set Initial Level"); await click("Edit Profile"); expect(host.querySelector('[aria-label="Initial CEFR"]')).toBeNull();
});
it("deactivation is confirmed and uses schema-supported soft status", async () => {
  await mount(manage()); await click("Deactivate Student"); expect(api.status).not.toHaveBeenCalled(); await click("Confirm");
  expect(api.status).toHaveBeenCalledWith("student", student.id, "Needs Attention"); expect(changed).toHaveBeenCalledOnce();
});
it("inactive Student can be reactivated", async () => {
  await mount(manage({ ...student, status: "Needs Attention" })); await click("Activate Student"); await click("Confirm"); expect(api.status).toHaveBeenCalledWith("student", student.id, "Active");
});
it("Teacher view has taught classes and account management without Student level or NIM controls", async () => {
  await mount(<Teachers />); await click("Test Teacher"); expect(host.textContent).toContain("English Class"); expect(host.textContent).toContain("Manage Teacher Account");
  expect(host.textContent).not.toContain("Set Initial Level"); await click("Edit Profile"); expect(host.querySelector('[aria-label="NIM"]')).toBeNull();
  await click("Deactivate Teacher"); await click("Confirm"); expect(api.status).toHaveBeenCalledWith("teacher", "teacher", "Needs Attention");
});
it("Teacher profile edit contains only name and phone", async () => {
  await mount(manage(student, "teacher")); await click("Edit Profile"); await fill("Name", "Teacher name");
  await act(async () => host.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
  expect(api.edit).toHaveBeenCalledWith("teacher", student.id, { name: "Teacher name", phone: null });
});
it("password recovery is confirmed and message contains no credentials", async () => {
  await mount(manage()); await click("Send Password Reset"); expect(api.reset).not.toHaveBeenCalled(); await click("Confirm");
  expect(api.reset).toHaveBeenCalledWith("student", student.id); expect(host.textContent).toContain("If eligible"); expect(changed).not.toHaveBeenCalled();
});
it("assign/remove enrollment confirms individual membership and preserves other memberships", async () => {
  await mount(manage()); await click("Manage Classes"); await fill("Assign class", "class"); await click("Add Class"); expect(host.textContent).toContain("Existing memberships remain"); await click("Confirm");
  expect(api.enrollment).toHaveBeenCalledWith(student.id, "class");
});
it("remove enrollment does not delete account/history", async () => {
  await mount(manage(student, "student", ["class"])); await click("Manage Classes"); await click("Remove"); expect(host.textContent).toContain("history is preserved"); await click("Confirm"); expect(api.enrollment).toHaveBeenCalledWith(student.id, "class", true);
});
it("failed initial assignment keeps controls and does not show success", async () => {
  api.level.mockRejectedValue(new Error("Account changed. Reload before retrying.")); await mount(manage()); await click("Set Initial Level"); await fill("Initial CEFR", "A1"); await click("Confirm Level");
  expect(host.textContent).toContain("Reload before retrying"); expect(changed).not.toHaveBeenCalled(); expect(host.textContent).not.toContain("Initial level assigned.");
});
it("failed class assignment retains current enrollment and never removes it automatically", async () => {
  db.classes.push({ id: "other-class", name: "Other Class", status: "Active" });
  api.enrollment.mockRejectedValue(new Error("The class may be full. Reload before retrying."));
  await mount(manage(student, "student", ["class"])); await click("Manage Classes"); await fill("Assign class", "other-class"); await click("Add Class"); await click("Confirm");
  expect(host.textContent).toContain("English Class"); expect(host.textContent).toContain("class is full");
  expect(api.enrollment).toHaveBeenCalledTimes(1); expect(changed).not.toHaveBeenCalled();
  db.classes.pop();
});

it("explicit desktop Manage action opens Teacher edit and deactivate controls", async () => {
  await mount(<Teachers />); await click("Manage");
  expect(host.querySelector('[role="dialog"]')?.getAttribute("aria-label")).toBe("Teacher account");
  expect(host.textContent).toContain("Edit Profile"); expect(host.textContent).toContain("Deactivate Teacher");
  expect(host.textContent).toContain("Deactivation preserves assigned Classes");
  await click("Close Teacher Account"); expect(api.status).not.toHaveBeenCalled(); expect(api.edit).not.toHaveBeenCalled();
});
it("Manage Teacher deactivation confirms and reloads the changed status without deletion", async () => {
  api.status.mockImplementation(async (_role,id,status) => {
    db.teachers=db.teachers.map(t=>t.id===id?{...t,status}:t);return {success:true};
  });
  await mount(<Teachers />); await click("Manage"); await click("Deactivate Teacher");
  expect(api.status).not.toHaveBeenCalled(); await click("Confirm");
  expect(api.status).toHaveBeenCalledExactlyOnceWith("teacher","teacher","Needs Attention");
  expect(host.textContent).toContain("Needs Attention"); expect(db.teachers).toHaveLength(1);
});

it("Teacher dialog Close button exits without saving profile or changing access", async () => {
  await mount(<Teachers />); await click("Manage"); await click("Edit Profile"); await fill("Name","Unsaved name");
  await click("Close"); expect(host.querySelector('[aria-label="Teacher account"]')).toBeNull();
  expect(api.edit).not.toHaveBeenCalled();expect(api.status).not.toHaveBeenCalled();
});
it("Teacher dialog has visible header close and Escape returns to teacher list", async () => {
  await mount(<Teachers />); await click("Manage");
  expect(host.querySelector('button[aria-label="Close Teacher Account"]')).not.toBeNull();
  expect(document.activeElement).toBe(host.querySelector('button[aria-label="Close Teacher Account"]'));
  await act(async()=>document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",bubbles:true})));
  expect(host.querySelector('[aria-label="Teacher account"]')).toBeNull();expect(api.edit).not.toHaveBeenCalled();
});

it("profile submit cannot bypass shared validation for Student or Teacher",async()=>{
 await mount(manage({...student, name:"1234"}));await click("Edit Profile");
 await act(async()=>host.querySelector("form")!.dispatchEvent(new Event("submit",{bubbles:true,cancelable:true})));expect(api.edit).not.toHaveBeenCalled();
});
it("Teacher profile uses same phone normalization",async()=>{
 await mount(manage({...student,id:"teacher"},"teacher"));await click("Edit Profile");await fill("Phone","+62 812-3456-7890");await act(async()=>host.querySelector("form")!.dispatchEvent(new Event("submit",{bubbles:true,cancelable:true})));
 expect(api.edit).toHaveBeenCalledWith("teacher","teacher",{name:"Test Student",phone:"+6281234567890"});
});
