import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const db = vi.hoisted(() => ({ status: "Pending", phone: "081234567890", email: "fixture@example.invalid", rejectMatches: true, rejectionError: null as any, fetch: vi.fn() }));
vi.mock("../src/lib/backend", () => ({ getPaymentProofUrl: vi.fn().mockResolvedValue("test-private-proof") }));
vi.mock("../src/lib/supabase", () => ({ supabase: {
  auth: { getSession: vi.fn().mockResolvedValue({ data: { session: { access_token: "test-only-token" } } }) },
  from: (table: string) => {
    const query = {
      select() { return query; }, eq() { return query; }, update() { return query; },
      async single() { return { data: { id: "registration", name: "Test fixture", email: db.email, nim: "4413", phone: db.phone, status: db.status, created_at: "2026-01-01", payment_proof_url: "proof.png", payment_status: "Pending" }, error: null }; },
      async maybeSingle() { return { data: db.rejectMatches ? { id: "registration" } : null, error: db.rejectionError }; },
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
  db.status = "Pending"; db.phone = "081234567890"; db.email = "fixture@example.invalid"; db.rejectMatches = true; db.rejectionError = null; db.fetch.mockReset();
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
async function reviewed() { await act(async () => host.querySelector('img[alt="Payment proof"]')!.dispatchEvent(new Event('load'))); await act(async () => host.querySelector<HTMLInputElement>('[aria-label="Payment proof reviewed"]')!.click()); }
async function approve() { await start(); await click("Approve Student"); await click("Fixture Class", false); await reviewed(); await click("Confirm Approval", false); }
it("partial Edge approval warning never displays approved success", async () => {
  db.fetch.mockResolvedValue({ ok: true, status: 207, json: async () => ({ warning: "Account created but registration status update failed" }) });
  await approve(); expect(host.textContent).toContain("Reload before retrying");
  expect(host.textContent).not.toContain("Student approved");
});
it("Edge response must explicitly confirm approval", async () => {
  db.fetch.mockResolvedValue({ ok: true, json: async () => ({}) });
  await approve(); expect(host.textContent).toContain("Reload before retrying");
  expect(host.textContent).not.toContain("Student approved");
});
it("confirmed Edge approval preserves trusted JWT workflow", async () => {
  db.fetch.mockResolvedValue({ ok: true, json: async () => ({ success: true }) });
  await approve(); expect(host.textContent).toContain("Student approved");
  const [url, init] = db.fetch.mock.calls[0]; expect(url).toContain("/functions/v1/approve-registration");
  expect(init.headers.Authorization).toBe("Bearer test-only-token");
  expect(JSON.parse(init.body)).toEqual({ registration_id: "registration", assigned_class_id: "class", payment_reviewed: true });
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

it("approval can omit Class after visible receipt and manual review", async () => {
 db.fetch.mockResolvedValue({ok:true,json:async()=>({success:true})});await start();await click("Approve Student");await reviewed();await click("Confirm Approval",false);
 expect(JSON.parse(db.fetch.mock.calls[0][1].body)).toEqual({registration_id:"registration",assigned_class_id:null,payment_reviewed:true});expect(host.textContent).toContain("Student approved");
});
it("receipt not visible or not reviewed cannot approve",async()=>{
 await start();await click("Approve Student");await click("Confirm Approval",false);expect(db.fetch).not.toHaveBeenCalled();
 expect(host.querySelector<HTMLInputElement>('[aria-label="Payment proof reviewed"]')!.disabled).toBe(true);
 await act(async()=>host.querySelector('img[alt="Payment proof"]')!.dispatchEvent(new Event('load')));await click("Confirm Approval",false);expect(db.fetch).not.toHaveBeenCalled();
});

it("legacy invalid contacts display field-specific corrections and never approve", async()=>{
 db.phone="0987654";db.email="daniel";await start();expect(host.textContent).toContain("Corrections required before approval");expect(host.textContent).toContain("valid email address");expect(host.textContent).toContain("confirm a valid Indonesian phone");await click("Approve Student");await reviewed();await click("Confirm Approval",false);expect(db.fetch).not.toHaveBeenCalled();
});
it("server proof rejection displays only allowlisted issue text",async()=>{
 db.fetch.mockResolvedValue({ok:false,json:async()=>({error_code:"REGISTRATION_CORRECTION_REQUIRED",issues:["PROOF_NOT_FOUND","private SQL details"]})});await approve();expect(host.textContent).toContain("missing from private Storage");expect(host.textContent).not.toContain("private SQL details");
});

it("rejection cannot abandon an existing provisioning attempt",async()=>{
 db.rejectionError={code:"23514",details:JSON.stringify({code:"REGISTRATION_RECONCILIATION_REQUIRED"})};await start();await click("Reject");await click("Confirm Rejection");expect(host.textContent).toContain("Reconcile it before rejecting");expect(host.textContent).not.toContain("Student rejected");
});

it("existing-attempt issue is rendered with reconciliation instruction",async()=>{
 db.fetch.mockResolvedValue({ok:false,json:async()=>({error_code:"REGISTRATION_CORRECTION_REQUIRED",issues:["PROVISIONING_RECONCILIATION_REQUIRED","PHONE_INVALID"]})});await approve();expect(host.textContent).toContain("Reconcile the same attempt");
});
