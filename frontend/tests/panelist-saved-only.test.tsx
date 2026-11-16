import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { webcrypto } from "node:crypto";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AppProvider, type Role } from "../src/context/AppContext";
import type { EvaluateResponse } from "../src/lib/backend";
import { appRoutes } from "../src/routes";
import { listeningEvidenceFixture } from "./listening-evidence-fixture";
import { readingEvidenceFixture } from "./reading-evidence-fixture";
import { speakingCorrectionFixture, speakingOwner } from "./speaking-corrections-fixture";
import { correctionFixture } from "./writing-corrections-fixture";

const state = vi.hoisted(() => ({
  actor: null as { id: string; role: Role } | null,
  listeners: new Set<(event: string, session: object | null) => void>(),
  records: new Map<string, { student_id: string; skill: string; score: number | null; material_id: string; id: string }>(),
  reads: [] as string[],
  login: vi.fn(),
  logout: vi.fn(),
}));

function authSession() {
  return state.actor ? { user: { id: state.actor.id }, access_token: "synthetic-auth" } : null;
}

vi.mock("../src/lib/panelist-mode", async importOriginal => {
  vi.stubEnv("VITE_PANELIST_SAVED_ONLY_MODE", "true");
  return importOriginal();
});

vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: {
    onAuthStateChange: (listener: (event: string, session: object | null) => void) => {
      state.listeners.add(listener);
      queueMicrotask(() => { if (state.listeners.has(listener)) listener("INITIAL_SESSION", authSession()); });
      return { data: { subscription: { unsubscribe: () => state.listeners.delete(listener) } } };
    },
    signInWithPassword: state.login,
    signOut: state.logout,
    getSession: async () => ({ data: { session: authSession() }, error: null }),
  },
  from: (table: string) => {
    const eq = new Map<string, string>();
    let completeOnly = false;
    function selectRows() {
      state.reads.push(table);
      if (table === "profiles") return state.actor && eq.get("id") === state.actor.id ? [{
        ...state.actor, status: "Active", name: "Synthetic panelist", email: "student@example.invalid",
      }] : [];
      if (table === "materials") return [...state.records.values()].map(row => ({ id: row.material_id, title: `Material ${row.skill}` }));
      if (table !== "practice_sessions") throw new Error("Unexpected table");
      expect(eq.get("student_id")).toBe(state.actor?.id);
      expect(completeOnly).toBe(true);
      return [...state.records.values()].filter(row => row.student_id === state.actor?.id &&
        row.score !== null && (!eq.has("id") || row.id === eq.get("id")));
    }
    const query = {
      select: () => query,
      eq: (column: string, value: string) => { eq.set(column, value); return query; },
      not: (column: string, operator: string, value: unknown) => {
        completeOnly = column === "score" && operator === "is" && value === null;
        return query;
      },
      order: async () => ({ data: selectRows(), error: null }),
      in: async () => ({ data: selectRows(), error: null }),
      maybeSingle: async () => ({ data: selectRows()[0] ?? null, error: null }),
    };
    return query;
  },
} }));

let root: Root, host: HTMLDivElement, router: ReturnType<typeof createMemoryRouter>;
let fetchReview: ReturnType<typeof vi.fn>;
const results = new Map<string, EvaluateResponse>();
const otherStudent = "22222222-2222-4222-8222-222222222222";
const pending = "33333333-3333-4333-8333-999999999999";

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.stubGlobal("crypto", webcrypto);
  state.actor = null;
  state.records.clear();
  state.reads = [];
  results.clear();
  state.login.mockReset();
  state.logout.mockReset();
  state.login.mockImplementation(async () => {
    state.actor = { id: speakingOwner, role: "student" };
    for (const listener of state.listeners) listener("SIGNED_IN", authSession());
    return { data: { user: authSession()!.user, session: authSession() }, error: null };
  });
  state.logout.mockImplementation(async () => {
    state.actor = null;
    for (const listener of state.listeners) listener("SIGNED_OUT", null);
    return { error: null };
  });
  fetchReview = vi.fn(async (url: string, init: RequestInit) => {
    expect(init.method ?? "GET").toBe("GET");
    expect(new Headers(init.headers).get("authorization")).toBe("Bearer synthetic-auth");
    const path = new URL(url).pathname;
    expect(path.startsWith("/api/ai/review/")).toBe(true);
    const id = path.split("/").pop()!;
    const allowed = state.actor?.role === "student" && state.records.get(id)?.student_id === state.actor.id;
    if (allowed && id === pending) return Response.json({ detail: "Unfinished fixture" }, { status: 409 });
    return allowed && results.has(id) ? Response.json(results.get(id)) : Response.json({ detail: "Denied" }, { status: 403 });
  });
  vi.stubGlobal("fetch", fetchReview);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => root.unmount());
  router?.dispose();
  host.remove();
  vi.unstubAllGlobals();
});

