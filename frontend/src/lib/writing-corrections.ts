import type { EvaluateResponse } from "./backend";
import { validWritingAIFirst } from "./writing-ai-first";

export const categoryLabels = { GRAMMAR: "Grammar", VOCABULARY: "Vocabulary", SPELLING: "Spelling", MIXED_LANGUAGE: "Mixed Language", PUNCTUATION: "Punctuation" } as const;
export interface WritingFinding {
  id: string; category: keyof typeof categoryLabels; criterion: "grammar" | "vocabulary";
  kind: "ERROR" | "IMPROVEMENT"; start: number; end: number; original: string;
  suggestion: string; explanation: string; priority: "HIGH" | "MEDIUM" | "LOW";
}
export interface WritingCorrections {
  version: 1; offset_unit: "UNICODE_CODE_POINT"; semantic_status: "MODEL_SELF_CHECK_ONLY";
  binding: { session_id: string; owner_id: string; material_id: string; action_id: string; level: string; answer_sha256: string; review_sha256: string };
  coverage: { status: "REVIEWED" | "PARTIAL"; limitation: "OUTPUT_LIMIT" | "INSUFFICIENT_CONTEXT" | null; returned_count: number };
  items: WritingFinding[];
  model_checks: Record<string, boolean>;
  strength_evidence: Record<string, { start: number; end: number; original: string } | null>;
  legacy_projection: { grammar_examples: number; grammar_findings: number; partial: boolean };
}
const keys = (v: any, names: string[]) => !!v && typeof v === "object" && !Array.isArray(v) && Object.keys(v).sort().join("|") === [...names].sort().join("|");
const text = (v: any, max: number) => typeof v === "string" && !!v.trim() && Array.from(v).length <= max;
const names = ["content", "grammar", "vocabulary", "organization"];
const checks = ["praise_supported", "mixed_language_reviewed", "facts_preserved", "no_invented_errors", "suggestions_supported", "rubric_consistent"];
const criterion = (category: string) => ["GRAMMAR", "PUNCTUATION"].includes(category) ? "grammar" : "vocabulary";

// Python's bound review uses recursively sorted keys and unescaped Unicode.
function canonical(v: any): any {
  if (Array.isArray(v)) return v.map(canonical);
  if (v && typeof v === "object") return Object.fromEntries(Object.keys(v).sort().map(k => [k, canonical(v[k])]));
  return v;
}
export async function writingDigest(value: unknown) {
  const input = typeof value === "string" ? value : JSON.stringify(canonical(value));
  const result = await globalThis.crypto.subtle.digest("SHA-256", new TextEncoder().encode(input));
  return Array.from(new Uint8Array(result), b => b.toString(16).padStart(2, "0")).join("");
}

function graphemeBoundaries(answer: string) {
  const Segmenter = (Intl as any).Segmenter;
  if (!Segmenter) {
    // Never split a complex grapheme using a speculative fallback.
    if (/[\p{M}\u200d\ufe0f\u{1f1e6}-\u{1f1ff}]/u.test(answer)) return null;
    return new Set(Array.from({ length: Array.from(answer).length + 1 }, (_, i) => i));
  }
  let position = 0; const bounds = new Set([0]);
  for (const { segment } of new Segmenter("en", { granularity: "grapheme" }).segment(answer)) {
    position += Array.from(segment).length; bounds.add(position);
  }
  return bounds;
}

