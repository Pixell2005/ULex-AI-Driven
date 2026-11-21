# Listening TTS bounded concurrency

## Baseline and real failure

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. The working tree already contained uncommitted stabilization, recovery, diagnostics, Back-button and bounded-retry work. All of it was preserved. No reset, real provider/generation call, database mutation, migration, commit, push or deployment was performed.

The latest operator-supplied real evidence was `READ_TIMEOUT`, fixed class `ReadTimeout`, `60S_PLUS`, no HTTP status, and `turn_index=6 turn_count=12`, followed by whole-operation `TIMEOUT` and safe HTTP 502. Index 6 is the seventh dialogue turn. Generation and persistence had succeeded. Multiple earlier provider turns had executed; the later timeout and its recovery could not finish before the serial operation's 180-second deadline. This is a wall-clock scheduling problem in addition to the known transient read timeout.

## Scheduling and output order

Dialogue provider acquisition now uses **exactly two worker tasks**, so at most two speech requests can be in flight locally. It does not spawn twelve simultaneous requests. Workers claim source indices without yielding, issue requests and place returned responses into an indexed list. No PCM is appended in completion order.

After acquisition completes and workers/client have been cleaned up, the existing loop validates and decodes responses in index order, inserts each original pause, combines PCM and produces the final validated MP3. Original turn text, speaker-to-voice mapping, speech arguments and pause values are unchanged. A shuffled-completion test checks exact final PCM order and silence, with no duplicated successful segment.

Narrator mode retains serial acquisition, chunking, voices, pauses and its existing one-retry loop. Its provider/recovery block is checked against the exact task-start source, after removing only the added branch indentation. Existing narrator tests pass.

## One global retry and client replacement

The two dialogue workers share one `transient_retry_remaining = 1`. A known direct or SDK-wrapped READ_TIMEOUT may claim it. The check, decrement and request gate closure have no intervening await, so two workers cannot consume independent budgets on the same event loop. No generic provider error, 4xx/5xx, rate limit, other timeout/connection category or media/codec failure retries.

An eligible failure pauses new client leases. The other in-flight request may finish; its response is retained by index. ULex then closes the failed shared client best-effort **after it drains**, creates exactly one fresh synthesis-local client and retries only the failed turn with identical arguments. The replacement is shared by the remaining work. Closing a client while a sibling request still uses it is explicitly tested against. A second timeout terminates the operation without another retry.

This adjusts the previous immediate-close recovery for concurrent use: sibling activity must drain before replacement. It does not restart earlier turns or change global OpenAI client infrastructure.

## Installed client proof and cleanup

Installed OpenAI **1.57.4** uses local copies of request options, builds each request locally and awaits its underlying httpx client's `send`. Installed httpx **0.28.1** documents `AsyncClient` as shareable between tasks in its local source docstring. An actual installed `AsyncOpenAI` client with an async **MockTransport** handler successfully serves two concurrent speech requests through the same client, reaches exactly two active calls and closes cleanly. No network/provider service was contacted by that test.

Normally one synthesis-local client is created; recovery creates at most one replacement. The existing one-second best-effort close helper is unchanged. Terminal failure cancels unfinished workers, awaits all workers with collected exceptions, then closes the remaining client. Caller cancellation and the outer deadline use the same child-drain and cleanup path. Success closes the client before audio processing; consequently media/decode/encode failures have no remaining provider client/tasks to leak. Cleanup failures do not replace the authoritative synthesis result/error.

The first terminal error recorded by a worker wins. Recording happens without an await; later worker failures or cancellation-cleanup errors cannot overwrite it. Queued work checks that terminal state before issuing a provider request. Cancellation cannot guarantee that a remote provider stops work already accepted, but all local worker tasks are awaited before the synthesis exits, subject to the existing best-effort cleanup and normal process/cancellation limitations.

## Timeouts, integrity and billing

