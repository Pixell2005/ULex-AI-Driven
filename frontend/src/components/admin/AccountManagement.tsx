import { nameError, phoneError, nimError, normalizePhone } from "../../lib/account-validation";
import { userError } from "../../lib/errors";
import { useEffect, useId, useRef, useState } from "react";
import type { ReactNode } from "react";
import { GraduationCap, School, Pencil, Mail, ShieldCheck, X } from "lucide-react";
import { editAdminAccount, setInitialLevel, setAdminAccountStatus, resetAdminAccountPassword, changeStudentEnrollment } from "../../lib/backend";
import type { AccountRole } from "../../lib/backend";

interface Props {
  account: { id: string; name: string; email: string; phone: string | null; nim?: string | null; status: string; cefr_level?: string | null };
  role: AccountRole;
  classes?: { id: string; name: string; status: string }[];
  memberships?: string[];
  onChanged: () => void;
  studentDetail?: boolean;
}
const button = "px-3.5 py-2 rounded-xl border border-gray-200 text-sm font-600 hover:bg-gray-50 disabled:opacity-50";
const input = "w-full px-3 py-2 border border-gray-200 rounded-xl text-sm";
function AccountDialog({ title, children, busy, onClose }: { title: string; children: ReactNode; busy: boolean; onClose: () => void }) {
  const titleId = useId();
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    panel.current?.querySelector<HTMLElement>("select, input, button:not([disabled])")?.focus();
    return () => { if (previous?.isConnected) previous.focus(); };
  }, []);
  return <div className="fixed inset-0 z-50 bg-black/30 backdrop-blur-sm flex items-center justify-center p-4" onKeyDown={e => {
    if (e.key === "Escape" && !busy) { e.stopPropagation(); onClose(); }
    if (e.key === "Tab") {
      const elements = [...(panel.current?.querySelectorAll<HTMLElement>("button:not([disabled]), input:not([disabled]), select:not([disabled])") ?? [])];
      const first = elements[0], last = elements[elements.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last?.focus(); }
      if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus(); }
    }
  }}>
    <div ref={panel} role="dialog" aria-modal="true" aria-labelledby={titleId} className="w-full max-w-md max-h-[90dvh] overflow-y-auto bg-white rounded-2xl shadow-xl p-5 sm:p-6 space-y-5">
      <div className="flex items-center justify-between gap-3"><h2 id={titleId} className="font-700 text-gray-900">{title}</h2><button type="button" aria-label={`Close ${title}`} disabled={busy} onClick={onClose} className="p-1.5 rounded-lg text-gray-400 hover:bg-gray-100 disabled:opacity-50"><X size={18} /></button></div>
      {children}
    </div>
  </div>;
}

