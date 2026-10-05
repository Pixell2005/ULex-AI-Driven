import { averageScore, hasScore } from "../../lib/scores";
import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { Users, FileText, BarChart2, AlertCircle, ChevronRight, School, Loader2 } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbClass {
  id: string;
  name: string;
  description: string | null;
  capacity: number;
}

interface ClassMetrics {
  classId: string;
  studentCount: number;
  materialCount: number;
  avgScore: number | null;
  performance: { listening: number | null; speaking: number | null; reading: number | null; writing: number | null };
  needsAttention: { id: string; name: string }[];
}

interface RecentRow {
  studentName: string;
  studentId: string;
  className: string;
  initials: string;
  date: string;
  skill: string;
  score: number;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const skillBarColors = ["#3B82F6", "#8368CA", "#10B981", "#9A8710"];
const scoreColor = (s: number) => s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";
const avg = averageScore;

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

// ── Class Performance Card ────────────────────────────────────────────────────

function ClassPerformanceCard({ cls, metrics }: { cls: DbClass; metrics: ClassMetrics }) {
  const navigate = useNavigate();

  const chartData = [
    { skill: "Listen.", avg: metrics.performance.listening },
    { skill: "Speak.", avg: metrics.performance.speaking },
    { skill: "Read.", avg: metrics.performance.reading },
    { skill: "Write.", avg: metrics.performance.writing },
  ];

  return (
    <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
      <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-brand-50 flex items-center justify-center">
            <School size={15} className="text-brand-600" />
          </div>
          <div>
            <p className="font-700 text-gray-900">{cls.name}</p>
            <p className="text-xs text-gray-400">{cls.description}</p>
          </div>
        </div>
        <div className="flex items-center gap-3 text-right">
          <div>
            <p className={`text-lg font-800 ${metrics.avgScore != null ? scoreColor(metrics.avgScore) : "text-gray-400"}`}>
              {metrics.avgScore != null ? `${metrics.avgScore}%` : "—"}
            </p>
            <p className="text-xs text-gray-400">avg score</p>
          </div>
        </div>
      </div>

      <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="space-y-3">
          <div className="flex items-center bg-gray-50 rounded-xl overflow-hidden divide-x divide-gray-200">
            {[
              { val: metrics.studentCount, label: "Students", danger: false },
              { val: metrics.materialCount, label: "Materials", danger: false },
              { val: metrics.needsAttention.length, label: "At Risk", danger: metrics.needsAttention.length > 0 },
            ].map(({ val, label, danger }) => (
              <div key={label} className={`flex-1 py-3 text-center ${danger && metrics.needsAttention.length > 0 ? "bg-danger-bg" : ""}`}>
                <p className={`text-base font-800 ${danger && metrics.needsAttention.length > 0 ? "text-danger" : "text-gray-900"}`}>{val}</p>
                <p className={`text-[10px] whitespace-nowrap mt-0.5 ${danger && metrics.needsAttention.length > 0 ? "text-danger/70" : "text-gray-400"}`}>{label}</p>
              </div>
            ))}
          </div>

          <div className="space-y-2">
            {chartData.map(({ skill, avg: a }, i) => (
              <div key={skill} className="flex items-center gap-2">
                <span className="text-xs text-gray-500 w-16 flex-shrink-0">{skill}</span>
                <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: `${a ?? 0}%`, backgroundColor: skillBarColors[i] }} />
                </div>
                <span className="text-xs font-700 text-gray-700 w-8 text-right">{a != null ? `${a}%` : "—"}</span>
              </div>
            ))}
          </div>
        </div>

