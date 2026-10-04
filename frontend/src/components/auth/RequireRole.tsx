import type { ReactNode } from "react";
import { Navigate } from "react-router";
import { useApp, type Role } from "../../context/AppContext";

/** UI access boundary; Supabase RLS and backend authorization remain required. */
export default function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const { user, session, authLoading } = useApp();

  if (authLoading) return <div role="status" className="p-6">Loading…</div>;
  if (!session || !user || user.id !== session.user.id ||
      !["student", "teacher", "admin"].includes(user.role)) {
    return <Navigate to="/login" replace />;
  }
  if (user.role !== role) return <Navigate to={`/${user.role}`} replace />;
  return children;
}
