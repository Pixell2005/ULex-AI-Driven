import { useCallback, useEffect, useState } from "react";
import { supabase } from "./supabase";

export interface AdminProfileRow {
  id: string; name: string; email: string; role: string; status: string;
  nim: string | null; phone: string | null; cefr_level: string | null; created_at: string;
}
export interface AdminClassRow {
  id: string; name: string; teacher_id: string | null; status: string;
}
export interface EnrollmentRow { student_id: string; class_id: string }
export interface CompletedSession {
  id: string; student_id: string; skill: string; score: number; created_at: string;
}
export interface CefrLevel { code: string; label: string; tier: string; description: string | null }
export interface RecommendationRow {
  id: string; student_id: string; teacher_id: string; current_level: string;
  recommended_level: string; reason: string; status: string;
  performance_snapshot: unknown; trend_note: string | null; created_at: string;
}
export interface Recommendation extends RecommendationRow {
  studentName: string; teacherName: string; currentLevel: string; recommendedLevel: string;
  date: string; performance: Record<string, number>; trend: string;
  rejectionReason?: string;
}
const PROFILE_COLUMNS = "id,name,email,role,status,nim,phone,cefr_level,created_at";
export const recommendationColumns = "id,student_id,teacher_id,current_level,recommended_level,reason,status,performance_snapshot,trend_note,created_at";

/** Paginate to avoid silently truncating metrics at Supabase's row limit. */
export async function readAdminRows<T>(table: string, columns: string, filters: Record<string, string> = {}, completed = false): Promise<T[]> {
  const rows: T[] = [];
  for (let offset = 0; ; offset += 500) {
    let query = supabase.from(table).select(columns);
    for (const [column, value] of Object.entries(filters)) query = query.eq(column, value);
    if (completed) query = query.not("score", "is", null);
    query = query.order(table === "cefr_levels" ? "code" : table === "class_students" ? "class_id" : "id");
    if (table === "class_students") query = query.order("student_id");
    const { data, error } = await query.range(offset, offset + 499);
    if (error) throw new Error(`Could not load ${table}. Please retry.`);
    const page = (data ?? []) as T[];
    rows.push(...page);
    if (page.length < 500) return rows;
  }
}
export const formatAdminDate = (iso: string) => new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
export const averageScore = (sessions: CompletedSession[]): number | null => sessions.length
  ? Math.round(sessions.reduce((total, row) => total + row.score, 0) / sessions.length) : null;

