import { accountErrors, normalizePhone, type FieldErrors } from "../../lib/account-validation";
import { userError } from "../../lib/errors";
import AccountManagement from "../../components/admin/AccountManagement";
import { readAdminRows, type AdminClassRow } from "../../lib/admin-data";
import { useState, useEffect, useCallback, useRef } from "react";
import { BookUser, Plus, Check, X, Mail, Phone, RefreshCw } from "lucide-react";
import { supabase } from "../../lib/supabase";
import { stagingOnboardingHold } from "../../lib/panelist-mode";

// ── Types ─────────────────────────────────────────────────────────────────────

interface TeacherProfile {
  id: string;
  name: string;
  email: string;
  phone: string | null;
  status: string;
}

// ── Create Teacher Modal ──────────────────────────────────────────────────────

interface CreateTeacherModalProps {
  onCreated: () => void;
  onClose: () => void;
}

function CreateTeacherModal({ onCreated, onClose }: CreateTeacherModalProps) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [serverErrors, setServerErrors] = useState<FieldErrors>({});
  const fields = { name, email, phone };
  const fieldErrors = { ...accountErrors(fields), ...serverErrors };
  const showFieldError = (field: keyof typeof fields) => touched[field] && fieldErrors[field] ? <p role="alert" className="text-xs text-danger mt-1">{fieldErrors[field]}</p> : null;
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleCreate() {
    setTouched({ name: true, email: true, phone: true });
    if (Object.keys(accountErrors(fields)).length || saving) return;
    if (stagingOnboardingHold) { setError(stagingOnboardingHold); return; }
    setSaving(true);
    setError(null);

    // Get the current Admin session access token.
    // The Edge Function verifies this server-side to confirm the caller is
    // an active Admin before performing any privileged operation.
    try {
      const { data: sessionData } = await supabase.auth.getSession();
      const accessToken = sessionData?.session?.access_token;

      if (!accessToken) {
        setError("Your session has expired. Please sign in again.");
        setSaving(false);
        return;
      }

      const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string;
      const anonKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY as string;

      const res = await fetch(`${supabaseUrl}/functions/v1/create-teacher`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          // Admin's personal JWT — Edge Function uses this to verify admin identity
          "Authorization": `Bearer ${accessToken}`,
          // apikey is required by the Supabase API gateway (anon key, not secret)
          "apikey": anonKey,
        },
        body: JSON.stringify({
          name: name.trim(),
          email: email.trim().toLowerCase(),
          phone: phone.trim() ? normalizePhone(phone) : undefined,
        }),
      });

      const data = await res.json();

      if (!res.ok || data.success !== true) {
        if (data.field_errors) setServerErrors(data.field_errors);
        throw new Error(data.error ?? "Failed to create teacher account.");
      }

      // Success — close modal and trigger list refresh
      onCreated();
    } catch (err) {
      const message = userError(err);
      console.error("ULex Teachers: request event");
      setError(message);
      setSaving(false);
    }
  }

  const canSubmit = Object.keys(fieldErrors).filter(k => fieldErrors[k as keyof FieldErrors]).length === 0 && !saving;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={onClose} />
      <div className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm mx-4 space-y-4">
        <div className="flex items-center justify-between mb-1">
          <h3 className="font-700 text-gray-900">Create Teacher Account</h3>
          <button onClick={onClose} className="p-1.5 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors">
            <X size={16} />
          </button>
        </div>

        <div>
          <label className="block text-xs font-600 text-gray-500 mb-1.5">Full Name *</label>
          <input
            aria-label="Full Name"
            aria-invalid={!!fieldErrors.name}
            value={name}
            onChange={(e) => { setName(e.target.value); setTouched(t => ({ ...t, name: true })); setServerErrors(old => { const next = { ...old }; delete next.name; return next; }); }}
            placeholder="e.g. Dr. Sarah Johnson"
            className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
          />
          {showFieldError("name")}
        </div>

        <div>
          <label className="block text-xs font-600 text-gray-500 mb-1.5">Email *</label>
          <input
            type="email"
            aria-label="Email"
            aria-invalid={!!fieldErrors.email}
            value={email}
            onChange={(e) => { setEmail(e.target.value); setTouched(t => ({ ...t, email: true })); setServerErrors(old => { const next = { ...old }; delete next.email; return next; }); }}
            placeholder="teacher@university.ac.id"
            className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
          />
          {showFieldError("email")}
        </div>

        <div>
          <label className="block text-xs font-600 text-gray-500 mb-1.5">Phone <span className="font-400 text-gray-400">(optional)</span></label>
          <input
            aria-label="Phone"
            aria-invalid={!!fieldErrors.phone}
            value={phone}
            onChange={(e) => { setPhone(e.target.value); setTouched(t => ({ ...t, phone: true })); setServerErrors(old => { const next = { ...old }; delete next.phone; return next; }); }}
            placeholder="+62 812-3456-7890"
            className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
          />
          {showFieldError("phone")}
        </div>

        <p className="text-xs text-gray-400 bg-gray-50 rounded-xl px-3.5 py-3 leading-relaxed">
          An invitation email will be sent to the teacher so they can set their own password.
        </p>

        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-xl px-4 py-3">
            {error}
          </div>
        )}

        <div className="flex gap-3 pt-1">
          <button
            onClick={onClose}
            disabled={saving}
            className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={handleCreate}
            disabled={!canSubmit}
            className="flex-1 flex items-center justify-center gap-1.5 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors"
          >
            {saving
              ? <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" />
              : <><Plus size={14} /> Create & Invite</>
            }
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function Teachers() {
  const [selected, setSelected] = useState<TeacherProfile | null>(null);
  const closeTeacherButton = useRef<HTMLButtonElement>(null);
  const [loadingTaught, setLoadingTaught] = useState(false);
  useEffect(() => {
    if (!selected) return;
    const previous = document.activeElement as HTMLElement | null;
    closeTeacherButton.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") { event.preventDefault(); setSelected(null); }
    };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); previous?.focus(); };
  }, [selected?.id]);
  const [taught, setTaught] = useState<AdminClassRow[]>([]);
  const [classError, setClassError] = useState("");
  useEffect(() => {
    let active = true; setTaught([]); setClassError(""); setLoadingTaught(!!selected);
    if (selected) readAdminRows<AdminClassRow>("classes", "id,name,teacher_id,status", { teacher_id: selected.id }).then(rows => { if (active) setTaught(rows); }).catch(() => { if (active) setClassError("Could not load taught classes."); }).finally(() => { if (active) setLoadingTaught(false); });
    return () => { active = false; };
  }, [selected?.id]);
  const [teachers, setTeachers] = useState<TeacherProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const loadTeachers = useCallback(async () => {
    setLoading(true);
    setFetchError(null);

    const { data, error } = await supabase
      .from("profiles")
      .select("id, name, email, phone, status")
      .eq("role", "teacher")
      .order("name");

    setLoading(false);

    if (error) {
      console.error("ULex Teachers: request event");
      setFetchError("Failed to load teacher accounts. Please refresh.");
      return;
    }

    setTeachers(data ?? []);
  }, []);

  useEffect(() => { loadTeachers(); }, [loadTeachers]);

  function handleCreated() {
    setCreateModalOpen(false);
    setSuccessMessage("Teacher account created. An invitation email has been sent.");
    loadTeachers();
    setTimeout(() => setSuccessMessage(null), 4000);
  }

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      {/* Header */}
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-800 text-gray-900">Teachers</h1>
          <p className="text-gray-500 mt-1">Manage teacher accounts and class assignments.</p>
        </div>
        <button
          onClick={() => setCreateModalOpen(true)}
          className="flex items-center gap-2 bg-brand-600 text-white px-4 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors shadow-sm shadow-brand-200"
        >
          <Plus size={16} /> Add Teacher
        </button>
      </div>

      {/* Success banner */}
      {successMessage && (
        <div className="flex items-center gap-2 bg-success-bg border border-success/20 text-success text-sm rounded-xl px-4 py-3 mb-4">
          <Check size={15} /> {successMessage}
        </div>
      )}

      {/* Content */}
      {loading ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center">
          <div className="w-8 h-8 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-sm text-gray-400">Loading teachers…</p>
        </div>
      ) : fetchError ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center">
          <p className="font-600 text-danger">{fetchError}</p>
          <button
            onClick={loadTeachers}
            className="mt-4 flex items-center gap-1.5 text-sm text-brand-600 font-500 hover:text-brand-700 mx-auto"
          >
            <RefreshCw size={13} /> Retry
          </button>
        </div>
      ) : teachers.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-16 text-center">
          <BookUser size={40} className="text-gray-200 mx-auto mb-3" />
          <p className="font-600 text-gray-500">No teacher accounts yet</p>
          <p className="text-sm text-gray-400 mt-1 mb-5">
            Create a teacher account so they can be assigned to classes.
          </p>
          <button
            onClick={() => setCreateModalOpen(true)}
            className="inline-flex items-center gap-2 bg-brand-600 text-white px-4 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors"
          >
            <Plus size={15} /> Add First Teacher
          </button>
        </div>
      ) : (
        <>
          {/* Desktop table */}
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden hidden md:block">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50/60">
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Teacher</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Phone</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Status</th>
                  <th className="text-right px-5 py-3.5 font-600 text-gray-500">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {teachers.map((t) => (
                  <tr key={t.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-700 text-xs font-700 flex-shrink-0">
                          {t.name.split(" ").slice(-1)[0]?.[0] ?? "?"}
                        </div>
                        <div>
                          <button className="font-600 text-gray-900 hover:text-brand-600" onClick={() => setSelected(t)}>{t.name}</button>
                          <p className="text-xs text-gray-400 flex items-center gap-1 mt-0.5">
                            <Mail size={10} /> {t.email}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      {t.phone ? (
                        <span className="text-gray-600 flex items-center gap-1.5">
                          <Phone size={12} className="text-gray-400" /> {t.phone}
                        </span>
                      ) : (
                        <span className="text-xs text-gray-400">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <span className={`text-xs font-600 px-2.5 py-0.5 rounded-full ${
                        t.status === "Active"
                          ? "bg-success-bg text-success"
                          : "bg-gray-100 text-gray-500"
                      }`}>
                        {t.status}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <button aria-label={"Manage teacher " + t.name} onClick={() => setSelected(t)}
                        className="text-xs font-600 text-brand-600 border border-brand-200 rounded-lg px-3 py-1.5 hover:bg-brand-50">
                        Manage
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile cards */}
          <div className="md:hidden space-y-3">
            {teachers.map((t) => (
              <div key={t.id} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4"><button className="text-sm text-brand-600 mb-2" onClick={() => setSelected(t)}>Manage {t.name}</button>
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-700 text-sm font-700 flex-shrink-0">
                    {t.name.split(" ").slice(-1)[0]?.[0] ?? "?"}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-600 text-gray-900 text-sm truncate">{t.name}</p>
                      <span className={`text-xs font-600 px-2 py-0.5 rounded-full flex-shrink-0 ${
                        t.status === "Active"
                          ? "bg-success-bg text-success"
                          : "bg-gray-100 text-gray-500"
                      }`}>
                        {t.status}
                      </span>
                    </div>
                    <p className="text-xs text-gray-400 truncate mt-0.5">{t.email}</p>
                    {t.phone && (
                      <p className="text-xs text-gray-400 mt-0.5 flex items-center gap-1">
                        <Phone size={10} /> {t.phone}
                      </p>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {selected && <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-950/40 backdrop-blur-sm p-3 sm:p-6">
        <div role="dialog" aria-modal="true" aria-label="Teacher account"
          className="flex max-h-[92dvh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
          <div className="flex flex-shrink-0 items-center justify-between gap-4 border-b border-gray-100 px-5 py-4 sm:px-6">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600"><BookUser size={20} /></div>
              <div><h2 className="font-700 text-gray-900">Teacher Account</h2><p className="text-xs text-gray-500">Profile and account access</p></div>
            </div>
            <button ref={closeTeacherButton} type="button" aria-label="Close Teacher Account" title="Close"
              onClick={() => setSelected(null)}
              className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl text-gray-500 transition-colors hover:bg-gray-100 hover:text-gray-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
              <X size={20} /><span className="sr-only">Close Teacher Account</span>
            </button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 py-5 sm:px-6">
            <div className="mb-5 rounded-xl border border-brand-100 bg-brand-50/50 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="text-lg font-700 text-gray-900">{selected.name}</h3>
                  <p className="mt-1 break-all text-sm text-gray-500">{selected.email}</p>
                </div>
                <span className={"rounded-full px-2.5 py-1 text-xs font-600 " + (selected.status === "Active" ? "bg-success-bg text-success" : "bg-gray-100 text-gray-600")}>{selected.status}</span>
              </div>
              <div className="mt-4 border-t border-brand-100 pt-3">
                <h4 className="mb-2 text-xs font-600 uppercase tracking-wide text-gray-500">Taught Classes</h4>
                {loadingTaught ? <p className="text-sm text-gray-500">Loading classes…</p> :
                  classError ? <p role="alert" className="text-sm text-danger">{classError}</p> :
                  taught.length ? <div className="flex flex-wrap gap-2">{taught.map(cls => <span key={cls.id} className="rounded-lg border border-brand-100 bg-white px-2.5 py-1 text-xs font-500 text-brand-700">{cls.name}</span>)}</div> :
                  <p className="text-sm text-gray-500">No taught classes.</p>}
              </div>
            </div>
            <div className="mb-5 rounded-xl border border-gray-100 bg-gray-50 px-4 py-3 text-xs leading-relaxed text-gray-500">
              Deactivation preserves assigned Classes, materials and History. Reassign Classes separately if needed.
            </div>
            <div className="[&>section]:border-0 [&>section]:p-0 [&>section]:shadow-none">
              <AccountManagement key={selected.id} account={selected} role="teacher" onChanged={() => { setSelected(null); loadTeachers(); }} />
            </div>
          </div>
          <div className="flex flex-shrink-0 justify-end border-t border-gray-100 bg-gray-50 px-5 py-4 sm:px-6">
            <button type="button" onClick={() => setSelected(null)}
              className="rounded-xl bg-brand-600 px-6 py-2.5 text-sm font-600 text-white transition-colors hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2">
              Close
            </button>
          </div>
        </div>
      </div>}
      {createModalOpen && (
        <CreateTeacherModal
          onCreated={handleCreated}
          onClose={() => setCreateModalOpen(false)}
        />
      )}
    </div>
  );
}
