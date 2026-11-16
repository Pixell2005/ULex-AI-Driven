import type { EvaluateResponse } from "../lib/backend";
import { resultExperience, performance, reviewAudioAvailable } from "../lib/resultExperience";
import LearningReview from "./LearningReview";
import { ArrowRight, CheckCircle2, BookOpen } from "lucide-react";
import "./result-experience.css";
import SpeakingSavedResult from "./SpeakingSavedResult";
import ListeningResultReview from "./ListeningResultReview";
import ReadingResultReview from "./ReadingResultReview";
import { writingBand } from "../lib/writing-band";
import { panelistSavedOnly } from "../lib/panelist-mode";

// Presentation only: data must come from the owning Student's completed review.
export default function ResultExperience({ data, onNavigate, ownerId }: { data: EvaluateResponse; onNavigate: (path: string) => void; ownerId?: string }) {
  if (data.skill === "speaking") return <SpeakingSavedResult data={data} onNavigate={onNavigate} ownerId={ownerId} />;
  const model = resultExperience(data);
  const label = data.skill.charAt(0).toUpperCase() + data.skill.slice(1);
  const criteria = model.review?.criteria_reviews;
  return <div className="result-experience p-4 sm:p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
    <header className="text-center">
      <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gray-50 mb-3"><CheckCircle2 size={32} className={model.band.tone} /></div>
      <h1 className="text-2xl font-800 text-gray-900">{model.band.heading}</h1>
      <p className="text-sm text-gray-600 mt-2">{model.band.message}</p>
    </header>
    <section aria-label="Practice score" className="result-score bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div><p className={`text-5xl font-800 ${model.band.tone}`}>{data.score}%</p><p className="text-sm text-gray-500 mt-1">Overall score</p></div>
        <div className="space-y-1"><p className="font-700 text-gray-900">{label}</p><p className={`font-700 text-sm ${model.band.tone}`}>{model.band.label}</p>
          {model.rows && <p className="text-sm text-gray-600">{model.rows.filter(q => q.is_correct).length} of {model.rows.length} correct</p>}</div>
      </div>
      {data.skill === "speaking" && <p className="mt-4 text-xs text-gray-500">Transcript content and language only.</p>}
    </section>
    {model.breakdown.length > 0 && <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
      <h2 className="font-700 text-gray-900">Question outcomes</h2>
      <p className="text-xs text-gray-500 mt-1 mb-3">{model.rows?.every(q => q.legacy_review === false) ? "Grouped by the question types in this practice." : "Grouped by review focus recognized in the question wording."} These are results for this attempt, not a mastery rating.</p>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">{model.breakdown.map(g => <div key={g.name} className="rounded-xl bg-gray-50 p-3 text-sm">
        <span className="font-600">{g.name}</span><p className={g.correct === g.total ? "text-success" : "text-gray-700"}>{g.total === 1 ? (g.correct ? "✓ Correct" : "✗ Incorrect") : `${g.correct} of ${g.total} correct`}</p>
      </div>)}</div>
    </section>}
    {criteria && <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-3">
      <h2 className="font-700 text-gray-900">Criterion scores</h2>
      {criteria.map(c => <div key={c.criterion} className="flex flex-wrap justify-between gap-2 text-sm"><span className="capitalize">{c.criterion}</span><span className={performance(c.score).tone}>{c.score}% · {data.skill === "writing" ? writingBand(model.review, c.score)?.label ?? "Saved criterion score" : performance(c.score).label}</span></div>)}
    </section>}
    {model.review?.version !== 5 && <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <section className="bg-success-bg border border-success/20 rounded-2xl p-4"><h2 className="text-sm font-700 text-success mb-2">What went well</h2><ul className="space-y-2 text-sm text-gray-700">{model.well.map((s,i) => <li key={i}>{s}</li>)}</ul></section>
      <section className="bg-warning-bg border border-warning/20 rounded-2xl p-4"><h2 className="text-sm font-700 text-warning mb-2">{model.rows?.every(q => q.is_correct) ? "Next practice" : "Needs more practice"}</h2><ul className="space-y-2 text-sm text-gray-700">{(model.priorities.length ? model.priorities : ["Detailed priorities are unavailable for this saved attempt."]).map((s,i) => <li key={i}>{s}</li>)}</ul></section>
    </div>}
    {model.review?.version !== 5 && <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
      <h2 className="flex gap-2 items-center font-700 text-gray-900 mb-3"><BookOpen size={18} aria-hidden="true" />Learning feedback</h2>
      <p className="text-sm text-gray-700 leading-relaxed">{model.summary}</p>
      {!model.rows && !criteria && <p className="text-xs text-gray-500 mt-2">Saved feedback; detailed review unavailable.</p>}
    </section>}
    {data.skill === "listening" ? <ListeningResultReview key={data.session_id} data={data} review={model.review} />
      : data.skill === "reading" ? <ReadingResultReview data={data} review={model.review} />
      : <LearningReview review={model.review} skill={data.skill} audioReviewAvailable={reviewAudioAvailable(data)} writingData={data.skill === "writing" ? data : undefined} ownerId={ownerId} />}
    <nav aria-label={panelistSavedOnly ? "Saved result actions" : "Next practice actions"} className="space-y-3">
      {!panelistSavedOnly && <button onClick={() => onNavigate("/student/practice")} className="w-full bg-brand-600 text-white py-3 px-4 rounded-xl font-700 text-sm hover:bg-brand-700 transition-colors flex items-center justify-center gap-2">Try Another Practice <ArrowRight size={16} /></button>}
      <button onClick={() => onNavigate("/student/history")} className="w-full bg-gray-100 text-gray-700 py-3 px-4 rounded-xl font-600 text-sm hover:bg-gray-200 transition-colors">View History</button>
    </nav>
  </div>;
}
