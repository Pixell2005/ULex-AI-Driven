import type { EvaluateResponse } from "./backend";
import { speakingContext, speakingCriteria, speakingReview } from "./speaking-review";
import { writingDigest, writingSegments } from "./writing-corrections";

export const speakingCategoryLabels = { GRAMMAR: "Grammar", VOCABULARY: "Vocabulary", MIXED_LANGUAGE: "Mixed Language" } as const;
type Criterion = typeof speakingCriteria[number];
export interface TranscriptSpan { start: number; end: number; original: string }
export interface SpeakingFinding extends TranscriptSpan {
  id: string; category: keyof typeof speakingCategoryLabels; criterion: "grammar" | "vocabulary";
  kind: "ERROR" | "IMPROVEMENT"; suggestion: string; explanation: string; priority: "HIGH" | "MEDIUM" | "LOW";
}
export interface SpeakingCorrections {
  version: 1; offset_unit: "UNICODE_CODE_POINT"; basis: "SERVER_TRANSCRIPT_TEXT_ONLY";
  semantic_status: "INDEPENDENT_VERIFIER_ACCEPTED"; verifier_checks: string[];
  coverage: { status: "REVIEWED" | "PARTIAL"; limitation: "OUTPUT_LIMIT" | "INSUFFICIENT_CONTEXT" | null; returned_count: number };
  items: SpeakingFinding[]; strength_evidence: TranscriptSpan[];
  criterion_positive_evidence: Record<Criterion, TranscriptSpan | null>;
  legacy_projection: { represented_findings: number; total_findings: number; partial: boolean };
  binding: { session_id: string; owner_id: string; material_id: string; action_id: string; level: string;
    receipt: string; transcript_sha256: string; review_sha256: string; snapshot_sha256: string };
}
const keys = (v: any, names: readonly string[]) => !!v && typeof v === "object" && !Array.isArray(v) && Object.keys(v).sort().join("|") === [...names].sort().join("|");
const text = (v: any, max: number) => typeof v === "string" && !!v.trim() && Array.from(v).length <= max;
const uuid = (v: unknown) => typeof v === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v);
const sha = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
export const speakingVerifierChecks = ["transcript_faithful", "corrections_real", "explanations_match", "source_claims_supported", "no_invented_error", "no_acoustic_claim", "improved_answer_relevant", "improved_answer_consistent", "cefr_suitable", "scores_calibrated", "praise_supported", "english_suitable"];
function graphemeBoundaries(transcript: string) {
  const Segmenter = (Intl as any).Segmenter;
  if (!Segmenter) {
    // The fallback must not split CRLF, combining marks or joined emoji.
    if (/[\p{M}\u200d\ufe0f\u{1f1e6}-\u{1f1ff}]|\r\n/u.test(transcript)) return null;
    return new Set(Array.from({ length: Array.from(transcript).length + 1 }, (_, i) => i));
  }
  const boundaries = new Set([0]); let position = 0;
  for (const { segment } of new Segmenter("en", { granularity: "grapheme" }).segment(transcript)) {
    position += Array.from(segment).length; boundaries.add(position);
  }
  return boundaries;
}
export async function speakingIssueId(item: SpeakingFinding, transcriptHash: string) {
  return "sc_" + (await writingDigest([transcriptHash, item.category, item.kind, item.start, item.end, item.original, item.suggestion, item.explanation])).slice(0, 32);
}

/** Defense in depth for authenticated saved-review data, not a signature or semantic verifier.
 * The backend validates receipt/action/material against its private records.
 * The browser corroborates the available owner/session/level/text/review and IDs.
 */
