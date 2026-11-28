import { supabase } from "./supabase";

export interface ClassChapter {
  id: string;
  class_id: string;
  number: string;
  title: string;
  description: string | null;
  sort_order: number;
  material_count: number;
}

export type TeacherChapter = Pick<ClassChapter, "id" | "number" | "title" | "sort_order"> & {
  archived_at: string | null;
};

// User JWT + database RLS; no global catalog fallback when migration/RLS fails.
export async function listChapters(classId?: string): Promise<ClassChapter[]> {
  const { data, error } = await supabase.rpc("list_class_chapters", { p_class_id: classId ?? null });
  if (error || !Array.isArray(data)) throw new Error("Could not load chapters. Please refresh.");
  return data;
}

export async function listTeacherChapters(classId: string): Promise<TeacherChapter[]> {
  const { data, error } = await supabase.rpc("list_teacher_class_chapters", { p_class_id: classId });
  if (error || !Array.isArray(data)) throw new Error("Could not load chapters. Please refresh.");
  return data;
}

export async function setChapterArchived(classId: string, chapterId: string, archived: boolean): Promise<void> {
  const { data, error } = await supabase.rpc("set_class_chapter_archived", {
    p_class_id: classId, p_chapter_id: chapterId, p_archived: archived,
  });
  if (error || data !== chapterId) throw new Error("Could not update chapter. Refresh before trying again.");
}

// Legacy chapters may be shared by multiple enrolled Classes; preserve their IDs.
export function combineChapters(rows: ClassChapter[]): ClassChapter[] {
  const combined = new Map<string, ClassChapter>();
  for (const row of rows) {
    const previous = combined.get(row.id);
    combined.set(row.id, { ...row, material_count: Number(row.material_count) + (previous?.material_count ?? 0) });
  }
  return [...combined.values()].sort((a, b) => a.sort_order - b.sort_order || a.id.localeCompare(b.id));
}

export async function createChapter(classId: string, title: string): Promise<string> {
  const name = title.trim();
  if (!name || name.length > 200) throw new Error("Enter a chapter title (1–200 characters).");
  const { data, error } = await supabase.rpc("create_class_chapter", { p_class_id: classId, p_title: name });
  if (error || typeof data !== "string") throw new Error("Could not add chapter. Refresh before trying again.");
  return data;
}

export async function deleteChapter(classId: string, chapterId: string): Promise<void> {
  const { data, error } = await supabase.rpc("delete_class_chapter", {
    p_class_id: classId, p_chapter_id: chapterId,
  });
  if (error?.code === "23503") throw new Error("This chapter still contains materials. Remove them first.");
  if (error?.code === "PGRST202") throw new Error("Chapter deletion is not available yet. Please contact your administrator.");
  if (error || data !== chapterId) throw new Error("Could not delete chapter. Refresh before trying again.");
}
