import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const db = vi.hoisted(() => ({ status: "Pending", rejectMatches: true, fetch: vi.fn() }));
vi.mock("../src/lib/backend", () => ({ getPaymentProofUrl: vi.fn().mockResolvedValue("test-private-proof") }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { access_token: "test-only-token" } } }) },
  from: (table: string) => {
    const query = {
      select() { return query; }, eq() { return query; }, update() { return query; },
      async single() { return { data: { id: "registration", name: "Test fixture", status: db.status, created_at: "2026-01-01", payment_proof_url: "proof.png", payment_status: "Pending" }, error: null }; },
      async maybeSingle() { return { data: db.rejectMatches ? { id: "registration" } : null, error: null }; },
      async order() { return { data: table === "classes" ? [{ id: "class", name: "Fixture Class", capacity: 20, status: "Active", class_students: [{ count: 0 }] }] : [], error: null }; },
    }; return query;
  },
} }));
import RegistrationDetail from "../src/pages/admin/RegistrationDetail";
let root: Root;
let host: HTMLDivElement;
let router: ReturnType<typeof createMemoryRouter>;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  db.status = "Pending"; db.rejectMatches = true; db.fetch.mockReset();
  vi.stubGlobal("fetch", db.fetch);
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router.dispose(); host.remove(); vi.unstubAllGlobals(); });
async function start() {
  router = createMemoryRouter([{ path: "/admin/registrations/:id", element: <RegistrationDetail /> }], { initialEntries: ["/admin/registrations/registration"] });
  await act(async () => root.render(<RouterProvider router={router} />));
}
async function click(text: string, exact = true) {
  const button = [...host.querySelectorAll("button")].find(b => exact ? b.textContent?.trim() === text : b.textContent?.includes(text));
  if (!button) throw new Error(`Button unavailable: ${text}`);
  await act(async () => button.click());
}
async function approve() { await start(); await click("Approve Student"); await click("Fixture Class", false); await click("Confirm Approval", false); }
it("partial Edge approval warning never displays approved success", async () => {
  db.fetch.mockResolvedValue({ ok: true, status: 207, json: async () => ({ warning: "Account created but registration status update failed" }) });
  await approve(); expect(host.textContent).toContain("registration status update failed");
  expect(host.textContent).not.toContain("Student approved");
});
it("Edge response must explicitly confirm approval", async () => {
  db.fetch.mockResolvedValue({ ok: true, json: async () => ({}) });
  await approve(); expect(host.textContent).toContain("Approval could not be confirmed");
  expect(host.textContent).not.toContain("Student approved");
});
it("confirmed Edge approval preserves trusted JWT workflow", async () => {
  db.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true }) });
  await approve(); expect(host.textContent).toContain("Student approved");
  const [url, init] = db.fetch.mock.calls[0]; expect(url).toContain("/functions/v1/approve-registration");
  expect(init.headers.Authorization).toBe("Bearer test-only-token");
  expect(JSON.parse(init.body)).toEqual({ registration_id: "registration", assigned_class_id: "class" });
});
it("zero matched pending rejection cannot display success", async () => {
  db.rejectMatches = false; await start(); await click("Reject"); await click("Confirm Rejection");
  expect(host.textContent).toContain("Could not reject registration"); expect(host.textContent).not.toContain("Student rejected");
});
it("already processed registration cannot be approved again", async () => {
  db.status = "Approved"; await start();
  expect(host.textContent).toContain("This registration has been");
  expect([...host.querySelectorAll("button")].some(b => b.textContent?.includes("Approve Student"))).toBe(false);
});
