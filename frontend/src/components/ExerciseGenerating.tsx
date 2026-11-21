export default function ExerciseGenerating({ skill, level }: { skill: string; level: string }) {
  const label = skill.charAt(0).toUpperCase() + skill.slice(1);

  return <section className="exercise-generating" role="status" aria-live="polite" aria-atomic="true">
    <div className="exercise-generating-art" aria-hidden="true">
      <div className="exercise-generating-shadow" />
      <div className="exercise-generating-book">
        <div className="exercise-generating-cover" />
        <div className="exercise-generating-left"><div className="exercise-generating-lines" /></div>
        <div className="exercise-generating-right"><div className="exercise-generating-lines" /></div>
        <div className="exercise-generating-turn"><div className="exercise-generating-lines" /></div>
        <div className="exercise-generating-spine" />
      </div>
    </div>
    <p className="text-xs font-600 tracking-wide text-brand-500">{label} practice{level ? ` · ${level}` : ""}</p>
    <h2 className="text-xl font-700 tracking-tight text-gray-900">Preparing your exercise</h2>
    <p className="max-w-sm text-sm leading-relaxed text-gray-500">
      Your material is being used to create and check your questions.
    </p>
    <p className="text-xs leading-relaxed text-gray-500">This may take a moment. Please keep this page open.</p>
  </section>;
}
