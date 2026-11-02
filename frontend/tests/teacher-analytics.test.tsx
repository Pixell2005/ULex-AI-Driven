import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

const db = vi.hoisted(() => ({
  rows: {} as Record<string, any>, failed: "", rejected: "", deferred: "",
  release: undefined as undefined | (() => void), calls: [] as string[], chart: [] as any[],
}));
vi.mock("../src/lib/supabase", () => ({ supabase: { from(table: string) {
  db.calls.push(table);
  const q: any = {};
  for (const method of ["select", "eq", "in", "not", "order", "limit"]) q[method] = () => q;
  const result = async () => {
    if (db.deferred === table) await new Promise<void>(resolve => { db.release = resolve; });
    if (db.rejected === table) throw new Error("PRIVATE_TRANSPORT_ERROR");
    return { data: db.failed === table ? null : db.rows[table], error: db.failed === table ? { message: "PRIVATE_DB_ERROR" } : null };
  };
  q.maybeSingle = result;
  q.then = (resolve: any, reject: any) => result().then(resolve, reject);
  return q;
} } }));
vi.mock("../src/context/AppContext", () => ({ useApp: () => ({ user: { id: "teacher" } }) }));
vi.mock("recharts", () => {
  const box = ({ children }: any) => <div>{children}</div>;
  return { ResponsiveContainer: box, LineChart: ({ children, data }: any) => { db.chart = data; return <div>{children}</div>; },
    Line: () => null, XAxis: () => null, YAxis: () => null, CartesianGrid: () => null, Tooltip: () => null };
});
import StudentAnalytics, { weeklyTrend } from "../src/pages/teacher/StudentAnalytics";

let root: Root, host: HTMLDivElement, router: ReturnType<typeof createMemoryRouter>;
const student = { id: "student", name: "Synthetic Student", email: "fixture@example.invalid", cefr_level: "C2", status: "Active" };
const localDate = (year: number, month: number, day: number) => new Date(year, month - 1, day, 12).toISOString();
const session = (score: number | null, created_at = localDate(2026, 10, 30)) => ({ score, created_at, skill: "reading", strengths: [], improvements: [], cefr_level_at_session: "C2", score_breakdown: {}, duration_seconds: 60 });

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  db.rows = { classes: [{ id: "class" }], class_students: [{ student_id: "student" }], profiles: student, practice_sessions: [] };
  db.failed = ""; db.rejected = ""; db.deferred = ""; db.release = undefined; db.calls = []; db.chart = [];
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); router?.dispose(); host.remove(); });
async function mount() {
  router = createMemoryRouter([{ path: "/teacher/students/:id", element: <StudentAnalytics /> }], { initialEntries: ["/teacher/students/student"] });
  await act(async () => root.render(<RouterProvider router={router} />));
}

it.each([
  ["classes", "Could not load assigned classes"],
  ["class_students", "Could not verify student enrollment"],
  ["profiles", "Could not load the student profile"],
  ["practice_sessions", "Could not load practice sessions"],
])("reports %s query error without a false empty or not-found result", async (table, message) => {
  db.failed = table;
  await mount();
  expect(host.querySelector('[role="alert"]')?.textContent).toContain(message);
  expect(host.textContent).not.toMatch(/No completed practice|not found|no assigned classes|PRIVATE/);
  expect(host.textContent).not.toContain("Synthetic Student");
  expect(db.calls.at(-1)).toBe(table);
});

it("catches a rejected transport and leaves loading with a safe error", async () => {
  db.rejected = "practice_sessions";
  await mount();
  expect(host.textContent).toContain("Could not load student analytics");
  expect(host.textContent).not.toMatch(/Loading|No completed|PRIVATE/);
});

it("shows genuine empty sessions only after successful reads", async () => {
  await mount();
  expect(host.textContent).toContain("Synthetic Student");
  expect(host.textContent).toContain("No completed practice sessions yet.");
  expect(host.textContent).toContain("\u2014");
  expect(host.textContent).not.toMatch(/\u00e2(?:\u20ac|\u201d)/);
  expect(host.querySelector('[role="alert"]')).toBeNull();
});

it.each([
  ["classes", [], "You have no assigned classes."],
  ["class_students", [], "Student not found in your classes."],
  ["profiles", null, "Student profile not found."],
])("retains the genuine %s absence state and stops dependent queries", async (table, value, message) => {
  db.rows[table as string] = value;
  await mount();
  expect(host.textContent).toContain(message as string);
  expect(host.textContent).not.toContain("No completed practice sessions");
  expect(db.calls.at(-1)).toBe(table);
});

it("renders normal and zero scores without including unscored sessions", async () => {
  db.rows.practice_sessions = [session(80), session(0), session(null)];
  await mount();
  expect(host.textContent).toContain("40%");
  expect(host.textContent).toContain("0%");
  expect(host.textContent).toContain("Recent Practice Sessions");
  expect(host.textContent).not.toContain("No completed practice");
  expect(db.calls).toEqual(["classes", "class_students", "profiles", "practice_sessions"]);
});

it("keeps loading distinct while sessions are pending", async () => {
  db.deferred = "practice_sessions";
  await mount();
  expect(host.textContent).toContain("Loading student analytics\u2026");
  expect(host.textContent).not.toMatch(/\u00e2(?:\u20ac|\u201d)/);
  expect(host.textContent).not.toMatch(/No completed|Synthetic Student/);
  await act(async () => db.release?.());
  expect(host.textContent).toContain("No completed practice sessions");
});

it("does not let an older route response overwrite the current student's error", async () => {
  db.deferred = "practice_sessions";
  await mount();
  const release = db.release;
  db.deferred = ""; db.failed = "class_students";
  await act(async () => { await router.navigate("/teacher/students/other"); });
  expect(host.textContent).toContain("Could not verify student enrollment");
  await act(async () => release?.());
  expect(host.textContent).toContain("Could not verify student enrollment");
  expect(host.textContent).not.toContain("Synthetic Student");
});

it("does not merge equal month/day week labels from different years", () => {
  const trend = weeklyTrend([session(100, localDate(2034, 1, 8)), session(0, localDate(2023, 1, 8))]);
  expect(trend.map(w => w.weekStart)).toEqual(["2023-01-08", "2034-01-08"]);
  expect(trend.map(w => w.score)).toEqual([0, 100]);
  expect(trend[0].week).toContain("2023"); expect(trend[1].week).toContain("2034");
});

it("keeps a Sunday-start week together across New Year and splits the next Sunday", () => {
  const trend = weeklyTrend([session(100, localDate(2026, 1, 4)), session(80, localDate(2026, 1, 1)), session(0, localDate(2025, 12, 31))]);
  expect(trend.map(w => [w.weekStart, w.score])).toEqual([["2025-12-28", 40], ["2026-01-04", 100]]);
});

it("retains existing weekly rounding and does not mutate input data", () => {
  const rows = [session(81, localDate(2026, 10, 30)), session(0, localDate(2026, 10, 26))];
  const before = JSON.stringify(rows);
  expect(weeklyTrend(rows)[0].score).toBe(41);
  expect(weeklyTrend([])).toEqual([]);
  expect(JSON.stringify(rows)).toBe(before);
});

it("passes separate year-aware buckets to the rendered chart", async () => {
  db.rows.practice_sessions = [session(100, localDate(2034, 1, 8)), session(0, localDate(2023, 1, 8))];
  await mount();
  expect(host.textContent).toContain("Performance Over Time");
  expect(db.chart.map(w => [w.weekStart, w.score])).toEqual([["2023-01-08", 0], ["2034-01-08", 100]]);
});
