import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import { ChevronRight, BookOpen, FileText } from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbChapter {
  id: string;
  number: string;
  title: string;
  description: string | null;
  sort_order: number;
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function ChooseChapter() {
  const { user } = useApp();
  const navigate = useNavigate();

  const [chapters, setChapters] = useState<DbChapter[]>([]);
  // count of accessible materials per chapter id
  const [matCountByChapter, setMatCountByChapter] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user?.id) return;

    async function load() {
      setLoading(true);

      // 1. Get all chapters (global, not class-scoped)
      const { data: chapRows, error: chapError } = await supabase
        .from("chapters")
        .select("id, number, title, description, sort_order")
        .order("sort_order");

      if (chapError || !chapRows) {
        console.error("ChooseChapter: failed to load chapters:", chapError);
        setLoading(false);
        return;
      }
      setChapters(chapRows);

      // 2. Get the student's enrolled class ids
      const { data: enrollments, error: enrollError } = await supabase
        .from("class_students")
        .select("class_id")
        .eq("student_id", user!.id);

      if (enrollError || !enrollments || enrollments.length === 0) {
        // No enrollments → no accessible materials (counts all 0)
        setMatCountByChapter({});
        setLoading(false);
        return;
      }

      const classIds = enrollments.map((e) => e.class_id);

      // 3. Get chapter_id for all accessible materials (class_id in student's enrolled classes)
      //    Only select chapter_id — we just need the count per chapter.
      const { data: matRows, error: matError } = await supabase
        .from("materials")
        .select("chapter_id")
        .in("class_id", classIds);

      if (matError || !matRows) {
        console.error("ChooseChapter: failed to load material counts:", matError);
        setLoading(false);
        return;
      }

      // Aggregate count by chapter_id
      const counts: Record<string, number> = {};
      for (const row of matRows) {
        counts[row.chapter_id] = (counts[row.chapter_id] ?? 0) + 1;
      }
      setMatCountByChapter(counts);
      setLoading(false);
    }

    load();
  }, [user?.id]);

  // ── Render ───────────────────────────────────────────────────────────────────

  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="mb-8">
        <p className="text-xs text-gray-400 font-500 mb-1">Practice</p>
        <h1 className="text-2xl font-800 text-gray-900">Choose a Chapter</h1>
        <p className="text-gray-500 mt-1">Select any chapter to begin practicing.</p>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="bg-white border border-gray-100 rounded-2xl p-5 animate-pulse">
              <div className="h-10 w-10 bg-gray-100 rounded-xl mb-3" />
              <div className="h-3 bg-gray-100 rounded w-1/4 mb-2" />
              <div className="h-5 bg-gray-100 rounded w-3/4 mb-2" />
              <div className="h-3 bg-gray-100 rounded w-full mb-4" />
              <div className="h-3 bg-gray-100 rounded w-1/3" />
            </div>
          ))}
        </div>
      ) : chapters.length === 0 ? (
        <div className="bg-white rounded-2xl border border-gray-100 p-12 text-center">
          <BookOpen size={40} className="text-gray-200 mx-auto mb-3" />
          <p className="font-600 text-gray-500">No chapters available yet.</p>
          <p className="text-sm text-gray-400 mt-1">Chapters will appear here once they are created.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {chapters.map((ch) => {
            const matCount = matCountByChapter[ch.id] ?? 0;
            return (
              <button
                key={ch.id}
                onClick={() => navigate(`/student/practice/${ch.id}`)}
                className="bg-white border border-gray-100 rounded-2xl p-5 text-left hover:border-brand-200 hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 group"
              >
                <div className="flex items-start justify-between mb-3">
                  <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
                    <BookOpen size={18} className="text-brand-600" />
                  </div>
                  <ChevronRight size={18} className="text-gray-300 group-hover:text-brand-500 transition-colors" />
                </div>
                <p className="text-xs font-600 text-gray-400 uppercase tracking-wide mb-1">Chapter {ch.number}</p>
                <p className="text-base font-700 text-gray-900 mb-1.5">{ch.title}</p>
                <p className="text-sm text-gray-500 leading-relaxed mb-4">{ch.description}</p>
                <div className="flex items-center gap-1.5 text-xs text-gray-400">
                  <FileText size={13} />
                  {/* Accessible material count for this student's enrolled class(es) */}
                  <span>{matCount} {matCount === 1 ? "material" : "materials"}</span>
                </div>
              </button>
            );
          })}
        </div>
      )}

      <div className="mt-8 bg-brand-50 border border-brand-100 rounded-2xl p-4">
        <p className="text-sm text-brand-700 font-500">
          <span className="font-700">All chapters are available.</span>{" "}
          You can practice any chapter regardless of order — there are no locked levels or completion requirements.
        </p>
      </div>
    </div>
  );
}
