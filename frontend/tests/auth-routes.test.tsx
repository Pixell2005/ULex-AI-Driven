import { act, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider, Outlet } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppProvider, type Role } from "../src/context/AppContext";
import RequireRole from "../src/components/auth/RequireRole";
import { storeEvaluationDraft, updateEvaluationDraftDeadline } from "../src/lib/evaluation-status";

const auth = vi.hoisted(() => ({ listener: null as any, profile: vi.fn(), unsubscribe: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: {
    onAuthStateChange: (listener: any) => {
      auth.listener = listener;
      return { data: { subscription: { unsubscribe: auth.unsubscribe } } };
    },
    signOut: vi.fn(),
  },
  from: () => ({ select: () => ({ eq: () => ({ maybeSingle: auth.profile }) }) }),
} }));

const roles: Role[] = ["student", "teacher", "admin"];
const profile = (role: Role = "student", id = "user-1") => ({
  id, role, status: "Active", name: "Test", email: "test@example.invalid", cefr_level: "B1",
});
const session = (id = "user-1") => ({ user: { id }, access_token: "test-only" });
let root: Root;
let host: HTMLDivElement;
let router: ReturnType<typeof createMemoryRouter>;
let mounts: number;
function ProtectedPage() {
  useEffect(() => { mounts++; }, []);
  return <div>Protected content</div>;
}
async function start(path: string) {
  router = createMemoryRouter([
    { path: "/login", element: <div>Login</div> },
    ...roles.map(role => ({
      path: `/${role}`,
      element: <RequireRole role={role}><Outlet /></RequireRole>,
      children: [
        { index: true, element: <ProtectedPage /> },
        { path: "nested", element: <ProtectedPage /> },
      ],
    })),
  ], { initialEntries: [path] });
  await act(async () => root.render(<AppProvider><RouterProvider router={router} /></AppProvider>));
}
async function event(value: any, name = "INITIAL_SESSION") {
  await act(async () => { auth.listener(name, value); });
  await act(async () => { await vi.runAllTimersAsync(); });
}
beforeEach(() => {
  (globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
  vi.useFakeTimers();
  auth.profile.mockReset();
  auth.unsubscribe.mockReset();
  auth.profile.mockResolvedValue({ data: profile(), error: null });
  mounts = 0;
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => root.unmount());
  router?.dispose();
  host.remove();
  vi.useRealTimers();
});

describe("role route matrix", () => {
  for (const target of roles) {
    it(`logged out /${target} redirects without mounting protected content`, async () => {
      await start(`/${target}`);
      await event(null);
      expect(router.state.location.pathname).toBe("/login");
      expect(mounts).toBe(0);
    });
    for (const role of roles) {
      it(`${role} visiting /${target} reaches only /${role}`, async () => {
        auth.profile.mockResolvedValue({ data: profile(role), error: null });
        await start(`/${target}`);
        await event(session());
        expect(router.state.location.pathname).toBe(`/${role}`);
        expect(mounts).toBe(1);
        if (role !== target) expect(router.state.historyAction).toBe("REPLACE");
      });
    }
  }
});

it.each(["sign-out", "account switch"])("clears tab evaluation drafts on %s without clearing unrelated state", async action => {
  const scope = JSON.stringify(["user-1", "action", "material", "writing", "B1"]);
  const key = `ulex:evaluation:${scope}`;
  await start("/student");
  await event(session());
  storeEvaluationDraft(scope, { skill: "writing", sessionId: "session-1", answer: "Synthetic pending answer", duration: 5,
    exercise: { success: true, session_id: "session-1", material_id: "material", skill: "writing", level: "B1",
      instruction: "Explain.", question: "Describe a routine.", options: null, passage: null, script: null } });
  sessionStorage.setItem("unrelated-tab-state", "keep");
  try {
    await event(session(), "TOKEN_REFRESHED");
    expect(sessionStorage.getItem(key)).toContain("Synthetic pending answer");
    if (action === "account switch") {
      auth.profile.mockResolvedValue({ data: profile("student", "user-2"), error: null });
      await event(session("user-2"), "SIGNED_IN");
    } else await event(null, "SIGNED_OUT");
    expect(sessionStorage.getItem(key)).toBeNull();
    updateEvaluationDraftDeadline(scope, Date.now() + 5000);
    expect(sessionStorage.getItem(key)).toBeNull();
    expect(sessionStorage.getItem("unrelated-tab-state")).toBe("keep");
  } finally {
    sessionStorage.removeItem(key);
    sessionStorage.removeItem("unrelated-tab-state");
  }
});

