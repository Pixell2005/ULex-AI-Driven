import { useNavigate, useLocation } from "react-router";
import { CheckCircle2, ArrowRight, RotateCcw, TrendingUp, Clock, Target, ChevronLeft } from "lucide-react";

const feedbackBySkill: Record<string, { score: number; correct: string; time: string; well: string; improve: string; feedback: string; categories: { name: string; score: number }[] }> = {
  listening: {
    score: 72, correct: "4 / 5", time: "05:42",
    well: "You identified factual information and main topics accurately.",
    improve: "Questions involving implied meaning and speaker attitude were more challenging.",
    feedback: "Your listening comprehension shows solid foundational skills. You correctly identified key factual details and the main topic. To improve further, focus on picking up on context clues and the speaker's tone, which indicate attitude or implied meaning. Practicing with varied audio accents will also help.",
    categories: [{ name: "Factual information", score: 90 }, { name: "Main topic", score: 80 }, { name: "Key details", score: 75 }, { name: "Implied meaning", score: 55 }],
  },
  speaking: {
    score: 78, correct: "—", time: "03:18",
    well: "Your response was clear and showed good vocabulary range.",
    improve: "Try to elaborate more and use a greater variety of sentence structures.",
    feedback: "Your spoken response demonstrated a good command of vocabulary and a clear general structure. Your delivery was understandable. To reach the next level, focus on providing more detailed explanations, varying your sentence length and structure, and maintaining consistent grammar throughout your response.",
    categories: [{ name: "Content & ideas", score: 80 }, { name: "Vocabulary", score: 78 }, { name: "Organization", score: 75 }, { name: "Grammar", score: 70 }],
  },
  reading: {
    score: 84, correct: "4 / 5", time: "06:24",
    well: "You identified the main ideas and factual details correctly.",
    improve: "Contextual vocabulary questions were more challenging this session.",
    feedback: "Strong performance overall, especially on main idea comprehension. Your reading speed and ability to locate specific information are well-developed. The one question on vocabulary in context was the main area for improvement — try to infer word meanings from surrounding sentences when you encounter unfamiliar terms.",
    categories: [{ name: "Main idea", score: 95 }, { name: "Factual detail", score: 90 }, { name: "Inference", score: 80 }, { name: "Vocabulary in context", score: 65 }],
  },
  writing: {
    score: 70, correct: "—", time: "08:52",
    well: "Your content was relevant and your ideas were clearly organized.",
    improve: "Focus on tense consistency and vary your sentence structure more.",
    feedback: "Your writing showed a good understanding of the topic with relevant ideas. The overall structure was logical. To improve your score, concentrate on maintaining consistent verb tenses throughout the paragraph, and try to mix simple and complex sentences to make your writing more engaging and sophisticated.",
    categories: [{ name: "Content", score: 78 }, { name: "Organization", score: 75 }, { name: "Vocabulary", score: 68 }, { name: "Grammar", score: 62 }],
  },
};

export default function Result() {
  const navigate = useNavigate();
  const location = useLocation();
  const {
    skill = "reading",
    materialTitle = "Daily Conversation",
    chapterTitle = "Daily Conversations",
    // Real evaluation data from Exercise.tsx (null for speaking)
    score:          stateScore,
    feedback:       stateFeedback,
    strengths:      stateStrengths,
    improvements:   stateImprovements,
    score_breakdown: stateBreakdown,
  } = (location.state as any) ?? {};

  // Use real evaluation data when available; fall back to static mock.
  const mock = feedbackBySkill[skill] ?? feedbackBySkill.reading;

  const score      = stateScore      ?? mock.score;
  const feedback   = stateFeedback   ?? mock.feedback;
  const well       = stateStrengths  ? stateStrengths.join(" ") : mock.well;
  const improve    = stateImprovements ? stateImprovements.join(" ") : mock.improve;

  // Build breakdown array from real data or mock.
  const categories: { name: string; score: number }[] = stateBreakdown
    ? Object.entries(stateBreakdown).map(([name, s]) => ({
        name: name.charAt(0).toUpperCase() + name.slice(1),
        score: Number(s),
      }))
    : mock.categories;

  const skillLabel = skill.charAt(0).toUpperCase() + skill.slice(1);
  const skillColor: Record<string, string> = { listening: "text-listen", speaking: "text-speak", reading: "text-read", writing: "text-write" };
  const skillBg: Record<string, string> = { listening: "bg-listen", speaking: "bg-speak", reading: "bg-read", writing: "bg-write" };

  const scoreColor = score >= 80 ? "text-success" : score >= 65 ? "text-write" : "text-danger";
  const scoreBg    = score >= 80 ? "bg-success"   : score >= 65 ? "bg-write"   : "bg-danger";

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
      {/* Header */}
      <div className="text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-success-bg mb-4">
          <CheckCircle2 size={32} className="text-success" />
        </div>
        <h1 className="text-2xl font-800 text-gray-900">Practice Complete! 🎉</h1>
        <p className="text-gray-500 mt-1 text-sm">{chapterTitle} · {materialTitle}</p>
      </div>

      {/* Score card */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <p className="text-5xl font-800 text-gray-900 mb-0.5">
              <span className={scoreColor}>{score}%</span>
            </p>
            <p className="text-sm text-gray-500 font-500">Overall Score</p>
          </div>
          <div className={`w-16 h-16 rounded-2xl ${skillBg[skill]} flex items-center justify-center`}>
            <span className="text-white text-xl font-800">{skillLabel[0]}</span>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-3">
          {mock.correct !== "—" && (
            <div className="bg-gray-50 rounded-xl p-3 text-center">
              <Target size={14} className="text-gray-400 mx-auto mb-1" />
              <p className="font-800 text-gray-900 text-sm">{mock.correct}</p>
              <p className="text-xs text-gray-400">Correct</p>
            </div>
          )}
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <Clock size={14} className="text-gray-400 mx-auto mb-1" />
            <p className="font-800 text-gray-900 text-sm">{mock.time}</p>
            <p className="text-xs text-gray-400">Time</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <span className={`text-xs font-800 ${skillColor[skill]}`}>{skillLabel[0]}</span>
            <p className="font-800 text-gray-900 text-sm">{skillLabel}</p>
            <p className="text-xs text-gray-400">Skill</p>
          </div>
        </div>
      </div>

      {/* Category breakdown */}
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
                  className={`h-full rounded-full transition-all duration-500 ${skillBg[skill]}`}
                  style={{ width: `${s}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* What went well / needs practice */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="bg-success-bg border border-success/20 rounded-2xl p-4">
          <p className="text-xs font-700 text-success uppercase tracking-wide mb-2">What went well</p>
          <p className="text-sm text-gray-700 leading-relaxed">{well}</p>
        </div>
        <div className="bg-warning-bg border border-warning/20 rounded-2xl p-4">
          <p className="text-xs font-700 text-warning uppercase tracking-wide mb-2">Needs more practice</p>
          <p className="text-sm text-gray-700 leading-relaxed">{improve}</p>
        </div>
      </div>

      {/* AI Feedback */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <div className="flex items-center gap-2 mb-3">
          <div className="w-5 h-5 rounded-md bg-brand-50 flex items-center justify-center">
            <span className="text-brand-600 text-xs font-800">AI</span>
          </div>
          <p className="text-sm font-700 text-gray-900">Feedback</p>
        </div>
        <p className="text-sm text-gray-600 leading-relaxed">{feedback}</p>
      </div>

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
