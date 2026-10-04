import { useState, useRef, useEffect, useCallback } from "react";
import { useNavigate } from "react-router";
import {
  Plus, FileText, HardDrive, MoreHorizontal, Trash2, Eye,
  School, ChevronDown, ArrowLeft, Check, RefreshCw,
} from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { getMaterialDownloadUrl } from "../../lib/backend";

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbClass {
  id: string;
  name: string;
  description: string | null;
  capacity: number;
}

interface DbChapter {
  id: string;
  number: string;
  title: string;
  sort_order: number;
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

// ── Helpers ───────────────────────────────────────────────────────────────────

function fmt(bytes: number | null) {
  if (!bytes) return "—";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function fmtDate(isoString: string) {
  return new Date(isoString).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

// ── Main page ─────────────────────────────────────────────────────────────────

export default function Materials() {
  const { user } = useApp();
  const navigate = useNavigate();

  const [classes, setClasses] = useState<DbClass[]>([]);
  const [chapters, setChapters] = useState<DbChapter[]>([]);
  // materials keyed by chapter_id
  const [materialsByChapter, setMaterialsByChapter] = useState<Record<string, DbMaterial[]>>({});

  const [loadingClasses, setLoadingClasses] = useState(true);
  const [loadingMaterials, setLoadingMaterials] = useState(false);

  const [selectedClassId, setSelectedClassId] = useState<string | null>(null);
  const [chapterFilter, setChapterFilter] = useState("all");
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [classDropdownOpen, setClassDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const selectedClass = classes.find((c) => c.id === selectedClassId);
  const filteredChapters =
    chapterFilter === "all" ? chapters : chapters.filter((c) => c.id === chapterFilter);

  // ── Close dropdown on outside click ─────────────────────────────────────────
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setClassDropdownOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  // ── Fetch teacher's classes ──────────────────────────────────────────────────
  useEffect(() => {
    if (!user?.id) return;
    setLoadingClasses(true);
    supabase
      .from("classes")
      .select("id, name, description, capacity")
      .eq("teacher_id", user.id)
      .order("name")
      .then(({ data, error }) => {
        if (!error) setClasses(data ?? []);
        setLoadingClasses(false);
      });
  }, [user?.id]);

  // ── Fetch chapters (global) ──────────────────────────────────────────────────
  useEffect(() => {
    supabase
      .from("chapters")
      .select("id, number, title, sort_order")
      .order("sort_order")
      .then(({ data, error }) => {
        if (!error) setChapters(data ?? []);
      });
  }, []);

  // ── Fetch materials for selected class ──────────────────────────────────────
  const loadMaterials = useCallback(async (classId: string) => {
    setLoadingMaterials(true);
    const { data, error } = await supabase
      .from("materials")
      .select("id, title, description, file_name, file_size_bytes, file_url, created_at, chapter_id")
      .eq("class_id", classId)
      .order("created_at");

    if (!error && data) {
      const grouped: Record<string, DbMaterial[]> = {};
      for (const mat of data) {
        if (!grouped[mat.chapter_id]) grouped[mat.chapter_id] = [];
        grouped[mat.chapter_id].push(mat);
      }
      setMaterialsByChapter(grouped);
    }
    setLoadingMaterials(false);
  }, []);

  useEffect(() => {
    if (selectedClassId) loadMaterials(selectedClassId);
    else setMaterialsByChapter({});
  }, [selectedClassId, loadMaterials]);

  // ── Delete material ──────────────────────────────────────────────────────────
  async function handleDelete(matId: string) {
    if (!selectedClassId) return;
    setDeleting(true);

    // Find the file_url to also remove from Storage
    const mat = Object.values(materialsByChapter).flat().find((m) => m.id === matId);

    const { error } = await supabase.from("materials").delete().eq("id", matId);
    if (!error) {
      // Attempt to remove from Storage (best-effort, won't block if it fails)
      if (mat?.file_url) {
        // Extract storage path from the public URL
        const urlParts = mat.file_url.split("/materials/");
        if (urlParts[1]) {
          await supabase.storage.from("materials").remove([urlParts[1]]);
        }
      }
      await loadMaterials(selectedClassId);
    }

    setDeleting(false);
    setDeleteConfirm(null);
  }

  // ── Material count per class ─────────────────────────────────────────────────
  const totalMats = Object.values(materialsByChapter).reduce((s, a) => s + a.length, 0);

  // ── Render ───────────────────────────────────────────────────────────────────
  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-800 text-gray-900">Learning Materials</h1>
          <p className="text-gray-500 mt-1">Manage and organize materials by class and chapter.</p>
        </div>
        {selectedClassId && (
          <button
            onClick={() =>
              navigate("/teacher/materials/add", {
                state: { classId: selectedClassId, className: selectedClass?.name },
              })
            }
            className="flex items-center gap-2 bg-brand-600 text-white px-4 py-2.5 rounded-xl font-600 text-sm hover:bg-brand-700 transition-colors shadow-sm shadow-brand-200"
          >
            <Plus size={16} /> Add Material
          </button>
        )}
      </div>

      {/* Class selection grid */}
      {!selectedClassId ? (
        <div>
          <p className="text-sm font-600 text-gray-600 mb-3">Select a class to view its materials</p>

          {loadingClasses ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {[0, 1].map((i) => (
                <div key={i} className="bg-white border-2 border-gray-100 rounded-2xl p-5 animate-pulse">
                  <div className="h-5 bg-gray-100 rounded w-1/3 mb-3" />
                  <div className="h-3 bg-gray-100 rounded w-1/2" />
                </div>
              ))}
            </div>
          ) : classes.length === 0 ? (
            <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-10 text-center">
              <School size={36} className="text-gray-200 mx-auto mb-3" />
              <p className="font-600 text-gray-500">No classes assigned yet.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {classes.map((cls) => (
                <button
                  key={cls.id}
                  onClick={() => { setSelectedClassId(cls.id); setChapterFilter("all"); }}
                  className="bg-white border-2 border-gray-100 rounded-2xl p-5 text-left hover:border-brand-300 hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 group shadow-sm"
                >
                  <div className="flex items-center gap-3 mb-3">
                    <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center flex-shrink-0 group-hover:bg-brand-100 transition-colors">
                      <School size={18} className="text-brand-600" />
                    </div>
                    <div>
                      <p className="font-700 text-gray-900">{cls.name}</p>
                      <p className="text-xs text-gray-400">{cls.description}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-4 text-sm">
                    {/* material count is fetched only after selection; show capacity here */}
                    <span className="text-gray-500">
                      <span className="font-700 text-gray-900">{cls.capacity}</span> capacity
                    </span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      ) : (
        <>
          {/* Back + class dropdown */}
          <div className="flex items-center gap-3 mb-5">
            <button
              onClick={() => { setSelectedClassId(null); setChapterFilter("all"); }}
              className="p-2 rounded-xl text-gray-400 hover:text-gray-700 hover:bg-white border border-transparent hover:border-gray-200 transition-all"
              title="Back to class selection"
            >
              <ArrowLeft size={18} />
            </button>

            <div ref={dropdownRef} className="relative">
              <button
                onClick={() => setClassDropdownOpen((o) => !o)}
                className={`flex items-center gap-2.5 bg-white border rounded-xl px-4 py-2.5 shadow-sm transition-all hover:border-brand-300 hover:shadow-md ${
                  classDropdownOpen ? "border-brand-400 ring-2 ring-brand-100" : "border-gray-200"
                }`}
              >
                <div className="w-6 h-6 rounded-lg bg-brand-50 flex items-center justify-center flex-shrink-0">
                  <School size={13} className="text-brand-600" />
                </div>
                <span className="font-700 text-sm text-gray-900">{selectedClass?.name}</span>
                <span className="text-xs text-gray-400 hidden sm:block">{selectedClass?.description}</span>
                <ChevronDown
                  size={14}
                  className={`text-gray-400 ml-1 transition-transform duration-200 ${classDropdownOpen ? "rotate-180" : ""}`}
                />
              </button>

              {classDropdownOpen && (
                <div className="absolute top-full left-0 mt-2 bg-white border border-gray-100 rounded-2xl shadow-xl z-30 py-1.5 min-w-[260px]">
                  <p className="text-[10px] font-600 text-gray-400 uppercase tracking-wider px-4 pt-1 pb-2">
                    Switch class
                  </p>
                  {classes.map((cls) => (
                    <button
                      key={cls.id}
                      onClick={() => { setSelectedClassId(cls.id); setChapterFilter("all"); setClassDropdownOpen(false); }}
                      className={`w-full flex items-center gap-3 px-4 py-2.5 hover:bg-gray-50 transition-colors text-left ${
                        cls.id === selectedClassId ? "bg-brand-50" : ""
                      }`}
                    >
                      <div className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 ${cls.id === selectedClassId ? "bg-brand-600" : "bg-gray-100"}`}>
                        <School size={13} className={cls.id === selectedClassId ? "text-white" : "text-gray-400"} />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className={`text-sm font-700 ${cls.id === selectedClassId ? "text-brand-700" : "text-gray-900"}`}>{cls.name}</p>
                        <p className="text-xs text-gray-400 truncate">{cls.description}</p>
                      </div>
                      {cls.id === selectedClassId && <Check size={14} className="text-brand-600 flex-shrink-0" />}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {selectedClassId && (
              <span className="text-xs text-gray-400 ml-auto">
                {loadingMaterials ? "Loading…" : `${totalMats} material${totalMats !== 1 ? "s" : ""}`}
              </span>
            )}
          </div>

          {/* Chapter filter pills */}
          <div className="flex items-center gap-2 mb-6 overflow-x-auto pb-1">
            <button
              onClick={() => setChapterFilter("all")}
              className={`flex-shrink-0 px-3.5 py-1.5 rounded-full text-sm font-500 transition-colors ${
                chapterFilter === "all"
                  ? "bg-brand-600 text-white"
                  : "bg-white border border-gray-200 text-gray-600 hover:border-brand-300"
              }`}
            >
              All Chapters
            </button>
            {chapters.map((c) => (
              <button
                key={c.id}
                onClick={() => setChapterFilter(c.id)}
                className={`flex-shrink-0 px-3.5 py-1.5 rounded-full text-sm font-500 transition-colors ${
                  chapterFilter === c.id
                    ? "bg-brand-600 text-white"
                    : "bg-white border border-gray-200 text-gray-600 hover:border-brand-300"
                }`}
              >
                Ch {c.number}
              </button>
            ))}
          </div>

          {/* Chapter sections */}
          {loadingMaterials ? (
            <div className="space-y-4">
              {[0, 1, 2].map((i) => (
                <div key={i} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 animate-pulse">
                  <div className="h-4 bg-gray-100 rounded w-1/4 mb-2" />
                  <div className="h-3 bg-gray-100 rounded w-1/3" />
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-6">
              {filteredChapters.map((ch) => {
                const mats = materialsByChapter[ch.id] ?? [];
                return (
                  <div key={ch.id} className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
                    <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100 bg-gray-50/50">
                      <div>
                        <p className="text-xs font-600 text-gray-400 uppercase tracking-wide">Chapter {ch.number}</p>
                        <p className="font-700 text-gray-900">{ch.title}</p>
                      </div>
                      <span className="text-xs text-gray-400 font-500">{mats.length} materials</span>
                    </div>

                    {mats.length === 0 ? (
                      <div className="px-5 py-8 text-center text-gray-400 text-sm">
                        No materials yet.{" "}
                        <button
                          onClick={() =>
                            navigate("/teacher/materials/add", {
                              state: { classId: selectedClassId, className: selectedClass?.name },
                            })
                          }
                          className="text-brand-600 font-500 hover:underline"
                        >
                          Add one
                        </button>
                      </div>
                    ) : (
                      <div className="divide-y divide-gray-100">
                        {mats.map((mat) => (
                          <div
                            key={mat.id}
                            className="flex items-center gap-4 px-5 py-4 hover:bg-gray-50 transition-colors"
                          >
                            <div className="w-9 h-9 rounded-xl bg-red-50 flex items-center justify-center flex-shrink-0">
                              <FileText size={17} className="text-red-500" />
                            </div>
                            <div className="flex-1 min-w-0">
                              <p className="font-600 text-gray-900 text-sm">{mat.title}</p>
                              <div className="flex items-center gap-3 mt-0.5 text-xs text-gray-400">
                                <span className="flex items-center gap-1">
                                  <HardDrive size={10} />{fmt(mat.file_size_bytes)}
                                </span>
                                <span className="hidden sm:inline">{mat.file_name}</span>
                                <span>Added {fmtDate(mat.created_at)}</span>
                              </div>
                            </div>
                            <div className="flex items-center gap-2 flex-shrink-0">
                              {/* View — opens a signed URL from private Storage */}
                              <button
                                onClick={async () => {
                                  try {
                                    const url = await getMaterialDownloadUrl(mat.id);
                                    window.open(url, "_blank", "noopener,noreferrer");
                                  } catch (err) {
                                    console.error("Failed to get download URL:", err);
                                  }
                                }}
                                className="flex items-center gap-1.5 text-xs font-500 text-gray-600 px-3 py-1.5 rounded-lg border border-gray-200 hover:border-brand-300 hover:text-brand-600 transition-colors"
                              >
                                <Eye size={13} /> View
                              </button>
                              <div className="relative">
                                <button
                                  onClick={() => setOpenMenu(openMenu === mat.id ? null : mat.id)}
                                  className="p-1.5 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors"
                                >
                                  <MoreHorizontal size={16} />
                                </button>
                                {openMenu === mat.id && (
                                  <div className="absolute right-0 top-8 bg-white rounded-xl border border-gray-100 shadow-lg z-20 py-1 min-w-[120px]">
                                    <button
                                      onClick={() => { setOpenMenu(null); setDeleteConfirm(mat.id); }}
                                      className="flex items-center gap-2 px-3 py-2 text-sm text-red-500 hover:bg-red-50 w-full"
                                    >
                                      <Trash2 size={14} /> Delete
                                    </button>
                                  </div>
                                )}
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </>
      )}

      {/* Delete confirm modal */}
      {deleteConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => !deleting && setDeleteConfirm(null)} />
          <div className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm mx-4">
            <h3 className="font-700 text-gray-900 mb-2">Delete material?</h3>
            <p className="text-sm text-gray-500 mb-6">
              This material will be removed and students won't be able to use it for practice.
            </p>
            <div className="flex gap-2 justify-end">
              <button
                onClick={() => setDeleteConfirm(null)}
                disabled={deleting}
                className="px-4 py-2 text-sm font-500 text-gray-600 bg-gray-100 rounded-xl hover:bg-gray-200 disabled:opacity-50 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={() => handleDelete(deleteConfirm)}
                disabled={deleting}
                className="flex items-center gap-2 px-4 py-2 text-sm font-600 text-white bg-red-500 rounded-xl hover:bg-red-600 disabled:opacity-50 transition-colors"
              >
                {deleting ? <RefreshCw size={13} className="animate-spin" /> : <Trash2 size={13} />}
                {deleting ? "Deleting…" : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
