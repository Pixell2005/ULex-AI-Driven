import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { webcrypto } from "node:crypto";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { EvaluateResponse } from "../src/lib/backend";

const state = vi.hoisted(() => ({ owner: "11111111-1111-4111-8111-111111111111", row: null as unknown }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: state.owner } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: { getSession: async () => ({ data: { session: { access_token: "offline-only" } }, error: null }) },
  from: (table: string) => {
    const query = { select: () => query, eq: () => query, maybeSingle: async () => ({
      data: table === "materials" ? { title: "Synthetic study diary" } : state.row, error: null,
    }) };
    return query;
  },
} }));

import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import { localQuote, readingEvidenceFixture } from "./reading-evidence-fixture";

let root: Root, host: HTMLDivElement, router: ReturnType<typeof createMemoryRouter>;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); vi.stubGlobal("crypto", webcrypto);
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); vi.unstubAllGlobals(); });
const settle = () => act(async () => { await new Promise(resolve => setTimeout(resolve, 40)); });
async function mount(data: EvaluateResponse) {
  state.row = { id: data.session_id, skill: "reading", score: data.score, score_breakdown: data.score_breakdown,
    cefr_level_at_session: "B1", created_at: "2026-11-07", material_id: "22222222-2222-4222-8222-222222222222" };
  const transport = vi.fn(async (url: string, init?: RequestInit) => {
    expect(new URL(url).pathname).toBe(`/api/ai/review/${data.session_id}`);
    expect(init?.method ?? "GET").toBe("GET");
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer offline-only");
    return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", transport);
  router = createMemoryRouter([{ path: "/result", element: <Result /> }, { path: "/history/:id", element: <PracticeDetail /> }],
    { initialEntries: [{ pathname: "/result", search: `?session=${data.session_id}`, state: { score: 100, passage: "FORGED" } }] });
  await act(async () => root.render(<RouterProvider router={router} />)); await settle();
  return transport;
}

it("Result and History show the same saved passage, review and navigation through authenticated GET", async () => {
  const data = await readingEvidenceFixture(0);
  const transport = await mount(data);
  const result = host.querySelector(".result-experience")!;
  const signature = (element: Element) => [...element.children].map(card => [card.tagName, card.querySelector("h1,h2")?.textContent]);
  const layout = signature(result);
  const original = result.textContent;
  expect(original).not.toContain("FORGED");
  const focus = async () => {
    const button = host.querySelector<HTMLButtonElement>('[aria-label="Show in passage for Question 1"]')!;
    await act(async () => button.click());
    expect(host.querySelector("mark")?.textContent).toBe(localQuote);
    expect(document.activeElement?.tagName).toBe("MARK");
  };
  await focus();
  await act(async () => router.navigate(`/history/${data.session_id}`)); await settle();
  const history = host.querySelector(".result-experience")!;
  expect(signature(history)).toEqual(layout);
  expect(history.textContent).toBe(original);
  await focus();
  expect(transport).toHaveBeenCalledTimes(2);
});

it("saved reviews without canonical source keep score and explanations on both routes", async () => {
  const data = await readingEvidenceFixture(20);
  delete data.reading_context;
  const transport = await mount(data);
  const check = () => {
    expect(host.textContent).toContain("20%");
    expect(host.textContent).toContain(data.review!.question_reviews![0].explanation);
    expect(host.querySelector('[aria-label="Saved Reading passage"],mark')).toBeNull();
    expect(host.querySelector('button[aria-controls]')).toBeNull();
  };
  check();
  await act(async () => router.navigate(`/history/${data.session_id}`)); await settle();
  check();
  expect(transport).toHaveBeenCalledTimes(2);
});
