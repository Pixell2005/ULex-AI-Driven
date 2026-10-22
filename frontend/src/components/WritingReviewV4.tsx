import type { LearningReview } from "../lib/backend";
import WritingReviewV3 from "./WritingReviewV3";

export default function WritingReviewV4({ review }: { review: LearningReview }) {
  return <div className="space-y-5">
    <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-4">
      <h2 className="font-700">Your Writing Score Explained</h2>
      <p className="text-sm text-gray-500">Provisional ULex rubric — awaiting Teacher validation. Bands describe this task at {review.task!.level}; they are not official CEFR percentages. Exact excerpts illustrate AI judgments, rather than independently proving them.</p>
      <p className="text-sm">Content, Grammar, Vocabulary and Organization each contribute 25%. The total is calculated by the server.</p>
      {review.score_explanations!.map(x => <article key={x.criterion} className="border-t border-gray-100 pt-4 space-y-2 text-sm">
        <h3 className="font-700 capitalize">{x.criterion} · {review.assessment!.score_breakdown[x.criterion]}%</h3>
        <p>{x.interpretation}</p>
        {x.basis.map((b, i) => <div key={b.code} className="space-y-2">
          <p>{x.observations[i]}</p><blockquote className="bg-gray-50 rounded-xl p-3 break-words">Your words: “{b.evidence.text}”</blockquote>
        </div>)}
        <p><strong>{x.guidance_kind === "OPTIONAL_PRACTICE" ? "Optional practice — not an identified weakness: " : "Learning target: "}</strong>{x.guidance}</p>
      </article>)}
    </section>
    <WritingReviewV3 review={review} showPracticeSuggestions={false} />
  </div>;
}
