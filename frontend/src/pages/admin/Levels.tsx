import { loadAdminLevels, useAdminData } from "../../lib/admin-data";
import DataState from "../../components/admin/DataState";

const tierColors: Record<string, { bg: string; text: string; border: string; tag: string }> = {
  A: { bg: "bg-warning-bg", text: "text-warning", border: "border-warning/20", tag: "bg-amber-100 text-amber-700" },
  B: { bg: "bg-brand-50", text: "text-brand-700", border: "border-brand-200", tag: "bg-brand-100 text-brand-700" },
  C: { bg: "bg-success-bg", text: "text-success", border: "border-success/20", tag: "bg-emerald-100 text-emerald-700" },
};

const tierLabels: Record<string, string> = {
  A: "Basic User",
  B: "Independent User",
  C: "Proficient User",
};

export default function Levels() {
  const { data, loading, error, reload } = useAdminData(loadAdminLevels);
  if (loading || error || !data) return <DataState loading={loading} error={error} retry={reload} />;
  const { levels: cefrLevels, students: adminStudents } = data;
  const tiers = ["A", "B", "C"] as const;

  return (
    <div className="p-6 lg:p-8 max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-800 text-gray-900">CEFR Learning Levels</h1>
        <p className="text-gray-500 mt-1">Common European Framework of Reference for Languages — six proficiency levels.</p>
      </div>

      {tiers.map((tier) => {
        const colors = tierColors[tier];
        const tierLevels = cefrLevels.filter((l) => l.tier === tier);
        return (
          <div key={tier}>
            {/* Tier header */}
            <div className="flex items-center gap-3 mb-3">
              <div className={`w-8 h-8 rounded-xl flex items-center justify-center font-800 text-sm ${colors.bg} ${colors.text}`}>
                {tier}
              </div>
              <div>
                <p className="font-700 text-gray-900">{tierLabels[tier]}</p>
                <p className="text-xs text-gray-400">{tier}1 — {tier}2</p>
              </div>
              <div className={`ml-auto h-px flex-1 ${colors.border} border-t`} />
            </div>

            <div className="space-y-3">
              {tierLevels.map((l) => {
                const count = adminStudents.filter((s) => s.cefr_level === l.code).length;
                return (
                  <div key={l.code} className={`bg-white rounded-2xl border shadow-sm p-5 ${colors.border}`}>
                    <div className="flex items-start justify-between mb-2">
                      <div className="flex items-center gap-3">
                        <div className={`w-12 h-12 rounded-2xl flex items-center justify-center font-800 text-lg ${colors.bg} ${colors.text}`}>
                          {l.code}
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <h2 className="font-800 text-gray-900">{l.code}</h2>
                            <span className={`text-xs font-600 px-2.5 py-0.5 rounded-full ${colors.tag}`}>{l.label}</span>
                          </div>
                          <p className="text-xs text-gray-400 mt-0.5">{count} {count === 1 ? "student" : "students"} at this level</p>
                        </div>
                      </div>
                    </div>
                    <p className="text-sm text-gray-600 leading-relaxed">{l.description ?? "—"}</p>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}

      <div className="bg-brand-50 border border-brand-100 rounded-2xl p-4">
        <p className="text-sm text-brand-700 font-500">
          <span className="font-700">Note:</span> Student levels follow the CEFR standard and are updated by the admin based on teacher recommendations. The assigned level directly affects the difficulty of AI-generated exercises.
        </p>
      </div>

      {cefrLevels.length === 0 && <p className="text-sm text-gray-400">No CEFR levels available.</p>}
    </div>
  );
}
