# Speaking feedback verifier 502: diagnosis and boundary hardening

## Baseline and real evidence

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. Existing uncommitted generation/source/context, task diagnostics, feedback-contract repair, evaluation diagnostics, pending recovery and media/STT work was retained. Entry hashes: `speaking-feedback-verifier-baseline.json`.

The supplied real request `696646e7-66bd-4340-9f2c-d3c24d3732f2` returned 502. Attempt 1 failed FEEDBACK_PARSE with FEEDBACK_SCORE_INVALID. Attempt 2 parsed successfully, then failed at FEEDBACK_VERIFY with FEEDBACK_VERIFIER_UNAVAILABLE. Owner/transcript/receipt/provider flags were true, CEFR B1, public context absent as intended for SELF_CONTAINED, and persistence was never reached.

**Exact real verifier subcause: UNKNOWN.** The old trace does not record verifier transport, envelope, JSON or verdict progress. A read-only whitelist inspection found one matching record in the local evaluation log: HTTP 502, with verifier-started/returned/JSON/verdict fields absent. Only status and field-presence booleans were printed. Evaluator provider_started/returned flags describe the evaluator, not the independent verifier. They cannot prove a verifier response arrived. The correction-without-issue fix is not reopened: attempt 2 passed structural feedback parsing. No private capture, provider body or real transcript was inspected.

## Call graph and previous failure mapping

`evaluate_resumed_speaking → _evaluate_session → evaluate_speaking → speaking_feedback.evaluate → parse_corrective_feedback / parse → verify(kind='feedback') → request → SDK chat.completions.create → envelope → strict_json → verdict → deterministic score/CAS persistence only after True`.

Previous branches below all reached the broad FEEDBACK_VERIFIER_UNAVAILABLE/502 catch when they raised RuntimeError. Flags in this table describe code boundaries, not claims about the real request.

| File/function and condition | Internal failure before this task | Provider started / returned | JSON / verdict boundary | Previous HTTP |
|---|---|---|---|---|
| speaking_semantics.request: SDK create raises timeout, connection/API status or other Exception | Safe RuntimeError after provider failure handling | Yes / SDK did not return a completion | Neither | 502 |
| request: missing/empty choices, missing message/content attribute, refusal, length/content_filter finish | ValueError; verify wraps to RuntimeError | Yes / yes | Neither | 502 |
| strict_json/request: null/empty/oversized/non-JSON/fenced content, duplicate keys, NaN/Infinity | ValueError; verify wraps to RuntimeError | Yes / yes | Envelope passed; JSON failed | 502 |
| request: local decoder RuntimeError including recursion failure | RuntimeError propagated | Yes / yes | Envelope passed; JSON incomplete | 502 |
| verdict/invalid: not an object, missing/extra keys, index not strict integer 0, check not bool, reason not fixed enum string | RuntimeError | Yes / yes | JSON parsed, verdict reached but invalid | 502 |
| verdict/invalid: all checks true with negative reason, or any false with ACCEPTED | RuntimeError | Yes / yes | Types/fields passed, consistency failed | 502 |
| Unexpected local RuntimeError in verifier | RuntimeError | Depends on failure point | Depends | 502 |

Additional audit finding: unexpected local ValueError from verdict could be misrouted to the evaluator's generic ValueError repair and eventually 422; unexpected TypeError/KeyError/etc. could escape as 500. Payload serialization/setup errors could also escape before request. These are independently proven classification defects, not proof of this real 502 subcause. New offline reproducers verify their safe 502 classification.

## Fix implemented and six-way distinction

Added a fixed `FeedbackVerifierUnavailable(RuntimeError)` carrying only one allow-listed category and the existing safe unavailable message. Feedback-only boundaries distinguish:

1. FEEDBACK_VERIFIER_TRANSPORT_FAILURE: SDK create raises, before a completion return.
2. FEEDBACK_VERIFIER_ENVELOPE_INVALID: completion returned; envelope/refusal/truncation validation fails.
3. FEEDBACK_VERIFIER_JSON_INVALID: envelope accepted; strict JSON validation fails.
4. FEEDBACK_VERIFIER_SCHEMA_INVALID: JSON decoded; exact keys/index/boolean/reason types or enum fail.
5. FEEDBACK_VERIFIER_VERDICT_INVALID: schema passes; boolean/reason acceptance consistency fails.
6. FEEDBACK_VERIFIER_INTERNAL_FAILURE: unexpected local setup/serialization/decoder/verdict failure.

All unavailable states are still 502 and never accepted or persisted. Valid semantic rejection still returns False and follows the existing bounded feedback regeneration/422 behavior. True is returned only for the unchanged exact valid all-true/ACCEPTED verdict. There is no fallback acceptance, new model, repair model, extra retry or early persistence.

