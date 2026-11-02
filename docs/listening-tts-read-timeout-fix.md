# Listening TTS bounded ReadTimeout recovery

## Baseline and confirmed failure

Branch: `backup/reading-phase16f-stable`; HEAD: `258e73b`. All pre-existing uncommitted stabilization, diagnostics, Back-button and leave-confirmation work was preserved. No real TTS/generation call, live database operation, migration, reset, commit, push or deployment was performed.

The operator's controlled real capture confirmed `READ_TIMEOUT`, fixed class `ReadTimeout`, elapsed bucket `60S_PLUS`, no received HTTP status, and `turn_index=1 turn_count=12`, followed by the original safe provider failure and HTTP 502. Index 1 is the **second turn**, because the loop is zero-based. The first turn may already have completed. Exercise generation and persistence were successful. The failing turn had not reached media validation, decoding, resampling, combination or final encoding.

## Recovery design

- `transient_retry_remaining = 1` is initialized once per synthesis, outside the turn loop. Only a known direct or SDK-wrapped **READ_TIMEOUT** consumes it. Connect/write/pool timeouts, generic SDK timeouts without a known read cause, connection errors, HTTP errors (including rate limit and server errors), arbitrary exceptions and all downstream media/codec errors do not retry.
- On the eligible timeout, earlier decoded PCM stays in memory. ULex closes the failed client best-effort, creates one fresh client with exactly `max_retries=0, timeout=60.0`, and repeats the same turn's exact text, voice and speech arguments. The successful segment and pause are appended only once, then synthesis continues in its original serial order.
- A second timeout—on the retry or any later turn—cannot retry. A normal 12-turn request makes 12 provider calls; successful recovery makes 13. If failure prevents completion, fewer calls occur. There is never a 24-call per-turn retry allowance. No earlier successful turns restart.
- The original 180-second whole-operation timeout is unchanged and includes replacement/cleanup work. Recovery is feasible within that budget: a roughly 60-second failed call plus a retry of up to roughly 60 seconds leaves roughly 60 seconds for prior/later turns and local processing. This is not a guarantee: slow earlier/later turns can exhaust the existing deadline, which still wins. Even the previous 12-turn implementation did not guarantee 12 times 60 seconds. No timeout increase was necessary or made.

## Client lifecycle

Inspected installed OpenAI 1.57.4: `AsyncOpenAI.close()` is asynchronous and awaits its underlying httpx client's `aclose()`. The existing factory returns a fresh client; it was not changed globally.

Listening now explicitly awaits local client cleanup after success, provider failure, media/decode/combine/encode failure and caller cancellation. The failed client is closed before its replacement is created; the replacement is closed at final exit. If replacement creation fails, the old client has already received cleanup and the operation fails safely with CONFIG. Initial configuration/creation failures have no successfully returned client to close.

Cleanup is best-effort with a separate **one-second cleanup wait**, not a larger provider timeout. Close exceptions and close timeouts do not replace the authoritative result/error. A cleanup coroutine's self-cancellation is ignored; actual caller cancellation propagates. As with normal `asyncio.wait_for`, deadline cancellation awaits cleanup, so returning a timeout can include a short cleanup tail. The 180-second synthesis deadline and 60-second provider timeout themselves are unchanged. Process termination, repeated external cancellation or an uncooperative cleanup implementation cannot guarantee resource release; best-effort close is not a forced OS cleanup guarantee.

## Audio and public behavior preservation

Models, voices, script, source ownership, narrator/dialogue assignment, turn order, pauses, MP3 codec, decode, sample/duration checks, resampling, PCM combination, final encode/validation, MAX_SECONDS and authorization remain unchanged. Only response acquisition is retried; invalid media is never retried. The complete media/decode/combine/encode block is independently checked against the pre-task source. Parser, integrity functions and the outer 180-second wrapper retain their exact ASTs.

If recovery fails or any other authoritative failure occurs, no partial audio is returned. `AudioFailure` continues to map to HTTP 502 with `Listening audio could not be generated.` Existing authorization and safe-route tests pass unchanged. Replacement client creation errors remain safe failures.

## Diagnostics and billing limit

Existing fixed stage/category and provider classification diagnostics remain. A safe INFO event adds `retry_attempted=true`, fixed `retry_reason=READ_TIMEOUT`, and `retry_succeeded=false/true`, correlated only by random run ID and bounded turn index/count. False marks entry into the single recovery path; true means the repeated provider call returned a response, **not** that media validation or the whole synthesis succeeded. Use the final existing SUCCESS/error event for the operation outcome. No retry INFO event is emitted for a normal success. Existing logging configuration must expose this module's INFO level to see the retry events; provider-failure warnings remain available independently.

No text, voice, session/user/material ID, URL, credentials, headers, response bodies or exception messages are added to diagnostics. Sink failure cannot disable recovery or change synthesis results. The installed SDK's known `__cause__` types drive read-timeout classification; no exception text matching is used.

A read timeout can happen after the provider accepted the original request. Retrying can therefore cause **one additional billable speech call**, even if the timed-out call already generated audio. There is no exactly-once provider guarantee. The extra-call ceiling is one per synthesis; SDK automatic retries remain off. Separate manually repeated endpoint requests would each have their own budget, which is why only one final acceptance attempt is authorized below.

## Exact change scope

Production:

