# Safe outbound ConnectTimeout diagnostics

## Baseline and scope

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. All existing uncommitted stabilization and practice-recovery work is preserved. This task performed no real provider call, live database mutation, migration, reset, commit, push or deployment.

Before editing, `outbound-transport-baseline.json` recorded 175 production-file SHA-256 hashes. `outbound-transport-allowlist.json` permits exactly two paths:

- Existing `backend/app/services/supabase_service.py`: one import and observational spans around the existing material metadata and private download client blocks.
- New `backend/app/core/outbound_transport_diagnostics.py`: development/test-only fixed transport metadata.

Only that one existing production file changed, plus the new module. All 174 other baseline production files remain byte-for-byte unchanged. `outbound-transport-preservation.json` and `outbound-transport-production.patch` retain exact evidence. `outbound-transport-before-supabase_service.py.txt` retains the pre-instrumentation helper bytes.

No frontend production file changed. The recovered minimal confirmation, AppShell, request helpers, generation action lifetime/deduplication, AbortController ownership and no-Resume behavior are frozen. Reading/Listening generation/semantics/scoring/audio/TTS, Speaking source viability/STT/evaluation/feedback, History/Progress/Result, PDF extraction, `routes/ai.py`, existing generation diagnostics, config and every Supabase migration/Edge Function remain unchanged.

## Unresolved real symptom

The reported symptom remains later Reading/Listening generation failures, including HTTP 500 with `ConnectTimeout`, and reported improvement after restarting the backend. Earlier saved metadata places some failures at MATERIAL_LOAD/PDF_EXTRACTION before any provider call, and a separate Listening error at the semantic verifier. It does not establish why connections failed or implicate the confirmation UI.

The existing Supabase helpers let `httpx.ConnectTimeout` escape rather than converting it to RuntimeError. The material/PDF route's RuntimeError mapping therefore does not catch that class; the existing global handler returns safe HTTP 500. This instrumentation preserves that behavior. It identifies a future failure's exact instrumented dependency/stage without claiming to fix its cause.

## Actual outbound boundaries

| Existing boundary | Actual call path | Fixed category / stage |
| --- | --- | --- |
| `supabase_get_one` | `/api/ai/exercise` -> material metadata load -> existing HTTPX REST GET | SUPABASE_METADATA / MATERIAL_LOAD |
| `supabase_download_object` | `/api/ai/exercise` -> unchanged `extract_from_private_storage` -> existing HTTPX private object GET | SUPABASE_STORAGE_DOWNLOAD / PDF_EXTRACTION |

No new outbound operation was added. The original URLs, headers, query construction, service-role use, timeout arguments, body reads, result validation, returns and exceptions remain intact. Diagnostics wrap client creation, GET/body consumption and client closure, then emit after the client context has exited. Application JSON/PDF validation still occurs in its original position outside that transport span. HTTP_SUCCESS means the outbound HTTP exchange returned 200, not that all later exercise validation succeeded.

The logger reads the existing `generation_diagnostics._current` ContextVar. It requires an existing server-generated UUID request_id, skill reading/listening and the exact matching stage. It copies only those three validated fields, not the trace dictionary. Consequently no edit to `routes/ai.py`, request middleware, request models or headers is needed. A route-level test verifies correlation with the existing X-ULex-Request-ID response header.

Other skill/stage calls to the shared helpers produce no transport records. Auth/profile/history/RPC/provider/TTS calls and other routes are outside these two diagnostic boundaries. Absence of a record is not evidence that every outbound dependency was healthy.

## HTTPX client lifetime and timeout audit

The installed runtime is HTTPX 0.28.1; local library source and real-client mock-transport tests were inspected. `outbound-transport-client-audit.json` records the numeric settings.

| Phase timeout | Metadata | Private Storage download |
| --- | --- | --- |
| Connect | 10 seconds | 30 seconds |
| Pool | 10 seconds | 30 seconds |
| Read | 10 seconds | 30 seconds |
| Write | 10 seconds | 30 seconds |

Metadata retains `_TIMEOUT = httpx.Timeout(10.0)`; Storage retains `httpx.Timeout(30.0)`. These are per-phase HTTPX timeouts, not new overall deadlines. No timeout increase, retry, delay, sleep or restart policy was introduced.

Each invocation creates a fresh synchronous `httpx.Client` in its existing `with` block; the client/pool is not shared across helper calls. Context exit closes it on normal return and exceptions. Calls use eager `client.get`, not streaming mode. In this installed HTTPX implementation, non-streaming send reads the body before returning; normal consumption closes the response stream, and a body-read exception closes the response before re-raising. Mock transports exercise real clients/streams and assert closure on success, ConnectTimeout and partial-body ReadTimeout.

