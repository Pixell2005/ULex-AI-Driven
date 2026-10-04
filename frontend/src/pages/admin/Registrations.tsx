import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import { ChevronRight, UserPlus } from "lucide-react";
import { supabase } from "../../lib/supabase";

interface Registration {
  id: string;
  name: string;
  email: string;
  nim: string;
  phone: string | null;
  payment_proof_url: string | null;
  payment_status: string;
  status: string;
  notes: string | null;
  assigned_class_id: string | null;
  reject_reason: string | null;
  created_at: string;
}

const paymentBadge: Record<string, string> = {
  Confirmed: "bg-success-bg text-success",
  Pending: "bg-warning-bg text-warning",
};
const statusBadge: Record<string, string> = {
  Pending: "bg-warning-bg text-warning",
  Approved: "bg-success-bg text-success",
  Rejected: "bg-danger-bg text-danger",
};

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export default function Registrations() {
  const navigate = useNavigate();
  const [registrations, setRegistrations] = useState<Registration[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchRegistrations() {
      setLoading(true);
      setError(null);
      const { data, error: fetchError } = await supabase
        .from("registrations")
        .select(
          "id, name, email, nim, phone, payment_proof_url, payment_status, status, notes, assigned_class_id, reject_reason, created_at"
        )
        .order("created_at", { ascending: false });

      if (fetchError) {
        console.error("Failed to fetch registrations:", fetchError);
        setError("Failed to load registrations. Please refresh to try again.");
      } else {
        setRegistrations(data ?? []);
      }
      setLoading(false);
    }

    fetchRegistrations();
  }, []);

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="mb-6">
        <h1 className="text-2xl font-800 text-gray-900">Student Registrations</h1>
        <p className="text-gray-500 mt-1">Review and approve new student registrations.</p>
      </div>

      {loading ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center">
          <div className="w-8 h-8 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-sm text-gray-400">Loading registrations…</p>
        </div>
      ) : error ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-12 text-center">
          <p className="font-600 text-danger">{error}</p>
          <button
            onClick={() => window.location.reload()}
            className="mt-4 text-sm text-brand-600 font-500 hover:text-brand-700"
          >
            Refresh
          </button>
        </div>
      ) : registrations.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-16 text-center">
          <UserPlus size={40} className="text-gray-200 mx-auto mb-3" />
          <p className="font-600 text-gray-500">No pending registrations</p>
          <p className="text-sm text-gray-400 mt-1">All registrations have been reviewed.</p>
        </div>
      ) : (
        <>
          {/* Desktop table */}
          <div className="hidden md:block bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50/60">
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Student</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Registration Date</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Payment</th>
                  <th className="text-left px-5 py-3.5 font-600 text-gray-500">Status</th>
                  <th className="px-5 py-3.5" />
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {registrations.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => navigate(`/admin/registrations/${r.id}`)}
                    className="hover:bg-gray-50 cursor-pointer transition-colors group"
                  >
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center text-gray-600 text-xs font-700 flex-shrink-0">
                          {r.name.split(" ").map((w) => w[0]).join("")}
                        </div>
                        <div>
                          <p className="font-600 text-gray-900">{r.name}</p>
                          <p className="text-xs text-gray-400">{r.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4 text-gray-500">{formatDate(r.created_at)}</td>
                    <td className="px-5 py-4">
                      <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-600 ${paymentBadge[r.payment_status] ?? "bg-gray-100 text-gray-500"}`}>
                        {r.payment_status}
                      </span>
                    </td>
                    <td className="px-5 py-4">
                      <span className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-600 ${statusBadge[r.status] ?? "bg-gray-100 text-gray-500"}`}>
                        {r.status}
                      </span>
                    </td>
                    <td className="px-3 py-4">
                      <span className="text-xs font-600 text-brand-600 hover:text-brand-700 px-3 py-1.5 rounded-lg border border-brand-200 hover:bg-brand-50 transition-colors">
                        Review
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Mobile */}
          <div className="md:hidden space-y-3">
            {registrations.map((r) => (
              <button
                key={r.id}
                onClick={() => navigate(`/admin/registrations/${r.id}`)}
                className="w-full bg-white rounded-2xl border border-gray-100 shadow-sm p-4 text-left flex items-center gap-3"
              >
                <div className="w-10 h-10 rounded-full bg-gray-100 flex items-center justify-center text-gray-600 text-sm font-700 flex-shrink-0">
                  {r.name.split(" ").map((w) => w[0]).join("")}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-600 text-gray-900">{r.name}</p>
                  <p className="text-xs text-gray-400">{formatDate(r.created_at)}</p>
                </div>
                <div className="flex items-center gap-1.5 flex-shrink-0">
                  <span className={`text-xs font-600 px-2 py-0.5 rounded-full ${statusBadge[r.status] ?? "bg-gray-100 text-gray-500"}`}>
                    {r.status}
                  </span>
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
