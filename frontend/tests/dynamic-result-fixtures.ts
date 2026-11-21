import type { EvaluateResponse } from "../src/lib/backend";
export const prompts = ["What time does Mira arrive?", "What is the main idea of the passage?", "What does 'brief' mean in this context?", "Why does Mira leave early?", "What can be inferred about Mira?"];
export function resultFixture(score: number, skill = "reading", long = false): EvaluateResponse {
  const objective = skill === "reading" || skill === "listening";
  return { success: true, session_id: "synthetic", skill, score, feedback: "Saved provider feedback", strengths: ["Good comprehension."], improvements: [], score_breakdown: null,
    review: objective ? { version: 1, correct_count: score / 20, total_questions: 5, transcript: skill === "listening" ? "Synthetic transcript." : null,
      question_reviews: prompts.map((question, i) => ({ question_index: i, question, selected_option: i < score/20 ? 0 : 1,
        selected_answer: i < score/20 ? "Right choice" : "Other choice" + (long ? " long option".repeat(150) : ""), correct_answer: "Right choice", is_correct: i < score/20,
        explanation: "Your answer differs from the stored correct answer.", evidence: long ? "Synthetic context. ".repeat(200) : "Synthetic context includes Right choice.", tip: null })) }
      : { version: 1, basis: skill === "speaking" ? "Whisper transcript text only; no audio assessment." : "Written response.", improved_version: null,
        criteria_reviews: ["content", "grammar", "vocabulary", "organization"].map(criterion => ({ criterion, score, what_was_good: "An actual rubric observation.", issue: null, evidence_from_student_answer: null, correction: null,
          explanation: "An actual rubric explanation.", improved_example: null, practice_tip: "An actual rubric practice tip." })) } };
}
