import { ArrowRight, BookOpen, FileText, MessagesSquare } from "lucide-react";

type Props = { number: string | number; title: string; description: string | null; materialCount: number; onClick: () => void };

/** Presentation only: the caller retains chapter visibility, count and navigation. */
export default function ChapterCard({ number, title, description, materialCount, onClick }: Props) {
  const Icon = Number(number) % 2 === 0 ? MessagesSquare : BookOpen;
  return <button type="button" onClick={onClick} className="classroom-chapter">
    <span className="classroom-chapter-top"><span className="classroom-chapter-icon"><Icon size={20} aria-hidden="true" /></span><span className="classroom-chapter-number">Chapter {String(number).padStart(2, "0")}</span></span>
    <h3 className="classroom-chapter-title">{title}</h3>
    <p className="classroom-chapter-description">{description}</p>
    <span className="classroom-chapter-footer"><span className="classroom-material-count"><FileText size={13} aria-hidden="true" />{materialCount} {materialCount === 1 ? "material" : "materials"}</span><span className="classroom-chapter-arrow"><ArrowRight size={14} aria-hidden="true" /></span></span>
  </button>;
}
