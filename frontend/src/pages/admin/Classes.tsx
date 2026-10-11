import { useState, useEffect, useCallback } from "react";
import { Users, BookUser, Plus, ArrowLeft, ChevronRight, Check, X, School, Pencil, UserPlus } from "lucide-react";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface TeacherProfile {
  id: string;
  name: string;
  email: string;
}

interface ClassRow {
  id: string;
  name: string;
  description: string | null;
  teacher_id: string | null;
  capacity: number;
  status: string;
  enrolled: number; // count from class_students
}

// ── Helpers ───────────────────────────────────────────────────────────────────

async function fetchClasses(): Promise<{ data: ClassRow[]; error: string | null }> {
  const { data, error } = await supabase
    .from("classes")
    .select("id, name, description, teacher_id, capacity, status, class_students(count)")
    .order("name");

  if (error) return { data: [], error: "Failed to load classes. Please refresh." };

  const rows: ClassRow[] = (data ?? []).map((c) => ({
    id: c.id,
    name: c.name,
    description: c.description,
    teacher_id: c.teacher_id,
    capacity: c.capacity,
    status: c.status,
    enrolled: (c.class_students as { count: number }[])?.[0]?.count ?? 0,
  }));
  return { data: rows, error: null };
}

async function fetchTeachers(): Promise<TeacherProfile[]> {
  const { data, error } = await supabase
    .from("profiles")
    .select("id, name, email")
    .eq("role", "teacher")
    .order("name");

  if (error) {
    throw new Error("Failed to load teacher assignments. Please refresh.");
  }
  return data ?? [];
}

// ── ClassDetail ───────────────────────────────────────────────────────────────

interface ClassDetailProps {
  cls: ClassRow;
  teachers: TeacherProfile[];
  onBack: () => void;
  onRefresh: () => void;
}

