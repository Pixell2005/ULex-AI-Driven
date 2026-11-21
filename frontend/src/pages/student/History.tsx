import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { ChevronRight, Filter, BookOpen, Loader2, AlertCircle } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { panelistSavedOnly } from "../../lib/panelist-mode";

// ── Types ─────────────────────────────────────────────────────────────────────

interface HistoryRow {
  id: string;
  skill: string;
  score: number;
  cefr_level_at_session: string | null;
  created_at: string;
  material_id: string;
  material_title: string | null;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const skillColors: Record<string, string> = {
  listening: "bg-listen-bg text-listen",
  speaking: "bg-speak-bg text-speak",
  reading: "bg-read-bg text-read",
  writing: "bg-write-bg text-write",
};
const scoreColor = (s: number) =>
  s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function capitalize(s: string) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function History() {
  const { user } = useApp();
  const navigate = useNavigate();
  const [skillFilter, setSkillFilter] = useState("All");
  const userId = user?.id ?? null;
  const [history, setHistory] = useState<{
    identity: string | null; rows: HistoryRow[]; loading: boolean; error: string;
  } | null>(null);
  // Hide a previous identity's data and status during render, before effects run.
  const current = history?.identity === userId ? history : null;
  const rows = current?.rows ?? [];
  const loading = !!userId && (current?.loading ?? true);
  const error = current?.error ?? "";

  useEffect(() => {
    let active = true;
    setHistory({ identity: userId, rows: [], loading: !!userId, error: "" });
    if (!userId) return () => { active = false; };

    async function load() {
      try {
        // Fetch completed practice sessions (score IS NOT NULL) for the current student.
        // RLS already restricts to owner, but we filter by student_id for clarity.
        const { data, error: fetchErr } = await supabase
          .from("practice_sessions")
          .select("id, skill, score, cefr_level_at_session, created_at, material_id")
          .eq("student_id", userId)
          .not("score", "is", null)
          .order("created_at", { ascending: false });

        if (!active) return;
        if (fetchErr) {
          console.error("ULex History: request event");
          setHistory({ identity: userId, rows: [], loading: false, error: "Could not load practice history. Please try again." });
          return;
        }

        if (!data || data.length === 0) {
          setHistory({ identity: userId, rows: [], loading: false, error: "" });
          return;
        }

        // Fetch material titles for the sessions
        const materialIds = [...new Set(data.map((r) => r.material_id))];
        const { data: matData } = await supabase
          .from("materials")
          .select("id, title")
          .in("id", materialIds);

        if (!active) return;
        const matMap: Record<string, string> = {};
        if (matData) {
          for (const m of matData) matMap[m.id] = m.title;
        }

        setHistory({ identity: userId, loading: false, error: "", rows:
          data.map((r) => ({
            ...r,
            score: r.score as number,
            material_title: matMap[r.material_id] ?? null,
          }))
        });
      } catch {
        if (active) {
          console.error("ULex History: request event");
          setHistory({ identity: userId, rows: [], loading: false, error: "Could not load practice history. Please try again." });
        }
      }
    }

    void load();
    return () => { active = false; };
  }, [userId]);

  const skills = ["All", "listening", "speaking", "reading", "writing"];
  const filtered =
    skillFilter === "All"
      ? rows
      : rows.filter((r) => r.skill === skillFilter);

  // ── Render ──────────────────────────────────────────────────────────────────

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-800 text-gray-900">Practice History</h1>
        <p className="text-gray-500 mt-1">Review all your completed practice sessions.</p>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-2 mb-6 overflow-x-auto pb-1">
        <Filter size={15} className="text-gray-400 flex-shrink-0" />
        {skills.map((s) => (
          <button
            key={s}
            onClick={() => setSkillFilter(s)}
            className={`flex-shrink-0 px-3.5 py-1.5 rounded-full text-sm font-500 transition-colors ${
              skillFilter === s
                ? "bg-brand-600 text-white"
                : "bg-white border border-gray-200 text-gray-600 hover:border-brand-300"
            }`}
          >
            {s === "All" ? "All" : capitalize(s)}
          </button>
        ))}
      </div>

      {/* Loading */}
      {loading ? (
        <div className="bg-white rounded-2xl border border-gray-100 p-12 flex flex-col items-center gap-3">
          <Loader2 size={28} className="animate-spin text-brand-500" />
          <p className="text-sm text-gray-400 font-500">Loading history…</p>
        </div>
      ) : error ? (
        <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-3">
          <AlertCircle size={18} className="text-red-500 flex-shrink-0 mt-0.5" />
          <div>
            <p className="font-600 text-red-700 text-sm">{error}</p>
            <button
              onClick={() => window.location.reload()}
              className="text-xs text-red-600 underline mt-2"
            >
              {panelistSavedOnly ? "Reload History" : "Retry"}
            </button>
          </div>
        </div>
      ) : filtered.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 p-12 text-center">
          <BookOpen size={32} className="text-gray-200 mx-auto mb-2" />
          <p className="text-gray-400 font-500">
            {rows.length === 0
              ? "No completed practice sessions yet."
              : "No practice sessions found for this filter."}
          </p>
          {!panelistSavedOnly && rows.length === 0 && (
            <button
              onClick={() => navigate("/student/practice")}
              className="mt-3 text-sm text-brand-600 font-600 hover:text-brand-700"
            >
              Start practicing →
            </button>
          )}
        </div>
      ) : (
        <>
          {/* Table (desktop) */}
          <div className="hidden md:block bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50/60">
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Date</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Material</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Skill</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Level</th>
                  <th className="text-right px-5 py-3.5 font-600 text-gray-500">Score</th>
                  <th className="px-5 py-3.5" />
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filtered.map((item) => (
                  <tr
                    key={item.id}
                    onClick={() => navigate(`/student/history/${item.id}`)}
                    className="hover:bg-gray-50 cursor-pointer transition-colors group"
                  >
                    <td className="px-5 py-4 text-gray-500">{fmtDate(item.created_at)}</td>
                    <td className="px-5 py-4 font-500 text-gray-900">
                      {item.material_title ?? "—"}
                    </td>
                    <td className="px-5 py-4">
                      <span
                        className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-600 ${
                          skillColors[item.skill] ?? "bg-gray-100 text-gray-600"
                        }`}
                      >
                        {capitalize(item.skill)}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-gray-500">
                      {item.cefr_level_at_session ?? "—"}
                    </td>
                    <td
                      className={`px-5 py-4 text-right font-700 ${scoreColor(item.score)}`}
                    >
                      {item.score}%
                    </td>
                    <td className="px-3 py-4">
                      <ChevronRight
                        size={16}
                        className="text-gray-300 group-hover:text-gray-500 transition-colors"
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Cards (mobile) */}
          <div className="md:hidden space-y-3">
            {filtered.map((item) => (
              <button
                key={item.id}
                onClick={() => navigate(`/student/history/${item.id}`)}
                className="w-full bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-left flex items-start gap-3 group"
              >
                <div
                  className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 text-xs font-700 ${
                    skillColors[item.skill] ?? "bg-gray-100 text-gray-600"
                  }`}
                >
                  {capitalize(item.skill)[0]}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-600 text-gray-900 truncate">
                    {item.material_title ?? "Practice Session"}
                  </p>
                  <p className="text-xs text-gray-400 mt-0.5">
                    {fmtDate(item.created_at)} · {capitalize(item.skill)}
                  </p>
                </div>
                <div className="flex items-center gap-1.5 flex-shrink-0">
                  <span className={`font-700 text-sm ${scoreColor(item.score)}`}>
                    {item.score}%
                  </span>
                  <ChevronRight size={14} className="text-gray-300" />
                </div>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
