import { useNavigate, useLocation } from "react-router";
import { CheckCircle2, ArrowRight, TrendingUp, ChevronLeft, AlertCircle } from "lucide-react";

// ── Component ─────────────────────────────────────────────────────────────────

export default function Result() {
  const navigate = useNavigate();
  const location = useLocation();
  const {
    skill = null,
    materialTitle = null,
    chapterTitle = null,
    // Real evaluation data from Exercise.tsx
    score:           stateScore,
    feedback:        stateFeedback,
    strengths:       stateStrengths,
    improvements:    stateImprovements,
    score_breakdown: stateBreakdown,
  } = (location.state as any) ?? {};

  // ── No valid result: show safe empty state ──────────────────────────────────

  if (!skill || stateScore == null) {
    return (
      <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <AlertCircle size={32} className="text-gray-300 mx-auto mb-3" />
          <h1 className="text-xl font-800 text-gray-900 mb-2">No result available</h1>
          <p className="text-sm text-gray-500 mb-6">
            This page shows results after completing a practice exercise.
          </p>
          <button
            onClick={() => navigate("/student/practice")}
            className="bg-brand-600 text-white px-6 py-2.5 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors"
          >
            Start a Practice
          </button>
        </div>
      </div>
    );
  }

  // ── Real result display ─────────────────────────────────────────────────────

  const score = Number(stateScore);
  const feedback = stateFeedback ?? null;
  const well = stateStrengths ? (stateStrengths as string[]).join(" ") : null;
  const improve = stateImprovements ? (stateImprovements as string[]).join(" ") : null;

  // Build breakdown array from real data
  const categories: { name: string; score: number }[] = stateBreakdown
    ? Object.entries(stateBreakdown).map(([name, s]) => ({
        name: name.charAt(0).toUpperCase() + name.slice(1),
        score: Number(s),
      }))
    : [];

  const skillLabel = skill.charAt(0).toUpperCase() + skill.slice(1);
  const skillColor: Record<string, string> = { listening: "text-listen", speaking: "text-speak", reading: "text-read", writing: "text-write" };
  const skillBg: Record<string, string> = { listening: "bg-listen", speaking: "bg-speak", reading: "bg-read", writing: "bg-write" };

  const scoreClr = score >= 80 ? "text-success" : score >= 65 ? "text-write" : "text-danger";

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
      {/* Header */}
      <div className="text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-success-bg mb-4">
          <CheckCircle2 size={32} className="text-success" />
        </div>
        <h1 className="text-2xl font-800 text-gray-900">Practice Complete! 🎉</h1>
        {(chapterTitle || materialTitle) && (
          <p className="text-gray-500 mt-1 text-sm">
            {chapterTitle}{chapterTitle && materialTitle ? " · " : ""}{materialTitle}
          </p>
        )}
      </div>

      {/* Score card */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <p className="text-5xl font-800 text-gray-900 mb-0.5">
              <span className={scoreClr}>{score}%</span>
            </p>
            <p className="text-sm text-gray-500 font-500">Overall Score</p>
          </div>
          <div className={`w-16 h-16 rounded-2xl ${skillBg[skill] ?? "bg-brand-600"} flex items-center justify-center`}>
            <span className="text-white text-xl font-800">{skillLabel[0]}</span>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <span className={`text-xs font-800 ${skillColor[skill] ?? "text-brand-600"}`}>{skillLabel[0]}</span>
            <p className="font-800 text-gray-900 text-sm">{skillLabel}</p>
            <p className="text-xs text-gray-400">Skill</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className={`font-800 text-sm ${scoreClr}`}>{score >= 80 ? "Excellent" : score >= 65 ? "Good" : "Needs work"}</p>
            <p className="text-xs text-gray-400">Performance</p>
          </div>
        </div>
      </div>

      {/* Category breakdown */}
      {categories.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h3 className="font-700 text-gray-900 mb-4">Score Breakdown</h3>
          <div className="space-y-3">
            {categories.map(({ name, score: s }) => (
              <div key={name}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-sm text-gray-600">{name}</span>
                  <span className="text-sm font-700 text-gray-900">{s}%</span>
                </div>
                <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${skillBg[skill] ?? "bg-brand-600"}`}
                    style={{ width: `${s}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* What went well / needs practice */}
      {(well || improve) && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {well && (
            <div className="bg-success-bg border border-success/20 rounded-2xl p-4">
              <p className="text-xs font-700 text-success uppercase tracking-wide mb-2">What went well</p>
              <p className="text-sm text-gray-700 leading-relaxed">{well}</p>
            </div>
          )}
          {improve && (
            <div className="bg-warning-bg border border-warning/20 rounded-2xl p-4">
              <p className="text-xs font-700 text-warning uppercase tracking-wide mb-2">Needs more practice</p>
              <p className="text-sm text-gray-700 leading-relaxed">{improve}</p>
            </div>
          )}
        </div>
      )}

      {/* AI Feedback */}
      {feedback && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center gap-2 mb-3">
            <div className="w-5 h-5 rounded-md bg-brand-50 flex items-center justify-center">
              <span className="text-brand-600 text-xs font-800">AI</span>
            </div>
            <p className="text-sm font-700 text-gray-900">Feedback</p>
          </div>
          <p className="text-sm text-gray-600 leading-relaxed">{feedback}</p>
        </div>
      )}

      {/* Actions */}
      <div className="space-y-3">
        <button
          onClick={() => navigate("/student/practice")}
          className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors flex items-center justify-center gap-2"
        >
          Try Another Practice <ArrowRight size={16} />
        </button>
        <div className="grid grid-cols-2 gap-3">
          <button
            onClick={() => navigate(-3)}
            className="bg-gray-100 text-gray-700 py-2.5 rounded-xl font-600 text-sm hover:bg-gray-200 transition-colors flex items-center justify-center gap-1.5"
          >
            <ChevronLeft size={15} /> Back to Material
          </button>
          <button
            onClick={() => navigate("/student", { state: { progressExpanded: true } })}
            className="bg-gray-100 text-gray-700 py-2.5 rounded-xl font-600 text-sm hover:bg-gray-200 transition-colors flex items-center justify-center gap-1.5"
          >
            <TrendingUp size={15} /> View Progress
          </button>
        </div>
      </div>
    </div>
  );
}