function ClassDetail({ cls, teachers, onBack, onRefresh }: ClassDetailProps) {
  const [editingName, setEditingName] = useState(false);
  const [nameForm, setNameForm] = useState({ name: cls.name, description: cls.description ?? "" });
  const [savingName, setSavingName] = useState(false);
  const [nameError, setNameError] = useState<string | null>(null);

  const [teacherModalOpen, setTeacherModalOpen] = useState(false);
  const [selectedTeacherId, setSelectedTeacherId] = useState(cls.teacher_id ?? "");
  const [savingTeacher, setSavingTeacher] = useState(false);
  const [teacherError, setTeacherError] = useState<string | null>(null);

  const teacher = teachers.find((t) => t.id === cls.teacher_id);
  const spotsUsed = cls.enrolled;
  const pct = cls.capacity > 0 ? (spotsUsed / cls.capacity) * 100 : 0;

  async function saveNameEdit() {
    if (!nameForm.name.trim()) return;
    setSavingName(true);
    setNameError(null);
    const { data: updated, error } = await supabase
      .from("classes")
      .update({ name: nameForm.name.trim(), description: nameForm.description.trim() || null })
      .eq("id", cls.id).select("id").maybeSingle();
    setSavingName(false);
    if (error || !updated) {
      console.error("ULex Classes: request event");
      setNameError("Failed to save. Please try again.");
      return;
    }
    setEditingName(false);
    onRefresh();
  }

  async function saveTeacher() {
    if (!teachers.some(t => t.id === selectedTeacherId) || savingTeacher) return;
    setSavingTeacher(true);
    setTeacherError(null);
    const { data: updated, error } = await supabase
      .from("classes")
      .update({ teacher_id: selectedTeacherId })
      .eq("id", cls.id).select("id").maybeSingle();
    setSavingTeacher(false);
    if (error || !updated) {
      console.error("ULex Classes: request event");
      setTeacherError("Failed to assign teacher. Please try again.");
      return;
    }
    setTeacherModalOpen(false);
    onRefresh();
  }

  return (
    <div className="space-y-5">
      {/* Back + header */}
      <div className="flex items-center gap-3">
        <button onClick={onBack} className="p-2 rounded-xl text-gray-400 hover:text-gray-700 hover:bg-white border border-transparent hover:border-gray-200 transition-all">
          <ArrowLeft size={18} />
        </button>
        {!editingName ? (
          <div className="flex items-center gap-3 flex-1">
            <div>
              <h1 className="text-2xl font-800 text-gray-900">{cls.name}</h1>
              <p className="text-gray-500 text-sm">{cls.description ?? ""}</p>
            </div>
            <button onClick={() => { setNameForm({ name: cls.name, description: cls.description ?? "" }); setEditingName(true); }} className="p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors">
              <Pencil size={14} />
            </button>
          </div>
        ) : (
          <div className="flex-1 bg-white border border-gray-200 rounded-2xl p-4 space-y-3">
            <input
              value={nameForm.name}
              onChange={(e) => setNameForm({ ...nameForm, name: e.target.value })}
              placeholder="Class name"
              className="w-full px-3.5 py-2 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
            <input
              value={nameForm.description}
              onChange={(e) => setNameForm({ ...nameForm, description: e.target.value })}
              placeholder="Description"
              className="w-full px-3.5 py-2 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
            {nameError && <p className="text-xs text-danger">{nameError}</p>}
            <div className="flex gap-2">
              <button onClick={() => setEditingName(false)} disabled={savingName} className="flex-1 bg-gray-100 text-gray-700 py-2 rounded-xl text-sm font-500 hover:bg-gray-200 disabled:opacity-50 transition-colors">Cancel</button>
              <button onClick={saveNameEdit} disabled={savingName || !nameForm.name.trim()} className="flex-1 flex items-center justify-center gap-1.5 bg-brand-600 text-white py-2 rounded-xl text-sm font-600 hover:bg-brand-700 disabled:opacity-40 transition-colors">
                {savingName ? <div className="w-3 h-3 border-2 border-white border-t-transparent rounded-full animate-spin" /> : <Check size={13} />} Save
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-3 gap-3">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
          <p className="text-2xl font-800 text-gray-900">{spotsUsed}</p>
          <p className="text-xs text-gray-400 mt-0.5">Students</p>
        </div>
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
          <p className="text-2xl font-800 text-gray-900">{cls.capacity - spotsUsed}</p>
          <p className="text-xs text-gray-400 mt-0.5">Spots left</p>
        </div>
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
          <span className={`text-xs font-700 px-2.5 py-1 rounded-full ${cls.status === "Active" ? "bg-success-bg text-success" : "bg-gray-100 text-gray-500"}`}>
            {cls.status}
          </span>
          <p className="text-xs text-gray-400 mt-1.5">Status</p>
        </div>
      </div>

      {/* Teacher card */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <BookUser size={15} className="text-gray-400" />
            <h2 className="font-700 text-gray-900">Teacher</h2>
          </div>
          <button
            onClick={() => { setSelectedTeacherId(cls.teacher_id ?? ""); setTeacherError(null); setTeacherModalOpen(true); }}
            className="flex items-center gap-1.5 text-xs font-500 text-gray-600 px-3 py-1.5 rounded-lg border border-gray-200 hover:border-brand-300 hover:text-brand-600 transition-colors"
          >
            <Pencil size={11} /> {teacher ? "Change" : "Assign"}
          </button>
        </div>
        {teacher ? (
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-700 text-sm font-700 flex-shrink-0">
              {teacher.name.split(" ").slice(-1)[0][0]}
            </div>
            <div>
              <p className="font-600 text-gray-900 text-sm">{teacher.name}</p>
              <p className="text-xs text-gray-400">{teacher.email}</p>
            </div>
          </div>
        ) : (
          <p className="text-sm text-gray-400">No teacher assigned yet.</p>
        )}
      </div>

      {/* Enrollment bar */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <div className="flex items-center justify-between mb-2">
          <h2 className="font-700 text-gray-900">Enrollment</h2>
          <span className="text-sm text-gray-500">{spotsUsed} / {cls.capacity}</span>
        </div>
        <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${pct >= 90 ? "bg-danger" : pct >= 70 ? "bg-warning" : "bg-brand-500"}`}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      {/* Students list — read-only count; mutations deferred to enrollment step */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100">
          <div className="flex items-center gap-2">
            <Users size={15} className="text-gray-400" />
            <h2 className="font-700 text-gray-900">Students</h2>
          </div>
          <button
            disabled
            title="Student enrollment is managed through the registration approval flow."
            className="flex items-center gap-1.5 text-xs font-600 text-white bg-brand-300 px-3 py-1.5 rounded-lg cursor-not-allowed opacity-60"
          >
            <UserPlus size={12} /> Add Student
          </button>
        </div>
        <div className="px-5 py-8 text-center text-gray-400 text-sm">
          {spotsUsed === 0
            ? "No students enrolled yet."
            : `${spotsUsed} student${spotsUsed === 1 ? "" : "s"} enrolled. Student details are visible in the registration approval flow.`}
        </div>
      </div>

      {/* Assign teacher modal */}
      {teacherModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => setTeacherModalOpen(false)} />
          <div className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm mx-4">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-700 text-gray-900">Assign Teacher</h3>
              <button onClick={() => setTeacherModalOpen(false)} className="p-1.5 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100">
                <X size={16} />
              </button>
            </div>
            <div className="space-y-2 mb-5 max-h-72 overflow-y-auto">
              {teachers.length === 0 ? (
                <p className="text-sm text-gray-400 text-center py-6">No teacher profiles found.<br />Create teacher accounts first.</p>
              ) : (
                teachers.map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setSelectedTeacherId(t.id)}
                    className={`w-full flex items-center gap-3 p-3 rounded-xl border-2 text-left transition-all ${selectedTeacherId === t.id ? "border-brand-600 bg-brand-50" : "border-gray-200 hover:border-brand-300"}`}
                  >
                    <div className="w-8 h-8 rounded-full bg-emerald-100 flex items-center justify-center text-emerald-700 text-xs font-700 flex-shrink-0">
                      {t.name.split(" ").slice(-1)[0][0]}
                    </div>
                    <div className="flex-1">
                      <p className={`text-sm font-600 ${selectedTeacherId === t.id ? "text-brand-700" : "text-gray-900"}`}>{t.name}</p>
                      <p className="text-xs text-gray-400">{t.email}</p>
                    </div>
                    {selectedTeacherId === t.id && <Check size={15} className="text-brand-600 flex-shrink-0" />}
                  </button>
                ))
              )}
            </div>
            {teacherError && <p className="text-xs text-danger mb-3">{teacherError}</p>}
            <div className="flex gap-3">
              <button onClick={() => setTeacherModalOpen(false)} className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 transition-colors">Cancel</button>
              <button
                onClick={saveTeacher}
                disabled={savingTeacher || !selectedTeacherId || teachers.length === 0}
                className="flex-1 flex items-center justify-center gap-1.5 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors"
              >
                {savingTeacher ? <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> : <><Check size={14} /> Assign</>}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── AddClassModal ─────────────────────────────────────────────────────────────

interface AddClassModalProps {
  teachers: TeacherProfile[];
  onSaved: () => void;
  onClose: () => void;
}

function AddClassModal({ teachers, onSaved, onClose }: AddClassModalProps) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [capacity, setCapacity] = useState("20");
  const [teacherId, setTeacherId] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleCreate() {
    const cap = Number(capacity);
    if (!name.trim() || !Number.isInteger(cap) || cap <= 0 || !teachers.some(t => t.id === teacherId) || saving) return;
    setSaving(true);
    setError(null);

    const { error: insertError } = await supabase.from("classes").insert({
      name: name.trim(),
      description: description.trim() || null,
      teacher_id: teacherId,
      capacity: cap,
      status: "Active",
    });

    setSaving(false);
    if (insertError) {
      console.error("ULex Classes: request event");
      setError("Failed to create class. Please try again.");
      return;
    }
    onSaved();
  }

  const canSubmit = name.trim().length > 0 && Number.isInteger(Number(capacity)) && Number(capacity) > 0 && !!teacherId && !saving;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={onClose} />
      <div className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm mx-4 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-700 text-gray-900">Create New Class</h3>
          <button onClick={onClose} className="p-1.5 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100">
            <X size={16} />
          </button>
        </div>
        <div>
          <label className="block text-xs font-600 text-gray-500 mb-1.5">Class Name *</label>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Class C" className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
        </div>
        <div>
          <label className="block text-xs font-600 text-gray-500 mb-1.5">Description</label>
          <input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="e.g. Evening session — Business English" className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
        </div>
        <div>
          <label className="block text-xs font-600 text-gray-500 mb-1.5">Capacity</label>
          <input type="number" value={capacity} onChange={(e) => setCapacity(e.target.value)} min={1} max={50} className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
        </div>
        <div>
          <label className="block text-xs font-600 text-gray-500 mb-1.5">Teacher *</label>
          {teachers.length === 0 ? (
            <p className="text-xs text-gray-400 py-2">No teacher profiles available yet.</p>
          ) : (
            <select
              value={teacherId}
              onChange={(e) => setTeacherId(e.target.value)}
              className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 bg-white transition-all"
            >
              <option value="">— Select a teacher —</option>
              {teachers.map((t) => (
                <option key={t.id} value={t.id}>{t.name}</option>
              ))}
            </select>
          )}
        </div>
        {error && <p className="text-xs text-danger">{error}</p>}
        <div className="flex gap-3 pt-1">
          <button onClick={onClose} disabled={saving} className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors">Cancel</button>
          <button onClick={handleCreate} disabled={!canSubmit} className="flex-1 flex items-center justify-center gap-1.5 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors">
            {saving ? <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> : <><Plus size={14} /> Create Class</>}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function Classes() {
  const [classes, setClasses] = useState<ClassRow[]>([]);
  const [teachers, setTeachers] = useState<TeacherProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [addModalOpen, setAddModalOpen] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [clsResult, teacherResult] = await Promise.all([fetchClasses(), fetchTeachers()]);
      if (clsResult.error) throw new Error(clsResult.error);
      setClasses(clsResult.data);
      setTeachers(teacherResult);
    } catch {
      setError("Could not load classes and teacher assignments. Please refresh.");
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { loadAll(); }, [loadAll]);

  const selected = classes.find((c) => c.id === selectedId);

  if (selected && !loading && !error) {
    return (
      <div className="p-6 lg:p-8 max-w-3xl mx-auto">
        <ClassDetail
          cls={selected}
          teachers={teachers}
          onBack={() => setSelectedId(null)}
          onRefresh={loadAll}
        />
      </div>
    );
  }

  return (
    <div className="p-6 lg:p-8 max-w-3xl mx-auto">
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-800 text-gray-900">Classes</h1>
          <p className="text-gray-500 mt-1">Manage class assignments and enrollment.</p>
        </div>
        <button
          onClick={() => setAddModalOpen(true)}
          className="flex items-center gap-2 bg-brand-600 text-white px-4 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors shadow-sm shadow-brand-200"
        >
          <Plus size={16} /> Add Class
        </button>
      </div>

      {loading ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center">
          <div className="w-8 h-8 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-sm text-gray-400">Loading classes…</p>
        </div>
      ) : error ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center">
          <p className="font-600 text-danger">{error}</p>
          <button onClick={loadAll} className="mt-4 text-sm text-brand-600 font-500 hover:text-brand-700">Refresh</button>
        </div>
      ) : classes.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-16 text-center">
          <School size={40} className="text-gray-200 mx-auto mb-3" />
          <p className="font-600 text-gray-500">No classes yet</p>
          <p className="text-sm text-gray-400 mt-1">Create the first class to get started.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {classes.map((cls) => {
            const teacher = teachers.find((t) => t.id === cls.teacher_id);
            const pct = cls.capacity > 0 ? (cls.enrolled / cls.capacity) * 100 : 0;

            return (
              <button
                key={cls.id}
                onClick={() => setSelectedId(cls.id)}
                className="bg-white border border-gray-100 rounded-2xl p-5 text-left hover:border-brand-200 hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 group shadow-sm"
              >
                <div className="flex items-start justify-between mb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-xl bg-brand-50 flex items-center justify-center flex-shrink-0 group-hover:bg-brand-100 transition-colors">
                      <School size={17} className="text-brand-600" />
                    </div>
                    <div>
                      <p className="font-700 text-gray-900">{cls.name}</p>
                      <p className="text-xs text-gray-400 mt-0.5">{cls.description ?? ""}</p>
                    </div>
                  </div>
                  <ChevronRight size={16} className="text-gray-300 group-hover:text-brand-500 transition-colors flex-shrink-0 mt-0.5" />
                </div>

                <div className="grid grid-cols-2 gap-2 mb-4">
                  <div className="bg-gray-50 rounded-xl p-3">
                    <div className="flex items-center gap-1.5 mb-1">
                      <BookUser size={12} className="text-gray-400" />
                      <span className="text-[10px] font-600 text-gray-400 uppercase tracking-wide">Teacher</span>
                    </div>
                    <p className="text-xs font-600 text-gray-900 truncate">
                      {teacher ? teacher.name.split(" ").slice(-1)[0] : "—"}
                    </p>
                  </div>
                  <div className="bg-gray-50 rounded-xl p-3">
                    <div className="flex items-center gap-1.5 mb-1">
                      <Users size={12} className="text-gray-400" />
                      <span className="text-[10px] font-600 text-gray-400 uppercase tracking-wide">Students</span>
                    </div>
                    <p className="text-xs font-600 text-gray-900">{cls.enrolled} / {cls.capacity}</p>
                  </div>
                </div>

                <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full ${pct >= 90 ? "bg-danger" : pct >= 70 ? "bg-warning" : "bg-brand-400"}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <div className="flex items-center justify-between mt-2">
                  <span className="text-[10px] text-gray-400">{cls.capacity - cls.enrolled} spots left</span>
                  <span className={`text-[10px] font-600 px-2 py-0.5 rounded-full ${cls.status === "Active" ? "bg-success-bg text-success" : "bg-gray-100 text-gray-500"}`}>
                    {cls.status}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      )}

      {addModalOpen && (
        <AddClassModal
          teachers={teachers}
          onSaved={() => { setAddModalOpen(false); loadAll(); }}
          onClose={() => setAddModalOpen(false)}
        />
      )}
    </div>
  );
}
