# Listening TTS successful-segment reuse

## Baseline and real evidence

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. Extensive approved uncommitted stabilization work was preserved. No reset, clean, commit, push, deployment, real provider request, live Supabase read/mutation or migration was performed. No private Listening transcript/material was opened. Speaking's accepted generation, recording, STT, evaluation, persistence, saved review and Result implementation are frozen.

The task-local baseline is `tts-reuse-baseline.json`: 177 production files across `backend/app`, `frontend/src` and `supabase`. The initial Git status and exact original Listening audio source are retained in `tts-reuse-git-status-before.txt` and `tts-reuse-before-listening_audio.py.txt`. This inventory distinguishes this small change from the much larger existing Git working-tree delta.

Operator evidence establishes successful Listening exercise generation/material/persistence, followed by TTS `READ_TIMEOUT` failures at different turns. One timeout recovered using the existing retry, but a later different turn timed out after that budget was exhausted. This evidence supports reuse of successful work; it does not establish a question-generation, JSON, persistence or codec defect, and does not justify longer timeouts or additional retries.

## Actual pre-change architecture audit

1. `POST /api/ai/tts/session/{session_id}` authenticates an Active user, checks session ownership and Listening skill, loads the server-stored private script, validates it, then calls `generate_listening_audio`. A complete success returns one `audio/mpeg` response with `Cache-Control: no-store`; runtime audio failures retain the safe HTTP 502 detail. No route change was needed.
2. Explicit dialogue is synthesized turn by turn, with at most 24 turns and two async workers. Indexed responses preserve original order. A normal twelve-turn task makes twelve provider calls. The synthesis-wide retry permits **one additional call total**, only for a classified `READ_TIMEOUT`, not one retry per turn. Thus a twelve-turn cold request has at most thirteen calls; the dialogue maximum is 25 calls for 24 turns.
3. Narration uses up to six contiguous sentence/paragraph chunks, serially. Its separate active path also has one request-wide read-timeout retry, so at most seven calls for six cold chunks. Dialogue and narrator budgets are never both spent in the same request.
4. SDK retries are disabled; each client is configured with `max_retries=0, timeout=60.0`. Recovery closes/replaces the failed client only after active provider calls drain. The whole synthesis retains its 180-second outer timeout and bounded client cleanup.
5. Before this change, dialogue responses were collected in a request-local list, then media/decode validation and ordered assembly occurred after acquisition succeeded. A terminal provider failure cancelled and awaited remaining workers, then closed the client. It did **not** wait for all remaining turns to synthesize. The drain on retry concerns safe client replacement, not completion of the whole workload after terminal failure.
6. There was no cross-request successful-segment cache or final server-result cache. Successful responses in a failed request were discarded. Narrator PCM already combined inside one request was also lost on failure. The frontend's successful audio blob is playback state, not a backend cache and cannot recover segments from a failed HTTP response.

The confirmed reliability gap was therefore discarded successful synthesis work between identical HTTP requests. No duplicate cache existed.

## Cache design and exact key

The implementation stays entirely in `backend/app/services/listening_audio.py`:

- `SegmentCache`: standard-library `OrderedDict` LRU, absolute TTL, aggregate byte accounting and a short synchronous lock around map operations. It holds immutable **validated decoded mono 24-kHz signed-16-bit PCM**, not SDK response objects or unvalidated MP3 bodies.
- `segment_key`: SHA-256 of canonical sorted JSON containing a local `listening-validated-pcm-v1` contract marker, decoded rate/layout, exact input text, voice and the **entire** actual provider-argument dictionary. This includes model, `response_format`, speed and nested delivery instructions/any future supplied provider option. JSON order does not affect the digest. Changed text, voice, model, format, speed, instructions or other provider options cannot hit the same entry.
- CEFR/mode affect the key through their actual expressive delivery instructions. If a setting does not alter any provider input, identical speech contracts can safely share audio. Speaker labels, turn index, session ID and inter-turn pauses are not speech inputs; they do not stand in for the contract. Pauses and output order are applied separately at assembly.
- Only the digest, expiry and PCM are retained. No raw source/turn text, session/material/user identifier, credential or provider response is retained as cache metadata. There is no cache-read API or disk archive.

