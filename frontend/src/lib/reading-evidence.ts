import type { EvaluateResponse, LearningReview } from "./backend";

export type ReadingQuestion = NonNullable<LearningReview["question_reviews"]>[number];
export type ReadingAnchor = { start: number; end: number; quote: string };
export type ReadingEvidence =
  | { status: "ANCHORED"; anchor: ReadingAnchor }
  | { status: "AMBIGUOUS"; quote: string }
  | { status: "GLOBAL_CONTEXT" }
  | { status: "UNAVAILABLE" };

const wholePassage = new Set(["main_idea", "interpretation", "implication", "purpose"]);
const unavailable = { status: "UNAVAILABLE" } as const;
const object = (value: unknown): value is Record<string, unknown> => !!value && typeof value === "object" && !Array.isArray(value);
const keys = (value: unknown, expected: string[]): value is Record<string, unknown> =>
  object(value) && Object.keys(value).length === expected.length && expected.every(key => Object.hasOwnProperty.call(value, key));

export function savedReadingContext(context: EvaluateResponse["reading_context"]) {
  if (!context || context.version !== 1 || context.kind !== "MODEL_PARAPHRASE" ||
    typeof context.objective !== "string" || !context.objective.trim() || Array.from(context.objective).length > 400 ||
    typeof context.passage !== "string" || !context.passage.trim() || Array.from(context.passage).length > 3000 ||
    !["A1", "A2", "B1", "B2", "C1", "C2"].includes(context.level)) return null;
  return context;
}

export function hasReadingEvidence(question: ReadingQuestion) {
  return question.question_id !== undefined || question.reading_evidence !== undefined;
}

function graphemeBoundaries(passage: string) {
  // ES2020 typings do not include Segmenter. Skip local navigation if absent.
  const { Segmenter } = Intl as typeof Intl & {
    Segmenter?: new (locale: string, options: { granularity: "grapheme" }) => {
      segment: (text: string) => Iterable<{ segment: string }>;
    };
  };
  if (!Segmenter) return null;
  const boundaries = new Set([0]);
  let offset = 0;
  for (const { segment } of new Segmenter("en", { granularity: "grapheme" }).segment(passage)) {
    offset += Array.from(segment).length;
    boundaries.add(offset);
  }
  return boundaries;
}

/** Validate the browser projection of an authenticated saved review.
 * Session, owner and material binding are checked by the saved-review endpoint.
 */
export async function verifyReadingEvidence(passage: string, rows: ReadingQuestion[]): Promise<ReadingEvidence[]> {
  const fallback = rows.map(() => unavailable);
  if (rows.length !== 5 || !passage.trim() || Array.from(passage).length > 3000) return fallback;
  try {
    const questions = structuredClone(rows);
    const digest = await globalThis.crypto.subtle.digest("SHA-256", new TextEncoder().encode(passage));
    const hash = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
    const points = Array.from(passage);
    const boundaries = graphemeBoundaries(passage);
    return questions.map((q, index) => {
      const evidence = q.reading_evidence;
      const scope = wholePassage.has(q.question_type ?? "") ? "WHOLE_PASSAGE" : "LOCAL";
      if (q.legacy_review !== false || q.question_index !== index || q.question_id !== `Q${index + 1}` ||
        !keys(evidence, ["version", "scope", "status", "passage_sha256", "anchor"]) ||
        evidence.version !== 1 || evidence.scope !== scope || evidence.passage_sha256 !== hash) return unavailable;

      if (scope === "WHOLE_PASSAGE") {
        return evidence.status === "GLOBAL_CONTEXT" && evidence.anchor === null && q.evidence === null
          ? { status: "GLOBAL_CONTEXT" } : unavailable;
      }
      if (typeof q.evidence !== "string" || !q.evidence.trim() || Array.from(q.evidence).length > 1600) return unavailable;
      // Search only to check ambiguity. The highlight position comes from the wire span.
      const first = passage.indexOf(q.evidence);
      const repeated = first >= 0 && passage.indexOf(q.evidence, first + 1) >= 0;
      if (evidence.status === "AMBIGUOUS") {
        return repeated && evidence.anchor === null ? { status: "AMBIGUOUS", quote: q.evidence } : unavailable;
      }
      const anchor = evidence.anchor;
      if (evidence.status !== "ANCHORED" || first < 0 || repeated ||
        !keys(anchor, ["offset_unit", "start", "end", "quote"]) || anchor.offset_unit !== "UNICODE_CODE_POINT" ||
        typeof anchor.start !== "number" || typeof anchor.end !== "number" ||
        !Number.isInteger(anchor.start) || !Number.isInteger(anchor.end) ||
        anchor.start < 0 || anchor.end <= anchor.start || anchor.end > points.length ||
        anchor.quote !== q.evidence || points.slice(anchor.start, anchor.end).join("") !== q.evidence ||
        !boundaries?.has(anchor.start) || !boundaries.has(anchor.end)) return unavailable;
      return { status: "ANCHORED", anchor: { start: anchor.start, end: anchor.end, quote: q.evidence } };
    });
  } catch {
    return fallback;
  }
}
