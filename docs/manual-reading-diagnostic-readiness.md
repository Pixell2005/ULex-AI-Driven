# Reading diagnostic instrumentation readiness

Date: 2026-10-08. Branch: `development`; HEAD unchanged at `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`.

## READY FOR ONE CONTROLLED MANUAL RETRY

The next exercise request can be diagnosed without retaining private content. This is an observability change, **not a fix for the unresolved real Reading 422**. The existing incident remains unattributed. No paid request or live application mutation was performed, and the retry was not executed. No commit, push, deployment or Phase 16F.3 work occurred.

## Files changed in this turn

Existing application/configuration files:

- `.gitignore`: ignore `backend/.diagnostics/`.
- `backend/app/core/config.py`: `GENERATION_DIAGNOSTICS` switch.
- `backend/app/main.py`: outer request diagnostic scope.
- `backend/app/core/safe_errors.py`: distinguish request-validation failures and capture only approved metadata.
- `backend/app/routes/ai.py`: stage, source/history, recovery and persistence accounting.
- `backend/app/services/source_windows.py`: record actual range offsets while preserving window boundaries and selection.
- `backend/app/services/exercise_design.py`: fixed candidate rejection categories and counters.
- `backend/app/services/grounding.py`: attach fixed diagnostic categories to existing exceptions.
- `backend/app/services/openai_service.py`: bounded per-attempt provider, candidate and fallback accounting.

New application/test files:

- `backend/app/core/generation_diagnostics.py`
- `backend/tests/test_generation_diagnostics.py`

New report/check helpers and artifacts: `docs/manual-reading-diagnostic-readiness.md`, `manual-reading-diagnostic-checks.py`, generated `manual-reading-diagnostic-backend-check.py`, `manual-reading-diagnostic-evidence-redirect.cjs`, `manual-reading-diagnostic-sql-check.mjs`, `manual-reading-diagnostic-preserve.py`, and their `manual-reading-diagnostic-*-run.txt`, `*-evidence.json`, `*-checks.json`, `*-expected-catalog.json` and `*-preservation.json` results. These preserve previous phase evidence instead of overwriting it.

The eight changed baseline application files match the intended instrumentation scope; all other 287-baseline source/migration/evidence entries remain unchanged. `.gitignore` and the new files are recorded separately above. No frontend production code or SQL migration changed. [Preservation comparison](manual-reading-diagnostic-preservation.json).

## Architecture and output

Only POST `/api/ai/exercise` is traced. A ContextVar scopes a separate metadata object to each request, beginning before FastAPI validation. Services update that object; one compact JSON line is emitted when the request finishes. There is no database table, provider-output capture, request-body log or response-body log.

Enabled only when **both** conditions hold:

- `APP_ENV` is `development` or `test`.
- `GENERATION_DIAGNOSTICS=true` (default true; set false to disable).

Even if configured true, production emits no diagnostic file record or diagnostic header. Local output is independent of working directory:

`D:\daniel\Semester 7\Skripsi 2\ULex\backend\.diagnostics\generation.jsonl`

Rotation: current file up to approximately 64 KiB, three backups (`.1`, `.2`, `.3`); one bounded record may extend the boundary slightly. Each trace has at most the existing three generation attempts and 64 recorded stage transitions; numerical fields are capped. Runtime files are ignored by Git (`git check-ignore` confirmed). Output failures leave the HTTP result intact and emit only a fixed “Generation metadata output unavailable” warning. Offline suite requests may already appear in this local file; correlate by ID rather than taking an arbitrary last line.

Enabled responses add **only** an opaque `X-ULex-Request-ID` response header. Stage/candidate/provider diagnostics never enter response bodies or the Student UI. No frontend change was needed; DevTools can inspect the header without changing CORS exposure.

## Exact recorded fields

Top-level allow-list:

`timestamp` (UTC ISO), server-generated `request_id`, validated UUID `action_id` and `material_id`, enum `skill`, enum `cefr`, `extracted_characters`, `window_start`, `window_end`, `window_length`, `history_sessions`, `history_questions`, `history_scores`, `provider_call_count`, `stages`, `final_stage`, `application_error_code`, `http_result`, `recovery_checked`, `durable_action_found`, `persistence_reached`, `persistence_succeeded`, `hard_valid_fallback_existed`, `fallback_used`, `attempts`.

Each attempt records:

`number`, `provider_started`, `provider_returned`, `provider_status_class`, `candidate_count_returned`, `candidate_count_parsed`, `candidate_count_retained`, `history_similar_questions`, `rejections`, `selection_failures`, `attempt_failures`, `last_stage`.

