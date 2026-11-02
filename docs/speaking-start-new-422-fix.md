# Speaking Start New HTTP 422 fix

## 1. Baseline and observation

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. All existing uncommitted Speaking stabilization, lifecycle and temporary identity work is preserved. No real generation, verification, evaluation, STT, live database read/write, migration, commit, push or deployment was performed.

The supplied observation is two Start New POSTs returning HTTP 422 with `{"detail":"Please check the information and try again."}`. That status/message alone does not identify a failed field. Actual historical wire headers and body were not retained in this task; no claim is made to have captured them live.

## 2. Confirmed request-format defect and reproduction

`frontend/src/lib/speaking-pending.ts:startNewSpeaking` passed `JSON.stringify(...)` to `authenticatedFetch` without a Content-Type header. The shared helper explicitly preserves caller headers and does not choose Content-Type, to protect multipart uploads. Native fetch/Request assigns a string body **text/plain;charset=UTF-8** by default. FastAPI does not decode that media type as a JSON model object.

The offline native Request test proves the default media type. Another test exercises the actual `startNewSpeaking -> authenticatedFetch -> mocked fetch` path and proves the corrected request sends **application/json** and the exact selected session/action fields.

The actual backend route, with invented owned legacy data and mocked authentication/database boundaries, reproduces the **same HTTP 422 and exact sanitized response** when given the original text/plain string body. It records `REQUEST_BODY_FORMAT_INVALID` at `REQUEST_VALIDATION`, before material/lifecycle lookup and before writes. The identical IDs/body sent as application/json returns **200**, retires the valid legacy session, and preserves its STT metadata. This establishes a concrete producer/consumer defect independently of guessing from HTTP status. It does not assert which headers a historical worker actually received.

**Functional fix:** add `headers: { "Content-Type": "application/json" }` to this one JSON POST. The shared authenticatedFetch helper, FormData behavior, request model, ownership, CAS and lifecycle decisions are not relaxed.

## 3. Complete control flow

1. FastAPI resolves the existing route and its StartSpeaking model; the route-specific diagnostic wrapper starts before body/model validation.
2. Framework body parsing, authentication dependency and body validation run. StartSpeaking requires a UUID action_id, accepts UUID/null/missing expected_session_id, and forbids extra fields.
3. Endpoint validates/canonicalizes material UUID, checks Active Student, and authorizes the material.
4. It obtains the same per-owner/material process lock. If an expected session exists, read-only pending discovery checks owner/material/skill, null score, saved task/action/source, CEFR and transcript authority when present. A different current candidate is stale/409.
5. Lifecycle preparation scans same-context unfinished rows, filtering already abandoned rows, with the existing bounded pagination and defensive ownership checks.
6. No active rows: recover the prior canonical replacement action from a valid abandoned marker where appropriate, or authorize the normal empty-context action. Stale expected selection is rejected.
7. Active rows: require expected identity, reject a persisted action ID, and preserve protection against abandoning a newer tab's practice.
8. Retirement rereads each row, checks owner/material/skill/null score/lifecycle state, preserves existing answers/STT, and performs the existing score/lifecycle/receipt CAS writes, oldest first.
9. Only confirmed retirement yields the canonical replacement authorization. The endpoint itself performs no generation or other provider work.
10. All responses still pass through the existing safe public error handlers. Diagnostics never expose validation inputs or exception messages in the response.

## 4. Every Start New 422 branch

All actual 422 paths are framework `RequestValidationError` paths, sanitized by `backend/app/core/safe_errors.py:validation_error`. There is **no explicit 422 after endpoint/lifecycle retirement begins**.

| Origin / function | Fixed reason / diagnostic category | Write timing | Could match supplied status? |
| --- | --- | --- | --- |
| FastAPI request body parsing -> StartSpeaking validation | String/bytes body presented as a model object because media type is not JSON: `REQUEST_BODY_FORMAT_INVALID` | Before all lifecycle writes | Yes; exactly reproduced from the current frontend producer |
| FastAPI JSON decoding -> model validation | Malformed JSON, missing/null body, wrong JSON root/container: `REQUEST_INVALID` | Before all lifecycle writes | Possible from status alone; not produced by the observed valid JSON.stringify construction |
| `speaking_pending.StartSpeaking.action_id` | Missing required field or invalid UUID value/type: `ACTION_ID_INVALID` | Before all lifecycle writes | Possible from status alone; normal frontend uses a fresh UUID |
| `speaking_pending.StartSpeaking.expected_session_id` | Invalid non-null UUID value/type: `EXPECTED_SESSION_INVALID` | Before all lifecycle writes | Possible from status alone; normal frontend uses the pending API's validated UUID |
| `speaking_pending.StartSpeaking` extra=forbid | Unknown body fields: `REQUEST_INVALID` | Before all lifecycle writes | Possible from status alone; current producer sends exactly two recognized fields |