The code is synchronous at these boundaries. A browser disconnect does not reliably interrupt a synchronous server-side download. Cancellation can be delivered after the blocking call yields; when Python unwinds through the with block, its existing cleanup runs. An injected CancelledError test confirms client closure and unchanged cancellation propagation. Abrupt process termination is outside that guarantee. No diagnostic code owns, shares or changes an application request controller or cancellation signal.

## Diagnostic design and privacy

Output: `backend/.diagnostics/outbound_transport.jsonl`.

Enabled only when both the existing GENERATION_DIAGNOSTICS flag is true and APP_ENV is exactly development/test after normalization. An eligible generation ContextVar is additionally required. Production performs no diagnostic clock read, file/directory creation or log emission. No new environment variable or config default was added.

Each record contains only:

- request_id: existing independently generated diagnostic UUID, never action/material/user identity.
- skill: reading or listening.
- stage: MATERIAL_LOAD or PDF_EXTRACTION.
- operation_category: SUPABASE_METADATA or SUPABASE_STORAGE_DOWNLOAD.
- client_scope: PER_CALL_CONTEXT_MANAGER.
- attempt: 1, the helper invocation's single existing outbound attempt; not the model-generation attempt counter.
- outcome: HTTP_SUCCESS, HTTP_ERROR, EXCEPTION or CANCELLED.
- exception_class: null or a fixed HTTPX/cancellation class name; unknown exception classes become OTHER_EXCEPTION.
- elapsed_bucket: LT_250MS, 250MS_1S, 1S_5S, 5S_10S or 10S_PLUS.
- http_status_class: optional 1XX through 5XX when a response status was available.

Elapsed buckets cover the client/outbound/cleanup boundary and exclude the subsequent diagnostic write. There are no exact timestamps or exact durations in this new file. File order plus request_id supports correlation. The sink rotates at 64 KiB with three backups and uses a per-process initialization lock and logging's thread synchronization. It does not introduce a shared HTTP client. Use one worker for the controlled sequence; cross-process file rotation and abrupt-termination delivery are not guaranteed.

URLs, hostnames, paths, bucket/object names, signed URLs, query parameters, headers, keys/JWT/tokens, user/material IDs, emails, content, prompts, provider bodies, exception messages and arbitrary exception class names are never passed to the sink. Tests inject sentinels through request fields, response content and exceptions and confirm they are absent. Logger formatting contains only the JSON record. Its quiet error handler prevents logging failures from printing private exception messages or paths. Context, clock, serialization and sink failures are non-fatal; original results/errors and resource cleanup remain authoritative.

## HTTP status and error behavior

**HTTP behavior did not change.** ConnectTimeout is re-raised as the identical original exception object. Actual metadata and private-PDF route tests still return HTTP 500, with the same safe public JSON when diagnostics are on or off. Non-200 existing HTTP failures still follow the existing RuntimeError mappings. The diagnostic module never wraps or suppresses the application exception.

A later scoped remediation could deliberately convert a transport timeout to an existing safe upstream RuntimeError/502 mapping. That would change public status classification and should be a separate decision after evidence collection. It is not necessary for diagnostic correctness and was not implemented.

## Mocked reproduction, cleanup and sequential proof

The new tests use actual HTTPX clients with mock transports/streams, not remote Supabase or providers. They prove metadata success, metadata/storage ConnectTimeout categorization, unchanged exception identity, optional status class, elapsed boundaries, unknown-class privacy, disabled production/flag behavior, safe real rotating-file output, sink/context failure tolerance, cancellation/partial-read cleanup and a later success using a distinct closed client after a timeout.

Actual FastAPI route tests verify the inner generation request_id matches the public diagnostic header, and the metadata/storage timeout still produces the existing safe HTTP 500. Previous same-worker recovery tests also remain passing: sequential Reading, sequential Listening, both cross-skill orders, and failures followed by success in one ASGI process/thread/event loop. No worker restart or injected delay is used to obtain success.

Existing historical preservation tests now normalize only the two exact diagnostic spans/import. The adapter reconstructs the entire pre-instrumentation helper AST and requires full equality before returning the original recorded bytes. It does not skip the helper or permit changes to calls, timeout values, parsing, exception mappings, ownership or any other function. An independent new preservation test freezes every other production path.

## Regression results and exact test changes

