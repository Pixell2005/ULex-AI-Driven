import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { webcrypto } from "node:crypto";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const state = vi.hoisted(() => ({ owner: "11111111-1111-4111-8111-111111111111", row: null as any }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: state.owner } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: { auth: { getSession: async () => ({ data: { session: { access_token: "offline-only" } }, error: null }) },
  from: (table: string) => { const q: any = {}; q.select = q.eq = () => q; q.maybeSingle = async () => ({ data: table === "materials" ? { title: "Synthetic school lesson" } : state.row, error: null }); return q; } } }));
import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import { speakingCorrectionFixture, speakingOwner } from "./speaking-corrections-fixture";
import type { EvaluateResponse } from "../src/lib/backend";
let root: Root, host: HTMLDivElement, router: ReturnType<typeof createMemoryRouter>, transport: ReturnType<typeof vi.fn>;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); vi.stubGlobal("crypto", webcrypto); state.owner = speakingOwner;
  host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); vi.unstubAllGlobals(); });
async function mount(data: EvaluateResponse, forged = false) {
  state.row = { id: data.session_id, skill: "speaking", score: data.score, score_breakdown: data.score_breakdown, cefr_level_at_session: "B1",
    duration_seconds: 97, created_at: "2026-11-07", material_id: "22222222-2222-4222-8222-222222222222" };
  transport = vi.fn(async (_url: string, init: any) => { expect(init?.method ?? "GET").toBe("GET"); return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } }); }); vi.stubGlobal("fetch", transport);
  router = createMemoryRouter([{ path: "/result", element: <Result /> }, { path: "/history/:id", element: <PracticeDetail /> }],
    { initialEntries: [{ pathname: "/result", search: `?session=${data.session_id}`, state: forged ? { score: 100, speaking_corrections: { forged: true }, transcript: "FORGED" } : null }] });
  await act(async () => root.render(<RouterProvider router={router} />)); await act(async () => { await new Promise(r => setTimeout(r, 45)); });
}
const highlights = (host: HTMLElement) => [...host.querySelectorAll<HTMLButtonElement>("[data-speaking-highlight]")].map(el => [el.textContent, el.dataset.issues]);
it("Result and History share exact saved corrections, score, transcript and layout using GET only", async () => {
  const data = await speakingCorrectionFixture(20, true); await mount(data, true);
  const before = highlights(host); expect(before).toHaveLength(20); expect(host.textContent).not.toContain("FORGED");
  const headings = [...host.querySelectorAll("h2")].map(el => el.textContent);
  expect(host.querySelector('[aria-label="Original Speaking transcript"]')!.textContent).toBe(data.speaking_context!.transcript);
  await act(async () => router.navigate(`/history/${data.session_id}`)); await act(async () => { await new Promise(r => setTimeout(r, 45)); });
  expect(highlights(host)).toEqual(before); expect([...host.querySelectorAll("h2")].map(el => el.textContent)).toEqual(headings);
  expect(host.textContent).toContain("55%"); expect(transport).toHaveBeenCalledTimes(2);
  expect(host.querySelector('[aria-label="Original Speaking transcript"]')!.textContent).toBe(data.speaking_context!.transcript);
});
it("keeps old History without sidecar and never reevaluates", async () => {
  const data = await speakingCorrectionFixture(0); delete data.speaking_corrections; await mount(data);
  expect(highlights(host)).toEqual([]); expect(host.textContent).toContain(data.feedback);
  await act(async () => router.navigate(`/history/${data.session_id}`)); await act(async () => { await new Promise(r => setTimeout(r, 35)); });
  expect(highlights(host)).toEqual([]); expect(host.textContent).toContain("55%"); expect(host.textContent).not.toContain("Accepted by an AI");
  expect(transport).toHaveBeenCalledTimes(2);
});
it("foreign sidecar falls back on both routes without losing the saved assessment", async () => {
  const data = await speakingCorrectionFixture(1); (data.speaking_corrections as any).binding.owner_id = "99999999-9999-4999-8999-999999999999";
  await mount(data); expect(highlights(host)).toEqual([]);
  await act(async () => router.navigate(`/history/${data.session_id}`)); await act(async () => { await new Promise(r => setTimeout(r, 35)); });
  expect(highlights(host)).toEqual([]); expect(host.textContent).toContain(data.speaking_context!.transcript); expect(host.textContent).toContain("55%");
  expect(transport).toHaveBeenCalledTimes(2);
});
