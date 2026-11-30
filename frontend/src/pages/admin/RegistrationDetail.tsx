import { registrationContactIssues, allowedRegistrationIssues, REGISTRATION_ISSUES, type RegistrationIssue } from "../../lib/account-validation";
import { userError } from "../../lib/errors";
import { useState, useEffect, useRef } from "react";
import { useNavigate, useParams } from "react-router";
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  User,
  Mail,
  Phone,
  Hash,
  School,
  ChevronRight,
  ImageIcon,
  ZoomIn,
  X,
} from "lucide-react";
import { supabase } from "../../lib/supabase";
import {
  getPaymentProofUrl, rejectRegistration, retryRegistrationRejectionEmail, type RegistrationEmailStatus,
} from "../../lib/backend";
import { stagingOnboardingHold } from "../../lib/panelist-mode";

interface Registration {
  id: string;
  name: string;
  email: string;
  nim: string;
  phone: string | null;
  payment_proof_url: string | null;
  payment_status: string;
  status: string;
  notes: string | null;
  assigned_class_id: string | null;
  reject_reason: string | null;
  rejection_email_status: RegistrationEmailStatus | null;
  created_at: string;
}

interface ClassRow {
  id: string;
  name: string;
  description: string | null;
  teacher_id: string | null;
  capacity: number;
  status: string;
  enrolled: number; // derived from class_students count
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

const rejectionEmailMessage: Record<RegistrationEmailStatus, string> = {
  sent: "Email accepted for delivery.",
  pending: "Email has not been sent. You can retry.",
  uncertain: "Email delivery could not be confirmed. You can retry.",
  review_required: "Check delivery with the email provider before sending another message.",
};

export default function RegistrationDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  // Registration data
  const [registration, setRegistration] = useState<Registration | null>(null);
  const [loadingReg, setLoadingReg] = useState(true);
  const [regError, setRegError] = useState<string | null>(null);

  // Classes for approval
  const [classes, setClasses] = useState<ClassRow[]>([]);
  const [loadingClasses, setLoadingClasses] = useState(false);

  // UI action state (mirrors original)
  const [action, setAction] = useState<"approve" | "reject" | null>(null);
  const [selectedClass, setSelectedClass] = useState("");
  const [paymentReviewed, setPaymentReviewed] = useState(false);
  const [proofVisible, setProofVisible] = useState(false);
  const [approved, setApproved] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [lightboxOpen, setLightboxOpen] = useState(false);

  // Submitting state
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const revision = useRef(0);

  // Signed URL for payment proof (Phase 16A.2 — private bucket)
  const [proofSignedUrl, setProofSignedUrl] = useState<string | null>(null);
  const [proofLoading, setProofLoading] = useState(false);
  const [approvalIssues, setApprovalIssues] = useState<RegistrationIssue[]>([]);
  const contactIssues = registration ? registrationContactIssues({ ...registration }) : [];
  const currentIssues = allowedRegistrationIssues([...contactIssues, ...approvalIssues, ...(registration && !registration.payment_proof_url ? ["PROOF_REQUIRED"] : [])]);

  // Load the registration
  useEffect(() => {
    if (!id) return;
    revision.current++;
    let cancelled = false;
    setRegistration(null); setApproved(false); setAction(null); setProofSignedUrl(null); setLightboxOpen(false); setPaymentReviewed(false); setProofVisible(false); setApprovalIssues([]);
    setRejectReason(""); setActionError(null); setSubmitting(false);
    async function fetchRegistration() {
      setLoadingReg(true);
      setRegError(null);
      const { data, error } = await supabase
        .from("registrations")
        .select(
          "id, name, email, nim, phone, payment_proof_url, payment_status, status, notes, assigned_class_id, reject_reason, rejection_email_status, created_at"
        )
        .eq("id", id)
        .single();

      if (cancelled) return;
      if (error) {
        console.error("ULex RegistrationDetail: request event");
        setRegError("Registration not found or could not be loaded.");
      } else {
        setRegistration(data);
      }
      setLoadingReg(false);
    }
    fetchRegistration();
    return () => { cancelled = true; revision.current++; };
  }, [id]);

  // Load signed URL for payment proof when registration loads
  useEffect(() => {
    setProofSignedUrl(null); setProofVisible(false); setPaymentReviewed(false);
    if (!registration?.payment_proof_url || !registration?.id) return;
    let cancelled = false;
    setProofLoading(true);
    getPaymentProofUrl(registration.id)
      .then((url) => { if (!cancelled) setProofSignedUrl(url); })
      .catch((err) => console.error("RegistrationDetail: proof access failed"))
      .finally(() => { if (!cancelled) setProofLoading(false); });
    return () => { cancelled = true; };
  }, [registration?.id, registration?.payment_proof_url]);