Material UUID conversion is **400**, missing route segment **404**, authentication **401**, Active Student/material denial **403**, missing material **404**, stale/used-action/state/CAS conflict **409**, busy lock **503**, database/ambiguous retirement failure **502**, and unexpected failure **500**. These cannot explain the supplied 422. They now have fixed diagnostics where backed by existing branches. Invalid saved replacement UUID remains 400. No status, validation predicate or retirement rule was weakened.

## 5. Legacy, expected-session and action contracts

Legacy is supported by the existing implicit ACTIVE rule: absent lifecycle marker is not an error. A generated legacy row needs no transcript; a transcribed row retains its server receipt/hash metadata. Tests cover both and show retirement succeeds with a valid old generation action and null score. Already abandoned rows are excluded and are not retired again. Completed rows, including score zero, are untouched. No real session JSON was read; the supplied UI's successful pending discovery and the request-format reproduction do not require exposing it.

The frontend pending validator projects a UUID session_id. The choice card sends that exact ID as expected_session_id; rediscovery must match it. The wire integration test verifies equality. A mismatch still fails 409, never bypasses stale-tab protection.

The card creates a fresh crypto.randomUUID action per mounted choice, separate from the old persisted action, and retains it in a ref throughout retries/rerenders. The backend rejects already persisted actions and returns the existing canonical action for valid replay after retirement. No ID-generation or canonical replay changes were necessary.

## 6. Two-POST audit

The log alone cannot establish whether the user clicked twice or sent sequential retries. The confirmation handler already uses `working.current` before its await, disables both buttons while pending, and resets after completion/failure. It is invoked by the button event, not a React effect. The shared fetch path makes one fetch and has no automatic HTTP retry. Selection's no-pending preparation is a different branch; a found pending session does not perform a preparation POST before confirmation.

Existing double-click tests prove at most one request in flight, and backend concurrent/replay tests prove canonical behavior. Sequential attempts after a fast 422 are allowed and can explain two log entries, but are not asserted as the historical cause. The in-flight guard was preserved unchanged.

## 7. Safe lifecycle diagnostics

New `backend/app/core/speaking_lifecycle_diagnostics.py` uses a route-specific APIRoute wrapper only for Start New, so it can capture model errors before the endpoint executes without changing global error handlers or other endpoints. It is enabled only when `GENERATION_DIAGNOSTICS=true` and APP_ENV is development/test. Production/disabled mode performs no diagnostic body inspection or file write. Diagnostics are non-fatal; sink failure does not change endpoint behavior.

Default file: `backend/.diagnostics/speaking_lifecycle.jsonl`, rotating at 64 KiB with three backups. Test runners redirect it to task-specific outputs. Allowed data only:

- Fresh diagnostic request_id; fixed stage/category; integer HTTP status.
- Booleans material_present, expected_session_present, action_id_present, pending_found, pending_match, retirement_started, retirement_completed, replacement_authorized.
- unfinished_count_bucket: NOT_SCANNED, 0, 1, 2-20, 21-100, 101-2000, OVER_LIMIT.

No session/action/material/user identifier values, email, transcript, prompt/context, answers, STT authority, provider data, headers, tokens, credentials, request bodies, database rows or exception messages are emitted. Only presence booleans are taken from the request body. Validation locations are classified in memory against fixed field names and never logged. Context is reset after every request.

Fixed categories reflect actual branches: REQUEST_INVALID, REQUEST_BODY_FORMAT_INVALID, ACTION_ID_INVALID, EXPECTED_SESSION_INVALID, MATERIAL_INVALID, ACTIVE_STUDENT_REQUIRED, AUTHENTICATION_FAILED, MATERIAL_FORBIDDEN, MATERIAL_NOT_FOUND, EXPECTED_SESSION_MISSING, EXPECTED_SESSION_STALE, ACTION_ALREADY_USED, UNFINISHED_SCAN_FAILED, UNFINISHED_SCAN_LIMIT, LIFECYCLE_METADATA_INVALID, LIFECYCLE_STATE_CONFLICT, CAS_RETIRE_FAILED, CAS_RETIRE_AMBIGUOUS, CANONICAL_ACTION_INVALID, REPLACEMENT_AUTH_FAILED, BUSY, OTHER_LIFECYCLE_FAILURE, SUCCESS. CAS failure is not falsely labelled an STT change: several competing conditions can make the same CAS fail.

## 8. Integrity and provider safety

The private versioned abandoned marker still merges with existing metadata, never deletes rows, never creates a score, and never changes completed History/Progress. No replacement is authorized after failed confirmation. UI keeps its choice/error state until successful acknowledgement. An ambiguous database acknowledgement may already have retired some rows; the existing oldest-first/canonical retry behavior handles that without authorizing an unconfirmed replacement. No claim of transaction-wide rollback is made.

Choice/lifecycle operations still perform zero generation, task verification, STT, evaluation or feedback verification. Tests mock data and block external network transports. This task made no live lifecycle request. The UI will normally start the existing generation flow after a successful real confirmation; the acceptance instructions below explicitly block that paid follow-on.

