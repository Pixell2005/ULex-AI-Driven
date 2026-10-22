/** Explicit Writing v2 presentation boundary. Historical v1 stays in review.ts. */
const text = (v: unknown): v is string => typeof v === "string" && !!v.trim() && v.length <= 1500;
const nullable = (v: unknown) => v === null || text(v);
const focuses: Record<string, string> = {
  MISSING_DETAIL: "content", TASK_COVERAGE: "content", IDEA_DEVELOPMENT: "content",
  ORGANIZATION: "organization", VOCABULARY_REPETITION: "vocabulary",
};
export function validWritingReview(value: Record<string, any>): boolean {
  const rows = value.criteria_reviews;
  return value.version === 2 && value.skill === "writing" && !("question_reviews" in value) &&
    value.basis === "Submitted writing text" && value.improved_version === null && text(value.task_reference) &&
    Number.isInteger(value.answer_word_count) && value.answer_word_count > 0 && value.answer_word_count <= 20000 &&
    Array.isArray(rows) && rows.length === 4 && new Set(rows.map(r => r?.criterion)).size === 4 &&
    rows.every(r => r && ["content", "grammar", "vocabulary", "organization"].includes(r.criterion) &&
      Number.isInteger(r.score) && r.score >= 0 && r.score <= 100 &&
      ["what_was_good", "explanation", "practice_tip"].every(k => text(r[k])) &&
      ["issue", "evidence_from_student_answer", "correction", "improved_example", "guidance", "hypothetical_example"].every(k => nullable(r[k])) &&
      (r.evidence_from_student_answer === null || r.evidence_from_student_answer.length <= 250) &&
      (r.feedback_mode === "DEVELOPMENTAL_FEEDBACK"
        ? Object.prototype.hasOwnProperty.call(focuses, r.development_kind) && focuses[r.development_kind] === r.criterion &&
          text(r.issue) && text(r.guidance) && r.correction === null && r.improved_example === null
        : r.development_kind === null && r.guidance === null && r.hypothetical_example === null &&
          (r.feedback_mode === "NO_ISSUE"
            ? r.issue === null && r.correction === null && r.improved_example === null
            : r.feedback_mode === "LOCAL_CORRECTION" &&
              ["issue", "evidence_from_student_answer", "correction", "improved_example"].every(k => text(r[k])))));
}
