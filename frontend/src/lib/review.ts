import type { LearningReview } from "./backend";
import { validWritingAIFirst } from "./writing-ai-first";
import { validWritingReview } from "./writing-review";
import { validWritingV4 } from "./writing-v4";
import { validWritingV3 } from "./writing-v3";
const object = (v: unknown): v is Record<string, any> => !!v && typeof v === "object" && !Array.isArray(v);
const text = (v: unknown) => typeof v === "string" && !!v.trim() && v.length <= 10000;
const nullable = (v: unknown) => v === null || text(v);
const integer = (v: unknown, max: number) => Number.isInteger(v) && (v as number) >= 0 && (v as number) <= max;
export function validReview(value: unknown): value is LearningReview {
  if (object(value) && value.version === 5) return validWritingAIFirst(value);
  if (object(value) && value.version === 4) return validWritingV4(value);
  if (object(value) && value.version === 3) return validWritingV3(value);
  if (object(value) && value.version === 2) return validWritingReview(value);
  if (!object(value) || value.version !== 1 || ("question_reviews" in value) === ("criteria_reviews" in value)) return false;
  if ("question_reviews" in value) {
    const rows = value.question_reviews;
    return Array.isArray(rows) && rows.length > 0 && rows.length <= 50 &&
      value.total_questions === rows.length && integer(value.correct_count, rows.length) &&
      nullable(value.transcript) && rows.every((r, i) => object(r) && r.question_index === i && integer(r.selected_option, 3) && typeof r.is_correct === "boolean" &&
        ["question", "selected_answer", "correct_answer", "explanation"].every(k => text(r[k])) && ["evidence", "tip"].every(k => nullable(r[k])) &&
        (r.legacy_review === undefined || typeof r.legacy_review === "boolean") &&
        (r.listening_native === undefined || (r.listening_native === true &&
          ["detail","main_idea","vocabulary","cause_effect","inference","sequence","purpose","interpretation","implication"].includes(r.question_type) &&
          Array.from(r.explanation as string).length <= 800 &&
          (r.selected_explanation === null || (!r.is_correct && text(r.selected_explanation) && Array.from(r.selected_explanation as string).length <= 400)))) &&
        (r.legacy_review !== false || (["detail","main_idea","vocabulary","cause_effect","inference","sequence","purpose","interpretation","implication"].includes(r.question_type) &&
          r.explanation.length <= 240 && (r.is_correct ? r.selected_explanation === null : text(r.selected_explanation) && r.selected_explanation.length <= 180)))) &&
      value.correct_count === rows.filter(r => r.is_correct).length;
  }
  const rows = value.criteria_reviews;
  return Array.isArray(rows) && rows.length === 4 && new Set(rows.map(r => r?.criterion)).size === 4 &&
    text(value.basis) && nullable(value.improved_version) && rows.every(r => object(r) && ["content", "grammar", "vocabulary", "organization"].includes(r.criterion) &&
      integer(r.score, 100) && ["what_was_good", "explanation", "practice_tip"].every(k => text(r[k])) &&
      ["issue", "evidence_from_student_answer", "correction", "improved_example"].every(k => nullable(r[k])) &&
      (r.issue ? ["evidence_from_student_answer", "correction", "improved_example"].every(k => text(r[k])) : !r.correction && !r.improved_example));
}