export default function AccountManagement({ account, role, classes = [], memberships = [], onChanged, studentDetail = false }: Props) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(account.name);
  const [phone, setPhone] = useState(account.phone ?? "");
  const [nim, setNim] = useState(account.nim ?? "");
  const [level, setLevel] = useState("");
  const [settingLevel, setSettingLevel] = useState(false);
  const [classId, setClassId] = useState("");
  const [managingClasses, setManagingClasses] = useState(false);
  const [confirmation, setConfirmation] = useState<{ label: string; action: () => Promise<unknown>; message: string; reload: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const profileErrors = { name: nameError(name), phone: phoneError(phone), nim: role === "student" ? nimError(nim) : undefined };
  const profileInvalid = Object.values(profileErrors).some(Boolean);
  const profileFieldError = (field: keyof typeof profileErrors) => profileErrors[field] ? <span role="alert" className="block text-xs text-danger mt-1">{profileErrors[field]}</span> : null;
  const saveProfile = () => { if (profileInvalid) return; run(() => editAdminAccount(role, account.id, { name: name.trim(), ...(role === "student" ? { nim: nim.trim() } : {}), phone: phone.trim() ? normalizePhone(phone) : null }), "Profile saved."); };
  const pending = useRef(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  async function run(action: () => Promise<unknown>, message: string, reload = true) {
    if (pending.current) return;
    pending.current = true; setBusy(true); setError(""); setSuccess("");
    try {
      await action(); setSuccess(message); setConfirmation(null); setEditing(false); setSettingLevel(false);
      if (reload) onChanged();
    } catch (err) { setError(userError(err)); }
    finally { pending.current = false; setBusy(false); }
  }
  if (studentDetail && role === "student") {
    const card = "bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-4";
    const action = `${button} flex items-center justify-center gap-2 w-full sm:w-auto`;
    const primary = "px-4 py-2.5 rounded-xl text-sm font-600 bg-brand-600 text-white hover:bg-brand-700 disabled:opacity-50 w-full sm:w-auto";
    const feedback = <>{error && <p role="alert" className="text-sm text-danger">{error}</p>}{success && <p role="status" className="text-sm text-success">{success}</p>}</>;
    const confirmationContent = confirmation && <div className="space-y-4">
      <p className="text-sm text-gray-600 leading-relaxed">{confirmation.label}</p>
      <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2">
        <button type="button" className={button} disabled={busy} onClick={() => setConfirmation(null)}>Cancel</button>
        <button type="button" className={primary} disabled={busy} onClick={() => run(confirmation.action, confirmation.message, confirmation.reload)}>{busy ? "Saving…" : "Confirm"}</button>
      </div>
    </div>;
    return <div className="space-y-4">
      {!editing && !settingLevel && !managingClasses && !confirmation && feedback}
      <section className={card}>
        <h2 className="font-700 text-gray-900 flex items-center gap-2"><GraduationCap size={18} className="text-brand-600" />Academic</h2>
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div><p className="text-xs text-gray-500">CEFR Level</p><p className="text-sm font-700 text-gray-900 mt-1">{account.cefr_level ?? "Not assigned"}</p></div>
          {account.cefr_level == null && <button className={action} disabled={busy} onClick={() => { setError(""); setLevel(""); setSettingLevel(true); }}>Set Initial Level</button>}
        </div>
        <div className="border-t border-gray-100 pt-4 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
          <div className="min-w-0"><h3 className="text-xs text-gray-500 flex items-center gap-1.5"><School size={14} />Class Membership</h3>
            {memberships.length ? <ul className="mt-2 space-y-1 text-sm text-gray-900 break-words">{memberships.map(id => <li key={id}>{classes.find(c => c.id === id)?.name ?? "Assigned class"}</li>)}</ul> : <p className="text-sm text-gray-500 mt-2">No class assigned.</p>}
          </div>
          <button className={`${action} shrink-0`} disabled={busy} onClick={() => { setError(""); setClassId(""); setManagingClasses(true); }}>Manage Classes</button>
        </div>
      </section>
      <section className={card}>
        <h2 className="font-700 text-gray-900">Account Management</h2>
        <div className="flex flex-col sm:flex-row gap-2">
          <button className={action} disabled={busy} onClick={() => { setError(""); setName(account.name); setPhone(account.phone ?? ""); setNim(account.nim ?? ""); setEditing(true); }}><Pencil size={15} />Edit Profile</button>
          <button className={action} disabled={busy} onClick={() => { setError(""); setConfirmation({ label: `Request a password reset for ${account.name}?`, action: () => resetAdminAccountPassword(role, account.id), message: "Password reset requested. If eligible, the account holder will receive recovery instructions.", reload: false }); }}><Mail size={15} />Send Password Reset</button>
        </div>
        <p className="text-xs text-gray-500">Email is read-only to keep the sign-in identity consistent.</p>
      </section>
      <section className={card}>
        <h2 className="font-700 text-gray-900 flex items-center gap-2"><ShieldCheck size={17} className="text-gray-400" />Account Status</h2>
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div><span className={`inline-block text-xs font-700 px-2.5 py-1 rounded-full ${account.status === "Active" ? "bg-success-bg text-success" : "bg-warning-bg text-warning"}`}>{account.status}</span>
            <p className="text-sm text-gray-500 mt-2">{account.status === "Active" ? "Student can currently access ULex." : "Student access is currently restricted."}</p>
          </div>
          <button disabled={busy} className={`${action} shrink-0 ${account.status === "Active" ? "bg-danger-bg text-danger border-danger/20 hover:bg-red-100" : "bg-brand-600 text-white hover:bg-brand-700"}`} onClick={() => { setError(""); setConfirmation({ label: `${account.status === "Active" ? "Deactivate" : "Activate"} ${account.name}?`, action: () => setAdminAccountStatus(role, account.id, account.status === "Active" ? "Needs Attention" : "Active"), message: "Account status updated.", reload: true }); }}>{account.status === "Active" ? "Deactivate Student" : "Activate Student"}</button>
        </div>
      </section>
      {settingLevel && account.cefr_level == null && <AccountDialog title="Set Initial CEFR Level" busy={busy} onClose={() => setSettingLevel(false)}>
        <p className="text-sm text-gray-600">Choose the Student's initial English level.</p>
        <label className="block text-xs font-600 text-gray-500">CEFR Level<select aria-label="Initial CEFR" disabled={busy} value={level} onChange={e => setLevel(e.target.value)} className={`${input} mt-2`}><option value="">Choose a level</option>{["A1", "A2", "B1", "B2", "C1", "C2"].map(l => <option key={l}>{l}</option>)}</select></label>
        <p className="text-xs text-gray-500 leading-relaxed">This initial level can only be assigned once. Future level changes are managed through Recommendations.</p>
        {feedback}
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2"><button className={button} disabled={busy} onClick={() => setSettingLevel(false)}>Cancel</button><button className={primary} disabled={busy || !level} onClick={() => run(() => setInitialLevel(account.id, level), "Initial level assigned.")}>{busy ? "Saving…" : "Confirm Level"}</button></div>
      </AccountDialog>}
      {editing && <AccountDialog title="Edit Student Profile" busy={busy} onClose={() => setEditing(false)}>
        <form className="space-y-4" onSubmit={e => { e.preventDefault(); saveProfile(); }}>
          <label className="block text-xs text-gray-500">Name<input aria-label="Name" disabled={busy} required maxLength={120} value={name} onChange={e => setName(e.target.value)} className={`${input} mt-1.5`} />{profileFieldError("name")}</label>
          <label className="block text-xs text-gray-500">NIM<input aria-label="NIM" disabled={busy} required maxLength={50} value={nim} onChange={e => setNim(e.target.value)} className={`${input} mt-1.5`} />{profileFieldError("nim")}</label>
          <label className="block text-xs text-gray-500">Phone<input aria-label="Phone" disabled={busy} maxLength={40} value={phone} onChange={e => setPhone(e.target.value)} className={`${input} mt-1.5`} />{profileFieldError("phone")}</label>
          <p className="text-xs text-gray-500 break-words">Email: {account.email}</p>{feedback}
          <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2"><button type="button" className={button} disabled={busy} onClick={() => setEditing(false)}>Cancel</button><button className={primary} disabled={busy || profileInvalid}>{busy ? "Saving…" : "Save Profile"}</button></div>
        </form>
      </AccountDialog>}
      {managingClasses && <AccountDialog title="Manage Classes" busy={busy} onClose={() => { setManagingClasses(false); setConfirmation(null); }}>
        <div className="space-y-3"><h3 className="text-sm font-700 text-gray-900">Current Classes</h3>
          {!memberships.length && <p className="text-sm text-gray-500">No class assigned.</p>}
          {memberships.map(id => <div key={id} className="flex items-center justify-between gap-3 text-sm"><span className="min-w-0 break-words">{classes.find(c => c.id === id)?.name ?? "Assigned class"}</span><button className="text-danger text-xs font-600 px-3 py-2 rounded-lg hover:bg-danger-bg shrink-0 disabled:opacity-50" disabled={busy || !!confirmation} onClick={() => setConfirmation({ label: "Remove this enrollment? The Student will lose access to this class's materials; history is preserved.", action: () => changeStudentEnrollment(account.id, id, true), message: "Enrollment removed.", reload: true })}>Remove</button></div>)}
        </div>
        <div className="border-t border-gray-100 pt-4 space-y-3"><h3 className="text-sm font-700 text-gray-900">Add to Class</h3>
          <select aria-label="Assign class" disabled={busy || !!confirmation} className={input} value={classId} onChange={e => setClassId(e.target.value)}><option value="">Choose an Active class</option>{classes.filter(c => c.status === "Active" && !memberships.includes(c.id)).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
          <button className={primary} disabled={busy || !classId || !!confirmation} onClick={() => setConfirmation({ label: "Add this class membership? Existing memberships remain. Class capacity is checked when saving.", action: () => changeStudentEnrollment(account.id, classId), message: "Enrollment added.", reload: true })}>Add Class</button>
        </div>{feedback}
        {confirmationContent && <div className="bg-gray-50 rounded-xl p-4">{confirmationContent}</div>}
        <button className={`${button} w-full`} disabled={busy} onClick={() => { setManagingClasses(false); setConfirmation(null); }}>Close</button>
      </AccountDialog>}
      {confirmation && !managingClasses && <AccountDialog title="Confirm Account Action" busy={busy} onClose={() => setConfirmation(null)}>{feedback}{confirmationContent}</AccountDialog>}
    </div>;
  }
  return <section className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 space-y-4">
    <h2 className="font-700 text-gray-900">Manage {role === "student" ? "Student" : "Teacher"} Account</h2>
    <p className="text-xs text-gray-500">Email is read-only to keep the sign-in identity consistent. Deactivation preserves learning records.</p>
    {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    {success && <p role="status" className="text-sm text-success">{success}</p>}
    <div className="flex flex-wrap gap-2">
      <button className={button} disabled={busy} onClick={() => { setEditing(!editing); setName(account.name); setPhone(account.phone ?? ""); setNim(account.nim ?? ""); }}>Edit Profile</button>
      {role === "student" && account.cefr_level == null && <button className={button} disabled={busy} onClick={() => setSettingLevel(!settingLevel)}>Set Initial Level</button>}
      <button className={button} disabled={busy} onClick={() => setConfirmation({ label: `${account.status === "Active" ? "Deactivate" : "Activate"} ${account.name}?`,
        action: () => setAdminAccountStatus(role, account.id, account.status === "Active" ? "Needs Attention" : "Active"), message: "Account status updated.", reload: true })}>
        {account.status === "Active" ? "Deactivate" : "Activate"} {role === "student" ? "Student" : "Teacher"}
      </button>
      <button className={button} disabled={busy} onClick={() => setConfirmation({ label: `Request a password reset for ${account.name}?`, action: () => resetAdminAccountPassword(role, account.id), message: "Password reset requested. If eligible, the account holder will receive recovery instructions.", reload: false })}>Send Password Reset</button>
    </div>
    {editing && <form className="space-y-3" onSubmit={e => { e.preventDefault(); saveProfile(); }}>
      <label className="block text-xs text-gray-500">Name<input aria-label="Name" required maxLength={120} value={name} onChange={e => setName(e.target.value)} className={input} />{profileFieldError("name")}</label>
      {role === "student" && <label className="block text-xs text-gray-500">NIM<input aria-label="NIM" required maxLength={50} value={nim} onChange={e => setNim(e.target.value)} className={input} />{profileFieldError("nim")}</label>}
      <label className="block text-xs text-gray-500">Phone<input aria-label="Phone" maxLength={40} value={phone} onChange={e => setPhone(e.target.value)} className={input} />{profileFieldError("phone")}</label>
      <p className="text-sm text-gray-500">Email: {account.email}</p>
      <button className={button} disabled={busy || profileInvalid}>Save Profile</button>
      <button type="button" className={`${button} ml-2`} disabled={busy} onClick={() => setEditing(false)}>Cancel Edit</button>
    </form>}
    {settingLevel && role === "student" && account.cefr_level == null && <div className="space-y-2">
      <label className="text-sm">Initial CEFR<select aria-label="Initial CEFR" disabled={busy} value={level} onChange={e => setLevel(e.target.value)} className={`${input} mt-1`}><option value="">Choose a level</option>{["A1", "A2", "B1", "B2", "C1", "C2"].map(l => <option key={l}>{l}</option>)}</select></label>
      <p className="text-xs text-gray-500">After assignment, level changes go through Recommendation review.</p>
      <button className={button} disabled={busy || !level} onClick={() => setConfirmation({ label: `Assign ${level} as the initial level for ${account.name}?`, action: () => setInitialLevel(account.id, level), message: "Initial level assigned.", reload: true })}>Confirm Initial Level</button>
    </div>}
    {role === "student" && <div className="space-y-2 border-t border-gray-100 pt-4">
      <h3 className="text-sm font-700">Class Membership</h3>
      {memberships.length === 0 && <p className="text-sm text-gray-500">No class assigned.</p>}
      {memberships.map(id => <div key={id} className="flex justify-between items-center text-sm"><span>{classes.find(c => c.id === id)?.name ?? "Assigned class"}</span><button disabled={busy} className={button} onClick={() => setConfirmation({ label: "Remove this enrollment? The Student will lose access to this class's materials; history is preserved.", action: () => changeStudentEnrollment(account.id, id, true), message: "Enrollment removed.", reload: true })}>Remove Enrollment</button></div>)}
      <select aria-label="Assign class" className={input} value={classId} onChange={e => setClassId(e.target.value)}><option value="">Choose an Active class</option>{classes.filter(c => c.status === "Active" && !memberships.includes(c.id)).map(c => <option value={c.id} key={c.id}>{c.name}</option>)}</select>
      <button className={button} disabled={busy || !classId} onClick={() => setConfirmation({ label: "Add this class membership? Existing memberships remain. Class capacity is checked when saving.", action: () => changeStudentEnrollment(account.id, classId), message: "Enrollment added.", reload: true })}>Assign Class</button>
    </div>}
    {confirmation && <div role="dialog" aria-label="Confirm account action" className="bg-gray-50 rounded-xl p-4 space-y-3">
      <p className="text-sm text-gray-700">{confirmation.label}</p>
      <button className={button} disabled={busy} onClick={() => run(confirmation.action, confirmation.message, confirmation.reload)}>{busy ? "Saving…" : "Confirm"}</button>
      <button className={`${button} ml-2`} disabled={busy} onClick={() => setConfirmation(null)}>Cancel</button>
    </div>}
  </section>;
}
