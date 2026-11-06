/** Synthetic student text only. Semantic judgments in this fixture are not model proof. */
import fixtures from "./writing-v5-policy-fixtures.json";
import basisPolicy from "../../backend/app/services/writing_ai_first_policy.json";
import { writingDigest, type WritingCorrections, type WritingFinding } from "../src/lib/writing-corrections";
import { writingWordCount } from "../src/lib/writing-policy";
import type { EvaluateResponse } from "../src/lib/backend";

export const owner = "synthetic-owner";
export async function correctionFixture(count = 5, mixed = false) {
  const data = structuredClone(fixtures.find(f => f.level === "B1")!) as unknown as EvaluateResponse;
  const review = data.review!, a = review.ai_assessment!;
  const text = " \r\n😀 Cafe\u0301 " + "He go to school karena saya belajar with a studnet to make homework,,. ".repeat(count) + review.answer_text! + "\t";
  review.answer_text = text; review.answer_word_count = writingWordCount(text);
  const cp = Array.from(text), context = { start: 2, end: Math.min(150, cp.length), text: cp.slice(2, Math.min(150, cp.length)).join("") };
  const items: WritingFinding[] = [];
  const expressions = { GRAMMAR: ["He go", "He goes", "Use goes with the third-person singular subject."],
    MIXED_LANGUAGE: ["karena saya belajar", "because I study", "Use English for this clause in the English response."],
    SPELLING: ["studnet", "student", "Check the order of the letters in student."],
    VOCABULARY: ["make homework", "do homework", "Use do with homework in this context."],
    PUNCTUATION: ["homework,,", "homework", "Remove the repeated commas before the sentence-ending period."] };
  let position = 0;
  for (let i = 0; i < count; i++) {
    // Fixture construction only; runtime highlights always use bound offsets, never indexOf.
    const category = mixed ? (["GRAMMAR", "MIXED_LANGUAGE", "SPELLING", "VOCABULARY", "PUNCTUATION"] as const)[i % 5] : "GRAMMAR";
    const [original,suggestion,explanation] = expressions[category];
    const utf16 = text.indexOf(original, position); position = text.indexOf(". ", utf16) + 2;
    const start = Array.from(text.slice(0, utf16)).length;
    items.push({ id: `wc${i+1}`, category, criterion: ["GRAMMAR", "PUNCTUATION"].includes(category) ? "grammar" : "vocabulary",
      kind: "ERROR", start, end: start + Array.from(original).length, original,
      suggestion, explanation, priority: i === count-1 ? "HIGH" : "MEDIUM" });
  }
  for (const name of ["content", "grammar", "vocabulary", "organization"] as const) {
    const row = a.criteria[name]; row.evidence = context;
    row.corrections = []; row.correction_unavailable_reason = null;
    if (items.some(r => r.criterion === name)) {
      row.score = 70; row.finding = "ISSUE_IDENTIFIED"; row.focus = name === "grammar" ? "GRAMMAR_CONTROL" : "WORD_CHOICE";
      row.strength = null; row.guidance = "Practise the specific expression in this answer.";
      row.performance_basis!.code = Object.entries(basisPolicy.codes).find(([,v]) => v.criterion === name && v.kind === "OBSERVED_ISSUE")![0];
      row.explanation = row.performance_basis!.observation + "\n\n" + row.performance_basis!.task_relation;
      if (name === "grammar") row.correction_unavailable_reason = "NO_SAFE_LOCAL_CORRECTION";
    }
    a.score_breakdown[name] = row.score;
  }
  const grammar = items.filter(r => r.criterion === "grammar");
  a.criteria.grammar.corrections = grammar.slice(0, 8).map(r => ({ evidence: { start: r.start, end: r.end, text: r.original }, corrected_text: r.suggestion, explanation: r.explanation }));
  if (grammar.length) a.criteria.grammar.correction_unavailable_reason = null;
  a.score = Math.floor((Object.values(a.score_breakdown).reduce((a,b) => a+b,0)+2)/4);
  data.score = a.score; data.score_breakdown = { ...a.score_breakdown };
  data.feedback = a.criteria.content.explanation; data.strengths = null; data.improvements = null;
  a.relevance.evidence = context; a.coverage.forEach(r => { if(r.evidence) r.evidence = context; });
  const side: WritingCorrections = { version: 1, offset_unit: "UNICODE_CODE_POINT", semantic_status: "MODEL_SELF_CHECK_ONLY",
    binding: { session_id: data.session_id, owner_id: owner, action_id: review.task!.action_id, material_id: review.task!.material_id,
      level: review.task!.level, answer_sha256: await writingDigest(text), review_sha256: await writingDigest(review) },
    coverage: { status: "REVIEWED", limitation: null, returned_count: count },
    model_checks: Object.fromEntries(["praise_supported", "mixed_language_reviewed", "facts_preserved", "no_invented_errors", "suggestions_supported", "rubric_consistent"].map(k=>[k,true])),
    strength_evidence: Object.fromEntries(Object.entries(a.criteria).map(([n,r])=>[n,r.strength ? { start: context.start, end: context.end, original: context.text } : null])),
    items, legacy_projection: { grammar_examples: Math.min(8,grammar.length), grammar_findings: grammar.length, partial: grammar.length>8 } };
  data.writing_corrections = side; return data;
}
