import { useNavigate, useParams } from "react-router";
import { ArrowLeft, Star, AlertCircle } from "lucide-react";
import { teacherStudents } from "../../data/mock";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";

const scoreColor = (s: number) => s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";
const skillColors: Record<string, string> = { Listening: "#3B82F6", Speaking: "#8368CA", Reading: "#10B981", Writing: "#9A8710" };
const skillBgs: Record<string, string> = { Listening: "bg-listen-bg text-listen", Speaking: "bg-speak-bg text-speak", Reading: "bg-read-bg text-read", Writing: "bg-write-bg text-write" };

export default function StudentAnalytics() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const s = teacherStudents.find((st) => st.id === id);

  if (!s) return <div className="p-8 text-center text-gray-500">Student not found.</div>;

  return (
    <div className="p-6 lg:p-8 max-w-3xl mx-auto space-y-6">
      <button onClick={() => navigate("/teacher/students")} className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700">
        <ArrowLeft size={16} /> Back to Students
      </button>

      {/* Header */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-start justify-between mb-5">
          <div className="flex items-center gap-4">
            <div className="w-12 h-12 rounded-2xl bg-brand-100 flex items-center justify-center text-brand-700 text-lg font-700">
              {s.name.split(" ").map((w) => w[0]).join("")}
            </div>
            <div>
              <h1 className="text-xl font-800 text-gray-900">{s.name}</h1>
              <p className="text-sm text-gray-500">{s.email}</p>
            </div>
          </div>
          {s.status === "Needs Attention" && (
            <div className="flex items-center gap-1.5 text-xs font-600 text-danger bg-danger-bg px-2.5 py-1.5 rounded-full border border-danger/20">
              <AlertCircle size={12} /> Needs Attention
            </div>
          )}
        </div>

        <div className="grid grid-cols-3 gap-3">
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Level</p>
            <p className="font-800 text-gray-900">{s.level}</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Avg Score</p>
            <p className={`font-800 ${scoreColor(s.avgScore)}`}>{s.avgScore}%</p>
          </div>
          <div className="bg-gray-50 rounded-xl p-3 text-center">
            <p className="text-xs text-gray-400 mb-0.5">Sessions</p>
            <p className="font-800 text-gray-900">{s.practices}</p>
          </div>
        </div>
      </div>

      {/* Skill performance */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Skill Performance</h2>
        <div className="grid grid-cols-2 gap-3">
          {Object.entries(s.skills).map(([skill, score]) => (
            <div key={skill} className="flex items-center gap-3 p-3 bg-gray-50 rounded-xl">
              <span className={`text-xs font-700 px-2 py-1 rounded-lg ${skillBgs[skill.charAt(0).toUpperCase() + skill.slice(1)]}`}>
                {skill[0].toUpperCase()}
              </span>
              <div className="flex-1">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs text-gray-600">{skill.charAt(0).toUpperCase() + skill.slice(1)}</span>
                  <span className={`text-xs font-700 ${scoreColor(score)}`}>{score}%</span>
                </div>
                <div className="h-1.5 bg-gray-200 rounded-full overflow-hidden">
                  <div className="h-full rounded-full" style={{ width: `${score}%`, backgroundColor: skillColors[skill.charAt(0).toUpperCase() + skill.slice(1)] }} />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Trend chart */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Performance Over Time</h2>
        <ResponsiveContainer width="100%" height={180}>
          <LineChart data={s.trend} margin={{ top: 4, right: 4, left: -25, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#EDE8F6" />
            <XAxis dataKey="week" tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
            <YAxis domain={[40, 100]} tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={{ borderRadius: "10px", border: "1px solid #E2D9F0", fontSize: "12px" }} />
            <Line type="monotone" dataKey="score" stroke="#2C0B78" strokeWidth={2.5} dot={{ r: 4, fill: "#2C0B78", strokeWidth: 0 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Recent practices */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">Recent Practice Sessions</h2>
        <div className="space-y-2">
          {s.recentPractices.map((p, i) => (
            <div key={i} className="flex items-center gap-3 py-2 border-b border-gray-50 last:border-0">
              <span className={`text-xs font-700 px-2 py-1 rounded-lg ${skillBgs[p.skill]}`}>{p.skill[0]}</span>
              <div className="flex-1">
                <p className="text-sm text-gray-700">{p.chapter} · {p.skill}</p>
                <p className="text-xs text-gray-400">{p.date}</p>
              </div>
              <span className={`text-sm font-700 ${scoreColor(p.score)}`}>{p.score}%</span>
            </div>
          ))}
        </div>
      </div>

      {/* Areas to improve */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-3">Common Areas to Improve</h2>
        <div className="space-y-2">
          {s.areasToImprove.map((a) => (
            <div key={a} className="flex items-center gap-2.5 text-sm text-gray-600">
              <div className="w-1.5 h-1.5 rounded-full bg-warning flex-shrink-0" />
              {a}
            </div>
          ))}
        </div>
      </div>

      {/* Recommend level */}
      <div className="bg-brand-50 border border-brand-100 rounded-2xl p-5 flex items-start gap-4">
        <Star size={20} className="text-brand-600 flex-shrink-0 mt-0.5" />
        <div className="flex-1">
          <p className="font-700 text-brand-700 mb-1">Level Recommendation</p>
          <p className="text-sm text-brand-600 mb-3">If this student is ready for a level change, you can submit a recommendation for admin review.</p>
          <button
            onClick={() => navigate(`/teacher/students/${s.id}/recommend`)}
            className="text-sm font-600 bg-brand-600 text-white px-4 py-2 rounded-xl hover:bg-brand-700 transition-colors"
          >
            Submit Level Recommendation
          </button>
        </div>
      </div>
    </div>
  );
}
