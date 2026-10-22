import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams, useLocation } from "react-router";
import { CheckCircle2, ArrowRight, ArrowLeft } from "lucide-react";
import { userError } from "../../lib/errors";

export default function GeneratePractice() {
  const navigate = useNavigate();
  const { chapterId, materialId } = useParams<{ chapterId: string; materialId: string }>();
  const location = useLocation();
  const { skill = "reading", materialTitle = "Material", chapterTitle = "Chapter" } = (location.state as any) ?? {};

  const started = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const action = useRef(crypto.randomUUID());
  const epoch = useRef(0);
  useEffect(() => {
    epoch.current++; action.current = crypto.randomUUID(); started.current = false;
    setBusy(false); setError("");
    return () => { epoch.current++; };
  }, [materialId, skill]);

  function open(actionId: string) {
    navigate(`/student/practice/${chapterId}/${materialId}/exercise${skill === "speaking" ? `?skill=speaking` : ""}`, {
      state: { skill, materialTitle, chapterTitle, practiceActionId: actionId },
    });
  }

  async function startExercise() {
    if (started.current) return;
    started.current = true;
    const attempt = epoch.current;
    setBusy(true); setError("");
    try {
      open(action.current);
    } catch (e) { if (epoch.current === attempt) setError(userError(e)); }
    finally { if (epoch.current === attempt) { started.current = false; setBusy(false); } }
  }

  const skillLabel = skill.charAt(0).toUpperCase() + skill.slice(1);
  const skillColors: Record<string, string> = {
    listening: "text-listen", speaking: "text-speak", reading: "text-read", writing: "text-write",
  };

  return (
    <div className="min-h-screen bg-page flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="mb-4 flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
        >
          <ArrowLeft size={16} /> Back
        </button>
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          {/* Icon */}
          <div className="w-16 h-16 rounded-2xl mx-auto mb-6 flex items-center justify-center bg-success-bg">
            <CheckCircle2 size={32} className="text-success" />
          </div>
          <h2 className="text-xl font-800 text-gray-900 mb-1">Ready to start</h2>
          <p className="text-sm text-gray-500 mb-8">
            Start to generate your personalized <span className={`font-600 ${skillColors[skill]}`}>{skillLabel}</span> exercise from the selected material.
          </p>

          {/* Summary */}
          <div className="bg-gray-50 rounded-xl p-4 text-left mb-6 text-sm space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-gray-500">Material</span>
              <span className="font-600 text-gray-900 text-right max-w-[200px] truncate">{materialTitle}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-500">Chapter</span>
              <span className="font-600 text-gray-900">{chapterTitle}</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-gray-500">Skill</span>
              <span className={`font-700 ${skillColors[skill]}`}>{skillLabel}</span>
            </div>
          </div>

          <button
              onClick={startExercise}
              disabled={busy}
              className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors flex items-center justify-center gap-2"
            >
              {busy ? "Checking practice…" : "Start Practice"} <ArrowRight size={16} />
          </button>
          {error && <p role="alert" className="text-sm text-red-600 mt-3">{error}</p>}

          <p className="text-xs text-gray-400 mt-4">
            Generation begins when you select Start Practice
          </p>
        </div>
      </div>
    </div>
  );
}
