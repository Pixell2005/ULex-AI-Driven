import { useState } from "react";
import { User, Mail, Phone, GraduationCap, Edit2, CheckCircle2 } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { progressData } from "../../data/mock";

export default function StudentProfile() {
  const { user } = useApp();
  const [saved, setSaved] = useState(false);

  const name = user?.name ?? "Maya Sulistio";
  const initials = name.split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase();

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  }

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
      <h1 className="text-2xl font-800 text-gray-900">Profile</h1>

      {/* Avatar + level */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex items-center gap-5">
        <div className="w-16 h-16 rounded-2xl bg-brand-600 flex items-center justify-center text-white text-2xl font-800 flex-shrink-0">
          {initials}
        </div>
        <div className="flex-1">
          <p className="text-xl font-800 text-gray-900">{name}</p>
          <p className="text-sm text-gray-500">{user?.email ?? "maya.sulistio@student.unklab.ac.id"}</p>
          <div className="flex items-center gap-2 mt-2">
            <span className="inline-flex items-center gap-1.5 bg-brand-50 text-brand-700 text-xs font-600 px-2.5 py-1 rounded-full border border-brand-100">
              <GraduationCap size={11} /> {user?.level ?? "Intermediate"}
            </span>
            <span className="text-xs text-gray-400">Current learning level</span>
          </div>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          { label: "Overall", val: `${progressData.overall}%` },
          { label: "Sessions", val: "18" },
          { label: "Best skill", val: "Reading" },
          { label: "This month", val: "8" },
        ].map(({ label, val }) => (
          <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
            <p className="text-xl font-800 text-gray-900">{val}</p>
            <p className="text-xs text-gray-400 mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      {/* Edit profile form */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-center justify-between mb-5">
          <h2 className="font-700 text-gray-900">Account Information</h2>
          <Edit2 size={15} className="text-gray-400" />
        </div>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-500 text-gray-700 mb-1.5">Full name</label>
              <input defaultValue={name} className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
            </div>
            <div>
              <label className="block text-sm font-500 text-gray-700 mb-1.5">Student ID (NIM)</label>
              <input defaultValue="2023008" className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
            </div>
          </div>
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Email</label>
            <input type="email" defaultValue={user?.email ?? "maya.sulistio@student.unklab.ac.id"} className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
          </div>
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Phone number</label>
            <input defaultValue="+62 812-3456-7890" className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
          </div>

          <div className="flex items-center justify-between pt-2">
            {saved && (
              <div className="flex items-center gap-2 text-sm text-success">
                <CheckCircle2 size={15} /> Saved successfully
              </div>
            )}
            <button type="submit" className="ml-auto bg-brand-600 text-white px-5 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">
              Save changes
            </button>
          </div>
        </form>
      </div>

      {/* Level info */}
      <div className="bg-brand-50 border border-brand-100 rounded-2xl p-5">
        <p className="font-700 text-brand-700 mb-1">About your learning level</p>
        <p className="text-sm text-brand-600 leading-relaxed">
          Your level is <strong>{user?.level ?? "Intermediate"}</strong>. It is set by the admin based on your teacher's recommendation and your performance data. To request a level update, your teacher will submit a recommendation to the admin after reviewing your progress.
        </p>
      </div>
    </div>
  );
}