`validated_segment` retains existing media-type checks, SDK-wrapper header fallback, identity Content-Length comparison and compressed-body handling. It then uses the unchanged complete MP3 frame/decode/resample/sample-conservation checks. Empty, malformed, truncated, mismatched-length and unusable decoded audio fail before cache admission. Cancellation before validation completes cannot populate the cache. Cache insertion rejects empty, odd-length, non-byte or oversized PCM as a second boundary check.

### Bounds and size audit

Limits are **128 entries, 32 MiB of PCM payload, 900-second absolute TTL**. Hits move entries to the LRU end without extending their TTL. Gets and puts lazily remove expired entries; puts evict oldest remaining entries until both count and byte limits hold. No background timer or heavyweight dependency is introduced.

At 24,000 samples/second, mono 16-bit PCM consumes exactly 48,000 bytes/second. The local codec audit used synthetic signals entirely in memory, saving only numeric sizes:

| Synthetic duration | PCM bytes | Encoded MP3 bytes |
| --- | ---: | ---: |
| 1 second | 48,000 | 13,004 |
| 8 seconds | 384,000 | 97,100 |
| 20 seconds | 960,000 | 241,100 |
| 40 seconds | 1,920,000 | 481,004 |

These are sizing fixtures, not measured real-provider duration distributions. A representative twelve-turn task averaging 8–20 seconds per turn needs about 4.6–11.5 MB of cached PCM. Even the existing full 300-second audio ceiling represents 14.4 MB before considering pauses. The 32-MiB bound can hold roughly two maximum-duration tasks, while 128 entries accommodates several typical dialogue plans. Memory pressure may evict older segments; correctness never depends on cache retention. The payload bound excludes small bounded key/map overhead, decoder workspaces, active request buffers and final assembly. Idle expired bytes are reclaimed on the next cache operation, and remain capped in the meantime.

The audit script and aggregate evidence are `tts-reuse-size-audit.py` and `tts-reuse-size-evidence.json`. No audio file or private text was written.

## Acquisition, failure, retry and concurrency behavior

Each dialogue worker checks the cache **before** waiting for a provider lease. A hit goes straight to its original result index, consuming no provider slot and no retry. A miss uses the same bounded acquisition/retry flow, then validates and caches the segment immediately. Validation may finish out of order; final assembly uses only original plan order. The client is created lazily, so an entirely warm request creates no provider client and makes zero provider calls.

Narration uses the same key/admission rules while remaining serial, preserving its exact source chunks, voice, pauses and single retry budget. Previously validated narrator chunks survive a later chunk failure too.

On terminal failure, outstanding dialogue workers are still cancelled and awaited, and clients are closed as before. Already admitted successful entries are **not rolled back**. Provider errors, timeouts, failed retries, bad media and cancelled unfinished segments create no negative/failure entry. Some cancelled provider responses may not have finished validation; these are deliberately not cached and may need resynthesis later.

Only a complete valid set is assembled. No silence placeholders, missing-turn substitutions, neighboring-turn duplication or fallback speech can masquerade as success. Original intentional inter-turn/paragraph pauses remain. Combined-duration bounds and final MP3 encoding/complete decoded-sample validation are unchanged. A final encode failure also leaves independently validated segments available, but never stores or returns an assembled partial result.

All existing call budgets/timeouts remain unchanged. A warm retry starts a normal bounded request for its missing segments; there is no automatic whole-request retry and no accumulating background loop. Dialogue provider concurrency remains **at most two per synthesis request**, with exactly two worker tasks. Narration remains at most one. Decode work uses the existing shared `asyncio.to_thread` pool, at most one validation job per worker; no per-turn dedicated thread/process is created.

Identical complete contracts may share successful bytes even when they occur at different positions or in different authorized sessions. Different voices/options never share entries. The route always authorizes the session before any lookup, including a fully warm cache hit.

No final MP3 cache was added: re-encoding validated PCM locally is bounded and avoids another retained full audio copy. Successful segment reuse addresses the paid/network reliability gap directly.

## Privacy and diagnostics

The only new log is a fixed-format aggregate summary:

`listening_tts_cache cache_hit_count=<bounded count> cache_miss_count=<bounded count>`