1. `backend/app/services/listening_audio.py`: one synthesis retry budget, same-turn provider loop, fresh-client replacement and local bounded cleanup.
2. `backend/app/core/listening_tts_diagnostics.py`: fixed retry metadata helper only; existing classifier unchanged.

All 176 production files were hashed before editing. Exactly these two changed, with zero unexpected production additions/removals/changes. Reading, Listening generation/source/semantics/persistence/scoring, Speaking, Writing, frontend (including Back and leave guard), PDF access and Supabase/migrations remain unchanged. No Migration010 was created.

Tests: new `backend/tests/test_listening_retry.py` and `backend/tests/tts_retry_test_support.py`; updated `backend/tests/test_listening_provider_diagnostics.py` and `backend/tests/tts_provider_test_support.py`. Previous diagnostic tests now expect two attempts only for the newly authorized read-timeout failure, retaining safe-error/privacy assertions. Historical preservation checks normalize only exact approved retry-file hashes back to verified task-start snapshots; old baselines remain intact. New tests independently check current production scope and frozen audio functions/blocks.

## Offline verification

Providers mocked, real HTTP transports blocked, and TTS test defaults applied only in runner memory. Counts overlap and must not be summed.

| Check | Result |
| --- | --- |
| New bounded retry/cleanup tests | 18 passed |
| Existing provider diagnostic tests | 16 passed |
| Listening focused, including integrity and safe 502 tests | 190 passed |
| Reading focused | 179 passed |
| Full backend | 1,134 passed |
| Python compile | Passed |
| git diff --check | Passed |
| Production preservation | 176 files; exactly two approved changes |
| Frontend / TypeScript / build | Not rerun: no frontend changes; explicitly unnecessary for this task |
| Real provider acceptance | Not run; pending the single authorized manual attempt |

The new cases cover 12-call success, 13-call second-turn recovery using a wrapped read timeout, retry failure stopping at three calls, later eighth-turn failure without a second retry, exact argument/order/PCM preservation, non-retryable provider errors, media/decode/combine/encode errors, close ordering, active-client closure, replacement creation failure, cancellation, cleanup self-cancellation/timeouts/errors, private metadata and failing diagnostic sinks.

No failures or skipped tests were reported by the executed suites. The real acceptance remains unexecuted, separate from these offline passes.

Evidence: `tts-retry-focused-run.txt`, `tts-retry-diagnostic-run.txt`, `tts-retry-listening-run.txt`, `tts-retry-reading-run.txt`, `tts-retry-backend-run.txt`, `tts-retry-compile-run.txt`, `tts-retry-diff-run.txt`, `tts-retry-baseline.json`, `tts-retry-approved-hashes.json`, `tts-retry-preservation.json`, and both `tts-retry-before-*.py.txt` snapshots. No live database mutation fixture was created.

## Uvicorn reload observation

Broad WatchFiles reloads while tests were being edited were a developer-command issue, not the confirmed provider ReadTimeout root cause. For manual acceptance, stop the previous development server and start it from `backend/` with reload restricted to application code:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir app
```

This scopes reloads to `backend/app`, avoiding restarts when `backend/tests` changes. No application or developer startup configuration was changed automatically.

## One final manual TTS acceptance

After final offline checks pass, **one final real TTS-only acceptance attempt is authorized for the operator**. This task did not execute it. The code supports bounded recovery; real audio acceptance remains pending.

1. Start the updated local backend using the command above. Keep the existing owned test Student session signed in. Ensure no other request is generating this session's audio. Do not refresh/re-enter Exercise, select Start Practice, or retry exercise generation.
2. From the signed-in local Vite app's browser DevTools Console, invoke the existing authenticated TTS helper once for the already persisted owned Listening session. Replace the placeholder locally without printing/copying credentials, headers, the session identifier, script or audio bytes:

```javascript
void (async () => {
  const backend = await import('/src/lib/backend.ts');
  try {
    const blob = await backend.generateSessionAudio('EXISTING_OWNED_LISTENING_SESSION_ID');
    const player = document.createElement('audio');
    const objectUrl = URL.createObjectURL(blob);
    player.controls = true;
    player.src = objectUrl;
    player.addEventListener('ended', () => URL.revokeObjectURL(objectUrl), { once: true });
    document.body.append(player);
    console.info('TTS acceptance succeeded; use the audio controls to listen.');
  } catch {
    console.info('TTS acceptance failed; retain safe backend diagnostics and stop.');
  }
})();
```

3. Confirm exactly one owned-session TTS POST and zero exercise-generation POSTs. One endpoint request may make up to 13 speech calls for this 12-turn plan. Do not repeat the snippet. Listen once using the temporary native audio controls to check complete speech, speaker order, no repeated earlier turn and intact audio ending. This temporary DOM player creates no repository/UI code change or provider replay call.
4. Retain only HTTP outcome, final fixed-stage result, safe provider failure classification (if any), and retry metadata (if INFO is enabled). A retry may not be needed if the transient issue is absent. Final success should be one complete `audio/mpeg` response. Failure must stay a safe 502 with no partial audio.
5. Stop after this attempt regardless of outcome. Do not regenerate questions, retry again, change providers/timeouts or modify production data. Close the test tab afterward to release its temporary audio resource. Report observed audio quality and whether the single recovery path was exercised.

LISTENING TTS READ TIMEOUT FIX COMPLETE — ONE FINAL TTS ACCEPTANCE AUTHORIZED
