import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, Mail, Hash, GraduationCap, Pencil, Check, X, School } from "lucide-react";
import { adminStudents, adminClasses, cefrLevels } from "../../data/mock";

const cefrBadge = (level: string) => {
  if (level.startsWith("A")) return "bg-warning-bg text-warning";
  if (level.startsWith("B")) return "bg-brand-50 text-brand-700";
  return "bg-success-bg text-success";
};

export default function AdminStudentDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const original = adminStudents.find((st) => st.id === id);

  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);
  const [form, setForm] = useState(original ? { ...original } : null);

  if (!original || !form) return <div className="p-8 text-center text-gray-500">Student not found.</div>;

  function handleSave() {
    setSaved(true);
    setEditing(false);
    setTimeout(() => setSaved(false), 2500);
  }

  const cls = adminClasses.find((c) => c.id === form.classId);

  return (
    <div className="p-6 lg:p-8 max-w-xl mx-auto space-y-5">
      <button onClick={() => navigate("/admin/students")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} /> Back to Students
      </button>

      {saved && (
        <div className="flex items-center gap-2 bg-success-bg border border-success/20 text-success text-sm rounded-xl px-4 py-3">
          <Check size={15} /> Changes saved successfully.
        </div>
      )}

      {/* Profile header */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-brand-100 flex items-center justify-center text-brand-700 text-lg font-700">
              {form.name.split(" ").map((w: string) => w[0]).join("")}
            </div>
            <div>
              <h1 className="text-xl font-800 text-gray-900">{form.name}</h1>
              <span className={`text-xs font-700 px-2.5 py-0.5 rounded-full ${cefrBadge(form.level)}`}>
                {form.level} · {cefrLevels.find((l) => l.id === form.level)?.label ?? ""}
              </span>
            </div>
          </div>
          {!editing && (
            <button
              onClick={() => setEditing(true)}
              className="flex items-center gap-1.5 text-sm font-500 text-gray-600 px-3.5 py-2 rounded-xl border border-gray-200 hover:border-brand-300 hover:text-brand-600 transition-colors"
            >
              <Pencil size={14} /> Edit
            </button>
          )}
        </div>

        {!editing ? (
          <div className="space-y-3">
            {[
              { icon: Hash, label: "NIM", val: form.nim },
              { icon: Mail, label: "Email", val: form.email },
              { icon: GraduationCap, label: "Level", val: `${form.level} — ${cefrLevels.find((l) => l.id === form.level)?.label ?? ""}` },
              { icon: School, label: "Class", val: form.class },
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
        ) : (
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-600 text-gray-500 mb-1.5">Full Name</label>
              <input
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
              />
            </div>
            <div>
              <label className="block text-xs font-600 text-gray-500 mb-1.5">Email</label>
              <input
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
              />
            </div>
            <div>
              <label className="block text-xs font-600 text-gray-500 mb-1.5">CEFR Level</label>
              <select
                value={form.level ?? ""}
                onChange={(e) => setForm({ ...form, level: e.target.value })}
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white transition-all"
              >
                {cefrLevels.map((l) => (
                  <option key={l.id} value={l.id}>{l.name} — {l.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-600 text-gray-500 mb-1.5">Class</label>
              <select
                value={form.classId ?? ""}
                onChange={(e) => {
                  const c = adminClasses.find((cl) => cl.id === e.target.value);
                  setForm({ ...form, classId: e.target.value, class: c?.name ?? "" });
                }}
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white transition-all"
              >
                {adminClasses.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-600 text-gray-500 mb-1.5">Status</label>
              <select
                value={form.status ?? ""}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white transition-all"
              >
                <option value="Active">Active</option>
                <option value="Inactive">Inactive</option>
              </select>
            </div>
            <div className="flex gap-3 pt-1">
              <button
                onClick={() => { setForm({ ...original }); setEditing(false); }}
                className="flex-1 flex items-center justify-center gap-1.5 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 transition-colors"
              >
                <X size={14} /> Cancel
              </button>
              <button
                onClick={handleSave}
                className="flex-1 flex items-center justify-center gap-1.5 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors"
              >
                <Check size={14} /> Save Changes
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Stats */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: "Level", val: form.level },
          { label: "Sessions", val: form.practices },
          { label: "Status", val: form.status },
        ].map(({ label, val }) => (
          <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
            <p className="text-sm font-800 text-gray-900">{val}</p>
            <p className="text-xs text-gray-400 mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {!editing && (
        <button className="w-full bg-danger-bg text-danger py-2.5 rounded-xl font-600 text-sm hover:bg-red-100 transition-colors border border-danger/20">
          Deactivate Student
        </button>
      )}
    </div>
  );
}
