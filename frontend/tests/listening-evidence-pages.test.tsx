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
      data: table === "materials" ? { title: "Synthetic plant dialogue" } : state.row, error: null,
    }) };
    return query;
  },
} }));

import Result from "../src/pages/student/Result";
import PracticeDetail from "../src/pages/student/PracticeDetail";
import { listeningEvidenceFixture, savedQuote } from "./listening-evidence-fixture";

let root: Root;
let host: HTMLDivElement;
let router: ReturnType<typeof createMemoryRouter>;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.stubGlobal("crypto", webcrypto);
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => {
  await act(async () => root.unmount()); router?.dispose(); host.remove();
  vi.restoreAllMocks(); vi.unstubAllGlobals();
});

const settle = () => act(async () => { await new Promise(resolve => setTimeout(resolve, 40)); });
const click = async (element: HTMLElement) => act(async () => element.click());
const navButton = () => host.querySelector<HTMLButtonElement>('[aria-label="Show in script for Question 1"]');
const toHistory = async (data: EvaluateResponse) => {
  await act(async () => router.navigate(`/history/${data.session_id}`)); await settle();
};

async function mount(data: EvaluateResponse) {
  state.row = { id: data.session_id, skill: "listening", score: data.score, score_breakdown: data.score_breakdown,
    cefr_level_at_session: "B1", created_at: "2026-11-07", material_id: "22222222-2222-4222-8222-222222222222" };
  const transport = vi.fn(async (url: string, init?: RequestInit) => {
    expect(new Headers(init?.headers).get("Authorization")).toBe("Bearer offline-only");
    const path = new URL(url).pathname;
    if (path === `/api/ai/tts/session/${data.session_id}`) {
      expect(init?.method).toBe("POST");
      return new Response(new Uint8Array([73, 68, 51, 3, 0, 0, 0, 0, 0, 1, 0]), { headers: { "Content-Type": "audio/mpeg" } });
    }
    expect(path).toBe(`/api/ai/review/${data.session_id}`);
    expect(init?.method ?? "GET").toBe("GET");
    return new Response(JSON.stringify(data), { headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", transport);
  router = createMemoryRouter([{ path: "/result", element: <Result /> }, { path: "/history/:id", element: <PracticeDetail /> }],
    { initialEntries: [{ pathname: "/result", search: `?session=${data.session_id}`,
      state: { score: 100, review: { transcript: "FORGED ROUTE STATE" } } }] });
  await act(async () => root.render(<RouterProvider router={router} />)); await settle();
  return transport;
}

it("Result and History share the saved GET, card order and focus; highlighting adds no requests", async () => {
  const data = await listeningEvidenceFixture(40);
  const transport = await mount(data);
  const view = () => host.querySelector(".result-experience")!;
  const signature = () => [...view().children].map(card => [
    card.tagName, card.querySelector("h1,h2")?.textContent, card.getAttribute("aria-label"),
  ]);
  const before = view().textContent;
  const layout = signature();
  expect(before).not.toContain("FORGED ROUTE STATE");
  expect(before).toContain("40%");
  expect(transport).toHaveBeenCalledTimes(1);
  await click(navButton()!);
  expect(document.activeElement?.textContent).toBe(savedQuote);
  expect(transport).toHaveBeenCalledTimes(1);

  await toHistory(data);
  expect(signature()).toEqual(layout);
  expect(view().textContent).toBe(before);
  await click(navButton()!);
  expect(document.activeElement?.textContent).toBe(savedQuote);
  expect(transport).toHaveBeenCalledTimes(2);

  const create = vi.fn(() => "blob:offline-listening");
  const revoke = vi.fn();
  vi.stubGlobal("URL", Object.assign(class extends URL {}, { createObjectURL: create, revokeObjectURL: revoke }));
  const audioButton = [...host.querySelectorAll("button")].find(button => button.textContent === "Prepare review audio")!;
  await click(audioButton);
  const audio = host.querySelector<HTMLAudioElement>('audio[controls][aria-label="Saved Listening review audio"]');
  expect(audio?.getAttribute("src")).toBe("blob:offline-listening");
  expect(create).toHaveBeenCalledTimes(1);
  expect(transport).toHaveBeenCalledTimes(3);
  await click(navButton()!);
  expect(host.querySelector("audio")).toBe(audio);
  expect(transport).toHaveBeenCalledTimes(3);
  await act(async () => root.unmount());
  expect(revoke).toHaveBeenCalledWith("blob:offline-listening");
});

it.each(["missing", "invalid"])("keeps score, saved answers and valid explanations when script is %s", async missing => {
  const data = await listeningEvidenceFixture(20);
  if (missing === "missing") delete data.review!.transcript;
  else data.review!.transcript = "a".repeat(3001);
  delete data.review!.question_reviews![0].selected_explanation;
  const transport = await mount(data);
  const check = () => {
    expect(host.textContent).toContain("20%");
    const first = host.querySelector("article")!;
    expect(first.textContent).toContain(data.review!.question_reviews![0].explanation);
    expect(first.textContent).toContain("Specific script evidence is unavailable");
    expect(first.textContent).not.toContain("Why your answer is incorrect");
    expect(host.querySelectorAll("article")).toHaveLength(5);
    expect(host.querySelector('[aria-label="Saved Listening script"],mark,article button')).toBeNull();
  };
  check();
  await toHistory(data);
  check();
  expect(transport).toHaveBeenCalledTimes(2);
});
