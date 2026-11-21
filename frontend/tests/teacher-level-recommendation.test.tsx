import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const db = vi.hoisted(() => ({ level: "A2" as string | null, insert: vi.fn() }));
const levels = [
  ["A1", "Beginner"], ["A2", "Elementary"], ["B1", "Intermediate"],
  ["B2", "Upper-Intermediate"], ["C1", "Advanced"], ["C2", "Mastery"],
];
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "teacher" } }) }));
vi.mock("../src/lib/supabase", () => ({ supabase: { from(table: string) {
  const q: any = {};
  for (const method of ["select", "eq", "in", "limit", "order", "not"]) q[method] = () => q;
  const result = () => Promise.resolve({ data: ({
    classes: [{ id: "class" }], class_students: [{ student_id: "student" }],
    profiles: { id: "student", name: "Test Student", cefr_level: db.level },
    cefr_levels: levels.map(([code, name]) => ({ code, name, description: `${code} description` })),
    practice_sessions: [],
  } as Record<string, unknown>)[table], error: null });
  q.maybeSingle = result;
  q.then = (resolve: any, reject: any) => result().then(resolve, reject);
  q.insert = db.insert;
  return q;
} } }));
import LevelRecommendation from "../src/pages/teacher/LevelRecommendation";

let root: Root, host: HTMLDivElement, router: ReturnType<typeof createMemoryRouter>;
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  db.level = "A2"; db.insert.mockReset().mockResolvedValue({ error: null });
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); });
async function mount() {
  router = createMemoryRouter([{ path: "/teacher/students/:id/recommend", element: <LevelRecommendation /> }],
    { initialEntries: ["/teacher/students/student/recommend"] });
  await act(async () => root.render(<RouterProvider router={router} />));
}
const choices = () => [...host.querySelectorAll<HTMLButtonElement>('button[aria-pressed]')];

it.each(levels)("shows all six codes and names with current %s visible but disabled", async (code) => {
  db.level = code; await mount();
  expect(choices()).toHaveLength(6);
  levels.forEach(([level, name], index) => expect(choices()[index].textContent).toContain(`${level} — ${name}`));
  const current = choices().find(b => b.disabled)!;
  expect(current.textContent).toContain(`${code} —`);
  expect(current.textContent).toContain("Current level");
  await act(async () => current.click());
  expect(choices().every(b => b.getAttribute("aria-pressed") === "false")).toBe(true);
  expect(db.insert).not.toHaveBeenCalled();
});

it("keeps all six levels selectable when no level is assigned", async () => {
  db.level = null; await mount();
  expect(choices()).toHaveLength(6);
  expect(choices().some(b => b.disabled)).toBe(false);
});

it("submits the selected CEFR code through the existing recommendation contract", async () => {
  await mount();
  await act(async () => choices()[4].click());
  expect(choices()[4].getAttribute("aria-pressed")).toBe("true");
  const input = host.querySelector("textarea")!;
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(input, "Evidence-based recommendation.");
    input.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const submit = [...host.querySelectorAll("button")].find(b => b.textContent === "Submit Recommendation")!;
  await act(async () => submit.click());
  expect(db.insert).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    student_id: "student", teacher_id: "teacher", current_level: "A2", recommended_level: "C1", status: "Pending",
  }));
  expect(host.textContent).toContain("Recommendation submitted");
});
