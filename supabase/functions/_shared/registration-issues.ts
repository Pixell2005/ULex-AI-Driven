import { accountErrors } from "./account-validation.ts";
export const REGISTRATION_ISSUES = {
  PROVISIONING_RECONCILIATION_REQUIRED: "A provisioning attempt exists. Reconcile the same attempt before correcting or retrying.",
  IDENTITY_CONFLICT: "Review the email and Student ID conflict with an existing account.",
  NAME_INVALID: "Correct the applicant's name.",
  NIM_INVALID: "Confirm the applicant's official Student ID.",
  EMAIL_INVALID: "Ask the applicant for a valid email address.",
  PHONE_REQUIRED: "Ask the applicant for an Indonesian phone number.",
  PHONE_INVALID: "Ask the applicant to confirm a valid Indonesian phone number.",
  PROOF_REQUIRED: "Obtain the applicant's payment receipt.",
  PROOF_LOCATOR_INVALID: "The receipt reference is not a permitted Storage locator.",
  PROOF_NOT_FOUND: "The referenced receipt is missing from private Storage.",
  PROOF_TYPE_INVALID: "The receipt must be JPEG, PNG, or WebP.",
  PROOF_SIZE_INVALID: "The receipt must be non-empty and at most 5 MB.",
} as const;
export type RegistrationIssue = keyof typeof REGISTRATION_ISSUES;
export function allowedRegistrationIssues(value: unknown): RegistrationIssue[] {
  return Array.isArray(value) ? [...new Set(value.filter((v): v is RegistrationIssue => typeof v === "string" && Object.prototype.hasOwnProperty.call(REGISTRATION_ISSUES, v)))] : [];
}
export function registrationContactIssues(input: Record<string, unknown>): RegistrationIssue[] {
  const errors = accountErrors(input, true, true), issues: RegistrationIssue[] = [];
  if (errors.name) issues.push("NAME_INVALID");
  if (errors.nim) issues.push("NIM_INVALID");
  if (errors.email) issues.push("EMAIL_INVALID");
  if (errors.phone) issues.push(input.phone == null || (typeof input.phone === "string" && !input.phone.trim()) ? "PHONE_REQUIRED" : "PHONE_INVALID");
  return issues;
}
