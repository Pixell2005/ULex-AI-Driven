import { Sun } from "lucide-react";
import ClassroomMotif from "./ClassroomMotif";

type Props = { role: "student" | "teacher" | "admin"; name?: string; title?: string; subtitle: string; level?: string | null };

/** The approved classroom header. All identity and level values come from the page. */
export default function ClassroomHero({ role, name, title, subtitle, level }: Props) {
  return <header className={`classroom-hero classroom-hero--${role}`}>
    <div className="classroom-hero-copy">
      <p className="classroom-eyebrow"><Sun size={17} aria-hidden="true" />A fresh day to learn</p>
      <h1>{role === "student" ? <>Welcome back,<span>{name ?? "there"}!</span></> : <>{title}<span>{role === "teacher" ? "A little care, a lot of learning" : "A happy place to learn"}</span></>}</h1>
      <p className="classroom-hero-description">{subtitle}</p>
    </div>
    <ClassroomMotif role={role} level={level} />
  </header>;
}