| Check | Result |
| --- | --- |
| New transport diagnostic tests | 19 passed |
| Practice recovery same-worker/backend probes | 9 passed |
| Recovered before/after sequential frontend tests | 9 passed within the full frontend suite |
| Reading focused | 179 passed |
| Listening focused | 156 passed |
| Speaking focused including lifecycle/viability | 480 passed |
| Writing-named subset | 6 passed; shared cases also run in full suite |
| Full backend | 1,100 passed |
| Full frontend | 447 passed across 36 files |
| TypeScript | Passed |
| Python compile | Passed |
| Vite production build | Passed; existing large-chunk warning only |
| git diff --check | Passed; existing line-ending conversion warnings only |
| Production preservation | 1 existing helper changed, 1 module added; all 174 other baseline files unchanged |
| Real diagnostic sequence | Not performed; one controlled manual run authorized below |

Focused counts overlap full-suite counts and must not be added to them. The initial full run's two failures were historical byte comparisons of the now-instrumented helper, not functional regressions. Both now use the same whole-module AST-checked wrapper removal; the final complete suite passes without weakening transport or skill expectations.


New test files: `backend/tests/test_outbound_transport.py` and `backend/tests/outbound_test_support.py`. Historical preservation comparisons were adapted in `speaking_visible_test_support.py`, `test_speaking_evaluation_422.py`, `test_speaking_feedback_contract.py`, `test_speaking_feedback_schema.py`, `test_speaking_feedback_verifier.py`, `test_speaking_pending.py`, `test_speaking_score_contract.py`, `test_practice_leave.py`, `test_practice_recovery.py`, `test_speaking_task_diagnostics.py` and `test_speaking_visible_context.py`. Only the exact AST-checked diagnostic exception to their historical byte checks was added; no skill/transport functional expectation was relaxed. Full/focused logs and runners use the `outbound-transport-` prefix.

## Remaining unknowns

The real reason for connection establishment failure, its apparent repeat-practice/restart relationship, and actual remote timing remain unknown. A bucket identifies a coarse interval, not DNS/TLS/proxy/socket subphases. The new records distinguish an instrumented metadata or Storage failure from a completed instrumented exchange; they do not diagnose provider or uninstrumented dependency failures. No real-provider accuracy, remote latency, live DB policy or live worker recovery result is claimed.

## Exactly one controlled manual diagnostic sequence

One controlled sequential real diagnostic run is safe and useful **after the passing offline results above**. It is authorized only for evidence collection, not a claim that the timeout is fixed. This task did not execute it.

1. Load the finished backend code once, using this checkout's existing explicit .venv/startup procedure (`speaking-live-worker-identity.md`). If hot reload already loaded it, do not restart it again to clear state. Use one worker, APP_ENV=development (or the existing local test environment), GENERATION_DIAGNOSTICS=true and GENERATION_DEEP_DIAGNOSTICS=false. Do not paste .env or secrets. Do not restart between the two actions.
2. Keep an existing test Student signed in and use an existing authorized material. In browser Network, retain requests and their response headers. Before the Listening action, block `*/api/ai/tts/*` using local browser request blocking: audio is unrelated to these two boundaries, and blocking prevents an unnecessary paid TTS follow-on. If reliable blocking cannot be established, do not run the Listening action yet.
3. Start Reading **once** through the ordinary UI. This is normal generation and may incur the existing bounded generation/verifier calls and create its normal practice rows. Do not submit/evaluate. Record only its HTTP status, safe application code if any and X-ULex-Request-ID. If it fails, stop the run immediately; do not Retry or start the second action.
4. If Reading succeeds, leave through the existing UI confirmation, then start Listening **once** on that same material without restarting the backend. This gives exactly one two-action Reading->Listening sequence, with no third action, no evaluation or STT. The same underlying Supabase boundaries are exercised by both skills. An audio-unavailable UI error after a successful Listening generation is expected from the deliberate TTS block and is not the transport result under diagnosis.
5. For each generation request_id, inspect only matching new outbound_transport.jsonl records plus the existing generation record's fixed final stage/status. Fresh successful generation normally emits metadata HTTP_SUCCESS/2XX followed by Storage HTTP_SUCCESS/2XX. A recovered durable action may legitimately skip Storage. ConnectTimeout must identify exactly which operation/stage failed, with no HTTP status class if no response existed. Do not assume missing events identify an uninstrumented dependency or authorize another attempt.
6. Stop after the second action or the first failure. Share only the matching safe transport metadata, safe request IDs and HTTP statuses. Never send Network headers, request payloads, URLs, credentials, file paths/content or provider bodies. Do not repeatedly restart or Retry. Leave the original remote cause unresolved until this evidence is analyzed.
7. No rotation, SQL, migration, account fixture, commit, push, deployment or additional paid flow is authorized by this procedure. Any generated practice rows are ordinary user actions in this future manual sequence; this task itself made no live database mutation. Keep TTS blocked until a separately intended audio test.

OUTBOUND CONNECT TIMEOUT DIAGNOSTICS COMPLETE — ONE CONTROLLED REAL DIAGNOSTIC RUN AUTHORIZED
