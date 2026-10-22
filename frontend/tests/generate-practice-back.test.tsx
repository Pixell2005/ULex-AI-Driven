import { StrictMode, act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
const api = vi.hoisted(() => ({ generate: vi.fn(), audio: vi.fn(), transcribe: vi.fn(), fresh: vi.fn(), pending: vi.fn(), abandon: vi.fn() }));
vi.mock("../src/lib/backend", () => ({ generateExercise: api.generate, generateSessionAudio: api.audio, transcribeAudio: api.transcribe }));
vi.mock("../src/lib/speaking-pending", () => ({ freshSpeakingAction: api.fresh, getPendingSpeaking: api.pending, abandonSpeaking: api.abandon }));
import GeneratePractice from "../src/pages/student/GeneratePractice";
let host: HTMLDivElement, root: Root, router: ReturnType<typeof createMemoryRouter>;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.clearAllMocks();
  vi.stubGlobal("fetch", vi.fn(() => { throw new Error("Unexpected network call"); }));
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router.dispose(); host.remove(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
async function mount(skill: string) {
  router = createMemoryRouter([
    { path: "/student/practice/:chapterId/:materialId", element: <div>Select skill</div> },
    { path: "/student/practice/:chapterId/:materialId/generate", element: <GeneratePractice /> },
    { path: "/student/practice/:chapterId/:materialId/exercise", element: <div>Exercise destination</div> },
  ], { initialEntries: ["/student/practice/chapter/material", { pathname: "/student/practice/chapter/material/generate", state: { skill, materialTitle: "Selected material", chapterTitle: "Selected chapter" } }] });
  await act(async () => { root.render(<StrictMode><RouterProvider router={router} /></StrictMode>); });
}
function button(text: string) { return [...host.querySelectorAll("button")].find(b => b.textContent?.trim() === text)!; }
function passive() { for (const spy of Object.values(api)) expect(spy).not.toHaveBeenCalled(); expect(fetch).not.toHaveBeenCalled(); }
for (const skill of ["reading", "listening", "speaking", "writing"]) {
  it(`${skill}: StrictMode Back returns to selection without API work or extra actions`, async () => {
    await mount(skill);
    expect(host.textContent).toContain("Ready to start"); expect(button("Back").type).toBe("button"); passive();
    const uuid = vi.spyOn(crypto, "randomUUID");
    await act(async () => button("Back").click());
    expect(router.state.location.pathname).toBe("/student/practice/chapter/material");
    expect(host.textContent).toBe("Select skill"); expect(uuid).not.toHaveBeenCalled(); passive();
  });
  it(`${skill}: Start Practice keeps its existing destination and action state`, async () => {
    await mount(skill); await act(async () => button("Start Practice").click());
    expect(router.state.location.pathname).toBe("/student/practice/chapter/material/exercise");
    expect(router.state.location.search).toBe(skill === "speaking" ? "?skill=speaking" : "");
    expect(router.state.location.state).toEqual({ skill, materialTitle: "Selected material", chapterTitle: "Selected chapter", practiceActionId: expect.stringMatching(/^[0-9a-f-]{36}$/) });
    passive();
  });
}
