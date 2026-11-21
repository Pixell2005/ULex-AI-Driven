import { writingCasefoldMapping } from "./writing-casefold-unicode15_1.generated";
import { writingPolicy } from "./writing-policy";

// Format parity with str(uuid.UUID(value)) === value; ownership is checked server-side.
export function canonicalWritingUuid(value: unknown): value is string {
  return typeof value === "string" && value.length === 36 &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value);
}

// Static Python Unicode 15.1 full casefold. No normalization or runtime JS casing.
export function writingCasefold(value: string): string {
  return Array.from(value, char => writingCasefoldMapping[char.codePointAt(0)!] ?? char).join("");
}

export function uniqueWritingRequirements(rows: readonly { text: string }[]): boolean {
  return new Set(rows.map(row => writingCasefold(row.text))).size === rows.length;
}

// Public v1 is historical; v2 adds the exact student-visible context snapshot.
export function writingTaskContextValid(task: any): boolean {
  if (!task || typeof task !== "object" || Array.isArray(task)) return false;
  const fields = ["version", "action_id", "material_id", "level", "task_type", "objective", "requirements", "word_policy"];
  if (task.version === 2) fields.push("category", "context");
  if (![1, 2].includes(task.version) || Object.keys(task).sort().join("|") !== fields.sort().join("|")) return false;
  if (task.version === 1) return true;
  return task.category === "SELF_CONTAINED" ? task.context === null :
    task.category === "SOURCE_DEPENDENT" && typeof task.context === "string" && !!task.context.trim() && Array.from(task.context).length <= 5000;
}

export function validPublicWritingTask(t: any): boolean {
  if (!writingTaskContextValid(t) || !canonicalWritingUuid(t.action_id) || !canonicalWritingUuid(t.material_id) || t.task_type !== "OPEN_RESPONSE") return false;
  const text = (s: any, n: number) => typeof s === "string" && !!s.trim() && Array.from(s).length <= n;
  const p = writingPolicy(t.level);
  return !!p.recommended && text(t.objective, 400) && !!t.word_policy && Object.keys(t.word_policy).sort().join("|") === "minimum_submit|recommended" &&
    t.word_policy.minimum_submit === p.minimum && JSON.stringify(t.word_policy.recommended) === JSON.stringify(p.recommended) &&
    Array.isArray(t.requirements) && t.requirements.length >= 1 && t.requirements.length <= 4 && t.requirements.every((r: any, i: number) =>
      !!r && Object.keys(r).sort().join("|") === "id|kind|text" && r.id === `R${i + 1}` && r.kind === "SEMANTIC" && text(r.text, 200)) && uniqueWritingRequirements(t.requirements);
}
