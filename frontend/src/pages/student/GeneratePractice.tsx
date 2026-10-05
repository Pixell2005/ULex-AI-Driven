import { useRef } from "react";
import { useNavigate, useParams, useLocation } from "react-router";
import { CheckCircle2, ArrowRight } from "lucide-react";

export default function GeneratePractice() {
  const navigate = useNavigate();
  const { chapterId, materialId } = useParams<{ chapterId: string; materialId: string }>();
  const location = useLocation();
  const { skill = "reading", materialTitle = "Material", chapterTitle = "Chapter" } = (location.state as any) ?? {};

  const started = useRef(false);

  function startExercise() {
    if (started.current) return;
    started.current = true;
    navigate(`/student/practice/${chapterId}/${materialId}/exercise`, {
      state: { skill, materialTitle, chapterTitle, practiceActionId: crypto.randomUUID() },
    });
  }

  const skillLabel = skill.charAt(0).toUpperCase() + skill.slice(1);
  const skillColors: Record<string, string> = {
    listening: "text-listen", speaking: "text-speak", reading: "text-read", writing: "text-write",
  };

  return (
    <div className="min-h-screen bg-page flex items-center justify-center p-4">
      <div className="w-full max-w-md">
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
              className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors flex items-center justify-center gap-2"
            >
              Start Practice <ArrowRight size={16} />
          </button>

          <p className="text-xs text-gray-400 mt-4">
            Generation begins when you select Start Practice
          </p>
        </div>
      </div>
    </div>
  );
}
