import { useCallback } from "react";
import { useApp } from "../../context/AppContext";
import { loadAdminProfile, useAdminData } from "../../lib/admin-data";
import DataState from "../../components/admin/DataState";

export default function AdminProfile() {
  const { user, session } = useApp();
  const load = useCallback(() => user ? loadAdminProfile(user.id) : Promise.resolve(null), [user?.id]);
  const { data: profile, loading, error, reload } = useAdminData(load);
  if (loading || error) return <DataState loading={loading} error={error} retry={reload} />;
  if (!profile) return <div className="p-8 text-center text-gray-500">Profile not found.</div>;
  const email = session?.user.email ?? profile.email;
  const initials = profile.name.split(" ").slice(0, 2).map(w => w[0]).join("").toUpperCase();
  return (
    <div className="p-6 lg:p-8 max-w-2xl mx-auto space-y-6">
      <h1 className="text-2xl font-800 text-gray-900">Profile</h1>
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex items-center gap-5">
        <div className="w-16 h-16 rounded-2xl bg-amber-500 flex items-center justify-center text-white text-xl font-800 flex-shrink-0">{initials}</div>
        <div><p className="text-xl font-800 text-gray-900">{profile.name}</p><p className="text-sm text-gray-500">{email}</p><span className="inline-flex items-center bg-amber-100 text-amber-800 text-xs font-600 px-2.5 py-1 rounded-full mt-2">{profile.role}</span></div>
      </div>
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <h2 className="font-700 text-gray-900 mb-5">Account Information</h2>
        <div className="space-y-4">
          {[{ label: "Full name", value: profile.name }, { label: "Email", value: email }, { label: "Role", value: profile.role }, { label: "Status", value: profile.status }].map(field => <div key={field.label}><label className="block text-sm font-500 text-gray-700 mb-1.5">{field.label}</label><input readOnly value={field.value} className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm bg-gray-50" /></div>)}
          <div className="flex items-center justify-between pt-2"><p className="text-xs text-gray-500">Account information is read-only.</p><button disabled className="ml-auto bg-brand-600 text-white px-5 py-2.5 rounded-xl font-600 text-sm opacity-50 cursor-not-allowed">Save changes</button></div>
        </div>
      </div>
    </div>
  );
}
