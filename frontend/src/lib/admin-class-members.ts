import { readAdminRows } from "./admin-data";

export interface ClassStudent {
  id: string; name: string; email: string; role: string; status: string;
}
interface Membership { student_id: string; class_id: string }

export async function loadClassMembers(classId: string) {
  const [memberships, profiles] = await Promise.all([
    readAdminRows<Membership>("class_students", "student_id,class_id", { class_id: classId }),
    readAdminRows<ClassStudent>("profiles", "id,name,email,role,status", { role: "student" }),
  ]);
  const ids = new Set(memberships.map(row => row.student_id));
  const byId = new Map(profiles.map(profile => [profile.id, profile]));
  if ([...ids].some(id => !byId.has(id))) throw new Error("Some enrolled Student profiles could not be loaded. Please retry.");
  const enrolled = [...ids].map(id => byId.get(id)!).sort((a,b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  const available = profiles.filter(p => p.role === "student" && p.status === "Active" && !ids.has(p.id))
    .sort((a,b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
  return { enrolled, available };
}
