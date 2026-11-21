import { useEffect, useId, useRef, useState } from "react";
import type { EvaluateResponse } from "../lib/backend";
import { speakingCategoryLabels as labels, speakingSegments, verifiedSpeakingCorrections, type SpeakingCorrections as Metadata, type SpeakingFinding } from "../lib/speaking-corrections";
import { priorityRank } from "./WritingCorrections";
import "./writing-corrections.css";

export function orderedSpeakingFindings(items: SpeakingFinding[]) {
  return [...items].sort((a, b) => priorityRank[a.priority] - priorityRank[b.priority] || a.start - b.start || a.id.localeCompare(b.id));
}
export function useSpeakingCorrections(data: EvaluateResponse, ownerId?: string) {
  const [verified, setVerified] = useState<{ data: EvaluateResponse; ownerId: string; serialized: string; metadata: Metadata | null } | null>(null);
  let serialized = "";
  try { serialized = JSON.stringify(data); } catch { /* Malformed non-JSON data never receives highlights. */ }
  useEffect(() => {
    let active = true; setVerified(null);
    if (serialized && data.speaking_corrections && ownerId) verifiedSpeakingCorrections(data, ownerId).then(metadata => {
      if (active) setVerified({ data, ownerId, serialized, metadata });
    });
    return () => { active = false; };
  }, [data, ownerId, serialized]);
  return verified?.data === data && verified.ownerId === ownerId && verified.serialized === serialized ? verified.metadata : null;
}

