import { useState } from "react";
import { useNavigate } from "react-router";
import { ChevronRight, Star } from "lucide-react";
import { loadAdminRecommendations, useAdminData } from "../../lib/admin-data";
import DataState from "../../components/admin/DataState";

const statusBadge: Record<string, string> = {
  Pending: "bg-warning-bg text-warning",
  Approved: "bg-success-bg text-success",
  Rejected: "bg-danger-bg text-danger",
};

export default function AdminRecommendations() {
  const navigate = useNavigate();
  const [status, setStatus] = useState("Pending");
  const { data, loading, error, reload } = useAdminData(loadAdminRecommendations);
  if (loading || error || !data) return <DataState loading={loading} error={error} retry={reload} />;
  const recommendations = data.filter(row => row.status === status);

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-800 text-gray-900">Level Recommendations</h1>
        <p className="text-gray-500 mt-1">Review teacher recommendations for student level changes.</p>
      </div>

      <div className="flex gap-2 mb-5">{["Pending", "Approved", "Rejected"].map(value => <button key={value} onClick={() => setStatus(value)} className={`text-sm px-3 py-1.5 rounded-lg ${value === status ? "bg-brand-50 text-brand-700" : "text-gray-500"}`}>{value}</button>)}</div>
      {recommendations.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-16 text-center">
          <Star size={40} className="text-gray-200 mx-auto mb-3" />
          <p className="font-600 text-gray-500">No {status.toLowerCase()} recommendations</p>
          <p className="text-sm text-gray-400 mt-1">No recommendations in this status.</p>
        </div>
      ) : (
        <>
          <div className="hidden md:block bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50/60">
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Student</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Current → Recommended</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Teacher</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Date</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Status</th>
                  <th className="px-5 py-3.5" />
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {recommendations.map((r) => (
                  <tr key={r.id} onClick={() => navigate(`/admin/recommendations/${r.id}`)} className="hover:bg-gray-50 cursor-pointer transition-colors group">
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-700 flex-shrink-0">
                          {r.studentName.split(" ").map((w) => w[0]).join("")}
                        </div>
                        <p className="font-600 text-gray-900">{r.studentName}</p>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <span className="text-gray-600">{r.currentLevel}</span>
                      <span className="text-gray-400 mx-2">→</span>
                      <span className="font-600 text-brand-700">{r.recommendedLevel}</span>
                    </td>
                    <td className="px-5 py-4 text-gray-600">{r.teacherName}</td>
                    <td className="px-5 py-4 text-gray-500">{r.date}</td>
                    <td className="px-5 py-4">
                      <span className={`text-xs font-600 px-2.5 py-0.5 rounded-full ${statusBadge[r.status]}`}>{r.status}</span>
                    </td>
                    <td className="px-5 py-4">
                      <span className="text-xs font-600 text-brand-600 hover:text-brand-700 px-3 py-1.5 rounded-lg border border-brand-200 hover:bg-brand-50 transition-colors">Review</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="md:hidden space-y-3">
            {recommendations.map((r) => (
              <button key={r.id} onClick={() => navigate(`/admin/recommendations/${r.id}`)} className="w-full bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-left flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-sm font-700 flex-shrink-0">
                  {r.studentName.split(" ").map((w) => w[0]).join("")}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-600 text-gray-900">{r.studentName}</p>
                  <p className="text-xs text-gray-400">{r.currentLevel} → {r.recommendedLevel}</p>
                </div>
                <div className="flex items-center gap-1.5">
                  <span className={`text-xs font-600 px-2 py-0.5 rounded-full ${statusBadge[r.status]}`}>{r.status}</span>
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
