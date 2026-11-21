import type { EvaluateResponse } from "../src/lib/backend";

export const savedQuote = "The sign says Cafe\u0301 🪴.\r\n\tThe roots need water\u00a0from the soil.";
export const repeatedQuote = "The leaves use sunlight.";
const sessionId = "33333333-3333-4333-8333-333333333333";

export async function scriptHash(script: string) {
  const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(script)));
  return Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
}

export function scriptSpan(script: string, quote: string) {
  const start = Array.from(script.slice(0, script.indexOf(quote))).length;
  return { offset_unit: "UNICODE_CODE_POINT", start, end: start + Array.from(quote).length, quote };
}

export async function listeningEvidenceFixture(score = 40, level = "B1", quote = savedQuote): Promise<EvaluateResponse> {
  const script = `Ava: Look at the 🪴 display. ${quote}\r\nMilo: ${repeatedQuote}\r\nAva: ${repeatedQuote}\r\nMilo: We can water the plant later.`;
  const hash = await scriptHash(script);
  return {
    success: true, session_id: sessionId, skill: "listening", score,
    feedback: "Saved feedback on the plant dialogue.", strengths: [], improvements: [], score_breakdown: { comprehension: score },
    listening_context: { version: 1, level, objective: "Understand the dialogue about plants.", audio_review_available: true },
    review: {
      version: 1, correct_count: score / 20, total_questions: 5, transcript: script,
      question_reviews: ["detail", "main_idea", "vocabulary", "cause_effect", "inference"].map((type, index) => {
        const correct = index >= 5 - score / 20;
        const anchored = index === 0 || index === 2;
        return {
          question_index: index, question_id: `Q${index + 1}`, question_type: type, listening_native: true,
          question: `Which statement matches the plant dialogue in item ${index + 1}?`,
          selected_option: correct ? 0 : 1, selected_answer: correct ? "Roots take in water." : "Roots take in sunlight.",
          correct_answer: "Roots take in water.", is_correct: correct,
          explanation: "The dialogue says the roots need water from the soil.",
          selected_explanation: correct ? null : "Sunlight is used by leaves in the dialogue.",
          evidence: anchored ? quote : index === 3 ? repeatedQuote : null,
          tip: null,
          listening_evidence: { version: 1, scope: index === 1 ? "WHOLE_SCRIPT" : "LOCAL", script_sha256: hash,
            status: ["ANCHORED", "GLOBAL_CONTEXT", "ANCHORED", "AMBIGUOUS", "UNAVAILABLE"][index],
            anchor: anchored ? scriptSpan(script, quote) : null },
        };
      }),
    },
  };
}
