import UniversityLogo from "../../components/UniversityLogo";
import { useRef, useState } from "react";
import { Link } from "react-router";
import { supabase } from "../../lib/supabase";
import { stagingEmailHold } from "../../lib/panelist-mode";
import { Mail, ArrowLeft, CheckCircle2 } from "lucide-react";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);
  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (pending.current) return;
    const address = email.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(address)) { setError("Enter a valid email address."); return; }
    if (stagingEmailHold) { setError(stagingEmailHold); return; }
    pending.current = true; setLoading(true); setError("");
    try {
      const { error: providerError } = await supabase.auth.resetPasswordForEmail(address, {
        redirectTo: new URL("/reset-password", window.location.origin).href,
      });
      if (providerError) throw providerError;
      setSent(true);
    } catch { setError("Could not request a password reset. Please try again."); }
    finally { pending.current = false; setLoading(false); }
  }

  return (
    <div className="ulex-auth--plain min-h-full bg-page flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2.5 mb-6">
            <UniversityLogo className="h-12 w-12" />
            <span className="text-2xl font-800 text-gray-900 tracking-tight">ULex</span>
          </Link>
        </div>

        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          {sent ? (
            <div className="text-center py-4">
              <div className="w-12 h-12 rounded-full bg-success-bg flex items-center justify-center mx-auto mb-4">
                <CheckCircle2 size={24} className="text-success" />
              </div>
              <h2 className="font-800 text-gray-900 mb-2">Check your email</h2>
              <p className="text-sm text-gray-500 leading-relaxed mb-6">
                If an account exists for <strong>{email.trim()}</strong>, you will receive a password reset link. Check your inbox and follow the instructions.
              </p>
              <Link to="/login" className="text-sm text-brand-600 font-600 hover:text-brand-700">
                Back to sign in
              </Link>
            </div>
          ) : (
            <>
              <div className="flex items-center gap-3 mb-5">
                <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
                  <Mail size={18} className="text-brand-600" />
                </div>
                <div>
                  <h2 className="font-800 text-gray-900">Forgot your password?</h2>
                  <p className="text-sm text-gray-500">Enter your email to reset it.</p>
                </div>
              </div>
              {error && <p role="alert" className="text-sm text-danger mb-4">{error}</p>}
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-500 text-gray-700 mb-1.5">University email</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@unklab.ac.id"
                    required
                    className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
                  />
                </div>
                <button type="submit" disabled={loading} className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">
                  {loading ? "Sending..." : "Send reset link"}
                </button>
              </form>
            </>
          )}
        </div>

        <Link to="/login" className="flex items-center justify-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 mt-6">
          <ArrowLeft size={14} />
          Back to sign in
        </Link>
      </div>
    </div>
  );
}