export function recommendationView(row: RecommendationRow, profiles: Pick<AdminProfileRow, "id" | "name">[]): Recommendation {
  const performance: Record<string, number> = {};
  if (row.performance_snapshot && typeof row.performance_snapshot === "object" && !Array.isArray(row.performance_snapshot)) {
    for (const [skill, score] of Object.entries(row.performance_snapshot)) {
      if (["listening", "speaking", "reading", "writing"].includes(skill) && typeof score === "number" && Number.isFinite(score) && score >= 0 && score <= 100) performance[skill] = score;
    }
  }
  return { ...row, studentName: profiles.find(p => p.id === row.student_id)?.name ?? "—",
    teacherName: profiles.find(p => p.id === row.teacher_id)?.name ?? "—",
    currentLevel: row.current_level, recommendedLevel: row.recommended_level,
    date: formatAdminDate(row.created_at), performance, trend: row.trend_note ?? "—" };
}
export async function loadAdminRecommendations(): Promise<Recommendation[]> {
  const [rows, profiles] = await Promise.all([
    readAdminRows<RecommendationRow>("level_recommendations", recommendationColumns),
    readAdminRows<Pick<AdminProfileRow, "id" | "name">>("profiles", "id,name"),
  ]);
  return rows.map(row => recommendationView(row, profiles)).sort((a, b) => b.created_at.localeCompare(a.created_at));
}
export async function loadAdminRecommendation(id: string): Promise<Recommendation | null> {
  const rows = await readAdminRows<RecommendationRow>("level_recommendations", recommendationColumns, { id });
  if (!rows[0]) return null;
  const row = rows[0];
  const [profiles, rejection] = await Promise.all([
    readAdminRows<Pick<AdminProfileRow, "id" | "name">>("profiles", "id,name"),
    row.status === "Rejected"
      ? supabase.from("level_recommendation_rejections").select("reason").eq("recommendation_id", id).maybeSingle()
      : null,
  ]);
  if (rejection?.error) throw new Error("Could not load the rejection reason. Please retry.");
  return { ...recommendationView(row, profiles), rejectionReason: rejection?.data?.reason };
}
export async function loadAdminStudents() {
  const [profiles, enrollments, classes, sessions] = await Promise.all([
    readAdminRows<AdminProfileRow>("profiles", PROFILE_COLUMNS, { role: "student" }),
    readAdminRows<EnrollmentRow>("class_students", "student_id,class_id"),
    readAdminRows<AdminClassRow>("classes", "id,name,teacher_id,status"),
    readAdminRows<CompletedSession>("practice_sessions", "id,student_id,skill,score,created_at", {}, true),
  ]);
  return profiles.map(profile => {
    const classIds = enrollments.filter(e => e.student_id === profile.id).map(e => e.class_id);
    const completed = sessions.filter(s => s.student_id === profile.id);
    return { ...profile, level: profile.cefr_level ?? "—",
      class: classes.filter(c => classIds.includes(c.id)).map(c => c.name).join(", ") || "—",
      practices: completed.length, average: averageScore(completed) };
  }).sort((a, b) => a.name.localeCompare(b.name));
}
export async function loadAdminDashboard() {
  const [profiles, classes, registrations, recommendations, materials, sessions] = await Promise.all([
    readAdminRows<Pick<AdminProfileRow, "id" | "role">>("profiles", "id,role"),
    readAdminRows<AdminClassRow>("classes", "id,name,teacher_id,status"),
    readAdminRows<{ id: string; name: string; status: string; created_at: string }>("registrations", "id,name,status,created_at"),
    loadAdminRecommendations(), readAdminRows<{ id: string }>("materials", "id"),
    readAdminRows<CompletedSession>("practice_sessions", "id,student_id,skill,score,created_at", {}, true),
  ]);
  const weekStart = new Date();
  weekStart.setHours(0, 0, 0, 0);
  weekStart.setDate(weekStart.getDate() - ((weekStart.getDay() + 6) % 7));
  return { students: profiles.filter(p => p.role === "student").length,
    teachers: profiles.filter(p => p.role === "teacher").length,
    activeClasses: classes.filter(c => c.status === "Active").length,
    pendingRegs: registrations.filter(r => r.status === "Pending").length,
    registrations: registrations.sort((a, b) => b.created_at.localeCompare(a.created_at)).slice(0, 3),
    recommendations: recommendations.filter(r => r.status === "Pending"), materials: materials.length,
    completed: sessions.length, average: averageScore(sessions),
    activeThisWeek: new Set(sessions.filter(s => new Date(s.created_at) >= weekStart && profiles.some(p => p.id === s.student_id && p.role === "student")).map(s => s.student_id)).size };
}
export async function loadAdminLevels() {
  const [levels, students] = await Promise.all([
    readAdminRows<CefrLevel>("cefr_levels", "code,label,tier,description"),
    readAdminRows<{ cefr_level: string | null }>("profiles", "id,cefr_level", { role: "student" }),
  ]);
  return { levels, students };
}
export async function loadAdminProfile(id: string) {
  return (await readAdminRows<AdminProfileRow>("profiles", PROFILE_COLUMNS, { id, role: "admin" }))[0] ?? null;
}

export function useAdminData<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const reload = useCallback(() => setRevision(n => n + 1), []);
  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(""); setData(null);
    load().then(value => { if (!cancelled) setData(value); })
      .catch(() => { if (!cancelled) setError("Could not load data. Please retry."); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [load, revision]);
  return { data, error, loading, reload };
}