## 9. Exact production scope

Changed existing files:

1. `frontend/src/lib/speaking-pending.ts` — explicit JSON Content-Type only.
2. `backend/app/routes/speaking_pending.py` — route-specific diagnostic wrapper and fixed stage/failure observations.
3. `backend/app/services/speaking_lifecycle.py` — fixed branch observations/categories; existing retirement/CAS/authorization behavior unchanged.

New: `backend/app/core/speaking_lifecycle_diagnostics.py`.

No generation semantics, material-wide selection, visible context, STT/media, score/parser/verifier, Result/History/Progress, temporary identity, global error handler or migration changes. `speaking-start-new-baseline.json` and preservation evidence freeze all other production paths. Tests added: `backend/tests/test_speaking_start_new.py` and `frontend/tests/speaking-start-new-wire.test.tsx`; the existing API test expectation adds the explicit header. Other artifacts use the `speaking-start-new-` prefix.

## 10. Tests and regression

| Check | Result |
| --- | --- |
| New backend Start New/diagnostics tests | 12 passed |
| Focused Speaking regressions | 453 passed |
| Full backend suite | 1,045 passed |
| Focused frontend API/wire/lifecycle tests | 17 passed across 3 files |
| Full frontend suite | 423 passed across 34 files |
| TypeScript | Passed |
| Python compile | Passed |
| Vite production build | Passed; existing large-chunk warning remains |
| git diff --check | Passed; existing LF/CRLF conversion warnings only |
| Production preservation hashes | 172 baseline files compared; only the three listed existing files changed and one diagnostic module added |
| Real Start New / provider / live database mutation | Not run |

New tests reproduce original text/plain failure and corrected JSON success through actual request paths, exercise legacy generated/transcribed state, request validation categories, stale selection, action reuse, canonical replay, CAS failure/ambiguity, metadata privacy, context reset, production disabling and non-fatal sink failure. Existing lifecycle tests cover completed/foreign preservation, repeated supersession and concurrent/double-click behavior. The final diagnostic default was clarified to NOT_SCANNED after the full backend run; the 12 targeted tests, compile, TypeScript and build passed afterward. Focused counts are subsets and must not be added to full-suite totals.

Evidence is retained in the task-prefixed run logs and `docs/speaking-start-new-preservation.json`. All unrelated pre-existing production changes, including Reading, Listening and the temporary runtime identity, retain their baseline hashes. Changes remain uncommitted.

## 11. Migration and limits

No migration required or created; no Migration 010. All existing lifecycle concurrency/scan limits remain: process-wide serialization, no perfect database-enforced cross-worker uniqueness, bounded legacy scans and possible partial retirement on ambiguous writes. The historical request headers/body and live legacy row were not independently captured. The current producer bug is confirmed by source plus exact offline wire/route reproduction; the controlled real check verifies the running frontend/backend.

The temporary score-path identity tooling remains intact and does not fingerprint this new diagnostic/JSON header. Restart the current backend checkout and refresh the frontend before acceptance.

## 12. Exactly one controlled real Start New acceptance

After all offline regressions pass, **one** manual Start New lifecycle acceptance is authorized; this task does not authorize a paid generation/evaluation/STT retry.

1. Restart the backend cleanly from this checkout's backend directory and .venv using the explicit app-dir/reload-dir procedure in `speaking-live-worker-identity.md`. Use one worker. Enable the existing dev/test diagnostic opt-in without sharing .env or credentials. Refresh the local frontend to load the header fix.
2. **Before confirmation, block `*/api/ai/exercise*` in browser DevTools request blocking.** The successful UI normally starts generation automatically; blocking this follow-on is necessary for lifecycle-only acceptance with zero provider calls. If reliable blocking cannot be established, do not confirm through the UI yet.
3. As the test Student, select the same material and Speaking, open Unfinished Speaking Practice -> Start New Practice, then confirm **once**.
4. Inspect only the POST's Content-Type, response status and safe response shape. Expect application/json and HTTP 200 with a canonical action_id. Do not copy Authorization, cookies, IDs, request body or full headers into a report.
5. Expect local diagnostics stage/category SUCCESS, retirement completion/replacement authorization true for actual retirement, and no provider work. The generation request must remain blocked and must not reach the backend. Its visible generation error is expected during this lifecycle-only test. Do not press Retry.
6. If non-200, stop. Share only the latest metadata record/request_id/category/status from speaking_lifecycle.jsonl; no private state or repeated attempts. If an ambiguous write is reported, do not assume rollback or create a new action.
7. After a successful lifecycle-only check, leave generation blocked until a separate normal-generation acceptance is explicitly authorized. No cleanup/commit is authorized by this report.

SPEAKING START NEW 422 FIX COMPLETE — ONE CONTROLLED START NEW AUTHORIZED
