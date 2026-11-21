# Listening TTS provider 502 diagnostics

## Baseline and observed failure

Branch: `backup/reading-phase16f-stable`; HEAD: `258e73b`. All existing uncommitted stabilization, recovery, transport diagnostic and Back-button work was preserved. This task made no real generation/TTS call, live database change, migration, commit, push or deployment.

The reported real exercise generation and persistence succeeded, then the owned-session TTS endpoint returned HTTP 502 with `Listening audio could not be generated.` The existing runtime evidence was `stage=LISTENING_TTS_PROVIDER category=PROVIDER turn_index=1 turn_count=12`. It cannot retrospectively identify the underlying exception. The real cause remains unconfirmed pending one controlled capture.

Important indexing detail: the implementation uses zero-based `enumerate(plan)`. Therefore `turn_index=1` means the second provider turn, although the supplied narrative described the first turn. Either interpretation rules out cumulative exhaustion after synthesizing all 12 turns. With the literal index, one earlier turn may already have completed. It does not rule out provider load/rate limits from other requests.

## Exact boundary and excluded stages

The new observation surrounds only `await client.audio.speech.create(...)`, before processing the response. An exception here still reaches the original outer handling and becomes `AudioFailure('PROVIDER')`, followed by the same safe HTTP 502 response.

For the failing turn, no response media inspection, MP3 decoding, duration/sample validation, resampling, PCM concatenation, final encoding or final validation had yet run. Earlier successful turns may have passed those steps. Speaker parsing, codec readiness, delivery configuration and client creation preceded this provider boundary. The log does not establish which network/API failure occurred.

## Installed exception hierarchy

Inspected local installed code: **OpenAI 1.57.4**, **httpx 0.28.1**.

- `APIError` derives from `OpenAIError`. `APIStatusError` and `APIConnectionError` derive from `APIError`.
- `APITimeoutError` derives from `APIConnectionError`; it must be checked first.
- Rate-limit, authentication, bad-request, permission, not-found, conflict, unprocessable-entity and internal-server errors derive from `APIStatusError`.
- httpx `ConnectTimeout`, `ReadTimeout`, `WriteTimeout` and `PoolTimeout` derive from `TimeoutException`.
- The installed async SDK request code catches httpx `TimeoutException` and raises `APITimeoutError` **from** that exception. Other transport exceptions become `APIConnectionError` **from** the original exception. HTTP error responses become the relevant SDK status error.

Evidence source files: `backend/.venv/Lib/site-packages/openai/_exceptions.py`, `_base_client.py`, `_client.py`, and the installed httpx exception definitions. No external documentation/network access was needed.

## Fixed classification and privacy

Categories: `CONNECT_TIMEOUT`, `READ_TIMEOUT`, `WRITE_TIMEOUT`, `POOL_TIMEOUT`, `API_TIMEOUT`, `API_CONNECTION`, `RATE_LIMIT`, `AUTHENTICATION`, `BAD_REQUEST`, `PERMISSION`, `NOT_FOUND`, `CONFLICT`, `UNPROCESSABLE`, `PROVIDER_4XX`, `PROVIDER_5XX`, `OTHER_PROVIDER`.

Direct known transport timeout types are recognized. Known SDK connection wrappers are followed through at most four type checks, using `__cause__` only, to identify a more specific timeout. Unknown causes fall back to the known outer SDK type; cycles remain bounded. No messages, repr, traceback, request, URL, headers or response bodies are inspected or serialized.

`exception_class_fixed` is chosen from literal known names, with `OTHER` for unknown classes; it never uses a dynamic exception class name. For a wrapped timeout, it names the more specific known cause. Status information is restricted to `HTTP_4XX`, `HTTP_5XX` or `NONE`, from an integer `APIStatusError.status_code`. Exact HTTP statuses and exact latency are not emitted.

The existing diagnostic logger now emits a supplemental `listening_tts_provider` warning on provider-call failure, with only: random server-generated `run_id`, fixed stage, bounded turn index/count, provider failure category, fixed class, elapsed bucket and HTTP status class. Elapsed buckets: `LT_1S`, `1S_5S`, `5S_15S`, `15S_30S`, `30S_60S`, `60S_PLUS`.

It uses the existing logger architecture, including its existing runtime availability; no new JSONL subsystem or enable flag was added. The original `listening_tts ... category=PROVIDER` warning remains. Both warnings share the same random run identifier (the original uses field name `run`). No session/user/material identifiers, source text, voice, transcript, prompt, token, credentials, provider body or exception message are logged. Successful provider calls emit no supplemental failure event. Diagnostic/logger failures cannot replace the synthesis failure.

## Client lifetime audit

`provider._get_client(max_retries=0, timeout=60.0)` creates a **fresh AsyncOpenAI client** each time it is called; no shared client/cache exists in this factory. Listening calls it once per synthesis operation and reuses that client across the serial plan's turns, not across later endpoint requests.

This path does not explicitly close the client or use an async context manager. The installed SDK's default async httpx wrapper attempts best-effort `aclose()` scheduling from its destructor; deterministic cleanup is therefore not guaranteed. No persistent client is reused by later TTS requests, so this code provides no shared failed client to poison those requests. Resource cleanup remains a lifetime limitation, not a proven cause of this failure. Client lifetime was not changed.