The shared verify implementation now has a feedback-only safety wrapper. Task verification retains its existing checks, prompt, schema, diagnostic categories and request behavior. The strict_json function and task_response_format function are unchanged. Task/generation regressions pass.

The evaluator preserves the typed subcategory instead of overwriting it with the broad unavailable category. Untyped unexpected verifier RuntimeError is classified as internal rather than guessed to be transport. Functional error classification is independent of whether diagnostic output is enabled or writable.

This corrects exception classification and observability. **It does not claim that the unknown real outage/response defect is fixed.** No schema/model/response coercion was introduced to speculate about that failure.

## Verifier request, schema and installed SDK audit

Both task and feedback verification use the same request helper, Chat Completions SDK API and configured OPENAI_MODEL. Current non-secret local configuration is `gpt-4o-mini`; installed OpenAI SDK is 1.57.4. SDK AsyncCompletions.create declares response_format, and JSON-object/JSON-schema parameter types are installed. Evidence: `speaking-feedback-verifier-sdk-evidence.json`.

An actual AsyncOpenAI client with an in-process httpx.MockTransport serializes the feedback request and parses its synthetic response without network/DNS or real credentials. It confirms the exact local SDK call shape: model from settings, response_format JSON object, max_tokens 600, temperature 0. This proves local serialization compatibility; it does NOT prove current remote availability or guarantee live output compliance.

| Aspect | Speaking task verifier | Speaking feedback verifier |
|---|---|---|
| Helper/API/model | Same request / chat.completions.create / OPENAI_MODEL | Same |
| Caller client | Generation client, retries 0, timeout 45 seconds | Evaluator client, retries 0, timeout 60 seconds |
| Verifier budget | 600 tokens, temperature 0 | Same |
| Response format | strict JSON Schema | JSON object mode, unchanged |
| Required local fields | candidate_index, 10 strict booleans, reason_code | candidate_index, 12 strict booleans, reason_code |
| Extra properties | Provider schema additionalProperties=false; local exact-key check | Prompt exact object; local exact-key check; JSON mode does not enforce additionalProperties |
| Nullable verdict fields | None | None |
| Acceptance | Strict int candidate_index=0; all booleans true iff reason_code=ACCEPTED | Same rule |
| Reasons | Same existing 14 fixed strings | Same |

No explicit extra accepted/verdict field exists: acceptance is derived from the checks and reason consistency. Strings/floats/bools as index, numeric/string/null checks, reason arrays/explanations/aliases and unknown keys remain invalid. The feedback response format is different from the already-hardened task path, but this difference alone is NOT proof of the real failure. Switching formats globally or presuming a network outage would be speculative, so neither was done.

The real attempt-1 score category can refer to advisory overall score or criterion/breakdown score validation. Parser representation remains strict integer 0–100, excluding bool, float, string, null and out-of-range values. The producer already states integer scores; the exact offending value/field is unavailable. No scoring relaxation or unrelated score-contract change was made.

## Verifier input and semantic integrity

The verifier receives the original server transcript, exact saved task, server CEFR/expectations, trusted source projection, rubric/score bands, candidate_index=0 and structurally validated proposed feedback with the server-recomputed total. Saved instruction is within the trusted source projection. Proposed feedback remains the existing provider dictionary after structural validation, rather than a new review-only schema; no unrelated payload redesign was made.

For v2 SELF_CONTAINED the trusted source has student_visible_context=null; that is valid. For v2 grounded tasks it contains the exact saved public context. Private quote/window/expected-response fields are excluded by the existing v2 grading projection and are not introduced here. Existing v1 legacy-evidence compatibility is unchanged.

The independent semantic policy and 12 checks are unchanged: transcript faithfulness, real corrections, matched explanations, supported facts/praise, relevant/consistent model answer, English/CEFR, calibrated scores and no acoustic claims. Learner grammar is never corrected before grading. The four rubric dimensions and deterministic `(sum(scores)+2)//4` total are unchanged.

## Diagnostic metadata

Per-attempt and top-level fixed flags now include:

`verifier_started`, `verifier_returned`, `verifier_envelope_valid`, `verifier_json_valid`, `verifier_verdict_reached`, `verifier_verdict_valid`.

An attempt starts with all six false. Progress marks only completed boundaries. SDK create raising an API status error can have received an HTTP response internally, but verifier_returned remains false because it did not return a completion; that flag is not a raw HTTP arrival indicator. Verdict-valid is true for BOTH legitimate acceptance and legitimate negative verdicts, while semantic_accepted distinguishes them.

Only the six fixed categories, booleans and existing bounded attempt/stage metadata are stored. No reason text/code from the provider, feedback, transcript, prompt/context, source, raw exceptions, hashes, credentials or provider bodies are logged. Disabled diagnostics and sink failure preserve HTTP, provider count and persistence behavior. Existing local-only gating and bounded rotation remain intact.

