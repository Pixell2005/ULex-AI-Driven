import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import fixtures from "./writing-v3-fixtures.json";
const api = vi.hoisted(() => ({ row: null as any, user: "student" }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: api.user } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: { getSession: async () => ({ data: { session: { access_token: "synthetic-offline-token" } }, error: null }) },
  from: (table: string) => {
    const q: any = {}; for (const k of ["select", "eq"]) q[k] = () => q;
    q.maybeSingle = async () => ({ data: table === "materials" ? { title: "Synthetic material" } : api.row, error: null });
    return q;
  },
} }));
import PracticeDetail from "../src/pages/student/PracticeDetail";
import Result from "../src/pages/student/Result";
import { validReview } from "../src/lib/review";
const raw = ["FABRICATED_RAW_STRENGTH", "FABRICATED_RAW_IMPROVEMENT", "FABRICATED_RAW_FEEDBACK"];
const sample = fixtures.find(r => r.review.task.level === "B1")!;
const saved = () => ({ ...structuredClone(sample), success: true, session_id: "A", skill: "writing" });
const row = (id = "A", skill = "writing") => ({ id, skill, score: 70, cefr_level_at_session: "B1", created_at: "2026-10-18",
  duration_seconds: 30, material_id: "material", strengths: [raw[0]], improvements: [raw[1]], feedback: raw[2], score_breakdown: { content: 70 } });
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter>, transport: ReturnType<typeof vi.fn>;
const response = (data: any, status = 200) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
function absent() { for (const text of raw) expect(host.textContent).not.toContain(text); }
function deferred<T>() { let resolve!: (value: T) => void; const promise = new Promise<T>(r => { resolve = r; }); return { promise, resolve }; }
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); api.row = row(); api.user = "student";
  transport = vi.fn(async () => response(saved())); vi.stubGlobal("fetch", transport);
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); vi.unstubAllGlobals(); });
async function mount(entry = "/detail/A") {
  router = createMemoryRouter([{ path: "/detail/:id", element: <PracticeDetail /> }, { path: "/result", element: <Result /> }], { initialEntries: [entry] });
  await act(async () => root.render(<RouterProvider router={router} />));
}

it("History ignores raw breakdown after backend suppresses unbound detail", async () => {
 api.row={...row(),score:70,score_breakdown:{content:97,grammar:1,vocabulary:42,organization:13}};
 transport.mockResolvedValue(response({...saved(),score:70,score_breakdown:null,review:null,
  feedback:"Detailed Writing assessment could not be confirmed. Your saved score is shown.",strengths:[],improvements:[]}));
 await mount();
 const historyText=host.textContent;
 expect(historyText).toContain("70%");expect(historyText).not.toContain("Score Breakdown");
 expect(historyText).not.toContain("97%");
});

it("shows only the trusted Writing breakdown for the matching session", async () => {
 api.row={...row(),score_breakdown:{content:97}};
 await mount();
 expect(host.textContent).toContain("Score Breakdown");
 expect(host.textContent).toContain("70%");expect(host.textContent).not.toContain("97%");
});

it("never uses raw Writing breakdown while trusted data is loading or fails", async () => {
 api.row={...row(),score_breakdown:{content:97}};
 const pending=deferred<Response>();transport.mockReturnValue(pending.promise);
 await mount();expect(host.textContent).not.toContain("97%");expect(host.textContent).not.toContain("Score Breakdown");
 await act(async()=>pending.resolve(response({detail:"Unavailable"},502)));
 expect(host.textContent).toContain("70%");expect(host.textContent).not.toContain("97%");expect(host.textContent).not.toContain("Score Breakdown");
});

it("a late Writing response cannot supply the next session's breakdown", async () => {
 const pending=deferred<Response>();transport.mockReturnValueOnce(pending.promise).mockImplementation(async()=>response({...saved(),session_id:"B",review:null,score_breakdown:null}));
 api.row={...row(),score_breakdown:{content:97}};await mount();
 api.row={...row("B"),score_breakdown:{content:96}};
 await act(async()=>router.navigate("/detail/B"));
 expect(host.textContent).not.toContain("Score Breakdown");expect(host.textContent).not.toContain("96%");
 await act(async()=>pending.resolve(response(saved())));
 expect(host.textContent).not.toContain("Score Breakdown");expect(host.textContent).not.toContain("97%");
});

it("changing Student identity discards the previous Writing breakdown", async () => {
 api.row={...row(),score_breakdown:{content:97}};await mount();
 expect(host.textContent).toContain("Score Breakdown");
 api.user="another-student";transport.mockRejectedValue(new TypeError("synthetic offline failure"));
  await act(async()=>router.navigate("/detail/A?identity=changed"));
 expect(host.textContent).not.toContain("Score Breakdown");expect(host.textContent).not.toContain("97%");
});

for(const mismatch of ["session","skill"] as const) it(`Writing hides breakdown for a ${mismatch} response mismatch`,async()=>{
 api.row={...row(),score_breakdown:{content:97}};
 transport.mockImplementation(async()=>response({...saved(),...(mismatch==="session"?{session_id:"B"}:{skill:"reading",review:null})}));
 await mount();expect(host.textContent).not.toContain("Score Breakdown");expect(host.textContent).not.toContain("97%");
});

for(const skill of ["reading","listening"] as const) it(`${skill} does not reinterpret a raw Writing criterion as a comprehension score`,async()=>{
 api.row={...row("A",skill),score_breakdown:{content:97}};
 transport.mockImplementation(async()=>response({...saved(),skill,review:null}));
 await mount();expect(host.textContent).not.toContain("Score Breakdown");expect(host.textContent).not.toContain("97%");
 expect(host.textContent).toContain("70%");
});
