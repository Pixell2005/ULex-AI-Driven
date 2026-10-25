import policy from "../../../backend/app/services/writing_v4_policy.json";
import performanceData from "../../../backend/app/services/writing_ai_first_policy.json";
import { writingPolicy, writingWordCount } from "./writing-policy";
import type { WritingTask } from "./writing-v3";
import { canonicalWritingUuid, uniqueWritingRequirements } from "./writing-task-validation";

export const criteria = ["content", "grammar", "vocabulary", "organization"] as const;
type Criterion = typeof criteria[number];
export interface AnswerSpan { start: number; end: number; text: string }
export interface AICriterion {
  score: number; finding: "NO_ISSUE" | "ISSUE_IDENTIFIED";
  confidence: "SUFFICIENT" | "MINOR_UNCERTAINTY"; focus: string | null;
  evidence: AnswerSpan; explanation: string; strength: string | null; guidance: string | null;
  corrections: { evidence: AnswerSpan; corrected_text: string; explanation: string }[];
  correction_unavailable_reason: "INSUFFICIENT_CONTEXT" | "NO_SAFE_LOCAL_CORRECTION" | null;
  performance_basis?: {
    code: string; task_anchor: string; observation: string; task_relation: string;
    task_expectation: string; level_descriptor: string;
  };
}
export interface AIAssessment {
  score: number; score_breakdown: Record<string, number>;
  relevance: { status: string; evidence: AnswerSpan };
  coverage: { id: string; status: string; evidence: AnswerSpan | null }[];
  criteria: Record<Criterion, AICriterion>;
}
export const focuses: Record<Criterion, string[]> = {
  content: ["TASK_COVERAGE", "IDEA_DEVELOPMENT", "RELEVANCE"],
  grammar: ["GRAMMAR_CONTROL", "SENTENCE_STRUCTURE", "PUNCTUATION"],
  vocabulary: ["WORD_CHOICE", "RANGE", "REPETITION"],
  organization: ["SEQUENCING", "COHESION", "PARAGRAPHING"],
};
const keys = (v: any, expected: readonly string[]) => !!v && typeof v === "object" && !Array.isArray(v) &&
  Object.keys(v).sort().join("|") === [...expected].sort().join("|");
