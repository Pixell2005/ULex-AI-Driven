import { GraduationCap, School } from "lucide-react";

const names: Record<string, string> = { A1: "Beginner", A2: "Elementary", B1: "Intermediate", B2: "Upper-Intermediate", C1: "Advanced", C2: "Proficient" };

/** Decorative paper layers; a Student's CEFR label remains accessible and dynamic. */
export default function ClassroomMotif({ role = "teacher", level }: { role?: "student" | "teacher" | "admin"; level?: string | null }) {
  const student = role === "student";
  const Icon = role === "admin" ? School : GraduationCap;
  return <div className={`classroom-books${student ? "" : " classroom-books--role"}`} aria-hidden={student ? undefined : true}>
    <div className="classroom-book-cover">
      {student ? <>
        <p className="classroom-book-label">Your CEFR level</p>
        <p className="classroom-book-code">{level || "—"}</p>
        <p className="classroom-book-name"><GraduationCap size={12} aria-hidden="true" />{level ? names[level] ?? level : "Not assigned"}</p>
      </> : <><Icon size={34} /><p className="classroom-book-caption">{role === "teacher" ? "TEACH & INSPIRE" : "ULex"}</p></>}
    </div>
    <span className="classroom-pencil" aria-hidden="true" />
  </div>;
}
