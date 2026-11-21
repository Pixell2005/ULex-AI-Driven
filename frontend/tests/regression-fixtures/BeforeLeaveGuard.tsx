import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";

import { UNSAFE_DataRouterContext, useBlocker } from "react-router";

import { userError } from "../../src/lib/errors";



type Policy = { enabled: boolean; beforeLeave: () => Promise<void> };

const Context = createContext<{ policy: React.MutableRefObject<Policy>; complete: () => void } | null>(null);



// Registered only while an Exercise is mounted. This gates non-router sign-out
// before Auth is cleared; all other screens retain their normal behavior.
let externalRequest: (() => Promise<boolean>) | null = null;
export function requestPracticeLeave(): Promise<boolean> {
  return externalRequest ? externalRequest() : Promise.resolve(true);
}

function LeaveDialog({ onStay, onLeave }: { onStay: () => void; onLeave: () => Promise<void> }) {
  const busy = useRef(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const previousFocus = useRef(document.activeElement as HTMLElement | null);
  useEffect(() => {
    const keyboard = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy.current) { event.preventDefault(); onStay(); }
      if (event.key === "Tab") {
        const buttons = [...(box.current?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)") ?? [])];
        if (!buttons.length) { event.preventDefault(); return; }
        const first = buttons[0], last = buttons[buttons.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    };
    document.addEventListener("keydown", keyboard);
    return () => { document.removeEventListener("keydown", keyboard); if (previousFocus.current?.isConnected) previousFocus.current.focus(); };
  }, [onStay]);
  async function leave() {
    if (busy.current) return;
    busy.current = true; setWorking(true); setError("");
    try { await onLeave(); }
    catch (e) { setError(userError(e)); }
    finally { busy.current = false; setWorking(false); }
  }
  return <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/30 p-4">
    <div ref={box} role="dialog" aria-modal="true" aria-labelledby="practice-leave-title" className="bg-white rounded-2xl shadow-xl p-6 w-full max-w-sm">
      <h2 id="practice-leave-title" className="text-lg font-700 text-gray-900">Leave this practice?</h2>
      <p className="text-sm text-gray-500 mt-2">Your current progress will be lost and will not be saved.</p>
      {error && <p role="alert" className="text-sm text-red-600 mt-3">{error}</p>}
      <div className="flex gap-3 justify-end mt-6">
        <button autoFocus disabled={working} onClick={onStay} className="px-4 py-2 rounded-xl bg-gray-100 text-sm font-600">Stay</button>
        <button disabled={working} onClick={leave} className="px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-600">{working ? "Leaving..." : "Leave Practice"}</button>
      </div>
    </div>
  </div>;
}

function NavigationBlock({ policy }: { policy: React.MutableRefObject<Policy> }) {
  const blocker = useBlocker(({ currentLocation, nextLocation }) => policy.current.enabled &&
    (currentLocation.pathname !== nextLocation.pathname || currentLocation.search !== nextLocation.search || currentLocation.key !== nextLocation.key));
  if (blocker.state !== "blocked") return null;
  return <LeaveDialog onStay={() => blocker.reset?.()} onLeave={async () => {
    await policy.current.beforeLeave(); policy.current.enabled = false; blocker.proceed?.();
  }} />;
}

function ExternalLeave({ policy }: { policy: React.MutableRefObject<Policy> }) {
  const [requested, setRequested] = useState(false);
  const resolve = useRef<((allow: boolean) => void) | null>(null);
  useEffect(() => {
    const request = () => {
      if (!policy.current.enabled) return Promise.resolve(true);
      if (resolve.current) return Promise.resolve(false);
      return new Promise<boolean>(done => { resolve.current = done; setRequested(true); });
    };
    externalRequest = request;
    return () => { if (externalRequest === request) externalRequest = null; resolve.current?.(false); resolve.current = null; };
  }, [policy]);
  function finish(allow: boolean) { const done = resolve.current; resolve.current = null; setRequested(false); done?.(allow); }
  return requested ? <LeaveDialog onStay={() => finish(false)} onLeave={async () => {
    await policy.current.beforeLeave(); policy.current.enabled = false; finish(true);
  }} /> : null;
}

export default function PracticeLeaveGuard({ children }: { children: ReactNode }) {

  const policy = useRef<Policy>({ enabled: false, beforeLeave: async () => {} });

  const dataRouter = useContext(UNSAFE_DataRouterContext);

  useEffect(() => {

    const warn = (event: BeforeUnloadEvent) => {

      if (policy.current.enabled) { event.preventDefault(); event.returnValue = ""; }

    };

    window.addEventListener("beforeunload", warn);

    return () => window.removeEventListener("beforeunload", warn);

  }, []);

  return <Context.Provider value={{ policy, complete: () => { policy.current.enabled = false; } }}>

    {children}{dataRouter && <NavigationBlock policy={policy} />}<ExternalLeave policy={policy} />

  </Context.Provider>;

}



export function usePracticeLeave(enabled: boolean, beforeLeave: () => Promise<void>) {

  const context = useContext(Context);

  useEffect(() => {

    if (context) context.policy.current = { enabled, beforeLeave };

  }, [context, enabled, beforeLeave]);

  return context?.complete ?? (() => {});

}

