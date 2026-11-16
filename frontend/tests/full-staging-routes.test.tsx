import { act } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, matchRoutes, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { AppProvider, type Role } from "../src/context/AppContext";
import { appRoutes } from "../src/routes";

const fixture = vi.hoisted(() => ({ id: "11111111-1111-4111-8111-111111111111",
  role: "student" as Role, status: "Active", reads: [] as string[], rpc: vi.fn(), resetPassword: vi.fn(), getSession: vi.fn() }));
vi.mock("../src/lib/panelist-mode", async importOriginal => {
  vi.stubEnv("MODE", "staging-full");
  vi.stubEnv("VITE_PANELIST_SAVED_ONLY_MODE", "false");
  return importOriginal();
});
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: {
    onAuthStateChange: (listener: (event: string, session: object) => void) => {
      queueMicrotask(() => listener("INITIAL_SESSION", { user: { id: fixture.id }, access_token: "synthetic-session" }));
      return { data: { subscription: { unsubscribe() {} } } };
    },
    resetPasswordForEmail: fixture.resetPassword,
    getSession: fixture.getSession,
  },
  rpc: fixture.rpc,
  from: (table: string) => {
    fixture.reads.push(table);
    const query = {
      select: () => query, eq: () => query, not: () => query, order: () => query, in: () => query, limit: () => query,
      range: async () => ({ data: [], error: null }),
      then: (resolve: (value: { data: unknown[]; error: null }) => void) => resolve({ data: [], error: null }),
      maybeSingle: async () => ({ data: { id: fixture.id, role: fixture.role, status: fixture.status,
        name: "Synthetic Tester", email: "tester@example.invalid", cefr_level: "B1" }, error: null }),
    };
    return query;
  },
} }));

let host: HTMLDivElement, root: ReturnType<typeof createRoot>, router: ReturnType<typeof createMemoryRouter> | undefined;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  fixture.role = "student";
  fixture.status = "Active";
  fixture.reads.length = 0;
  fixture.rpc.mockReset().mockResolvedValue({ data: [], error: null });
  fixture.resetPassword.mockReset();
  fixture.getSession.mockReset();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => root.unmount());
  router?.dispose();
  host.remove();
});

async function settle() {
  await act(async () => { await new Promise(resolve => setTimeout(resolve, 30)); });
}

async function mount(path: string) {
  const instance = createMemoryRouter(appRoutes, { initialEntries: [path] });
  router = instance;
  await act(async () => root.render(<AppProvider><RouterProvider router={instance} /></AppProvider>));
  await settle();
  return instance;
}

it.each([
  ["admin", "Admin Dashboard", "registrations"],
  ["teacher", "Synthetic", "classes"],
  ["student", "Synthetic", "practice_sessions"],
] as const)("renders the %s dashboard and uses its database read path", async (role, heading, table) => {
  fixture.role = role;
  await mount(`/${role}`);
  expect(host.querySelector("h1")?.textContent).toContain(heading);
  expect(fixture.reads).toContain(table);
  if (role === "student") expect(fixture.rpc).toHaveBeenCalledWith("list_class_chapters", { p_class_id: null });
});

it("keeps route role enforcement and lets a Student open History and Progress", async () => {
  const instance = await mount("/admin/classes");
  expect(instance.state.location.pathname).toBe("/student");
  for (const [path, heading] of [["history", "Practice History"], ["progress", "My Progress"]]) {
    await act(async () => { await instance.navigate(`/student/${path}`); });
    await settle();
    expect(host.querySelector("h1")?.textContent).toBe(heading);
  }
  expect(fixture.reads).not.toContain("registrations");
});

it("rejects inactive profiles and keeps the original auth, invite and practice routes", async () => {
  fixture.status = "Needs Attention";
  const instance = await mount("/teacher");
  expect(instance.state.location.pathname).toBe("/login");
  expect(host.querySelector('[href="/register"]')).not.toBeNull();
  expect(host.querySelector('[href="/forgot-password"]')).not.toBeNull();
  for (const path of ["/dev/ai-test", "/student/practice/chapter/material/generate", "/student/practice/chapter/material/exercise",
    "/register", "/forgot-password", "/reset-password", "/accept-invite", "/admin/registrations/fixture", "/admin/teachers"]) {
    const route = matchRoutes(appRoutes, path)?.at(-1)?.route;
    expect(route?.path).toBeDefined();
    expect(route?.path).not.toBe("*");
  }
});

it("keeps the real recovery form and blocks sending staging email after validation", async () => {
  await mount("/forgot-password");
  await fill('input[type="email"]', "synthetic@example.invalid");
  await act(async () => { host.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })); });
  expect(host.textContent).toContain("Staging email and account setup require separate approval.");
  expect(fixture.resetPassword).not.toHaveBeenCalled();
});

async function fill(selector: string, value: string) {
  const input = host.querySelector<HTMLInputElement>(selector)!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, value);
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

it("keeps the original Create & Invite dialog and holds the outbound invitation", async () => {
  fixture.role = "admin";
  await mount("/admin/teachers");
  const button = (text: string) => [...host.querySelectorAll("button")].find(element => element.textContent?.includes(text))!;
  await act(async () => { button("Add Teacher").click(); });
  await fill('input[placeholder="e.g. Dr. Sarah Johnson"]', "Synthetic Teacher");
  await fill('input[placeholder="teacher@university.ac.id"]', "teacher@example.invalid");
  await act(async () => { button("Create & Invite").click(); });
  expect(host.textContent).toContain("Staging email and account setup require separate approval.");
  expect(fixture.getSession).not.toHaveBeenCalled();
});
