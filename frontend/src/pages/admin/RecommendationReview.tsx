import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, CheckCircle2, XCircle, Star } from "lucide-react";
import { recommendations } from "../../data/mock";

export default function RecommendationReview() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const r = recommendations.find((rec) => rec.id === id);

  const [done, setDone] = useState<"approved" | "rejected" | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [showReject, setShowReject] = useState(false);

  if (!r) return <div className="p-8 text-center text-gray-500">Recommendation not found.</div>;

  if (done) {
    return (
      <div className="p-6 lg:p-8 max-w-md mx-auto">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <div className={`w-16 h-16 rounded-2xl flex items-center justify-center mx-auto mb-5 ${done === "approved" ? "bg-success-bg" : "bg-danger-bg"}`}>
            {done === "approved" ? <CheckCircle2 size={32} className="text-success" /> : <XCircle size={32} className="text-danger" />}
          </div>
          <h2 className="text-xl font-800 text-gray-900 mb-1">
            {done === "approved" ? "Level updated successfully" : "Recommendation rejected"}
          </h2>
          <p className="text-sm text-gray-500 mb-6 leading-relaxed">
            {done === "approved"
              ? `${r.studentName}'s level has been updated to ${r.recommendedLevel}. This new level will be used for future personalized exercises.`
              : `The recommendation for ${r.studentName} has been rejected.`}
          </p>
          <button onClick={() => navigate("/admin/recommendations")} className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">
            Back to Recommendations
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 lg:p-8 max-w-xl mx-auto space-y-5">
      <button onClick={() => navigate("/admin/recommendations")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} /> Back to Recommendations
      </button>

      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
          <Star size={18} className="text-brand-600" />
        </div>
        <div>
          <h1 className="text-xl font-800 text-gray-900">Review Recommendation</h1>
          <p className="text-sm text-gray-500">Submitted by {r.teacherName}</p>
        </div>
      </div>

      {/* Level change summary */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-10 h-10 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-sm font-700 flex-shrink-0">
            {r.studentName.split(" ").map((w) => w[0]).join("")}
          </div>
          <div>
            <p className="font-700 text-gray-900">{r.studentName}</p>
            <p className="text-xs text-gray-500">{r.date} · Submitted by {r.teacherName}</p>
          </div>
        </div>

        <div className="flex items-center gap-4 bg-gray-50 rounded-xl p-4 mb-4">
          <div className="text-center flex-1">
            <p className="text-xs text-gray-400 mb-1">Current Level</p>
            <p className="font-800 text-gray-900">{r.currentLevel}</p>
          </div>
          <div className="text-2xl text-gray-300">→</div>
          <div className="text-center flex-1">
            <p className="text-xs text-gray-400 mb-1">Recommended Level</p>
            <p className="font-800 text-brand-700">{r.recommendedLevel}</p>
          </div>
        </div>

        <p className="text-xs text-gray-400 mb-1 font-500 uppercase tracking-wide">Teacher's reason</p>
        <p className="text-sm text-gray-700 leading-relaxed">{r.reason}</p>
      </div>

      {/* Student performance */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Student Performance</h2>
        <div className="space-y-2.5">
          {Object.entries(r.performance).map(([skill, score]) => (
            <div key={skill} className="flex items-center gap-3">
              <span className="text-sm text-gray-600 capitalize w-20">{skill}</span>
              <div className="flex-1 h-2 bg-gray-100 rounded-full overflow-hidden">
                <div className="h-full bg-brand-500 rounded-full" style={{ width: `${score}%` }} />
              </div>
              <span className="text-sm font-700 text-gray-700 w-8 text-right">{score}%</span>
            </div>
          ))}
        </div>
        <p className="text-xs text-gray-400 mt-4">Trend: <span className="font-500 text-gray-600">{r.trend}</span></p>
      </div>

      {/* Actions */}
      {!showReject ? (
        <div className="flex gap-3">
          <button onClick={() => setShowReject(true)} className="flex-1 flex items-center justify-center gap-2 bg-danger-bg text-danger border border-danger/20 py-3 rounded-xl font-600 text-sm hover:bg-red-100 transition-colors">
            <XCircle size={16} /> Reject
          </button>
          <button onClick={() => setDone("approved")} className="flex-1 flex items-center justify-center gap-2 bg-success text-white py-3 rounded-xl font-700 text-sm hover:bg-emerald-600 transition-colors">
            <CheckCircle2 size={16} /> Update Level
          </button>
        </div>
      ) : (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h3 className="font-700 text-gray-900 mb-3">Reason for rejection</h3>
          <textarea value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} rows={3} placeholder="Explain why you're rejecting this recommendation..." className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all resize-none mb-3" />
          <div className="flex gap-3">
            <button onClick={() => setShowReject(false)} className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 transition-colors">Cancel</button>
            <button onClick={() => setDone("rejected")} className="flex-1 bg-danger text-white py-2.5 rounded-xl font-600 text-sm hover:bg-red-600 transition-colors">Confirm Rejection</button>
          </div>
        </div>
      )}

      <div className="bg-brand-50 border border-brand-100 rounded-xl p-3">
        <p className="text-xs text-brand-700">If you approve this update, <strong>{r.studentName}</strong>'s level will change to <strong>{r.recommendedLevel}</strong>. This new level will be applied to all future personalized exercises.</p>
      </div>
    </div>
  );
}
