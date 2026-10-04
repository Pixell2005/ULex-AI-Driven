import { useState } from "react";
import { useNavigate } from "react-router";
import { ChevronRight, Search } from "lucide-react";
import { loadAdminStudents, useAdminData } from "../../lib/admin-data";
import DataState from "../../components/admin/DataState";

const levelBadge = (level: string) => {
  if (level.startsWith("A")) return "bg-warning-bg text-warning";
  if (level.startsWith("B")) return "bg-brand-50 text-brand-700";
  return "bg-success-bg text-success";
};

export default function AdminStudents() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const { data: adminStudents, loading, error, reload } = useAdminData(loadAdminStudents);
  if (loading || error || !adminStudents) return <DataState loading={loading} error={error} retry={reload} />;
  const filtered = adminStudents.filter((s) => s.name.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-800 text-gray-900">Students</h1>
        <p className="text-gray-500 mt-1">Manage all registered students.</p>
      </div>

      <div className="relative mb-5">
        <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search students..." className="w-full pl-10 pr-4 py-2.5 bg-white border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
      </div>

      {filtered.length === 0 && <p className="text-sm text-gray-400 p-8 text-center">No students found.</p>}
      <div className="hidden md:block bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-100 bg-gray-50/60">
              <th className="text-left px-5 py-3.5 font-600 text-gray-500">Student</th>
              <th className="text-left px-5 py-3.5 font-600 text-gray-500">Level</th>
              <th className="text-left px-5 py-3.5 font-600 text-gray-500">Class</th>
              <th className="text-left px-5 py-3.5 font-600 text-gray-500">Status</th>
              <th className="px-5 py-3.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {filtered.map((s) => (
              <tr key={s.id} onClick={() => navigate(`/admin/students/${s.id}`)} className="hover:bg-gray-50 cursor-pointer transition-colors group">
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
                  <span className={`text-xs font-600 px-2.5 py-0.5 rounded-full ${levelBadge(s.level)}`}>{s.level}</span>
                </td>
                <td className="px-5 py-4 text-gray-600">{s.class}</td>
                <td className="px-5 py-4">
                  <span className={`text-xs font-600 px-2.5 py-0.5 rounded-full ${s.status === "Active" ? "bg-success-bg text-success" : "bg-warning-bg text-warning"}`}>{s.status}</span>
                </td>
                <td className="px-3 py-4">
                  <ChevronRight size={16} className="text-gray-300 group-hover:text-gray-500 transition-colors" />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="md:hidden space-y-3">
        {filtered.map((s) => (
          <button key={s.id} onClick={() => navigate(`/admin/students/${s.id}`)} className="w-full bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-left flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-sm font-700 flex-shrink-0">
              {s.name.split(" ").map((w) => w[0]).join("")}
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-600 text-gray-900">{s.name}</p>
              <p className="text-xs text-gray-400">{s.level} · {s.class}</p>
            </div>
            <ChevronRight size={14} className="text-gray-300" />
          </button>
        ))}
      </div>
    </div>
  );
}
