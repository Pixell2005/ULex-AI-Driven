import { averageScore, hasScore } from "../../lib/scores";
import { useNavigate } from "react-router";
import { ChevronRight, Search, School, ChevronDown, Check, Loader2 } from "lucide-react";
import { useState, useRef, useEffect, useCallback } from "react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbClass {
  id: string;
  name: string;
  description: string | null;
}

interface DbStudent {
  id: string;
  name: string;
  email: string;
  classId: string;
  className: string;
  level: string | null;
  status: string;
  avgScore: number | null;
  sessionCount: number;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const scoreColor = (s: number) =>
  s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";

const statusBadge: Record<string, string> = {
  Active: "bg-success-bg text-success",
  "Needs Attention": "bg-danger-bg text-danger",
};

const avg = averageScore;

// ── Main page ─────────────────────────────────────────────────────────────────

export default function TeacherStudents() {
  const { user } = useApp();
  const navigate = useNavigate();

  const [classes, setClasses] = useState<DbClass[]>([]);
  const [students, setStudents] = useState<DbStudent[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState<string>("all");
  const [classDropdownOpen, setClassDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close class dropdown on outside click
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setClassDropdownOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  // ── Fetch from Supabase ──────────────────────────────────────────────────────
  const loadData = useCallback(async () => {
    if (!user?.id) return;
    setLoading(true);

    // 1. Fetch classes assigned to this teacher
    const { data: classRows, error: classError } = await supabase
      .from("classes")
      .select("id, name, description")
      .eq("teacher_id", user.id)
      .order("name");

    if (classError) {
      console.error("TeacherStudents: failed to load classes:", classError);
      setLoading(false);
      return;
    }

    const dbClasses: DbClass[] = classRows ?? [];
    setClasses(dbClasses);

    if (dbClasses.length === 0) {
      setStudents([]);
      setLoading(false);
      return;
    }

    const classIds = dbClasses.map((c) => c.id);

    // 2. Fetch students enrolled in those classes through class_students → profiles
    const { data: csRows, error: csError } = await supabase
      .from("class_students")
      .select("class_id, student_id, student:profiles!student_id(id, name, email, cefr_level, status)")
      .in("class_id", classIds);

    if (csError) {
      console.error("TeacherStudents: failed to load students:", csError);
      setLoading(false);
      return;
    }

    // Build a lookup: classId → className
    const classNameById: Record<string, string> = {};
    dbClasses.forEach((c) => { classNameById[c.id] = c.name; });

    // Properly type the join result
    type CsRow = { class_id: string; student_id: string; student: { id: string; name: string; email: string; cefr_level: string | null; status: string } };
    const enrollments = (csRows ?? []) as unknown as CsRow[];

    // 3. Fetch practice_sessions for all enrolled student IDs
    const allStudentIds = [...new Set(enrollments.map((e) => e.student_id))];
    let sessionsByStudent: Record<string, { score: number }[]> = {};

    if (allStudentIds.length > 0) {
      const { data: sessData } = await supabase
        .from("practice_sessions")
        .select("student_id, score")
        .in("student_id", allStudentIds)
        .not("score", "is", null);

      for (const s of (sessData ?? []).filter(hasScore) as { student_id: string; score: number }[]) {
        if (!sessionsByStudent[s.student_id]) sessionsByStudent[s.student_id] = [];
        sessionsByStudent[s.student_id].push({ score: s.score });
      }
    }

    // 4. Build student rows with real stats
    const dbStudents: DbStudent[] = enrollments.map((row) => {
      const p = row.student;
      const sessions = sessionsByStudent[row.student_id] ?? [];
      return {
        id: p.id,
        name: p.name,
        email: p.email,
        classId: row.class_id,
        className: classNameById[row.class_id] ?? "",
        level: p.cefr_level,
        status: p.status,
        avgScore: avg(sessions.map((s) => s.score)),
        sessionCount: sessions.length,
      };
    });

    setStudents(dbStudents);
    setLoading(false);
  }, [user?.id]);

  useEffect(() => { loadData(); }, [loadData]);

  // ── Filter logic ─────────────────────────────────────────────────────────────

  const classOptions = [
    {
      id: "all",
      name: "All Classes",
      description: `${students.length} students total`,
    },
    ...classes.map((c) => ({
      id: c.id,
      name: c.name,
      description: `${students.filter((s) => s.classId === c.id).length} students${c.description ? ` · ${c.description}` : ""}`,
    })),
  ];
  const activeClass = classOptions.find((c) => c.id === classFilter) ?? classOptions[0];

  const filtered = students.filter((s) => {
    const matchSearch =
      s.name.toLowerCase().includes(search.toLowerCase()) ||
      s.email.toLowerCase().includes(search.toLowerCase());
    const matchClass = classFilter === "all" || s.classId === classFilter;
    return matchSearch && matchClass;
  });

  // ── Render ───────────────────────────────────────────────────────────────────

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-800 text-gray-900">Students</h1>
        <p className="text-gray-500 mt-1">Monitor student performance and activity across all classes.</p>
      </div>

      {/* Filters row */}
      <div className="flex flex-col sm:flex-row gap-3 mb-5">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search students..."
            className="w-full pl-10 pr-4 py-2.5 bg-white border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
          />
        </div>

        {/* Class filter dropdown */}
        <div ref={dropdownRef} className="relative flex-shrink-0">
          <button
            onClick={() => setClassDropdownOpen((o) => !o)}
            className={`flex items-center gap-2.5 bg-white border rounded-xl px-3.5 py-2.5 shadow-sm transition-all hover:border-brand-300 hover:shadow-md text-sm ${
              classDropdownOpen ? "border-brand-400 ring-2 ring-brand-100" : "border-gray-200"
            }`}
          >
            <div
              className={`w-5 h-5 rounded-md flex items-center justify-center flex-shrink-0 ${
                classFilter === "all" ? "bg-gray-100" : "bg-brand-600"
              }`}
            >
              <School size={11} className={classFilter === "all" ? "text-gray-400" : "text-white"} />
            </div>
            <span className="font-600 text-gray-900 whitespace-nowrap">{activeClass.name}</span>
            <ChevronDown
              size={14}
              className={`text-gray-400 transition-transform duration-200 ${classDropdownOpen ? "rotate-180" : ""}`}
            />
          </button>

          {classDropdownOpen && (
            <div className="absolute top-full right-0 mt-2 bg-white border border-gray-100 rounded-2xl shadow-xl z-30 py-1.5 min-w-[240px]">
              <p className="text-[10px] font-600 text-gray-400 uppercase tracking-wider px-4 pt-1 pb-2">
                Filter by class
              </p>
              {classOptions.map((cls) => (
                <button
                  key={cls.id}
                  onClick={() => { setClassFilter(cls.id); setClassDropdownOpen(false); }}
                  className={`w-full flex items-center gap-3 px-4 py-2.5 hover:bg-gray-50 transition-colors text-left ${
                    cls.id === classFilter ? "bg-brand-50" : ""
                  }`}
                >
                  <div
                    className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 ${
                      cls.id === classFilter ? "bg-brand-600" : "bg-gray-100"
                    }`}
                  >
                    <School size={13} className={cls.id === classFilter ? "text-white" : "text-gray-400"} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className={`text-sm font-700 ${cls.id === classFilter ? "text-brand-700" : "text-gray-900"}`}>
                      {cls.name}
                    </p>
                    <p className="text-xs text-gray-400 truncate">{cls.description}</p>
                  </div>
                  {cls.id === classFilter && <Check size={14} className="text-brand-600 flex-shrink-0" />}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Loading skeleton */}
      {loading && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <Loader2 size={24} className="animate-spin text-brand-500 mx-auto mb-3" />
          <p className="text-sm text-gray-400">Loading students…</p>
        </div>
      )}

      {/* Desktop table */}
      {!loading && (
        <div className="hidden md:block bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-100 bg-gray-50/60">
                <th className="text-left px-5 py-3.5 font-600 text-gray-500">Student</th>
                <th className="text-left px-5 py-3.5 font-600 text-gray-500">Class</th>
                <th className="text-left px-5 py-3.5 font-600 text-gray-500">Level</th>
                <th className="text-right px-5 py-3.5 font-600 text-gray-500">Avg Score</th>
                <th className="text-right px-5 py-3.5 font-600 text-gray-500">Sessions</th>
                <th className="text-left px-5 py-3.5 font-600 text-gray-500">Status</th>
                <th className="px-5 py-3.5" />
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {filtered.map((s) => (
                <tr
                  key={`${s.id}-${s.classId}`}
                  onClick={() => navigate(`/teacher/students/${s.id}`)}
                  className="hover:bg-gray-50 cursor-pointer transition-colors group"
                >
                  <td className="px-5 py-4">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-700 flex-shrink-0">
                        {s.name.split(" ").map((w) => w[0]).join("")}
                      </div>
                      <div>
                        <p className="font-600 text-gray-900">{s.name}</p>
                        <p className="text-xs text-gray-400">{s.email}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-5 py-4">
                    <span className="inline-flex px-2.5 py-1 rounded-lg bg-gray-100 text-gray-600 text-xs font-600">
                      {s.className}
                    </span>
                  </td>
                  <td className="px-5 py-4 text-gray-600">{s.level ?? "—"}</td>
                  <td className={`px-5 py-4 text-right font-700 ${s.avgScore != null ? scoreColor(s.avgScore) : "text-gray-400"}`}>
                    {s.avgScore != null ? `${s.avgScore}%` : "—"}
                  </td>
                  <td className="px-5 py-4 text-right text-gray-600">
                    {s.sessionCount > 0 ? s.sessionCount : "—"}
                  </td>
                  <td className="px-5 py-4">
                    <span
                      className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-600 ${
                        statusBadge[s.status] ?? "bg-gray-100 text-gray-500"
                      }`}
                    >
                      {s.status}
                    </span>
                  </td>
                  <td className="px-3 py-4">
                    <ChevronRight size={16} className="text-gray-300 group-hover:text-gray-500 transition-colors" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {filtered.length === 0 && (
            <div className="px-5 py-12 text-center text-gray-400 text-sm">
              {classes.length === 0 ? "No classes assigned yet." : "No students found."}
            </div>
          )}
        </div>
      )}

      {/* Mobile cards */}
      {!loading && (
        <div className="md:hidden space-y-3">
          {filtered.map((s) => (
            <button
              key={`${s.id}-${s.classId}`}
              onClick={() => navigate(`/teacher/students/${s.id}`)}
              className="w-full bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-left flex items-center gap-3"
            >
              <div className="w-10 h-10 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-sm font-700 flex-shrink-0">
                {s.name.split(" ").map((w) => w[0]).join("")}
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-600 text-gray-900">{s.name}</p>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className="text-xs text-gray-400">
                    {s.level ?? "—"} · {s.sessionCount > 0 ? `${s.sessionCount} sessions` : "No sessions"}
                  </span>
                  <span className="text-xs bg-gray-100 text-gray-500 px-1.5 py-0.5 rounded font-500">
                    {s.className}
                  </span>
                </div>
              </div>
              <div className="flex items-center gap-2 flex-shrink-0">
                <span className={`font-700 text-sm ${s.avgScore != null ? scoreColor(s.avgScore) : "text-gray-400"}`}>
                  {s.avgScore != null ? `${s.avgScore}%` : "—"}
                </span>
                <ChevronRight size={14} className="text-gray-300" />
              </div>
            </button>
          ))}
          {filtered.length === 0 && !loading && (
            <div className="py-12 text-center text-gray-400 text-sm">
              {classes.length === 0 ? "No classes assigned yet." : "No students found."}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
