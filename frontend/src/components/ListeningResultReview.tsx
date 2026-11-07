import { useEffect, useId, useRef, useState } from "react";
import type { EvaluateResponse, LearningReview as Review } from "../lib/backend";
import { hasListeningEvidence, verifyListeningEvidence, type ListeningEvidence, type ListeningQuestion } from "../lib/listening-evidence";
import { questionFeedback, reviewAudioAvailable } from "../lib/resultExperience";
import LearningReview from "./LearningReview";
import ListeningSavedContext from "./ListeningSavedContext";

function ListeningQuestionReview({ question: q, evidence, script, scriptId, selected, audioAvailable, onNavigate }: {
  question: ListeningQuestion;
  evidence?: ListeningEvidence;
  script?: string | null;
  scriptId: string;
  selected: boolean;
  audioAvailable: boolean;
  onNavigate: (trigger: HTMLButtonElement) => void;
}) {
  const number = q.question_index + 1;
  const modern = hasListeningEvidence(q);
  const feedback = questionFeedback(q, true, audioAvailable, Boolean(script));
  const savedExcerpt = !modern && q.evidence && script?.includes(q.evidence) ? q.evidence : null;
  const quote = evidence?.status === "ANCHORED" ? evidence.anchor.quote
    : evidence?.status === "AMBIGUOUS" ? evidence.quote : savedExcerpt;
  const global = evidence?.status === "GLOBAL_CONTEXT";
  const navigateLabel = global ? "Read the full script" : "Show in script";

  return <article className="result-review min-w-0 rounded-xl border border-gray-200 p-4 space-y-3 text-sm text-gray-700">
    <div className="flex flex-wrap justify-between gap-2">
      <h3 className="font-700 text-gray-900">Question {number}</h3>
      <span className={`font-700 ${q.is_correct ? "text-success" : "text-danger"}`}>{q.is_correct ? "✓ Correct" : "✗ Incorrect"}</span>
    </div>
    <p className="font-600 text-gray-900">{q.question}</p>
    <p className={`rounded-lg px-3 py-2 ${q.is_correct ? "bg-success-bg" : "bg-warning-bg"}`}>
      <span className="block text-xs font-700">{q.is_correct ? "Your answer (correct)" : "Your answer"}</span>{q.selected_answer}
    </p>
    {!q.is_correct && <p className="rounded-lg bg-success-bg px-3 py-2"><span className="block text-xs font-700">Correct answer</span>{q.correct_answer}</p>}
    <details open={!q.is_correct} className="mt-4 border-t border-gray-100 pt-4">
      <summary className="font-700 text-brand-600 cursor-pointer">{q.is_correct ? "Explore this answer" : "Review this answer"}</summary>
      <div className="mt-3 min-w-0 rounded-xl border border-brand-100 bg-brand-50 p-4 space-y-3">
        <p className="text-xs text-gray-500">Review focus: {feedback.focus}</p>
        {q.listening_native ? <div>
          <h4 className="font-700 text-gray-900">Why this answer is correct</h4>
          <p className="mt-1">{q.explanation}</p>
        </div> : <p className="text-xs text-gray-500">A detailed explanation is unavailable for this saved attempt.</p>}
        {!q.is_correct && q.listening_native && q.selected_explanation && <div>
          <h4 className="font-700 text-gray-900">Why your answer is incorrect</h4>
          <p className="mt-1">{q.selected_explanation}</p>
        </div>}
        {quote && <blockquote className="rounded-lg bg-gray-50 p-3 whitespace-pre-wrap">
          <span className="block font-700 text-gray-900">{modern ? "Evidence from the script" : "Saved excerpt"}</span>{quote}
        </blockquote>}
        {evidence?.status === "AMBIGUOUS" && <p className="text-xs text-gray-600">This excerpt appears more than once in the script. A specific location could not be confirmed.</p>}
        {global && <p className="text-xs text-gray-600">This question draws on the full script.</p>}
        {modern && (!script || evidence?.status === "UNAVAILABLE") && <p className="text-xs text-gray-600">Specific script evidence is unavailable.</p>}
        {(evidence?.status === "ANCHORED" || global) && <button type="button" aria-controls={scriptId} aria-pressed={selected}
          aria-label={`${navigateLabel} for Question ${number}`} onClick={event => onNavigate(event.currentTarget)}
          className="rounded-lg border border-brand-200 bg-white px-3 py-1.5 font-700 text-brand-700">
          {navigateLabel}
        </button>}
        <p><span className="font-600">Practice tip: </span>{feedback.tip}</p>
      </div>
    </details>
  </article>;
}

