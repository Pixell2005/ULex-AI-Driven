import ScoreMedallion from "./ScoreMedallion";
import type { EvaluateResponse } from "../lib/backend";
import { speakingContext, speakingCriteria, speakingReview, speakingSavedData } from "../lib/speaking-review";
import { performance } from "../lib/resultExperience";
import { panelistSavedOnly } from "../lib/panelist-mode";
import SpeakingCorrections, { orderedSpeakingFindings, useSpeakingCorrections } from "./SpeakingCorrections";

// Saved data only: no recorder, Blob, provider call or evaluation action.
export default function SpeakingSavedResult({ data, onNavigate, notice, ownerId }: { data: EvaluateResponse; onNavigate: (path:string)=>void; notice?:string; ownerId?:string }) {
  const metadata=useSpeakingCorrections(data,ownerId);
  const supplied=data.speaking_corrections != null;
  data=speakingSavedData(data);
  const context=speakingContext(data.speaking_context);
  const review=speakingReview(data);
  const band=performance(data.score);
  const scores=speakingCriteria.flatMap(name=>{
    const value=data.score_breakdown?.[name] ?? review?.criteria_reviews?.find(r=>r.criterion===name)?.score;
    return typeof value === "number" && Number.isInteger(value) && value>=0 && value<=100 ? [{name,value}] : [];
  });
  const date=context?.created_at ? new Date(context.created_at) : null;
  const seconds=context?.practice_seconds;
  const findings=orderedSpeakingFindings(metadata?.items ?? []);
  const priorities=[...new Set([...findings.slice(0,3).map(r=>r.explanation),...(data.improvements ?? [])])];
  const card="classroom-review-panel bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-3";
  return <div className="classroom-result-view p-4 sm:p-6 lg:p-8 max-w-2xl mx-auto space-y-5 min-w-0 [overflow-wrap:anywhere]">
    {notice && <p role="status" className="text-sm text-gray-500">{notice}</p>}
    <header className={card + " classroom-speaking-score"}>
      <p className="text-xs text-gray-500">Speaking · {context?.level ?? "Level unavailable"}{date && !Number.isNaN(date.getTime()) ? ` · ${date.toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"})}` : ""}</p>
      <h1 className="text-xl font-800 text-gray-900">{context?.material_title ?? "Speaking Practice"}</h1>
      <p className={`font-700 ${band.tone}`}>{band.label}</p>
      <div><h2 className="text-sm text-gray-500">Overall Score</h2><ScoreMedallion score={data.score} caption={false} /></div>
      {seconds != null && <p className="text-sm text-gray-600">Practice Time: {Math.floor(seconds/60)}:{String(seconds%60).padStart(2,"0")}</p>}
    </header>
    {context?.text && <section className={card}>
      <h2 className="font-700 text-gray-900">Speaking Context</h2>
      {context.context_kind === "MODEL_PARAPHRASE" && <p className="text-xs text-gray-500">Instructional paraphrase checked by AI against the material; not a direct quotation.</p>}
      <div tabIndex={0} role="region" aria-label="Speaking context text" className="bg-speak-bg rounded-xl p-4 text-sm text-gray-700 whitespace-pre-wrap break-words max-h-80 overflow-y-auto">{context.text}</div>
    </section>}
    <section className={card}>
      <h2 className="font-700 text-gray-900">Speaking Task</h2>
      <p className="text-sm text-gray-700 whitespace-pre-wrap">{context?.prompt ?? "Task unavailable for this older practice."}</p>
      {context?.instruction && <p className="text-sm text-gray-600 whitespace-pre-wrap">{context.instruction}</p>}
    </section>
    <section className={card}>
      <h2 className="font-700 text-gray-900">Your Transcript</h2>
      <p className="text-xs text-gray-500">{context?.transcript_origin === "server" ? "Transcript generated from your recording." : "Saved transcript; transcription details are unavailable for this older practice."}</p>
      {context?.transcript ? <SpeakingCorrections transcript={context.transcript} metadata={metadata} supplied={supplied} notice={data.speaking_corrections_notice} />
        : <p className="text-sm text-gray-700 whitespace-pre-wrap">Transcript unavailable for this older practice.</p>}
      <p className="text-xs text-gray-500">Audio is not stored after transcription.</p>
      <p className="text-xs text-gray-500">{context?.transcript_origin === "server" ? "Based on the server-generated speech transcript; audio features are not assessed." : "Saved feedback is shown below. Audio features are not assessed here."}</p>
      <p className="text-xs text-gray-500">Pronunciation and acoustic fluency: not assessed. The four scores describe the words and ideas in the transcript.</p>
    </section>
    {scores.length>0 && <section aria-label="Speaking criteria" className={card + " classroom-speaking-criteria"}>
      <h2 className="font-700 text-gray-900">Criteria</h2>
      {scores.map(s=><div key={s.name} className="flex justify-between gap-3 text-sm"><span className="capitalize">{s.name}</span><span className="font-700">{s.value}%</span></div>)}
    </section>}
    <section className={card}><h2 className="font-700 text-gray-900">Saved Feedback</h2><p className="text-sm text-gray-700 whitespace-pre-wrap">{data.feedback || "Feedback unavailable for this older practice."}</p></section>
    {data.strengths?.length ? <section className={card}><h2 className="font-700 text-success">Strengths</h2>{supplied && !metadata ? <p className="text-sm text-gray-600">Supporting correction metadata could not yet be confirmed. Your saved assessment is unchanged.</p>
      : <ul className="space-y-2 text-sm text-gray-700">{[...new Set(data.strengths)].map((s,i)=><li key={i}>{s}</li>)}</ul>}</section> : null}
    {data.improvements?.length ? <section className={card}><h2 className="font-700 text-warning">Areas to Improve</h2><ul className="space-y-2 text-sm text-gray-700">{priorities.map((s,i)=><li key={i}>{s}</li>)}</ul></section> : null}
    {review?.criteria_reviews && <section className={card}><h2 className="font-700 text-gray-900">Next learning goal</h2>
      <p className="text-sm text-gray-700">{findings.length ? `Practise this change: ${findings[0].suggestion}` : [...review.criteria_reviews].sort((a,b)=>Number(!!b.issue)-Number(!!a.issue)||a.score-b.score)[0].practice_tip}</p>
    </section>}
    {review?.criteria_reviews ? <section className={card}>
      <h2 className="font-700 text-gray-900">Criterion Review</h2>
      {review.criteria_reviews.map(c=><details key={c.criterion} className="border-t border-gray-100 pt-3 text-sm text-gray-700">
        <summary className="cursor-pointer font-700 capitalize">{c.criterion} — {c.score}%</summary>
        <div className="mt-3 space-y-2">
          <p><strong>What went well: </strong>{c.what_was_good}</p>
          <p><strong>{c.issue ? "Issue: " : "Assessment: "}</strong>{c.issue ?? c.explanation}</p>
          {metadata ? <p>{metadata.items.filter(r=>r.criterion===c.criterion).length} local findings recorded for this criterion; see the transcript details above.</p> : <>
          {c.evidence_from_student_answer && <blockquote className="bg-gray-50 rounded-xl p-3">Your words: “{c.evidence_from_student_answer}”</blockquote>}
          {c.correction && <p><strong>Correction: </strong>{c.correction}</p>}</>}
          {c.issue && <p><strong>Why: </strong>{c.explanation}</p>}
          {!metadata && c.improved_example && <p><strong>Improved Example: </strong>{c.improved_example}</p>}
          <p><strong>Practice tip: </strong>{c.practice_tip}</p>
        </div>
      </details>)}
    </section> : <p role="status" className="text-sm text-gray-500">Detailed review unavailable; your saved score and feedback are shown.</p>}
    {review?.improved_version && <section className={card}><h2 className="font-700 text-gray-900">Improved Example</h2><p className="text-xs text-gray-500">An example response for learning.</p><p className="text-sm text-gray-700 whitespace-pre-wrap">{review.improved_version}</p></section>}
    <nav aria-label="Practice review actions" className="space-y-3">
      {!panelistSavedOnly && <button onClick={()=>onNavigate("/student/practice")} className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm">Try Another Practice</button>}
      <button onClick={()=>onNavigate("/student/history")} className="w-full bg-gray-100 text-gray-700 py-3 rounded-xl font-600 text-sm">Back to History</button>
    </nav>
  </div>;
}