  // Load classes when approve panel is opened
  useEffect(() => {
    if (action !== "approve") return;
    async function fetchClasses() {
      setLoadingClasses(true);
      // Fetch classes with a count of enrolled students via class_students
      const { data, error } = await supabase
        .from("classes")
        .select("id, name, description, teacher_id, capacity, status, class_students(count)")
        .eq("status", "Active")
        .order("name");

      if (error) {
        console.error("ULex RegistrationDetail: request event");
        setClasses([]);
        setActionError("Could not load active classes. Reopen approval to retry.");
      } else {
        const rows: ClassRow[] = (data ?? []).map((cls) => ({
          id: cls.id,
          name: cls.name,
          description: cls.description,
          teacher_id: cls.teacher_id,
          capacity: cls.capacity,
          status: cls.status,
          enrolled: (cls.class_students as { count: number }[])?.[0]?.count ?? 0,
        }));
        setClasses(rows);
      }
      setLoadingClasses(false);
    }
    fetchClasses();
  }, [action]);

  // Approve handler — calls the approve-registration Edge Function which
  // coordinates Auth invitation and atomic profile/optional enrollment finalization.
  async function handleApprove() {
    if (!registration || !paymentReviewed || !proofVisible || currentIssues.length || submitting) return;
    if (stagingOnboardingHold) { setActionError(stagingOnboardingHold); return; }
    setSubmitting(true);
    setActionError(null);

    const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string;
    const anonKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string;

    // Get the current admin's session token to authorize the Edge Function call.
    // The Edge Function verifies this token server-side and checks that the
    // caller has role = 'admin' and status = 'Active' in the profiles table.
    let responseData: { success?: boolean; warning?: string; error?: string; error_code?: string; issues?: unknown } = {};
    try {
      const { data: sessionData } = await supabase.auth.getSession();
      const accessToken = sessionData?.session?.access_token;

      if (!accessToken) {
        setActionError("Your session has expired. Please sign in again.");
        setSubmitting(false);
        return;
      }

      const res = await fetch(`${supabaseUrl}/functions/v1/approve-registration`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          // Send the admin's JWT — Edge Function uses this to verify identity
          "Authorization": `Bearer ${accessToken}`,
          // apikey is required by the Supabase gateway (anon key, not secret)
          "apikey": anonKey,
        },
        body: JSON.stringify({
          registration_id: registration.id,
          assigned_class_id: selectedClass || null,
          payment_reviewed: paymentReviewed,
        }),
      });

      responseData = await res.json();

