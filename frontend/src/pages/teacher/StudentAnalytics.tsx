import { averageScore, hasScore } from "../../lib/scores";
import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, Star, AlertCircle, Loader2 } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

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
const skillColors: Record<string, string> = { Listening: "#3B82F6", Speaking: "#8368CA", Reading: "#10B981", Writing: "#9A8710" };
const skillBgs: Record<string, string> = { Listening: "bg-listen-bg text-listen", Speaking: "bg-speak-bg text-speak", Reading: "bg-read-bg text-read", Writing: "bg-write-bg text-write" };
const avg = averageScore;
const capitalize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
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
    if (!user?.id || !id) return;

    async function load() {
      setLoading(true);
      setError("");

      // 1. Verify teacher teaches a class this student is in
      const { data: teacherClasses } = await supabase
        .from("classes")
        .select("id")
        .eq("teacher_id", user!.id);

      if (!teacherClasses || teacherClasses.length === 0) {
        setError("You have no assigned classes.");
        setLoading(false);
        return;
      }

      const classIds = teacherClasses.map((c) => c.id);

      const { data: enrollment } = await supabase
        .from("class_students")
        .select("student_id")
        .eq("student_id", id!)
        .in("class_id", classIds)
        .limit(1);

      if (!enrollment || enrollment.length === 0) {
        setError("Student not found in your classes.");
        setLoading(false);
        return;
      }

      // 2. Fetch student profile
      const { data: prof } = await supabase
        .from("profiles")
        .select("id, name, email, cefr_level, status")
        .eq("id", id!)
        .maybeSingle();

      if (!prof) {
        setError("Student profile not found.");
        setLoading(false);
        return;
      }

      setStudent({
        id: prof.id,
        name: prof.name,
        email: prof.email,
        level: prof.cefr_level,
        status: prof.status,
      });

      // 3. Fetch completed practice_sessions
      const { data: sessData } = await supabase
        .from("practice_sessions")
        .select("skill, score, created_at, strengths, improvements, cefr_level_at_session, score_breakdown, duration_seconds")
        .eq("student_id", id!)
        .not("score", "is", null)
        .order("created_at", { ascending: false });

      setSessions((sessData ?? []).filter(hasScore) as SessionRow[]);
      setLoading(false);
    }

    load();
  }, [user?.id, id]);

  // ── Render: loading / error ─────────────────────────────────────────────────

  if (loading) {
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
        <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-3">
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

  // Weekly trend (ascending)
  const sorted = [...sessions].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
  const weekMap = new Map<string, number[]>();
  for (const r of sorted) {
    const d = new Date(r.created_at);
    const ws = new Date(d);
    ws.setDate(d.getDate() - d.getDay());
    const label = ws.toLocaleDateString("en-US", { month: "short", day: "numeric" });
    if (!weekMap.has(label)) weekMap.set(label, []);
    weekMap.get(label)!.push(r.score);
  }
  const trend = [...weekMap.entries()].map(([week, scores]) => ({ week, score: avg(scores) }));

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
              <Line type="monotone" dataKey="score" stroke="#2C0B78" strokeWidth={2.5} dot={{ r: 4, fill: "#2C0B78", strokeWidth: 0 }} />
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
        </div>
      </div>
    </div>
  );
}
