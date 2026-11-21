import AccountManagement from "../../components/admin/AccountManagement";
import { useCallback } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowLeft, Mail, Hash, GraduationCap, School, Phone } from "lucide-react";
import { loadAdminStudents, loadAdminLevels, useAdminData, readAdminRows, type AdminClassRow, type EnrollmentRow } from "../../lib/admin-data";
import DataState from "../../components/admin/DataState";

export default function AdminStudentDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const load = useCallback(async () => {
    const [students, { levels }, classes, enrollments] = await Promise.all([loadAdminStudents(), loadAdminLevels(), readAdminRows<AdminClassRow>("classes", "id,name,teacher_id,status"), readAdminRows<EnrollmentRow>("class_students", "student_id,class_id", { student_id: id! })]);
    return { student: students.find(s => s.id === id), levels, classes, memberships: enrollments.map(e => e.class_id) };
  }, [id]);
  const { data, loading, error, reload } = useAdminData(load);
  if (loading || error) return <DataState loading={loading} error={error} retry={reload} />;
  if (!data?.student) return <div className="p-8 text-center text-gray-500">Student not found.</div>;
  const student = data.student;
  const levelLabel = data.levels.find(l => l.code === student.cefr_level)?.label;
  return (
    <div className="p-6 lg:p-8 max-w-xl mx-auto space-y-5">
      <button onClick={() => navigate("/admin/students")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"><ArrowLeft size={16} /> Back to Students</button>
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-brand-100 flex items-center justify-center text-brand-700 text-lg font-700">{student.name.split(" ").map(w => w[0]).join("")}</div>
            <div><h1 className="text-xl font-800 text-gray-900">{student.name}</h1><span className="text-xs font-700 px-2.5 py-0.5 rounded-full bg-brand-50 text-brand-700">{student.level}{levelLabel ? ` · ${levelLabel}` : ""}</span></div>
          </div>

        </div>
        <div className="space-y-3">
          {[
            { icon: Hash, label: "NIM", val: student.nim ?? "—" },
            { icon: Mail, label: "Email", val: student.email },
            { icon: Phone, label: "Phone", val: student.phone ?? "—" },
            { icon: GraduationCap, label: "Level", val: levelLabel ? `${student.level} — ${levelLabel}` : student.level },
            { icon: School, label: "Class", val: student.class },
          ].map(({ icon: Icon, label, val }) => <div key={label} className="flex items-center gap-3"><div className="w-8 h-8 rounded-xl bg-gray-100 flex items-center justify-center flex-shrink-0"><Icon size={15} className="text-gray-500" /></div><div><p className="text-xs text-gray-400">{label}</p><p className="text-sm font-500 text-gray-900">{val}</p></div></div>)}
        </div>
      </div>
      <div className="grid grid-cols-3 gap-3">
        {[{ label: "Level", val: student.level }, { label: "Completed Sessions", val: student.practices }, { label: "Status", val: student.status }].map(({ label, val }) => <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center"><p className="text-sm font-800 text-gray-900">{val}</p><p className="text-xs text-gray-400 mt-0.5">{label}</p></div>)}
      </div>
      <p className="text-sm text-gray-500">Average completed score: {student.average === null ? "—" : `${student.average}%`}</p>
      <AccountManagement key={student.id} account={student} role="student" studentDetail classes={data.classes} memberships={data.memberships} onChanged={reload} />
    </div>
  );
}