        <div>
          <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-2">Avg. Score by Skill</p>
          <ResponsiveContainer width="100%" height={150}>
            <BarChart data={chartData} margin={{ top: 4, right: 4, left: -30, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#EDE8F6" vertical={false} />
              <XAxis dataKey="skill" tick={{ fontSize: 10, fill: "#9CA3AF" }} axisLine={false} tickLine={false} interval={0} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{ borderRadius: "10px", border: "1px solid #E2D9F0", fontSize: "12px" }}
                formatter={(v) => [`${v}%`, "Avg score"]}
                labelFormatter={(label) => {
                  const map: Record<string, string> = { "Listen.": "Listening", "Speak.": "Speaking", "Read.": "Reading", "Write.": "Writing" };
                  return map[label as string] ?? label;
                }}
              />
              <Bar dataKey="avg" radius={[5, 5, 0, 0]}>
                {chartData.map((_, i) => (
                  <Cell key={i} fill={skillBarColors[i]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {metrics.needsAttention.length > 0 && (
        <div className="px-5 pb-4">
          <div className="flex items-center gap-1.5 mb-2">
            <AlertCircle size={12} className="text-danger" />
            <p className="text-xs font-600 text-danger">Students needing attention</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {metrics.needsAttention.map((s) => (
              <button
                key={s.id}
                onClick={() => navigate(`/teacher/students/${s.id}`)}
                className="flex items-center gap-1.5 text-xs bg-danger-bg text-danger px-2.5 py-1.5 rounded-lg border border-danger/15 hover:border-danger/40 transition-colors"
              >
                {s.name.split(" ")[0]}
                <ChevronRight size={10} />
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Main Dashboard ────────────────────────────────────────────────────────────

export default function TeacherDashboard() {
  const { user } = useApp();
  const navigate = useNavigate();
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const name = user?.name?.split(" ")[0] ?? "there";

  const [classes, setClasses] = useState<DbClass[]>([]);
  const [metricsMap, setMetricsMap] = useState<Record<string, ClassMetrics>>({});
  const [recentActivity, setRecentActivity] = useState<RecentRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user?.id) return;

    async function load() {
      setLoading(true);

      // 1. Fetch teacher's classes
      const { data: classRows } = await supabase
        .from("classes")
        .select("id, name, description, capacity")
        .eq("teacher_id", user!.id)
        .order("name");

      const dbClasses: DbClass[] = classRows ?? [];
      setClasses(dbClasses);

      if (dbClasses.length === 0) { setLoading(false); return; }

      const classIds = dbClasses.map((c) => c.id);

      // 2. Students per class
      const { data: csRows } = await supabase
        .from("class_students")
        .select("class_id, student_id, student:profiles!student_id(id, name, email, cefr_level, status)")
        .in("class_id", classIds);

      type CsRow = { class_id: string; student_id: string; student: { id: string; name: string; email: string; cefr_level: string | null; status: string } };
      const enrollments = (csRows ?? []) as unknown as CsRow[];

      // Map: classId → student[]
      const studentsByClass: Record<string, CsRow[]> = {};
      for (const e of enrollments) {
        if (!studentsByClass[e.class_id]) studentsByClass[e.class_id] = [];
        studentsByClass[e.class_id].push(e);
      }

      // 3. Material counts per class
      const { data: matRows } = await supabase
        .from("materials")
        .select("class_id")
        .in("class_id", classIds);

      const matCounts: Record<string, number> = {};
      for (const m of (matRows ?? [])) matCounts[m.class_id] = (matCounts[m.class_id] ?? 0) + 1;

      // 4. All student IDs across taught classes
      const allStudentIds = [...new Set(enrollments.map((e) => e.student_id))];

      // 5. Fetch completed practice_sessions for those students
      let sessions: { student_id: string; skill: string; score: number; created_at: string; material_id: string }[] = [];
      if (allStudentIds.length > 0) {
        const { data: sessData } = await supabase
          .from("practice_sessions")
          .select("student_id, skill, score, created_at, material_id")
          .in("student_id", allStudentIds)
          .not("score", "is", null)
          .order("created_at", { ascending: false });
        sessions = (sessData ?? []).filter(hasScore) as typeof sessions;
      }

      // Sessions by student
      const sessionsByStudent: Record<string, typeof sessions> = {};
      for (const s of sessions) {
        if (!sessionsByStudent[s.student_id]) sessionsByStudent[s.student_id] = [];
        sessionsByStudent[s.student_id].push(s);
      }

      // 6. Build metrics per class
      const mMap: Record<string, ClassMetrics> = {};
      for (const cls of dbClasses) {
        const studs = studentsByClass[cls.id] ?? [];
        const studentIds = studs.map((s) => s.student_id);
        const classSessions = sessions.filter((s) => studentIds.includes(s.student_id));

        // Per-skill averages
        const skillScores: Record<string, number[]> = { listening: [], speaking: [], reading: [], writing: [] };
        for (const s of classSessions) {
          if (skillScores[s.skill]) skillScores[s.skill].push(s.score);
        }

        const performance = {
          listening: avg(skillScores.listening),
          speaking: avg(skillScores.speaking),
          reading: avg(skillScores.reading),
          writing: avg(skillScores.writing),
        };

        // Overall avg across all sessions
        const allScores = classSessions.map((s) => s.score);
        const classAvg = avg(allScores);

        // Students needing attention: avg score < 65 with at least 1 session, or status "Needs Attention"
        const needsAttention: { id: string; name: string }[] = [];
        for (const st of studs) {
          const stSessions = sessionsByStudent[st.student_id] ?? [];
          const stAvg = avg(stSessions.map((s) => s.score));
          if (st.student.status === "Needs Attention" || (stSessions.length > 0 && stAvg != null && stAvg < 65)) {
            needsAttention.push({ id: st.student_id, name: st.student.name });
          }
        }

        mMap[cls.id] = {
          classId: cls.id,
          studentCount: studs.length,
          materialCount: matCounts[cls.id] ?? 0,
          avgScore: classAvg,
          performance,
          needsAttention,
        };
      }
      setMetricsMap(mMap);

      // 7. Build recent activity (latest 6 scored sessions from taught students)
      // Map student_id → name, className
      const studentInfo: Record<string, { name: string; className: string }> = {};
      for (const cls of dbClasses) {
        for (const st of (studentsByClass[cls.id] ?? [])) {
          studentInfo[st.student_id] = { name: st.student.name, className: cls.name };
        }
      }

      // Fetch material titles
      const matIds = [...new Set(sessions.slice(0, 20).map((s) => s.material_id))];
      let matMap: Record<string, string> = {};
      if (matIds.length > 0) {
        const { data: matData } = await supabase.from("materials").select("id, title").in("id", matIds);
        if (matData) for (const m of matData) matMap[m.id] = m.title;
      }

      const recent: RecentRow[] = sessions.slice(0, 6).map((s) => {
        const info = studentInfo[s.student_id] ?? { name: "Unknown", className: "" };
        return {
          studentName: info.name,
          studentId: s.student_id,
          className: info.className,
          initials: info.name.split(" ").map((w) => w[0]).join(""),
          date: fmtDate(s.created_at),
          skill: s.skill.charAt(0).toUpperCase() + s.skill.slice(1),
          score: s.score,
        };
      });
      setRecentActivity(recent);

      setLoading(false);
    }

    load();
  }, [user?.id]);

  // ── Aggregated stats ────────────────────────────────────────────────────────

  const totalStudents = Object.values(metricsMap).reduce((s, m) => s + m.studentCount, 0);
  const totalMaterials = Object.values(metricsMap).reduce((s, m) => s + m.materialCount, 0);
  const allScores = Object.values(metricsMap).map((m) => m.avgScore);
  const overallAvg = avg(allScores);
  const totalNeedAttention = Object.values(metricsMap).reduce((s, m) => s + m.needsAttention.length, 0);

  return (
    <div className="max-w-5xl mx-auto">
      <div className="px-6 lg:px-8 pt-8 pb-10" style={{ background: "linear-gradient(135deg, #2C0B78 0%, #5B3AAE 100%)" }}>
        <h1 className="text-2xl font-800 text-white">{greeting}, {name} 👋</h1>
        <p className="mt-1" style={{ color: "rgba(255,255,255,0.6)" }}>Overview of all your classes.</p>
      </div>

      <div className="p-6 lg:p-8 space-y-8">

        {loading ? (
          <div className="flex flex-col items-center gap-3 py-16">
            <Loader2 size={28} className="animate-spin text-brand-500" />
            <p className="text-sm text-gray-400">Loading dashboard…</p>
          </div>
        ) : (
          <>
            {/* Overall stats */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { label: "Total Students", val: totalStudents, sub: `${classes.length} classes`, icon: Users, color: "bg-brand-50 text-brand-600" },
                { label: "Total Materials", val: totalMaterials, sub: "across all classes", icon: FileText, color: "bg-read-bg text-read" },
                { label: "Overall Avg Score", val: overallAvg != null ? `${overallAvg}%` : "—", sub: "all classes", icon: BarChart2, color: "bg-write-bg text-write" },
                { label: "Need Attention", val: totalNeedAttention, sub: "students", icon: AlertCircle, color: totalNeedAttention > 0 ? "bg-danger-bg text-danger" : "bg-gray-50 text-gray-400" },
              ].map(({ label, val, sub, icon: Icon, color }) => (
                <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
                  <div className={`w-9 h-9 rounded-xl flex items-center justify-center mb-3 ${color}`}>
                    <Icon size={18} />
                  </div>
                  <p className="text-2xl font-800 text-gray-900">{val}</p>
                  <p className="text-sm font-500 text-gray-700 mt-0.5">{label}</p>
                  <p className="text-xs text-gray-400 mt-0.5">{sub}</p>
                </div>
              ))}
            </div>

            {/* Per-class performance */}
            {classes.length > 0 && (
              <div>
                <h2 className="text-base font-700 text-gray-900 mb-4">Class Performance</h2>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  {classes.map((cls) => (
                    <ClassPerformanceCard key={cls.id} cls={cls} metrics={metricsMap[cls.id] ?? { classId: cls.id, studentCount: 0, materialCount: 0, avgScore: null, performance: { listening: null, speaking: null, reading: null, writing: null }, needsAttention: [] }} />
                  ))}
                </div>
              </div>
            )}

            {classes.length === 0 && (
              <div className="bg-white rounded-2xl border border-gray-100 p-12 text-center">
                <School size={40} className="text-gray-200 mx-auto mb-3" />
                <p className="font-600 text-gray-500">No classes assigned yet.</p>
                <p className="text-sm text-gray-400 mt-1">Classes will appear here once assigned by an admin.</p>
              </div>
            )}

            {/* Recent Student Activity */}
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-700 text-gray-900">Recent Student Activity</h2>
                <button
                  onClick={() => navigate("/teacher/students")}
                  className="text-xs text-brand-600 font-500 hover:text-brand-700 flex items-center gap-1"
                >
                  All students <ChevronRight size={12} />
                </button>
              </div>
              {recentActivity.length === 0 ? (
                <div className="py-8 text-center text-sm text-gray-400">No recent student activity yet.</div>
              ) : (
                <div className="divide-y divide-gray-50">
                  {recentActivity.map((row, i) => (
                    <button
                      key={i}
                      onClick={() => navigate(`/teacher/students/${row.studentId}`)}
                      className="w-full flex items-center gap-3 py-3 hover:bg-gray-50 -mx-1 px-1 rounded-xl transition-colors text-left group"
                    >
                      <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-700 flex-shrink-0">
                        {row.initials}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <p className="text-sm font-500 text-gray-900 truncate">{row.studentName}</p>
                          <span className="text-xs bg-gray-100 text-gray-500 px-1.5 py-0.5 rounded-md font-500 flex-shrink-0">
                            {row.className}
                          </span>
                        </div>
                        <p className="text-xs text-gray-400 mt-0.5">{row.date} · {row.skill}</p>
                      </div>
                      <span className={`text-sm font-700 flex-shrink-0 ${scoreColor(row.score)}`}>{row.score}%</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
