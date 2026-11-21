import { useEffect, useId, useRef, useState } from "react";
import type { EvaluateResponse, LearningReview } from "../lib/backend";
import { categoryLabels, verifiedWritingCorrections, writingSegments, type WritingCorrections as Metadata, type WritingFinding } from "../lib/writing-corrections";
import "./writing-corrections.css";

export function useWritingCorrections(data?: EvaluateResponse, ownerId?: string) {
  const [verified, setVerified] = useState<{ data: EvaluateResponse; ownerId: string; value: Metadata | null } | null>(null);
  useEffect(() => {
    let active = true; setVerified(null);
    if (data?.writing_corrections && ownerId) verifiedWritingCorrections(data, ownerId).then(value => {
      if (active) setVerified({ data, ownerId, value });
    });
    return () => { active = false; };
  }, [data, ownerId]);
  return verified && verified.data === data && verified.ownerId === ownerId ? verified.value : null;
}

export const priorityRank = { HIGH: 0, MEDIUM: 1, LOW: 2 };
export function orderedFindings(items: WritingFinding[]) { return [...items].sort((a, b) => priorityRank[a.priority] - priorityRank[b.priority] || a.start - b.start || a.id.localeCompare(b.id)); }

/** Nested content only: the parent keeps its existing What to improve card. */
export default function WritingCorrections({ review, metadata, supplied, notice }: {
  review: LearningReview; metadata: Metadata | null; supplied: boolean; notice?: string | null;
}) {
  const prefix = useId(), [showAll, setShowAll] = useState(false), [selected, setSelected] = useState<string[]>([]);
  const [focusDetail, setFocusDetail] = useState<string | null>(null);
  const details = useRef<Record<string, HTMLElement | null>>({}), highlights = useRef<Record<string, HTMLButtonElement | null>>({});
  const lastHighlight = useRef<HTMLButtonElement | null>(null);
  const items = metadata?.items ?? [], sorted = orderedFindings(items), visible = showAll ? sorted : sorted.slice(0, 5);
  useEffect(() => { setShowAll(false); setSelected([]); setFocusDetail(null); }, [metadata, review]);
  useEffect(() => {
    if (!focusDetail) return;
    const element = details.current[focusDetail]; element?.focus(); element?.scrollIntoView?.({ block: "nearest" });
    setFocusDetail(null);
  }, [focusDetail, showAll]);
  function select(ids: string[], element: HTMLButtonElement) {
    lastHighlight.current = element; setSelected(ids);
    if (ids.some(id => !visible.some(r => r.id === id))) setShowAll(true);
    setFocusDetail(ids[0]);
  }
  function inAnswer(id: string) {
    setSelected([id]); const element = Object.values(highlights.current).find(el => el?.dataset.issues?.split(" ").includes(id));
    lastHighlight.current = element ?? null; element?.focus(); element?.scrollIntoView?.({ block: "nearest" });
  }
  const counts = Object.entries(categoryLabels).map(([key, label]) => ({ key, label, count: items.filter(r => r.category === key).length })).filter(r => r.count);
  return <section className="writing-annotations min-w-0 space-y-3" aria-label="Writing answer and corrections">
    <h4 className="font-700 text-gray-900">Your original answer</h4>
    <p className="text-xs text-gray-600">Your text is unchanged. Highlighted findings are AI suggestions, not independently verified corrections.</p>
    <div className="writing-answer rounded-xl bg-gray-50 p-3 text-sm leading-loose" aria-label="Original Writing answer">
      {writingSegments(review.answer_text!, items).map(s => s.issueIds.length ? <button type="button" key={s.start} id={`${prefix}-span-${s.start}`}
        ref={el => { highlights.current[String(s.start)] = el; }} data-writing-highlight data-issues={s.issueIds.join(" ")}
        className="writing-highlight" aria-label={`${s.issueIds.map(id => { const r = items.find(i => i.id === id)!; return `${categoryLabels[r.category]} ${r.kind === "ERROR" ? "finding" : "suggestion"} ${items.indexOf(r) + 1}`; }).join(", ")}: ${s.text}`}
        aria-controls={s.issueIds.map(id => `${prefix}-${id}`).join(" ")} aria-pressed={s.issueIds.some(id => selected.includes(id))}
        onClick={e => select(s.issueIds, e.currentTarget)}>{s.text}</button> : <span key={s.start}>{s.text}</span>)}
    </div>
    {!metadata && (supplied || Boolean(notice)) && <p role="status" className="text-xs text-gray-600">{typeof notice === "string" && notice.trim() ? notice : "Highlights are unavailable until the saved correction metadata can be confirmed. Your original answer and saved assessment are still available."}</p>}
    {metadata && <>
      <p className="text-xs text-gray-600" role="status">{metadata.coverage.status === "PARTIAL"
        ? "Partial review: some findings or parts of the answer could not be included. These suggestions are not a complete list of errors."
        : "These are the findings recorded by AI. Other errors may remain."}</p>
      {counts.length > 0 && <ul aria-label="Finding categories" className="flex flex-wrap gap-2 text-xs">{counts.map(r => <li key={r.key} className="rounded-full border border-brand-100 bg-brand-50 px-2 py-1 text-brand-800">{r.label} · {r.count}</li>)}</ul>}
      {!items.length && <p className="text-sm">No local corrections were recorded. This does not guarantee error-free writing.</p>}
      <div className="space-y-3" id={`${prefix}-findings`} aria-label="Correction details">
        {sorted.map((r, i) => <article key={r.id} hidden={!showAll && i >= 5} id={`${prefix}-${r.id}`} tabIndex={-1} ref={el => { details.current[r.id] = el; }}
          aria-label={`${categoryLabels[r.category]} detail ${items.indexOf(r) + 1}`} data-writing-detail
          className={`writing-finding rounded-xl border p-3 space-y-2 text-sm ${selected.includes(r.id) ? "border-brand-500 bg-brand-50" : "border-gray-200 bg-white"}`}
          onKeyDown={e => { if (e.key === "Escape") { setSelected([]); lastHighlight.current?.focus(); } }}>
          <div className="flex flex-wrap items-center justify-between gap-2"><h5 className="font-700">{categoryLabels[r.category]} · {r.kind === "ERROR" ? "AI-identified issue" : "Optional improvement"}</h5>
            <span className="text-xs text-gray-600">{r.priority.charAt(0) + r.priority.slice(1).toLowerCase()} priority</span></div>
          <p><strong>Original excerpt: </strong><span className="whitespace-pre-wrap" data-writing-original>{r.original}</span></p>
          <p data-writing-ai-comment><strong>Suggested correction: </strong>{r.suggestion}</p>
          <p data-writing-ai-comment>{r.explanation}</p>
          <button type="button" className="text-brand-700 underline text-xs focus-visible:outline-2 focus-visible:outline-offset-4" onClick={() => inAnswer(r.id)}>View finding {items.indexOf(r) + 1} in answer</button>
        </article>)}
      </div>
      {items.length > 5 && <button type="button" className="rounded-lg border border-brand-200 px-3 py-2 text-sm font-600 text-brand-800 focus-visible:outline-2 focus-visible:outline-offset-4"
        aria-expanded={showAll} aria-controls={`${prefix}-findings`} onClick={() => setShowAll(value => !value)}>{showAll ? "Show Less" : `Show All (${items.length})`}</button>}
    </>}
  </section>;
}
