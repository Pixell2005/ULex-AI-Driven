import { BookOpen, Headphones, Mic, PenLine } from "lucide-react";

const icons = { reading: BookOpen, listening: Headphones, speaking: Mic, writing: PenLine };

export default function ExerciseGenerating({ skill, level }: { skill: string; level: string }) {
  const Icon = icons[skill as keyof typeof icons] ?? BookOpen;
  const label = skill.charAt(0).toUpperCase() + skill.slice(1);

  return <section className="exercise-generating" role="status" aria-live="polite" aria-atomic="true">
    <div className="exercise-generating-art" aria-hidden="true">
      <span className="exercise-generating-orbit" />
      <div className="exercise-generating-sheet">
        <Icon size={26} strokeWidth={1.6} />
        <span /><span /><span />
      </div>
    </div>
    <p className="text-xs font-600 tracking-wide text-brand-500">{label} practice{level ? ` · ${level}` : ""}</p>
    <h2 className="text-xl font-700 tracking-tight text-gray-900">Preparing your exercise</h2>
    <p className="max-w-sm text-sm leading-relaxed text-gray-500">
      Your material is being used to create and check your questions.
    </p>
    <div className="exercise-generating-track" aria-hidden="true"><span /></div>
    <p className="text-xs leading-relaxed text-gray-500">This may take a moment. Please keep this page open.</p>
  </section>;
}
