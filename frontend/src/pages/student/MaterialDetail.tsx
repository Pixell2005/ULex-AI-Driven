import { listChapters } from "../../lib/chapters";
import { useState, useEffect } from "react";
import { useNavigate, useParams, Link } from "react-router";
import {
  FileText, ChevronRight, HardDrive, ArrowLeft,
  Headphones, Mic, BookOpen, PenLine,
} from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { getMaterialDownloadUrl } from "../../lib/backend";

// ── Skill definitions (unchanged from original) ───────────────────────────────

const skills = [
  {
    key: "listening", label: "Listening", icon: Headphones,
    desc: "Understand spoken English from this material.",
    color: "border-listen/30 hover:border-listen/60", bg: "bg-listen-bg", text: "text-listen",
    selectedBg: "bg-listen", selectedText: "text-white", selectedBorder: "border-listen",
  },
  {
    key: "speaking", label: "Speaking", icon: Mic,
    desc: "Practice expressing your ideas verbally.",
    color: "border-speak/30 hover:border-speak/60", bg: "bg-speak-bg", text: "text-speak",
    selectedBg: "bg-speak", selectedText: "text-white", selectedBorder: "border-speak",
  },
  {
    key: "reading", label: "Reading", icon: BookOpen,
    desc: "Build reading comprehension from this material.",
    color: "border-read/30 hover:border-read/60", bg: "bg-read-bg", text: "text-read",
    selectedBg: "bg-read", selectedText: "text-white", selectedBorder: "border-read",
  },
  {
    key: "writing", label: "Writing", icon: PenLine,
    desc: "Develop written responses based on this material.",
    color: "border-write/30 hover:border-write/60", bg: "bg-write-bg", text: "text-write",
    selectedBg: "bg-write", selectedText: "text-white", selectedBorder: "border-write",
  },
];

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbChapter { id: string; number: string; title: string; }

interface DbMaterial {
  id: string;
  title: string;
  description: string | null;
  file_name: string;
  file_size_bytes: number | null;
  file_url: string;
  created_at: string;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function fmtBytes(bytes: number | null) {
  if (!bytes) return "—";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function MaterialDetail() {
  const { chapterId, materialId } = useParams<{ chapterId: string; materialId: string }>();
  const navigate = useNavigate();
  const { user } = useApp();

  const [selectedSkill, setSelectedSkill] = useState<string | null>(null);
  const [chapter, setChapter] = useState<DbChapter | null>(null);
  const [mat, setMat] = useState<DbMaterial | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    if (!user?.id || !chapterId || !materialId) return;

    let active = true;
    async function load() {
      setLoading(true); setNotFound(false); setLoadError(""); setChapter(null); setMat(null); setSelectedSkill(null);
      try {

      // 1. Fetch the chapter (for breadcrumb / header)
      const chapterRows = await listChapters();
      if (!active) return;
      const ch = chapterRows.find(row => row.id === chapterId);
      if (!ch) { setNotFound(true); setLoading(false); return; }
      setChapter(ch);

      // 2. Get student's enrolled class ids for access check
      const { data: enrollments, error: enrollError } = await supabase
        .from("class_students")
        .select("class_id, classes!inner(status)")
        .eq("student_id", user!.id)
        .eq("classes.status", "Active");

      if (!active) return;
      if (enrollError) throw new Error("enrollments");
      const classIds = (enrollments ?? []).map((e) => e.class_id);

      // 3. Fetch the specific material, enforcing class access:
      //    material must belong to a class the student is enrolled in.
      let query = supabase
        .from("materials")
        .select("id, title, description, file_name, file_size_bytes, file_url, created_at, class_chapters!materials_class_chapter_fk!inner(archived_at)")
        .eq("id", materialId!)
        .eq("chapter_id", chapterId!)
        .is("archived_at", null)
        .is("class_chapters.archived_at", null);

      if (classIds.length > 0) {
        query = query.in("class_id", classIds);
      } else {
        // Student not enrolled in any class → no accessible materials
        setNotFound(true);
        setLoading(false);
        return;
      }

      const { data: matRow, error: matError } = await query.maybeSingle();

      if (!active) return;
      if (matError) throw new Error("materials");
      if (!matRow) {
        setNotFound(true);
        setLoading(false);
        return;
      }

      setMat(matRow);
      setLoading(false);
      } catch { if (!active) return; setLoadError("Could not load chapter or materials. Please refresh."); setLoading(false); }
    }

    load();
    return () => { active = false; };
  }, [user?.id, chapterId, materialId]);

  // ── Handlers ─────────────────────────────────────────────────────────────────

  function handleStartPractice() {
    if (!selectedSkill || !chapter || !mat) return;
    navigate(
      `/student/practice/${chapterId}/${materialId}/generate`,
      { state: { skill: selectedSkill, chapterTitle: chapter.title, materialTitle: mat.title } }
    );
  }

  // ── States ────────────────────────────────────────────────────────────────────

  if (!loading && notFound) {
    return (
      <div className="p-8 text-center text-gray-500">
        Material not found.{" "}
        <Link to="/student/practice" className="text-brand-600 underline">Go back</Link>
      </div>
    );
  }

  if (loadError) return <p role="alert" className="p-8 text-danger">{loadError}</p>;