## Persistence and scope

Persistence/idempotency code is unchanged: same session, owner binding, saved task/transcript, receipt/score-null CAS and completed duplicate recovery. Accepted feedback saves once; all verifier errors and exhausted semantic rejection tests save nothing. Pending recovery, STT/media and frontend files are unchanged from entry hashes.

Production files changed:

- backend/app/services/speaking_semantics.py: fixed feedback-only exception/boundary classification and observations; task semantics/format preserved.
- backend/app/services/speaking_feedback.py: preserve the verifier's typed category rather than collapse it.
- backend/app/core/evaluation_diagnostics.py: fixed verifier categories and bounded boolean flags.

Added backend/tests/test_speaking_feedback_verifier.py (17 tests). Historical preservation allow-lists in test_speaking_feedback_contract.py, test_speaking_pending.py and test_speaking_evaluation_422.py explicitly permit this later semantic boundary change. The new current preservation test freezes every other recorded production file. All prior uncommitted work remains intact.

Evidence helpers/logs use the speaking-feedback-verifier- prefix and isolate offline diagnostics from live files. No migration is needed or created; migrations 001–009 are unchanged. No live data read/mutation, real evaluation/verifier/generation/STT, commit, push or deployment was performed.

## Tests and regression

New tests cover transport; missing/refused/truncated envelopes; malformed/fenced/duplicate/nonstandard JSON; wrong index/booleans/reasons/extra keys; verdict consistency; internal serialization/decoder/verdict failures; valid accepted and rejected verdicts; exact null/public-context input; same-session save/duplicate recovery; disabled diagnostics; sink failure; privacy; and the latest two-attempt shape (score invalid, then parsed feedback and verifier failure). The installed SDK MockTransport test adds offline serialization proof.

| Check | Result | Evidence |
|---|---|---|
| New verifier boundary / installed SDK tests | 17 passed | speaking-feedback-verifier-targeted-run.txt |
| Complete focused Speaking | 385 passed, 0 failed | speaking-feedback-verifier-focused-run.txt |
| Full backend | 977 passed, 0 failed | speaking-feedback-verifier-backend-run.txt |
| Full frontend | 410 passed across 32 files | speaking-feedback-verifier-frontend-run.txt |
| TypeScript | PASS, exit 0 on standalone rerun | speaking-feedback-verifier-typescript-run.txt |
| Python compile | PASS, exit 0 | speaking-feedback-verifier-compile-run.txt |
| Production build | BLOCKED by native/process out-of-memory, two attempts | speaking-feedback-verifier-build-run.txt; speaking-feedback-verifier-build-memory-failure-run.txt |
| Git diff whitespace check | PASS | Final git diff --check |

All required suites were run with synthetic/mocked provider/database boundaries. Backend suite isolation retains the previous seven test-only Listening defaults without changing `.env` or production settings. Windows initially failed to initialize bundled PowerShell with an out-of-memory error; the installed Windows PowerShell shell allowed work to continue. An initial compiler stack failure resolved on a serial TypeScript rerun. The standalone Vite build failed allocating native memory. A second attempt used process-local RAYON_NUM_THREADS=1 and a 512 MiB JS heap; it also failed with native/V8 allocation errors while transforming. No source/configuration changes were made for these resource failures. Current frontend source hashes are unchanged from entry, but the current production build is NOT claimed to pass. Rerun it after memory is available. No real provider acceptance is counted as passed.

## Remaining limitations and retry decision

The real verifier subcause remains unknown because the supplied trace predates boundary flags/categories. Local SDK compatibility and successful mocked verdicts cannot establish that the live verifier will return a valid response. Current JSON mode remains probabilistic; invalid responses still fail closed. Proposed feedback is structurally validated but the existing parser does not impose an exact provider top-level key set; a broader payload/schema change is deferred rather than inferred to be this cause. Production build verification is additionally blocked by current machine memory availability, despite passing frontend tests and TypeScript.

**Exactly one further real retry is NOT authorized by this report.** The previous authorization was consumed. The work achieves safe diagnosis/classification, not a proven repair of the real verifier blocker. No automatic retry was added or performed.

If a separate explicit diagnostic retry is later authorized: retain the SAME owning Student/material/pending session and original accepted transcript; keep generation and POST transcription blocked in DevTools; confirm safe pending recovery; load this backend in development with evaluation diagnostics enabled; click Retry Evaluation exactly once; stop and report only HTTP/attempt/fixed category and six verifier flags. Do not share transcript, feedback, context, reason text, provider bodies, credentials or hashes. A valid accepted response must pass verifier validation before persistence; otherwise do not repeat the paid request until the precise subcause is assessed.

SPEAKING FEEDBACK VERIFIER 502 DIAGNOSIS COMPLETE — RETRY NOT YET AUTHORIZED
