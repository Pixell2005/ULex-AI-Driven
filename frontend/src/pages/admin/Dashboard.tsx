import { useNavigate } from "react-router";
import { UserPlus, GraduationCap, BookUser, School, ChevronRight, Star, Clock } from "lucide-react";
import { loadAdminDashboard, useAdminData, formatAdminDate } from "../../lib/admin-data";
import DataState from "../../components/admin/DataState";

export default function AdminDashboard() {
  const navigate = useNavigate();
  const { data, loading, error, reload } = useAdminData(loadAdminDashboard);
  if (loading || error || !data) return <DataState loading={loading} error={error} retry={reload} />;
  const { registrations, recommendations, pendingRegs } = data;

  return (
    <div className="max-w-5xl mx-auto">
      {/* Purple header band */}
      <div className="px-6 lg:px-8 pt-8 pb-10" style={{ background: "linear-gradient(135deg, #2C0B78 0%, #5B3AAE 100%)" }}>
        <h1 className="text-2xl font-800 text-white">Admin Dashboard</h1>
        <p className="mt-1" style={{ color: "rgba(255,255,255,0.6)" }}>Overview of the ULex system.</p>
      </div>

      <div className="p-6 lg:p-8 space-y-8">

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Pending Registrations", val: pendingRegs, icon: UserPlus, color: "bg-warning-bg text-warning", path: "/admin/registrations" },
          { label: "Students", val: data.students, icon: GraduationCap, color: "bg-brand-50 text-brand-600", path: "/admin/students" },
          { label: "Teachers", val: data.teachers, icon: BookUser, color: "bg-read-bg text-read", path: "/admin/teachers" },
          { label: "Active Classes", val: data.activeClasses, icon: School, color: "bg-speak-bg text-speak", path: "/admin/classes" },
        ].map(({ label, val, icon: Icon, color, path }) => (
          <button
            key={label}
            onClick={() => navigate(path)}
            className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 text-left hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 group"
          >
            <div className={`w-9 h-9 rounded-xl flex items-center justify-center mb-3 ${color}`}>
              <Icon size={18} />
            </div>
            <p className="text-2xl font-800 text-gray-900">{val}</p>
            <p className="text-sm text-gray-500 mt-0.5">{label}</p>
          </button>
        ))}
      </div>

      {/* Recent registrations + recommendations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Registrations */}
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-700 text-gray-900">Recent Registrations</h2>
            <button onClick={() => navigate("/admin/registrations")} className="text-xs text-brand-600 font-500 hover:text-brand-700 flex items-center gap-1">
              All <ChevronRight size={12} />
            </button>
          </div>
          <div className="space-y-3">
            {registrations.length === 0 && <p className="text-sm text-gray-400 py-8 text-center">No registrations yet</p>}
            {registrations.slice(0, 3).map((r) => (
              <button
                key={r.id}
                onClick={() => navigate(`/admin/registrations/${r.id}`)}
                className="w-full flex items-center gap-3 p-3 rounded-xl hover:bg-gray-50 transition-colors text-left group"
              >
                <div className="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center text-gray-600 text-xs font-700 flex-shrink-0">
                  {r.name.split(" ").map((w) => w[0]).join("")}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-600 text-gray-900 truncate">{r.name}</p>
                  <p className="text-xs text-gray-400">{formatAdminDate(r.created_at)}</p>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <span className="text-xs font-600 bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full">{r.status}</span>
                  <ChevronRight size={12} className="text-gray-300 group-hover:text-gray-500" />
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Recommendations */}
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-700 text-gray-900">Level Recommendations ({recommendations.length})</h2>
            <button onClick={() => navigate("/admin/recommendations")} className="text-xs text-brand-600 font-500 hover:text-brand-700 flex items-center gap-1">
              All <ChevronRight size={12} />
            </button>
          </div>
          {recommendations.length === 0 ? (
            <div className="text-center py-8">
              <Star size={28} className="text-gray-200 mx-auto mb-2" />
              <p className="text-sm text-gray-400">No pending recommendations</p>
            </div>
          ) : (
            <div className="space-y-3">
              {recommendations.map((r) => (
                <button
                  key={r.id}
                  onClick={() => navigate(`/admin/recommendations/${r.id}`)}
                  className="w-full flex items-center gap-3 p-3 rounded-xl hover:bg-gray-50 transition-colors text-left group"
                >
                  <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-700 flex-shrink-0">
                    {r.studentName.split(" ").map((w) => w[0]).join("")}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-600 text-gray-900 truncate">{r.studentName}</p>
                    <p className="text-xs text-gray-400">{r.currentLevel} → {r.recommendedLevel}</p>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    <span className="text-xs font-600 bg-warning-bg text-warning px-2 py-0.5 rounded-full">Pending</span>
                    <ChevronRight size={12} className="text-gray-300 group-hover:text-gray-500" />
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* System overview */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
        <h2 className="font-700 text-gray-900 mb-4">System Overview</h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-center">
          {[
            { label: "Completed practice sessions", val: data.completed },
            { label: "Active this week", val: data.activeThisWeek },
            { label: "Avg score", val: data.average === null ? "—" : `${data.average}%` },
            { label: "Materials", val: data.materials },
          ].map(({ label, val }) => (
            <div key={label} className="bg-gray-50 rounded-xl p-4">
              <p className="text-xl font-800 text-gray-900">{val}</p>
              <p className="text-xs text-gray-400 mt-1">{label}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
    </div>
  );
}
