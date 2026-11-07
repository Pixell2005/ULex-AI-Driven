/** Synthetic saved projection only. No network or provider calls. */
import { richFixture } from "./semantic-why-fixtures";

export const localQuote = "Sarah has a statistics class at one o’clock.\r\nShe writes 📝 in her Cafe\u0301 notebook.";
export const repeatedQuote = "If Kevin finishes his assignment early, he will meet Sarah for dinner.";

export async function readingEvidenceFixture(score = 40, quote = localQuote) {
  const data = richFixture(score);
  const passage = `  😀 A study diary\r\n\r\n${quote}\r\n\r\n${repeatedQuote}\nHer notes repeat the plan.\n${repeatedQuote}\n  `;
  const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(passage)));
  const hash = Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
  data.reading_context = { version: 1, kind: "MODEL_PARAPHRASE", objective: "Read the study diary and relate the details to the routine.", passage, level: "B1" };
  const start = Array.from(passage.slice(0, passage.indexOf(quote))).length;
  const span = { offset_unit: "UNICODE_CODE_POINT", start, end: start + Array.from(quote).length, quote };
  data.review!.question_reviews!.forEach((question, i) => {
    question.question_id = `Q${i + 1}`;
    question.evidence = i === 0 || i === 2 ? quote : i === 3 ? repeatedQuote : null;
    question.reading_evidence = { version: 1, scope: i === 1 ? "WHOLE_PASSAGE" : "LOCAL", passage_sha256: hash,
      status: ["ANCHORED", "GLOBAL_CONTEXT", "ANCHORED", "AMBIGUOUS", "UNAVAILABLE"][i],
      anchor: i === 0 || i === 2 ? span : null };
  });
  return data;
}
