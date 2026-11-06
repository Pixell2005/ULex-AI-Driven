/** Pure input contract shared by browser and Edge Functions; no clients/secrets. */
export type AccountField = "name" | "email" | "phone" | "nim";
export type FieldErrors = Partial<Record<AccountField, string>>;
export function nameError(value: unknown): string | undefined {
  if (typeof value !== "string" || !value.trim()) return "Enter a full name.";
  if ([...value.trim()].length > 120) return "Use at most 120 characters.";
  if (!/\p{L}/u.test(value) || /[\u0000-\u001f\u007f]/.test(value)) return "Enter a name containing letters.";
}
export function emailError(value: unknown): string | undefined {
  if (typeof value !== "string" || !value.trim()) return "Enter an email address.";
  const email = value.trim(), parts = email.split("@");
  if (email.length > 254 || parts.length !== 2) return "Enter a valid email address.";
  const [local, domain] = parts;
  if (!local || local.length > 64 || !/^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+$/.test(local)
      || local.startsWith(".") || local.endsWith(".") || local.includes("..")
      || domain.split(".").length < 2 || !domain.split(".").every(label => /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$/.test(label))) {
    return "Enter a valid email address.";
  }
}
export function normalizePhone(value: string): string { return value.trim().replace(/[ ().-]/g, ""); }
export function phoneError(value: unknown, required = false): string | undefined {
  if (value == null || value === "" || (typeof value === "string" && !value.trim())) {
    return required ? "Enter a phone number." : undefined;
  }
  if (typeof value !== "string" || value.length > 40 || !/^[+0-9 ().-]+$/.test(value)) return "Enter a valid Indonesian phone number.";
  // Mobile and geographic national numbers; this checks shape, not ownership.
  if (!/^(?:08[1-9][0-9]{7,10}|0[2-79][0-9]{7,10}|\+628[1-9][0-9]{7,10}|\+62[2-79][0-9]{7,10})$/.test(normalizePhone(value))) {
    return "Use a valid Indonesian number, e.g. 081234567890 or +6281234567890.";
  }
}
export function nimError(value: unknown): string | undefined {
  // Existing ULex contract only. No invented institutional length/year prefix.
  if (typeof value !== "string" || !value.trim()) return "Enter your official Student ID (NIM).";
  if ([...value.trim()].length > 50 || /[\u0000-\u001f\u007f]/.test(value) || !/[\p{L}\p{N}]/u.test(value)) return "Enter a valid Student ID (maximum 50 characters).";
}
export function accountErrors(input: Record<string, unknown>, student = false, phoneRequired = false): FieldErrors {
  const pairs: [AccountField, string | undefined][] = [["name", nameError(input.name)], ["email", emailError(input.email)], ["phone", phoneError(input.phone, phoneRequired)]];
  if (student) pairs.push(["nim", nimError(input.nim)]);
  return Object.fromEntries(pairs.filter(([, error]) => error)) as FieldErrors;
}
export const PAYMENT_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const PAYMENT_MAX_BYTES = 5 * 1024 * 1024;
export function paymentFileError(file: { type: string; size: number }): string | undefined {
  if (!PAYMENT_TYPES.includes(file.type)) return "Choose a JPEG, PNG, or WebP image.";
  if (file.size <= 0 || file.size > PAYMENT_MAX_BYTES) return "Choose a non-empty image up to 5 MB.";
}
export async function paymentContentError(file: Blob): Promise<string | undefined> {
  try {
    const b = new Uint8Array(await file.slice(0, 12).arrayBuffer());
    const jpeg = file.type === "image/jpeg" && b[0] === 255 && b[1] === 216 && b[2] === 255;
    const png = file.type === "image/png" && [137,80,78,71,13,10,26,10].every((v,i) => b[i] === v);
    const webp = file.type === "image/webp" && [82,73,70,70].every((v,i) => b[i] === v) && [87,69,66,80].every((v,i) => b[i+8] === v);
    return jpeg || png || webp ? undefined : "The file content does not match its image type.";
  } catch { return "The image could not be read. Choose another file."; }
}
