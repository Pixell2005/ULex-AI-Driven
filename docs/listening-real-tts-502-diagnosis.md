# ULex Listening L3 — real TTS 502 diagnosis and repair

## Outcome and evidence limits

Branch: `backup/reading-phase16f-stable`. HEAD: `25aef79ae78e112511239804145a660c2fa4dbc9`, with inherited uncommitted L1/L2/L3 and complete-context work preserved.

A confirmed SDK wrapper/header defect reproduces the reported public 502 offline. It is fixed. A separate duration-validation false rejection was also reproduced with a valid locally encoded VBR MP3 and replaced with frame/sample completeness checks. Safe stage diagnostics now distinguish future failures. **No real AI/TTS request, live data modification, deployment, commit or push occurred.**

The historical TTS response body and stack/stage were not retained. Consequently, a preceding provider/network failure in that historical attempt cannot be excluded. The confirmed wrapper defect is the strongest explanation: the pinned SDK's normal successful response inevitably failed the old dialogue path before MP3 decoding. This report does not claim a successful real-provider retest.

## Read-only session inspection

Session: `c44a2093-414b-4211-95ca-c710e72137b9`. Only its session metadata and first question's saved script field were read; no transcript text, credentials, locators or keys were printed. Structural evidence is in `listening-tts502-session-structure.json`.

- Skill/CEFR: Listening / B1.
- Saved script length: 1,063 characters.
- Complete-context saved-script validation: PASS.
- Speaker parser: PASS; **explicit dialogue, 12 turns**, not the prose narrator path.
- The local dependency environment has PyAV installed and uses the default `tts-1` configuration.

| Turn indexes, zero-based | Label | Voice | Text-length bucket |
| --- | --- | --- | --- |
| 0, 2, 10 | Sarah | nova | 1–80 characters |
| 4, 6, 8 | Sarah | nova | 81–160 characters |
| 3, 7, 9, 11 | Kevin | onyx | 1–80 characters |
| 1, 5 | Kevin | onyx | 81–160 characters |

These names are source labels, not inferred identities. Voice assignment and ordered spoken slices remain unchanged. Parsing/turn limits are not the likely failing stage for this session. Local dependency/configuration inspection does not independently prove which interpreter served the historical HTTP request.

## Confirmed root cause: SDK response media access

The old dialogue code used `response.headers.get(...)`. Installed/pinned OpenAI SDK **1.57.4** declares `audio.speech.create` as returning `HttpxBinaryResponseContent`. Its local `_legacy_response.py` implementation has `.response`, `.read()` and `.content`, but no direct `.headers` property. Headers are at **`response.response.headers`**.

Thus a valid response raised `AttributeError` in media validation. The broad synthesis catch converted it to RuntimeError, and the endpoint converted that to exactly:

`HTTP 502 {"detail":"Listening audio could not be generated."}`

An invented MP3 wrapped in the **actual installed SDK class**, with the provider replaced by an AsyncMock, reproduced failure after one mock speech call and before decode. The same wrapper succeeds after repair, synthesizing both invented turns and returning one decodable MP3. Earlier tests used a SimpleNamespace with direct headers and missed this contract mismatch.

The repair supports direct headers where available and falls back to nested HTTP response headers, matching the already-working generic narrator helper. It preserves MIME validation and reads binary content through the SDK's existing `.read()` method. HTTP Content-Length is compared to the returned byte count only for an identity body: HTTPX automatically decompresses HTTP-encoded content, while Content-Length describes compressed wire bytes. A real SDK wrapper around a locally constructed gzip HTTP response is tested; malformed identity Content-Length still fails.

Official OpenAI documentation describes the speech endpoint's binary audio output and MP3 format; the **installed local SDK source** establishes this version-specific wrapper contract. Reference consulted using OpenAI Docs: [Create speech](https://developers.openai.com/api/reference/resources/audio/subresources/speech/methods/create).

## Every path to the exact public 502

The session endpoint's RuntimeError handler returns that fixed public detail. The following can reach it:

