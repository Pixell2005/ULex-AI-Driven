import { validReview } from "../lib/review";
import { useState, type ReactNode } from "react";
import type { EvaluateResponse, LearningReview as Review } from "../lib/backend";
import type { ReadingQuestion } from "../lib/reading-evidence";
import type { ListeningQuestion } from "../lib/listening-evidence";
import { questionFeedback } from "../lib/resultExperience";
import "./result-experience.css";
import WritingReviewV4 from "./WritingReviewV4";
import WritingReviewAIFirst from "./WritingReviewAIFirst";
import WritingReviewV3 from "./WritingReviewV3";

export default function LearningReview({ review, skill, audioReviewAvailable = false, writingData, ownerId, renderReadingQuestion, listening }: {
  review?: Review | null; skill?: string; audioReviewAvailable?: boolean; writingData?: EvaluateResponse; ownerId?: string;
  renderReadingQuestion?: (question: ReadingQuestion) => ReactNode;
  listening?: { question: (question: ListeningQuestion) => ReactNode; transcript: () => ReactNode };
}) {
  const [showTranscript, setShowTranscript] = useState(false);
  if (!validReview(review)) return null;
  if (review.version === 5) return <WritingReviewAIFirst review={review} data={writingData} ownerId={ownerId} />;
  if (review.version === 4) return <WritingReviewV4 review={review} />;
  if (review.version === 3) return <WritingReviewV3 review={review} />;
  return <div className="classroom-learning-review space-y-5">
    {review.question_reviews && <section className="classroom-review-panel bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-5">
      <h2 className="font-700 text-gray-900">Answer Review</h2>
      <p className="text-sm text-gray-500">{review.correct_count} of {review.total_questions} correct</p>
      <p className="text-xs text-gray-500">Open a correct answer to explore it. Missed answers are open so you can start there.</p>
      {review.question_reviews.map(q => {
        if (skill === "reading" && renderReadingQuestion) return renderReadingQuestion(q);
        if (skill === "listening" && listening) return listening.question(q);
        const feedback = questionFeedback(q, skill ? skill === "listening" : Boolean(review.transcript), audioReviewAvailable, Boolean(review.transcript));
        return <article key={q.question_index} className="result-review rounded-xl border border-gray-200 p-4 space-y-3 text-sm text-gray-700">
          <div className="flex flex-wrap justify-between gap-2"><h3 className="font-700 text-gray-900">Question {q.question_index + 1}</h3>
            <span className={`font-700 ${q.is_correct ? "text-success" : "text-danger"}`}>{q.is_correct ? "✓ Correct" : "✗ Incorrect"}</span></div>
          <p className="font-600 text-gray-900">{q.question}</p>
          <p>Your answer: <span className="font-600">{q.selected_answer}</span></p>
          {!q.is_correct && <p>Correct answer: <span className="font-700 text-gray-900">{q.correct_answer}</span></p>}
          <details open={!q.is_correct} className="mt-4 border-t border-gray-100 pt-4">
            <summary className="font-700 text-brand-600 cursor-pointer">{q.is_correct ? "Explore this answer" : "Review this answer"}</summary>
            <div className="mt-3 min-w-0 rounded-xl border border-brand-100 bg-brand-50 p-4 space-y-3 break-words">
              <p className="text-xs text-gray-500">Review focus: {feedback.focus}</p>
              {q.legacy_review === false || q.listening_native === true ? <>
                <div><h4 className="font-700 text-gray-900">{q.is_correct ? "Why is this correct?" : "Why is the correct answer correct?"}</h4><p className="mt-1">{q.explanation}</p></div>
                {!q.is_correct && <div><h4 className="font-700 text-gray-900">Why isn't your answer the best choice?</h4><p className="mt-1">{q.selected_explanation}</p></div>}
              </> : <><p className="text-xs text-gray-500">Limited review: a detailed explanation is unavailable for this attempt.</p><p>{feedback.explanation}</p></>}
              {q.evidence && <blockquote className="bg-gray-50 rounded-xl p-3"><span className="font-600">{q.legacy_review === false ? "Evidence from the passage: " : `Context from the ${review.transcript ? "transcript" : "passage"}: `}</span>“{q.evidence}”</blockquote>}
              <p><span className="font-600">Practice tip: </span>{feedback.tip}</p>
            </div>
          </details>
        </article>;
      })}
    </section>}
    {skill === "listening" && listening ? listening.transcript() : review.transcript && <section className="classroom-review-panel bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
      <button type="button" aria-expanded={showTranscript} onClick={() => setShowTranscript(v => !v)} className="text-sm font-700 text-brand-600">
        {showTranscript ? "Hide Transcript" : "Show Transcript"}
      </button>
      {showTranscript && <p className="mt-3 text-sm text-gray-700 whitespace-pre-wrap">{review.transcript}</p>}
    </section>}
    {review.criteria_reviews && <section className="classroom-review-panel bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-4">
      <h2 className="font-700 text-gray-900">Corrective Feedback</h2>
      {review.basis && <p className="text-xs text-gray-500">{review.basis.includes("transcript") ? "Based on the content and language of your transcript only." : review.basis}</p>}
      {review.version === 2 && review.skill === "writing" && <p className="text-sm text-gray-500">Task: {review.task_reference}</p>}
      {review.criteria_reviews.map(c => <details key={c.criterion} className="border-t border-gray-100 pt-3 text-sm text-gray-700">
        <summary className="cursor-pointer font-700 text-gray-900 capitalize">{c.criterion} — {c.score}%</summary>
        <div className="mt-3 space-y-2">
          {review.version === 2 && c.feedback_mode === "DEVELOPMENTAL_FEEDBACK" ? <>
            <p><strong>Development focus: </strong>{c.issue}</p>
            {c.evidence_from_student_answer && <blockquote className="bg-gray-50 rounded-xl p-3">Your words: “{c.evidence_from_student_answer}”</blockquote>}
            <p><strong>Suggested next step: </strong>{c.guidance}</p>
            {c.hypothetical_example && <p><strong>Hypothetical example — not your statement: </strong>{c.hypothetical_example}</p>}
          </> : <>
          <p><strong>What went well: </strong>{c.what_was_good}</p>
          <p><strong>{c.issue ? "Issue: " : "Handled well: "}</strong>{c.issue ?? c.explanation}</p>
          {c.evidence_from_student_answer && <blockquote className="bg-gray-50 rounded-xl p-3">Your words: “{c.evidence_from_student_answer}”</blockquote>}
          {c.correction && <p><strong>Correction: </strong>{c.correction}</p>}
          {c.issue && <p><strong>Why: </strong>{c.explanation}</p>}
          {c.improved_example && <p><strong>AI example: </strong>{c.improved_example}</p>}
          </>}
          <p><strong>Practice tip: </strong>{c.practice_tip}</p>
        </div>
      </details>)}
      {review.improved_version && <div className="bg-gray-50 rounded-xl p-4"><h3 className="font-700 mb-2">Improved version — AI learning example</h3><p className="text-sm whitespace-pre-wrap">{review.improved_version}</p></div>}
    </section>}
  </div>;
}
