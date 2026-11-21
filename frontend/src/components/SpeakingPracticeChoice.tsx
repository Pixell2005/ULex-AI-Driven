import { useRef, useState } from "react";
import { type PendingSpeaking, startNewSpeaking } from "../lib/speaking-pending";
import { userError } from "../lib/errors";

export default function SpeakingPracticeChoice({ pending, materialId, onResume, onNew }: {
  pending: PendingSpeaking; materialId: string; onResume: () => void; onNew: (action: string) => void;
}) {
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const action = useRef(crypto.randomUUID());
  const working = useRef(false);
  async function start() {
    if (working.current) return;
    working.current = true; setBusy(true); setError("");
    try { onNew(await startNewSpeaking(materialId, pending.session_id, action.current)); }
    catch (e) { setError(userError(e)); }
    finally { working.current = false; setBusy(false); }
  }
  return <div className="max-w-md mx-auto bg-white rounded-2xl border border-gray-100 p-8 shadow-sm" role="dialog" aria-modal="true" aria-label={confirm ? "Start a new practice?" : "Unfinished Speaking Practice"}>
    <h2 className="text-xl font-800 text-gray-900 mb-3">{confirm ? "Start a new practice?" : "Unfinished Speaking Practice"}</h2>
    <p className="text-sm text-gray-500 mb-6">{confirm ? "Your unfinished practice will be abandoned and will not appear in History." : "You have an unfinished Speaking practice for this material. Choose how to continue."}</p>
    {error && <p role="alert" className="text-sm text-red-600 mb-4">{error}</p>}
    <div className="flex flex-col gap-3">
      <button disabled={busy} className="rounded-xl py-3 bg-brand-600 text-white font-700" onClick={confirm ? start : onResume}>{confirm ? (busy ? "Starting…" : "Start New Practice") : "Resume Practice"}</button>
      <button disabled={busy} className="rounded-xl py-3 border border-gray-200 text-gray-700 font-600" onClick={() => setConfirm(!confirm)}>{confirm ? "Cancel" : "Start New Practice"}</button>
    </div>
  </div>;
}
