import type { EvaluateResponse, LearningReview } from "./backend";
import { validReview } from "./review";
import policy from "../../../backend/app/services/writing_v4_policy.json";

export function writingBand(review: LearningReview | null | undefined, score: number) {
  if (!validReview(review) || ![4, 5].includes(review.version) || review.rubric_id !== policy.rubric_id || !Number.isInteger(score)) return null;
  return policy.bands.find(b => b.minimum <= score && score <= b.maximum) ?? null;
}
export function writingPerformance(data: EvaluateResponse) {
  const assessment = data.review?.version === 5 ? data.review.ai_assessment : data.review?.assessment;
  const band = assessment?.score === data.score ? writingBand(data.review, data.score) : null;
  return { label: band?.label ?? "Saved Writing score", heading: "Practice complete",
    tone: band ? band.minimum >= 80 ? "text-success" : band.minimum >= 40 ? "text-write" : "text-danger" : "text-gray-700",
    message: band ? `Writing rubric band: ${band.label}. Review the criterion feedback below.` : "Your saved Writing score is shown. Detailed rubric interpretation is unavailable." };
}
