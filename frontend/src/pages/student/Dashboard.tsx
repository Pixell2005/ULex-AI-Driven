import { currentLevelSessions } from "../../lib/level-progress";
import { listChapters, combineChapters } from "../../lib/chapters";
import { averageScore, hasScore } from "../../lib/scores";
import { useNavigate, useLocation } from "react-router";
import { useState, useEffect, useRef } from "react";
import {
  ChevronRight, ChevronDown, ChevronUp, Clock, ArrowRight,
  BookOpen, FileText, TrendingUp, ArrowUpRight, Loader2,
} from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";

// ── Helpers ───────────────────────────────────────────────────────────────────

const scoreColor = (s: number) => s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";

const skillBgs: Record<string, string> = {
  listening: "bg-listen-bg text-listen",
  speaking: "bg-speak-bg text-speak",
  reading: "bg-read-bg text-read",
  writing: "bg-write-bg text-write",
};

const skillConfig = [
  { key: "listening", label: "Listening", color: "#3B82F6", bg: "bg-listen-bg", text: "text-listen" },
  { key: "speaking",  label: "Speaking",  color: "#8368CA", bg: "bg-speak-bg",  text: "text-speak"  },
  { key: "reading",   label: "Reading",   color: "#10B981", bg: "bg-read-bg",   text: "text-read"   },
  { key: "writing",   label: "Writing",   color: "#9A8710", bg: "bg-write-bg",  text: "text-write"  },
];

function capitalize(s: string) { return s.charAt(0).toUpperCase() + s.slice(1); }

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbChapter { id: string; number: string; title: string; description: string | null; sort_order: number; }
interface RecentSession { id: string; skill: string; score: number; created_at: string; material_title: string | null; }

interface ProgressData {
  overall: number | null;
  skills: Record<string, number | null>;
  trend: { label: string; listening: number | null; speaking: number | null; reading: number | null; writing: number | null }[];
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function StudentDashboard() {
  const { user } = useApp();
  const navigate = useNavigate();
  const location = useLocation();

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const name = user?.name?.split(" ")[0] ?? "there";

  const fromResult = (location.state as any)?.progressExpanded === true;
  const [progressExpanded, setProgressExpanded] = useState(fromResult);
  const [activeLines, setActiveLines] = useState({ listening: true, speaking: true, reading: true, writing: true });

  const progressRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (fromResult && progressRef.current) {
      setTimeout(() => {
        progressRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 100);
    }
  }, [fromResult]);

  // ── Real data state ─────────────────────────────────────────────────────────

  const [chapterError, setChapterError] = useState("");
  const [chapters, setChapters] = useState<DbChapter[]>([]);
  const [matCounts, setMatCounts] = useState<Record<string, number>>({});
  const [recent, setRecent] = useState<RecentSession[]>([]);
  const [progress, setProgress] = useState<ProgressData>({ overall: null, skills: {}, trend: [] });
  const [progressLevel, setProgressLevel] = useState<string | undefined>(undefined);
  const [levelSessionCount, setLevelSessionCount] = useState(0);
  const [progressError, setProgressError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user?.id) return;

