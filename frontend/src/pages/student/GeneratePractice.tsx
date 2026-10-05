import { useEffect, useState, useRef } from "react";
import { useNavigate, useParams, useLocation } from "react-router";
import { CheckCircle2, Sparkles, ArrowRight } from "lucide-react";

const steps = [
  { label: "Understanding selected material", delay: 600 },
  { label: "Adapting to your learning level", delay: 1400 },
  { label: "Preparing your exercise", delay: 2300 },
];

export default function GeneratePractice() {
  const navigate = useNavigate();
  const { chapterId, materialId } = useParams<{ chapterId: string; materialId: string }>();
  const location = useLocation();
  const { skill = "reading", materialTitle = "Material", chapterTitle = "Chapter" } = (location.state as any) ?? {};

  const [completedSteps, setCompletedSteps] = useState(0);
  const [ready, setReady] = useState(false);
  const started = useRef(false);

  useEffect(() => {
    const timers: ReturnType<typeof setTimeout>[] = [];
    steps.forEach(({ delay }, i) => {
      timers.push(setTimeout(() => setCompletedSteps(i + 1), delay));
    });
    timers.push(setTimeout(() => setReady(true), 3200));
    return () => timers.forEach(clearTimeout);
  }, []);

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
          <div className={`w-16 h-16 rounded-2xl mx-auto mb-6 flex items-center justify-center ${
            ready ? "bg-success-bg" : "bg-brand-50"
          } transition-colors duration-500`}>
            {ready ? (
              <CheckCircle2 size={32} className="text-success" />
            ) : (
              <Sparkles size={28} className="text-brand-500 animate-pulse" />
            )}
          </div>

          <h2 className="text-xl font-800 text-gray-900 mb-1">
            {ready ? "Practice Ready!" : "Creating your practice..."}
          </h2>

          {!ready && (
            <p className="text-sm text-gray-500 mb-8">
              Personalizing a <span className={`font-600 ${skillColors[skill]}`}>{skillLabel}</span> exercise
            </p>
          )}

          {ready && (
            <p className="text-sm text-gray-500 mb-8">
              Your personalized <span className={`font-600 ${skillColors[skill]}`}>{skillLabel}</span> practice is ready.
            </p>
          )}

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

          {/* Steps */}
          <div className="space-y-3 mb-8">
            {steps.map(({ label }, i) => (
              <div key={i} className={`flex items-center gap-3 transition-all duration-300 ${completedSteps > i ? "opacity-100" : "opacity-30"}`}>
                <div className={`w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0 transition-colors ${
                  completedSteps > i ? "bg-success" : "bg-gray-200"
                }`}>
                  <CheckCircle2 size={12} className="text-white" />
                </div>
                <span className="text-sm text-gray-600 text-left">{label}</span>
              </div>
            ))}
            {!ready && (
              <div className="flex items-center gap-3 opacity-60">
                <div className="w-5 h-5 rounded-full border-2 border-brand-400 border-t-transparent animate-spin flex-shrink-0" />
                <span className="text-sm text-gray-600">Creating your personalized exercise...</span>
              </div>
            )}
          </div>

          {ready && (
            <button
              onClick={startExercise}
              className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors flex items-center justify-center gap-2"
            >
              Start Practice <ArrowRight size={16} />
            </button>
          )}

          <p className="text-xs text-gray-400 mt-4">
            Personalized for your level · Generated from your selected material
          </p>
        </div>
      </div>
    </div>
  );
}