      if (!res.ok && responseData.error_code === "REGISTRATION_CORRECTION_REQUIRED") {
        const issues = allowedRegistrationIssues(responseData.issues);
        if (issues.length) { setApprovalIssues(issues); setActionError("Correct the Pending registration before approval."); setSubmitting(false); return; }
      }
      if (!res.ok || responseData.success !== true || responseData.warning) {
        throw new Error(responseData.warning ?? responseData.error ?? "Approval could not be confirmed. Reload before retrying.");
      }
    } catch (err) {
      const message = userError(err);
      console.error("ULex RegistrationDetail: request event");
      setActionError(message);
      setSubmitting(false);
      return;
    }

    setSubmitting(false);
    setApproved(true);
  }



  async function handleRejection(retryEmail = false) {
    const reason = rejectReason.trim();
    if (!registration || submitting || (!retryEmail && !reason)) return;
    const requestRevision = revision.current;
    const registrationId = registration.id;
    setSubmitting(true);
    setActionError(null);
    try {
      const emailStatus = retryEmail
        ? await retryRegistrationRejectionEmail(registrationId)
        : await rejectRegistration(registrationId, reason);
      if (requestRevision !== revision.current) return;
      setRegistration((current) => current?.id === registrationId ? {
        ...current,
        status: "Rejected",
        reject_reason: retryEmail ? current.reject_reason : reason,
        rejection_email_status: emailStatus,
      } : current);
      setAction(null);
    } catch (error) {
      if (requestRevision === revision.current) {
        setActionError(userError(error));
      }
    } finally {
      if (requestRevision === revision.current) setSubmitting(false);
    }
  }

  // ── Loading / error states ────────────────────────────────────────────────
  if (loadingReg) {
    return (
      <div className="p-8 text-center">
        <div className="w-8 h-8 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
        <p className="text-sm text-gray-400">Loading registration…</p>
      </div>
    );
  }

  if (regError || !registration) {
    return (
      <div className="p-8 text-center text-gray-500">
        {regError ?? "Registration not found."}
      </div>
    );
  }

  const r = registration;
  const assignedClass = classes.find((c) => c.id === selectedClass);

  // ── Done screen (unchanged visual) ───────────────────────────────────────
  if (approved) {
    return (
      <div className="p-6 lg:p-8 max-w-md mx-auto">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <div className="w-16 h-16 rounded-2xl flex items-center justify-center mx-auto mb-5 bg-success-bg">
            <CheckCircle2 size={32} className="text-success" />
          </div>
          <h2 className="text-xl font-800 text-gray-900 mb-1">
            Student approved
          </h2>
          <p className="text-sm text-gray-500 mb-4 leading-relaxed">
            {assignedClass ? `${r.name} has been approved and assigned to ${assignedClass.name}.` : `${r.name} has been approved. No class is assigned yet.`}
          </p>
          {assignedClass && (
            <div className="flex items-center gap-2 justify-center mb-6 bg-brand-50 rounded-xl px-4 py-2.5">
              <School size={15} className="text-brand-600" />
              <span className="text-sm font-600 text-brand-700">{assignedClass.name}</span>
              {assignedClass.description && (
                <span className="text-xs text-brand-500">{assignedClass.description}</span>
              )}
            </div>
          )}
          <button
            onClick={() => navigate("/admin/registrations")}
            className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors"
          >
            Back to Registrations
          </button>
        </div>
      </div>
    );
  }

  // ── Main detail view ──────────────────────────────────────────────────────
  return (
    <div className="p-6 lg:p-8 max-w-xl mx-auto space-y-5">
      <button
        onClick={() => navigate("/admin/registrations")}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
      >
        <ArrowLeft size={16} /> Back to Registrations
      </button>

      <h1 className="text-2xl font-800 text-gray-900">Review Registration</h1>

      {r.status === "Pending" && currentIssues.length > 0 && <div role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        <h2 className="font-700 mb-2">Corrections required before approval</h2>
        <ul className="list-disc pl-5 space-y-1">{currentIssues.map(code => <li key={code}>{REGISTRATION_ISSUES[code]}</li>)}</ul>
        <p className="mt-2">Confirm corrections with the applicant. Do not guess contact details or reuse another person's receipt. Payment confirmation is separate from account approval.</p>
      </div>}
      {/* Student info */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Student Information</h2>
        <div className="space-y-3">
          {[
            { icon: User, label: "Full name", val: r.name },
            { icon: Hash, label: "Student ID (NIM)", val: r.nim },
            { icon: Mail, label: "Email", val: r.email },
            { icon: Phone, label: "Phone", val: r.phone ?? "—" },
          ].map(({ icon: Icon, label, val }) => (
            <div key={label} className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-gray-100 flex items-center justify-center flex-shrink-0">
                <Icon size={15} className="text-gray-500" />
              </div>
              <div>
                <p className="text-xs text-gray-400">{label}</p>
                <p className="text-sm font-500 text-gray-900">{val}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Registration info */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Registration Details</h2>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className="text-xs text-gray-400 mb-0.5">Registration date</p>
            <p className="font-500 text-gray-900">{formatDate(r.created_at)}</p>
          </div>
          <div>
            <p className="text-xs text-gray-400 mb-0.5">Payment status</p>
            <span
              className={`text-xs font-600 px-2.5 py-0.5 rounded-full ${
                r.payment_status === "Confirmed"
                  ? "bg-success-bg text-success"
                  : "bg-warning-bg text-warning"
              }`}
            >
              {r.payment_status}
            </span>
          </div>
        </div>
        {r.notes && (
          <div className="mt-3 pt-3 border-t border-gray-100">
            <p className="text-xs text-gray-400 mb-1">Notes</p>
            <p className="text-sm text-gray-600">{r.notes}</p>
          </div>
        )}
      </div>

      {/* Payment proof */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <div className="flex items-center gap-2 mb-4">
          <ImageIcon size={15} className="text-gray-500" />
          <h2 className="font-700 text-gray-900">Payment Proof</h2>
        </div>
        {r.payment_proof_url ? (
          proofLoading ? (
            <div className="border-2 border-dashed border-gray-200 rounded-xl p-8 text-center">
              <div className="w-6 h-6 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
              <p className="text-sm text-gray-400">Loading payment proof…</p>
            </div>
          ) : proofSignedUrl ? (
          <div className="rounded-xl overflow-hidden border border-gray-200 bg-gray-50">
            <div
              className="relative group cursor-pointer"
              onClick={() => setLightboxOpen(true)}
            >
              <img
                src={proofSignedUrl}
                alt="Payment proof"
                onLoad={() => setProofVisible(true)}
                onError={() => { setProofVisible(false); setPaymentReviewed(false); }}
                className="w-full max-h-48 object-contain"
              />
              <div className="absolute inset-0 bg-black/0 group-hover:bg-black/20 transition-colors flex items-center justify-center">
                <div className="opacity-0 group-hover:opacity-100 transition-opacity bg-white/90 backdrop-blur-sm text-gray-800 text-xs font-600 px-3 py-1.5 rounded-lg flex items-center gap-1.5 shadow-sm">
                  <ZoomIn size={13} /> View full image
                </div>
              </div>
            </div>
            <div className="px-4 py-2.5 flex items-center justify-between border-t border-gray-200">
              <span className="text-xs text-gray-500">Uploaded by student</span>
              <button
                onClick={() => setLightboxOpen(true)}
                className="text-xs text-brand-600 font-600 hover:text-brand-700 flex items-center gap-1"
              >
                <ZoomIn size={12} /> View full
              </button>
            </div>
          </div>
          ) : (
            <div className="border-2 border-dashed border-gray-200 rounded-xl p-8 text-center">
              <p className="text-sm text-gray-500">Could not load payment proof</p>
              <p className="text-xs text-gray-400 mt-0.5">The signed URL may have expired. Refresh to try again.</p>
            </div>
          )
        ) : (
          <div className="border-2 border-dashed border-gray-200 rounded-xl p-8 text-center">
            <div className="w-10 h-10 rounded-xl bg-gray-100 flex items-center justify-center mx-auto mb-3">
              <ImageIcon size={18} className="text-gray-300" />
            </div>
            <p className="text-sm font-500 text-gray-500">No payment proof uploaded</p>
            <p className="text-xs text-gray-400 mt-0.5">
              Student has not submitted payment evidence yet
            </p>
          </div>
        )}
      </div>

      {/* Lightbox */}
      {lightboxOpen && proofSignedUrl && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
          onClick={() => setLightboxOpen(false)}
        >
          <div
            className="relative max-w-3xl w-full"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              onClick={() => setLightboxOpen(false)}
              className="absolute -top-3 -right-3 w-8 h-8 bg-white rounded-full flex items-center justify-center shadow-lg hover:bg-gray-100 transition-colors z-10"
            >
              <X size={15} className="text-gray-700" />
            </button>
            <img
              src={proofSignedUrl}
              alt="Payment proof full view"
              className="w-full rounded-2xl shadow-2xl"
            />
          </div>
        </div>
      )}

      {/* Action error banner */}
      {actionError && (
        <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-xl px-4 py-3">
          {actionError}
        </div>
      )}

      {/* Actions — only shown for Pending registrations */}
      {r.status !== "Pending" ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm px-5 py-4 flex items-center gap-3">
          {r.status === "Approved" ? (
            <CheckCircle2 size={18} className="text-success flex-shrink-0" />
          ) : (
            <XCircle size={18} className="text-danger flex-shrink-0" />
          )}
          <div>
            <p className="text-sm font-600 text-gray-900">
              This registration has been{" "}
              <span
                className={
                  r.status === "Approved" ? "text-success" : "text-danger"
                }
              >
                {r.status.toLowerCase()}
              </span>
              .
            </p>
            {r.status === "Rejected" && r.reject_reason && (
              <p className="text-sm text-gray-700 mt-2 whitespace-pre-wrap break-words">{r.reject_reason}</p>
            )}
            {r.status === "Rejected" && r.rejection_email_status && (
              <div className="mt-3">
                <p role="status" className="text-sm text-gray-600">{rejectionEmailMessage[r.rejection_email_status]}</p>
                {["pending", "uncertain"].includes(r.rejection_email_status) && (
                  <button type="button" disabled={submitting} onClick={() => handleRejection(true)}
                    className="mt-2 rounded-xl border border-brand-200 px-3 py-2 text-sm font-600 text-brand-700 disabled:opacity-50">
                    {submitting ? "Sending…" : "Retry email"}
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      ) : !action ? (
        <div className="flex gap-3">
          <button
            onClick={() => { setAction("reject"); setActionError(null); }}
            className="flex-1 flex items-center justify-center gap-2 bg-danger-bg text-danger border border-danger/20 py-3 rounded-xl font-600 text-sm hover:bg-red-100 transition-colors"
          >
            <XCircle size={16} /> Reject
          </button>
          <button
            onClick={() => { setAction("approve"); setActionError(null); }}
            className="flex-1 flex items-center justify-center gap-2 bg-success text-white py-3 rounded-xl font-700 text-sm hover:bg-emerald-600 transition-colors"
          >
            <CheckCircle2 size={16} /> Approve Student
          </button>
        </div>
      ) : action === "approve" ? (
        /* Class selection step */
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center gap-2 mb-1">
            <School size={16} className="text-brand-600" />
            <h3 className="font-700 text-gray-900">Class assignment (optional)</h3>
          </div>
          <p className="text-sm text-gray-500 mb-4">Choose a class now or assign one later in Class Management.</p>

          <label className="flex items-center gap-2 text-sm mb-4"><input type="radio" name="approval-class" checked={!selectedClass} onChange={() => setSelectedClass("")} />No class yet — assign later</label>
          {loadingClasses ? (
            <div className="py-6 text-center">
              <div className="w-6 h-6 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-2" />
              <p className="text-xs text-gray-400">Loading classes…</p>
            </div>
          ) : classes.length === 0 ? (
            <p className="text-sm text-gray-400 py-4 text-center">No active classes available.</p>
          ) : (
            <div className="space-y-2.5 mb-5">
              {classes.map((cls) => {
                const spotsLeft = cls.capacity - cls.enrolled;
                return (
                  <button
                    key={cls.id}
                    onClick={() => setSelectedClass(cls.id)}
                    className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                      selectedClass === cls.id
                        ? "border-brand-600 bg-brand-50"
                        : "border-gray-200 hover:border-brand-300"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div
                          className={`w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 ${
                            selectedClass === cls.id ? "bg-brand-600" : "bg-gray-100"
                          }`}
                        >
                          <School
                            size={14}
                            className={
                              selectedClass === cls.id ? "text-white" : "text-gray-400"
                            }
                          />
                        </div>
                        <div>
                          <p
                            className={`font-700 text-sm ${
                              selectedClass === cls.id ? "text-brand-700" : "text-gray-900"
                            }`}
                          >
                            {cls.name}
                          </p>
                          {cls.description && (
                            <p className="text-xs text-gray-400">{cls.description}</p>
                          )}
                        </div>
                      </div>
                      <div className="text-right flex-shrink-0 ml-3">
                        <p className="text-xs text-gray-400">
                          {cls.enrolled}/{cls.capacity} enrolled
                        </p>
                        <p
                          className={`text-xs font-600 ${
                            spotsLeft <= 3 ? "text-warning" : "text-success"
                          }`}
                        >
                          {spotsLeft} spots left
                        </p>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          )}

          <label className="flex items-start gap-2 text-sm text-gray-600 mb-4"><input type="checkbox" aria-label="Payment proof reviewed" checked={paymentReviewed} disabled={submitting || !proofVisible} onChange={e => setPaymentReviewed(e.target.checked)} />I have reviewed the payment receipt, amount, date and recipient. An uploaded image alone does not confirm payment.</label>
          <div className="flex gap-3">
            <button
              onClick={() => { setAction(null); setSelectedClass(""); }}
              disabled={submitting}
              className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
            >
              Back
            </button>
            <button
              onClick={handleApprove}
              disabled={!paymentReviewed || !proofVisible || currentIssues.length > 0 || submitting}
              className="flex-1 flex items-center justify-center gap-2 bg-success text-white py-2.5 rounded-xl font-700 text-sm hover:bg-emerald-600 disabled:opacity-40 transition-colors"
            >
              {submitting ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                <>
                  <CheckCircle2 size={15} /> Confirm Approval
                  {selectedClass && <ChevronRight size={14} />}
                </>
              )}
            </button>
          </div>
        </div>
      ) : (
        /* Reject flow */
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <label htmlFor="registration-rejection-reason" className="block font-700 text-gray-900 mb-2">Reason for rejection (required)</label>
          <p id="registration-rejection-help" className="mb-3 text-sm text-gray-500">ULex will send this reason to the email address on this registration.</p>
          <textarea
            id="registration-rejection-reason"
            aria-describedby="registration-rejection-help"
            required
            maxLength={1000}
            disabled={submitting}
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            rows={3}
            placeholder="Provide a reason for rejecting this registration..."
            className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all resize-none mb-3"
          />
          <div className="flex gap-3">
            <button
              onClick={() => { setAction(null); setActionError(null); }}
              disabled={submitting}
              className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={() => handleRejection()}
              disabled={submitting || !rejectReason.trim()}
              className="flex-1 flex items-center justify-center gap-2 bg-danger text-white py-2.5 rounded-xl font-600 text-sm hover:bg-red-600 disabled:opacity-40 transition-colors"
            >
              {submitting ? (
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              ) : (
                "Confirm Rejection"
              )}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
