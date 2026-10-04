import { useNavigate } from "react-router";
import { useApp } from "../../context/AppContext";
import { teacherStudents, teacherClasses } from "../../data/mock";
import { Users, FileText, BarChart2, AlertCircle, ChevronRight, School } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";

const skillBarColors = ["#3B82F6", "#8368CA", "#10B981", "#9A8710"];

const scoreColor = (s: number) => s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";

function ClassPerformanceCard({ cls }: { cls: typeof teacherClasses[number] }) {
  const navigate = useNavigate();
  const students = teacherStudents.filter((s) => s.classId === cls.id);
  const needingAttention = students.filter((s) => s.status === "Needs Attention");

  const chartData = [
    { skill: "Listen.", avg: cls.performance.listening },
    { skill: "Speak.", avg: cls.performance.speaking },
    { skill: "Read.", avg: cls.performance.reading },
    { skill: "Write.", avg: cls.performance.writing },
  ];

  return (
    <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
      {/* Card header */}
      <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-brand-50 flex items-center justify-center">
            <School size={15} className="text-brand-600" />
          </div>
          <div>
            <p className="font-700 text-gray-900">{cls.name}</p>
            <p className="text-xs text-gray-400">{cls.description}</p>
          </div>
        </div>
        <div className="flex items-center gap-3 text-right">
          <div>
            <p className={`text-lg font-800 ${scoreColor(cls.avgScore)}`}>{cls.avgScore}%</p>
            <p className="text-xs text-gray-400">avg score</p>
          </div>
        </div>
      </div>

      <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* Mini stats */}
        <div className="space-y-3">
          <div className="flex items-center bg-gray-50 rounded-xl overflow-hidden divide-x divide-gray-200">
            {[
              { val: students.length, label: "Students", danger: false },
              { val: cls.materialCount, label: "Materials", danger: false },
              { val: needingAttention.length, label: "At Risk", danger: needingAttention.length > 0 },
            ].map(({ val, label, danger }) => (
              <div key={label} className={`flex-1 py-3 text-center ${danger && needingAttention.length > 0 ? "bg-danger-bg" : ""}`}>
                <p className={`text-base font-800 ${danger && needingAttention.length > 0 ? "text-danger" : "text-gray-900"}`}>{val}</p>
                <p className={`text-[10px] whitespace-nowrap mt-0.5 ${danger && needingAttention.length > 0 ? "text-danger/70" : "text-gray-400"}`}>{label}</p>
              </div>
            ))}
          </div>

          {/* Skill breakdown bars */}
          <div className="space-y-2">
            {chartData.map(({ skill, avg }, i) => (
              <div key={skill} className="flex items-center gap-2">
                <span className="text-xs text-gray-500 w-16 flex-shrink-0">{skill}</span>
                <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: `${avg}%`, backgroundColor: skillBarColors[i] }} />
                </div>
                <span className="text-xs font-700 text-gray-700 w-8 text-right">{avg}%</span>
              </div>
            ))}
          </div>
        </div>

        {/* Bar chart */}
        <div>
          <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-2">Avg. Score by Skill</p>
          <ResponsiveContainer width="100%" height={150}>
            <BarChart data={chartData} margin={{ top: 4, right: 4, left: -30, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#EDE8F6" vertical={false} />
              <XAxis dataKey="skill" tick={{ fontSize: 10, fill: "#9CA3AF" }} axisLine={false} tickLine={false} interval={0} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{ borderRadius: "10px", border: "1px solid #E2D9F0", fontSize: "12px" }}
                formatter={(v) => [`${v}%`, "Avg score"]}
                labelFormatter={(label) => {
                  const map: Record<string, string> = { "Listen.": "Listening", "Speak.": "Speaking", "Read.": "Reading", "Write.": "Writing" };
                  return map[label] ?? label;
                }}
              />
              <Bar dataKey="avg" radius={[5, 5, 0, 0]}>
                {chartData.map((_, i) => (
                  <Cell key={i} fill={skillBarColors[i]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Needs attention students */}
      {needingAttention.length > 0 && (
        <div className="px-5 pb-4">
          <div className="flex items-center gap-1.5 mb-2">
            <AlertCircle size={12} className="text-danger" />
            <p className="text-xs font-600 text-danger">Students needing attention</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {needingAttention.map((s) => (
              <button
                key={s.id}
                onClick={() => navigate(`/teacher/students/${s.id}`)}
                className="flex items-center gap-1.5 text-xs bg-danger-bg text-danger px-2.5 py-1.5 rounded-lg border border-danger/15 hover:border-danger/40 transition-colors"
              >
                {s.name.split(" ")[0]}
                <ChevronRight size={10} />
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function TeacherDashboard() {
  const { user } = useApp();
  const navigate = useNavigate();
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const name = user?.name?.split(" ")[0] ?? "there";

  const totalStudents = teacherStudents.length;
  const totalMaterials = teacherClasses.reduce((sum, c) => sum + c.materialCount, 0);
  const overallAvg = Math.round(
    teacherStudents.reduce((sum, s) => sum + s.avgScore, 0) / teacherStudents.length
  );
  const totalNeedAttention = teacherStudents.filter((s) => s.status === "Needs Attention").length;

  // Recent activity: latest practice from each student, sorted by date, take top 6
  const recentActivity = teacherStudents
    .flatMap((s) =>
      s.recentPractices.slice(0, 1).map((p) => ({
        ...p,
        studentName: s.name,
        studentId: s.id,
        className: s.className,
        initials: s.name.split(" ").map((w) => w[0]).join(""),
      }))
    )
    .slice(0, 6);

  return (
    <div className="max-w-5xl mx-auto">
      {/* Purple header band */}
      <div className="px-6 lg:px-8 pt-8 pb-10" style={{ background: "linear-gradient(135deg, #2C0B78 0%, #5B3AAE 100%)" }}>
        <h1 className="text-2xl font-800 text-white">{greeting}, {name} 👋</h1>
        <p className="mt-1" style={{ color: "rgba(255,255,255,0.6)" }}>Overview of all your classes.</p>
      </div>

      <div className="p-6 lg:p-8 space-y-8">

        {/* Overall stats */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            { label: "Total Students", val: totalStudents, sub: `${teacherClasses.length} classes`, icon: Users, color: "bg-brand-50 text-brand-600" },
            { label: "Total Materials", val: totalMaterials, sub: "across all classes", icon: FileText, color: "bg-read-bg text-read" },
            { label: "Overall Avg Score", val: `${overallAvg}%`, sub: "all classes", icon: BarChart2, color: "bg-write-bg text-write" },
            { label: "Need Attention", val: totalNeedAttention, sub: "students", icon: AlertCircle, color: totalNeedAttention > 0 ? "bg-danger-bg text-danger" : "bg-gray-50 text-gray-400" },
          ].map(({ label, val, sub, icon: Icon, color }) => (
            <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
              <div className={`w-9 h-9 rounded-xl flex items-center justify-center mb-3 ${color}`}>
                <Icon size={18} />
              </div>
              <p className="text-2xl font-800 text-gray-900">{val}</p>
              <p className="text-sm font-500 text-gray-700 mt-0.5">{label}</p>
              <p className="text-xs text-gray-400 mt-0.5">{sub}</p>
            </div>
          ))}
        </div>

        {/* Per-class performance — one card per class */}
        <div>
          <h2 className="text-base font-700 text-gray-900 mb-4">Class Performance</h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {teacherClasses.map((cls) => (
              <ClassPerformanceCard key={cls.id} cls={cls} />
            ))}
          </div>
        </div>

        {/* Recent Student Activity */}
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-700 text-gray-900">Recent Student Activity</h2>
            <button
              onClick={() => navigate("/teacher/students")}
              className="text-xs text-brand-600 font-500 hover:text-brand-700 flex items-center gap-1"
            >
              All students <ChevronRight size={12} />
            </button>
          </div>
          <div className="divide-y divide-gray-50">
            {recentActivity.map((row, i) => (
              <button
                key={i}
                onClick={() => navigate(`/teacher/students/${row.studentId}`)}
                className="w-full flex items-center gap-3 py-3 hover:bg-gray-50 -mx-1 px-1 rounded-xl transition-colors text-left group"
              >
                <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-700 flex-shrink-0">
                  {row.initials}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-500 text-gray-900 truncate">{row.studentName}</p>
                    <span className="text-xs bg-gray-100 text-gray-500 px-1.5 py-0.5 rounded-md font-500 flex-shrink-0">
                      {row.className}
                    </span>
                  </div>
                  <p className="text-xs text-gray-400 mt-0.5">{row.date} · {row.chapter} · {row.skill}</p>
                </div>
                <span className={`text-sm font-700 flex-shrink-0 ${scoreColor(row.score)}`}>{row.score}%</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
