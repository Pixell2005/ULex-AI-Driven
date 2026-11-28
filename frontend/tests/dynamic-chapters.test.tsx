import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
const mocks = vi.hoisted(() => ({ rpc: vi.fn(), from: vi.fn(), upload: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: { rpc: mocks.rpc, from: mocks.from } }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "student", role: "student" } }) }));
vi.mock("../src/lib/backend", () => ({ getMaterialDownloadUrl: vi.fn(), deleteMaterial: vi.fn(), uploadMaterial: mocks.upload }));
import { listChapters, createChapter, deleteChapter, combineChapters, type ClassChapter } from "../src/lib/chapters";
import ChooseChapter from "../src/pages/student/ChooseChapter";
import ChooseMaterial from "../src/pages/student/ChooseMaterial";
import MaterialDetail from "../src/pages/student/MaterialDetail";
import Materials from "../src/pages/teacher/Materials";
import AddMaterial from "../src/pages/teacher/AddMaterial";
let root: Root, host: HTMLDivElement, router: ReturnType<typeof createMemoryRouter> | undefined;
type ChapterFixture = ClassChapter & { archived_at: string | null };
const chapter = (n: number, classId="class"): ChapterFixture => ({ id:`chapter-${n}`, class_id:classId,number:String(n),title:`Stored title ${n}`,description:null,sort_order:n,material_count:0,archived_at:null });
let chapters: ChapterFixture[], materials: Record<string, unknown>[], dbError: boolean;
let enrollments: { class_id: string; status: string }[];
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  chapters=[]; materials=[];dbError=false;
  enrollments = [{ class_id: "class", status: "Active" }];
  mocks.rpc.mockReset();mocks.from.mockReset();mocks.upload.mockReset();
  mocks.rpc.mockImplementation(async (name, args) => {
    if (name === "create_class_chapter") return {data:"new-chapter",error:null};
    if (name === "set_material_archived") {
      const material = materials.find((record) => record.id === args.p_material_id);
      if (material) material.archived_at = args.p_archived ? "2026-11-28" : null;
      return { data: material?.id, error: null };
    }
    if (name === "set_class_chapter_archived") {
      const record = chapters.find(c => c.id === args.p_chapter_id && c.class_id === args.p_class_id);
      if (record) record.archived_at = args.p_archived ? "2026-11-28" : null;
      return { data: record?.id, error: null };
    }
    return { data:chapters.filter(c => (!args.p_class_id || c.class_id===args.p_class_id) &&
      (name !== "list_class_chapters" || c.archived_at === null)),error:null };
  });
  mocks.from.mockImplementation((table: string) => {
    const filters: Record<string,unknown> = {};
    const rows = () => table === "classes" ? [{id:"class",name:"Class Test",description:null,capacity:20}] :
      table === "class_students" ? enrollments.filter((row) => !filters["classes.status"] || filters["classes.status"] === row.status) :
      materials.filter(m => Object.entries(filters).every(([k,v]) => {
        if (k === "class_chapters.archived_at") {
          return (chapters.find(c => c.id === m.chapter_id && c.class_id === m.class_id)?.archived_at ?? null) === v;
        }
        return Array.isArray(v) ? v.includes(m[k]) : (m[k] ?? null)===v;
      }));
    const result = (single=false) => ({ data: single ? rows()[0] ?? null : rows(), error: dbError ? {message:"PRIVATE_DB_ERROR"} : null });
    const filter = (key: string, value: unknown) => { filters[key]=value; return query; };
    const query: any = { select:()=>query,eq:filter,in:filter,is:filter,order:()=>query,maybeSingle:async()=>result(true),then:(resolve:any)=>Promise.resolve(result()).then(resolve) };
    return query;
  });
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("REAL_NETWORK_FORBIDDEN"); }));
  host=document.createElement("div");document.body.append(host);root=createRoot(host);
});
afterEach(async()=>{await act(async()=>root.unmount());router?.dispose();router=undefined;host.remove();vi.unstubAllGlobals();});
async function start(element: React.ReactNode, path="/student/practice", pattern="/student/practice") {
  router=createMemoryRouter([{path:pattern,element},{path:"*",element:<p>Navigation target</p>}],{initialEntries:[path]});
  await act(async()=>root.render(<RouterProvider router={router!}/>));
}
async function click(text:string) {
  const button=[...host.querySelectorAll("button")].find(b=>b.textContent?.includes(text));
  if(!button)throw new Error(`Missing ${text}`);
  await act(async()=>button.click());
}
it("new Class has zero chapters, no six placeholders or create control for Student",async()=>{
  await start(<ChooseChapter/>);
  expect(host.textContent).toContain("No chapters available yet. Your teacher has not added any chapters.");
  expect(host.textContent).not.toContain("Add Chapter");expect(mocks.from).not.toHaveBeenCalled();
});
it("Student lists more than six persisted chapters and keeps existing navigation",async()=>{
  chapters=Array.from({length:8},(_,i)=>chapter(i+1));await start(<ChooseChapter/>);
  expect(host.textContent).toContain("Stored title 8");await click("Stored title 8");
  expect(router!.state.location.pathname).toBe("/student/practice/chapter-8");
});
it("RLS/RPC failure displays error rather than an empty Class or private details",async()=>{
  mocks.rpc.mockResolvedValue({data:null,error:{message:"PRIVATE_DB_ERROR"}});await start(<ChooseChapter/>);
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("Could not load chapters");
  expect(host.textContent).not.toContain("PRIVATE_DB_ERROR");expect(host.textContent).not.toContain("No chapters available");
});
it("shared legacy chapter identity is retained without duplicate cards or lost counts",()=>{
  const rows=combineChapters([{...chapter(1),material_count:2},{...chapter(1,"second"),material_count:1}]);
  expect(rows).toHaveLength(1);expect(rows[0].id).toBe("chapter-1");expect(rows[0].material_count).toBe(3);
});
it("Teacher RPC passes only selected Class and trimmed title",async()=>{
  expect(await createChapter("class","  Introduction  ")).toBe("new-chapter");
  expect(mocks.rpc).toHaveBeenCalledWith("create_class_chapter",{p_class_id:"class",p_title:"Introduction"});
  await listChapters("class");expect(mocks.rpc).toHaveBeenLastCalledWith("list_class_chapters",{p_class_id:"class"});
});
it("invalid title sends no create request and failed create never returns fake success",async()=>{
  await expect(createChapter("class"," ")).rejects.toThrow("title");expect(mocks.rpc).not.toHaveBeenCalled();
  mocks.rpc.mockResolvedValue({data:null,error:{message:"PRIVATE"}});
  await expect(createChapter("class","Title")).rejects.toThrow("Could not add chapter");
});
it("Teacher empty Class exposes Add Chapter with honest empty state",async()=>{
  await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  expect(host.textContent).toContain("No chapters yet. Add your first chapter.");
  expect(host.querySelector('input[aria-label="Chapter title"]')).not.toBeNull();
  expect([...host.querySelectorAll("button")].some(b=>b.textContent==="Add Chapter")).toBe(true);
});
it("Teacher creates first and second chapter and refreshes persisted results",async()=>{
  await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  mocks.rpc.mockImplementation(async(name,args)=>{
    if(name==="create_class_chapter") { const row=chapter(chapters.length+1);row.title=args.p_title;chapters.push(row);return {data:row.id,error:null}; }
    return {data:chapters,error:null};
  });
  for(const title of ["First lesson","Second lesson"]) {
    const input=host.querySelector('input[aria-label="Chapter title"]') as HTMLInputElement;
    await act(async()=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value")!.set!.call(input,title);input.dispatchEvent(new Event("input",{bubbles:true}));});
    await click("Add Chapter");expect(host.textContent).toContain(title);
  }
  expect(chapters).toHaveLength(2);
});
it("empty chapter has clear material empty state",async()=>{
  chapters=[chapter(1)];await start(<ChooseMaterial/>,"/student/practice/chapter-1","/student/practice/:chapterId");
  expect(host.textContent).toContain("No materials available in this chapter.");
});
it("multiple materials remain accessible; other-Class material excluded",async()=>{
  chapters=[chapter(1)];materials=[{id:"old-material",chapter_id:"chapter-1",class_id:"class",title:"Material Test",file_size_bytes:123,created_at:"2026-10-01"},{id:"second",chapter_id:"chapter-1",class_id:"class",title:"Another PDF",created_at:"2026-10-01"},{id:"secret",chapter_id:"chapter-1",class_id:"other",title:"Other class secret"}];
  await start(<ChooseMaterial/>,"/student/practice/chapter-1","/student/practice/:chapterId");
  expect(host.textContent).toContain("Material Test");expect(host.textContent).toContain("Another PDF");expect(host.textContent).not.toContain("Other class secret");
  await click("Material Test");expect(router!.state.location.pathname).toBe("/student/practice/chapter-1/old-material");
});
it("material query error is not presented as empty data",async()=>{
  chapters=[chapter(1)];dbError=true;await start(<ChooseMaterial/>,"/student/practice/chapter-1","/student/practice/:chapterId");
  expect(host.querySelector('[role="alert"]')).not.toBeNull();expect(host.textContent).not.toContain("No materials available");
});
it("unauthorized chapter does not load any materials",async()=>{
  await start(<ChooseMaterial/>,"/student/practice/foreign","/student/practice/:chapterId");
  expect(host.textContent).toContain("Chapter not found");expect(mocks.from).not.toHaveBeenCalled();
});
it("existing Daily Testing detail still sends chosen skill and old IDs to Generate page without Generation",async()=>{
  chapters=[chapter(2)];materials=[{id:"daily",chapter_id:"chapter-2",class_id:"class",title:"Daily Testing",file_name:"daily.pdf",created_at:"2026-10-01"}];
  await start(<MaterialDetail/>,"/student/practice/chapter-2/daily","/student/practice/:chapterId/:materialId");
  expect(host.textContent).toContain("Daily Testing");await click("Reading");await click("Generate Reading Practice");
  expect(router!.state.location.pathname).toBe("/student/practice/chapter-2/daily/generate");
  expect(router!.state.location.state).toMatchObject({skill:"reading",materialTitle:"Daily Testing"});expect(fetch).not.toHaveBeenCalled();
});
it("Add Material lists chapters of the selected Class instead of the global catalog",async()=>{
  chapters=[chapter(1),chapter(2,"other")];await start(<AddMaterial/>,"/teacher/materials/add","/teacher/materials/add");
  await click("Class Test");await click("Continue");
  expect(host.textContent).toContain("Stored title 1");expect(host.textContent).not.toContain("Stored title 2");
});

it("Teacher failed chapter creation is displayed without fake success or list mutation",async()=>{
  await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  mocks.rpc.mockResolvedValue({data:null,error:{message:"PRIVATE_ERROR"}});
  const input=host.querySelector('input[aria-label="Chapter title"]') as HTMLInputElement;
  await act(async()=>{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,"value")!.set!.call(input,"Failed lesson");input.dispatchEvent(new Event("input",{bubbles:true}));});
  await click("Add Chapter");expect(host.textContent).toContain("Could not add chapter");
  expect(host.textContent).not.toContain("Chapter added.");expect(host.textContent).not.toContain("PRIVATE_ERROR");
});
it("late chapter response cannot replace the current material route",async()=>{
  let resolve: (value: unknown)=>void = ()=>{};
  mocks.rpc.mockImplementationOnce(()=>new Promise(r=>{resolve=r;}));
  await start(<ChooseMaterial/>,"/student/practice/old","/student/practice/:chapterId");
  chapters=[chapter(2)];await act(async()=>router!.navigate("/student/practice/chapter-2"));
  expect(host.textContent).toContain("Stored title 2");
  await act(async()=>resolve({data:[{...chapter(1),id:"old"}],error:null}));
  expect(host.textContent).toContain("Stored title 2");expect(host.textContent).not.toContain("Stored title 1");
});
it("Teacher class list errors are visible instead of claiming no assigned classes",async()=>{
  dbError=true;await start(<Materials/>,"/teacher/materials","/teacher/materials");
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("Could not load classes");
  expect(host.textContent).not.toContain("No classes assigned");
});
it("Add Material class query failure is visible before wizard selection",async()=>{
  dbError=true;await start(<AddMaterial/>,"/teacher/materials/add","/teacher/materials/add");
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("Could not load classes");
});