    let active = true;
    async function load() {
      setLoading(true); setProgressError(""); setRecent([]);
      setProgress({ overall: 0, skills: {}, trend: [] }); setLevelSessionCount(0);

      try {
        const rows = combineChapters(await listChapters());
        if (!active) return;
        setChapters(rows); setMatCounts(Object.fromEntries(rows.map(c => [c.id, c.material_count])));
        setChapterError("");
      } catch { if (!active) return; setChapters([]); setMatCounts({}); setChapterError("Could not load chapters. Please refresh."); }

      // 3. Completed practice sessions (score IS NOT NULL)
      const { data: sessionRows, error: sessionError } = await supabase
        .from("practice_sessions")
        .select("id, skill, score, created_at, material_id, cefr_level_at_session")
        .eq("student_id", user!.id)
        .not("score", "is", null)
        .order("created_at", { ascending: false });

      if (!active) return;
      if (sessionError) { setProgressError("Could not load progress. Please refresh."); setLoading(false); return; }
      const sessions = (sessionRows ?? []).filter(hasScore);
      const levelSessions = currentLevelSessions(sessions, user?.level);
      setProgressLevel(user?.level); setLevelSessionCount(levelSessions.length);
      setProgress({ overall: 0, skills: {}, trend: [] });
      if (sessions.length > 0) {
        // Fetch material titles
        const matIds = [...new Set(sessions.map((s) => s.material_id))];
        const { data: matData } = await supabase.from("materials").select("id, title").in("id", matIds);
        if (!active) return;
        const matMap: Record<string, string> = {};
        if (matData) for (const m of matData) matMap[m.id] = m.title;

        // Recent 4
        setRecent(
          sessions.slice(0, 4).map((s) => ({
            id: s.id,
            skill: s.skill,
            score: s.score as number,
            created_at: s.created_at,
            material_title: matMap[s.material_id] ?? null,
          }))
        );

        // Progress computation
        const avg = averageScore;
        const skillScores: Record<string, number[]> = { listening: [], speaking: [], reading: [], writing: [] };
        for (const s of levelSessions) {
          if (skillScores[s.skill]) skillScores[s.skill].push(s.score as number);
        }
        const skills: Record<string, number | null> = {};
        for (const k of Object.keys(skillScores)) skills[k] = avg(skillScores[k]);
        const overall = avg(levelSessions.map((s) => s.score as number)) ?? 0;

        // Weekly trend
        const sorted = [...levelSessions].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
        const weekMap = new Map<string, Record<string, number[]>>();
        for (const r of sorted) {
          const d = new Date(r.created_at);
          const weekStart = new Date(d);
          weekStart.setDate(d.getDate() - d.getDay());
          const label = weekStart.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
          if (!weekMap.has(label)) weekMap.set(label, { listening: [], speaking: [], reading: [], writing: [] });
          weekMap.get(label)![r.skill]?.push(r.score as number);
        }
        const trend = [...weekMap.entries()].map(([label, sd]) => ({
          label,
          listening: sd.listening.length ? avg(sd.listening) : null,
          speaking: sd.speaking.length ? avg(sd.speaking) : null,
          reading: sd.reading.length ? avg(sd.reading) : null,
          writing: sd.writing.length ? avg(sd.writing) : null,
        }));

        setProgress({ overall, skills, trend });
      }

      setLoading(false);
    }