const text = (v: any, max = 1500) => typeof v === "string" && !!v.trim() && Array.from(v).length <= max;
const integer = (v: any) => Number.isInteger(v) && v >= 0 && v <= 100;
const performance: any = performanceData;
const normalized = (v: string) => (v.normalize("NFKC").toLowerCase().match(/[\p{L}\p{N}_]+/gu) ?? []).join(" ");
export function validWritingAIFirst(v: any): boolean {
  try {
    const current = !!v && Object.prototype.hasOwnProperty.call(v, "policy_revision");
    if (current && v.policy_revision !== performance.revision) return false;
    if (!keys(v, ["version", "skill", "rubric_id", "basis", "task", "answer_text", "answer_word_count", "ai_assessment", ...(current ? ["policy_revision"] : [])]) ||
        v.version !== 5 || v.skill !== "writing" || v.rubric_id !== policy.rubric_id ||
        v.basis !== "AI assessment of the full submitted answer; exact evidence verifies provenance only." || !text(v.answer_text, 10000)) return false;
    const t: WritingTask = v.task, a = v.ai_assessment, p = writingPolicy(t.level);
    if (!keys(t, ["version", "action_id", "material_id", "level", "task_type", "objective", "requirements", "word_policy"]) ||
        t.version !== 1 || t.task_type !== "OPEN_RESPONSE" || !canonicalWritingUuid(t.action_id) || !canonicalWritingUuid(t.material_id) || !text(t.objective, 400) ||
        !p.recommended || !keys(t.word_policy, ["minimum_submit", "recommended"]) || t.word_policy.minimum_submit !== p.minimum ||
        JSON.stringify(t.word_policy.recommended) !== JSON.stringify(p.recommended) ||
        !Array.isArray(t.requirements) || t.requirements.length < 1 || t.requirements.length > 4 ||
        !t.requirements.every((r, i) => keys(r, ["id", "text", "kind"]) && r.id === `R${i + 1}` && r.kind === "SEMANTIC" && text(r.text, 200)) || !uniqueWritingRequirements(t.requirements) ||
        !Number.isInteger(v.answer_word_count) || v.answer_word_count !== writingWordCount(v.answer_text) || v.answer_word_count < p.minimum) return false;
    const chars = Array.from(v.answer_text as string);
    const span = (e: any) => keys(e, ["start", "end", "text"]) && Number.isInteger(e.start) && Number.isInteger(e.end) &&
      e.start >= 0 && e.start < e.end && e.end <= chars.length && e.end - e.start <= 250 && text(e.text, 250) && chars.slice(e.start, e.end).join("") === e.text;
    if (!keys(a, ["score", "score_breakdown", "relevance", "coverage", "criteria"]) || !integer(a.score) ||
        !keys(a.score_breakdown, criteria) || !Object.values(a.score_breakdown).every(integer) || !keys(a.criteria, criteria) ||
        !keys(a.relevance, ["status", "evidence"]) || !["ON_TOPIC", "PARTIALLY_ON_TOPIC", "OFF_TOPIC"].includes(a.relevance.status) || !span(a.relevance.evidence) ||
        !Array.isArray(a.coverage) || a.coverage.length !== t.requirements.length ||
        !a.coverage.every((r: any, i: number) => keys(r, ["id", "status", "evidence"]) && r.id === t.requirements[i].id &&
          ["FULFILLED", "PARTIALLY_FULFILLED", "NOT_FULFILLED"].includes(r.status) && (r.evidence === null ? r.status === "NOT_FULFILLED" : span(r.evidence))) ||
        a.relevance.status === "OFF_TOPIC" && a.coverage.every((r: any) => r.status === "FULFILLED")) return false;
    for (const name of criteria) {
      const r = a.criteria[name];
      if (!keys(r, ["score", "finding", "confidence", "focus", "evidence", "explanation", "strength", "guidance", "corrections", "correction_unavailable_reason", ...(current ? ["performance_basis"] : [])]) ||
          !integer(r.score) || r.score !== a.score_breakdown[name] || !["NO_ISSUE", "ISSUE_IDENTIFIED"].includes(r.finding) ||
          !["SUFFICIENT", "MINOR_UNCERTAINTY"].includes(r.confidence) || !span(r.evidence) || (!current && !text(r.explanation)) ||
          !(r.strength === null || text(r.strength)) || !Array.isArray(r.corrections) || r.corrections.length > 8 ||
          !(r.correction_unavailable_reason === null || ["INSUFFICIENT_CONTEXT", "NO_SAFE_LOCAL_CORRECTION"].includes(r.correction_unavailable_reason))) return false;
      let kind: string | null = null;
      if (current) {
        const b = r.performance_basis;
        if (!keys(b, ["code", "task_anchor", "observation", "task_relation", "task_expectation", "level_descriptor"]) ||
            !Object.prototype.hasOwnProperty.call(performance.codes, b.code)) return false;
        const rule = performance.codes[b.code], band = policy.bands.find(x => x.minimum <= r.score && r.score <= x.maximum)!;
        kind = rule.kind;
        if (rule.criterion !== name || !performance.kinds[rule.kind].bands.includes(band.code) ||
            (r.finding === "ISSUE_IDENTIFIED") !== (kind === "OBSERVED_ISSUE")) return false;
        const expected = b.task_anchor === "OBJECTIVE" ? t.objective : t.requirements.find(x => x.id === b.task_anchor)?.text;
        const descriptor = policy.levels[t.level as keyof typeof policy.levels][name];
        if (!expected || b.task_expectation !== expected || b.level_descriptor !== descriptor ||
            !text(b.observation) || !text(b.task_relation)) return false;
        const generic = new Set(performance.generic_reasons.map(normalized));
        const copied = new Set([expected, descriptor, r.evidence.text].map(normalized));
        if ([b.observation, b.task_relation].some(x => !normalized(x) || generic.has(normalized(x)) || copied.has(normalized(x))) ||
            normalized(b.observation) === normalized(b.task_relation) || r.explanation !== b.observation + "\n\n" + b.task_relation) return false;
      }
      if (r.finding === "NO_ISSUE") {
        if ((!current && r.score < 80) || r.focus !== null || r.corrections.length || r.correction_unavailable_reason !== null ||
            (kind === "LIMITED_DEMONSTRATION" ? !text(r.guidance) : r.guidance !== null)) return false;
      } else {
        if (!focuses[name].includes(r.focus) || !text(r.guidance)) return false;
        if (name === "grammar" ? (!!r.corrections.length === (r.correction_unavailable_reason !== null)) : (r.corrections.length || r.correction_unavailable_reason !== null)) return false;
      }
      const seen = new Set<string>();
      for (const c of r.corrections) {
        if (!keys(c, ["evidence", "corrected_text", "explanation"]) || !span(c.evidence) || !text(c.corrected_text, 1000) ||
            c.corrected_text === c.evidence.text || !text(c.explanation)) return false;
        const location = `${c.evidence.start}:${c.evidence.end}`;
        if (seen.has(location)) return false;
        seen.add(location);
      }
    }
    if (current && new Set(criteria.map(n => normalized(a.criteria[n].performance_basis.observation))).size !== criteria.length) return false;
    const gap = a.relevance.status !== "ON_TOPIC" || a.coverage.some((r: any) => r.status !== "FULFILLED");
    if (gap && (a.criteria.content.finding !== "ISSUE_IDENTIFIED" || !["TASK_COVERAGE", "RELEVANCE"].includes(a.criteria.content.focus))) return false;
    return a.score === Math.floor((criteria.reduce((sum, n) => sum + a.criteria[n].score, 0) + 2) / 4);
  } catch { return false; }
}