it("empty chapter delete asks confirmation; cancel sends no delete RPC",async()=>{
  chapters=[chapter(3)];await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  await act(async()=>host.querySelector<HTMLButtonElement>('button[aria-label="Delete chapter Stored title 3"]')!.click());
  expect(host.querySelector('[role="dialog"]')?.textContent).toContain("Delete empty chapter?");
  expect(mocks.rpc.mock.calls.some(c=>c[0]==="delete_class_chapter")).toBe(false);
  await click("Cancel");expect(host.querySelector('[role="dialog"]')).toBeNull();
});
it("confirmed empty chapter delete refreshes only after confirmed matching ID",async()=>{
  chapters=[chapter(3)];await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  mocks.rpc.mockImplementation(async(name,args)=>{
    if(name==="delete_class_chapter"){chapters=[];return {data:args.p_chapter_id,error:null};}
    return {data:chapters,error:null};
  });
  await act(async()=>host.querySelector<HTMLButtonElement>('button[aria-label="Delete chapter Stored title 3"]')!.click());
  await click("Delete empty chapter");
  expect(mocks.rpc).toHaveBeenCalledWith("delete_class_chapter",{p_class_id:"class",p_chapter_id:"chapter-3"});
  expect(host.textContent).toContain("Chapter removed from this class.");
  expect(host.textContent).toContain("No chapters yet.");
});
it("nonempty chapter delete is disabled, including pending material",async()=>{
  chapters=[chapter(1)];materials=[{id:"old",class_id:"class",chapter_id:"chapter-1",title:"Old PDF",deletion_state:"pending_delete",created_at:"2026-10-01"}];
  await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  expect(host.querySelector<HTMLButtonElement>('button[aria-label="Delete chapter Stored title 1"]')!.disabled).toBe(true);
});
it("missing deployed RPC gives honest error without removing chapter or showing success",async()=>{
  chapters=[chapter(3)];await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  mocks.rpc.mockResolvedValue({data:null,error:{code:"PGRST202",message:"PRIVATE"}});
  await act(async()=>host.querySelector<HTMLButtonElement>('button[aria-label="Delete chapter Stored title 3"]')!.click());
  await click("Delete empty chapter");
  expect(host.querySelector('[role="alert"]')?.textContent).toContain("not available yet");
  expect(host.textContent).not.toContain("Chapter removed from this class.");
  expect(host.textContent).not.toContain("PRIVATE");
});
it("delete helper rejects wrong confirmation ID and handles material race safely",async()=>{
  mocks.rpc.mockResolvedValue({data:"other-id",error:null});
  await expect(deleteChapter("class","chapter-3")).rejects.toThrow("Could not delete");
  mocks.rpc.mockResolvedValue({data:null,error:{code:"23503"}});
  await expect(deleteChapter("class","chapter-3")).rejects.toThrow("still contains materials");
});
it("material actions still open the existing confirmation without deleting",async()=>{
  chapters=[chapter(1)];materials=[{id:"old",class_id:"class",chapter_id:"chapter-1",title:"Old PDF",created_at:"2026-10-01"}];
  await start(<Materials/>,"/teacher/materials","/teacher/materials");await click("Class Test");
  await act(async()=>host.querySelector<HTMLButtonElement>('button[aria-label="Material actions for Old PDF"]')!.click());
  expect(host.querySelector('[role="menu"]')).not.toBeNull();
  const deletion = [...host.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')].find((item) => item.textContent?.trim() === "Delete");
  await act(async () => deletion!.click());
  expect(host.textContent).toContain("Delete material?");
});

it("practice excludes archived material and material from an archived class sharing the chapter", async () => {
  chapters = [chapter(1)];
  enrollments.push({ class_id: "archived-class", status: "Archived" });
  materials = [
    { id: "active", class_id: "class", chapter_id: "chapter-1", title: "Available PDF", created_at: "2026-10-01" },
    { id: "archived", class_id: "class", chapter_id: "chapter-1", title: "Archived PDF", archived_at: "2026-11-28" },
    { id: "closed-class", class_id: "archived-class", chapter_id: "chapter-1", title: "Closed class PDF" },
  ];
  await start(<ChooseMaterial/>, "/student/practice/chapter-1", "/student/practice/:chapterId");
  expect(host.textContent).toContain("Available PDF");
  expect(host.textContent).not.toContain("Archived PDF");
  expect(host.textContent).not.toContain("Closed class PDF");
});

it("teacher can move a material to Archived and restore it", async () => {
  chapters = [chapter(1)];
  materials = [{ id: "old", class_id: "class", chapter_id: "chapter-1", title: "Old PDF", created_at: "2026-10-01" }];
  await start(<Materials/>, "/teacher/materials", "/teacher/materials");
  await click("Class Test");
  const openActions = async () => {
    await act(async () => host.querySelector<HTMLButtonElement>('button[aria-label="Material actions for Old PDF"]')!.click());
  };
  const selectAction = async (label: string) => {
    const option = [...host.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')].find((item) => item.textContent?.trim() === label);
    await act(async () => option!.click());
    const confirm = [...host.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')].find((item) => item.textContent === label);
    await act(async () => confirm!.click());
  };
  await openActions();
  await selectAction("Archive");
  expect(mocks.rpc).toHaveBeenCalledWith("set_material_archived", { p_material_id: "old", p_archived: true });
  expect(host.textContent).toContain("Material archived.");
  expect(host.textContent).toContain("Old PDF");
  await click("Active Materials");
  expect(host.textContent).not.toContain("Old PDF");
  expect(host.querySelector<HTMLButtonElement>('button[aria-label="Delete chapter Stored title 1"]')!.disabled).toBe(true);
  await click("Archived Materials");
  await openActions();
  await selectAction("Restore");
  expect(mocks.rpc).toHaveBeenCalledWith("set_material_archived", { p_material_id: "old", p_archived: false });
  expect(host.textContent).toContain("Material restored.");
  expect(host.textContent).toContain("Old PDF");
});

it("teacher archives a chapter with all its materials and restores only those active before archiving", async () => {
  chapters = [chapter(1), chapter(2)];
  materials = [
    { id: "first", class_id: "class", chapter_id: "chapter-1", title: "First active PDF", created_at: "2026-10-01" },
    { id: "second", class_id: "class", chapter_id: "chapter-1", title: "Second active PDF", created_at: "2026-10-01" },
    { id: "prior", class_id: "class", chapter_id: "chapter-1", title: "Individually archived PDF", archived_at: "2026-10-02" },
    { id: "other", class_id: "class", chapter_id: "chapter-2", title: "Other chapter PDF", created_at: "2026-10-01" },
  ];
  await start(<Materials/>, "/teacher/materials", "/teacher/materials");
  await click("Class Test");
  const activate = async (button: HTMLButtonElement) => {
    await act(async () => button.click());
  };
  const confirm = async (name: string) => {
    const buttons = [...host.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')];
    await activate(buttons.find((button) => button.textContent === name)!);
  };
  expect(host.querySelector<HTMLButtonElement>('button[aria-label="Delete chapter Stored title 1"]')!.disabled).toBe(true);
  await activate(host.querySelector<HTMLButtonElement>('button[aria-label="Archive Chapter Stored title 1"]')!);
  await confirm("Archive Chapter");
  expect(mocks.rpc).toHaveBeenCalledWith("set_class_chapter_archived", {
    p_class_id: "class", p_chapter_id: "chapter-1", p_archived: true,
  });
  expect(host.textContent).toContain("Chapter and its materials archived.");
  for (const title of ["First active PDF", "Second active PDF", "Individually archived PDF"]) {
    expect(host.textContent).toContain(title);
  }
  expect(host.textContent).not.toContain("Other chapter PDF");
  expect(host.querySelector('[aria-label="Material actions for First active PDF"]')).toBeNull();
  await click("Active Materials");
  expect(host.textContent).not.toContain("Stored title 1");
  expect(host.textContent).toContain("Other chapter PDF");

  await click("Archived Materials");
  await activate(host.querySelector<HTMLButtonElement>('button[aria-label="Restore Chapter Stored title 1"]')!);
  await confirm("Restore Chapter");
  expect(mocks.rpc).toHaveBeenCalledWith("set_class_chapter_archived", {
    p_class_id: "class", p_chapter_id: "chapter-1", p_archived: false,
  });
  expect(host.textContent).toContain("First active PDF");
  expect(host.textContent).toContain("Second active PDF");
  expect(host.textContent).not.toContain("Individually archived PDF");
  expect(mocks.rpc.mock.calls.some(([name]) => name === "set_material_archived")).toBe(false);
  await click("Archived Materials");
  expect(host.textContent).toContain("Individually archived PDF");
  expect(host.textContent).not.toContain("First active PDF");
});

it("practice lists only materials from the active class association of a shared chapter", async () => {
  chapters = [{ ...chapter(1), archived_at: "2026-11-28" }, chapter(1, "other-class")];
  enrollments.push({ class_id: "other-class", status: "Active" });
  materials = [
    { id: "hidden", class_id: "class", chapter_id: "chapter-1", title: "Archived with chapter PDF" },
    { id: "active", class_id: "other-class", chapter_id: "chapter-1", title: "Shared active PDF", created_at: "2026-10-01" },
  ];
  await start(<ChooseMaterial/>, "/student/practice/chapter-1", "/student/practice/:chapterId");
  expect(host.textContent).toContain("Shared active PDF");
  expect(host.textContent).not.toContain("Archived with chapter PDF");
});

it("a bookmarked material in an archived chapter is unavailable even when another class shares the chapter", async () => {
  chapters = [{ ...chapter(1), archived_at: "2026-11-28" }, chapter(1, "other-class")];
  enrollments.push({ class_id: "other-class", status: "Active" });
  materials = [{ id: "hidden", class_id: "class", chapter_id: "chapter-1", title: "Archived with chapter PDF" }];
  await start(<MaterialDetail/>, "/student/practice/chapter-1/hidden", "/student/practice/:chapterId/:materialId");
  expect(host.textContent).toContain("Material not found");
  expect(host.textContent).not.toContain("Archived with chapter PDF");
});
