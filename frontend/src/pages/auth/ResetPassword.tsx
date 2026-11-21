import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import UniversityLogo from "../../components/UniversityLogo";
import { supabase } from "../../lib/supabase";
import { recoveryUserId, clearRecovery } from "../../lib/password-recovery";
import { stagingEmailHold } from "../../lib/panelist-mode";

export default function ResetPassword() {
  const navigate = useNavigate();
  const [ready, setReady] = useState(false);
  const [checking, setChecking] = useState(true);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const pending = useRef(false);
  useEffect(() => {
    let active = true;
    async function verify() {
      try {
        const { data, error } = await supabase.auth.getUser();
        if (active) { setReady(!error && !!data.user && recoveryUserId() === data.user.id); setChecking(false); }
      } catch { if (active) { setReady(false); setChecking(false); } }
    }
    const { data: { subscription } } = supabase.auth.onAuthStateChange((event) => {
      if (event === "PASSWORD_RECOVERY") setTimeout(() => { if (active) void verify(); }, 0);
      if (event === "SIGNED_OUT") setReady(false);
    });
    void verify();
    return () => { active = false; subscription.unsubscribe(); };
  }, []);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (pending.current || !ready) return;
    setError("");
    if (password.length < 8) { setError("Password must be at least 8 characters."); return; }
    if (password !== confirm) { setError("Passwords do not match."); return; }
    if (stagingEmailHold) { setError(stagingEmailHold); return; }
    pending.current = true; setLoading(true);
    let updated = false;
    try {
      // Revalidate the same recovery identity before updating; never bypass profile/role guards.
      const { data, error: identityError } = await supabase.auth.getUser();
      if (identityError || !data.user || recoveryUserId() !== data.user.id) throw new Error("Invalid recovery session");
      const { error: updateError } = await supabase.auth.updateUser({ password });
      if (updateError) throw updateError;
      updated = true;
      clearRecovery(); setPassword(""); setConfirm(""); setSuccess(true);
      const { error: signOutError } = await supabase.auth.signOut();
      if (signOutError) { setError("Password changed, but sign-out failed. Please sign out before signing in again."); return; }
      navigate("/login", { replace: true, state: { passwordReset: true } });
    } catch { setError(updated ? "Password changed, but sign-out failed. Please sign out before signing in again." : "Could not change your password. Please retry or request a new reset link."); }
    finally { pending.current = false; setLoading(false); }
  }
  return <div className="ulex-auth--plain min-h-full bg-page flex items-center justify-center p-4"><div className="w-full max-w-sm">
    <div className="text-center mb-8"><UniversityLogo className="h-10 w-10 mx-auto mb-3" /><span className="text-2xl font-800 text-gray-900">ULex</span></div>
    <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
      <h1 className="font-800 text-gray-900 mb-2">Reset your password</h1>
      {error && <p role="alert" className="text-sm text-danger mb-4">{error}</p>}
      {success ? <p role="status" className="text-sm text-success">Password changed successfully.</p> : checking ? <p>Checking recovery link...</p> : !ready ? <p className="text-sm text-gray-500">A valid password recovery link is required. Request a new link to continue.</p> :
      <form onSubmit={submit} className="space-y-4">
        <label className="block text-sm text-gray-700">New password<input aria-label="New password" type="password" autoComplete="new-password" minLength={8} required value={password} onChange={e=>setPassword(e.target.value)} className="w-full mt-1 px-3.5 py-2.5 border border-gray-200 rounded-xl"/></label>
        <label className="block text-sm text-gray-700">Confirm password<input aria-label="Confirm password" type="password" autoComplete="new-password" minLength={8} required value={confirm} onChange={e=>setConfirm(e.target.value)} className="w-full mt-1 px-3.5 py-2.5 border border-gray-200 rounded-xl"/></label>
        <button disabled={loading} className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm">{loading ? "Updating..." : "Change password"}</button>
      </form>}
    </div><Link to="/forgot-password" className="block text-center text-sm text-brand-600 mt-4">Request a reset link</Link>
  </div></div>;
}