## Behavior and scope preservation

Only these production files changed:

1. `backend/app/services/listening_audio.py`: monotonic start time and a guarded diagnostic call around the existing provider await; the original exception is re-raised.
2. `backend/app/core/listening_tts_diagnostics.py`: fixed local-type classification, bounded elapsed categories and a safe supplemental log function.

Models, voices, script/input, narrator/dialogue behavior, serial turn order, `timeout=60.0`, `max_retries=0`, operation timeout 180, decoding, resampling, silence, combination, encoding, final validation and public responses remain unchanged. No retry, delay, fallback, parallel synthesis or provider replacement was added. No partial audio is returned. Route ownership and authorization are unchanged.

All **176 production files** were hashed before editing. Final comparison permits exactly the two files above, with zero unexpected additions, removals or changes. Reading, Listening generation/source/semantics, Speaking, Writing, frontend and Supabase files are unchanged. A dedicated AST check removes only the exact observation wrapper/import and proves the remaining audio implementation matches its complete pre-task AST.

Test-only changes: `backend/tests/test_listening_provider_diagnostics.py` (new), `backend/tests/tts_provider_test_support.py` (new), `backend/tests/outbound_test_support.py`, and `backend/tests/test_outbound_transport.py`. Historical hash adapters require exact approved hashes for both diagnostic files and verified original snapshots; earlier baselines were not overwritten. Task-local runner/evidence files use the `docs/tts-provider-*` prefix.

## Verification

All providers mocked; real httpx HTTP transports explicitly blocked by the backend runner. Test-only TTS configuration defaults are applied in memory, preserving local settings files.

| Check | Result |
| --- | --- |
| New provider diagnostic tests | 16 passed |
| Listening focused, including new diagnostics and existing audio/502 tests | 172 passed |
| Reading focused | 179 passed |
| Full backend | 1,116 passed |
| Python compilation | Passed |
| git diff --check | Passed |
| Production hashes | 176 checked; exactly two approved production files changed |
| Frontend / TypeScript / build rerun | Skipped: optional for this task; no frontend files changed |
| Separate Speaking focused rerun | Skipped: not needed by preservation tooling; full backend includes Speaking tests |
| Real TTS / generation | Not run |

Focused totals overlap the full suite. No test failures or skips were reported by the executed suites. Existing audio success, MP3 integrity, private saved-script ownership and safe HTTP 502 tests remained unchanged and passed. New tests cover direct/wrapped timeouts, SDK connection failures, all listed typed 4xx errors, generic 4xx/5xx, unknown errors, bounded causes, elapsed boundaries, privacy, success, sink/function failure and complete AST/scope preservation.

Logs: `tts-provider-diagnostic-run.txt`, `tts-provider-listening-run.txt`, `tts-provider-reading-run.txt`, `tts-provider-backend-run.txt`, `tts-provider-compile-run.txt`, `tts-provider-diff-run.txt`. Hash evidence: `tts-provider-baseline.json`, `tts-provider-approved-hashes.json`, `tts-provider-preservation.json` and the two saved before-source snapshots.

## One controlled manual retry

**One real TTS-only endpoint attempt is authorized for the operator after this implementation, not executed by this task.** The provider diagnosis is not a provider-failure fix. One endpoint attempt can make up to the stored plan's 12 serial billable speech calls; SDK automatic retries remain disabled.

1. Ensure the local backend process has loaded these changes. Keep the owned test Student session signed in. Do not refresh/re-enter the Exercise page, select Start Practice, or retry exercise generation: that can trigger unrelated work. The current audio error panel has no dedicated TTS retry button.
2. In the existing local Vite app's browser DevTools Console, invoke the existing authenticated helper **once**, using the already persisted owned Listening session ID locally. Do not copy/paste tokens or print the ID, request headers, response bytes or source. The placeholder below must be replaced locally; do not run it as a placeholder.

```javascript
void (async () => {
  const backend = await import('/src/lib/backend.ts');
  try {
    await backend.generateSessionAudio('EXISTING_OWNED_LISTENING_SESSION_ID');
    console.info('Controlled TTS attempt succeeded.');
  } catch {
    console.info('Controlled TTS attempt failed; inspect safe backend diagnostics.');
  }
})();
```

3. Confirm exactly one POST to the owned-session TTS endpoint in Network. Do not issue POST `/api/ai/exercise`, repeat the snippet, or add retries. The existing helper obtains the session token internally and returns a Blob without printing its contents.
4. On failure, retain only the supplemental safe `listening_tts_provider` line and the matching original fixed-stage result line. Stop after this attempt. If only the original log appears, report that fact; do not guess a category or repeat. On success, absence of the failure line is expected; retain status and the existing safe success result only.
5. Use the captured fixed category to decide the next repair. Do not change timeouts, voices, models or retry strategy before that evidence exists.

LISTENING TTS PROVIDER DIAGNOSTICS COMPLETE — ONE CONTROLLED TTS RETRY AUTHORIZED