/** Keeps the saved task, Answer Review and transcript in their original order. */
export default function ListeningResultReview({ data, review }: { data: EvaluateResponse; review: Review | null }) {
  const scriptId = useId();
  const scriptRef = useRef<HTMLDivElement>(null);
  const markRef = useRef<HTMLElement>(null);
  const rows = review?.question_reviews;
  const script = review?.transcript;
  const snapshot = JSON.stringify([data.session_id, script, rows]);
  const [checked, setChecked] = useState<{ snapshot: string; rows: ListeningEvidence[] } | null>(null);
  const [selection, setSelection] = useState<{ snapshot: string; index: number; trigger: HTMLButtonElement } | null>(null);
  const [expanded, setExpanded] = useState(false);
  const audioAvailable = reviewAudioAvailable(data);

  useEffect(() => {
    if (!script || !rows?.some(hasListeningEvidence)) return;
    let current = true;
    verifyListeningEvidence(script, rows).then(result => {
      if (current) setChecked({ snapshot, rows: result });
    });
    return () => { current = false; };
  }, [script, rows, snapshot]);

  const evidence = checked?.snapshot === snapshot ? checked.rows : [];
  const selected = selection?.snapshot === snapshot ? selection : null;
  const selectedEvidence = selected ? evidence[selected.index] : undefined;
  const anchor = selectedEvidence?.status === "ANCHORED" ? selectedEvidence.anchor : null;
  const global = selectedEvidence?.status === "GLOBAL_CONTEXT";
  const points = anchor && script ? Array.from(script) : [];

  useEffect(() => {
    if (global && scriptRef.current) scriptRef.current.scrollTop = 0;
    const target = anchor ? markRef.current : global ? scriptRef.current : null;
    target?.focus({ preventScroll: true });
    target?.scrollIntoView?.({ block: "nearest" });
  }, [anchor, global, selected]);

  return <>
    <ListeningSavedContext data={data} />
    <LearningReview review={review} skill="listening" listening={{
      question: q => <ListeningQuestionReview key={q.question_index} question={q} evidence={evidence[q.question_index]}
        script={script} scriptId={scriptId} selected={selected?.index === q.question_index} audioAvailable={audioAvailable}
        onNavigate={trigger => { setExpanded(true); setSelection({ snapshot, index: q.question_index, trigger }); }} />,
      transcript: () => script && <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <button type="button" aria-expanded={expanded} aria-controls={scriptId} className="text-sm font-700 text-brand-600"
          onClick={() => { setExpanded(!expanded); setSelection(null); }}>
          {expanded ? "Hide Transcript" : "Show Transcript"}
        </button>
        {selected && (anchor || global) && <p role="status" className="text-xs font-600 text-brand-800">
          {anchor ? "Evidence" : "Full script"} for Question {selected.index + 1}
        </p>}
        <div id={scriptId} hidden={!expanded} ref={scriptRef} tabIndex={-1} role="region" aria-label="Saved Listening script"
          onKeyDown={event => { if (event.key === "Escape" && selected) {
            event.stopPropagation(); setSelection(null); selected.trigger.focus();
          } }}
          className="mt-3 max-h-96 overflow-y-auto text-sm text-gray-700 whitespace-pre-wrap [overflow-wrap:anywhere] focus-visible:outline-2 focus-visible:outline-brand-600">
          {expanded && (anchor ? <>{points.slice(0, anchor.start).join("")}<mark ref={markRef} tabIndex={-1}
            aria-label={`Evidence for Question ${selected!.index + 1}: ${anchor.quote}`}
            className="rounded bg-amber-100 text-gray-900 underline decoration-amber-700 decoration-2 underline-offset-2 focus-visible:outline-2 focus-visible:outline-brand-600"
            >{anchor.quote}</mark>{points.slice(anchor.end).join("")}</> : script)}
        </div>
      </section>,
    }} />
  </>;
}
