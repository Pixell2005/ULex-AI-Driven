import { getPracticeReview, type LearningReview as Review, type EvaluateResponse } from "../../lib/backend";
import SpeakingSavedResult from "../../components/SpeakingSavedResult";
import ResultExperience from "../../components/ResultExperience";
import { UserSafeError } from "../../lib/errors";
import LearningReview from "../../components/LearningReview";
import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, Clock, Loader2, AlertCircle } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { panelistSavedOnly } from "../../lib/panelist-mode";

// ── Types ─────────────────────────────────────────────────────────────────────

interface SessionRow {
  id: string;
  skill: string;
  score: number | null;
  cefr_level_at_session: string | null;
  duration_seconds: number | null;
  feedback: string | null;
  strengths: string[] | null;
  improvements: string[] | null;
  score_breakdown: Record<string, number> | null;
  created_at: string;
  material_id: string;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const skillColors: Record<string, string> = {
  listening: "bg-listen-bg text-listen",
  speaking: "bg-speak-bg text-speak",
  reading: "bg-read-bg text-read",
  writing: "bg-write-bg text-write",
};
const skillBg: Record<string, string> = {
  listening: "bg-listen",
  speaking: "bg-speak",
  reading: "bg-read",
  writing: "bg-write",
};
const scoreColor = (s: number) =>
  s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";

function capitalize(s: string) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function fmtDuration(sec: number | null) {
  if (!sec || sec <= 0) return "—";
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function PracticeDetail() {
  const { id } = useParams<{ id: string }>();
  const { user } = useApp();
  const navigate = useNavigate();

  const [session, setSession] = useState<SessionRow | null>(null);
  const [materialTitle, setMaterialTitle] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [review, setReview] = useState<Review | null>(null);
  const [reviewError, setReviewError] = useState("");
  const [speakingResult, setSpeakingResult] = useState<EvaluateResponse | null>(null);
  const [listeningResult, setListeningResult] = useState<{ identity: string; data: EvaluateResponse } | null>(null);
  const [readingResult, setReadingResult] = useState<{ identity: string; data: EvaluateResponse } | null>(null);
  const [writingResult, setWritingResult] = useState<{ identity: string; data: EvaluateResponse } | null>(null);
  const [loadedFor, setLoadedFor] = useState("");
  const identity = `${user?.id ?? ""}:${id ?? ""}`;

  useEffect(() => {
    if (!user?.id || !id) return;

    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      setSession(null); setMaterialTitle(null); setSpeakingResult(null); setLoadedFor(identity);
      setWritingResult(null); setListeningResult(null); setReadingResult(null);
      setReview(null); setReviewError("");

      // Fetch the practice session. RLS enforces ownership.
      const sessionQuery = supabase
        .from("practice_sessions")
        .select(
          "id, skill, score, cefr_level_at_session, duration_seconds, feedback, strengths, improvements, score_breakdown, created_at, material_id"
        )
        .eq("id", id!)
        .eq("student_id", user!.id);
      const { data, error: fetchErr } = await (panelistSavedOnly ? sessionQuery.not("score", "is", null) : sessionQuery).maybeSingle();

      if (!active) return;
      if (fetchErr) {
        console.error("ULex PracticeDetail: request event");
        setError("Could not load practice session.");
        setLoading(false);
        return;
      }

      if (!data || (panelistSavedOnly && data.score == null)) {
        setError("Practice session not found.");
        setLoading(false);
        return;
      }

      if (data.skill === "speaking" && data.score !== null && (!Number.isInteger(data.score) || data.score < 0 || data.score > 100)) {
        setError("Saved score could not be confirmed. Please reload this practice.");
        setLoading(false);
        return;
      }

      if (!active) return;
      setSession(data as SessionRow);
      if (data.score != null) {
        try {
          const result = await getPracticeReview(id!);
          if (panelistSavedOnly && (result.session_id !== id || result.skill !== data.skill || result.score !== data.score)) {
            throw new Error("Saved result did not match History");
          }
          if (active && data.skill === "writing" && (result.session_id !== id || result.skill !== "writing")) {
            throw new Error("Writing review context mismatch");
          }
          if (active && result.session_id === id) {
            setReview(result.review ?? null);
            if (data.skill === "writing") setWritingResult({ identity, data: result });
            if (data.skill === "speaking" && result.skill === "speaking") setSpeakingResult(result);
            if (data.skill === "listening" && result.skill === "listening") setListeningResult({ identity, data: result });
            if (data.skill === "reading" && result.skill === "reading") setReadingResult({ identity, data: result });
          }
        } catch (error) {
          if (panelistSavedOnly) {
            if (active) {
              setError("This saved result could not be verified. Return to History to try again.");
              setLoading(false);
            }
            return;
          }
          if (active && data.skill === "speaking" && error instanceof UserSafeError && (error.code === "ACCESS_DENIED" || [401,403,404,409].includes(error.status ?? 0))) {
            setError(error.status === 409 ? "This practice has not been completed." : error.status === 404 ? "Practice session not found." : "You do not have permission to view this saved result.");
          }
          if (active) setReviewError(data.skill === "writing"
            ? "Your writing feedback is temporarily unavailable. Please try again later."
            : "Detailed review could not be loaded. Your saved score and feedback are shown below.");
        }
      }

      // Fetch material title
      if (data.material_id) {
        const { data: mat } = await supabase
          .from("materials")
          .select("title")
          .eq("id", data.material_id)
          .maybeSingle();
        if (active && mat) setMaterialTitle(mat.title);
      }

      if (active) setLoading(false);
    }

    load().catch(() => { if (active) { setError("Could not load practice session."); setLoading(false); } });
    return () => { active = false; };
  }, [user?.id, id]);

  // ── Render: loading / error ─────────────────────────────────────────────────

  if (loading || loadedFor !== identity) {
    return (
      <div className="p-6 lg:p-8 max-w-2xl mx-auto">
        <div className="flex flex-col items-center gap-3 py-16">
          <Loader2 size={28} className="animate-spin text-brand-500" />
          <p className="text-sm text-gray-400">Loading session…</p>
        </div>
      </div>
    );
  }

  if (error || !session) {
    return (
      <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-5">
        <button
          onClick={() => navigate("/student/history")}
          className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
        >
          <ArrowLeft size={16} /> Back to History
        </button>
        <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex gap-3">
          <AlertCircle size={18} className="text-red-500 flex-shrink-0 mt-0.5" />
          <div>
            <p className="font-600 text-red-700 text-sm">
              {error || "Session not found."}
            </p>
            <button
              onClick={() => navigate("/student/history")}
              className="text-xs text-red-600 underline mt-2"
            >
              Back to History
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ── Render: session detail ──────────────────────────────────────────────────

  if (session.skill === "speaking" && session.score != null) {
    const basic: EvaluateResponse = {success:true, session_id:session.id, skill:"speaking", score:session.score,
      feedback:session.feedback ?? "", strengths:session.strengths, improvements:session.improvements,
      score_breakdown:session.score_breakdown, review:null,
      speaking_context:{version:1,prompt:null,transcript:null,transcript_origin:"unavailable",
        level:session.cefr_level_at_session,material_title:materialTitle,created_at:session.created_at,practice_seconds:session.duration_seconds}};
    return <SpeakingSavedResult key={id} data={speakingResult ?? basic} notice={reviewError} onNavigate={navigate} ownerId={user?.id} />;
  }

  const skillLabel = capitalize(session.skill);
  const completed = session.score != null;
  if (session.skill === "listening" && listeningResult?.identity === identity) {
    return <ResultExperience key={id} data={listeningResult.data} onNavigate={navigate} />;
  }
  if (session.skill === "reading" && readingResult?.identity === identity) {
    return <ResultExperience key={id} data={readingResult.data} onNavigate={navigate} />;
  }

  // Writing text feedback comes only from the authenticated review endpoint.
  // Session metadata remains separate; absent review fields never use raw text.
  const feedback = session.skill === "writing"
    ? (writingResult?.identity === identity ? writingResult.data : null)
    : session;
  const trustedBreakdown = session.skill === "writing"
    ? (writingResult?.identity === identity && writingResult.data.session_id === id
      && writingResult.data.session_id === session.id && writingResult.data.skill === "writing"
      ? writingResult.data.score_breakdown : null)
    : session.score_breakdown;
  const breakdownEntries = completed && trustedBreakdown
    ? Object.entries(trustedBreakdown).map(([name, score]) => ({
        name: name.charAt(0).toUpperCase() + name.slice(1),
        score: Number(score),
      }))
    : [];

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-5">
      <button
        onClick={() => navigate("/student/history")}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
      >
        <ArrowLeft size={16} /> Back to History
      </button>

      {/* Header */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-start justify-between mb-4">
          <div>
            <p className="text-xs text-gray-400 mb-1">{fmtDate(session.created_at)}</p>
            <h1 className="text-xl font-800 text-gray-900">
              {materialTitle ?? "Practice Session"}
            </h1>
          </div>
          <span
            className={`text-xs font-700 px-2.5 py-1 rounded-full ${
              skillColors[session.skill] ?? "bg-gray-100 text-gray-600"
            }`}
          >
            {skillLabel}
          </span>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className={`text-2xl font-800 ${completed ? scoreColor(session.score!) : "text-gray-400"}`}>
              {completed ? `${session.score}%` : "—"}
            </p>
            <p className="text-xs text-gray-400">Score</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <Clock size={14} className="text-gray-400 mx-auto mb-1" />
            <p className="font-700 text-gray-900 text-sm">
              {fmtDuration(session.duration_seconds)}
            </p>
            <p className="text-xs text-gray-400">{session.skill === "speaking" ? "Practice Time" : "Duration"}</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <div
              className={`w-5 h-5 rounded-full ${
                skillBg[session.skill] ?? "bg-gray-400"
              } mx-auto mb-1 flex items-center justify-center`}
            >
              <span className="text-white text-xs font-800">{skillLabel[0]}</span>
            </div>
            <p className="font-700 text-gray-900 text-sm">
              {session.cefr_level_at_session ?? "—"}
            </p>
            <p className="text-xs text-gray-400">Level</p>
          </div>
        </div>
      </div>

      {!completed && <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5"><h2 className="font-700 text-gray-900">Practice not completed</h2><p className="text-sm text-gray-500 mt-1">This session has not been evaluated. No score or feedback is available.</p></div>}

      {/* Score Breakdown */}
      {breakdownEntries.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h3 className="font-700 text-gray-900 mb-4">Score Breakdown</h3>
          <div className="space-y-3">
            {breakdownEntries.map(({ name, score: s }) => (
              <div key={name}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-sm text-gray-600">{name}</span>
                  <span className="text-sm font-700 text-gray-900">{s}%</span>
                </div>
                <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      skillBg[session.skill] ?? "bg-brand-600"
                    }`}
                    style={{ width: `${s}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Strengths */}
      {completed && review?.version !== 5 && feedback?.strengths && feedback.strengths.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <p className="text-xs font-700 text-success uppercase tracking-wide mb-3">
            What went well
          </p>
          <div className="space-y-2">
            {feedback.strengths.map((s) => (
              <div key={s} className="flex items-center gap-2.5 text-sm text-gray-700">
                <div className="w-1.5 h-1.5 rounded-full bg-success flex-shrink-0" />
                {s}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Improvements */}
      {completed && review?.version !== 5 && feedback?.improvements && feedback.improvements.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <p className="text-xs font-700 text-warning uppercase tracking-wide mb-3">
            Areas to improve
          </p>
          <div className="space-y-2">
            {feedback.improvements.map((s) => (
              <div key={s} className="flex items-center gap-2.5 text-sm text-gray-700">
                <div className="w-1.5 h-1.5 rounded-full bg-warning flex-shrink-0" />
                {s}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* AI Feedback */}
      {completed && review?.version !== 5 && feedback?.feedback && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center gap-2 mb-3">
            <div className="w-5 h-5 rounded-md bg-brand-50 flex items-center justify-center">
              <span className="text-brand-600 text-xs font-800">AI</span>
            </div>
            <p className="text-sm font-700 text-gray-900">Feedback</p>
          </div>
          <p className="text-sm text-gray-600 leading-relaxed">{feedback.feedback}</p>
        </div>
      )}

      {completed && <LearningReview key={id} review={review} writingData={session.skill === "writing" && writingResult?.identity === identity ? writingResult.data : undefined} ownerId={user?.id} />}
      {completed && reviewError && <p role="status" className="text-sm text-gray-500">{reviewError}</p>}
      {!panelistSavedOnly && <button
        onClick={() => navigate("/student/practice")}
        className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors"
      >
        Practice Again
      </button>}
    </div>
  );
}
