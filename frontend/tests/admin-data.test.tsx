import { beforeEach, expect, it, vi } from "vitest";
const db = vi.hoisted(() => ({ tables: {} as Record<string, Record<string, unknown>[]>, failed: "", calls: [] as { table: string; columns: string; completed: boolean }[] }));
vi.mock("../src/lib/supabase", () => ({ supabase: { from: (table: string) => {
  let rows = [...(db.tables[table] ?? [])];
  const call = { table, columns: "", completed: false };
  db.calls.push(call);
  const query = {
    select(columns: string) { call.columns = columns; return query; },
    eq(column: string, value: unknown) { rows = rows.filter(r => r[column] === value); return query; },
    not(column: string, _operator: string, value: unknown) { call.completed = true; rows = rows.filter(r => r[column] !== value); return query; },
    order() { return query; },
    async range(start: number, end: number) { return { data: rows.slice(start, end + 1), error: db.failed === table ? new Error("private failure") : null }; },
  }; return query;
} } }));
import { averageScore, loadAdminDashboard, loadAdminStudents, loadAdminLevels, loadAdminRecommendation, readAdminRows, recommendationView, type RecommendationRow } from "../src/lib/admin-data";
beforeEach(() => {
  db.calls = []; db.failed = "";
  db.tables = {
    profiles: [{ id: "s1", name: "Student One", role: "student", cefr_level: "A1" }, { id: "s2", name: "Student Two", role: "student", cefr_level: null }, { id: "t", name: "Teacher", role: "teacher" }],
    classes: [{ id: "c", name: "Real Class", status: "Active" }],
    class_students: [{ student_id: "s1", class_id: "c" }],
    practice_sessions: [{ id: "done0", student_id: "s1", score: 0, created_at: new Date().toISOString() }, { id: "done100", student_id: "s1", score: 100, created_at: new Date().toISOString() }, { id: "abandoned", student_id: "s2", score: null, created_at: new Date().toISOString() }],
    registrations: [{ id: "pending", name: "Pending", status: "Pending", created_at: "2026-01-01" }, { id: "approved", name: "Approved", status: "Approved", created_at: "2026-02-01" }],
    materials: [{ id: "m" }], level_recommendations: [], cefr_levels: [{ code: "A1", label: "Beginner", tier: "Basic" }],
  };
});
it("dashboard derives real counts and ignores unfinished sessions while preserving zero scores", async () => {
  const data = await loadAdminDashboard();
  expect(data).toMatchObject({ students: 2, teachers: 1, activeClasses: 1, pendingRegs: 1, completed: 2, average: 50, materials: 1, activeThisWeek: 1 });
  expect(data.registrations[0].id).toBe("approved");
  expect(db.calls.find(c => c.table === "practice_sessions")?.completed).toBe(true);
});
it("student detail aggregates enrollment and only completed scores; missing history is honest", async () => {
  const students = await loadAdminStudents();
  expect(students[0]).toMatchObject({ level: "A1", class: "Real Class", practices: 2, average: 50 });
  expect(students[1]).toMatchObject({ level: "—", class: "—", practices: 0, average: null });
  expect(db.calls.some(c => c.table === "exercise_questions" || c.columns.includes("correct_index"))).toBe(false);
});
it("no-history dashboard returns real zero counts and null average", async () => {
  for (const table of Object.keys(db.tables)) db.tables[table] = [];
  expect(await loadAdminDashboard()).toMatchObject({ students: 0, teachers: 0, completed: 0, average: null, recommendations: [] });
});
it("loads actual CEFR label/tier columns", async () => {
  expect((await loadAdminLevels()).levels[0].label).toBe("Beginner");
  expect(db.calls.find(c => c.table === "cefr_levels")?.columns).toBe("code,label,tier,description");
});
it("pagination includes records beyond the first 500", async () => {
  db.tables.materials = Array.from({ length: 1003 }, (_, id) => ({ id: String(id) }));
  expect((await readAdminRows("materials", "id")).length).toBe(1003);
});
it("query failures reject instead of displaying fake zero metrics", async () => {
  db.failed = "profiles";
  await expect(loadAdminDashboard()).rejects.toThrow("Could not load profiles");
});
it("missing recommendation returns null without fake fallback", async () => {
  expect(await loadAdminRecommendation("missing")).toBeNull();
});
it("resolves stored names and discards unsupported or invalid snapshot values", () => {
  const row = { student_id: "s1", teacher_id: "missing", current_level: "A1", recommended_level: "A2", created_at: "2026-01-01", performance_snapshot: { reading: 0, writing: 120, speaking: "80", invented: 75 }, trend_note: null } as unknown as RecommendationRow;
  expect(recommendationView(row, [{ id: "s1", name: "Stored name" }])).toMatchObject({ studentName: "Stored name", teacherName: "—", performance: { reading: 0 }, trend: "—" });
});
it("average preserves zero and empty values", () => {
  expect(averageScore([])).toBeNull();
  expect(averageScore([{ id: "zero", student_id: "s", skill: "reading", score: 0, created_at: "" }])).toBe(0);
});
