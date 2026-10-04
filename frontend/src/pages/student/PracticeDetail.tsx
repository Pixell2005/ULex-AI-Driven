import { useNavigate, useParams } from "react-router";
import { ArrowLeft, Clock, Target } from "lucide-react";
import { historyItems } from "../../data/mock";

const skillColors: Record<string, string> = {
  Listening: "bg-listen-bg text-listen", Speaking: "bg-speak-bg text-speak",
  Reading: "bg-read-bg text-read", Writing: "bg-write-bg text-write",
};
const skillBg: Record<string, string> = {
  Listening: "bg-listen", Speaking: "bg-speak", Reading: "bg-read", Writing: "bg-write",
};
const scoreColor = (s: number) => s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";

export default function PracticeDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const item = historyItems.find((i) => i.id === id);

  if (!item) {
    return <div className="p-8 text-center text-gray-500">Practice session not found.</div>;
  }

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-5">
      <button onClick={() => navigate("/student/history")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} /> Back to History
      </button>

      {/* Header */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-start justify-between mb-4">
          <div>
            <p className="text-xs text-gray-400 mb-1">{item.date} · {item.chapter}</p>
            <h1 className="text-xl font-800 text-gray-900">{item.material}</h1>
          </div>
          <span className={`text-xs font-700 px-2.5 py-1 rounded-full ${skillColors[item.skill]}`}>{item.skill}</span>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className={`text-2xl font-800 ${scoreColor(item.score)}`}>{item.score}%</p>
            <p className="text-xs text-gray-400">Score</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <Clock size={14} className="text-gray-400 mx-auto mb-1" />
            <p className="font-700 text-gray-900 text-sm">{item.duration}</p>
            <p className="text-xs text-gray-400">Duration</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <div className={`w-5 h-5 rounded-full ${skillBg[item.skill]} mx-auto mb-1 flex items-center justify-center`}>
              <span className="text-white text-xs font-800">{item.skill[0]}</span>
            </div>
            <p className="font-700 text-gray-900 text-sm">{item.level}</p>
            <p className="text-xs text-gray-400">Level</p>
          </div>
        </div>
      </div>

      {/* Strengths */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <p className="text-xs font-700 text-success uppercase tracking-wide mb-3">What went well</p>
        <div className="space-y-2">
          {item.strengths.map((s) => (
            <div key={s} className="flex items-center gap-2.5 text-sm text-gray-700">
              <div className="w-1.5 h-1.5 rounded-full bg-success flex-shrink-0" />
              {s}
            </div>
          ))}
        </div>
      </div>

      {/* Improvements */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <p className="text-xs font-700 text-warning uppercase tracking-wide mb-3">Areas to improve</p>
        <div className="space-y-2">
          {item.improvements.map((s) => (
            <div key={s} className="flex items-center gap-2.5 text-sm text-gray-700">
              <div className="w-1.5 h-1.5 rounded-full bg-warning flex-shrink-0" />
              {s}
            </div>
          ))}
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
        <p className="text-sm text-gray-600 leading-relaxed">{item.feedback}</p>
      </div>

      <button
        onClick={() => navigate("/student/practice")}
        className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors"
      >
        Practice Again
      </button>
    </div>
  );
}
