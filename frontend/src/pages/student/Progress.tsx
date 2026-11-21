import { currentLevelSessions } from "../../lib/level-progress";
import { averageScore, hasScore } from "../../lib/scores";
import { useState, useEffect } from "react";
import { TrendingUp, Loader2, AlertCircle, BookOpen } from "lucide-react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface SessionRow {
  skill: string;
  score: number;
  created_at: string;
}

interface ProgressState {
  overall: number;
  skills: Record<string, number | null>;
  totalSessions: number;
  trend: { label: string; listening: number | null; speaking: number | null; reading: number | null; writing: number | null }[];
  areasToImprove: string[];
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function ProgressRing({ pct, size = 80, stroke = 7, color }: { pct: number; size?: number; stroke?: number; color: string }) {
  const r = (size - stroke * 2) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ - (pct / 100) * circ;
  return (
    <svg width={size} height={size} className="-rotate-90">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#E2D9F0" strokeWidth={stroke} />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeDasharray={circ} strokeDashoffset={offset} strokeLinecap="round" />
    </svg>
  );
}

const skillConfig = [
  { key: "listening", label: "Listening", color: "#a5a5d2", bg: "bg-listen-bg", text: "text-listen" },
  { key: "speaking", label: "Speaking", color: "#cc9eae", bg: "bg-speak-bg", text: "text-speak" },
  { key: "reading", label: "Reading", color: "#9abcaa", bg: "bg-read-bg", text: "text-read" },
  { key: "writing", label: "Writing", color: "#debb78", bg: "bg-write-bg", text: "text-write" },
];

export function computeProgress(input: (Omit<SessionRow, "score"> & { score: number | null })[]): ProgressState {
  const rows = input.filter(hasScore);
  if (rows.length === 0) {
    return {
      overall: 0,
      skills: { listening: null, speaking: null, reading: null, writing: null },
      totalSessions: 0,
      trend: [],
      areasToImprove: [],
    };
  }

  // Per-skill averages
  const skillScores: Record<string, number[]> = { listening: [], speaking: [], reading: [], writing: [] };
  for (const r of rows) {
    if (skillScores[r.skill]) skillScores[r.skill].push(r.score);
  }

  const avg = averageScore;
  const skills: Record<string, number | null> = {};
  for (const k of Object.keys(skillScores)) skills[k] = avg(skillScores[k]);

  const allScores = rows.map((r) => r.score);
  const overall = avg(allScores)!;

  // Chronological trend: group by week
  const sorted = [...rows].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
  const weekMap = new Map<string, Record<string, number[]>>();
  for (const r of sorted) {
    const d = new Date(r.created_at);
    const weekStart = new Date(d);
    weekStart.setDate(d.getDate() - d.getDay());
    const label = weekStart.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
    if (!weekMap.has(label)) weekMap.set(label, { listening: [], speaking: [], reading: [], writing: [] });
    weekMap.get(label)![r.skill]?.push(r.score);
  }

  const trend = [...weekMap.entries()].map(([label, skillData]) => ({
    label,
    listening: skillData.listening.length ? avg(skillData.listening) : null,
    speaking: skillData.speaking.length ? avg(skillData.speaking) : null,
    reading: skillData.reading.length ? avg(skillData.reading) : null,
    writing: skillData.writing.length ? avg(skillData.writing) : null,
  }));

  // Areas to improve: skills with lowest avg (below overall)
  const areasToImprove: string[] = [];
  const sortedSkills = skillConfig
    .filter(({ key }) => skillScores[key].length > 0)
    .sort((a, b) => skills[a.key]! - skills[b.key]!);
  for (const { key, label } of sortedSkills) {
    if (skills[key]! < overall || skills[key] === 0) areasToImprove.push(`${label} practice`);
  }

  return { overall, skills, totalSessions: rows.length, trend, areasToImprove };
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function Progress() {
  const { user } = useApp();
  const [progress, setProgress] = useState<ProgressState | null>(null);
  const [progressLevel, setProgressLevel] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeLines, setActiveLines] = useState({ listening: true, speaking: true, reading: true, writing: true });

  useEffect(() => {
    if (!user?.id) return;

    let active = true;
    async function load() {
      setLoading(true); setProgress(null);
      setError("");

      const { data, error: fetchErr } = await supabase
        .from("practice_sessions")
        .select("skill, score, created_at, cefr_level_at_session")
        .eq("student_id", user!.id)
        .not("score", "is", null)
        .order("created_at", { ascending: true });

      if (!active) return;
      if (fetchErr) {
        console.error("ULex Progress: request event");
        setError("Could not load progress data.");
        setLoading(false);
        return;
      }

      setProgress(computeProgress(currentLevelSessions(data ?? [], user?.level) as SessionRow[]));
      setProgressLevel(user?.level);
      setLoading(false);
    }

    load();
    return () => { active = false; };
  }, [user?.id, user?.level]);

  // ── Render ──────────────────────────────────────────────────────────────────

  if (loading) {
    return (
      <div className="p-6 lg:p-8 max-w-4xl mx-auto">
        <div className="flex flex-col items-center gap-3 py-16">
          <Loader2 size={28} className="animate-spin text-brand-500" />
          <p className="text-sm text-gray-400">Loading progress…</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6 lg:p-8 max-w-4xl mx-auto">
        <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-3">
          <AlertCircle size={18} className="text-red-500 flex-shrink-0 mt-0.5" />
          <p className="font-600 text-red-700 text-sm">{error}</p>
        </div>
      </div>
    );
  }

  const visibleProgress = progressLevel === user?.level ? progress : null;
  if (!visibleProgress || visibleProgress.totalSessions === 0) {
    return (
      <div className="p-6 lg:p-8 max-w-4xl mx-auto space-y-8">
        <div>
          <h1 className="text-2xl font-800 text-gray-900">My Progress</h1>
          <p className="text-gray-500 mt-1">Progress at {user?.level ?? "your current CEFR level"} across all four skills.</p>
        </div>
        <div className="bg-white rounded-2xl border border-gray-100 p-12 text-center">
          <p className="text-3xl font-800 text-brand-700 mb-3">0%</p>
          <BookOpen size={32} className="text-gray-200 mx-auto mb-2" />
          <p className="text-gray-400 font-500">No completed practice sessions at {user?.level ?? "your current level"} yet.</p>
          <p className="text-xs text-gray-400 mt-1">Previous results remain in History. Complete practice at this level to build new progress.</p>
        </div>
      </div>
    );
  }

  const { overall, skills: skillAvgs, totalSessions, trend, areasToImprove } = visibleProgress;
  const progressLabel = overall >= 80 ? "Excellent progress" : overall >= 65 ? "Good progress" : overall >= 50 ? "Keep practicing" : "Getting started";

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto space-y-8">
      <div>
        <h1 className="text-2xl font-800 text-gray-900">My Progress</h1>
        <p className="text-gray-500 mt-1">Progress at {user?.level ?? "your current CEFR level"} across all four skills.</p>
      </div>

      {/* Overall */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex items-center gap-6">
        <div className="relative flex-shrink-0">
          <ProgressRing pct={overall} size={96} stroke={8} color="var(--color-brand-600)" />
          <div className="absolute inset-0 flex items-center justify-center">
            <p className="text-xl font-800 text-gray-900">{overall}%</p>
          </div>
        </div>
        <div>
          <p className="text-sm font-600 text-gray-400 uppercase tracking-wide mb-1">Overall performance</p>
          <p className="text-2xl font-800 text-gray-900">{progressLabel}</p>
          <p className="text-sm text-gray-500 mt-1">
            Based on {totalSessions} completed practice {totalSessions === 1 ? "session" : "sessions"}.
          </p>
        </div>
      </div>

      {/* Skill cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {skillConfig.map(({ key, label, color, bg, text }) => {
          const val = skillAvgs[key];
          return (
            <div key={key} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
              <div className={`w-8 h-8 rounded-xl ${bg} flex items-center justify-center mb-3`}>
                <span className={`text-xs font-800 ${text}`}>{label[0]}</span>
              </div>
              <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-1">{label}</p>
              <p className="text-2xl font-800 text-gray-900 mb-2">{val != null ? `${val}%` : "—"}</p>
              <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                <div className="h-full rounded-full" style={{ width: `${val ?? 0}%`, backgroundColor: color }} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Chart */}
      {trend.length > 1 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="font-700 text-gray-900">Performance Over Time</h2>
              <p className="text-xs text-gray-400 mt-0.5">Score trend by week</p>
            </div>
            <div className="flex items-center gap-2 flex-wrap justify-end">
              {skillConfig.map(({ key, label, color }) => (
                <button
                  key={key}
                  onClick={() => setActiveLines((a) => ({ ...a, [key]: !a[key as keyof typeof a] }))}
                  className="flex items-center gap-1.5 text-xs font-500 px-2.5 py-1.5 rounded-lg border transition-opacity"
                  style={{
                    borderColor: activeLines[key as keyof typeof activeLines] ? color : "#E2D9F0",
                    color: activeLines[key as keyof typeof activeLines] ? color : "#9CA3AF",
                  }}
                >
                  <span
                    className="w-2 h-2 rounded-full"
                    style={{
                      backgroundColor: activeLines[key as keyof typeof activeLines] ? color : "#D1D5DB",
                    }}
                  />
                  {label}
                </button>
              ))}
            </div>
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={trend} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#EDE8F6" />
              <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{
                  borderRadius: "12px",
                  border: "1px solid #E2D9F0",
                  boxShadow: "0 4px 12px rgba(0,0,0,0.08)",
                  fontSize: "12px",
                }}
              />
              {skillConfig.map(
                ({ key, color }) =>
                  activeLines[key as keyof typeof activeLines] && (
                    <Line
                      key={key}
                      type="monotone"
                      dataKey={key}
                      stroke={color}
                      strokeWidth={2.5}
                      dot={{ r: 4, fill: color, strokeWidth: 0 }}
                      activeDot={{ r: 6 }}
                      connectNulls
                    />
                  )
              )}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Areas to practice */}
      {areasToImprove.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center gap-2 mb-4">
            <TrendingUp size={15} className="text-gray-400" />
            <h3 className="font-700 text-gray-900">Areas to Practice</h3>
          </div>
          <div className="space-y-2.5">
            {areasToImprove.map((area) => (
              <div key={area} className="flex items-start gap-2.5 text-sm text-gray-600">
                <div className="w-1.5 h-1.5 rounded-full bg-gray-300 mt-2 flex-shrink-0" />
                {area}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