for (const role of roles) {
  it(`refresh /${role}/nested waits for the profile and preserves the URL`, async () => {
    let resolve!: (value: any) => void;
    auth.profile.mockReturnValue(new Promise(done => { resolve = done; }));
    await start(`/${role}/nested`);
    expect(host.textContent).toContain("Loading");
    expect(mounts).toBe(0);
    await event(session());
    expect(router.state.location.pathname).toBe(`/${role}/nested`);
    expect(host.textContent).toContain("Loading");
    await act(async () => resolve({ data: profile(role), error: null }));
    expect(router.state.location.pathname).toBe(`/${role}/nested`);
    expect(mounts).toBe(1);
  });
}

it.each([
  ["missing", null, null],
  ["inactive", { ...profile(), status: "Inactive" }, null],
  ["pending", { ...profile(), status: "Pending" }, null],
  ["unknown role", { ...profile(), role: "owner" }, null],
  ["wrong identity", profile("admin", "user-2"), null],
  ["query error", profile(), { message: "denied" }],
])("%s profile denies access", async (_label, data, error) => {
  auth.profile.mockResolvedValue({ data, error });
  await start("/student");
  await event(session());
  expect(router.state.location.pathname).toBe("/login");
  expect(mounts).toBe(0);
});

it("profile network failure ends loading and denies access", async () => {
  auth.profile.mockRejectedValue(new Error("network unavailable"));
  await start("/student");
  await event(session());
  expect(router.state.location.pathname).toBe("/login");
  expect(mounts).toBe(0);
});

it("late profile response after sign-out cannot restore access", async () => {
  let resolve!: (value: any) => void;
  auth.profile.mockReturnValue(new Promise(done => { resolve = done; }));
  await start("/student");
  await event(session());
  await event(null, "SIGNED_OUT");
  await act(async () => resolve({ data: profile(), error: null }));
  expect(router.state.location.pathname).toBe("/login");
  expect(mounts).toBe(0);
});

it("same-user token refresh does not remount an active exercise", async () => {
  await start("/student/nested");
  await event(session());
  await event(session(), "TOKEN_REFRESHED");
  expect(router.state.location.pathname).toBe("/student/nested");
  expect(mounts).toBe(1);
});

it("an inactive profile discovered on refresh revokes access", async () => {
  await start("/student");
  await event(session());
  auth.profile.mockResolvedValue({ data: { ...profile(), status: "Inactive" }, error: null });
  await event(session(), "TOKEN_REFRESHED");
  expect(router.state.location.pathname).toBe("/login");
});

it("switching accounts waits and ignores the old account's pending profile", async () => {
  let resolveOld!: (value: any) => void;
  auth.profile.mockReturnValueOnce(new Promise(done => { resolveOld = done; }));
  await start("/student");
  await event(session());
  auth.profile.mockResolvedValue({ data: profile("teacher", "user-2"), error: null });
  await event(session("user-2"), "SIGNED_IN");
  await act(async () => resolveOld({ data: profile(), error: null }));
  expect(router.state.location.pathname).toBe("/teacher");
  expect(mounts).toBe(1);
});

it.each([null,{...profile(),status:"Inactive"},{...profile(),role:"owner"}])("recovery event cannot bypass missing/inactive/invalid profile",async(data)=>{auth.profile.mockResolvedValue({data,error:null});await start("/student");await event(session(),"PASSWORD_RECOVERY");expect(router.state.location.pathname).toBe("/login");expect(mounts).toBe(0);});
