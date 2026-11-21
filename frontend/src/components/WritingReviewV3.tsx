import type { LearningReview } from "../lib/backend";
export default function WritingReviewV3({review, showPracticeSuggestions = true}:{review:LearningReview; showPracticeSuggestions?:boolean}) {
 const task=review.task!,assessment=review.assessment!;
 return <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-5">
  <h2 className="font-700 text-gray-900">Writing Review</h2>
  <p className="text-sm text-gray-500">Relevance, coverage and writing quality are AI assessments, not independently verified facts.</p>
  <p className="text-sm whitespace-pre-wrap">{review.task_reference}</p>
  <p className="text-sm"><strong>AI relevance assessment: </strong>{assessment.relevance.status.replace(/_/g," ")}</p>
  {assessment.relevance.evidence&&<blockquote className="bg-gray-50 rounded-xl p-3 text-sm">Your words considered by the evaluator: “{assessment.relevance.evidence}”</blockquote>}
  <p className="text-sm text-gray-500">Measured word count: {review.answer_word_count}</p>
  <div className="space-y-3"><h3 className="font-700">Task coverage — AI assessment</h3>
   {assessment.coverage.map((r,i)=><div key={r.id} className="bg-gray-50 rounded-xl p-3 text-sm">
    <p>{task.requirements[i].text}</p><p className="font-600">{r.status.replace(/_/g," ")}</p>
    {r.evidence&&<blockquote className="mt-2">Your words: “{r.evidence}”</blockquote>}
   </div>)}
  </div>
  {review.criteria_reviews!.map((c,i)=><details key={c.criterion} open={c.feedback_mode!=="NO_ISSUE"} className="border-t border-gray-100 pt-4">
   <summary className="cursor-pointer font-700 capitalize">{c.criterion} · {c.score}%</summary>
   <div className="space-y-3 mt-3 text-sm break-words">
    <p>{c.feedback_mode==="NO_ISSUE"?"No issue identified by the evaluator.":c.feedback_mode==="LOCAL_CORRECTION"?"AI-identified grammar issue; this edit passed the supported operation checks.":"AI-identified developmental focus."}</p>
    {assessment.criteria[i].confidence==="MINOR_UNCERTAINTY"&&<p className="text-gray-500">The evaluator noted minor uncertainty that did not prevent assessment.</p>}
    {c.evidence_from_student_answer&&<blockquote className="bg-gray-50 rounded-xl p-3">Your words: “{c.evidence_from_student_answer}”</blockquote>}
    {c.feedback_mode==="LOCAL_CORRECTION"&&<><p><strong>Validated local edit: </strong>{c.correction}</p><p><strong>Operation: </strong>{assessment.criteria[i].operation!.kind.replace(/_/g," ")}</p></>}
    {c.feedback_mode==="DEVELOPMENTAL_FEEDBACK"&&<p><strong>Server recommendation: </strong>{c.guidance}</p>}
    {c.hypothetical_example&&<p><strong>Hypothetical example — not your statement: </strong>{c.hypothetical_example}</p>}
    {showPracticeSuggestions&&<p><strong>Practice suggestion: </strong>{c.practice_tip}</p>}
   </div>
  </details>)}
  <details className="border-t border-gray-100 pt-4"><summary className="cursor-pointer font-700">Your submitted writing</summary><p className="mt-3 whitespace-pre-wrap text-sm">{review.answer_text}</p></details>
 </section>;
}