    load();
    return () => { active = false; };
  }, [user?.id, user?.level]);

  const displayedProgress: ProgressData = progressLevel === user?.level ? progress : { overall: 0, skills: {}, trend: [] };
  const displayedSessionCount = progressLevel === user?.level ? levelSessionCount : 0;

  const recentChapters = chapters.slice(0, 4);

  return (
    <div className="max-w-5xl mx-auto">
      {/* Purple header band */}
      <div className="px-6 lg:px-8 pt-8 pb-10" style={{ background: "linear-gradient(135deg, #2C0B78 0%, #5B3AAE 100%)" }}>
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-800 text-white">{greeting}, {name} 👋</h1>
            <p className="mt-1" style={{ color: "rgba(255,255,255,0.6)" }}>Ready to practice your English today?</p>
          </div>
          <div className="flex-shrink-0 rounded-2xl px-5 py-3" style={{ backgroundColor: "rgba(255,255,255,0.12)" }}>
            <p className="text-xs font-600 uppercase tracking-wide mb-0.5" style={{ color: "#D4C36B" }}>Your level</p>
            <p className="text-lg font-800 text-white">{user?.level ?? "—"}</p>
            <p className="text-xs" style={{ color: "rgba(255,255,255,0.5)" }}>Current CEFR level</p>
          </div>
        </div>
      </div>

      <div className="p-6 lg:p-8 space-y-8">

      {/* Learning Materials */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-700 text-gray-900">Learning Materials</h2>
            <p className="text-sm text-gray-500 mt-0.5">Choose a chapter and material to start practicing.</p>
          </div>
          <button
            onClick={() => navigate("/student/practice")}
            className="flex items-center gap-1.5 text-sm font-600 text-brand-600 hover:text-brand-700 bg-brand-50 hover:bg-brand-100 px-3.5 py-2 rounded-xl transition-colors"
          >
            All Chapters <ArrowRight size={14} />
          </button>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 py-8 justify-center text-sm text-gray-400">
            <Loader2 size={16} className="animate-spin" /> Loading…
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {chapterError && <p role="alert">{chapterError}</p>}
            {!chapterError && chapters.length === 0 && <p>No chapters available yet. Your teacher has not added any chapters.</p>}
            {recentChapters.map((ch) => {
              const mats = matCounts[ch.id] ?? 0;
              return (
                <button
                  key={ch.id}
                  onClick={() => navigate(`/student/practice/${ch.id}`)}
                  className="bg-white border border-gray-100 rounded-2xl p-4 text-left hover:border-brand-200 hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 group"
                >
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center gap-2.5">
                      <div className="w-8 h-8 rounded-xl bg-brand-50 flex items-center justify-center flex-shrink-0">
                        <BookOpen size={15} className="text-brand-600" />
                      </div>
                      <div>
                        <p className="text-xs font-600 text-gray-400 uppercase tracking-wide leading-none mb-0.5">Chapter {ch.number}</p>
                        <p className="font-700 text-sm text-gray-900 leading-tight">{ch.title}</p>
                      </div>
                    </div>
                    <ChevronRight size={16} className="text-gray-300 group-hover:text-brand-500 transition-colors flex-shrink-0 mt-0.5" />
                  </div>
                  <p className="text-xs text-gray-500 leading-relaxed mb-3 line-clamp-2">{ch.description}</p>
                  <div className="flex items-center gap-1.5 text-xs text-gray-400">
                    <FileText size={11} />
                    <span>{mats} {mats === 1 ? "material" : "materials"}</span>
                  </div>
                </button>
              );
            })}
          </div>
        )}

        {chapters.length > 4 && (
          <button
            onClick={() => navigate("/student/practice")}
            className="w-full mt-3 py-2.5 rounded-xl border border-dashed border-gray-200 text-sm text-gray-400 hover:border-brand-300 hover:text-brand-600 hover:bg-brand-50 transition-colors"
          >
            + {chapters.length - 4} more chapters — View all
          </button>
        )}
      </div>

      {/* ── Your Progress ─────────────────────────────────────── */}
      <div ref={progressRef} data-testid="current-level-progress" className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">

        {progressError && <p role="alert" className="px-5 pt-5 text-sm text-danger">{progressError}</p>}
        {!loading && !progressError && displayedSessionCount === 0 && <p className="px-5 pt-5 text-sm text-gray-500">No completed practice at {user?.level ?? "your current level"} yet. Previous results remain in History.</p>}

        {/* Compact header — always visible */}
        <div className="p-5">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-base font-700 text-gray-900">Your Progress <span className="ml-2 rounded-full bg-brand-50 px-2 py-1 text-xs font-600 text-brand-700">{user?.level ?? "Not assigned"}</span></h2>
              <p className="text-xs text-gray-400 mt-0.5">
                Current level: <span className="font-800 text-gray-700">{progressError || loading ? "—" : displayedProgress.overall != null ? `${displayedProgress.overall}%` : "—"}</span>
              </p>
            </div>
            <button
              onClick={() => setProgressExpanded((v) => !v)}
              className="flex items-center gap-1.5 text-xs font-600 text-brand-600 hover:text-brand-700 bg-brand-50 hover:bg-brand-100 px-3 py-1.5 rounded-lg transition-colors"
            >
              {progressExpanded ? (
                <><ChevronUp size={13} /> See less</>
              ) : (
                <><ChevronDown size={13} /> See more</>
              )}
            </button>
          </div>

          {/* Overall performance — always visible */}
          <div className="flex items-center gap-5">
            <div className="relative flex-shrink-0">
              {(() => {
                const r2 = (80 - 14) / 2;
                const circ2 = 2 * Math.PI * r2;
                const off2 = circ2 - ((displayedProgress.overall ?? 0) / 100) * circ2;
                return (
                  <svg width={80} height={80} className="-rotate-90">
                    <circle cx={40} cy={40} r={r2} fill="none" stroke="#E2D9F0" strokeWidth={7} />
                    <circle cx={40} cy={40} r={r2} fill="none" stroke="#2C0B78" strokeWidth={7}
                      strokeDasharray={circ2} strokeDashoffset={off2} strokeLinecap="round"
                      style={{ transition: "stroke-dashoffset 0.6s ease" }} />
                  </svg>
                );
              })()}
              <div className="absolute inset-0 flex items-center justify-center">
                <span className="text-base font-800 text-gray-900">{progressError || loading ? "—" : displayedProgress.overall != null ? `${displayedProgress.overall}%` : "—"}</span>
              </div>
            </div>
            <div>
              <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-0.5">Overall Performance</p>
              <p className="text-xl font-800 text-gray-900">
                {(displayedProgress.overall ?? -1) >= 80 ? "Excellent progress" : (displayedProgress.overall ?? -1) >= 65 ? "Good progress" : displayedProgress.overall != null ? "Keep practicing" : "No data yet"}
              </p>
              <p className="text-sm text-gray-500 mt-0.5">Based only on completed practice at your current CEFR level.</p>
            </div>
          </div>
        </div>

        {/* Expanded detail — shown when expanded */}
        {progressExpanded && (
          <div className="border-t border-gray-100 space-y-5 p-5 pt-4">

            {/* 4 skill cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {skillConfig.map(({ key, label, color, bg, text }) => {
                const val = displayedProgress.skills[key];
                return (
                  <div key={key} className="bg-gray-50 rounded-2xl p-4">
                    <div className={`w-8 h-8 rounded-xl ${bg} flex items-center justify-center mb-3`}>
                      <span className={`text-xs font-800 ${text}`}>{label[0]}</span>
                    </div>
                    <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-1">{label}</p>
                    <p className="text-2xl font-800 text-gray-900 mb-2">{val != null ? `${val}%` : "—"}</p>
                    <div className="h-1.5 bg-gray-200 rounded-full overflow-hidden">
                      <div className="h-full rounded-full" style={{ width: `${val ?? 0}%`, backgroundColor: color }} />
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Performance Over Time chart */}
            {displayedProgress.trend.length > 1 && (
              <div className="bg-gray-50 rounded-2xl p-5">
                <div className="flex items-center justify-between mb-5">
                  <div>
                    <h3 className="font-700 text-gray-900">Performance Over Time</h3>
                    <p className="text-xs text-gray-400 mt-0.5">Score trend by week</p>
                  </div>
                  <div className="flex items-center gap-1.5 flex-wrap justify-end">
                    {skillConfig.map(({ key, label, color }) => (
                      <button
                        key={key}
                        onClick={() => setActiveLines((a) => ({ ...a, [key]: !a[key as keyof typeof a] }))}
                        className="flex items-center gap-1.5 text-xs font-500 px-2.5 py-1 rounded-lg border transition-all"
                        style={{
                          borderColor: activeLines[key as keyof typeof activeLines] ? color : "#E2D9F0",
                          color: activeLines[key as keyof typeof activeLines] ? color : "#9CA3AF",
                          backgroundColor: activeLines[key as keyof typeof activeLines] ? `${color}10` : "transparent",
                        }}
                      >
                        <span className="w-2 h-2 rounded-full" style={{ backgroundColor: activeLines[key as keyof typeof activeLines] ? color : "#D1D5DB" }} />
                        {label}
                      </button>
                    ))}
                  </div>
                </div>
                <ResponsiveContainer width="100%" height={220}>
                  <LineChart data={displayedProgress.trend} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2D9F0" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ borderRadius: "12px", border: "1px solid #E2D9F0", boxShadow: "0 4px 12px rgba(0,0,0,0.08)", fontSize: "12px" }} />
                    {skillConfig.map(({ key, color }) =>
                      activeLines[key as keyof typeof activeLines] && (
                        <Line key={key} type="monotone" dataKey={key} stroke={color} strokeWidth={2.5}
                          dot={{ r: 4, fill: color, strokeWidth: 0 }} activeDot={{ r: 6 }} connectNulls />
                      )
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}

            {/* Collapse button at bottom */}
            <button
              onClick={() => { setProgressExpanded(false); progressRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }}
              className="w-full py-2 text-xs font-600 text-gray-400 hover:text-gray-600 flex items-center justify-center gap-1 transition-colors"
            >
              <ChevronUp size={13} /> See less
            </button>
          </div>
        )}
      </div>

      {/* Recent Practice */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-base font-700 text-gray-900">Recent Practice</h2>
          <button
            onClick={() => navigate("/student/history")}
            className="text-xs text-brand-600 font-500 hover:text-brand-700 flex items-center gap-1"
          >
            View History <ChevronRight size={12} />
          </button>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 py-8 justify-center text-sm text-gray-400">
            <Loader2 size={16} className="animate-spin" /> Loading…
          </div>
        ) : recent.length === 0 ? (
          <div className="text-center py-10">
            <BookOpen size={32} className="text-gray-200 mx-auto mb-2" />
            <p className="text-sm text-gray-400 font-500">No practice yet</p>
            <p className="text-xs text-gray-400 mt-1">Choose a chapter and material to start practicing.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {recent.map((item) => (
              <button
                key={item.id}
                onClick={() => navigate(`/student/history/${item.id}`)}
                className="flex items-center gap-3 p-3 rounded-xl hover:bg-gray-50 transition-colors text-left group"
              >
                <div className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 text-xs font-700 ${skillBgs[item.skill] ?? "bg-gray-100 text-gray-600"}`}>
                  {capitalize(item.skill)[0]}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-500 text-gray-900 truncate">{item.material_title ?? "Practice Session"}</p>
                  <div className="flex items-center gap-1.5 mt-0.5">
                    <Clock size={11} className="text-gray-400" />
                    <p className="text-xs text-gray-400 truncate">{fmtDate(item.created_at)} · {capitalize(item.skill)}</p>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 flex-shrink-0">
                  <span className={`text-sm font-700 ${scoreColor(item.score)}`}>{item.score}%</span>
                  <ChevronRight size={13} className="text-gray-300 group-hover:text-gray-500 transition-colors" />
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

    </div>
    </div>
  );
}
