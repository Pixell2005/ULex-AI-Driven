import { useContext, useEffect, useRef, useState, type RefObject } from "react";
import { UNSAFE_DataRouterContext, useBlocker } from "react-router";
import { userError } from "../lib/errors";

type Props = {
  enabled: boolean;
  completed: RefObject<boolean>;
  recoverable?: boolean;
  // Undefined for Reading/Listening/Writing: their confirmation is UI-only.
  beforeLeave?: () => Promise<void>;
};

function NavigationConfirmation(props: Props) {
  const current = useRef(props);
  current.current = props;
  const blocker = useBlocker(({ currentLocation, nextLocation }) =>
    current.current.enabled && !current.current.completed.current &&
    (currentLocation.pathname !== nextLocation.pathname || currentLocation.search !== nextLocation.search || currentLocation.key !== nextLocation.key));
  const busy = useRef(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const opened = blocker.state === "blocked";
  useEffect(() => {
    if (!opened) { setError(""); return; }
    const previous = document.activeElement as HTMLElement | null;
    box.current?.querySelector<HTMLButtonElement>("button")?.focus();
    const keyboard = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy.current) { event.preventDefault(); blocker.reset?.(); }
      if (event.key === "Tab") {
        const buttons = [...(box.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)") ?? [])];
        if (!buttons.length) { event.preventDefault(); return; }
        const first = buttons[0], last = buttons[buttons.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", keyboard);
    return () => { document.removeEventListener("keydown", keyboard); if (previous?.isConnected) previous.focus(); };
  }, [opened, blocker.reset]);
  if (!opened) return null;
  async function leave() {
    if (busy.current) return;
    busy.current = true; setWorking(true); setError("");
    try {
      // This callback exists only for explicit Speaking leave. No start action,
      // pending lookup, request signal or generation promise belongs here.
      await current.current.beforeLeave?.();
      blocker.proceed?.();
    } catch (e) { setError(userError(e)); }
    finally { busy.current = false; setWorking(false); }
  }
  return (<div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/30 p-4">
    <div ref={box} role="dialog" aria-modal="true" aria-labelledby="practice-leave-title" className="bg-white rounded-2xl shadow-xl p-6 w-full max-w-sm">
      <h2 id="practice-leave-title" className="text-lg font-700 text-gray-900">Leave this practice?</h2>
      <p className="text-sm text-gray-500 mt-2">{props.recoverable
        ? "You can check History for a saved result or return to this practice in this tab."
        : "Your current progress will be lost and will not be saved."}</p>
      {error && <p role="alert" className="text-sm text-red-600 mt-3">{error}</p>}
      <div className="flex gap-3 justify-end mt-6">
        <button disabled={working} onClick={() => blocker.reset?.()} className="px-4 py-2 rounded-xl bg-gray-100 text-sm font-600">Stay</button>
        <button disabled={working} onClick={leave} className="px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-600">{working ? "Leaving..." : "Leave Practice"}</button>
      </div>
    </div>
  </div>);
}

export default function PracticeLeaveGuard(props: Props) {
  const dataRouter = useContext(UNSAFE_DataRouterContext);
  const current = useRef(props);
  current.current = props;
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (current.current.enabled && !current.current.completed.current) { event.preventDefault(); event.returnValue = ""; }
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);
  return dataRouter ? <NavigationConfirmation {...props} /> : null;
}
