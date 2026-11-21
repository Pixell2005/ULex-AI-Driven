import { useEffect, useState } from "react";
import { getPracticeReview, type EvaluateResponse } from "../../lib/backend";
import ResultExperience from "../../components/ResultExperience";
import { useApp } from "../../context/AppContext";
import { useNavigate, useLocation } from "react-router";
import { AlertCircle } from "lucide-react";
import { UserSafeError } from "../../lib/errors";
import { panelistSavedOnly } from "../../lib/panelist-mode";

// ── Component ─────────────────────────────────────────────────────────────────

export default function Result() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useApp();
  const userId = user?.id;
  const [verified, setVerified] = useState<{ userId: string; sessionId: string; data: EvaluateResponse } | null>(null);
  const [reviewError, setReviewError] = useState("");
  const incompleteMessage = panelistSavedOnly ? "This practice has not been completed." : "This practice has not been completed. Open it from History or start another practice.";
  const sessionId = new URLSearchParams(location.search).get("session") ?? location.state?.sessionId;
  const [loadingReview, setLoadingReview] = useState(Boolean(sessionId));
  useEffect(() => {
    let active = true;
    setVerified(null); setReviewError(""); setLoadingReview(Boolean(sessionId && userId));
    if (sessionId && userId) {
      getPracticeReview(sessionId).then(data => {
        if (active && data.session_id === sessionId) setVerified({ userId, sessionId, data });
      })
        .catch(error => { if (active) setReviewError(error instanceof UserSafeError && error.status === 409 ? incompleteMessage : error instanceof UserSafeError && error.code === "ACCESS_DENIED" ? "You do not have permission to view this saved result." : error instanceof UserSafeError && error.code === "NOT_FOUND" ? "Practice session not found." : "Saved review could not be loaded. Open this session from History to retry."); })
        .finally(() => { if (active) setLoadingReview(false); });
    }
    return () => { active = false; };
  }, [sessionId, userId, incompleteMessage]);
  // Render-time identity check hides the previous response before effects run.
  const saved = userId && verified?.userId === userId && verified.sessionId === sessionId ? verified.data : null;
  if (loadingReview && userId && !saved) return <div className="p-6 text-sm text-gray-500">Loading saved result…</div>;

  // ── No valid result: show safe empty state ──────────────────────────────────

  if (!saved?.skill || saved.score == null) {
    return (
      <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <AlertCircle size={32} className="text-gray-300 mx-auto mb-3" />
          <h1 className="text-xl font-800 text-gray-900 mb-2">No result available</h1>
          <p className="text-sm text-gray-500 mb-6">
            {reviewError || "This page shows results after completing a practice exercise."}
          </p>
          <button
            onClick={() => navigate(panelistSavedOnly ? "/student/history" : "/student/practice")}
            className="bg-brand-600 text-white px-6 py-2.5 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors"
          >
            {panelistSavedOnly ? "View History" : "Start a Practice"}
          </button>
        </div>
      </div>
    );
  }

  // ── Real result display ─────────────────────────────────────────────────────

  return <ResultExperience key={sessionId} data={saved} onNavigate={navigate} ownerId={userId} />;
}
