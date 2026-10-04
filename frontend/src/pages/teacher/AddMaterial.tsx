import { useState, useRef, useEffect } from "react";
import { useNavigate, useLocation } from "react-router";
import { ArrowLeft, Upload, FileText, CheckCircle2, X, AlertCircle, School } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbClass { id: string; name: string; description: string | null; }
interface DbChapter { id: string; number: string; title: string; sort_order: number; }

type Step = 1 | 2 | 3 | 4;

const MAX_SIZE = 20 * 1024 * 1024; // 20 MB

function fmt(bytes: number) {
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function AddMaterial() {
  const { user } = useApp();
  const navigate = useNavigate();
  const location = useLocation();
  const preselectedClass = location.state as { classId?: string; className?: string } | null;

  const [step, setStep] = useState<Step>(preselectedClass?.classId ? 2 : 1);

  // Data from Supabase
  const [classes, setClasses] = useState<DbClass[]>([]);
  const [chapters, setChapters] = useState<DbChapter[]>([]);
  const [loadingClasses, setLoadingClasses] = useState(true);

  // Wizard selections
  const [selectedClass, setSelectedClass] = useState(preselectedClass?.classId ?? "");
  const [selectedChapter, setSelectedChapter] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");

  // File state — holds the actual File object for upload
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState("");
  const [success, setSuccess] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  // ── Fetch classes and chapters from Supabase ────────────────────────────────
  useEffect(() => {
    if (!user?.id) return;
    setLoadingClasses(true);
    supabase
      .from("classes")
      .select("id, name, description")
      .eq("teacher_id", user.id)
      .order("name")
      .then(({ data, error }) => {
        if (!error) setClasses(data ?? []);
        setLoadingClasses(false);
      });

    supabase
      .from("chapters")
      .select("id, number, title, sort_order")
      .order("sort_order")
      .then(({ data, error }) => {
        if (!error) setChapters(data ?? []);
      });
  }, [user?.id]);

  // ── File validation ─────────────────────────────────────────────────────────
  function handleFile(f: File | null) {
    setFileError("");
    if (!f) return;
    if (f.type !== "application/pdf") { setFileError("Please upload a PDF file."); return; }
    if (f.size > MAX_SIZE) { setFileError("File is too large. Maximum size is 20 MB."); return; }
    setFile(f);
  }

  // ── Upload to Supabase Storage + insert materials row ───────────────────────
  async function handleUpload() {
    if (!file || !user?.id || !selectedClass || !selectedChapter) return;
    setUploading(true);
    setUploadProgress(0);
    setUploadError("");

    try {
      // 1. Generate a unique storage path: materials/<uuid>/<filename>
      const ext = file.name.split(".").pop() ?? "pdf";
      const storagePath = `${crypto.randomUUID()}.${ext}`;

      // 2. Upload to the 'materials' Storage bucket
      const { error: storageError } = await supabase.storage
        .from("materials")
        .upload(storagePath, file, {
          contentType: "application/pdf",
          upsert: false,
        });

      if (storageError) {
        throw new Error(storageError.message ?? "Storage upload failed.");
      }

      setUploadProgress(70);

      // 3. Store the object path (not the public URL) in file_url.
      // The backend's extract_storage_path() handles both old full URLs
      // and new plain paths when generating signed URLs.
      const fileUrl = storagePath;
      setUploadProgress(85);

      // 4. Insert the materials row
      // Fields mapped exactly to the schema:
      //   chapter_id, class_id, title, description, file_name, file_size_bytes, file_url, added_by
      const { error: insertError } = await supabase.from("materials").insert({
        chapter_id: selectedChapter,
        class_id: selectedClass,
        title: title.trim(),
        description: description.trim() || null,
        file_name: file.name,
        file_size_bytes: file.size,
        file_url: fileUrl,
        added_by: user.id,
      });

      if (insertError) {
        // Roll back: remove the uploaded file
        await supabase.storage.from("materials").remove([storagePath]);
        throw new Error(insertError.message ?? "Failed to save material record.");
      }

      setUploadProgress(100);
      setSuccess(true);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Upload failed. Please try again.";
      console.error("AddMaterial upload error:", err);
      setUploadError(msg);
      setUploading(false);
    }
  }

  // ── Derived helpers ─────────────────────────────────────────────────────────
  const cls = classes.find((c) => c.id === selectedClass)
    ?? (preselectedClass?.classId
      ? { id: preselectedClass.classId, name: preselectedClass.className ?? "", description: null }
      : undefined);
  const chapter = chapters.find((c) => c.id === selectedChapter);

  const stepLabels: Record<number, string> = {
    1: "Choose Class",
    2: "Choose Chapter",
    3: "Information",
    4: "Upload PDF",
  };

  // ── Success screen ──────────────────────────────────────────────────────────
  if (success) {
    return (
      <div className="p-6 lg:p-8 max-w-md mx-auto">
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center">
          <div className="w-16 h-16 rounded-2xl bg-success-bg flex items-center justify-center mx-auto mb-5">
            <CheckCircle2 size={32} className="text-success" />
          </div>
          <h2 className="text-xl font-800 text-gray-900 mb-1">Material uploaded successfully</h2>
          <p className="text-sm text-gray-500 mb-6 leading-relaxed">
            <strong>{title}</strong> is now available in <strong>{chapter?.title}</strong>.
          </p>
          <div className="bg-gray-50 rounded-xl p-4 text-left text-sm space-y-2 mb-6">
            <div className="flex justify-between">
              <span className="text-gray-500">Class</span>
              <span className="font-500 text-gray-900">{cls?.name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">Chapter</span>
              <span className="font-500 text-gray-900">{chapter?.title}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">File</span>
              <span className="font-500 text-gray-900">{file?.name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">Size</span>
              <span className="font-500 text-gray-900">{fmt(file?.size ?? 0)}</span>
            </div>
          </div>
          <div className="space-y-3">
            <button
              onClick={() => navigate("/teacher/materials")}
              className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors"
            >
              Back to Materials
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ── Wizard ──────────────────────────────────────────────────────────────────
  return (
    <div className="p-6 lg:p-8 max-w-xl mx-auto">
      <button
        onClick={() => navigate("/teacher/materials")}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 mb-6"
      >
        <ArrowLeft size={16} /> Back to Materials
      </button>

      <h1 className="text-2xl font-800 text-gray-900 mb-6">Add Material</h1>

      {/* Step indicator — hide Step 1 when class was pre-selected */}
      <div className="flex items-center gap-1.5 mb-8 overflow-x-auto pb-1">
        {([1, 2, 3, 4] as Step[])
          .filter((s) => !(preselectedClass?.classId && s === 1))
          .map((s, _idx, arr) => {
            const displayNum = preselectedClass?.classId ? s - 1 : s;
            const last = arr[arr.length - 1];
            return (
              <div key={s} className="flex items-center gap-1.5 flex-shrink-0">
                <div
                  className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-700 transition-colors ${
                    step >= s ? "bg-brand-600 text-white" : "bg-gray-200 text-gray-400"
                  }`}
                >
                  {step > s ? "✓" : displayNum}
                </div>
                <span
                  className={`text-xs font-500 hidden sm:block ${step >= s ? "text-brand-600" : "text-gray-400"}`}
                >
                  {stepLabels[s]}
                </span>
                {s < last && (
                  <div className={`w-6 h-0.5 rounded transition-colors ${step > s ? "bg-brand-600" : "bg-gray-200"}`} />
                )}
              </div>
            );
          })}
      </div>

      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">

        {/* Step 1: Choose Class */}
        {step === 1 && (
          <div className="space-y-4">
            <h2 className="font-700 text-gray-900 mb-4">Choose a class</h2>
            {loadingClasses ? (
              <div className="space-y-2.5">
                {[0, 1].map((i) => (
                  <div key={i} className="h-16 bg-gray-50 rounded-xl animate-pulse" />
                ))}
              </div>
            ) : (
              <div className="space-y-2.5">
                {classes.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setSelectedClass(c.id)}
                    className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                      selectedClass === c.id
                        ? "border-brand-600 bg-brand-50"
                        : "border-gray-200 hover:border-brand-300"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <div
                        className={`w-8 h-8 rounded-xl flex items-center justify-center ${
                          selectedClass === c.id ? "bg-brand-600" : "bg-gray-100"
                        }`}
                      >
                        <School size={15} className={selectedClass === c.id ? "text-white" : "text-gray-400"} />
                      </div>
                      <div>
                        <p className={`font-700 text-sm ${selectedClass === c.id ? "text-brand-700" : "text-gray-900"}`}>
                          {c.name}
                        </p>
                        <p className="text-xs text-gray-500 mt-0.5">{c.description}</p>
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            )}
            <button
              onClick={() => setStep(2)}
              disabled={!selectedClass || loadingClasses}
              className="w-full bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors mt-4"
            >
              Continue
            </button>
          </div>
        )}

        {/* Step 2: Choose Chapter */}
        {step === 2 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 mb-4">
              <h2 className="font-700 text-gray-900">Choose a chapter</h2>
              <span className="text-xs text-gray-400">for {cls?.name}</span>
            </div>
            <div className="space-y-2.5">
              {chapters.length === 0 ? (
                <p className="text-sm text-gray-400 text-center py-6">
                  No chapters found. Chapters must be created by an Admin first.
                </p>
              ) : (
                chapters.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setSelectedChapter(c.id)}
                    className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                      selectedChapter === c.id
                        ? "border-brand-600 bg-brand-50"
                        : "border-gray-200 hover:border-brand-300"
                    }`}
                  >
                    <p className={`font-700 text-sm ${selectedChapter === c.id ? "text-brand-700" : "text-gray-900"}`}>
                      Chapter {c.number} — {c.title}
                    </p>
                  </button>
                ))
              )}
            </div>
            <div className="flex gap-3 mt-4">
              <button
                onClick={() => (preselectedClass?.classId ? navigate("/teacher/materials") : setStep(1))}
                className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 transition-colors"
              >
                Back
              </button>
              <button
                onClick={() => setStep(3)}
                disabled={!selectedChapter}
                className="flex-1 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors"
              >
                Continue
              </button>
            </div>
          </div>
        )}

        {/* Step 3: Material information */}
        {step === 3 && (
          <div className="space-y-4">
            <div className="flex items-center gap-2 mb-4">
              <h2 className="font-700 text-gray-900">Material information</h2>
              <span className="text-xs text-gray-400">{cls?.name} · {chapter?.title}</span>
            </div>
            <div>
              <label className="block text-sm font-500 text-gray-700 mb-1.5">Material title *</label>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Daily Conversation"
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all"
              />
            </div>
            <div>
              <label className="block text-sm font-500 text-gray-700 mb-1.5">Description</label>
              <textarea
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={3}
                placeholder="Short description of this material..."
                className="w-full px-3.5 py-2.5 border border-gray-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 transition-all resize-none"
              />
            </div>
            <div className="flex gap-3 mt-2">
              <button
                onClick={() => setStep(2)}
                className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 transition-colors"
              >
                Back
              </button>
              <button
                onClick={() => setStep(4)}
                disabled={!title.trim()}
                className="flex-1 bg-brand-600 text-white py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors"
              >
                Continue
              </button>
            </div>
          </div>
        )}

        {/* Step 4: Upload PDF */}
        {step === 4 && (
          <div className="space-y-4">
            <h2 className="font-700 text-gray-900 mb-4">Upload PDF</h2>

            {!file ? (
              <div
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => { e.preventDefault(); setDragging(false); handleFile(e.dataTransfer.files[0]); }}
                onClick={() => inputRef.current?.click()}
                className={`border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all ${
                  dragging
                    ? "border-brand-500 bg-brand-50"
                    : "border-gray-200 hover:border-brand-300 hover:bg-gray-50"
                }`}
              >
                <Upload size={32} className="text-gray-300 mx-auto mb-3" />
                <p className="font-600 text-gray-700 mb-1">Drop your PDF here</p>
                <p className="text-sm text-gray-400 mb-3">or</p>
                <span className="inline-block bg-brand-600 text-white text-sm font-600 px-4 py-2 rounded-xl">
                  Browse Files
                </span>
                <p className="text-xs text-gray-400 mt-4">PDF only · Maximum 20 MB</p>
                <input
                  ref={inputRef}
                  type="file"
                  accept=".pdf,application/pdf"
                  className="hidden"
                  onChange={(e) => handleFile(e.target.files?.[0] ?? null)}
                />
              </div>
            ) : (
              <div className="border-2 border-success/30 bg-success-bg rounded-2xl p-5">
                <div className="flex items-center gap-3">
                  <FileText size={24} className="text-success flex-shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="font-600 text-gray-900 truncate">{file.name}</p>
                    <p className="text-sm text-gray-500">{fmt(file.size)}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <CheckCircle2 size={18} className="text-success" />
                    {!uploading && (
                      <button onClick={() => { setFile(null); setUploadError(""); }} className="text-gray-400 hover:text-gray-600">
                        <X size={16} />
                      </button>
                    )}
                  </div>
                </div>
                {uploading && (
                  <div className="mt-4">
                    <div className="flex items-center justify-between text-xs mb-1.5">
                      <span className="text-gray-500">Uploading...</span>
                      <span className="font-600 text-gray-700">{uploadProgress}%</span>
                    </div>
                    <div className="h-2 bg-gray-200 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-success rounded-full transition-all duration-300"
                        style={{ width: `${uploadProgress}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}

            {fileError && (
              <div className="flex items-center gap-2 bg-danger-bg border border-danger/20 text-danger text-sm rounded-xl px-4 py-3">
                <AlertCircle size={15} /> {fileError}
              </div>
            )}

            {uploadError && (
              <div className="flex items-center gap-2 bg-danger-bg border border-danger/20 text-danger text-sm rounded-xl px-4 py-3">
                <AlertCircle size={15} /> {uploadError}
              </div>
            )}

            <div className="flex gap-3 mt-2">
              <button
                onClick={() => setStep(3)}
                disabled={uploading}
                className="flex-1 bg-gray-100 text-gray-700 py-2.5 rounded-xl font-500 text-sm hover:bg-gray-200 disabled:opacity-50 transition-colors"
              >
                Back
              </button>
              <button
                onClick={handleUpload}
                disabled={!file || uploading}
                className="flex-1 bg-brand-600 text-white py-2.5 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-40 transition-colors flex items-center justify-center gap-2"
              >
                <Upload size={15} />
                {uploading ? "Uploading..." : "Upload Material"}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