Both values are capped at 24. On a failed dialogue request, counts cover turns workers actually inspected; they are not a count of all unvisited/missing turns or a promise that every miss succeeded. Existing fixed provider timeout/retry/stage diagnostics remain unchanged, with independent worker trace contexts so validation stages do not overwrite another worker's provider stage. Terminal failures retain the originating stage/index.

No turn/source text, provider body, audio/base64, raw/hex digest, voice/options, user/session/material identifier, credential or header is added to logs. Diagnostic sink failure does not affect reuse, retry or correctness.

## Exact files changed in this task

Production — exactly one file:

- `backend/app/services/listening_audio.py`: bounded cache and contract hash; extracted segment validation; immediate admission/hit handling in dialogue/narrator; lazy client creation; fixed count summary. See `tts-reuse-production.patch` for the exact task delta. No helper production module, route, configuration, dependency or migration was added.

New tests/support:

- `backend/tests/test_listening_segment_reuse.py`
- `backend/tests/tts_reuse_test_support.py`

Existing tests/support adjusted:

- `backend/tests/test_listening_audio.py`, `test_listening_concurrency.py`, `test_listening_retry.py`, `test_listening_l4.py`, `test_listening_tts_502.py`, `test_listening_provider_diagnostics.py`: isolate legacy fake-audio fixtures with fresh caches; helpers explicitly start cold for prior cold-call assertions. Early media/decode rejection may cancel later calls sooner; assertions retain safe failure/no-retry bounds. The repeated narrator paragraph now expects one synthesized segment used twice, preserving both ordered occurrences and the paragraph pause. The aggregate-combine fixture still permits individual segments and exceeds only the combined bound.
- `backend/tests/tts_concurrent_test_support.py`, `feedback_invented_test_support.py`: compose an exact approved source-delta adapter before historical checks.
- `backend/tests/test_speaking_transcript_faithfulness.py`, `test_speaking_score_calibration.py`, `test_speaking_feedback_verdict_diagnostics.py`, `test_speaking_invented_error.py`: historical inventory comparisons normalize only the approved subsequent Listening delta. Speaking functional expectations and production code are unchanged.

The historical adapter accepts only exact SHA-256 values for the current approved audio implementation and recognized earlier snapshots, and verifies the before-source snapshot. Historical manifests are not overwritten. New tests compare the raw current 177-file inventory independently and freeze integrity/parser/timeout function ASTs.

Documentation/evidence:

- This report; `docs/tts-reuse-backend-check.py`; the local size-audit script/evidence; task baseline, original source snapshot, approved hashes, production patch, preservation JSON and initial Git status, all with prefix `tts-reuse-`.
- Separate new/audio/TTS/Listening/Reading/Writing/Speaking/backend test logs, compile log and diff-check log under the same prefix. Suite-generated auxiliary documentation uses a `tts-reuse-suite-` prefix, preserving prior evidence files.

## Offline tests and regression results

Final runs all pass, with no failures or skips:

| Suite/check | Result |
| --- | ---: |
| New cache/reuse tests | 23 passed |
| Listening audio focused | 20 passed |
| Listening TTS/502 focused | 17 passed |
| Full Listening focused | 228 passed |
| Reading focused | 179 passed |
| Writing focused | 91 passed |
| Speaking focused, including practice leave | 591 passed |
| Full backend | 1,367 passed |
| Python compile | PASS |
| `git diff --check` | PASS |
| Raw production preservation | 176 of 177 files byte-identical; only Listening audio changed |

Focused suites overlap and must not be added to the full backend total. Mocks and local codecs only; the runner blocks external httpx HTTP. Real SDK protocol tests use `MockTransport`. No provider or live database calls occur.

New coverage includes cold success/admission; warm zero-call output; exact synthesis-contract invalidation; canonical key ordering; duplicate contract reuse; shuffled completion ordering; two active provider calls with hits outside provider slots; entry/byte LRU bounds; absolute TTL; expired-byte accounting; non-byte/empty/odd/oversized PCM rejection; real corrupt/truncated/media/length rejection; cancellation; unchanged bounded retry/timeouts; final encode failure retention; narrator cross-request reuse after failure; safe/sink-independent metadata; and a real local-codec cold/warm round trip with the same complete ordered MP3 output.

