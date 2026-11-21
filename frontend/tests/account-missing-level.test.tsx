vi.mock("../src/lib/speaking-pending",()=>({getPendingSpeaking:vi.fn(async()=>null),evaluateResumedSpeaking:vi.fn(),startNewSpeaking:vi.fn(async(_m,_s,action)=>action),freshSpeakingAction:()=>{const action=crypto.randomUUID();return async()=>action;},abandonSpeaking:vi.fn(async()=>{})}));
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
const state = vi.hoisted(() => ({ level: undefined as string | undefined, generate: vi.fn() }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "student", level: state.level } }) }));
vi.mock("../src/lib/backend", () => ({ generateExercise: state.generate, generateSessionAudio: vi.fn(), evaluateExercise: vi.fn(), transcribeAudio: vi.fn() }));
vi.mock("../src/lib/supabase", () => ({ supabase: {} }));
import Exercise from "../src/pages/student/Exercise";
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter>, sequence = 0;
beforeEach(() => { Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true }); state.level = undefined; state.generate.mockReset(); host = document.createElement("div"); document.body.append(host); root = createRoot(host); });
afterEach(async () => { await act(async () => root.unmount()); router.dispose(); host.remove(); });
async function mount() { router = createMemoryRouter([{ path: "/exercise/:materialId", element: <Exercise /> }, { path: "/student/practice", element: <p>Practice home</p> }], { initialEntries: [{ pathname: "/exercise/material", state: { skill: "reading", practiceActionId: `missing-${++sequence}` } }] }); await act(async () => root.render(<RouterProvider router={router} />)); }
it("missing Student CEFR blocks generation without guessing B1 and provides navigation", async () => {
  await mount(); expect(state.generate).not.toHaveBeenCalled(); expect(host.textContent).toContain("Your English level has not been assigned yet.");
  const back = [...host.querySelectorAll("button")].find(b => b.textContent === "Back to Practice")!;
  await act(async () => back.click()); expect(host.textContent).toContain("Practice home");
});
it("specific backend missing-level 409 is friendly even with stale frontend level", async () => {
  state.level = "B1"; state.generate.mockRejectedValue(new Error("Backend error 409: Your CEFR level must be assigned before practice.")); await mount();
  expect(host.textContent).toContain("Please contact your administrator before starting practice."); expect(host.textContent).not.toContain("Backend error 409");
});
it("unrelated 409 errors are not masked", async () => {
  state.level = "B1"; state.generate.mockRejectedValue(new Error("Backend error 409: A different conflict.")); await mount();
  expect(host.textContent).toContain("try again"); expect(host.textContent).not.toContain("level has not been assigned");
});