Unchanged: provider timeout **60 seconds**, SDK `max_retries=0`, whole-operation deadline **180 seconds**, TTS model/voices/input, MAX_SECONDS, MP3 codec/validation, decode/sample conservation, resampling, silence, combination, encoding/final validation, saved-script privacy and authorization. Parser, codec functions, close helper and outer deadline wrapper retain their exact ASTs. The entire existing media/decode/combine/encode block remains text-identical to the task-start source.

For twelve turns, normal acquisition makes twelve calls; one authorized recovery makes at most thirteen. Concurrency adds no intended calls. On failure/cancellation the count may be smaller. A read timeout or cancellation may occur after provider acceptance, so one extra billable speech call is possible and exactly-once remote billing is not guaranteed. The limit describes this endpoint's local requests, not how long the provider may keep processing an abandoned remote request.

Media validation follows acquisition, as requested. Therefore an invalid early media response can be discovered after other planned provider calls have already completed; it does not trigger retries, weaken validation or return partial audio. Transport terminal errors stop scheduling and cancel siblings immediately where possible.

## Safe diagnostics

The existing diagnostic module is unchanged. Provider failure categories and retry metadata remain available. Each worker receives a **separate copy** of the mutable diagnostic Trace, retaining the same random run ID but its own turn index/stage. ContextVar task copying alone would otherwise share the same mutable object and risk misattributing concurrent failures.

The first terminal worker's index is copied to the parent for the final safe error. On whole-operation cancellation, the lowest cancelled index is selected deterministically for the summary; that index alone is not proof of which concurrent call caused the overall delay. Individual provider warnings remain the evidence for their own failures. No source text, voice, session/user/material ID, URL, headers, provider body, exception message or credentials are added. No new logging subsystem or production diagnostic fields were needed.

## Production scope and preservation

**Only `backend/app/services/listening_audio.py` changed in production.** It adds the two-worker indexed response acquisition and branches dialogue into it; narrator keeps the prior serial path. `backend/app/core/listening_tts_diagnostics.py` is unchanged.

All **176 production files** were hashed before editing. The final comparison has exactly that one changed file and zero unexpected additions/removals/changes. Reading, Listening generation/source/semantic verifier/persistence/questions/scoring/Result/History/Progress, Speaking, Writing, frontend Back/leave/no-Resume behavior, PDF extraction and Supabase/migrations are unchanged. No Migration010 exists from this task.

Test changes:

- New `backend/tests/test_listening_concurrency.py` and `backend/tests/tts_concurrent_test_support.py`.
- `backend/tests/tts_retry_test_support.py`: normalize only the exact approved concurrency delta for historical preservation checks, with verified original snapshots. Earlier baselines remain intact.
- `backend/tests/test_listening_retry.py`: preservation normalization plus full provider-response fixtures for media/decode/combine failure cases, retaining failure/cleanup/no-retry assertions.
- `backend/tests/test_listening_audio.py` and `backend/tests/test_listening_tts_502.py`: full acquisition fixtures and updated provider counts for tests previously assuming that early media validation preceded later acquisition. MP3 rejection and safe-error assertions remain. The existing provider-diagnostic test source is unchanged in this task.

The first focused run exposed a short narrator test fixture that correctly failed the existing suitability gate; the fixture was corrected. The first combined Listening run exposed seven serial-fixture assumptions, corrected as described above. Final executed suites have no failures or skipped tests.

## Offline results

All providers mocked; real HTTP transports blocked by the runner. The installed SDK concurrency test uses MockTransport. Test-only TTS defaults are applied in memory. Counts overlap and must not be summed.

| Check | Result |
| --- | --- |
| New concurrency tests | 15 passed |
| Existing bounded-retry tests | 18 passed |
| Existing provider-diagnostic tests | 16 passed |
| Listening focused | 205 passed |
| Reading focused | 179 passed |
| Full backend, including Speaking regressions | 1,149 passed |
| Python compile | Passed |
| git diff --check | Passed |
| Production hashes | 176 files checked; only listening_audio.py changed |
| Frontend / TypeScript / production build | Not rerun: frontend production unchanged; build explicitly unnecessary for this task |
| Real TTS / generation | Not run |

