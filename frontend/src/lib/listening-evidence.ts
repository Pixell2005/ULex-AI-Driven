import type { EvaluateResponse, LearningReview } from "./backend";

export type ListeningQuestion = NonNullable<LearningReview["question_reviews"]>[number];
export type ListeningAnchor = { start: number; end: number; quote: string };
export type ListeningEvidence =
  | { status: "ANCHORED"; anchor: ListeningAnchor }
  | { status: "AMBIGUOUS"; quote: string }
  | { status: "GLOBAL_CONTEXT" }
  | { status: "UNAVAILABLE" };

const unavailable = { status: "UNAVAILABLE" } as const;
const boundedText = (value: unknown, limit: number): value is string =>
  typeof value === "string" && !!value.trim() && Array.from(value).length <= limit &&
  !/[\u0000-\u0008\u000b\u000c\u000e-\u001f]|\r(?!\n)/.test(value);

function exactKeys(value: unknown, expected: string[]): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value) &&
    Object.keys(value).length === expected.length && expected.every(key => Object.hasOwnProperty.call(value, key));
}

/** Keep core saved answers intact when optional Listening fields cannot be shown. */
export function listeningReviewData(data: EvaluateResponse): EvaluateResponse {
  const review = data.review;
  if (data.skill !== "listening" || review?.version !== 1 || !Array.isArray(review.question_reviews) ||
      !review.question_reviews.some(q => q?.listening_native === true)) return data;

  return { ...data, review: {
    ...review,
    transcript: boundedText(review.transcript, 3000) ? review.transcript : null,
    question_reviews: review.question_reviews.map(q => q?.listening_native === true ? {
      ...q,
      evidence: boundedText(q.evidence, 600) ? q.evidence : null,
      selected_explanation: !q.is_correct && boundedText(q.selected_explanation, 400) ? q.selected_explanation : null,
    } : q),
  } };
}

export function hasListeningEvidence(question: ListeningQuestion) {
  return question.question_id !== undefined || question.listening_evidence !== undefined;
}

function graphemeBoundaries(script: string) {
  const { Segmenter } = Intl as typeof Intl & {
    Segmenter?: new (locale: string, options: { granularity: "grapheme" }) => {
      segment: (text: string) => Iterable<{ segment: string }>;
    };
  };
  if (!Segmenter) return null;
  const boundaries = new Set([0]);
  let offset = 0;
  for (const { segment } of new Segmenter("en", { granularity: "grapheme" }).segment(script)) {
    offset += Array.from(segment).length;
    boundaries.add(offset);
  }
  return boundaries;
}

function spokenTurns(script: string) {
  // Match the saved Listening label syntax. The label and turn separators
  // are part of the display script but are excluded from audio utterances.
  const labels = Array.from(script.matchAll(/(?:^|\n)[ \t]*(?:[A-Z][A-Za-z'\-]{0,24}(?:[ \t]+[A-Z][A-Za-z'\-]{0,24}){0,2}|Speaker [0-9]{1,2}):(?=[ \t\r\n]|$)[ \t]*/g));
  return labels.map((label, i) => script
    .slice(label.index! + label[0].length, labels[i + 1]?.index ?? script.length)
    .replace(/^\p{White_Space}+|\p{White_Space}+$/gu, ""));
}

/** Session, owner and receipt binding are validated by the authenticated GET. */
export async function verifyListeningEvidence(script: string, rows: ListeningQuestion[]): Promise<ListeningEvidence[]> {
  const fallback = rows.map(() => unavailable);
  if (rows.length !== 5 || !boundedText(script, 3000)) return fallback;
  try {
    const questions = structuredClone(rows);
    const digest = await globalThis.crypto.subtle.digest("SHA-256", new TextEncoder().encode(script));
    const hash = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
    const points = Array.from(script);
    const boundaries = graphemeBoundaries(script);
    const turns = spokenTurns(script);

    return questions.map((q, index) => {
      const evidence = q.listening_evidence;
      const scope = q.question_type === "main_idea" ? "WHOLE_SCRIPT" : "LOCAL";
      if (q.listening_native !== true || q.question_index !== index || q.question_id !== `Q${index + 1}` ||
          !exactKeys(evidence, ["version", "scope", "status", "script_sha256", "anchor"]) ||
          evidence.version !== 1 || evidence.scope !== scope || evidence.script_sha256 !== hash) return unavailable;

      if (scope === "WHOLE_SCRIPT") {
        return evidence.status === "GLOBAL_CONTEXT" && evidence.anchor === null && q.evidence === null
          ? { status: "GLOBAL_CONTEXT" } : unavailable;
      }
      const quote = q.evidence;
      if (!boundedText(quote, 600) || (turns.length > 0 && !turns.some(turn => turn.includes(quote)))) return unavailable;
      const first = script.indexOf(quote);
      if (first < 0) return unavailable;
      // The lookup only rejects ambiguous spans, never supplies their position.
      const repeated = script.indexOf(quote, first + 1) >= 0;
      if (evidence.status === "AMBIGUOUS") {
        return repeated && evidence.anchor === null ? { status: "AMBIGUOUS", quote } : unavailable;
      }
      const anchor = evidence.anchor;
      if (evidence.status !== "ANCHORED" || repeated ||
          !exactKeys(anchor, ["offset_unit", "start", "end", "quote"]) || anchor.offset_unit !== "UNICODE_CODE_POINT" ||
          typeof anchor.start !== "number" || typeof anchor.end !== "number" ||
          !Number.isInteger(anchor.start) || !Number.isInteger(anchor.end) ||
          anchor.start < 0 || anchor.end <= anchor.start || anchor.end > points.length ||
          anchor.quote !== quote || points.slice(anchor.start, anchor.end).join("") !== quote ||
          !boundaries?.has(anchor.start) || !boundaries.has(anchor.end)) return unavailable;
      return { status: "ANCHORED", anchor: { start: anchor.start, end: anchor.end, quote } };
    });
  } catch {
    return fallback;
  }
}