async function fixture() {
  const data = [await readingEvidenceFixture(0), await listeningEvidenceFixture(),
    await speakingCorrectionFixture(), await correctionFixture()];
  for (const [i, saved] of data.entries()) {
    const id = `33333333-3333-4333-8333-${String(i + 1).padStart(12, "0")}`;
    saved.session_id = id;
    const corrections = saved.speaking_corrections ?? saved.writing_corrections;
    if (corrections) Object.assign(corrections.binding, { session_id: id, owner_id: speakingOwner });
    results.set(id, saved);
    state.records.set(id, { id, student_id: speakingOwner, skill: saved.skill, score: saved.score,
      material_id: saved.review?.task?.material_id ?? id });
  }
  state.records.set(pending, { id: pending, student_id: speakingOwner, skill: "speaking", score: null, material_id: pending });
  return data;
}

async function settle() {
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 25)); });
}

async function mount(path: string) {
  router = createMemoryRouter(appRoutes, { initialEntries: [path] });
  await act(async () => root.render(<AppProvider><RouterProvider router={router} /></AppProvider>));
  await settle();
}

async function navigate(path: string) {
  await act(async () => router.navigate(path));
  await settle();
}

async function fill(selector: string, value: string) {
  const input = host.querySelector<HTMLInputElement>(selector)!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function button(text: string) {
  return [...host.querySelectorAll("button")].find(element => element.textContent?.trim() === text)!;
}

it("signs in, opens all four History entries and Result deep links, then signs out", async () => {
  const saved = await fixture();
  const before = structuredClone([...state.records]);
  await mount("/student/history");
  expect(router.state.location.pathname).toBe("/login");
  expect(host.querySelector('[href="/register"], [href="/forgot-password"]')).toBeNull();
  await fill('input[type="email"]', "student@example.invalid");
  await fill('input[type="password"]', "synthetic-test-value");
  await act(async () => host.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
  await settle();
  expect(state.login).toHaveBeenCalledTimes(1);
  expect(router.state.location.pathname).toBe("/student/history");
  expect(host.textContent).toContain("Saved results only");
  expect(host.querySelectorAll("tbody tr")).toHaveLength(4);
  for (const data of saved) {
    await navigate("/student/history");
    const material = [...host.querySelectorAll("tbody tr")].find(row => row.textContent?.includes(`Material ${data.skill}`));
    await act(async () => material!.click());
    await settle();
    expect(router.state.location.pathname).toBe(`/student/history/${data.session_id}`);
    expect(host.textContent).toContain(`${data.score}%`);
    await navigate(`/student/result?session=${data.session_id}`);
    expect(host.textContent).toContain(`${data.score}%`);
    expect(host.textContent).not.toMatch(/Try Another Practice|Practice Again|Prepare review audio/);
    expect(host.querySelector("audio")).toBeNull();
    if (data.skill === "listening") {
      expect(host.textContent).toContain("Audio playback is disabled");
      await act(async () => button("Show Transcript").click());
      expect(host.querySelector('[aria-label="Saved Listening script"]')?.textContent).toContain("roots need water");
    }
  }
  expect(fetchReview).toHaveBeenCalledTimes(8);
  expect([...state.records]).toEqual(before);
  await act(async () => button("Sign out").click());
  await act(async () => [...host.querySelectorAll("button")].filter(el => el.textContent?.trim() === "Sign out").at(-1)!.click());
  await settle();
  expect(state.logout).toHaveBeenCalledTimes(1);
  expect(router.state.location.pathname).toBe("/login");
  expect(host.textContent).not.toContain("Material listening");
});

it.each(["teacher", "admin"] as const)("keeps %s in its own restricted shell on a Student deep link", async role => {
  const [data] = await fixture();
  state.actor = { id: otherStudent, role };
  await mount(`/student/result?session=${data.session_id}`);
  expect(router.state.location.pathname).toBe(`/${role}`);
  expect(host.textContent).toContain("Use a Student account");
  await navigate(`/student/history/${data.session_id}`);
  expect(router.state.location.pathname).toBe(`/${role}`);
  expect(fetchReview).not.toHaveBeenCalled();
  expect(state.reads).not.toContain("practice_sessions");
});

it("rejects another Student and pending deep links without showing saved content", async () => {
  const [data] = await fixture();
  state.actor = { id: otherStudent, role: "student" };
  await mount(`/student/history/${data.session_id}`);
  expect(host.textContent).toContain("Practice session not found");
  expect(fetchReview).not.toHaveBeenCalled();
  await navigate(`/student/result?session=${data.session_id}`);
  expect(host.textContent).toContain("You do not have permission");
  expect(host.textContent).not.toContain(`${data.score}%`);
  await act(async () => {
    state.actor = { id: speakingOwner, role: "student" };
    for (const listener of state.listeners) listener("SIGNED_IN", authSession());
  });
  await settle();
  await navigate(`/student/history/${pending}`);
  expect(host.textContent).toContain("Practice session not found");
  await navigate(`/student/result?session=${pending}`);
  expect(host.textContent).toContain("This practice has not been completed");
});

it("does not mount productive pages on direct navigation", async () => {
  state.actor = { id: speakingOwner, role: "student" };
  await mount("/student/practice/chapter/material/generate");
  expect(router.state.location.pathname).toBe("/student/history");
  await navigate("/student/practice/chapter/material/exercise");
  expect(router.state.location.pathname).toBe("/student/history");
  expect(host.textContent).not.toMatch(/Generate|Submit|Start practicing|Record/);
  expect(fetchReview).not.toHaveBeenCalled();
  await navigate("/register");
  expect(router.state.location.pathname).toBe("/login");
});
