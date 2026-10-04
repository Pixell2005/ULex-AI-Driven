import { useState } from "react";
import { TrendingUp, ArrowUpRight } from "lucide-react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { progressData } from "../../data/mock";

function ProgressRing({ pct, size = 80, stroke = 7, color }: { pct: number; size?: number; stroke?: number; color: string }) {
  const r = (size - stroke * 2) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ - (pct / 100) * circ;
  return (
    <svg width={size} height={size} className="-rotate-90">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#E2D9F0" strokeWidth={stroke} />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeDasharray={circ} strokeDashoffset={offset} strokeLinecap="round" />
    </svg>
  );
}

const skillConfig = [
  { key: "listening", label: "Listening", color: "#3B82F6", bg: "bg-listen-bg", text: "text-listen" },
  { key: "speaking", label: "Speaking", color: "#8368CA", bg: "bg-speak-bg", text: "text-speak" },
  { key: "reading", label: "Reading", color: "#10B981", bg: "bg-read-bg", text: "text-read" },
  { key: "writing", label: "Writing", color: "#9A8710", bg: "bg-write-bg", text: "text-write" },
];

export default function Progress() {
  const [activeLines, setActiveLines] = useState({ listening: true, speaking: true, reading: true, writing: true });

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto space-y-8">
      <div>
        <h1 className="text-2xl font-800 text-gray-900">My Progress</h1>
        <p className="text-gray-500 mt-1">Track your performance across all four skills.</p>
      </div>

      {/* Overall */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex items-center gap-6">
        <div className="relative flex-shrink-0">
          <ProgressRing pct={progressData.overall} size={96} stroke={8} color="#2C0B78" />
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="text-center">
              <p className="text-xl font-800 text-gray-900">{progressData.overall}%</p>
            </div>
          </div>
        </div>
        <div>
          <p className="text-sm font-600 text-gray-400 uppercase tracking-wide mb-1">Overall performance</p>
          <p className="text-2xl font-800 text-gray-900">Good progress</p>
          <p className="text-sm text-gray-500 mt-1">Based on your recent practice sessions across all skills.</p>
        </div>
      </div>

      {/* Skill cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {skillConfig.map(({ key, label, color, bg, text }) => {
          const val = progressData.skills[key as keyof typeof progressData.skills];
          return (
            <div key={key} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
              <div className={`w-8 h-8 rounded-xl ${bg} flex items-center justify-center mb-3`}>
                <span className={`text-xs font-800 ${text}`}>{label[0]}</span>
              </div>
              <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-1">{label}</p>
              <p className="text-2xl font-800 text-gray-900 mb-2">{val}%</p>
              <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
                <div className="h-full rounded-full" style={{ width: `${val}%`, backgroundColor: color }} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Chart */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h2 className="font-700 text-gray-900">Performance Over Time</h2>
            <p className="text-xs text-gray-400 mt-0.5">Score trend over the past 4 weeks</p>
          </div>
          <div className="flex items-center gap-2 flex-wrap justify-end">
            {skillConfig.map(({ key, label, color }) => (
              <button
                key={key}
                onClick={() => setActiveLines((a) => ({ ...a, [key]: !a[key as keyof typeof a] }))}
                className="flex items-center gap-1.5 text-xs font-500 px-2.5 py-1.5 rounded-lg border transition-opacity"
                style={{ borderColor: activeLines[key as keyof typeof activeLines] ? color : "#E2D9F0", color: activeLines[key as keyof typeof activeLines] ? color : "#9CA3AF" }}
              >
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: activeLines[key as keyof typeof activeLines] ? color : "#D1D5DB" }} />
                {label}
              </button>
            ))}
          </div>
        </div>
        <ResponsiveContainer width="100%" height={240}>
          <LineChart data={progressData.trend} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#EDE8F6" />
            <XAxis dataKey="week" tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
            <YAxis domain={[40, 100]} tick={{ fontSize: 12, fill: "#9CA3AF" }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={{ borderRadius: "12px", border: "1px solid #E2D9F0", boxShadow: "0 4px 12px rgba(0,0,0,0.08)", fontSize: "12px" }} />
            {skillConfig.map(({ key, color }) => activeLines[key as keyof typeof activeLines] && (
              <Line key={key} type="monotone" dataKey={key} stroke={color} strokeWidth={2.5} dot={{ r: 4, fill: color, strokeWidth: 0 }} activeDot={{ r: 6 }} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* Improvements + Areas */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <h3 className="font-700 text-gray-900 mb-4">Recent Improvements</h3>
          <div className="space-y-3">
            {progressData.improvements.map(({ skill, delta }) => (
              <div key={skill} className="flex items-center justify-between">
                <span className="text-sm text-gray-700">{skill}</span>
                <div className="flex items-center gap-1 text-success font-700 text-sm">
                  <ArrowUpRight size={14} />+{delta}%
                </div>
              </div>
            ))}
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center gap-2 mb-4">
            <TrendingUp size={15} className="text-gray-400" />
            <h3 className="font-700 text-gray-900">Areas to Practice</h3>
          </div>
          <div className="space-y-2.5">
            {progressData.areasToImprove.map((area) => (
              <div key={area} className="flex items-start gap-2.5 text-sm text-gray-600">
                <div className="w-1.5 h-1.5 rounded-full bg-gray-300 mt-2 flex-shrink-0" />
                {area}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