Tests cover twelve-call success, exactly two active requests, deliberately shuffled completion, seventh-turn recovery with thirteen calls, simultaneous/different-turn timeouts sharing one budget, retry timeout, non-retryable HTTP errors, media/decode rejection, first-terminal-error preservation, sibling cancellation/drain, client closure, caller cancellation, a simulated outer 180-second deadline, narrator serial behavior, installed SDK sharing, exact text/voice/order/pause preservation and historical regressions.

Evidence: `tts-concurrent-focused-final-run.txt`, `tts-concurrent-retry-run.txt`, `tts-concurrent-diagnostic-run.txt`, `tts-concurrent-listening-final-run.txt`, `tts-concurrent-reading-run.txt`, `tts-concurrent-backend-run.txt`, `tts-concurrent-compile-run.txt`, `tts-concurrent-diff-run.txt`, `tts-concurrent-preservation.json`, task-start snapshots/baseline and approved hashes.

## Deterministic timing evidence and limits

The fake-time provider model assigns eleven ordinary turns 20 seconds each, the seventh turn a 60-second-equivalent initial timeout, and its retry 10 seconds. It advances Futures on a virtual clock, with no 60-second sleeps. Other turns demonstrably complete while the slow seventh request waits.

| Same workload | Virtual elapsed | Calls | Maximum active |
| --- | --- | --- | --- |
| Serial arithmetic | 290 seconds | 13 | 1 |
| Implemented workers, including drain-before-replacement | 150 seconds | 13 | 2 |

Evidence: `tts-concurrent-suite-tts-concurrent-timing-evidence.json`. This demonstrates why bounded concurrency can fit this modeled failure shape under 180 seconds. It does **not** guarantee real provider availability, latency, or success. Multiple slow turns, rate limits, a second read timeout, or slow sibling draining can still exhaust the unchanged deadline. Real audio quality and wall-clock acceptance remain pending.

## One final manual acceptance

**One final real TTS-only acceptance attempt is authorized for the operator. It was not executed by this task.** Do not regenerate the exercise or repeatedly retry TTS.

1. Stop the earlier local development worker. From `backend/`, load the updated code with reload scoped to application files, avoiding test-edit reloads. No startup code was changed:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

2. Keep the existing test Student signed in to the local Vite app. Ensure no other audio request is in flight. Do not refresh/re-enter Exercise, select Start Practice or retry generation. Use the already persisted owned Listening session, replacing the placeholder locally without printing its identifier, tokens, headers, source or audio bytes.
3. Invoke the existing authenticated helper **once** in the app's DevTools Console. The optional temporary native audio control below allows listening to the returned Blob without changing repository frontend code:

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
    console.info('TTS acceptance succeeded; listen using the audio controls.');
  } catch {
    console.info('TTS acceptance failed; retain safe diagnostics and stop.');
  }
})();
```

4. Confirm one owned-session TTS POST, zero exercise-generation POSTs, and either one complete `audio/mpeg` response or the unchanged safe 502. One endpoint attempt can cause up to thirteen speech calls for this twelve-turn session, with at most two locally in flight. Do not execute the snippet again.
5. On success, listen for complete speech, correct speaker order, original pauses, no duplicated earlier turns and an intact ending. Retain only HTTP outcome, coarse elapsed observation, final safe stage/category, and provider/retry metadata if present. The failure/retry events may be absent if no timeout occurs; retry INFO logs require the existing INFO logging level.
6. Stop after this attempt regardless of outcome. Close the test tab afterward to release the temporary audio resource. No additional retry, generation, deployment, database change or commit is authorized by this procedure.

LISTENING TTS BOUNDED CONCURRENCY COMPLETE — ONE FINAL TTS ACCEPTANCE AUTHORIZED
