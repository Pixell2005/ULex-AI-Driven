import type { Ref } from "react";
import type { EvaluateResponse } from "../lib/backend";
import { savedReadingContext, type ReadingAnchor } from "../lib/reading-evidence";
import { Passage } from "./ReadingWorkspace";

export default function ReadingSavedContext({ data, passageId, passageRef, anchorRef, active, onEscape }: {
  data: EvaluateResponse;
  passageId?: string;
  passageRef?: Ref<HTMLDivElement>;
  anchorRef?: Ref<HTMLElement>;
  active?: { question: number; anchor: ReadingAnchor | null };
  onEscape?: () => void;
}) {
  const context = savedReadingContext(data.reading_context);
  if (!context) return null;
  const anchor = active?.anchor;
  const points = anchor ? Array.from(context.passage) : [];
  return <section className="bg-white rounded-2xl border border-gray-100 p-5 space-y-3" aria-label="Saved Reading task">
    <h2 className="font-700">Reading task · {context.level}</h2>
    <p className="text-sm text-gray-700">{context.objective}</p>
    <p className="text-xs text-gray-500">Instructional paraphrase checked by AI against the material; not a direct quotation.</p>
    {active && <p role="status" className="text-xs font-600 text-brand-800">{anchor ? "Evidence" : "Full passage"} for Question {active.question}</p>}
    <div id={passageId} ref={passageRef} tabIndex={0} role="region" aria-label="Saved Reading passage"
      onKeyDown={event => { if (event.key === "Escape" && active) { event.stopPropagation(); onEscape?.(); } }}
      className="max-h-96 overflow-y-auto text-sm leading-relaxed whitespace-pre-wrap [overflow-wrap:anywhere] focus-visible:outline-2 focus-visible:outline-brand-600">
      {anchor ? <div className="reading-passage-text">{points.slice(0, anchor.start).join("")}<mark ref={anchorRef} tabIndex={-1}
        aria-label={`Evidence for Question ${active.question}: ${anchor.quote}`}
        className="rounded bg-amber-100 text-gray-900 underline decoration-amber-700 decoration-2 underline-offset-2 focus-visible:outline-2 focus-visible:outline-brand-600"
        >{anchor.quote}</mark>{points.slice(anchor.end).join("")}</div> : <Passage text={context.passage} />}
    </div>
  </section>;
}
