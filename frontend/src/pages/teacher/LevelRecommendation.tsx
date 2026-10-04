import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, CheckCircle2, Star } from "lucide-react";
import { teacherStudents, levels } from "../../data/mock";

export default function LevelRecommendation() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const s = teacherStudents.find((st) => st.id === id);

  const [recommendedLevel, setRecommendedLevel] = useState("");
  const [reason, setReason] = useState("");
  const [submitted, setSubmitted] = useState(false);

  if (!s) return <div className="p-8 text-center text-gray-500">Student not found.</div>;

  if (submitted) {
    return (
      <div className="p-6 lg:p-8 max-w-md mx-auto">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <div className="w-16 h-16 rounded-2xl bg-success-bg flex items-center justify-center mx-auto mb-5">
            <CheckCircle2 size={32} className="text-success" />
          </div>
          <h2 className="text-xl font-800 text-gray-900 mb-1">Recommendation submitted</h2>
          <p className="text-sm text-gray-500 mb-6 leading-relaxed">
            Your recommendation for <strong>{s.name}</strong> has been sent to the admin for review.
          </p>
          <div className="bg-gray-50 rounded-xl p-4 text-left text-sm space-y-2 mb-6">
            <div className="flex justify-between"><span className="text-gray-500">Student</span><span className="font-600 text-gray-900">{s.name}</span></div>
            <div className="flex justify-between"><span className="text-gray-500">Current level</span><span className="font-600 text-gray-900">{s.level}</span></div>
            <div className="flex justify-between"><span className="text-gray-500">Recommended</span><span className="font-600 text-brand-700">{recommendedLevel}</span></div>
            <div className="flex items-center justify-between">
              <span className="text-gray-500">Status</span>
              <span className="text-warning font-600">Pending Admin Review</span>
            </div>
          </div>
          <p className="text-xs text-gray-400 mb-6">The admin will review your recommendation and make the final decision on the student's level.</p>
          <button onClick={() => navigate(`/teacher/students/${s.id}`)} className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">
            Back to Student
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 lg:p-8 max-w-xl mx-auto space-y-5">
      <button onClick={() => navigate(`/teacher/students/${s.id}`)} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} /> Back to Student
      </button>

      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
          <Star size={18} className="text-brand-600" />
        </div>
        <div>
          <h1 className="text-xl font-800 text-gray-900">Level Recommendation</h1>
          <p className="text-sm text-gray-500">for {s.name}</p>
        </div>
      </div>

      {/* Current performance */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-3">Student Performance Summary</h2>
        <div className="grid grid-cols-3 gap-3 mb-4">
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Current Level</p>
            <p className="font-800 text-gray-900">{s.level}</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Avg Score</p>
            <p className="font-800 text-brand-600">{s.avgScore}%</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Sessions</p>
            <p className="font-800 text-gray-900">{s.practices}</p>
          </div>
        </div>
        <div className="space-y-2">
          {Object.entries(s.skills).map(([skill, score]) => (
            <div key={skill} className="flex items-center justify-between text-sm">
              <span className="text-gray-600 capitalize">{skill}</span>
              <div className="flex items-center gap-3 w-40">
                <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div className="h-full bg-brand-400 rounded-full" style={{ width: `${score}%` }} />
                </div>
                <span className="font-600 text-gray-700 w-8 text-right">{score}%</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Recommendation form */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Recommendation Details</h2>

        <div className="mb-4">
          <label className="block text-sm font-500 text-gray-700 mb-2">Current level</label>
          <div className="px-3.5 py-2.5 bg-gray-50 border border-gray-200 rounded-xl text-sm text-gray-500">{s.level}</div>
        </div>

        <div className="mb-4">
          <label className="block text-sm font-500 text-gray-700 mb-2">Recommended level *</label>
          <div className="space-y-2">
            {levels.filter((l) => l.name !== s.level).map((l) => (
              <button
                key={l.id}
                onClick={() => setRecommendedLevel(l.name)}
                className={`w-full text-left p-3.5 rounded-xl border-2 transition-all ${recommendedLevel === l.name ? "border-brand-600 bg-brand-50" : "border-gray-200 hover:border-brand-300"}`}
              >
                <p className={`font-700 text-sm ${recommendedLevel === l.name ? "text-brand-700" : "text-gray-900"}`}>{l.name}</p>
                <p className="text-xs text-gray-500 mt-0.5">{l.description}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="mb-5">
          <label className="block text-sm font-500 text-gray-700 mb-2">Reason for recommendation *</label>
          <textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={4}
            placeholder="Describe the student's progress and why you recommend this level change..."
            className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all resize-none"
          />
        </div>

        <div className="bg-brand-50 border border-brand-100 rounded-xl px-4 py-3 mb-5">
          <p className="text-xs text-brand-700 font-500">
            You are submitting a recommendation — the admin will review and make the final decision on the student's level. The level will not change automatically.
          </p>
        </div>

        <button
          onClick={() => setSubmitted(true)}
          disabled={!recommendedLevel || !reason.trim()}
          className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors"
        >
          Submit Recommendation
        </button>
      </div>
    </div>
  );
}
