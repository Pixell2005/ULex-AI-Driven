import { loadClassMembers, type ClassStudent } from "../../lib/admin-class-members";
import { changeStudentEnrollment } from "../../lib/backend";
import { manageClass, type ClassAction } from "../../lib/learning-lifecycle";
import { useState, useEffect, useCallback, useRef } from "react";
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
  onMemberCount: (classId: string, count: number) => void;
  onLifecycleSaved: (action: ClassAction) => void;
}

const classActionCopy = {
  archive: { label: "Archive Class", description: "Students keep their practice history. This class will stop accepting new enrollments and practice." },
  restore: { label: "Restore Class", description: "This class will be available for enrollment and practice again." },
  delete: { label: "Delete Empty Class", description: "This permanently deletes the class if it has no students, chapters, materials, or registration records." },
};

function ClassDetail({ cls, teachers, onBack, onRefresh, onMemberCount, onLifecycleSaved }: ClassDetailProps) {
  const [editingName, setEditingName] = useState(false);
  const [nameForm, setNameForm] = useState({ name: cls.name, description: cls.description ?? "" });
  const [savingName, setSavingName] = useState(false);
  const [nameError, setNameError] = useState<string | null>(null);

  const [teacherModalOpen, setTeacherModalOpen] = useState(false);
  const [selectedTeacherId, setSelectedTeacherId] = useState(cls.teacher_id ?? "");
  const [savingTeacher, setSavingTeacher] = useState(false);
  const [teacherError, setTeacherError] = useState<string | null>(null);

  const [members, setMembers] = useState<ClassStudent[]>([]);
  const [available, setAvailable] = useState<ClassStudent[]>([]);
  const [loadingMembers, setLoadingMembers] = useState(true);
  const [memberError, setMemberError] = useState("");
  const [addStudentOpen, setAddStudentOpen] = useState(false);
  const [selectedStudent, setSelectedStudent] = useState("");
  const [studentSearch, setStudentSearch] = useState("");
  const [savingStudent, setSavingStudent] = useState(false);
  const [studentError, setStudentError] = useState("");
  const [removeStudent, setRemoveStudent] = useState<ClassStudent | null>(null);
  const [removingStudent, setRemovingStudent] = useState(false);
  const [removeError, setRemoveError] = useState("");
  const [enrollmentNotice, setEnrollmentNotice] = useState("");
  const [classAction, setClassAction] = useState<ClassAction | null>(null);
  const [savingClassAction, setSavingClassAction] = useState(false);
  const [classActionError, setClassActionError] = useState("");
  const memberVersion = useRef(0);
  const mutationPending = useRef(false);

  const reloadMembers = useCallback(async () => {
    const version = ++memberVersion.current;
    setLoadingMembers(true); setMemberError("");
    try {
      const data = await loadClassMembers(cls.id);
      if (version !== memberVersion.current) return false;
      setMembers(data.enrolled); setAvailable(data.available);
      onMemberCount(cls.id, data.enrolled.length);
      return true;
    } catch {
      if (version === memberVersion.current) {
        setMemberError("Could not load enrolled Students. Please retry.");
        setMembers([]); setAvailable([]);
      }
      return false;
    } finally { if (version === memberVersion.current) setLoadingMembers(false); }
  }, [cls.id, onMemberCount]);

  useEffect(() => {
    void reloadMembers();
    return () => { ++memberVersion.current; };
  }, [reloadMembers]);

  async function addStudent() {
    if (mutationPending.current || cls.status !== "Active" || loadingMembers || memberError || cls.enrolled >= cls.capacity ||
        !available.some(s => s.id === selectedStudent)) return;
    mutationPending.current = true; setSavingStudent(true); setStudentError("");
    const version = memberVersion.current;
    try {
      await changeStudentEnrollment(selectedStudent, cls.id);
      if (version !== memberVersion.current) return;
      setAddStudentOpen(false); setSelectedStudent("");
      const loaded = await reloadMembers();
      setEnrollmentNotice(loaded ? "Student added to this class." : "Enrollment saved, but the list could not be refreshed. Retry loading.");
    } catch {
      if (version !== memberVersion.current) return;
      setStudentError("Enrollment was not confirmed. The class may be full or the Student may already be enrolled. Refresh before retrying.");
      await reloadMembers();
      setSelectedStudent("");
    } finally { mutationPending.current = false; setSavingStudent(false); }
  }

  async function confirmRemoval() {
    if (!removeStudent || mutationPending.current || loadingMembers || memberError) return;
    const studentId = removeStudent.id;
    const version = memberVersion.current;
    mutationPending.current = true; setRemovingStudent(true); setRemoveError("");
    setEnrollmentNotice("");
    try {
      await changeStudentEnrollment(studentId, cls.id, true);
      if (version !== memberVersion.current) return;
      setRemoveStudent(null);
      const loaded = await reloadMembers();
      setEnrollmentNotice(loaded ? "Student removed from this class. Account and History are preserved." :
        "Enrollment removed, but the list could not be refreshed. Retry loading.");
    } catch {
      if (version !== memberVersion.current) return;
      setRemoveError("Removal was not confirmed. Refresh the member list before trying again.");
      await reloadMembers();
    } finally { mutationPending.current = false; setRemovingStudent(false); }
  }

  const teacher = teachers.find((t) => t.id === cls.teacher_id);
  const spotsUsed = !loadingMembers && !memberError ? members.length : cls.enrolled;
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

  function confirmClassAction(action: ClassAction) {
    setClassActionError("");
    setClassAction(action);
  }

  async function saveClassAction() {
    if (!classAction || mutationPending.current) return;
    mutationPending.current = true;
    setSavingClassAction(true);
    setClassActionError("");
    try {
      await manageClass(cls.id, classAction);
      onLifecycleSaved(classAction);
    } catch (error) {
      setClassActionError(error instanceof Error ? error.message : "Could not update class.");
    } finally {
      mutationPending.current = false;
      setSavingClassAction(false);
    }
  }

  return (
    <div className="space-y-5">
      {/* Back + header */}
      <div className="flex items-center gap-3">
        <button aria-label="Back to classes" onClick={onBack} className="p-2 rounded-xl text-gray-400 hover:text-gray-700 hover:bg-white border border-transparent hover:border-gray-200 transition-all">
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

      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
        <div className="flex flex-wrap gap-3 items-center justify-between px-5 py-4 border-b border-gray-100">
          <div className="flex items-center gap-2">
            <Users size={15} className="text-gray-400" /><h2 className="font-700 text-gray-900">Students</h2>
          </div>
          <button disabled={loadingMembers || !!memberError || removingStudent || spotsUsed >= cls.capacity || cls.status !== "Active"}
            onClick={() => { setStudentError(""); setSelectedStudent(""); setStudentSearch(""); setAddStudentOpen(true); }}
            className="flex items-center gap-1.5 text-xs font-600 text-white bg-brand-600 px-3 py-1.5 rounded-lg hover:bg-brand-700 disabled:opacity-40 disabled:cursor-not-allowed">
            <UserPlus size={12} /> Add Student
          </button>
        </div>
        {enrollmentNotice && <p role="status" className="px-5 pt-4 text-sm text-brand-700">{enrollmentNotice}</p>}
        {loadingMembers ? <p className="px-5 py-8 text-sm text-gray-500">Loading Students…</p> :
          memberError ? <div role="alert" className="px-5 py-6 text-sm text-danger">{memberError}
            <button onClick={() => void reloadMembers()} className="ml-3 underline">Retry</button>
          </div> : members.length === 0 ? <p className="px-5 py-8 text-center text-gray-400 text-sm">No students enrolled yet.</p> :
          <ul className="divide-y divide-gray-100">
            {members.map(student => <li key={student.id} className="px-5 py-4 flex flex-wrap gap-3 items-center justify-between">
              <div className="min-w-0"><p className="font-600 text-sm text-gray-900">{student.name}</p>
                <p className="text-xs text-gray-500 break-all">{student.email}</p></div>
              <div className="flex flex-wrap items-center gap-3">
                <span className={"text-xs rounded-full px-2.5 py-1 " + (student.status === "Active" ? "bg-success-bg text-success" : "bg-gray-100 text-gray-600")}>{student.status}</span>
                <button disabled={savingStudent || removingStudent} aria-label={"Remove " + student.name + " from class"}
                  onClick={() => { setRemoveError(""); setRemoveStudent(student); }}
                  className="text-xs text-red-600 border border-red-100 rounded-lg px-3 py-1.5 hover:bg-red-50 disabled:opacity-40">
                  Remove from Class
                </button>
              </div>
            </li>)}
          </ul>}
        {!loadingMembers && !memberError && spotsUsed >= cls.capacity && <p className="px-5 pb-4 text-sm text-gray-500">Class is full.</p>}
      </div>

      <div className="flex flex-wrap justify-end gap-3">
        <button onClick={() => confirmClassAction(cls.status === "Archived" ? "restore" : "archive")}
          className="px-4 py-2 text-sm border border-gray-200 rounded-xl bg-white text-brand-700">
          {cls.status === "Archived" ? "Restore Class" : "Archive Class"}
        </button>
        {!loadingMembers && !memberError && spotsUsed === 0 && (
          <button onClick={() => confirmClassAction("delete")}
            className="px-4 py-2 text-sm border border-red-100 rounded-xl bg-white text-red-600">
            Delete Empty Class
          </button>
        )}
      </div>

      {classAction && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/30 backdrop-blur-sm" onClick={() => !savingClassAction && setClassAction(null)} />
          <div role="dialog" aria-modal="true" aria-labelledby="class-action-title" className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-md">
            <h3 id="class-action-title" className="font-700 mb-3">{classActionCopy[classAction].label}?</h3>
            <p className="mb-2 text-sm font-600">{cls.name}</p>
            <p className="mb-4 text-sm text-gray-600">{classActionCopy[classAction].description}</p>
            {classActionError && <p role="alert" className="text-sm text-danger mb-4">{classActionError}</p>}
            <div className="flex justify-end gap-3">
              <button disabled={savingClassAction} onClick={() => setClassAction(null)} className="px-4 py-2 text-sm bg-gray-100 rounded-xl">Cancel</button>
              <button disabled={savingClassAction} onClick={saveClassAction}
                className={`px-4 py-2 text-sm text-white rounded-xl disabled:opacity-40 ${classAction === "delete" ? "bg-red-500" : "bg-brand-600"}`}>
                {savingClassAction ? "Saving…" : classActionCopy[classAction].label}
              </button>
            </div>
          </div>
        </div>
      )}

      {removeStudent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => !removingStudent && setRemoveStudent(null)} />
          <div role="dialog" aria-modal="true" aria-labelledby="remove-student-title" className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-md">
            <h3 id="remove-student-title" className="font-700 mb-3">Remove Student from Class?</h3>
            <p className="text-sm text-gray-600 mb-3">Remove {removeStudent.name} from {cls.name}?</p>
            <p className="text-sm text-gray-500 mb-4">The Student will lose access to this Class and its materials. Their account, other Class memberships and History will remain.</p>
            {removeError && <p role="alert" className="text-sm text-danger mb-4">{removeError}</p>}
            {memberError && <p role="alert" className="text-sm text-danger mb-4">{memberError}</p>}
            <div className="flex justify-end gap-3">
              <button disabled={removingStudent} onClick={() => setRemoveStudent(null)} className="px-4 py-2 text-sm bg-gray-100 rounded-xl">Cancel</button>
              <button disabled={removingStudent || loadingMembers || !!memberError}
                onClick={confirmRemoval} className="px-4 py-2 text-sm bg-red-500 text-white rounded-xl disabled:opacity-40">
                {removingStudent ? "Removing…" : "Confirm Removal"}
              </button>
            </div>
          </div>
        </div>
      )}

      {addStudentOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => !savingStudent && setAddStudentOpen(false)} />
          <div role="dialog" aria-modal="true" aria-labelledby="add-student-title" className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <h3 id="add-student-title" className="font-700 text-gray-900 mb-2">Add existing Student</h3>
            <p className="text-sm text-gray-500 mb-4">Choose an active ULex Student account for {cls.name}.</p>
            <input aria-label="Search Students" placeholder="Search name or email" value={studentSearch} disabled={savingStudent}
              onChange={e => setStudentSearch(e.target.value)} className="w-full border border-gray-200 rounded-xl px-3 py-2 mb-3 text-sm" />
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {available.filter(s => (s.name + " " + s.email).toLowerCase().includes(studentSearch.toLowerCase())).map(student =>
                <button key={student.id} disabled={savingStudent} onClick={() => setSelectedStudent(student.id)}
                  aria-pressed={selectedStudent === student.id}
                  className={"w-full text-left border-2 rounded-xl p-3 " + (selectedStudent === student.id ? "border-brand-600 bg-brand-50" : "border-gray-200")}>
                  <p className="text-sm font-600">{student.name}</p><p className="text-xs text-gray-500 break-all">{student.email}</p>
                </button>)}
              {!available.some(s => (s.name + " " + s.email).toLowerCase().includes(studentSearch.toLowerCase())) &&
                <p className="py-5 text-center text-sm text-gray-500">No eligible Students found. Enrolled and inactive accounts are excluded.</p>}
            </div>
            {studentError && <p role="alert" className="text-sm text-danger mt-3">{studentError}</p>}
            {memberError && <p role="alert" className="text-sm text-danger mt-3">{memberError}</p>}
            <div className="flex justify-end gap-3 mt-5">
              <button disabled={savingStudent} onClick={() => setAddStudentOpen(false)} className="px-4 py-2 rounded-xl bg-gray-100 text-sm">Cancel</button>
              <button disabled={savingStudent || loadingMembers || !!memberError || !selectedStudent || spotsUsed >= cls.capacity}
                onClick={addStudent} className="px-4 py-2 rounded-xl bg-brand-600 text-white text-sm disabled:opacity-40">
                {savingStudent ? "Adding…" : "Add to Class"}
              </button>
            </div>
          </div>
        </div>
      )}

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
  const [showArchived, setShowArchived] = useState(false);
  const [lifecycleNotice, setLifecycleNotice] = useState("");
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

  const updateMemberCount = useCallback((classId: string, count: number) => {
    setClasses(rows => rows.map(row => row.id === classId ? { ...row, enrolled: count } : row));
  }, []);

  const selected = classes.find((c) => c.id === selectedId);
  const visibleClasses = classes.filter((c) => (c.status === "Archived") === showArchived);

  if (selected && !loading && !error) {
    return (
      <div className="p-6 lg:p-8 max-w-3xl mx-auto">
        <ClassDetail key={selected.id}
          cls={selected}
          teachers={teachers}
          onBack={() => setSelectedId(null)}
          onRefresh={loadAll}
          onMemberCount={updateMemberCount}
          onLifecycleSaved={(action) => {
            setSelectedId(null);
            if (action !== "delete") setShowArchived(action === "archive");
            setLifecycleNotice(action === "archive" ? "Class archived." : action === "restore" ? "Class restored." : "Empty class deleted.");
            void loadAll();
          }}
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

      <div className="mb-4 flex gap-2" aria-label="Filter classes">
        {[false, true].map((archived) => (
          <button key={String(archived)} aria-pressed={showArchived === archived}
            onClick={() => setShowArchived(archived)}
            className={`px-4 py-2 text-sm rounded-xl ${showArchived === archived ? "bg-brand-600 text-white" : "bg-white border border-gray-200"}`}>
            {archived ? "Archived Classes" : "Active Classes"}
          </button>
        ))}
      </div>
      {lifecycleNotice && <p role="status" className="mb-4 text-sm text-brand-700">{lifecycleNotice}</p>}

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
      ) : visibleClasses.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-16 text-center">
          <School size={40} className="text-gray-200 mx-auto mb-3" />
          <p className="font-600 text-gray-500">{showArchived ? "No archived classes" : "No active classes"}</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {visibleClasses.map((cls) => {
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
