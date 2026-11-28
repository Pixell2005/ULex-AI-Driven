import { supabase } from "./supabase";

export type ClassAction = "archive" | "restore" | "delete";

export async function manageClass(classId: string, action: ClassAction): Promise<void> {
  const { data, error } = await supabase.rpc("manage_class_lifecycle", {
    p_class_id: classId,
    p_action: action,
  });
  if (error?.code === "23503") {
    throw new Error("This class still has related records. Archive it instead.");
  }
  if (error?.code === "55000") {
    throw new Error("Finish the pending registration approval before archiving this class.");
  }
  if (error || data !== classId) {
    throw new Error("The class change could not be confirmed. Refresh before trying again.");
  }
}

export async function setMaterialArchived(materialId: string, archived: boolean): Promise<void> {
  const { data, error } = await supabase.rpc("set_material_archived", {
    p_material_id: materialId,
    p_archived: archived,
  });
  if (error?.code === "55000") {
    throw new Error("This material is pending deletion. Refresh the material list.");
  }
  if (error || data !== materialId) {
    throw new Error("The material change could not be confirmed. Refresh before trying again.");
  }
}