  if (loading) {
    return (
      <div className="p-6 lg:p-8 max-w-3xl mx-auto animate-pulse">
        <div className="h-3 bg-gray-100 rounded w-1/4 mb-6" />
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 mb-6">
          <div className="flex gap-4">
            <div className="w-12 h-12 bg-gray-100 rounded-xl flex-shrink-0" />
            <div className="flex-1">
              <div className="h-3 bg-gray-100 rounded w-1/4 mb-2" />
              <div className="h-6 bg-gray-100 rounded w-3/4 mb-3" />
              <div className="h-4 bg-gray-100 rounded w-full mb-2" />
              <div className="h-3 bg-gray-100 rounded w-1/3" />
            </div>
          </div>
          <div className="h-32 bg-gray-50 rounded-xl mt-5" />
        </div>
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
          <div className="h-5 bg-gray-100 rounded w-1/4 mb-4" />
          <div className="grid grid-cols-2 gap-3">
            {[0, 1, 2, 3].map((i) => <div key={i} className="h-20 bg-gray-50 rounded-xl" />)}
          </div>
        </div>
      </div>
    );
  }

  // ── Normal render (mat and chapter are loaded) ────────────────────────────────

  return (
    <div className="p-6 lg:p-8 max-w-3xl mx-auto">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-xs text-gray-400 mb-6">
        <Link to="/student/practice" className="hover:text-brand-600">Practice</Link>
        <ChevronRight size={12} />
        <Link to={`/student/practice/${chapterId}`} className="hover:text-brand-600">
          Chapter {chapter!.number}
        </Link>
        <ChevronRight size={12} />
        <span className="text-gray-700">{mat!.title}</span>
      </div>

      <button
        onClick={() => navigate(`/student/practice/${chapterId}`)}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 mb-6"
      >
        <ArrowLeft size={16} /> Back to materials
      </button>

      {/* Material info */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 mb-6">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-xl bg-red-50 flex items-center justify-center flex-shrink-0">
            <FileText size={22} className="text-red-500" />
          </div>
          <div className="flex-1">
            <p className="text-xs text-gray-400 font-500 mb-0.5">
              Chapter {chapter!.number} · {chapter!.title}
            </p>
            <h1 className="text-xl font-800 text-gray-900 mb-2">{mat!.title}</h1>
            <p className="text-sm text-gray-600 leading-relaxed mb-4">{mat!.description}</p>
            <div className="flex items-center gap-4 text-xs text-gray-400 border-t border-gray-100 pt-3">
              {/* file_size_bytes formatted as MB — replaces mock mat.fileSize string */}
              <span className="flex items-center gap-1.5">
                <HardDrive size={12} />{fmtBytes(mat!.file_size_bytes)}
              </span>
              {/* file_name — replaces mock mat.fileName */}
              <span>{mat!.file_name}</span>
              {/* created_at formatted as date — replaces mock mat.added string */}
              <span>Added {fmtDate(mat!.created_at)}</span>
            </div>
          </div>
        </div>

        {/* PDF viewer: opens a signed URL (private Supabase Storage) in a new tab. */}
        <div className="mt-5 bg-gray-50 border border-gray-100 rounded-xl p-8 text-center">
          <FileText size={36} className="text-gray-300 mx-auto mb-2" />
          <p className="text-sm text-gray-400 font-500">PDF Preview</p>
          <p className="text-xs text-gray-400 mt-1">
            {mat!.file_name} · {fmtBytes(mat!.file_size_bytes)}
          </p>
          <button
            onClick={async () => {
              try {
                const url = await getMaterialDownloadUrl(mat!.id);
                window.open(url, "_blank", "noopener,noreferrer");
              } catch (err) {
                console.error("ULex MaterialDetail: request event");
                alert("Could not open document. Please try again.");
              }
            }}
            className="mt-3 inline-block text-sm text-brand-600 font-500 hover:text-brand-700 underline-offset-2 hover:underline cursor-pointer"
          >
            View full document
          </button>
        </div>
      </div>

      {/* Practice section */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div className="mb-5">
          <h2 className="text-base font-700 text-gray-900 mb-1">Ready to practice?</h2>
          <p className="text-sm text-gray-500">
            This material will be used as context for your personalized practice.
          </p>
        </div>

        {/* Level badge — user.level comes from profiles.cefr_level via AppContext */}
        <div className="flex items-center gap-2 bg-gray-50 rounded-xl px-4 py-3 mb-5">
          <div>
            <p className="text-xs font-600 text-gray-400 uppercase tracking-wide">Your level</p>
            <p className="font-700 text-gray-900">{user?.level ?? "—"}</p>
          </div>
          <p className="ml-auto text-xs text-gray-400">Your practice will adapt to this level</p>
        </div>

        <h3 className="text-sm font-700 text-gray-900 mb-3">Choose a skill</h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-6">
          {skills.map(({ key, label, icon: Icon, desc, bg, text, selectedBg, selectedText, selectedBorder, color }) => {
            const isSelected = selectedSkill === key;
            return (
              <button
                key={key}
                onClick={() => setSelectedSkill(key)}
                className={`p-4 rounded-xl border-2 text-left transition-all duration-150 ${
                  isSelected
                    ? `${selectedBg} ${selectedText} ${selectedBorder} shadow-sm`
                    : `bg-white border-gray-200 ${color}`
                }`}
              >
                <div className="flex items-center gap-3">
                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${isSelected ? "bg-white/20" : bg}`}>
                    <Icon size={16} className={isSelected ? "text-white" : text} />
                  </div>
                  <div>
                    <p className={`font-700 text-sm ${isSelected ? "text-white" : "text-gray-900"}`}>{label}</p>
                    <p className={`text-xs leading-relaxed ${isSelected ? "text-white/80" : "text-gray-500"}`}>{desc}</p>
                  </div>
                </div>
              </button>
            );
          })}
        </div>

        <button
          onClick={handleStartPractice}
          disabled={!selectedSkill}
          className="w-full bg-brand-600 text-white py-3 rounded-xl font-700 text-sm hover:bg-brand-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {selectedSkill
            ? `Generate ${selectedSkill.charAt(0).toUpperCase() + selectedSkill.slice(1)} Practice`
            : "Select a skill to continue"}
        </button>
      </div>
    </div>
  );
}
