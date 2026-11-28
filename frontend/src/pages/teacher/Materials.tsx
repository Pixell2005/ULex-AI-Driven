import { createChapter, deleteChapter, listTeacherChapters, setChapterArchived, type TeacherChapter } from "../../lib/chapters";
import { userError } from "../../lib/errors";
import { setMaterialArchived } from "../../lib/learning-lifecycle";
import { useState, useRef, useEffect, useCallback } from "react";
import { useNavigate, useLocation } from "react-router";
import {
  Plus, FileText, HardDrive, MoreHorizontal, Trash2, Eye,
  School, ChevronDown, ArrowLeft, Check, Archive, RotateCcw,
} from "lucide-react";
import { useApp } from "../../context/AppContext";
import { supabase } from "../../lib/supabase";
import { getMaterialDownloadUrl, deleteMaterial } from "../../lib/backend";

// ── Types ─────────────────────────────────────────────────────────────────────

interface DbClass {
  id: string;
  name: string;
  description: string | null;
  capacity: number;
}

interface DbMaterial {
  deletion_state?: "active" | "pending_delete";
  archived_at?: string | null;
  id: string;
  title: string;
  description: string | null;
  file_name: string;
  file_size_bytes: number | null;
  file_url: string;
  created_at: string;
}

const materialActionCopy = {
  archive: { label: "Archive", description: "Hide this material from new practice. Students keep their practice history." },
  restore: { label: "Restore", description: "Make this material available for new practice again." },
  delete: { label: "Delete", description: "Permanently delete this material. Materials used in practice can be archived." },
};

type MaterialAction = keyof typeof materialActionCopy;

const chapterActionCopy = {
  archive: {
    label: "Archive Chapter",
    description: "Hide this chapter and all its materials from new practice. Students keep their practice history.",
  },
  restore: {
    label: "Restore Chapter",
    description: "Make the chapter and its materials available again. Materials archived individually stay archived.",
  },
  delete: {
    label: "Delete empty chapter",
    description: "Only empty chapters can be removed.",
  },
};

