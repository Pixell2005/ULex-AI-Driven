import type { EvaluateResponse } from "../lib/backend";
import { Passage } from "./ReadingWorkspace";

export default function ReadingSavedContext({ data }: { data: EvaluateResponse }) {
  const context=data.reading_context;
  if (!context || context.version!==1 || context.kind!=="MODEL_PARAPHRASE" ||
      typeof context.objective!=="string" || !context.objective.trim() || Array.from(context.objective).length>400 ||
      typeof context.passage!=="string" || !context.passage.trim() || Array.from(context.passage).length>3000 ||
      !["A1","A2","B1","B2","C1","C2"].includes(context.level)) return null;
  return <section className="bg-white rounded-2xl border border-gray-100 p-5 space-y-3" aria-label="Saved Reading task">
    <h2 className="font-700">Reading task · {context.level}</h2>
    <p className="text-sm text-gray-700">{context.objective}</p>
    <p className="text-xs text-gray-500">Instructional paraphrase checked by AI against the material; not a direct quotation.</p>
    <div tabIndex={0} role="region" aria-label="Saved Reading passage" className="max-h-96 overflow-y-auto text-sm leading-relaxed whitespace-pre-wrap break-words">
      <Passage text={context.passage}/>
    </div>
  </section>;
}
