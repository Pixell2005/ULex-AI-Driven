import { useState } from "react";
import { useNavigate } from "react-router";
import { ChevronRight, Filter } from "lucide-react";
import { historyItems } from "../../data/mock";

const skillColors: Record<string, string> = {
  Listening: "bg-listen-bg text-listen", Speaking: "bg-speak-bg text-speak",
  Reading: "bg-read-bg text-read", Writing: "bg-write-bg text-write",
};
const scoreColor = (s: number) => s >= 80 ? "text-success" : s >= 65 ? "text-write" : "text-danger";

export default function History() {
  const navigate = useNavigate();
  const [skillFilter, setSkillFilter] = useState("All");

  const skills = ["All", "Listening", "Speaking", "Reading", "Writing"];
  const filtered = skillFilter === "All" ? historyItems : historyItems.filter((i) => i.skill === skillFilter);

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-800 text-gray-900">Practice History</h1>
        <p className="text-gray-500 mt-1">Review all your completed practice sessions.</p>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-2 mb-6 overflow-x-auto pb-1">
        <Filter size={15} className="text-gray-400 flex-shrink-0" />
        {skills.map((s) => (
          <button
            key={s}
            onClick={() => setSkillFilter(s)}
            className={`flex-shrink-0 px-3.5 py-1.5 rounded-full text-sm font-500 transition-colors ${
              skillFilter === s ? "bg-brand-600 text-white" : "bg-white border border-gray-200 text-gray-600 hover:border-brand-300"
            }`}
          >
            {s}
          </button>
        ))}
      </div>

      {/* Desktop table */}
      {filtered.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 p-12 text-center">
          <p className="text-gray-400 font-500">No practice sessions found for this filter.</p>
        </div>
      ) : (
        <>
          {/* Table (desktop) */}
          <div className="hidden md:block bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50/60">
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Date</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Chapter</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Material</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Skill</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Level</th>
                  <th className="text-right px-5 py-3.5 font-600 text-gray-500">Score</th>
                  <th className="px-5 py-3.5" />
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filtered.map((item) => (
                  <tr
                    key={item.id}
                    onClick={() => navigate(`/student/history/${item.id}`)}
                    className="hover:bg-gray-50 cursor-pointer transition-colors group"
                  >
                    <td className="px-5 py-4 text-gray-500">{item.date}</td>
                    <td className="px-5 py-4 text-gray-700">{item.chapter}</td>
                    <td className="px-5 py-4 font-500 text-gray-900">{item.material}</td>
                    <td className="px-5 py-4">
                      <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-600 ${skillColors[item.skill]}`}>
                        {item.skill}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-gray-500">{item.level}</td>
                    <td className={`px-5 py-4 text-right font-700 ${scoreColor(item.score)}`}>{item.score}%</td>
                    <td className="px-3 py-4">
                      <ChevronRight size={16} className="text-gray-300 group-hover:text-gray-500 transition-colors" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Cards (mobile) */}
          <div className="md:hidden space-y-3">
            {filtered.map((item) => (
              <button
                key={item.id}
                onClick={() => navigate(`/student/history/${item.id}`)}
                className="w-full bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-left flex items-start gap-3 group"
              >
                <div className={`w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 text-xs font-700 ${skillColors[item.skill]}`}>
                  {item.skill[0]}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-600 text-gray-900 truncate">{item.material}</p>
                  <p className="text-xs text-gray-400 mt-0.5">{item.date} · {item.chapter}</p>
                </div>
                <div className="flex items-center gap-1.5 flex-shrink-0">
                  <span className={`font-700 text-sm ${scoreColor(item.score)}`}>{item.score}%</span>
                  <ChevronRight size={14} className="text-gray-300" />
                </div>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
