import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
const mocks = vi.hoisted(() => ({ load: vi.fn(), review: vi.fn() }));
vi.mock("../src/lib/admin-data", async importOriginal => ({
  ...await importOriginal<typeof import("../src/lib/admin-data")>(), loadAdminRecommendation: mocks.load,
}));
vi.mock("../src/lib/supabase", () => ({ supabase: {} }));
vi.mock("../src/lib/backend", () => ({ reviewLevelRecommendation: mocks.review }));
import RecommendationReview from "../src/pages/admin/RecommendationReview";
let root: Root;
let host: HTMLDivElement;
let router: ReturnType<typeof createMemoryRouter>;
const recommendation = { id: "rec", studentName: "Persisted Student", teacherName: "Persisted Teacher", currentLevel: "A1", recommendedLevel: "A2", date: "Jan 1, 2026", reason: "Stored reason", performance: {}, trend: "—", status: "Pending" };
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  mocks.load.mockReset().mockResolvedValue(recommendation);
  mocks.review.mockReset().mockResolvedValue({ success: true });
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router.dispose(); host.remove(); });
async function start() {
  router = createMemoryRouter([{ path: "/admin/recommendations/:id", element: <RecommendationReview /> }], { initialEntries: ["/admin/recommendations/rec"] });
  await act(async () => root.render(<RouterProvider router={router} />));
}
async function click(text: string) {
  const button = [...host.querySelectorAll("button")].find(b => b.textContent?.includes(text));
  if (!button) throw new Error(`Missing button ${text}`);
  await act(async () => button.click());
}
it("renders missing snapshot honestly and stored identity", async () => {
  await start(); expect(host.textContent).toContain("Persisted Teacher");
  expect(host.textContent).toContain("No performance snapshot recorded");
});
it("missing recommendation does not display fabricated content", async () => {
  mocks.load.mockResolvedValue(null); await start(); expect(host.textContent).toContain("Recommendation not found");
});
it("load failure displays retry", async () => {
  mocks.load.mockRejectedValue(new Error("private")); await start();
  expect(host.textContent).toContain("Could not load data"); expect(host.textContent).toContain("Retry");
  expect(host.textContent).not.toContain("private");
});
it("failed approval does not display success", async () => {
  mocks.review.mockRejectedValue(new Error("Review incomplete")); await start(); await click("Update Level");
  expect(host.textContent).toContain("Reload before retrying");
  expect(host.textContent).not.toContain("Level updated successfully");
});
it("approved screen appears only after confirmed backend review", async () => {
  await start(); await click("Update Level");
  expect(mocks.review).toHaveBeenCalledWith("rec", "approve");
  expect(host.textContent).toContain("Level updated successfully");
});
it("rejection persists through trusted backend without fake reason field", async () => {
  await start(); await click("Reject"); expect(host.querySelector("textarea")).toBeNull();
  await click("Confirm Rejection"); expect(mocks.review).toHaveBeenCalledWith("rec", "reject");
  expect(host.textContent).toContain("Recommendation rejected");
});
it("processed records cannot be approved again", async () => {
  mocks.load.mockResolvedValue({ ...recommendation, status: "Rejected" }); await start();
  expect(host.textContent).toContain("cannot be reviewed again");
  expect([...host.querySelectorAll("button")].some(b => b.textContent?.includes("Update Level"))).toBe(false);
});
it("pending request disables approval until response settles", async () => {
  let resolve: (value: { success: boolean }) => void = () => {};
  mocks.review.mockImplementation(() => new Promise<{ success: boolean }>(r => { resolve = r; }));
  await start(); await click("Update Level");
  expect([...host.querySelectorAll("button")].find(b => b.textContent?.includes("Saving"))?.disabled).toBe(true);
  await act(async () => resolve({ success: true }));
});

it("late approval response cannot show success for a different recommendation route", async () => {
  let resolve: (value: { success: boolean }) => void = () => {};
  mocks.review.mockImplementation(() => new Promise<{ success: boolean }>(r => { resolve = r; }));
  await start(); await click("Update Level");
  mocks.load.mockResolvedValue({ ...recommendation, id: "other", studentName: "Other Student" });
  await act(async () => { await router.navigate("/admin/recommendations/other"); });
  await act(async () => resolve({ success: true }));
  expect(host.textContent).toContain("Other Student");
  expect(host.textContent).not.toContain("Level updated successfully");
});
