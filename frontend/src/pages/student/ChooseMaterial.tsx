import { listChapters } from "../../lib/chapters";
import { useState, useEffect } from "react";
import { useNavigate, useParams, Link } from "react-router";
import { FileText, ChevronRight, HardDrive, ArrowLeft } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbChapter {
  id: string;
  number: string;
  title: string;
  description: string | null;
}

interface DbMaterial {
  id: string;
  title: string;
  description: string | null;
  file_name: string;
  file_size_bytes: number | null;
  file_url: string;
  created_at: string;
}

// ── Helper ────────────────────────────────────────────────────────────────────

function fmtBytes(bytes: number | null) {
  if (!bytes) return "—";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function ChooseMaterial() {
  const { chapterId } = useParams<{ chapterId: string }>();
  const { user } = useApp();
  const navigate = useNavigate();

  const [chapter, setChapter] = useState<DbChapter | null>(null);
  const [mats, setMats] = useState<DbMaterial[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    if (!user?.id || !chapterId) return;

    let active = true;
    async function load() {
      setLoading(true); setNotFound(false); setLoadError(""); setChapter(null); setMats([]);
      try {

      // 1. Fetch the specific chapter
      const chapterRows = await listChapters();
      if (!active) return;
      const ch = chapterRows.find(row => row.id === chapterId);
      if (!ch) { setNotFound(true); setLoading(false); return; }
      setChapter(ch);

      // 2. Get the student's enrolled class ids
      const { data: enrollments, error: enrollError } = await supabase
        .from("class_students")
        .select("class_id, classes!inner(status)")
        .eq("student_id", user!.id)
        .eq("classes.status", "Active");

      if (!active) return;
      if (enrollError) throw new Error("enrollments");
      if (!enrollments || enrollments.length === 0) {
        // Not enrolled in any class → no accessible materials
        setMats([]);
        setLoading(false);
        return;
      }

      const classIds = enrollments.map((e) => e.class_id);

      // 3. Fetch materials for this chapter that belong to the student's class(es)
      //    Access rule: material.class_id must be in the student's enrolled class_ids.
      //    Every materials row has class_id NOT NULL (enforced by schema).
      const { data: matRows, error: matError } = await supabase
        .from("materials")
        .select("id, title, description, file_name, file_size_bytes, file_url, created_at, class_chapters!materials_class_chapter_fk!inner(archived_at)")
        .eq("chapter_id", chapterId!)
        .is("archived_at", null)
        .is("class_chapters.archived_at", null)
        .in("class_id", classIds)
        .order("created_at");

      if (!active) return;
      if (matError) throw new Error("materials");
      setMats(matRows ?? []);

      setLoading(false);
      } catch { if (!active) return; setLoadError("Could not load chapter or materials. Please refresh."); setLoading(false); }
    }

    load();
    return () => { active = false; };
  }, [user?.id, chapterId]);

  // ── Not found state ─────────────────────────────────────────────────────────

  if (loadError) return <p role="alert" className="p-8 text-danger">{loadError}</p>;

  if (!loading && notFound) {
    return (
      <div className="p-8 text-center text-gray-500">
        Chapter not found. <Link to="/student/practice" className="text-brand-600 underline">Go back</Link>
      </div>
    );
  }

  // ── Render ───────────────────────────────────────────────────────────────────

  return (
    <div className="p-6 lg:p-8 max-w-3xl mx-auto">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-xs text-gray-400 mb-6">
        <Link to="/student/practice" className="hover:text-brand-600 transition-colors">Practice</Link>
        <ChevronRight size={12} />
        <span className="text-gray-700">
          {loading ? "…" : `Chapter ${chapter?.number}`}
        </span>
      </div>

      <button
        onClick={() => navigate("/student/practice")}
        className="flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700 mb-6"
      >
        <ArrowLeft size={16} /> Back to chapters
      </button>

      {loading ? (
        <div className="animate-pulse">
          <div className="h-3 bg-gray-100 rounded w-1/6 mb-2" />
          <div className="h-8 bg-gray-100 rounded w-2/3 mb-3" />
          <div className="h-4 bg-gray-100 rounded w-full mb-8" />
          <div className="space-y-3">
            {[0, 1].map((i) => (
              <div key={i} className="bg-white border border-gray-100 rounded-2xl p-5 flex gap-4">
                <div className="w-10 h-10 bg-gray-100 rounded-xl flex-shrink-0" />
                <div className="flex-1">
                  <div className="h-4 bg-gray-100 rounded w-1/2 mb-2" />
                  <div className="h-3 bg-gray-100 rounded w-full mb-2" />
                  <div className="h-3 bg-gray-100 rounded w-1/3" />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <>
          <div className="mb-8">
            <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-1">
              Chapter {chapter?.number}
            </p>
            <h1 className="text-2xl font-800 text-gray-900">{chapter?.title}</h1>
            <p className="text-gray-500 mt-1.5">{chapter?.description}</p>
          </div>

          <div className="mb-4">
            <h2 className="text-base font-700 text-gray-900">Learning Materials</h2>
            <p className="text-sm text-gray-500 mt-0.5">Select a material to begin your practice session.</p>
          </div>

          {mats.length === 0 ? (
            <div className="bg-white rounded-2xl border border-gray-100 p-12 text-center">
              <FileText size={40} className="text-gray-200 mx-auto mb-3" />
              <p className="font-600 text-gray-500">No materials yet</p>
              <p className="text-sm text-gray-400 mt-1">
                No materials available in this chapter.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {mats.map((mat) => (
                <button
                  key={mat.id}
                  onClick={() => navigate(`/student/practice/${chapterId}/${mat.id}`)}
                  className="w-full bg-white border border-gray-100 rounded-2xl p-5 text-left hover:border-brand-200 hover:shadow-md transition-all duration-200 group flex items-start gap-4"
                >
                  <div className="w-10 h-10 rounded-xl bg-red-50 flex items-center justify-center flex-shrink-0">
                    <FileText size={18} className="text-red-500" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-700 text-gray-900 mb-0.5">{mat.title}</p>
                    <p className="text-sm text-gray-500 mb-2 leading-relaxed">{mat.description}</p>
                    <div className="flex items-center gap-3 text-xs text-gray-400">
                      {/* file_size_bytes formatted as MB (replaces mock mat.fileSize string) */}
                      <span className="flex items-center gap-1">
                        <HardDrive size={11} />{fmtBytes(mat.file_size_bytes)}
                      </span>
                      {/* file_name replaces mock mat.fileName */}
                      <span>{mat.file_name}</span>
                    </div>
                  </div>
                  <ChevronRight size={18} className="text-gray-300 group-hover:text-brand-500 transition-colors flex-shrink-0 mt-1" />
                </button>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
