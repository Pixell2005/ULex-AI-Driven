import { averageScore, hasScore } from "../../lib/scores";
import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, Star, AlertCircle, Loader2 } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import CompletedAIReviews from "./CompletedAIReviews";

// ── Types ─────────────────────────────────────────────────────────────────────

interface StudentInfo {
  id: string;
  name: string;
  email: string;
  level: string | null;
  status: string;
}

interface SessionRow {
  skill: string;
  score: number;
  created_at: string;
  strengths: string[] | null;
  improvements: string[] | null;
  cefr_level_at_session: string | null;
  score_breakdown: Record<string, number> | null;
  duration_seconds: number | null;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const scoreColor = (s: number) => s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";
const skillColors: Record<string, string> = { Listening: "#a5a5d2", Speaking: "#cc9eae", Reading: "#9abcaa", Writing: "#debb78" };
const skillBgs: Record<string, string> = { Listening: "bg-listen-bg text-listen", Speaking: "bg-speak-bg text-speak", Reading: "bg-read-bg text-read", Writing: "bg-write-bg text-write" };
const avg = averageScore;
const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

interface RecommendationHistoryRow {
  id: string;
  current_level: string;
  recommended_level: string;
  status: string;
  created_at: string;
  level_recommendation_rejections: { reason: string } | { reason: string }[] | null;
}

function RecommendationHistory({ studentId, teacherId }: { studentId: string; teacherId: string }) {
  const [rows, setRows] = useState<RecommendationHistoryRow[] | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    async function load() {
      setError(false);
      setRows(null);
      const history: RecommendationHistoryRow[] = [];
      const pageSize = 100;
      try {
        for (let offset = 0; active; offset += pageSize) {
          const { data, error: queryError } = await supabase
            .from("level_recommendations")
            .select("id,current_level,recommended_level,status,created_at,level_recommendation_rejections(reason)")
            .eq("student_id", studentId)
            .eq("teacher_id", teacherId)
            .order("created_at", { ascending: false })
            .order("id", { ascending: false })
            .range(offset, offset + pageSize - 1);
          if (!active) return;
          if (queryError || !data) throw new Error("Could not load recommendation history.");
          history.push(...data);
          if (data.length < pageSize) {
            setRows(history);
            return;
          }
        }
      } catch {
        if (active) setError(true);
      }
    }
    void load();
    return () => { active = false; };
  }, [studentId, teacherId, attempt]);

  return (
    <div className="mt-5 border-t border-brand-100 pt-4">
      <h3 className="text-sm font-700 text-gray-900">Recommendation history</h3>
      {error ? (
        <p role="alert" className="mt-2 text-sm text-gray-600">
          Could not load recommendation history.{" "}
          <button className="font-600 text-brand-700 underline" onClick={() => setAttempt((value) => value + 1)}>Retry</button>
        </p>
      ) : rows === null ? (
        <p role="status" className="mt-2 text-sm text-gray-500">Loading recommendations…</p>
      ) : rows.length === 0 ? (
        <p className="mt-2 text-sm text-gray-500">You have not submitted a recommendation for this student.</p>
      ) : (
        <ul className="mt-2 space-y-2">
          {rows.map((row) => {
            const rejection = row.level_recommendation_rejections;
            const reason = Array.isArray(rejection) ? rejection[0]?.reason : rejection?.reason;
            return (
              <li key={row.id} className="rounded-xl border border-brand-100 bg-white px-3 py-2.5 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-600 text-gray-900">{row.current_level} → {row.recommended_level}</span>
                  <span className="font-600 text-brand-700">{row.status}</span>
                </div>
                <p className="text-xs text-gray-500">{fmtDate(row.created_at)}</p>
                {row.status === "Rejected" && reason && (
                  <div className="mt-2">
                    <p className="font-600 text-gray-700">Admin's rejection reason</p>
                    <p className="whitespace-pre-wrap break-words text-gray-700">{reason}</p>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

export function weeklyTrend(sessions: Pick<SessionRow, "created_at" | "score">[]) {
  // Retain the existing Sunday-start week in the viewer's local calendar.
  // Its full start date is the identity, including across December/January.
  const weeks = new Map<string, { start: Date; scores: number[] }>();
  for (const row of sessions) {
    const start = new Date(row.created_at);
    start.setHours(0, 0, 0, 0);
    start.setDate(start.getDate() - start.getDay());
    const key = `${start.getFullYear()}-${String(start.getMonth() + 1).padStart(2, "0")}-${String(start.getDate()).padStart(2, "0")}`;
    if (!weeks.has(key)) weeks.set(key, { start, scores: [] });
    weeks.get(key)!.scores.push(row.score);
  }
  return [...weeks.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([weekStart, { start, scores }]) => ({
    weekStart,
    week: start.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }),
    score: avg(scores),
  }));
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function StudentAnalytics() {
  const { id } = useParams<{ id: string }>();
  const { user } = useApp();
  const navigate = useNavigate();

  const [student, setStudent] = useState<StudentInfo | null>(null);
  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function load() {
      setLoading(true);
      setError("");
      setStudent(null);
      setSessions([]);
      if (!user?.id || !id) {
        setError("Student analytics is unavailable. Please sign in and select a student.");
        setLoading(false);
        return;
      }

      try {
        // 1. Verify teacher teaches a class this student is in
        const { data: teacherClasses, error: classesError } = await supabase
          .from("classes")
          .select("id")
          .eq("teacher_id", user!.id);

        if (!active) return;
        if (classesError || !Array.isArray(teacherClasses)) {
          setError("Could not load assigned classes. Please refresh.");
          return;
        }

        if (!teacherClasses || teacherClasses.length === 0) {
          setError("You have no assigned classes.");
          return;
        }

        const classIds = teacherClasses.map((c) => c.id);

        const { data: enrollment, error: enrollmentError } = await supabase
          .from("class_students")
          .select("student_id")
          .eq("student_id", id!)
          .in("class_id", classIds)
          .limit(1);

        if (!active) return;
        if (enrollmentError || !Array.isArray(enrollment)) {
          setError("Could not verify student enrollment. Please refresh.");
          return;
        }

        if (!enrollment || enrollment.length === 0) {
          setError("Student not found in your classes.");
          return;
        }

        // 2. Fetch student profile
        const { data: prof, error: profileError } = await supabase
          .from("profiles")
          .select("id, name, email, cefr_level, status")
          .eq("id", id!)
          .maybeSingle();

        if (!active) return;
        if (profileError) {
          setError("Could not load the student profile. Please refresh.");
          return;
        }

        if (!prof) {
          setError("Student profile not found.");
          return;
        }

        const loadedStudent = {
          id: prof.id,
          name: prof.name,
          email: prof.email,
          level: prof.cefr_level,
          status: prof.status,
        };

        // 3. Fetch completed practice_sessions
        const { data: sessData, error: sessionsError } = await supabase
          .from("practice_sessions")
          .select("skill, score, created_at, strengths, improvements, cefr_level_at_session, score_breakdown, duration_seconds")
          .eq("student_id", id!)
          .not("score", "is", null)
          .order("created_at", { ascending: false });

        if (!active) return;
        if (sessionsError || !Array.isArray(sessData)) {
          setError("Could not load practice sessions. Please refresh.");
          return;
        }

        setStudent(loadedStudent);
        setSessions(sessData.filter(hasScore) as SessionRow[]);
      } catch {
        if (active) setError("Could not load student analytics. Please refresh.");
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => { active = false; };
  }, [user?.id, id]);

  // ── Render: loading / error ─────────────────────────────────────────────────

  if (loading || (!error && student !== null && student.id !== id)) {
    return (
      <div className="p-6 lg:p-8 max-w-3xl mx-auto">
        <div className="flex flex-col items-center gap-3 py-16">
          <Loader2 size={28} className="animate-spin text-brand-500" />
          <p className="text-sm text-gray-400">Loading student analytics…</p>
        </div>
      </div>
    );
  }

  if (error || !student) {
    return (
      <div className="p-6 lg:p-8 max-w-3xl mx-auto space-y-5">
        <button onClick={() => navigate("/teacher/students")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
          <ArrowLeft size={16} /> Back to Students
        </button>
        <div role="alert" className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-3">
          <AlertCircle size={18} className="text-red-500 flex-shrink-0 mt-0.5" />
          <p className="font-600 text-red-700 text-sm">{error || "Student not found."}</p>
        </div>
      </div>
    );
  }

  // ── Computed metrics ────────────────────────────────────────────────────────

  const avgScore = avg(sessions.map((s) => s.score));

  // Skill averages
  const skillScores: Record<string, number[]> = { listening: [], speaking: [], reading: [], writing: [] };
  for (const s of sessions) {
    if (skillScores[s.skill]) skillScores[s.skill].push(s.score);
  }
  const skills: Record<string, number | null> = {};
  for (const k of Object.keys(skillScores)) skills[k] = avg(skillScores[k]);

  const trend = weeklyTrend(sessions);

  // Aggregate areas to improve from recent sessions
  const improvementCounts: Record<string, number> = {};
  for (const s of sessions.slice(0, 10)) {
    for (const imp of s.improvements ?? []) {
      improvementCounts[imp] = (improvementCounts[imp] ?? 0) + 1;
    }
  }
  const areasToImprove = Object.entries(improvementCounts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([area]) => area);

  // Recent 5 sessions
  const recentPractices = sessions.slice(0, 5);

  const s = student;
  const initials = s.name.split(" ").map((w) => w[0]).join("");

  return (
    <div className="p-6 lg:p-8 max-w-3xl mx-auto space-y-6">
      <button onClick={() => navigate("/teacher/students")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} /> Back to Students
      </button>

      {/* Header */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-start justify-between mb-5">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-brand-100 flex items-center justify-center text-brand-700 text-lg font-700">
              {initials}
            </div>
            <div>
              <h1 className="text-xl font-800 text-gray-900">{s.name}</h1>
              <p className="text-sm text-gray-500">{s.email}</p>
            </div>
          </div>
          {s.status === "Needs Attention" && (
            <div className="flex items-center gap-1.5 text-xs font-600 text-danger bg-danger-bg px-2.5 py-1.5 rounded-full border border-danger/20">
              <AlertCircle size={12} /> Needs Attention
            </div>
          )}
        </div>

        <div className="grid grid-cols-3 gap-3">
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Level</p>
            <p className="font-800 text-gray-900">{s.level ?? "—"}</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Avg Score</p>
            <p className={`font-800 ${avgScore != null ? scoreColor(avgScore) : "text-gray-400"}`}>
              {avgScore != null ? `${avgScore}%` : "—"}
            </p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Sessions</p>
            <p className="font-800 text-gray-900">{sessions.length > 0 ? sessions.length : "—"}</p>
          </div>
        </div>
      </div>

      {/* Skill performance */}
      {Object.values(skills).some((v) => v != null) && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h2 className="font-700 text-gray-900 mb-4">Skill Performance</h2>
          <div className="grid grid-cols-2 gap-3">
            {Object.entries(skills).map(([skill, score]) => {
              const label = capitalize(skill);
              return (
                <div key={skill} className="flex items-center gap-3 p-3 bg-gray-50 rounded-xl">
                  <span className={`text-xs font-700 px-2 py-1 rounded-lg ${skillBgs[label] ?? "bg-gray-100 text-gray-600"}`}>
                    {label[0]}
                  </span>
                  <div className="flex-1">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-xs text-gray-600">{label}</span>
                      <span className={`text-xs font-700 ${score != null ? scoreColor(score) : "text-gray-400"}`}>
                        {score != null ? `${score}%` : "—"}
                      </span>
                    </div>
                    <div className="h-1.5 bg-gray-200 rounded-full overflow-hidden">
                      <div className="h-full rounded-full" style={{ width: `${score ?? 0}%`, backgroundColor: skillColors[label] ?? "#9CA3AF" }} />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Trend chart */}
      {trend.length > 1 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h2 className="font-700 text-gray-900 mb-4">Performance Over Time</h2>
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={trend} margin={{ top: 4, right: 4, left: -25, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#EDE8F6" />
              <XAxis dataKey="week" tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={{ borderRadius: "10px", border: "1px solid #E2D9F0", fontSize: "12px" }} />
              <Line type="monotone" dataKey="score" stroke="var(--color-brand-600)" strokeWidth={2.5} dot={{ r: 4, fill: "var(--color-brand-600)", strokeWidth: 0 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Recent practices */}
      {recentPractices.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h2 className="font-700 text-gray-900 mb-4">Recent Practice Sessions</h2>
          <div className="space-y-2">
            {recentPractices.map((p, i) => {
              const label = capitalize(p.skill);
              return (
                <div key={i} className="flex items-center gap-3 py-2 border-b border-gray-50 last:border-0">
                  <span className={`text-xs font-700 px-2 py-1 rounded-lg ${skillBgs[label] ?? "bg-gray-100 text-gray-600"}`}>{label[0]}</span>
                  <div className="flex-1">
                    <p className="text-sm text-gray-700">{label}</p>
                    <p className="text-xs text-gray-400">{fmtDate(p.created_at)}</p>
                  </div>
                  <span className={`text-sm font-700 ${scoreColor(p.score)}`}>{p.score}%</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <CompletedAIReviews key={user?.id + ":" + s.id} studentId={s.id} />

      {/* Areas to improve */}
      {areasToImprove.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h2 className="font-700 text-gray-900 mb-3">Common Areas to Improve</h2>
          <div className="space-y-2">
            {areasToImprove.map((a) => (
              <div key={a} className="flex items-center gap-2.5 text-sm text-gray-600">
                <div className="w-1.5 h-1.5 rounded-full bg-warning flex-shrink-0" />
                {a}
              </div>
            ))}
          </div>
        </div>
      )}

      {sessions.length === 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <p className="text-sm text-gray-400">No completed practice sessions yet.</p>
        </div>
      )}

      {/* Recommend level */}
      <div className="bg-brand-50 border border-brand-100 rounded-2xl p-5 flex items-start gap-4">
        <Star size={20} className="text-brand-600 flex-shrink-0 mt-0.5" />
        <div className="flex-1">
          <p className="font-700 text-brand-700 mb-1">Level Recommendation</p>
          <p className="text-sm text-brand-600 mb-3">If this student is ready for a level change, you can submit a recommendation for admin review.</p>
          <button
            onClick={() => navigate(`/teacher/students/${s.id}/recommend`)}
            className="text-sm font-600 bg-brand-600 text-white px-4 py-2 rounded-xl hover:bg-brand-700 transition-colors"
          >
            Submit Level Recommendation
          </button>
          {user?.id && <RecommendationHistory key={s.id} studentId={s.id} teacherId={user.id} />}
        </div>
      </div>
    </div>
  );
}
