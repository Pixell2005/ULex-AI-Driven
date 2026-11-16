import { userError } from "../../lib/errors";
// src/pages/auth/AcceptInvite.tsx
//
// Handles the Supabase inviteUserByEmail() callback.
//
// Flow:
//   1. Supabase invite email link → browser opens /accept-invite#access_token=...&type=invite
//   2. Supabase JS client detects the hash, exchanges it for a session,
//      and fires onAuthStateChange with event SIGNED_IN.
//   3. This page detects that session and shows a password-setup form.
//   4. supabase.auth.updateUser({ password }) is called with the new password.
//   5. On success, signs out and redirects to /login.

import { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router";
import { Sparkles, Eye, EyeOff, CheckCircle2, AlertCircle } from "lucide-react";
import { supabase } from "../../lib/supabase";
import { stagingOnboardingHold } from "../../lib/panelist-mode";
import type { Session } from "@supabase/supabase-js";

type PageState = "loading" | "form" | "success" | "error";

export default function AcceptInvite() {
  const navigate = useNavigate();
  const [pageState, setPageState] = useState<PageState>("loading");
  const [session, setSession] = useState<Session | null>(null);

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  // ── Detect the invite session ─────────────────────────────────────────────
  // Supabase JS v2 reads the #access_token hash on load and fires
  // onAuthStateChange with SIGNED_IN once the session is established.
  // We also call getSession() immediately in case the client already
  // processed the hash before this component mounted.
  useEffect(() => {
    let settled = false;

    function handleSession(s: Session | null) {
      if (settled) return;
      settled = true;
      if (s) {
        setSession(s);
        setPageState("form");
      } else {
        setPageState("error");
      }
    }

    // 1. Subscribe to auth state changes (catches the hash exchange)
    const { data: { subscription } } = supabase.auth.onAuthStateChange(
      (event, s) => {
        if (event === "SIGNED_IN" || event === "USER_UPDATED") {
          handleSession(s);
        }
      }
    );

    // 2. Also check for an existing session (in case hash was already processed)
    supabase.auth.getSession().then(({ data: { session: s } }) => {
      handleSession(s);
    });

    // 3. Timeout: if no session appears within 8 s, show error
    const timeout = setTimeout(() => {
      if (!settled) {
        settled = true;
        setPageState("error");
      }
    }, 8000);

    return () => {
      subscription.unsubscribe();
      clearTimeout(timeout);
    };
  }, []);

  // ── Submit new password ───────────────────────────────────────────────────
  async function handleSetPassword(e: React.FormEvent) {
    e.preventDefault();
    setFormError("");

    if (password.length < 8) {
      setFormError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setFormError("Passwords do not match.");
      return;
    }
    if (stagingOnboardingHold) { setFormError(stagingOnboardingHold); return; }

    setSubmitting(true);

    const { error } = await supabase.auth.updateUser({ password });

    if (error) {
      console.error("ULex AcceptInvite: request event");
      setFormError(userError(error));
      setSubmitting(false);
      return;
    }

    // Password set — sign out so the user goes through the normal login flow.
    await supabase.auth.signOut();
    setPageState("success");
  }

  // ── Redirect to login after success ──────────────────────────────────────
  useEffect(() => {
    if (pageState === "success") {
      const t = setTimeout(() => navigate("/login"), 3000);
      return () => clearTimeout(t);
    }
  }, [pageState, navigate]);

  // ── Shared page shell ─────────────────────────────────────────────────────
  const userEmail = session?.user?.email ?? "";

  return (
    <div
      className="min-h-full flex flex-col"
      style={{
        background: "linear-gradient(160deg, #2C0B78 0%, #5B3AAE 55%, #F2EEF8 55%)",
        paddingTop: "env(safe-area-inset-top)",
      }}
    >
      <div className="flex-1 flex items-center justify-center p-4">
        <div className="w-full max-w-md">
          {/* Logo */}
          <div className="text-center mb-8">
            <Link to="/" className="inline-flex items-center gap-2.5 mb-6">
              <div
                className="w-9 h-9 rounded-xl flex items-center justify-center"
                style={{ backgroundColor: "rgba(255,255,255,0.2)" }}
              >
                <Sparkles size={18} className="text-white" />
              </div>
              <span className="text-2xl font-800 text-white tracking-tight">ULex</span>
            </Link>
            <h1 className="text-2xl font-800 text-white mb-1.5">
              {pageState === "success" ? "Password set!" : "Set your password"}
            </h1>
            <p className="text-sm" style={{ color: "rgba(255,255,255,0.65)" }}>
              {pageState === "success"
                ? "Redirecting you to sign in…"
                : "Create a password to activate your ULex account"}
            </p>
          </div>

          {/* ── Loading ── */}
          {pageState === "loading" && (
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-10 text-center">
              <div className="w-8 h-8 border-2 border-brand-600 border-t-transparent rounded-full animate-spin mx-auto mb-4" />
              <p className="text-sm text-gray-500">Verifying your invitation…</p>
            </div>
          )}

          {/* ── Error ── */}
          {pageState === "error" && (
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
              <div className="w-14 h-14 rounded-full bg-danger-bg flex items-center justify-center mx-auto mb-4">
                <AlertCircle size={28} className="text-danger" />
              </div>
              <h2 className="font-700 text-gray-900 mb-2">Invalid or expired link</h2>
              <p className="text-sm text-gray-500 mb-6 leading-relaxed">
                This invitation link is no longer valid. It may have already been used or has expired.
                Please contact your administrator to receive a new invitation.
              </p>
              <Link
                to="/login"
                className="inline-block bg-brand-600 text-white px-6 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors"
              >
                Back to sign in
              </Link>
            </div>
          )}

          {/* ── Success ── */}
          {pageState === "success" && (
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-10 text-center">
              <div className="w-16 h-16 rounded-full bg-success-bg flex items-center justify-center mx-auto mb-5">
                <CheckCircle2 size={32} className="text-success" />
              </div>
              <h2 className="text-xl font-800 text-gray-900 mb-2">Password created</h2>
              <p className="text-sm text-gray-500 mb-6">
                Your account is ready. Redirecting you to sign in…
              </p>
              <Link
                to="/login"
                className="inline-block bg-brand-600 text-white px-6 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors"
              >
                Sign in now
              </Link>
            </div>
          )}

          {/* ── Password form ── */}
          {pageState === "form" && (
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
              {userEmail && (
                <p className="text-xs text-gray-400 bg-gray-50 rounded-xl px-3.5 py-2.5 mb-5 truncate">
                  Setting password for{" "}
                  <span className="font-600 text-gray-700">{userEmail}</span>
                </p>
              )}
              <form onSubmit={handleSetPassword} className="space-y-4">
                {formError && (
                  <div className="bg-danger-bg border border-danger/20 text-danger text-sm rounded-xl px-4 py-3">
                    {formError}
                  </div>
                )}

                {/* New password */}
                <div>
                  <label className="block text-sm font-500 text-gray-700 mb-1.5">
                    New password
                  </label>
                  <div className="relative">
                    <input
                      type={showPw ? "text" : "password"}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Min. 8 characters"
                      required
                      minLength={8}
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

                {/* Confirm password */}
                <div>
                  <label className="block text-sm font-500 text-gray-700 mb-1.5">
                    Confirm password
                  </label>
                  <div className="relative">
                    <input
                      type={showConfirmPw ? "text" : "password"}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Repeat your password"
                      required
                      className="w-full px-3.5 py-2.5 pr-10 border border-gray-200 rounded-xl text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent transition-all"
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPw(!showConfirmPw)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                    >
                      {showConfirmPw ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-60 transition-colors mt-2"
                >
                  {submitting ? "Setting password…" : "Set password & activate account"}
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