The deterministic real-shaped test makes an earlier turn time out, recover once, and then a different later turn time out. The first operation safely fails without assembly, while its validated successes remain cached. The next identical operation calls the provider for exactly the computed missing set and produces the complete original-order output. It does not regenerate the entire workload.

During development, old acquisition-first call-count assertions and historical snapshot composition needed adjustment for immediate validation and intentional reuse; a synthetic narrator fixture also failed the unchanged source validator and was replaced by an existing valid synthetic fixture. Final logs contain only passing runs. None of those adjustments relaxed audio integrity, route ownership or provider-attempt limits.

Reading/Writing/Speaking, Listening source/question generation/material grounding/persistence/evaluation/Result/history/progress, frontend, Supabase/Auth, PDF and migrations are unchanged. Frontend tests, TypeScript and production build were not requested for this backend-only task and were not rerun; no new passing result is claimed for them.

## Remaining limitations

- Real provider success/reuse remains unverified. The cache does not eliminate provider timeouts; it preserves completed validated work for a later bounded request.
- Cache lifetime is one backend process. Restart, reload, another process/worker, expiry or LRU eviction may require synthesis again. Manual reuse verification must keep the same backend process and settings.
- There is no single-flight guard. Two simultaneous identical misses, including the first two duplicate turns, may synthesize twice; once admitted, later hits reuse the result. Each request still has two workers and its existing call budget. There is no newly claimed global two-call cap across multiple HTTP requests; the prior cap was per synthesis. No distributed locking or service-wide admission policy was added.
- No persistent/shared cache or final assembled-audio cache exists. The contract/version marker must be advanced if future changes alter how validated PCM should be interpreted.
- Payload limits cap stored PCM, not all temporary codec/request memory. Expiry is lazy. High concurrent load/cache churn can reduce reuse without allowing partial output or invalid audio.

## Controlled real-test authorization and exact procedure

**Exactly ONE initial controlled real Listening TTS request is authorized for the operator. None was performed here.** Use an already generated existing owned Listening exercise; do not generate another exercise, mutate data or test other providers/skills.

1. Load the updated backend once using the existing app workflow. Keep that single process running afterward; automatic reload/restart clears the cache. Keep model, voice, speed, delivery settings, script and CEFR unchanged. Use the existing session route through the authenticated Student app. Do not use the generic free-text TTS endpoint.
2. Trigger audio loading **once** for that existing practice. Confirm only one POST `/api/ai/tts/session/...`; do not double-click or open simultaneous retries. Existing two-worker concurrency and one internal read-timeout retry are the entire automatic allowance.
3. Target: HTTP 200, `audio/mpeg`, playable audio with every turn in original order and the existing intended pauses. Do not share audio/source content or object/session identifiers. If successful, stop; replaying the same loaded browser audio needs no additional TTS request.
4. If HTTP 502 occurs, stop and inspect **only** the fixed provider failure category, stage, safe retry flags, bounded cache hit/miss counts and HTTP result. Do not print response bodies, source/turn text, credentials, headers or identifiers. If it is not confirmed `READ_TIMEOUT`, or another correctness/media failure appears, no second request is authorized.
5. **One conditional SECOND request is explicitly authorized solely to verify cross-request cache reuse after that confirmed read-timeout failure.** This is not an instruction to retry immediately. First confirm the first HTTP request has finished and the same backend process has stayed alive without reload/restart, the exact existing session/script/settings are unchanged, no concurrent TTS request is running, and fewer than 15 minutes have elapsed. If these conditions cannot be established, stop instead of claiming a cache-reuse test.
6. Then trigger audio loading for that **same** practice exactly once more. Record only safe cache hit/miss counts and provider-call metadata. A positive hit count demonstrates reuse; cached turns must make zero new provider calls, with synthesis limited to missing contracts. If the second response is 200, verify complete ordered playback. If it fails again, or reports no hits, stop and report the safe outcome; do not claim reuse was proven without hits. No third request, timeout increase, new generation or fixture creation is authorized.

The second request is a separate, explicitly conditional operator allowance needed to observe real reuse across a failed HTTP request. It is not an extra automatic application retry and does not change either request's internal budget. No real test, provider call, live mutation, deployment, commit or push was executed during implementation.

LISTENING TTS SEGMENT REUSE COMPLETE — REAL TEST AUTHORIZED