/** Local defense-in-depth after authenticated GET, not a signature or semantic verifier. */
export async function verifiedWritingCorrections(data: EvaluateResponse, ownerId: string): Promise<WritingCorrections | null> {
  try {
    data = structuredClone(data); // Hash checks and render metadata use one immutable input snapshot.
    const v: any = data.writing_corrections, review = data.review;
    if (!ownerId || data.success !== true || !data.session_id || data.skill !== "writing" || !validWritingAIFirst(review) || review?.version !== 5 || !keys(data.score_breakdown, names) ||
        data.score !== review.ai_assessment!.score || names.some(k => data.score_breakdown?.[k] !== review.ai_assessment!.score_breakdown[k])) return null;
    if (!keys(v, ["version", "offset_unit", "semantic_status", "binding", "coverage", "model_checks", "strength_evidence", "items", "legacy_projection"]) ||
        v.version !== 1 || v.offset_unit !== "UNICODE_CODE_POINT" || v.semantic_status !== "MODEL_SELF_CHECK_ONLY") return null;
    const b = v.binding, t = review.task!;
    if (!keys(b, ["session_id", "owner_id", "material_id", "action_id", "level", "answer_sha256", "review_sha256"]) ||
        b.session_id !== data.session_id || b.owner_id !== ownerId || b.material_id !== t.material_id || b.action_id !== t.action_id || b.level !== t.level) return null;
    if (!keys(v.coverage, ["status", "limitation", "returned_count"]) || !["REVIEWED", "PARTIAL"].includes(v.coverage.status) ||
        (v.coverage.status === "REVIEWED" ? v.coverage.limitation !== null : !["OUTPUT_LIMIT", "INSUFFICIENT_CONTEXT"].includes(v.coverage.limitation))) return null;
    if (!keys(v.model_checks, checks) || checks.some(k => v.model_checks[k] !== true) ||
        !Array.isArray(v.items) || v.items.length > 20 || !Number.isInteger(v.coverage.returned_count) || v.coverage.returned_count !== v.items.length) return null;
    const cp = Array.from(review.answer_text!), boundaries = graphemeBoundaries(review.answer_text!);
    const exact = (r: any) => Number.isInteger(r.start) && Number.isInteger(r.end) && r.start >= 0 && r.end > r.start && r.end <= cp.length && cp.slice(r.start, r.end).join("") === r.original;
    const seen = new Set<string>();
    for (const [i, r] of v.items.entries()) {
      if (!keys(r, ["id", "category", "criterion", "kind", "start", "end", "original", "suggestion", "explanation", "priority"]) ||
          r.id !== `wc${i + 1}` || !Object.prototype.hasOwnProperty.call(categoryLabels, r.category) || r.criterion !== criterion(r.category) ||
          !["ERROR", "IMPROVEMENT"].includes(r.kind) || !["HIGH", "MEDIUM", "LOW"].includes(r.priority) ||
          !text(r.original, 120) || !text(r.suggestion, 160) || !text(r.explanation, 240) || r.original === r.suggestion || !exact(r) ||
          !boundaries?.has(r.start) || !boundaries.has(r.end) || (r.kind === "ERROR" && review.ai_assessment!.criteria[r.criterion as "grammar" | "vocabulary"].finding !== "ISSUE_IDENTIFIED")) return null;
      const identity = JSON.stringify([r.start, r.end, r.category, r.kind, r.suggestion, r.explanation]);
      if (seen.has(identity)) return null; seen.add(identity);
    }
    if (!keys(v.strength_evidence, names)) return null;
    for (const name of names) {
      const span = v.strength_evidence[name], row = review.ai_assessment!.criteria[name as "grammar"];
      if (row.strength === null ? span !== null : span === null) return null;
      if (span !== null && (!keys(span, ["start", "end", "original"]) || !text(span.original, 250) || !exact(span))) return null;
    }
    const grammar = v.items.filter((r: WritingFinding) => r.criterion === "grammar" && r.kind === "ERROR");
    const bounds = new Set<string>(), examples: any[] = [];
    for (const r of grammar) {
      if (examples.length === 8) break;
      const key = `${r.start}:${r.end}`; if (bounds.has(key)) continue; bounds.add(key);
      examples.push({ evidence: { start: r.start, end: r.end, text: r.original }, corrected_text: r.suggestion, explanation: r.explanation });
    }
    if (!keys(v.legacy_projection, ["grammar_examples", "grammar_findings", "partial"]) || v.legacy_projection.grammar_examples !== examples.length ||
        v.legacy_projection.grammar_findings !== grammar.length || v.legacy_projection.partial !== (examples.length !== grammar.length) ||
        JSON.stringify(canonical(examples)) !== JSON.stringify(canonical(review.ai_assessment!.criteria.grammar.corrections))) return null;
    const [answerHash, reviewHash] = await Promise.all([writingDigest(review.answer_text!), writingDigest(review)]);
    return b.answer_sha256 === answerHash && b.review_sha256 === reviewHash ? v as WritingCorrections : null;
  } catch { return null; }
}

export interface WritingSegment { start: number; end: number; text: string; issueIds: string[] }
export function writingSegments(answer: string, items: WritingFinding[]): WritingSegment[] {
  const cp = Array.from(answer), boundaries = [...new Set([0, cp.length, ...items.flatMap(r => [r.start, r.end])])].sort((a, b) => a - b);
  return boundaries.slice(0, -1).map((start, i) => ({ start, end: boundaries[i + 1], text: cp.slice(start, boundaries[i + 1]).join(""),
    issueIds: items.filter(r => r.start <= start && r.end >= boundaries[i + 1]).map(r => r.id) }));
}
