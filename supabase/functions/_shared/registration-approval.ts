import { findAuthUser, normalizeEmail, type AuthAdmin, type AuthUser } from "./auth-users.ts";
import { registrationContactIssues, allowedRegistrationIssues, type RegistrationIssue } from "./registration-issues.ts";

export class ApprovalError extends Error {
  constructor(public status: number, message: string, public issues: RegistrationIssue[] = []) { super(message); }
}
interface ApprovalStart {
  success: boolean; registration_id: string; assigned_class_id: string | null; attempt_id: string;
  name: string; email: string; nim: string; phone: string | null; class_name: string | null;
}
export interface ApprovalClient {
  rpc(name: string, args: Record<string, unknown>): PromiseLike<{ data: any; error: any }>;
}
export interface InviteAdmin extends AuthAdmin {
  inviteUserByEmail(email: string, options: { data: Record<string, unknown>; redirectTo: string }): Promise<{ data: { user: AuthUser | null } | null; error: unknown }>;
}
function rpcFailure(error: any): ApprovalError {
  if (error?.code === "23505") return new ApprovalError(409, "Review the registration identity conflict.", ["IDENTITY_CONFLICT"]);
  if (error?.code === "23514" && typeof error.details === "string") {
    try {
      const details = JSON.parse(error.details);
      const issues = allowedRegistrationIssues(details?.issues);
      if (details?.code === "REGISTRATION_RECONCILIATION_REQUIRED") return new ApprovalError(409, "Reconcile the existing provisioning attempt; no new invitation was attempted.", ["PROVISIONING_RECONCILIATION_REQUIRED", ...issues]);
      if (details?.code === "REGISTRATION_CORRECTION_REQUIRED" && issues.length) return new ApprovalError(409, "Correct the Pending registration before approval.", issues);
    } catch { /* Unknown SQL details are never forwarded. */ }
  }
  const status = error?.code === "42501" ? 403 : error?.code === "P0002" ? 404 : error?.code === "23514" || error?.code === "23505" ? 409 : 502;
  return new ApprovalError(status, "Approval not confirmed. Reload and retry the same registration/class; provisioning may require reconciliation.");
}
export async function approveRegistration(client: ApprovalClient, admin: InviteAdmin,
  registrationId: string, classId: string | null, redirectTo: string, paymentReviewed = false) {
  if (paymentReviewed !== true) throw new ApprovalError(400, "Review the payment proof before approval.");
  const started = await client.rpc("begin_registration_approval", { p_registration_id: registrationId, p_class_id: classId });
  if (started.error) throw rpcFailure(started.error);
  const start = started.data as ApprovalStart;
  if (!start?.success || !start.attempt_id) throw new ApprovalError(502, "Approval preparation was not confirmed.");
  const contactIssues = registrationContactIssues({ ...start });
  if (contactIssues.length) throw new ApprovalError(409, "Correct the Pending registration before approval.", contactIssues);
  const email = normalizeEmail(start.email);
  let user: AuthUser | null;
  try { user = await findAuthUser(admin, email); }
  catch { throw new ApprovalError(502, "Account lookup failed; no invitation attempted."); }
  let invited = false;
  if (!user) {
    const result = await admin.inviteUserByEmail(email, {
      data: { name: start.name, role: "student", ulex_registration_attempt: start.attempt_id }, redirectTo,
    });
    user = result.data?.user ?? null;
    invited = !result.error && !!user;
    if (result.error || !user) {
      // Another request or an ambiguous invite timeout may already have provisioned it.
      try { user = await findAuthUser(admin, email); }
      catch { throw new ApprovalError(502, "Invitation outcome unconfirmed; retry for reconciliation. No rollback is claimed."); }
      if (!user) throw new ApprovalError(502, "Invitation not confirmed; retry for reconciliation. No rollback is claimed.");
    }
  }
  // SQL checks the stored person, existing profile or private journal nonce against Auth.
  // No client-supplied name, role or status is used for provisioning.
  const finished = await client.rpc("complete_registration_approval", {
    p_registration_id: registrationId, p_class_id: classId, p_auth_user_id: user.id,
  });
  if (finished.error) throw rpcFailure(finished.error);
  if (!finished.data?.success || finished.data.status !== "Approved") throw new ApprovalError(502, "Approval persistence was not confirmed; reload before retrying.");
  return { ...finished.data, class_name: start.class_name,
    message: invited ? "Student approved. An invitation email has been sent." : "Student approval reconciled with the existing account." };
}
