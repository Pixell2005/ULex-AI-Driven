vi.mock("../src/lib/speaking-pending",()=>({getPendingSpeaking:vi.fn(async()=>null),evaluateResumedSpeaking:vi.fn(),startNewSpeaking:vi.fn(async(_m,_s,action)=>action),freshSpeakingAction:()=>{const action=crypto.randomUUID();return async()=>action;},abandonSpeaking:vi.fn(async()=>{})}));
// Regression tests for the former F10/F12/F13 reproducers.
import { act, StrictMode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
const api = vi.hoisted(() => ({ generate: vi.fn(), reset: vi.fn() }));
vi.mock("../src/lib/backend", () => ({ generateExercise: api.generate, evaluateExercise: vi.fn(), transcribeAudio: vi.fn(), generateTTS: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: { auth: { resetPasswordForEmail: api.reset } } }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "fixture", level: "B1" } }) }));
import Exercise from "../src/pages/student/Exercise";
import GeneratePractice from "../src/pages/student/GeneratePractice";
import ForgotPassword from "../src/pages/auth/ForgotPassword";
let host: HTMLDivElement;
let root: Root;
let router: ReturnType<typeof createMemoryRouter>;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  api.generate.mockReset().mockRejectedValue(new Error("Offline fixture: no AI request"));
  api.reset.mockReset().mockResolvedValue({error:null});
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => {
  await act(async () => root.unmount()); router.dispose(); host.remove(); vi.useRealTimers();
});
async function render(element: React.ReactNode, path: string, entry: string) {
  router = createMemoryRouter([{ path, element }], { initialEntries: [entry] });
  await act(async () => root.render(<StrictMode><RouterProvider router={router} /></StrictMode>));
}
it("one generation invocation on one development StrictMode mount (F12 fixed)", async () => {
  await render(<Exercise />, "/student/practice/:chapterId/:materialId/exercise", "/student/practice/chapter/material/exercise");
  expect(api.generate).toHaveBeenCalledTimes(1);
});
it("configuration is ready without claiming exercise generation", async () => {
  vi.useFakeTimers();
  await render(<GeneratePractice />, "/student/practice/:chapterId/:materialId/generate", "/student/practice/chapter/material/generate");
  await act(async () => vi.advanceTimersByTime(3200));
  expect(host.textContent).toContain("Ready to start");
  expect(host.textContent).not.toContain("Practice Ready");
  expect(api.generate).not.toHaveBeenCalled();
});
it("empty reset submission never claims success", async () => {
  await render(<ForgotPassword />, "/forgot-password", "/forgot-password");
  await act(async () => host.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
  expect(host.textContent).toContain("Enter a valid email address");
  expect(host.textContent).not.toContain("Check your email");
  expect(api.reset).not.toHaveBeenCalled();
});