| Path | Internal cause/stage |
| --- | --- |
| Pre-synthesis database reads | Session/question REST or configuration failure; `LISTENING_TTS_LOAD` |
| Dialogue setup | Missing PyAV/encoder or provider client configuration; `LISTENING_TTS_SETUP` |
| Provider operation | Authentication/rate-limit/API/network exception during a turn; `LISTENING_TTS_PROVIDER` |
| Narrator operation | Existing generic helper's client/provider/read/header/media RuntimeError; provider stage, with original helper unchanged |
| Response media access | Old missing direct wrapper headers; now repaired. Invalid MIME/body read/identity byte length remains `LISTENING_TTS_MEDIA` |
| MP3 structure/decoding | Bad ID3/MPEG framing, incomplete declared frame sequence, corrupt packet/frame, decoder exception; `LISTENING_TTS_SEGMENT_DECODE` |
| Sample completeness | Decoded sample count disagrees with complete coded frames and gapless metadata; `LISTENING_TTS_DURATION_CHECK` |
| Resampling | Codec/resampler exception or output sample count mismatch; `LISTENING_TTS_RESAMPLE` |
| PCM combination | Excessive total audio or an invalid combination; `LISTENING_TTS_COMBINE` |
| Final encoding | Encoder/muxer failure; `LISTENING_TTS_FINAL_ENCODE` |
| Final validation | Invalid combined MP3 or any mismatch with original combined PCM samples; `LISTENING_TTS_FINAL_VALIDATE` |
| Whole-operation timeout | Existing 180-second limit; logs TIMEOUT at the last active stage |
| Unexpected internal exceptions | Converted to a controlled AudioFailure with a fixed safe category |

The known parser's ValueError is a source error, **422 rather than this 502**. Invalid UUID is 400; absent session 404; missing/non-Listening source has its existing 400/422 behavior. Authentication, Active-account and ownership denial happen before synthesis. None of those expected denials implies an audio-decoder fault. Partial turn failure never returns a successful partial MP3.

## Duration audit: padding versus estimated container time

The old checks were a segment container-vs-decoded difference greater than 150 ms and a final PCM-vs-decoded difference greater than 100 ms.

Ten genuine local MP3 fixtures, covering 8/16/24/44.1/48 kHz with and without Xing gapless metadata, passed the old segment check. For an 80 ms input, an untagged 8 kHz MP3 decoded to 288 ms—208 ms of real codec delay/padding—but its container time also included that padding. **Padding exceeding 150 ms alone did not reproduce the historical rejection.** Tagged variants correctly trimmed to their original sample counts. Ordinary fixed-rate padding is therefore not asserted as the historical root cause.

