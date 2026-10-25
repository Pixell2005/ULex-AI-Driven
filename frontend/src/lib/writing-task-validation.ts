import { writingCasefoldMapping } from "./writing-casefold-unicode15_1.generated";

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
