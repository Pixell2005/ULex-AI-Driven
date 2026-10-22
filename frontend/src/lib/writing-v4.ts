import policyData from "../../../backend/app/services/writing_v4_policy.json";
import { validWritingV3 } from "./writing-v3";

const policy: any = policyData;
export interface ScoreExplanation {
  criterion: string; band: string;
  basis: { code: string; evidence: { start: number; end: number; text: string } }[];
  interpretation: string; observations: string[]; guidance: string;
  guidance_kind: "OPTIONAL_PRACTICE" | "SUPPORTED_TARGET";
}
const keys = (v: any, expected: string[]) => !!v && typeof v === "object" && !Array.isArray(v) &&
  Object.keys(v).sort().join("|") === expected.slice().sort().join("|");
const names = ["content", "grammar", "vocabulary", "organization"];

export function validWritingV4(v: any): boolean {
  try {
    if (!keys(v, ["version", "skill", "basis", "task_reference", "task", "answer_text", "answer_word_count",
      "assessment", "criteria_reviews", "improved_version", "rubric_id", "score_explanations"]) || v.version !== 4 || v.rubric_id !== policy.rubric_id) return false;
    const { rubric_id: _rubric, score_explanations: explanations, ...old } = v;
    if (!validWritingV3({ ...old, version: 3 }) || !Array.isArray(explanations) || explanations.length !== 4) return false;
    const scores = names.map(n => v.assessment.score_breakdown[n]);
    if (v.assessment.score !== Math.floor((scores.reduce((a, b) => a + b, 0) + 2) / 4)) return false;
    return explanations.every((x: any, i: number) => {
      const r = v.assessment.criteria[i], c = v.criteria_reviews[i];
      const band = policy.bands.find((b: any) => b.minimum <= r.score && r.score <= b.maximum);
      if (!keys(x, ["criterion", "band", "basis", "interpretation", "observations", "guidance", "guidance_kind"]) ||
        x.criterion !== names[i] || x.band !== band.code || !Array.isArray(x.basis) || x.basis.length < 1 || x.basis.length > 2 ||
        new Set(x.basis.map((b: any) => b.code)).size !== x.basis.length) return false;
      if (!x.basis.every((item: any) => {
        if (!keys(item, ["code", "evidence"]) || !Object.prototype.hasOwnProperty.call(policy.reasons, item.code)) return false;
        const rule = policy.reasons[item.code], e = item.evidence;
        if (rule.criterion !== names[i] || !rule.bands.includes(x.band) || !rule.modes.includes(r.mode) ||
          (rule.focus && rule.focus !== r.development_kind) || !keys(e, ["start", "end", "text"])) return false;
        const chars = Array.from(v.answer_text as string);
        if (!Number.isInteger(e.start) || !Number.isInteger(e.end) || e.start < 0 || e.start >= e.end ||
          e.end > chars.length || e.end - e.start > 250 || typeof e.text !== "string" || !e.text.trim() ||
          chars.slice(e.start, e.end).join("") !== e.text) return false;
        const covered = v.assessment.relevance.status === "ON_TOPIC" && v.assessment.coverage.every((q: any) => q.status === "FULFILLED");
        return !(item.code === "C_TASK_ADDRESSED" && !covered) && !(item.code === "C_TASK_GAP" && covered) &&
          !(item.code === "G_SUPPORTED_EDIT" && !r.operation);
      })) return false;
      if (r.mode === "LOCAL_CORRECTION" && !x.basis.some((b: any) => b.code === "G_SUPPORTED_EDIT")) return false;
      if (r.mode === "DEVELOPMENTAL_FEEDBACK" && !x.basis.some((b: any) => policy.reasons[b.code].focus === r.development_kind)) return false;
      const guidance = c.guidance || (r.mode === "LOCAL_CORRECTION" ? c.practice_tip : policy.optional_practice[names[i]]);
      return x.interpretation === band.label + " for this " + v.task.level + " task. " + band.description &&
        JSON.stringify(x.observations) === JSON.stringify(x.basis.map((b: any) => policy.reasons[b.code].text)) &&
        x.guidance === guidance && x.guidance_kind === (r.mode === "NO_ISSUE" ? "OPTIONAL_PRACTICE" : "SUPPORTED_TARGET");
    });
  } catch { return false; }
}