However, a valid 24 kHz VBR fixture without Xing had **container estimate 8.191664 seconds versus decoded 5.064 seconds**. All encoded frames were present and decodable, but the old 150 ms guard falsely rejected it. This demonstrates why a container duration estimate is not a completeness oracle. FFmpeg explicitly handles Xing frame counts and encoder padding separately; see its [MP3 demuxer source](https://www.ffmpeg.org/doxygen/8.1/mp3dec_8c_source.html).

The two fixed millisecond comparisons were therefore replaced, not simply widened:

1. Inspect bounded MPEG Layer III bytes, complete frame lengths, consistent version/rate, known ID3 boundaries and Xing/Info frame counts where supplied.
2. Reject incomplete frames, missing declared whole frames, junk, invalid metadata, and corrupt/undecodable packets or frames.
3. Count samples actually decoded at the native rate. Require conservation against complete coded audio frames, subtracting explicit LAME/Lavc/Lavf gapless delay/padding sample metadata.
4. Require resampled output to match the native decoded count converted to 24 kHz, with at most **one sample** for integer-rate rounding. Container duration is never used as acceptance evidence.
5. Encode one final MP3 with existing libmp3lame settings and gapless metadata. Fully decode/validate it and require **exact equality** with the combined input PCM sample count, replacing the old 100 ms tolerance. Even one missing final sample fails.

The new VBR fixture passes without removing real audio or relaxing frame completeness. Existing half-file truncation tests still fail, and a new test rejects removal of a complete trailing frame from a declared Xing sequence. Valid short audio and rate conversions remain accepted.

The checker supports bounded indexed-bitrate MPEG-1/2/2.5 Layer III and common ID3/Xing/Info gapless metadata. Unusual unsupported free-format/tag/encoder variants fail closed. A headerless stream with no declared frame total cannot independently reveal omitted *whole* trailing frames if it otherwise ends cleanly; identity HTTP byte counts and actual frame/decode validity still apply. Structural validation cannot prove which words a provider spoke. These limits are distinct from the enforced no-partial-success rule across turns.

## Safe diagnostics and preservation

Each audio attempt has an internal random run ID and a request-local ContextVar trace shared with its codec worker. Failure logs contain only fixed stage/category, bounded zero-based turn index and turn count. No script, speaker name, provider body, arbitrary exception message, header, credential, token or private URL is logged. Unknown diagnostic values are discarded/sanitized; logging failure cannot break successful synthesis. Public error JSON remains unchanged.

Dialogue failures are logged before the scope closes; database failures receive a separate LOAD record without duplicate synthesis logging. Parser, setup, provider, media, segment decode, sample validation, resampling, combination, final encoding and final validation have distinct stages. Success uses an info record. No new permanent audio storage is introduced.

Speaker parser, voices, source wording/order, pauses, ownership checks and one `audio/mpeg` response remain intact. Prose still uses the original narrator helper. The complete-context selector, L1/L2, generation/verifier limits, objective scoring, idempotency, frontend/player, answer-key hiding and migrations 001–009 are hash-preserved by the new task baseline. Reading remains unchanged. **No migration or dependency update is required.**

## Regression results

| Check | Result |
| --- | --- |
| New SDK/media/padding/VBR/integrity/diagnostic tests | 17 PASS |
| Combined focused Listening L1/L2/L3/context/502 suite | 121 PASS |
| Full backend | 557 PASS, 0 failures/errors |
| Full frontend | 324 PASS across 24 files |
| TypeScript | PASS, exit 0 |
| Python compile, app and tests | PASS, exit 0 |
| Production build | PASS, exit 0 |
| `git diff --check` | PASS, exit 0 |
| Read-only session structure inspection | PASS |
| Real AI/TTS retest | SKIPPED by instruction; zero provider calls |

Existing dependency deprecation, Vite JSON-import/large-chunk and Git LF/CRLF notices are non-blocking. Offline evidence proves SDK compatibility and codec/sample behavior; perceptual and real-provider acceptance remains pending.

Evidence includes `listening-tts502-session-structure.json`, `listening-tts502-offline-before.json`, `listening-tts502-offline-after.json`, `listening-tts502-baseline.json`, `listening-tts502-checks.json`, task-focused/backend/frontend/TypeScript/compile/build/diff logs, probe logs and task-scoped existing-suite outputs. The before snapshot was captured before repair and is preserved when rerunning the current helper.

## Exact incremental files

Production:

1. `backend/app/services/listening_audio.py` — SDK header compatibility, HTTP representation handling, frame/sample validation, final exact sample conservation and staged controlled failures.
2. `backend/app/routes/tts.py` — safe database-load diagnostics; ownership/auth/source loading and public response unchanged.
3. Added `backend/app/services/listening_mp3.py` — bounded frame/gapless metadata integrity inspection.
4. Added `backend/app/core/listening_tts_diagnostics.py` — fixed-stage/category, request-local safe logging.

Tests:

1. Added `backend/tests/test_listening_tts_502.py` — 17 offline tests using actual SDK wrappers and locally encoded MP3 fixtures.
2. `backend/tests/test_listening_context.py` — accounts for this explicitly authorized later L3 audio/route scope; new baseline tests independently freeze L1/L2/complete-context/Reading/frontend/migrations.

Documentation/tooling: this report; `listening-tts502-baseline.json`, `listening-tts502-session-structure.json`, `listening-tts502-checks.json`, `listening-tts502-offline-probe.py`, `listening-tts502-sample-probe.py`, `listening-tts502-backend-check.py`, `listening-tts502-evidence-redirect.cjs`, and generated `listening-tts502-*` evidence/logs. Earlier working-tree changes are inherited, not edits from this diagnosis. Everything remains uncommitted; no push or deployment occurred.

## ONE controlled audio retest — not executed

1. Restart the local backend with the corrected code and unchanged declared requirements. Sign in as the Active test Student who owns session `c44a2093-414b-4211-95ca-c710e72137b9`.
2. After separate explicit authorization, request its session audio **once** through the existing authenticated frontend client/endpoint. Send no script, mapping or key. Do not start a new practice action or regenerate its five questions.
3. One audio attempt can make up to 12 sequential TTS calls for this saved dialogue; a failed turn may still incur cost for earlier turns. Do not automatically retry.
4. Confirm HTTP 200, one valid `audio/mpeg` Blob, stable Sarah/nova and Kevin/onyx alternation, complete ordered spoken turns with labels excluded, finite duration, Play/Pause/progress and replay without another TTS request. Do not publish the private transcript or provider body.
5. On failure, stop and retain only HTTP status and the safe `listening_tts` run/stage/category/turn counts. That evidence can distinguish provider/codec/integrity stages without another paid reproduction.

LISTENING REAL TTS 502 ROOT CAUSE FIXED — READY FOR ONE CONTROLLED AUDIO RETEST