/** Content inside the existing transcript card; never a new Result layout. */
export default function SpeakingCorrections({ transcript, metadata, supplied, notice }: {
  transcript: string; metadata: Metadata | null; supplied: boolean; notice?: string | null;
}) {
  const prefix = useId(), [showAll, setShowAll] = useState(false), [selected, setSelected] = useState<string[]>([]);
  const [focusDetail, setFocusDetail] = useState<string | null>(null);
  const details = useRef<Record<string, HTMLElement | null>>({}), highlights = useRef<Record<string, HTMLButtonElement | null>>({});
  const lastHighlight = useRef<HTMLButtonElement | null>(null);
  const items = metadata?.items ?? [], sorted = orderedSpeakingFindings(items), visible = showAll ? sorted : sorted.slice(0, 5);
  useEffect(() => { setShowAll(false); setSelected([]); setFocusDetail(null); }, [metadata, transcript]);
  useEffect(() => {
    if (!focusDetail) return;
    const element = details.current[focusDetail]; element?.focus(); element?.scrollIntoView?.({ block: "nearest" });
    setFocusDetail(null);
  }, [focusDetail, showAll]);
  function select(ids: string[], element: HTMLButtonElement) {
    lastHighlight.current = element; setSelected(ids);
    if (ids.some(id => !visible.some(r => r.id === id))) setShowAll(true);
    setFocusDetail(sorted.find(r => ids.includes(r.id))?.id ?? null);
  }
  function inTranscript(id: string) {
    setSelected([id]); const element = Object.values(highlights.current).find(el => el?.dataset.issues?.split(" ").includes(id));
    lastHighlight.current = element ?? null; element?.focus(); element?.scrollIntoView?.({ block: "nearest" });
  }
  return <div className="writing-annotations min-w-0 space-y-3" aria-label="Speaking transcript and corrections"
    onKeyDown={e => { if (e.key === "Escape") { setSelected([]); lastHighlight.current?.focus(); } }}>
    <div className="writing-answer rounded-xl bg-gray-50 p-3 text-sm leading-loose text-gray-700" aria-label="Original Speaking transcript">
      {speakingSegments(transcript, items).map(s => s.issueIds.length ? <button type="button" key={s.start} id={`${prefix}-span-${s.start}`}
        ref={el => { highlights.current[String(s.start)] = el; }} data-speaking-highlight data-issues={s.issueIds.join(" ")}
        className="writing-highlight" aria-label={`${s.issueIds.map(id => { const r = items.find(i => i.id === id)!; return `${labels[r.category]} ${r.kind === "ERROR" ? "finding" : "suggestion"} ${items.indexOf(r) + 1}`; }).join(", ")}: ${s.text}`}
        aria-controls={s.issueIds.map(id => `${prefix}-${id}`).join(" ")} aria-pressed={s.issueIds.some(id => selected.includes(id))}
        onClick={e => select(s.issueIds, e.currentTarget)}>{s.text}</button> : <span key={s.start}>{s.text}</span>)}
    </div>
    {!metadata && (supplied || Boolean(notice)) && <p role="status" className="text-xs text-gray-600">{notice || "Saved corrections could not yet be confirmed. Your original transcript and saved assessment remain available."}</p>}
    {metadata && <>
      <p className="text-xs text-gray-600">Accepted by an AI feedback check, not reviewed by a person. Your transcript is unchanged; other errors may remain.</p>
      {metadata.coverage.status === "PARTIAL" && <p role="status" className="text-xs text-gray-600">{metadata.coverage.limitation === "INSUFFICIENT_CONTEXT"
        ? "Partial review: some wording or context is uncertain. These suggestions concern the saved transcript, not proof of exactly what you said."
        : "Partial review: some findings or parts of the transcript could not be included. This is not a complete list of errors."}</p>}
      <p className="text-xs text-gray-500">Transcription can differ from what you said. No pronunciation or acoustic fluency judgment is made here.</p>
      {items.length > 0 ? <>
        <ul aria-label="Speaking finding categories" className="flex flex-wrap gap-2 text-xs">{Object.entries(labels).map(([key, label]) => {
          const count = items.filter(r => r.category === key).length;
          return count ? <li key={key} className="rounded-full border border-brand-100 bg-brand-50 px-2 py-1 text-brand-800">{label} · {count}</li> : null;
        })}</ul>
        <p className="text-xs text-gray-600">Select a highlight to read its details. {items.length > 5 ? "The five highest-priority findings are shown first." : "All recorded findings are shown."}</p>
      </> : <p className="text-sm text-gray-700">No local corrections were recorded. This does not guarantee error-free speech.</p>}
      <div id={`${prefix}-findings`} className="space-y-3" aria-label="Speaking correction details">
        {sorted.map((r, i) => <article key={r.id} hidden={!showAll && i >= 5} id={`${prefix}-${r.id}`} tabIndex={-1}
          ref={el => { details.current[r.id] = el; }} aria-label={`${labels[r.category]} detail ${items.indexOf(r) + 1}`} data-speaking-detail
          className={`writing-finding rounded-xl border p-3 space-y-2 text-sm ${selected.includes(r.id) ? "border-brand-500 bg-brand-50" : "border-gray-200 bg-white"}`}>
          <div className="flex flex-wrap items-center justify-between gap-2"><h4 className="font-700 text-gray-900">{labels[r.category]} · {r.kind === "ERROR" ? "AI-identified error" : "Optional improvement"}</h4><span className="text-xs text-gray-600">{r.priority.toLowerCase()} priority</span></div>
          <p className="whitespace-pre-wrap text-gray-700"><strong>Your words: </strong>{r.original}</p>
          <p className="whitespace-pre-wrap text-gray-700"><strong>Suggested correction: </strong>{r.suggestion}</p>
          <p className="text-gray-700">{r.explanation}</p>
          <button type="button" className="text-brand-700 underline text-xs focus-visible:outline-2 focus-visible:outline-offset-4" onClick={() => inTranscript(r.id)}>View finding {items.indexOf(r) + 1} in transcript</button>
        </article>)}
      </div>
      {items.length > 5 && <button type="button" className="rounded-lg border border-brand-200 px-3 py-2 text-sm font-600 text-brand-800 focus-visible:outline-2 focus-visible:outline-offset-4"
        aria-expanded={showAll} aria-controls={`${prefix}-findings`} onClick={() => setShowAll(value => !value)}>{showAll ? "Show Less" : `Show All (${items.length})`}</button>}
    </>}
  </div>;
}
