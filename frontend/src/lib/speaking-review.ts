import type { EvaluateResponse, LearningReview } from "./backend";
import { validReview } from "./review";

export interface SpeakingReviewContext {
  version: 1;
  prompt: string | null;
  transcript: string | null;
  transcript_origin: "server" | "legacy" | "unavailable";
  level: string | null;
  material_title: string | null;
  created_at: string | null;
  practice_seconds: number | null;
  text?: string | null;
  instruction?: string | null;
  context_kind?: "MODEL_PARAPHRASE";
}
export const speakingCriteria = ["content", "grammar", "vocabulary", "organization"] as const;
const object = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const optionalText = (v: unknown, max: number) => v === null || (typeof v === "string" && !!v.trim() && Array.from(v).length <= max);
export function speakingContext(value: unknown): SpeakingReviewContext | null {
  if (!object(value) || value.version !== 1 ||
    (value.context_kind !== undefined && value.context_kind !== "MODEL_PARAPHRASE") ||
    (value.text !== undefined && !optionalText(value.text,1200)) ||
    (value.instruction !== undefined && !optionalText(value.instruction,500)) ||
    !optionalText(value.prompt,3000) || !optionalText(value.transcript,10000) ||
    !optionalText(value.material_title,500) || !optionalText(value.created_at,100) ||
    !(value.level === null || ["A1","A2","B1","B2","C1","C2"].includes(value.level as string)) ||
    !["server","legacy","unavailable"].includes(value.transcript_origin as string) ||
    ((value.transcript === null) !== (value.transcript_origin === "unavailable")) ||
    !(value.practice_seconds === null || (Number.isInteger(value.practice_seconds) && (value.practice_seconds as number) >= 0 && (value.practice_seconds as number) <= 86400))) return null;
  // Project only public fields, never retain unknown JSON metadata.
  return { version:1, prompt:value.prompt as string|null, transcript:value.transcript as string|null,
    transcript_origin:value.transcript_origin as SpeakingReviewContext["transcript_origin"],
    level:value.level as string|null, material_title:value.material_title as string|null,
    created_at:value.created_at as string|null, practice_seconds:value.practice_seconds as number|null,
    ...(value.text !== undefined ? {text:value.text as string|null} : {}),
    ...(value.instruction !== undefined ? {instruction:value.instruction as string|null} : {}),
    ...(value.context_kind === "MODEL_PARAPHRASE" ? {context_kind:value.context_kind} : {}) };
}
export function speakingReview(data: EvaluateResponse): LearningReview | null {
  if (!validReview(data.review) || !data.review.criteria_reviews) return null;
  const rows=data.review.criteria_reviews;
  if (data.score_breakdown && rows.some(r => data.score_breakdown![r.criterion] !== r.score)) return null;
  // Defensive check only: the saved overall is always displayed, never replaced.
  if (Math.floor((rows.reduce((sum,r)=>sum+r.score,0)+2)/4) !== data.score) return null;
  return {version:1, criteria_reviews:rows.map(r=>({criterion:r.criterion,score:r.score,
    what_was_good:r.what_was_good,issue:r.issue,evidence_from_student_answer:r.evidence_from_student_answer,
    correction:r.correction,explanation:r.explanation,improved_example:r.improved_example,practice_tip:r.practice_tip})),
    improved_version:data.review.improved_version,basis:data.review.basis};
}
export function speakingSavedData(data: EvaluateResponse): EvaluateResponse {
  const list=(value: unknown) => Array.isArray(value) && value.length<=8 && value.every(v=>typeof v==="string" && v.length<=1500) ? value as string[] : null;
  const breakdown=Object.fromEntries(speakingCriteria.flatMap(name=>{
    const v=data.score_breakdown?.[name];
    return typeof v==="number" && Number.isInteger(v) && v>=0 && v<=100 ? [[name,v]] : [];
  }));
  return {success:data.success,session_id:data.session_id,skill:"speaking",score:data.score,
    feedback:typeof data.feedback==="string" && data.feedback.length<=10000 ? data.feedback : "",
    strengths:list(data.strengths),improvements:list(data.improvements),
    score_breakdown:Object.keys(breakdown).length ? breakdown : null,
    review:speakingReview(data),speaking_context:speakingContext(data.speaking_context),
    ...(data.speaking_corrections != null ? {speaking_corrections:data.speaking_corrections} : {}),
    ...(typeof data.speaking_corrections_notice === "string" && data.speaking_corrections_notice.trim() && data.speaking_corrections_notice.length <= 500
      ? {speaking_corrections_notice:data.speaking_corrections_notice} : {})};
}
