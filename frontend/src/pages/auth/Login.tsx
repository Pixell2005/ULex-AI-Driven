import UniversityLogo from "../../components/UniversityLogo";
import { userError } from "../../lib/errors";
import { useState } from "react";
import { Link, useNavigate, useLocation } from "react-router";
import { Eye, EyeOff } from "lucide-react";
import { supabase } from "../../lib/supabase";
import type { Role } from "../../context/AppContext";
import { panelistSavedOnly } from "../../lib/panelist-mode";

export default function Login() {
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");

    if (!email.trim() || !password) {
      setError("Please enter your email and password.");
      return;
    }

    setLoading(true);

    // ── Step 1: Authenticate with Supabase Auth ───────────────────────────
    const { data: authData, error: authError } = await supabase.auth.signInWithPassword({
      email: email.trim().toLowerCase(),
      password,
    });

    if (authError || !authData.session) {
      setLoading(false);
      if (authError?.message?.toLowerCase().includes("invalid")) {
        setError("Invalid email or password. Please try again.");
      } else {
        setError(userError(authError));
      }
      return;
    }

    // ── Step 2: Verify the caller has an active profile ────────────────────
    const { data: profile, error: profileError } = await supabase
      .from("profiles")
      .select("id, name, email, role, status, cefr_level, avatar_url")
      .eq("id", authData.user.id)
      .maybeSingle();

    if (profileError || !profile) {
      // Auth succeeded but no matching profile row — sign out and abort.
      await supabase.auth.signOut();
      setLoading(false);
      setError("Account not found. Please contact your administrator.");
      return;
    }

    if (profile.status !== "Active") {
      await supabase.auth.signOut();
      setLoading(false);
      setError("Your account is not active. Please contact your administrator.");
      return;
    }

    // ── Step 3: Role-based routing ─────────────────────────────────────────
    const role = profile.role as Role;

    const roleRoutes: Record<Role, string> = {
      admin:   "/admin",
      teacher: "/teacher",
      student: "/student",
    };

    const destination = roleRoutes[role];
    if (!destination) {
      await supabase.auth.signOut();
      setLoading(false);
      setError("Unknown account role. Please contact your administrator.");
      return;
    }

    // AppContext independently resolves the authenticated, active profile.
    // The route guard waits for that lookup before mounting protected pages.
    navigate(destination);
  }

  return (
    <div className="min-h-full flex flex-col" style={{ background: "linear-gradient(160deg, #2C0B78 0%, #5B3AAE 55%, #F2EEF8 55%)", paddingTop: "env(safe-area-inset-top)" }}>
      <div className="flex-1 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2.5 mb-6">
            <UniversityLogo className="h-12 w-12" />
            <span className="text-2xl font-800 text-white tracking-tight">ULex</span>
          </Link>
          <h1 className="text-2xl font-800 text-white mb-1.5">Welcome back</h1>
          <p className="text-sm" style={{ color: "rgba(255,255,255,0.65)" }}>Sign in to your ULex account</p>
        </div>

        {/* Form */}
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          {(location.state as { passwordReset?: boolean } | null)?.passwordReset && <p role="status" className="text-sm text-success mb-4">Password changed successfully. Sign in with your new password.</p>}
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="bg-danger-bg border border-danger/20 text-danger text-sm rounded-xl px-4 py-3">
                {error}
              </div>
            )}
            <div>
              <label className="block text-sm font-500 text-gray-700 mb-1.5">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@unklab.ac.id"
                required
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent transition-all"
              />
            </div>
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-sm font-500 text-gray-700">Password</label>
                {!panelistSavedOnly && <Link to="/forgot-password" className="text-xs text-brand-600 hover:text-brand-700 font-500">
                  Forgot password?
                </Link>}
              </div>
              <div className="relative">
                <input
                  type={showPw ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  className="w-full px-3.5 py-2.5 pr-10 border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent transition-all"
                />
                <button
                  type="button"
                  onClick={() => setShowPw(!showPw)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                >
                  {showPw ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-60 transition-colors mt-2"
            >
              {loading ? "Signing in…" : "Sign in"}
            </button>
          </form>
        </div>

        {panelistSavedOnly ? <p className="text-center text-sm text-gray-500 mt-6">Sign in with your assigned panelist demo account.</p> : <p className="text-center text-sm text-gray-500 mt-6">
          New student?{" "}
          <Link to="/register" className="text-brand-600 font-600 hover:text-brand-700">
            Create an account
          </Link>
        </p>}
      </div>
      </div>
    </div>
  );
}
