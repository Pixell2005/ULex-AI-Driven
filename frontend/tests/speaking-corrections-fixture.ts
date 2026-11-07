/** Synthetic metadata/transport fixture, not evidence of model semantic quality. */
import type { EvaluateResponse } from "../src/lib/backend";
import { writingDigest } from "../src/lib/writing-corrections";
import { speakingIssueId, speakingVerifierChecks, type SpeakingCorrections, type SpeakingFinding } from "../src/lib/speaking-corrections";
export const speakingOwner = "11111111-1111-4111-8111-111111111111";
export const speakingAction = "77777777-7777-4777-8777-777777777777";
export async function finalizeSpeakingFixture(data: EvaluateResponse) {
  const side = data.speaking_corrections as SpeakingCorrections, text = data.speaking_context!.transcript!;
  side.binding.transcript_sha256 = await writingDigest(text);
  for (const item of side.items) item.id = await speakingIssueId(item, side.binding.transcript_sha256);
  let represented = 0;
  for (const row of data.review!.criteria_reviews!) {
    const first = side.items.find(r => r.criterion === row.criterion && r.kind === "ERROR");
    if (first) represented++;
    row.issue = first?.explanation.trim() ?? null; row.evidence_from_student_answer = first?.original.trim() ?? null;
    row.correction = first?.suggestion.trim() ?? null; row.improved_example = row.correction;
  }
  side.coverage.returned_count = side.items.length;
  side.legacy_projection = { represented_findings: represented, total_findings: side.items.length, partial: represented !== side.items.length };
  side.binding.review_sha256 = await writingDigest(data.review);
  return data;
}
export async function speakingCorrectionFixture(count = 5, mixed = false) {
  const specs = [
    ["GRAMMAR", "She go to school.", "She go", "She goes", "Use the third-person singular verb with she."],
    ["MIXED_LANGUAGE", "At school, saya belajar English.", "saya belajar", "I study", "Use English for this phrase in an English response."],
    ["VOCABULARY", "I make homework after school.", "make homework", "do homework", "Use do with homework."]
  ] as const;
  let transcript = "😀 Cafe\u0301 —\r\n";
  const items: SpeakingFinding[] = [];
  for (let i = 0; i < count; i++) {
    const [category, sentence, original, suggestion, explanation] = specs[mixed ? i % 3 : 0];
    const start = Array.from(transcript + sentence.slice(0, sentence.indexOf(original))).length;
    transcript += sentence + "\r\n";
    items.push({ id: "", category, criterion: category === "GRAMMAR" ? "grammar" : "vocabulary", kind: "ERROR", start,
      end: start + Array.from(original).length, original, suggestion, explanation, priority: i === count - 1 ? "HIGH" : "MEDIUM" });
  }
  if (!count) transcript += "I go to school and study English. I do my homework after school.";
  const span = { start: 0, end: Math.min(Array.from(transcript).length, 150), original: Array.from(transcript).slice(0, 150).join("") };
  const data: EvaluateResponse = { success: true, session_id: "33333333-3333-4333-8333-333333333333", skill: "speaking", score: 55,
    feedback: "Your response concerns school. Practise the marked word choices and verb forms.",
    strengths: ["You describe a school activity."], improvements: ["Practise the marked expressions in a short response."],
    score_breakdown: { content: 60, grammar: 50, vocabulary: 50, organization: 60 },
    speaking_context: { version: 1, prompt: "Describe a school activity and explain what you do after school.", transcript,
      transcript_origin: "server", level: "B1", material_title: "Synthetic school lesson", created_at: "2026-11-07T03:00:00Z",
      practice_seconds: 97, context_kind: "MODEL_PARAPHRASE", text: "A school routine includes lessons, study and activities after class.",
      instruction: "Give one connected spoken response." },
    review: { version: 1, basis: "Server-generated speech transcript text only; no audio assessment.",
      improved_version: "I go to school and study English. After class, I do my homework.",
      criteria_reviews: ["content", "grammar", "vocabulary", "organization"].map(criterion => ({ criterion,
        score: ({ content: 60, grammar: 50, vocabulary: 50, organization: 60 } as Record<string, number>)[criterion],
        what_was_good: "Your response includes an understandable school activity.", issue: null, evidence_from_student_answer: null,
        correction: null, explanation: "Review the transcript and the task for this criterion.", improved_example: null,
        practice_tip: "Practise one connected response about your school routine." })) } };
  data.speaking_corrections = { version: 1, offset_unit: "UNICODE_CODE_POINT", basis: "SERVER_TRANSCRIPT_TEXT_ONLY",
    semantic_status: "INDEPENDENT_VERIFIER_ACCEPTED", verifier_checks: [...speakingVerifierChecks],
    items, coverage: { status: "REVIEWED", limitation: null, returned_count: count }, strength_evidence: [span],
    criterion_positive_evidence: { content: span, grammar: null, vocabulary: null, organization: null },
    legacy_projection: { represented_findings: 0, total_findings: count, partial: false },
    binding: { session_id: data.session_id, owner_id: speakingOwner, material_id: "22222222-2222-4222-8222-222222222222",
      action_id: speakingAction, level: "B1", receipt: "44444444-4444-4444-8444-444444444444", transcript_sha256: "", review_sha256: "",
      snapshot_sha256: await writingDigest({ action_id: speakingAction, version: 3 }) } } satisfies SpeakingCorrections;
  return finalizeSpeakingFixture(data);
}
