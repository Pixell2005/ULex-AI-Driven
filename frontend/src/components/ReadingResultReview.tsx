import { useEffect, useId, useRef, useState } from "react";
import type { EvaluateResponse, LearningReview as Review } from "../lib/backend";
import { hasReadingEvidence, savedReadingContext, verifyReadingEvidence, type ReadingEvidence, type ReadingQuestion } from "../lib/reading-evidence";
import { questionFeedback } from "../lib/resultExperience";
import LearningReview from "./LearningReview";
import ReadingSavedContext from "./ReadingSavedContext";

function ReadingQuestionReview({ question: q, evidence, passageId, selected, onNavigate }: {
  question: ReadingQuestion;
  evidence?: ReadingEvidence;
  passageId: string;
  selected: boolean;
  onNavigate: (trigger: HTMLButtonElement) => void;
}) {
  const feedback = questionFeedback(q, false);
  const modern = hasReadingEvidence(q);
  const quote = evidence?.status === "ANCHORED" ? evidence.anchor.quote
    : evidence?.status === "AMBIGUOUS" ? evidence.quote : !modern ? q.evidence : null;
  const canNavigate = evidence?.status === "ANCHORED" || evidence?.status === "GLOBAL_CONTEXT";
  const global = evidence?.status === "GLOBAL_CONTEXT";
  return <article className="result-review min-w-0 rounded-xl border border-gray-200 p-4 space-y-3 text-sm text-gray-700 [overflow-wrap:anywhere]">
    <div className="flex flex-wrap justify-between gap-2">
      <h3 className="font-700 text-gray-900">Question {q.question_index + 1}</h3>
      <span className={`font-700 ${q.is_correct ? "text-success" : "text-danger"}`}>{q.is_correct ? "✓ Correct" : "✗ Incorrect"}</span>
    </div>
    <p className="font-600 text-gray-900">{q.question}</p>
    <p className={`rounded-lg px-3 py-2 ${q.is_correct ? "bg-success-bg" : "bg-warning-bg"}`}>
      <span className="block text-xs font-700">{q.is_correct ? "Your answer (correct)" : "Your answer"}</span>{q.selected_answer}
    </p>
    {!q.is_correct && <p className="rounded-lg bg-success-bg px-3 py-2"><span className="block text-xs font-700">Correct answer</span>{q.correct_answer}</p>}
    <details open={!q.is_correct} className="mt-4 border-t border-gray-100 pt-4">
      <summary className="font-700 text-brand-600 cursor-pointer focus-visible:outline-2 focus-visible:outline-brand-600">
        {q.is_correct ? "Explore this answer" : "Review this answer"}
      </summary>
      <div className="mt-3 min-w-0 rounded-xl border border-brand-100 bg-brand-50 p-4 space-y-3">
        <p className="text-xs text-gray-500">Review focus: {feedback.focus}</p>
        {q.legacy_review === false ? <>
          <div><h4 className="font-700 text-gray-900">Why this answer is correct</h4><p className="mt-1">{q.explanation}</p></div>
          {!q.is_correct && q.selected_explanation && <div>
            <h4 className="font-700 text-gray-900">Why your answer is incorrect</h4><p className="mt-1">{q.selected_explanation}</p>
          </div>}
        </> : <><p className="text-xs text-gray-500">Limited review: a detailed explanation is unavailable for this attempt.</p><p>{feedback.explanation}</p></>}
        {quote && <blockquote className="rounded-lg bg-gray-50 p-3 whitespace-pre-wrap">
          <span className="block font-700 text-gray-900">{modern ? "Evidence from the passage" : "Saved excerpt"}</span>{quote}
        </blockquote>}
        {evidence?.status === "AMBIGUOUS" && <p className="text-xs text-gray-600">This excerpt appears more than once in the passage. A specific location could not be confirmed.</p>}
        {global && <p className="text-xs text-gray-600">This question draws on the full passage.</p>}
        {modern && (!evidence || evidence.status === "UNAVAILABLE") && <p className="text-xs text-gray-600">Specific passage evidence is unavailable.</p>}
        {canNavigate && <button type="button" aria-controls={passageId} aria-pressed={selected}
          aria-label={`${global ? "Read the full passage" : "Show in passage"} for Question ${q.question_index + 1}`}
          onClick={event => onNavigate(event.currentTarget)}
          className="min-h-9 rounded-lg border border-brand-200 bg-white px-3 py-1.5 font-700 text-brand-700 focus-visible:outline-2 focus-visible:outline-brand-600">
          {global ? "Read the full passage" : "Show in passage"}
        </button>}
        <p><span className="font-600">Practice tip: </span>{feedback.tip}</p>
      </div>
    </details>
  </article>;
}

/** Renders the existing saved passage and Answer Review cards in their original order. */
export default function ReadingResultReview({ data, review }: { data: EvaluateResponse; review: Review | null }) {
  const passageId = useId();
  const passageRef = useRef<HTMLDivElement>(null);
  const anchorRef = useRef<HTMLElement>(null);
  const rows = review?.question_reviews;
  const passage = savedReadingContext(data.reading_context)?.passage;
  const snapshot = JSON.stringify([data.session_id, passage, rows]);
  const [checked, setChecked] = useState<{ snapshot: string; rows: ReadingEvidence[] } | null>(null);
  const [selection, setSelection] = useState<{ snapshot: string; index: number; trigger: HTMLButtonElement } | null>(null);

  useEffect(() => {
    if (!passage || !rows?.some(hasReadingEvidence)) return;
    let current = true;
    verifyReadingEvidence(passage, rows).then(result => {
      if (current) setChecked({ snapshot, rows: result });
    });
    return () => { current = false; };
  }, [passage, rows, snapshot]);

  const evidence = checked?.snapshot === snapshot ? checked.rows : [];
  const selected = selection?.snapshot === snapshot ? selection : null;
  const selectedEvidence = selected ? evidence[selected.index] : undefined;
  const anchor = selectedEvidence?.status === "ANCHORED" ? selectedEvidence.anchor : null;
  const global = selectedEvidence?.status === "GLOBAL_CONTEXT";

  useEffect(() => {
    if (global && passageRef.current) passageRef.current.scrollTop = 0;
    const target = anchor ? anchorRef.current : global ? passageRef.current : null;
    target?.focus({ preventScroll: true });
    target?.scrollIntoView?.({ block: "nearest" });
  }, [anchor, global, selected]);

  return <>
    <ReadingSavedContext data={data} passageId={passageId} passageRef={passageRef} anchorRef={anchorRef}
      active={selected && (anchor || global) ? { question: selected.index + 1, anchor } : undefined}
      onEscape={() => { setSelection(null); selected?.trigger.focus(); }} />
    <LearningReview review={review} skill="reading" renderReadingQuestion={q =>
      <ReadingQuestionReview key={q.question_index} question={q} evidence={evidence[q.question_index]}
        passageId={passageId} selected={selected?.index === q.question_index}
        onNavigate={trigger => setSelection({ snapshot, index: q.question_index, trigger })} />} />
  </>;
}
