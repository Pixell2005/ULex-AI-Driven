import { useState, useRef, useCallback } from "react";
import { supabase } from "../../lib/supabase";
import { Link } from "react-router";
import { Sparkles, CheckCircle2, Upload, X, ImageIcon, FileImage } from "lucide-react";

export default function Register() {
  const [step, setStep] = useState(1);
  const [submitted, setSubmitted] = useState(false);
  const [form, setForm] = useState({ name: "", nim: "", email: "", phone: "" });
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [paymentProof, setPaymentProof] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  function set(key: keyof typeof form) {
    return (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [key]: e.target.value }));
  }

  function getErrorMessage(code: string | undefined): string {
    if (!code) return "Registration failed. Please try again.";
    if (code === "23505") return "This registration information may already exist. Please check your email or NIM.";
    if (code === "23502") return "Please fill in all required fields.";
    return "Registration failed. Please try again.";
  }

  function handleFile(file: File) {
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    if (!allowed.includes(file.type)) {
      setSubmitError("Only JPEG, PNG, or WebP images are accepted.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setSubmitError("Image must be smaller than 5 MB.");
      return;
    }
    setSubmitError(null);
    setPaymentProof(file);
    setPreviewUrl(URL.createObjectURL(file));
  }

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (submitting || !paymentProof) return;
    setSubmitting(true);
    setSubmitError(null);

    // 1. Upload payment proof to Storage
    const ext = paymentProof.name.split(".").pop() ?? "jpg";
    const storagePath = `${crypto.randomUUID()}.${ext}`;

    const { error: uploadError } = await supabase.storage
      .from("payment-proofs")
      .upload(storagePath, paymentProof, { cacheControl: "3600", upsert: false });

    if (uploadError) {
      console.error("Storage upload error:", uploadError);
      setSubmitError("Failed to upload payment proof. Please try again.");
      setSubmitting(false);
      return;
    }

    // 2. Get the public URL
    const { data: urlData } = supabase.storage
      .from("payment-proofs")
      .getPublicUrl(storagePath);
    const publicUrl = urlData.publicUrl;

    // 3. Insert the registration record
    const { error: insertError } = await supabase.from("registrations").insert({
      name: form.name.trim(),
      email: form.email.trim().toLowerCase(),
      nim: form.nim.trim(),
      phone: form.phone.trim() || null,
      payment_proof_url: publicUrl,
      payment_status: "Pending",
      status: "Pending",
    });

    if (insertError) {
      console.error("Registration insert error:", insertError);
      // Note: payment proof file is NOT rolled back from Storage.
      // The bucket is private and anonymous DELETE is not permitted.
      // Orphan files can be cleaned up by an admin later if needed.
      console.warn("Orphan payment proof may remain in Storage:", storagePath);
      setSubmitError(getErrorMessage(insertError.code));
      setSubmitting(false);
      return;
    }

    setSubmitting(false);
    setSubmitted(true);
  }

  const stepLabels = ["Personal Info", "Account", "Payment Proof"];

  if (submitted) {
    return (
      <div className="min-h-full bg-page flex items-center justify-center p-4">
        <div className="w-full max-w-md text-center">
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-10">
            <div className="w-16 h-16 rounded-full bg-success-bg flex items-center justify-center mx-auto mb-5">
              <CheckCircle2 size={32} className="text-success" />
            </div>
            <h2 className="text-2xl font-800 text-gray-900 mb-2">Registration submitted</h2>
            <p className="text-gray-500 text-sm leading-relaxed mb-6">
              Your registration has been submitted for review. An admin will verify your payment and approve your account.
            </p>
            <Link to="/login" className="inline-block bg-brand-600 text-white px-6 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">
              Back to sign in
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-full flex flex-col" style={{ background: "linear-gradient(160deg, #2C0B78 0%, #5B3AAE 55%, #F2EEF8 55%)", paddingTop: "env(safe-area-inset-top)" }}>
      <div className="flex-1 flex items-center justify-center p-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2.5 mb-6">
            <div className="w-9 h-9 rounded-xl flex items-center justify-center" style={{ backgroundColor: "rgba(255,255,255,0.2)" }}>
              <Sparkles size={18} className="text-white" />
            </div>
            <span className="text-2xl font-800 text-white tracking-tight">ULex</span>
          </Link>
          <h1 className="text-2xl font-800 text-white mb-1.5">Create an account</h1>
          <p className="text-sm" style={{ color: "rgba(255,255,255,0.65)" }}>Register as a new ULex student</p>
        </div>

        {/* Steps */}
        <div className="flex items-center justify-center gap-1 mb-6">
          {stepLabels.map((label, i) => {
            const s = i + 1;
            return (
              <div key={s} className="flex items-center gap-1">
                <div className="flex flex-col items-center gap-1">
                  <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-700 transition-colors ${
                    step > s ? "bg-brand-600 text-white" : step === s ? "bg-brand-600 text-white" : "bg-gray-200 text-gray-400"
                  }`}>
                    {step > s ? <CheckCircle2 size={14} /> : s}
                  </div>
                  <span className={`text-[10px] font-500 whitespace-nowrap ${step === s ? "text-brand-600" : "text-gray-400"}`}>{label}</span>
                </div>
                {s < 3 && <div className={`w-10 h-0.5 rounded mb-3 transition-colors ${step > s ? "bg-brand-600" : "bg-gray-200"}`} />}
              </div>
            );
          })}
        </div>

        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <form onSubmit={handleSubmit}>
            {step === 1 ? (
              <div className="space-y-4">
                <h3 className="font-700 text-gray-900 mb-4">Personal information</h3>
                <div>
                  <label className="block text-sm font-500 text-gray-700 mb-1.5">Full name</label>
                  <input value={form.name} onChange={set("name")} placeholder="Your full name" required className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
                </div>
                <div>
                  <label className="block text-sm font-500 text-gray-700 mb-1.5">Student ID (NIM)</label>
                  <input value={form.nim} onChange={set("nim")} placeholder="e.g. 2024001" required className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
                </div>
                <div>
                  <label className="block text-sm font-500 text-gray-700 mb-1.5">Phone number</label>
                  <input value={form.phone} onChange={set("phone")} placeholder="+62 812-3456-7890" className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
                </div>
                <button type="button" onClick={() => setStep(2)} className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors mt-2">
                  Continue
                </button>
              </div>
            ) : step === 2 ? (
              <div className="space-y-4">
                <h3 className="font-700 text-gray-900 mb-4">Account information</h3>
                <div>
                  <label className="block text-sm font-500 text-gray-700 mb-1.5">University email</label>
                  <input type="email" value={form.email} onChange={set("email")} placeholder="you@student.unklab.ac.id" required className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all" />
                </div>
                <p className="text-xs text-gray-400 bg-gray-50 rounded-xl p-3 leading-relaxed">
                  Your login credentials will be sent to this email after your registration is approved by the admin.
                </p>
                <div className="flex gap-3 mt-2">
                  <button type="button" onClick={() => setStep(1)} className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 transition-colors">
                    Back
                  </button>
                  <button type="button" onClick={() => setStep(3)} className="flex-1 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors">
                    Continue
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div>
                  <h3 className="font-700 text-gray-900">Payment proof</h3>
                  <p className="text-xs text-gray-400 mt-0.5">Upload a photo or screenshot of your payment receipt</p>
                </div>

                {/* Upload zone */}
                {!previewUrl ? (
                  <div
                    onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={onDrop}
                    onClick={() => fileInputRef.current?.click()}
                    className={`cursor-pointer border-2 border-dashed rounded-2xl p-8 text-center transition-all ${
                      dragging
                        ? "border-brand-400 bg-brand-50"
                        : "border-gray-200 hover:border-brand-300 hover:bg-gray-50"
                    }`}
                  >
                    <div className="flex flex-col items-center gap-3">
                      <div className={`w-12 h-12 rounded-2xl flex items-center justify-center ${dragging ? "bg-brand-100" : "bg-gray-100"}`}>
                        <Upload size={22} className={dragging ? "text-brand-600" : "text-gray-400"} />
                      </div>
                      <div>
                        <p className="text-sm font-600 text-gray-700">
                          {dragging ? "Drop your image here" : "Click or drag to upload"}
                        </p>
                        <p className="text-xs text-gray-400 mt-0.5">JPG, PNG, or WebP · Max 5 MB</p>
                      </div>
                    </div>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); }}
                    />
                  </div>
                ) : (
                  <div className="relative rounded-2xl overflow-hidden border border-gray-200 bg-gray-50">
                    <img src={previewUrl} alt="Payment proof preview" className="w-full max-h-52 object-contain" />
                    <div className="absolute top-2 right-2 flex gap-1.5">
                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        className="flex items-center gap-1.5 bg-white/90 backdrop-blur-sm text-gray-700 text-xs font-600 px-2.5 py-1.5 rounded-lg shadow-sm border border-gray-200 hover:bg-white transition-colors"
                      >
                        <FileImage size={12} /> Change
                      </button>
                      <button
                        type="button"
                        onClick={() => { setPaymentProof(null); setPreviewUrl(null); }}
                        className="flex items-center gap-1 bg-white/90 backdrop-blur-sm text-danger text-xs font-600 px-2.5 py-1.5 rounded-lg shadow-sm border border-danger/20 hover:bg-white transition-colors"
                      >
                        <X size={12} /> Remove
                      </button>
                    </div>
                    <div className="px-4 py-3 flex items-center gap-2.5 border-t border-gray-200 bg-white">
                      <div className="w-7 h-7 rounded-lg bg-green-50 flex items-center justify-center flex-shrink-0">
                        <ImageIcon size={13} className="text-green-600" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-xs font-600 text-gray-900 truncate">{paymentProof?.name}</p>
                        <p className="text-[10px] text-gray-400">{paymentProof ? (paymentProof.size / 1024).toFixed(0) + " KB" : ""}</p>
                      </div>
                      <CheckCircle2 size={15} className="text-success flex-shrink-0" />
                    </div>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFile(f); }}
                    />
                  </div>
                )}

                <p className="text-xs text-gray-400 bg-gray-50 rounded-xl p-3 leading-relaxed">
                  Admin will review your payment proof before approving your account. Make sure the amount, date, and recipient are clearly visible.
                </p>

                {submitError && (
                  <div className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-xl px-4 py-3">
                    {submitError}
                  </div>
                )}

                <div className="flex gap-3">
                  <button type="button" onClick={() => setStep(2)} disabled={submitting} className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors">
                    Back
                  </button>
                  <button
                    type="submit"
                    disabled={!paymentProof || submitting}
                    className="flex-1 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors"
                  >
                    {submitting ? "Submitting…" : "Submit registration"}
                  </button>
                </div>
              </div>
            )}
          </form>
        </div>

        <p className="text-center text-sm mt-6" style={{ color: "rgba(255,255,255,0.65)" }}>
          Already have an account?{" "}
          <Link to="/login" className="text-white font-600 underline underline-offset-2">Sign in</Link>
        </p>
      </div>
      </div>
    </div>
  );
}