type ChapterAction = keyof typeof chapterActionCopy;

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
  const location = useLocation();

  const [classes, setClasses] = useState<DbClass[]>([]);
  const [chapters, setChapters] = useState<TeacherChapter[]>([]);
  // materials keyed by chapter_id
  const [materialsByChapter, setMaterialsByChapter] = useState<Record<string, DbMaterial[]>>({});

  const requestVersion = useRef(0);
  const [loadError, setLoadError] = useState("");
  const [chapterTitle, setChapterTitle] = useState("");
  const [addingChapter, setAddingChapter] = useState(false);
  const [chapterNotice, setChapterNotice] = useState("");
  const [loadingClasses, setLoadingClasses] = useState(true);
  const [loadingMaterials, setLoadingMaterials] = useState(false);

  const [selectedClassId, setSelectedClassId] = useState<string | null>((location.state as { classId?: string } | null)?.classId ?? null);
  const [chapterFilter, setChapterFilter] = useState("all");
  const [showArchived, setShowArchived] = useState(false);
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const [chapterAction, setChapterAction] = useState<{ action: ChapterAction; chapter: TeacherChapter } | null>(null);
  const [savingChapterAction, setSavingChapterAction] = useState(false);
  const [chapterActionError, setChapterActionError] = useState("");
  const [materialAction, setMaterialAction] = useState<{ action: MaterialAction; material: DbMaterial } | null>(null);
  const [savingMaterialAction, setSavingMaterialAction] = useState(false);
  const [materialActionError, setMaterialActionError] = useState("");
  const [classDropdownOpen, setClassDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const selectedClass = classes.find((c) => c.id === selectedClassId);
  const visibleChapters = chapters.map((chapter) => {
    const allMaterials = materialsByChapter[chapter.id] ?? [];
    const materials = allMaterials.filter((material) => Boolean(chapter.archived_at || material.archived_at) === showArchived);
    return { chapter, allMaterials, materials };
  }).filter(({ chapter, materials }) =>
    showArchived ? Boolean(chapter.archived_at) || materials.length > 0 : !chapter.archived_at);
  const filteredChapters = visibleChapters.filter(({ chapter }) => chapterFilter === "all" || chapter.id === chapterFilter);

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
      .eq("status", "Active")
      .order("name")
      .then(({ data, error }) => {
        if (error) setLoadError("Could not load classes. Please refresh.");
        else {
          const activeClasses = data ?? [];
          setClasses(activeClasses);
          setSelectedClassId((current) => activeClasses.some((cls) => cls.id === current) ? current : null);
        }
        setLoadingClasses(false);
      });
  }, [user?.id]);

  const loadMaterials = useCallback(async (classId: string) => {
    const version = ++requestVersion.current;
    setLoadingMaterials(true); setLoadError("");
    setChapters([]); setMaterialsByChapter({});
    try {
      const [chapterRows, response] = await Promise.all([
        listTeacherChapters(classId),
        supabase.from("materials").select("*").eq("class_id", classId).order("created_at"),
      ]);
      if (response.error) throw new Error("materials");
      if (version !== requestVersion.current) return;
      const grouped: Record<string, DbMaterial[]> = {};
      for (const mat of response.data ?? []) (grouped[mat.chapter_id] ??= []).push(mat);
      setChapters(chapterRows); setMaterialsByChapter(grouped);
    } catch {
      if (version === requestVersion.current) setLoadError("Could not load chapters or materials. Please refresh.");
    } finally {
      if (version === requestVersion.current) setLoadingMaterials(false);
    }
  }, []);

  useEffect(() => {
    setChapterTitle(""); setChapterNotice(""); setOpenMenu(null);
    setChapterAction(null); setChapterActionError("");
    setShowArchived(false); setMaterialAction(null);
    if (selectedClassId) void loadMaterials(selectedClassId);
    else { ++requestVersion.current; setChapters([]); setMaterialsByChapter({}); }
    return () => { ++requestVersion.current; };
  }, [selectedClassId, loadMaterials]);

  async function handleAddChapter(event: React.FormEvent) {
    event.preventDefault();
    if (!selectedClassId || addingChapter) return;
    const classId = selectedClassId;
    const version = requestVersion.current;
    setAddingChapter(true); setChapterNotice("");
    try {
      await createChapter(classId, chapterTitle);
      if (version !== requestVersion.current) return;
      setChapterTitle(""); setChapterNotice("Chapter added.");
      await loadMaterials(classId);
    } catch {
      if (version === requestVersion.current) setChapterNotice("Could not add chapter. Refresh before trying again.");
    } finally { setAddingChapter(false); }
  }

  function confirmMaterialAction(action: MaterialAction, material: DbMaterial) {
    setOpenMenu(null);
    setMaterialActionError("");
    setMaterialAction({ action, material });
  }

  async function saveMaterialAction() {
    if (!selectedClassId || !materialAction || savingMaterialAction) return;
    const { action, material } = materialAction;
    const version = requestVersion.current;
    setSavingMaterialAction(true);
    setMaterialActionError("");
    try {
      if (action === "delete") await deleteMaterial(material.id);
      else await setMaterialArchived(material.id, action === "archive");
      if (version !== requestVersion.current) return;
      setMaterialAction(null);
      setChapterNotice(action === "archive" ? "Material archived." : action === "restore" ? "Material restored." : "Material deleted.");
      if (action !== "delete") setShowArchived(action === "archive");
      await loadMaterials(selectedClassId);
    } catch (err) {
      if (version !== requestVersion.current) return;
      setMaterialActionError(action === "delete" ? userError(err) :
        err instanceof Error ? err.message : "Could not update material.");
    } finally { setSavingMaterialAction(false); }
  }

  function confirmChapterAction(action: ChapterAction, chapter: TeacherChapter) {
    setOpenMenu(null);
    setChapterActionError("");
    setChapterAction({ action, chapter });
  }

  async function saveChapterAction() {
    if (!selectedClassId || !chapterAction || savingChapterAction) return;
    const classId = selectedClassId;
    const { action, chapter } = chapterAction;
    const version = requestVersion.current;
    setSavingChapterAction(true);
    setChapterActionError("");
    try {
      if (action === "delete") await deleteChapter(classId, chapter.id);
      else await setChapterArchived(classId, chapter.id, action === "archive");
      if (version !== requestVersion.current) return;
      setChapterAction(null);
      setChapterFilter("all");
      if (action !== "delete") setShowArchived(action === "archive");
      setChapterNotice(action === "archive" ? "Chapter and its materials archived." :
        action === "restore" ? "Chapter restored." : "Chapter removed from this class.");
      await loadMaterials(classId);
    } catch (error) {
      if (version === requestVersion.current) setChapterActionError(
        error instanceof Error ? error.message : "Could not update chapter. Refresh before trying again.");
    } finally { setSavingChapterAction(false); }
  }

  const totalMats = visibleChapters.reduce((count, { materials }) => count + materials.length, 0);

  // ── Render ───────────────────────────────────────────────────────────────────
  return (
    <div className="p-6 lg:p-8 max-w-4xl mx-auto">
      {loadError && <p role="alert" className="text-danger mb-4">{loadError}</p>}
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-800 text-gray-900">Learning Materials</h1>
          <p className="text-gray-500 mt-1">Manage and organize materials by class and chapter.</p>
        </div>
        {selectedClassId && !showArchived && (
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
          ) : loadError ? <p>Please refresh to load your classes.</p> : classes.length === 0 ? (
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

          {!showArchived && <form onSubmit={handleAddChapter} className="flex flex-wrap gap-3 mb-4">
            <input aria-label="Chapter title" value={chapterTitle} maxLength={200}
              disabled={addingChapter} onChange={e => setChapterTitle(e.target.value)}
              placeholder="Chapter title" className="border border-gray-200 rounded-xl px-4 py-2 flex-1" />
            <button disabled={addingChapter || loadingMaterials || !chapterTitle.trim()} className="bg-brand-600 text-white rounded-xl px-4 py-2 disabled:opacity-40">
              {addingChapter ? "Adding…" : "Add Chapter"}
            </button>
          </form>}
          {chapterNotice && <p role="status" className="mb-4 text-sm">{chapterNotice}</p>}
          <div className="flex gap-2 mb-4" aria-label="Filter chapters and materials">
            {[false, true].map((archived) => (
              <button key={String(archived)} aria-pressed={showArchived === archived}
                onClick={() => { setShowArchived(archived); setChapterFilter("all"); setOpenMenu(null); }}
                className={`px-3.5 py-1.5 rounded-full text-sm font-500 ${showArchived === archived ? "bg-brand-600 text-white" : "bg-white border border-gray-200"}`}>
                {archived ? "Archived Materials" : "Active Materials"}
              </button>
            ))}
          </div>
          {!loadingMaterials && !loadError && visibleChapters.length === 0 && <p className="mb-6">
            {showArchived ? "No archived chapters or materials." :
              chapters.length === 0 ? "No chapters yet. Add your first chapter." : "No active chapters."}
          </p>}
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
            {visibleChapters.map(({ chapter: c }) => (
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
              {filteredChapters.map(({ chapter: ch, allMaterials, materials: mats }) => {
                const archiveAction = ch.archived_at ? "restore" : "archive";
                return (
                  <div key={ch.id} data-chapter-card={ch.id} className="relative bg-white rounded-2xl border border-gray-100 shadow-sm">
                    <div className="flex items-center justify-between gap-3 px-5 py-4 border-b border-gray-100 bg-gray-50/50 rounded-t-2xl">
                      <div>
                        <p className="text-xs font-600 text-gray-400 uppercase tracking-wide">Chapter {ch.number}</p>
                        <p className="font-700 text-gray-900">{ch.title}</p>
                        {ch.archived_at && <p className="text-xs text-gray-500">Archived Chapter</p>}
                      </div>
                      <div className="flex flex-wrap items-center justify-end gap-2">
                        <span className="text-xs text-gray-400 font-500">{mats.length} materials</span>
                        <button type="button" disabled={savingChapterAction || addingChapter}
                          aria-label={chapterActionCopy[archiveAction].label + " " + ch.title}
                          onClick={() => confirmChapterAction(archiveAction, ch)}
                          className="text-xs text-brand-700 px-3 py-1.5 border border-gray-200 rounded-lg hover:bg-brand-50 disabled:opacity-40">
                          {ch.archived_at ? <RotateCcw size={14} className="inline mr-1" /> : <Archive size={14} className="inline mr-1" />}
                          {chapterActionCopy[archiveAction].label}
                        </button>
                        <button type="button" aria-label={"Delete chapter " + ch.title}
                          disabled={allMaterials.length > 0 || savingChapterAction || addingChapter}
                          title={allMaterials.length > 0 ? "Only empty chapters can be deleted." : "Delete this empty chapter"}
                          onClick={() => confirmChapterAction("delete", ch)}
                          className="text-xs text-red-500 px-3 py-1.5 border border-red-100 rounded-lg hover:bg-red-50 disabled:opacity-40 disabled:cursor-not-allowed">
                          <Trash2 size={14} className="inline mr-1" /> Delete Chapter
                        </button>
                      </div>
                    </div>

                    {mats.length === 0 ? (
                      <div className="px-5 py-8 text-center text-gray-400 text-sm">
                        {showArchived ? "No archived materials in this chapter." : "No active materials in this chapter."}{" "}
                        {!showArchived && <button
                          onClick={() =>
                            navigate("/teacher/materials/add", {
                              state: { classId: selectedClassId, className: selectedClass?.name },
                            })
                          }
                          className="text-brand-600 font-500 hover:underline"
                        >
                          Add one
                        </button>}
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
                              {mat.deletion_state === "pending_delete" && <p className="text-xs text-danger">Cleanup pending — unavailable for practice. Retry deletion to finish.</p>}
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
                                    console.error("ULex Materials: request event");
                                  }
                                }}
                                className="flex items-center gap-1.5 text-xs font-500 text-gray-600 px-3 py-1.5 rounded-lg border border-gray-200 hover:border-brand-300 hover:text-brand-600 transition-colors"
                              >
                                <Eye size={13} /> View
                              </button>
                              {(!ch.archived_at || mat.deletion_state === "pending_delete") && <div className="relative">
                                <button
                                  aria-label={"Material actions for " + mat.title}
                                  aria-expanded={openMenu === mat.id}
                                  onClick={() => setOpenMenu(openMenu === mat.id ? null : mat.id)}
                                  className="p-1.5 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors"
                                >
                                  <MoreHorizontal size={16} />
                                </button>
                                {openMenu === mat.id && (
                                  <div role="menu" className="absolute right-0 top-8 bg-white rounded-xl border border-gray-100 shadow-lg z-20 py-1 min-w-[120px]">
                                    {mat.deletion_state !== "pending_delete" && <button
                                      role="menuitem"
                                      onClick={() => confirmMaterialAction(mat.archived_at ? "restore" : "archive", mat)}
                                      className="flex items-center gap-2 px-3 py-2 text-sm text-brand-700 hover:bg-brand-50 w-full"
                                    >
                                      {mat.archived_at ? <><RotateCcw size={14} /> Restore</> : <><Archive size={14} /> Archive</>}
                                    </button>}
                                    {!mat.archived_at && <button
                                      role="menuitem"
                                      onClick={() => confirmMaterialAction("delete", mat)}
                                      className="flex items-center gap-2 px-3 py-2 text-sm text-red-500 hover:bg-red-50 w-full"
                                    >
                                      <Trash2 size={14} /> Delete
                                    </button>}
                                  </div>
                                )}
                              </div>}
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

      {chapterAction && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => !savingChapterAction && setChapterAction(null)} />
          <div role="dialog" aria-modal="true" aria-labelledby="chapter-action-title" className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm mx-4">
            <h3 id="chapter-action-title" className="font-700 text-gray-900 mb-2">{chapterActionCopy[chapterAction.action].label}?</h3>
            <p className="text-sm font-600 mb-2">{chapterAction.chapter.title}</p>
            <p className="text-sm text-gray-500 mb-4">{chapterActionCopy[chapterAction.action].description}</p>
            {chapterActionError && <p role="alert" className="text-sm text-danger mb-4">{chapterActionError}</p>}
            <div className="flex gap-2 justify-end">
              <button disabled={savingChapterAction} onClick={() => setChapterAction(null)} className="px-4 py-2 rounded-xl bg-gray-100 text-sm">Cancel</button>
              <button disabled={savingChapterAction} onClick={saveChapterAction}
                className={`px-4 py-2 rounded-xl text-white text-sm disabled:opacity-50 ${chapterAction.action === "delete" ? "bg-red-500" : "bg-brand-600"}`}>
                {savingChapterAction ? "Saving…" : chapterActionCopy[chapterAction.action].label}
              </button>
            </div>
          </div>
        </div>
      )}

      {materialAction && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => !savingMaterialAction && setMaterialAction(null)} />
          <div role="dialog" aria-modal="true" aria-labelledby="material-action-title" className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm mx-4">
            <h3 id="material-action-title" className="font-700 text-gray-900 mb-2">{materialActionCopy[materialAction.action].label} material?</h3>
            <p className="mb-2 text-sm font-600">{materialAction.material.title}</p>
            <p className="text-sm text-gray-500 mb-4">{materialActionCopy[materialAction.action].description}</p>
            {materialActionError && <p role="alert" className="text-sm text-danger mb-4">{materialActionError}</p>}
            <div className="flex gap-2 justify-end">
              <button
                onClick={() => setMaterialAction(null)}
                disabled={savingMaterialAction}
                className="px-4 py-2 text-sm font-500 text-gray-600 bg-gray-100 rounded-xl hover:bg-gray-200 disabled:opacity-50 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={saveMaterialAction}
                disabled={savingMaterialAction}
                className={`px-4 py-2 text-sm font-600 text-white rounded-xl disabled:opacity-50 ${materialAction.action === "delete" ? "bg-red-500" : "bg-brand-600"}`}
              >
                {savingMaterialAction ? "Saving…" : materialActionCopy[materialAction.action].label}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