Unavailable fields are omitted, rather than fabricated. `application_error_code` is absent on success. Error codes are fixed: `request_validation`, `material_unreadable`, `material_insufficient`, `material_unavailable`, `generation_invalid`, `generation_unavailable`, `practice_unavailable`, `practice_unconfirmed`, `http_rejected`, `unexpected_failure`.

Forbidden: PDF/passage/script/question text, options, answer content, correct_index, evidence/source_quote, Writing answers, Speaking transcripts, Student names/emails/user IDs, JWTs, refresh tokens, API keys, cookies, passwords, signed/object URLs, full request/response bodies, provider error bodies, arbitrary exception messages and tracebacks. Neither exception stringification nor provider body serialization is used by diagnostics. UUID input is validated; unknown metadata keys and invalid enum values are dropped.

## Stage taxonomy and 422 distinction

`REQUEST_RECEIVED`, `REQUEST_VALIDATION`, `MATERIAL_VALIDATION`, `MATERIAL_LOAD`, `AUTHORIZATION`, `PROFILE_VALIDATION`, `ACTION_RECOVERY`, `HISTORY_LOAD`, `MATERIAL_LOCATOR`, `PDF_EXTRACTION`, `EMPTY_SOURCE`, `SOURCE_WINDOW`, `PROVIDER_SETUP`, `PROVIDER_CALL`, `PROVIDER_ENVELOPE`, `CANDIDATE_PARSE`, `CANDIDATE_VALIDATION`, `FINAL_SET_VALIDATION`, `HISTORY_PREFERENCE`, `PERSISTENCE`, `SUCCESS`.

Request/Pydantic validation records `REQUEST_VALIDATION` + `request_validation` + HTTP 422 + zero provider calls. It still returns the original generic safe response. An invalid generated exercise instead records `generation_invalid` and its last actual pipeline stage. Missing API configuration can be distinguished at `PROVIDER_SETUP` before any call. Locator/PDF/empty-source errors have separate stages. The trace retains the bounded stage sequence, not only the final status.

## Rejection taxonomy and counting

Fixed categories:

`INVALID_STRUCTURE`, `INVALID_QUESTION_COUNT`, `INVALID_OPTIONS`, `INVALID_CORRECT_INDEX`, `EVIDENCE_NOT_IN_SOURCE`, `EVIDENCE_NOT_IN_PASSAGE`, `ANSWER_NOT_SUPPORTED`, `NEGATION_MISMATCH`, `QUESTION_NOT_RELEVANT`, `BLUEPRINT_MISMATCH`, `DIFFICULTY_MISMATCH`, `DUPLICATE_WITHIN_SET`, `MALFORMED_PROVIDER_ENVELOPE`, `OTHER_VALIDATION_FAILURE`.

- `candidate_count_returned`: objective question-array length (zero if absent).
- `candidate_count_parsed`: candidates passing individual hard validation, before exact within-pool deduplication.
- `candidate_count_retained`: reusable pool actually retained by the existing algorithm across attempts (maximum 30); a different passage's candidates are not falsely reported as retained into the earlier passage's pool.
- `rejections`: rejected individual candidates, including exact pool duplicates.
- `selection_failures`: aggregate inability to assemble blueprint types or avoid within-set equivalence. These are not extra rejected candidates.
- `attempt_failures`: envelope/pool/final parsing failures. These are separately scoped and must not be added to candidate rejections as if they were more candidates.
- `history_similar_questions`: hard-valid selected questions meeting the existing recent-similarity/exact-repeat checks. This is a **preference count**, never a grounding rejection category. Fallback existence/use is recorded independently.

Numeric support remains part of `ANSWER_NOT_SUPPORTED`; the diagnostic does not invent a numeric rule. Fixed categories attach to the original exception type/message without changing its acceptance rule. Some structural text-field failures remain `INVALID_STRUCTURE`; categories are not claims of semantic completeness.

## Provider and persistence accounting

Each explicit provider invocation increments `provider_call_count` and sets `provider_started`. A returned completion sets `provider_returned`; exceptions do not. Status classes: `success`, `timeout`, `rate_limited`, `server_error`, `authentication_error`, `api_error`, `malformed_response`. A returned but unreadable envelope is marked malformed separately from transport failure. No status text/body is logged.

The existing maximum three model calls, SDK retry disabling and timeout remain unchanged. **One browser Retry can therefore make up to three paid model calls.** A recovered durable action makes no provider call. Recovery checked/found flags and persistence reached/succeeded flags distinguish recovery, pre-persistence failure and saved practice. No question/answer-key data is retained in diagnostics.

