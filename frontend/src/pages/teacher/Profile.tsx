import { useState, useEffect } from "react";
import { Loader2 } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Component ─────────────────────────────────────────────────────────────────

export default function TeacherProfile() {
  const { user } = useApp();

  const name = user?.name ?? "Teacher";
  const initials = name.split(" ").slice(-2).map((w) => w[0]).join("").toUpperCase();

  const [stats, setStats] = useState({ students: 0, materials: 0, recommendations: 0, classes: 0 });
  const [loading, setLoading] = useState(true);
  const [classNames, setClassNames] = useState<string[]>([]);

  useEffect(() => {
    if (!user?.id) return;

    async function load() {
      setLoading(true);

      // 1. Teacher's classes
      const { data: classRows } = await supabase
        .from("classes")
        .select("id, name")
        .eq("teacher_id", user!.id);

      const classes = classRows ?? [];
      setClassNames(classes.map((c) => c.name));
      const classIds = classes.map((c) => c.id);

      let studentCount = 0;
      let materialCount = 0;

      if (classIds.length > 0) {
        // 2. Student count (unique)
        const { data: csRows } = await supabase
          .from("class_students")
          .select("student_id")
          .in("class_id", classIds);
        const uniqueStudents = new Set((csRows ?? []).map((r) => r.student_id));
        studentCount = uniqueStudents.size;

        // 3. Material count
        const { data: matRows } = await supabase
          .from("materials")
          .select("id")
          .in("class_id", classIds);
        materialCount = (matRows ?? []).length;
      }

      // 4. Level recommendations submitted by this teacher
      const { data: recRows } = await supabase
        .from("level_recommendations")
        .select("id")
        .eq("teacher_id", user!.id);

      setStats({
        students: studentCount,
        materials: materialCount,
        recommendations: (recRows ?? []).length,
        classes: classes.length,
      });

      setLoading(false);
    }

    load();
  }, [user?.id]);

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
      <h1 className="text-2xl font-800 text-gray-900">Profile</h1>

      {/* Avatar + role */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex items-center gap-5">
        <div className="w-16 h-16 rounded-2xl bg-emerald-500 flex items-center justify-center text-white text-xl font-800 flex-shrink-0">
          {initials}
        </div>
        <div>
          <p className="text-xl font-800 text-gray-900">{name}</p>
          <p className="text-sm text-gray-500">{user?.email ?? "—"}</p>
          <div className="flex items-center gap-2 mt-2 flex-wrap">
            <span className="inline-flex items-center bg-emerald-100 text-emerald-700 text-xs font-600 px-2.5 py-1 rounded-full">
              Teacher
            </span>
            {classNames.length > 0 && (
              <span className="text-xs text-gray-400">{classNames.join(", ")}</span>
            )}
          </div>
        </div>
      </div>

      {/* Stats */}
      {loading ? (
        <div className="flex items-center justify-center py-6">
          <Loader2 size={20} className="animate-spin text-brand-500" />
        </div>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Classes", val: stats.classes },
            { label: "Students", val: stats.students },
            { label: "Materials", val: stats.materials },
            { label: "Recommendations", val: stats.recommendations },
          ].map(({ label, val }) => (
            <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
              <p className="text-xl font-800 text-gray-900">{val}</p>
              <p className="text-xs text-gray-400 mt-0.5">{label}</p>
            </div>
          ))}
        </div>
      )}

      {/* Account Information (read-only) */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <h2 className="font-700 text-gray-900 mb-5">Account Information</h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Full name</label>
            <p className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50 text-gray-700">
              {name}
            </p>
          </div>
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Email</label>
            <p className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50 text-gray-700">
              {user?.email ?? "—"}
            </p>
          </div>
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Role</label>
            <p className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50 text-gray-700">
              Teacher
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
