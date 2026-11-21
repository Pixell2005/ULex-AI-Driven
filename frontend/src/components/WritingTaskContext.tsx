import type { WritingTask } from "../lib/writing-v3";

export default function WritingTaskContext({ task }: { task?: WritingTask }) {
  if (task?.version !== 2 || task.category !== "SOURCE_DEPENDENT" || !task.context) return null;
  return <section aria-label="Context / Reading Passage" className="min-w-0 rounded-2xl border border-gray-100 bg-white p-5 sm:p-6 space-y-3">
    <h3 className="font-700 text-gray-900">Context / Reading Passage</h3>
    <p className="text-xs text-gray-500">Instructional paraphrase of the material, checked by AI against the PDF. This is not a direct quotation.</p>
    <div tabIndex={0} role="region" aria-label="Reading passage text" className="max-h-96 overflow-y-auto whitespace-pre-wrap break-words [overflow-wrap:anywhere] text-sm leading-relaxed text-gray-900 focus-visible:outline-2 focus-visible:outline-offset-4">{task.context}</div>
  </section>;
}
