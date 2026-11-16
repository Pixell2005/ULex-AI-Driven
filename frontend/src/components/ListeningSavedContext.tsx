import { useEffect, useRef, useState } from "react";
import { generateSessionAudio, type EvaluateResponse } from "../lib/backend";
import { panelistSavedOnly } from "../lib/panelist-mode";

// Saved GET never synthesizes audio. Review audio requires an explicit action.
export default function ListeningSavedContext({ data }: { data: EvaluateResponse }) {
  const [url, setUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const active = useRef(true);
  const pending = useRef(false);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  const context = data.listening_context;
  if (!context || context.version !== 1 || typeof context.objective !== "string" || !["A1","A2","B1","B2","C1","C2"].includes(context.level)) return null;
  return <section className="bg-white rounded-2xl border border-gray-100 p-5 space-y-3" aria-label="Saved Listening task">
    <h2 className="font-700">Listening task · {context.level}</h2>
    <p className="text-sm text-gray-700">{context.objective}</p>
    <p className="text-xs text-gray-500">AI-generated voice. The transcript and explanations below belong to this saved task.</p>
    {panelistSavedOnly || context.audio_review_available !== true ? <p className="text-xs text-gray-500">{panelistSavedOnly ? "Audio playback is disabled in the panelist demo. You can read the saved transcript below." : "Review audio is unavailable for this saved practice."}</p> : url ? <audio controls src={url} aria-label="Saved Listening review audio" /> : <button disabled={busy} className="text-sm font-700 text-brand-600" onClick={async () => {
      if (pending.current) return;
      pending.current = true;
      setBusy(true); setError("");
      try {
        const blob = await generateSessionAudio(data.session_id);
        if (active.current) setUrl(URL.createObjectURL(blob));
      } catch { if (active.current) setError("Review audio could not be prepared. Your saved score and transcript remain available."); }
      finally { pending.current = false; if (active.current) setBusy(false); }
    }}>{busy ? "Preparing audio…" : "Prepare review audio"}</button>}
    {error && <p role="alert" className="text-sm text-error">{error}</p>}
  </section>;
}