export async function verifiedSpeakingCorrections(input: EvaluateResponse, ownerId: string): Promise<SpeakingCorrections | null> {
  try {
    const data = structuredClone(input), v: any = data.speaking_corrections;
    const context = speakingContext(data.speaking_context), review = speakingReview(data);
    if (!uuid(ownerId) || data.success !== true || data.skill !== "speaking" || !uuid(data.session_id) || !review || review.version !== 1 ||
      review.basis !== "Server-generated speech transcript text only; no audio assessment." || !context?.transcript || context.transcript_origin !== "server" || !context.level ||
      !keys(data.score_breakdown, speakingCriteria) || speakingCriteria.some(k => data.score_breakdown![k] !== review.criteria_reviews!.find(r => r.criterion === k)!.score)) return null;
    if (!keys(v, ["version", "offset_unit", "basis", "coverage", "items", "strength_evidence", "criterion_positive_evidence", "legacy_projection", "semantic_status", "verifier_checks", "binding"]) ||
      v.version !== 1 || v.offset_unit !== "UNICODE_CODE_POINT" || v.basis !== "SERVER_TRANSCRIPT_TEXT_ONLY" || v.semantic_status !== "INDEPENDENT_VERIFIER_ACCEPTED" ||
      JSON.stringify(v.verifier_checks) !== JSON.stringify(speakingVerifierChecks)) return null;
    const b = v.binding;
    if (!keys(b, ["session_id", "owner_id", "material_id", "action_id", "level", "receipt", "transcript_sha256", "review_sha256", "snapshot_sha256"]) ||
      b.session_id !== data.session_id || b.owner_id !== ownerId || b.level !== context.level || !uuid(b.material_id) || !uuid(b.action_id) || !uuid(b.receipt) ||
      !sha(b.transcript_sha256) || !sha(b.review_sha256) || !sha(b.snapshot_sha256)) return null;
    if (!keys(v.coverage, ["status", "limitation", "returned_count"]) || !["REVIEWED", "PARTIAL"].includes(v.coverage.status) ||
      (v.coverage.status === "REVIEWED" ? v.coverage.limitation !== null : !["OUTPUT_LIMIT", "INSUFFICIENT_CONTEXT"].includes(v.coverage.limitation)) ||
      !Array.isArray(v.items) || v.items.length > 20 || !Number.isInteger(v.coverage.returned_count) || v.coverage.returned_count !== v.items.length) return null;
    const cp = Array.from(context.transcript), boundaries = graphemeBoundaries(context.transcript);
    const exact = (r: any) => Number.isInteger(r.start) && Number.isInteger(r.end) && r.start >= 0 && r.start < r.end && r.end <= cp.length && cp.slice(r.start, r.end).join("") === r.original;
    const seen = new Set<string>();
    for (const r of v.items) {
      if (!keys(r, ["id", "category", "criterion", "kind", "start", "end", "original", "suggestion", "explanation", "priority"]) ||
        !Object.prototype.hasOwnProperty.call(speakingCategoryLabels, r.category) || r.criterion !== (r.category === "GRAMMAR" ? "grammar" : "vocabulary") ||
        !["ERROR", "IMPROVEMENT"].includes(r.kind) || !["HIGH", "MEDIUM", "LOW"].includes(r.priority) ||
        !text(r.original, 64) || !text(r.suggestion, 80) || !text(r.explanation, 120) || r.original === r.suggestion || !exact(r) ||
        !boundaries?.has(r.start) || !boundaries.has(r.end) || typeof r.id !== "string" || !/^sc_[0-9a-f]{32}$/.test(r.id) || seen.has(r.id)) return null;
      seen.add(r.id);
    }
    const evidence = (s: any) => keys(s, ["start", "end", "original"]) && text(s.original, 250) && exact(s);
    if (!Array.isArray(v.strength_evidence) || v.strength_evidence.length !== (data.strengths ?? []).length ||
      v.strength_evidence.some((s: any) => !evidence(s)) || !keys(v.criterion_positive_evidence, speakingCriteria) ||
      Object.values(v.criterion_positive_evidence).some(s => s !== null && !evidence(s))) return null;
    let represented = 0;
    for (const row of review.criteria_reviews!) {
      const r = v.items.find((item: SpeakingFinding) => item.criterion === row.criterion && item.kind === "ERROR");
      if (r) represented++;
      if (row.issue !== (r?.explanation.trim() ?? null) || row.evidence_from_student_answer !== (r?.original.trim() ?? null) ||
        row.correction !== (r?.suggestion.trim() ?? null) || row.improved_example !== (r?.suggestion.trim() ?? null)) return null;
    }
    if (!keys(v.legacy_projection, ["represented_findings", "total_findings", "partial"]) || v.legacy_projection.represented_findings !== represented ||
      v.legacy_projection.total_findings !== v.items.length || v.legacy_projection.partial !== (represented !== v.items.length)) return null;
    const [transcriptHash, reviewHash] = await Promise.all([writingDigest(context.transcript), writingDigest(review)]);
    if (b.transcript_sha256 !== transcriptHash || b.review_sha256 !== reviewHash) return null;
    const ids = await Promise.all(v.items.map((r: SpeakingFinding) => speakingIssueId(r, transcriptHash)));
    return v.items.every((r: SpeakingFinding, i: number) => r.id === ids[i]) ? v as SpeakingCorrections : null;
  } catch { return null; }
}

// Same non-overlapping CP segmentation as Writing; no nested controls or rewrite.
export const speakingSegments = (transcript: string, items: SpeakingFinding[]) => writingSegments(transcript, items);
