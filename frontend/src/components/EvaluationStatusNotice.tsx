export type EvaluationNotice = "CHECK" | "BUSY" | "UNCERTAIN" | "AVAILABLE" | "RETRY_REQUIRED"
  | "RETRY_CHECK" | "UNAVAILABLE" | "ACCESS_DENIED" | "CONFLICT";

const copy: Record<EvaluationNotice, [string, string]> = {
  CHECK: ["Check your evaluation", "Check the status of your last submission."],
  BUSY: ["Evaluation in progress", "Your answer is being processed. Wait a moment before checking again."],
  UNCERTAIN: ["Evaluation status is uncertain", "We could not confirm whether your evaluation was saved. Check status or look in History for a saved result."],
  AVAILABLE: ["Evaluation available", "No evaluation is running for this practice. You can choose to submit your original answer."],
  RETRY_REQUIRED: ["Evaluation can be retried", "You can choose to retry evaluation with your original answer."],
  RETRY_CHECK: ["Check before retrying", "Check evaluation status again to see whether another attempt is available."],
  UNAVAILABLE: ["Evaluation status unavailable", "Check again later or look in History for a saved result."],
  ACCESS_DENIED: ["Evaluation status could not be opened", "Check that you are signed in to the account that owns this practice."],
  CONFLICT: ["Submission could not be confirmed", "Check the status or open History to see if a result is already saved."],
};

const button = "rounded-lg px-3 py-2 text-sm font-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 disabled:opacity-50";

export default function EvaluationStatusNotice({ notice, checking, waiting, check, retry, continueSubmit, history }: {
  notice: EvaluationNotice; checking: boolean; waiting: boolean;
  check: () => void; retry?: () => void; continueSubmit?: () => void; history: () => void;
}) {
  const [title, description] = copy[notice];
  return <section aria-label="Evaluation status" className="mb-4 rounded-xl border border-gray-200 bg-gray-50 p-4 text-left">
    <div role="status" aria-live="polite" aria-atomic="true">
      <p className="font-700 text-sm text-gray-900">{checking ? "Checking evaluation status…" : title}</p>
      <p className="mt-1 text-sm text-gray-600">{description}</p>
    </div>
    <div className="mt-3 flex flex-wrap gap-2">
      {retry && <button type="button" onClick={retry} disabled={checking} className={`${button} bg-brand-600 text-white`}>Retry Evaluation</button>}
      {continueSubmit && <button type="button" onClick={continueSubmit} disabled={checking} className={`${button} bg-brand-600 text-white`}>Continue to Submit</button>}
      <button type="button" onClick={check} disabled={checking || waiting} className={`${button} border border-gray-200 bg-white text-gray-800`}>Check Status</button>
      <button type="button" onClick={history} className={`${button} text-brand-600`}>Open History</button>
    </div>
  </section>;
}
