import { useState } from "react";
import { CheckCircle2, Edit2 } from "lucide-react";
import { useApp } from "../../context/AppContext";

export default function TeacherProfile() {
  const { user } = useApp();
  const [saved, setSaved] = useState(false);
  const name = user?.name ?? "Dr. Jericho Manopo";
  const initials = name.split(" ").slice(-2).map((w) => w[0]).join("").toUpperCase();

  function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  }

  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
      <h1 className="text-2xl font-800 text-gray-900">Profile</h1>

      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex items-center gap-5">
        <div className="w-16 h-16 rounded-2xl bg-emerald-500 flex items-center justify-center text-white text-xl font-800 flex-shrink-0">
          {initials}
        </div>
        <div>
          <p className="text-xl font-800 text-gray-900">{name}</p>
          <p className="text-sm text-gray-500">{user?.email ?? "jericho.manopo@unklab.ac.id"}</p>
          <div className="flex items-center gap-2 mt-2">
            <span className="inline-flex items-center bg-emerald-100 text-emerald-700 text-xs font-600 px-2.5 py-1 rounded-full">
              Teacher
            </span>
            <span className="text-xs text-gray-400">Class A</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-3">
        {[{ label: "Students", val: "18" }, { label: "Materials", val: "12" }, { label: "Recommendations", val: "3" }].map(({ label, val }) => (
          <div key={label} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-center">
            <p className="text-xl font-800 text-gray-900">{val}</p>
            <p className="text-xs text-gray-400 mt-0.5">{label}</p>
          </div>
        ))}
      </div>

      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="flex items-center justify-between mb-5">
          <h2 className="font-700 text-gray-900">Account Information</h2>
          <Edit2 size={15} className="text-gray-400" />
        </div>
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Full name</label>
            <input defaultValue={name} className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
          </div>
          <div>
            <label className="block text-sm font-500 text-gray-700 mb-1.5">Email</label>
            <input type="email" defaultValue={user?.email ?? "jericho.manopo@unklab.ac.id"} className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
          </div>
          <div className="flex items-center justify-between pt-2">
            {saved && <div className="flex items-center gap-2 text-sm text-success"><CheckCircle2 size={15} /> Saved</div>}
            <button type="submit" className="ml-auto bg-brand-600 text-white px-5 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">Save changes</button>
          </div>
        </form>
      </div>
    </div>
  );
}