## Tests and behavior parity

| Check | PASS | FAIL | SKIPPED |
| --- | ---: | ---: | ---: |
| Diagnostic tests (included in backend total) | 13 | 0 | 0 |
| Full backend suite, including Reading/four skills/R-01–R-13 | 197 | 0 | 0 |
| Full frontend suite (20 files) | 256 | 0 | 0 |
| Isolated SQL suite, migrations 001–007 | 49 | 0 | 1 |
| TypeScript | PASS | — | — |
| Python compile, app/tests | PASS | — | — |
| Production build | PASS | — | — |
| `git diff --check` | PASS | — | — |

Diagnostic tests cover missing action_id, empty PDF text, three malformed envelopes, ten grounding failures per attempt, partial pool plus top-up (retained 2 then 5), history-only fallback, successful persistence, forbidden-field/output checks, provider error-body privacy, disabled/production parity, output-file failure, exact offsets for repeated source regions, and equality of provider prompt/transport parameters with and without tracing.

For ten invalid candidates, the trace records exactly ten `ANSWER_NOT_SUPPORTED` candidate rejections; the separate missing-blueprint selection failure is not miscounted as an eleventh candidate. The three-attempt history fallback has five history-similar questions per attempt and no candidate hard rejections.

Enabled/disabled responses have identical status and JSON; only the opaque correlation header differs. No retry count, generation prompt, source-window selection, question count, CEFR logic, history rule, grounding rule, candidate selection, transactional persistence or user-facing message was changed. Existing exception messages are preserved. Trace output I/O failure cannot replace a normal result.

SQL skip: true simultaneous multi-connection contention; PGlite is single-connection. Existing build chunk-size and Git line-ending warnings are non-blocking. No migration was applied or live SQL mutation performed.

Evidence: [check exits](manual-reading-diagnostic-checks.json), [backend](manual-reading-diagnostic-backend-run.txt), [frontend](manual-reading-diagnostic-frontend-run.txt), [SQL](manual-reading-diagnostic-sql-run.txt), [TypeScript](manual-reading-diagnostic-typescript-run.txt), [compile](manual-reading-diagnostic-compile-run.txt), [build](manual-reading-diagnostic-build-run.txt), [diff](manual-reading-diagnostic-diff-run.txt). The inherited SQL evidence's older method label mentions 001–005; the executed wrapper/results include 006 and 007.

## One controlled manual retry — user performs it

1. Keep the same signed-in heavy-history Student, **Daily Testing**, **Reading**, assigned CEFR and existing history. Do not reset anything or open multiple generation tabs.
2. Wait for the local backend reload/startup to finish. Ensure its environment is development/test and diagnostics are enabled. If needed, restart the local backend with `APP_ENV=development` and `GENERATION_DIAGNOSTICS=true`; leave its console open. Do not deploy anything.
3. Open browser DevTools → Network, enable **Preserve log**, and filter `exercise`. Leave DevTools open before clicking.
4. Click the existing **Retry once**. Wait for success or failure; do not click again or refresh/re-enter the exercise while it is generating. This may make up to three bounded paid provider calls, as the existing behavior requires. The assistant has not performed this action.
5. Select that POST `/api/ai/exercise`. Record only its HTTP status, the safe Response JSON, its Payload JSON (`action_id`, `material_id`, `level`, `skill`), and **the `X-ULex-Request-ID` response-header value**. Do not copy request headers, Authorization, cookies, tokens or credentials.
6. Open `backend/.diagnostics/generation.jsonl` (and `.1` if it rotated). Find the JSON line with that `request_id`; confirm its `action_id` matches the payload. Use the correlated line, not unrelated offline-test records. Share that metadata line and the safe response/payload if diagnosis is needed. The timestamp is UTC.
7. If no matching trace/header exists, stop. Check environment/reload/output warning; do not pay for another attempt to discover that logging was disabled. If successful, stop and record the session result; do not treat success as proof of the previous failure's cause.

The next trace can establish whether the failure occurred before any model call, which validation stage failed, how many candidates survived, whether history only selected a fallback, and whether persistence was reached. It deliberately cannot supply the actual rejected wording or prove that a linguistic rejection was mistaken; such review would need separately approved, carefully sanitized evidence. This instrumentation prepares a diagnosable retry, not automatic full acceptance.

STOP after this report. No retry was run; no Phase 16F.3, commit, push or deployment.
