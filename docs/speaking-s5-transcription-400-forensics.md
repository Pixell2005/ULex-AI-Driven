# Speaking S5 transcription HTTP 400: offline forensics

## 1. Checkpoint and scope

Branch `backup/reading-phase16f-stable`; HEAD `9e4d02026c9dd3372a07da4eed8493f02e6b2254` (`checkpoint: harden Speaking semantic verifier`). Tracked working tree was clean at entry and remains clean. Only diagnosis artifacts under docs were added. No production/test source, configuration, `.env`, frontend, migration or database changed; no real STT/provider call, user audio access, live Supabase operation, commit, push or deployment occurred. Synthetic audio stayed in memory and was not saved as audio files.

## 2. Real safe facts and limits of the evidence

The user reports successful Speaking generation, a displayed task, completed browser recording and working local replay. Transcript recovery GET returned 200; transcription POST returned 400 twice, the second being accidental/manual. No real response JSON, recording MIME/duration, media-validation category, actual session/request identifiers or provider-stage trace is supplied for those POSTs.

**HTTP 400 does not establish that the STT provider was never called.** The route converts any ValueError from transcribe_audio to 400, including local media failures **and** post-provider transcript checks (no speech, excessive transcript length, no usable English). SDK/provider errors themselves become RuntimeError/public 502. GET 200 establishes a successful owned-session state read, not successful audio decoding or transcription. These distinctions prevent claiming the real failed gate from its status alone.

## 3. Frontend recording → replay → upload

The recorder lives in `frontend/src/lib/speaking-recorder.ts`; Exercise uses that controller, rather than building its own MediaRecorder.

- Preferred MIME order: audio/webm;codecs=opus → audio/webm → audio/mp4;codecs=mp4a.40.2 → audio/mp4 → audio/wav. Choose the first MediaRecorder.isTypeSupported result.
- Acquire getUserMedia({audio:true}); construct MediaRecorder(stream,{mimeType:selected}). `recorder.mimeType || selected` is captured as **actual** MIME. Thus reported recorder MIME wins; requested MIME is only the fallback when the recorder reports an empty value. Chunk MIME is not separately used to overwrite it.
- Call recorder.start(1000): a **1,000 ms timeslice** is used. Append every nonempty dataavailable Blob in arrival order; enforce 20 MiB accumulated chunk size. No transcoding, normalization, header stripping or byte alteration occurs.
- Stop is guarded/idempotent. It records wall-clock stop time, starts a three-second completion watchdog, calls recorder.stop(), then immediately stops tracks. It does **not** call requestData(). A normal final dataavailable event is expected before onstop. Onstop clears timers/stops tracks, requires a requested stop, constructs new Blob(chunks,{type:actual}), checks nonzero size and wall-clock duration ≥2 seconds, and creates a local object URL for that exact Blob. Browser finalization timing is relied on; existing mocks do not reproduce asynchronous native encoder flushing.
- Maximum wall-clock duration is 120 seconds. Permission delays, recording starts, replacements/navigation and stale events are controlled by epochs. Reset/unmount detach recorder handlers, stop tracks and revoke the prior URL. Tracks are stopped at most once. Replay failure invalidates the Blob. The ready replay URL remains until replacement/reset/unmount; upload does not revoke it.
- Exercise renders native audio controls over recording.url. handleTranscribe takes **recording.blob**, derives recordingFilename(blob.type), and passes that same object to transcribeAudio. Existing flow tests verify retry uses the same Blob and request ID. Replay uses the object URL of that Blob; upload appends that Blob unchanged, so there is no separate replay/upload audio conversion in application code.
- backend.ts appends audio, session_id, request_id and optional expected_receipt to FormData. authenticatedFetch supplies authentication and keeps the browser-generated multipart boundary; it does not force a Content-Type. The multipart file-part type comes from Blob.type. Filename is recording.webm, recording.m4a or recording.wav for the preferred formats. The pending ref prevents simultaneous UI clicks, but a completed failed POST can be manually retried; failure does not create a receipt/recovery record.

**No deterministic frontend/backend MIME mismatch was found.** Actual MIME/bytes of the real recording remain unknown. Native playback success and mocked playback success are different evidence; no actual browser-produced bytes were inspected in this task.

## 4. Backend path

`routes/transcribe.py` validates identifiers, loads the Active Student-owned Speaking session, acquires its lock, checks score/receipt/version, performs a bounded read and computes the transient audio hash. An existing successful matching request can recover its saved transcript; failed attempts are not persisted as completed requests. It checks filename and calls the openai_service wrapper, which delegates to speaking_stt.transcribe.

speaking_stt validates the configured model, then runs validate_media in a worker thread **before constructing an STT client**. Media returns canonical MIME/name and decoded duration; original bytes remain unchanged. Only then is the zero-retry, 60-second-timeout client constructed and one transcription request attempted. Post-provider validate_transcript can also raise ValueError. The route persists transcript/hash/receipt by CAS only after successful validation, and always closes the upload.

## 5. Every media-validation gate

All gates below run before STT client construction. Public fixed messages are abbreviated as:

- EMPTY: “Recording is empty. Please record again.”
- LARGE: “Speaking audio is too large.”
- MIME: “This recording format is not supported.”
- INVALID: “Recording media is invalid or incomplete. Please record again.”
- SHORT: “Recording is too short. Record at least 2 seconds.”
- LONG: “Recording exceeds the 120-second limit.”

| Gate in speaking_media.py | Condition / public message | Valid browser recording implications |
|---|---|---|
| Empty, line 61 | Empty body → EMPTY | Expected invalid media; local recorder already blocks empty Blob. |
| MAX_BYTES, line 62 | >20 MiB → LARGE | Policy limit. Actual route bounded_read normally rejects first with **413**, not 400. |
| MIME, 63–65 | Canonical base MIME outside FORMATS → MIME | Parameters/case/outer spaces are normalized. Preferred frontend types align. Incorrect/absent upload type can still fail. |
| WAV signature/size, 67–68 | RIFF/WAVE mismatch or RIFF declared file size not exactly body length → INVALID | Justified completed WAV check. Not applicable to WebM; streaming/nonstandard WAV variants are excluded by policy. |
| MP4 signature, 69–70 | Length <12 or first box not ftyp → INVALID | Conventional recorder MP4 fits; valid variants with leading non-ftyp boxes could be excluded. Not demonstrated for the real recording. |
| MP4 box walk, 71–81 | >10,000 top-level boxes; truncated 8/16-byte header; size below header or beyond body → INVALID | Bounds/cost controls; extended sizes and size-to-EOF are supported. Fragmented MP4 top-level boxes are not intrinsically forbidden. |
| WebM signature, 82–84 | Missing EBML magic → INVALID | Justified MIME/container integrity check. |
| WebM element walk, 33–56 | Invalid VINT, parent bounds, disallowed unknown-size element, >30,000 elements or nesting >6 → INVALID | Bounds/cost checks are justified, but unknown-size **sibling** clusters incorrectly accumulate nesting: confirmed synthetic incompatibility below. |
| MP3 structure, 85–87 | listening_mp3.inspect_mp3 rejects structural/frame/truncation issues → INVALID | Not a preferred recorder selection. MP3 checks remain the existing strict frame parser. |
| PyAV open / decode, 89–122 | Container/decoder exceptions → INVALID | Malformed/unsupported data must fail closed. All these errors currently share one public media message. |
| Format, line 91 | Expected substring absent: wav/mov/matroska/mp3 → INVALID | Real synthetic WebM reports matroska,webm, so the WebM check aligns. |
| Audio count, line 91 | Audio stream count !=1 → INVALID | Explicit single-track policy. Typical audio-only recorder output fits; multi-audio variants are excluded. |
| Video, line 91 | Any video stream → INVALID | Justified audio-only boundary; frontend requests audio only. |
| Codec, line 94 | Codec not in per-kind allowlist → INVALID | Opus/vorbis are allowed for WebM; normal tested Opus reports opus. |
| Packet count/corruption, 96–98 | >20,000 demux packets or corrupt packet flag → INVALID | Bounded processing/integrity. Ordinary 120-second Opus at ~20 ms per packet is well below the count cap. |
| Frame corruption, line 100 | Corrupt frame → INVALID | Justified integrity boundary; none observed in the synthetic incompatibility fixtures. |
| Sample rate, line 100 | Outside 8,000–192,000 Hz → INVALID | Policy bound; synthetic/typical Opus decode is 48,000 Hz. Actual real metadata unknown. |
| Channels, line 100 | Outside mono/stereo → INVALID | Policy bound; no explicit mono request is made in frontend. Multi-channel devices could need policy handling, but no real evidence here. |
| Decoded duration maximum, 101–103 | Sum(frame.samples/frame.sample_rate) >120.15 sec → LONG | Justified authoritative sample-duration cap, with 150 ms codec tolerance. Not wall-clock/PTS duration. |
| Timestamp continuity, 104–108 | Absolute difference between current frame start and previous decoded frame end >250 ms → INVALID | Rejects both forward gaps and backward resets. Demonstrably rejects a clean-decodable synthetic 350 ms gap; browser origin of such a gap is unproven. |
| Nonzero decoded samples, line 109 | No samples → INVALID | Justified; a nonempty Blob does not imply usable decoded audio. |
| MP3 sample integrity, line 110 | Decoded samples != coded samples − gapless samples → INVALID | Existing MP3 completeness policy, not applicable to WebM. |
| Declared duration, 113–114 | Available stream.duration × time_base exceeds decoded sample duration by >500 ms → INVALID | One-sided check; live WebM missing duration is allowed. Declared timeline can include gaps/edits/priming, so a mismatch is not universally proof of truncation. No actual real mismatch is known. |
| Decoded duration minimum, line 115 | Samples decode to <approximately 1.85 sec → SHORT | Browser checks wall-clock ≥2 sec; actual encoded samples can be shorter after stalls/interruptions. Short media is expected rejection. |
| Catch-all, 117–122 | Any other caught local exception → INVALID | Fail closed, but this masks unavailable decoder/runtime dependencies as well as bad media; category telemetry is needed. |

Additional route 400 exits are invalid UUID, non-Speaking session and missing filename; the reported path states those early gates passed. Other route failures use 403/404/409/413/422/502/503 as appropriate. Public ValueErrors **after** a provider response are no speech, transcript >10,000 characters, and reliable/local clear non-English rejection. Non-string malformed provider transcript becomes 502; the route's additional invalid returned-text check is 422. The exact real 400 body could distinguish some of these broad families, but is not retained/supplied here.

## 6. MIME / filename / decoder matrix

| Preferred or accepted actual MIME | Frontend filename | Backend FORMATS kind | Expected PyAV format substring | Allowed decoder codecs |
|---|---|---|---|---|
| audio/webm;codecs=opus; audio/webm | recording.webm | webm | matroska | opus, vorbis |
| audio/mp4;codecs=mp4a.40.2; audio/mp4 | recording.m4a | mp4 | mov | aac, alac, mp3, opus |
| audio/wav | recording.wav | wav | wav | pcm_s16le, pcm_s24le, pcm_s32le, pcm_f32le, pcm_f64le, pcm_u8 |
| audio/m4a (accepted actual alias) | recording.m4a | mp4 | mov | Same MP4 codecs |
| audio/mpeg; audio/mp3 (accepted actual aliases) | recording.mp3 | mp3 | mp3 | mp3, mp3float |
| audio/x-wav (accepted actual alias) | recording.wav | wav | wav | Same WAV codecs |

Only the first three rows are preferred recording selections; the rest are accepted if a recorder reports them as actual MIME. Both frontend and backend strip MIME parameters identically. Backend ignores caller filename as authority and chooses recording + its own canonical extension after validation. No .webm/Opus/container-name contradiction was found. Audio/ogg or an unrecognized actual type is not supported by the recorder path.

## 7. WebM structural finding: confirmed parser defect

_webm_bounds does **not** require finalized SeekHead/Cues, a known Segment size or a fixed Info/Tracks/Cluster ordering. It traverses only Segment, Cluster and BlockGroup as master elements; other elements are treated as bounded payloads. Unknown sizes are explicitly permitted for Segment and Cluster, but forbidden for other elements. Multiple **known-size** clusters work.

Its implementation sets stop=end for any unknown-size Cluster and recursively walks all remaining parent bytes as that Cluster's contents. A later sibling Cluster is consequently treated as a child. If those later Clusters also have unknown sizes, each adds artificial recursion depth. Valid sibling count can therefore hit the nesting limit intended for genuinely nested data.

The docs-only probe encoded invented PCM as a live-style WebM/Opus container using local PyAV with live=1 and cluster_time_limit=1000. It changed only each sibling Cluster's size VINT to the same-width unknown-size sentinel. Findings:

| Synthetic fixture | Decoder outcome | _webm_bounds / full validator |
|---|---|---|
| Live-style Segment, 11 known-size clusters | 10.000 sec, 501 decoded frames, Opus, one audio/no video, zero corrupt flags; no stream duration | PASS / PASS |
| Same container with 11 unknown-size sibling clusters | Same 10.000 sec and 501 frames, zero corrupt flags; max timestamp residual 0.5 ms | FAIL / INVALID |

This is a **confirmed deterministic defect in the parser's intended unknown-size Cluster support**, not evidence that the real Chrome recording had that layout. No actual Chrome-produced Blob fixture exists in the inspected test fixture paths, and no user recording was read or reconstructed. Native decoder completeness is supporting evidence, not a reason to drop independent structural checks indiscriminately.

The same synthetic file reproduced owned GET 200 followed by POST 400 twice through the actual route with mocked session/database boundaries. Both POSTs failed before STT client construction; zero provider calls and zero writes occurred. This proves a possible code path for the reported status pattern, not the historical cause.

## 8. Timestamp analysis: over-strict candidate, not proven real cause

timestamp is the current **decoded frame's presentation start**, frame.pts × frame.time_base. last is the previous timestamp plus its decoded sample span. The comparison is not between raw packet timestamps or between browser timeslice boundaries. Frames without PTS/time_base skip the check; the first frame's starting offset/preroll is not compared. `first` is assigned but never used. Both positive gaps and backward overlap/reset >250 ms reject.

For the normal synthetic Opus fixtures, codec priming/sample-time quantization produced only about 0.5 ms residual, not a >250 ms discontinuity. Thus ordinary small Opus timestamp rounding/preroll does not explain this rule failing in these fixtures. A one-second dataavailable timeslice itself does not imply one-second PTS gaps: chunks are concatenated, then decoded into individual audio frames.

A second synthetic live-style WebM has 3.000 decoded seconds, 151 frames, zero corrupt packet/frame flags and a deliberate forward 350 ms timestamp gap. Its structure passes _webm_bounds, but validate_media returns INVALID. The decoder can present timestamped media with a gap without marking its frames corrupt; clean decoding or potential browser playback does not imply continuity under this application policy.

A stalled/interrupted capture, missing encoded interval or timeline reset is a plausible source of such a discontinuity, but **actual Chrome MediaRecorder behavior and the real recording's PTS were not measured here**. A missing-sample gap and a damaged file are different possibilities. This rule is stricter than decoded-sample integrity alone and merits policy/calibration, but the probe does not establish that all gaps should be accepted. Backward resets, huge elapsed spans and unexplained gaps must not be blindly ignored. The declared-vs-decoded duration rule also needs timeline-aware interpretation if a future gap policy is introduced.

## 9. Playable locally versus validator acceptance

Browser replay can tolerate missing duration/index structures, recover timestamped segments or render discontinuities. The backend independently insists on size, stream/codec, decoded samples, timestamps and container bounds. Local wall-clock duration does not certify decoded sample duration, and a nonempty Blob does not certify completeness. Replay therefore cannot replace validation.

**A — justified strict boundaries:** byte/work caps, MIME/container checks, audio-only single stream, supported codec, sample/channel bounds, corruption flags, nonzero samples, decoded-duration limits and fail-closed decode behavior.

**B — potentially over-strict:** unconditional absolute 250 ms frame discontinuity rule; interpreting declared timeline duration as sample completeness without gaps/edits/priming context; narrow first-ftyp/WAV assumptions for uncommon variants. These are not confirmed real-capture causes.

**C — confirmed deterministic incompatibility:** unknown-size Cluster siblings erroneously treated as nested children. Raising the depth cap would merely postpone the defect and is not a correct fix.

## 10. Existing coverage and offline results

Backend speaking_media_test_support creates invented PCM WAV and finalized WebM/MP4 via PyAV/libav muxing, with monotonic sample-based frame PTS. speaking_s2_test_support is a historical preservation adapter, not a real browser-media fixture generator. Existing S2 tests cover accepted WAV/MP4/Opus/MP3, corruption/truncation, min/max duration, MIME spoofing, invalid rate, video-only data, byte cap, client not constructed on invalid media, original-byte multipart upload and receipt/CAS behavior. They do not cover Chrome-produced Blob bytes, unknown-size sibling clusters, timestamp gaps/resets, actual timesliced browser output or native encoder-finalization timing.

Frontend speaking-s2 and speaking-s2-flow tests use mocked MediaRecorder with invented string Blobs, synchronous stop/data events, mocked playback and clocks. They cover MIME selection/actual-type handling, filenames, cleanup, replay UI, retained retry Blob/ID, double-click guards and navigation. They do not validate EBML, native Chrome encoding, asynchronous final-chunk flush or real decoded timestamps.

This task's **35 synthetic probe assertions passed**: actual known/unknown-cluster decoder/structure comparisons, the 350 ms timestamp fixture, provider-not-constructed checks, mocked GET/POST/no-write reproduction, invalid WAV/MP4/WebM/MP3/empty/size/duration cases, and mocked format/stream/video/codec/packet/frame/rate/channel/packet-cap/declared-duration gates plus production-file hash preservation. Exception categories are inferred from controlled fixture construction, not retroactively attached to the real request. Existing backend S2 suite: **24 passed**. Existing frontend recorder/flow suites: **34 passed in two files**. git diff --check passed. Full backend/frontend/build suites were not rerun for this docs-only diagnosis.

Evidence artifacts: speaking-s5-transcription-media-probe.py, speaking-s5-transcription-media-evidence.json, speaking-s5-transcription-media-run.txt, speaking-s5-transcription-s2-run.txt, speaking-s5-transcription-frontend-run.txt and the local evidence-redirect.cjs, all under docs. No synthetic audio file or private audio was saved.

## 11. Recoverability and classification

Generation diagnostics middleware is restricted to POST /api/ai/exercise; it does not record this transcription route. speaking_media collapses structural/decode errors into INVALID, and neither it nor speaking_stt retains media-stage categories. The HTTP handler returns known safe messages without logging their underlying gate; generic access logs retain method/path/status, not the response body or validator stage. Audio/hash are transient before successful persistence; failed audio is not a durable evidence artifact. No real session/request ID or recorded 400 response detail is available in this task, and no live data/private recording was consulted.

**The exact real 400 cause is not recoverable from the available safe evidence.** Neither the unknown-cluster defect nor the timestamp check can be asserted as that real cause, and the observed 400 does not establish pre-provider rejection. Classification is **A — media validator implementation defect confirmed offline**, combined with **C — insufficient media telemetry for the real request**. B expected-invalid-media remains possible for the real recording. D frontend/backend MIME contract defect is not supported by inspection.

## 12. Smallest safe fix recommendation — not implemented

1. Correct the bounded EBML walker to terminate an unknown-size Cluster at the next appropriate Segment-level sibling, rather than consuming/nesting the rest of the Segment. Preserve parent bounds, finite-element lengths, allowed unknown-size types, genuine nesting/work caps and decoder integrity checks. Do not simply raise depth limits or bypass structure validation. Test known/unknown combinations and truncation/adversarial structures independently.
2. Add media-stage telemetry before any new real attempt. Treat timestamp gaps as a separate diagnosis/calibration item: retain decoded sample limits and corruption checks, distinguish forward gaps from backward resets, measure bounded timeline span/gap count/size, and define an explicit policy before changing acceptance. Any eventual tolerance must be justified by controlled browser-like fixtures, not by playback alone. Preserve original uploaded bytes, ownership/CAS and existing one-call STT behavior.
3. Keep the existing MIME pair and recorder flow unless a native fixture demonstrates a separate issue. Consider a native final-flush regression before changing immediate track cleanup; inspection alone does not prove that cleanup causes truncation.

## 13. Minimal safe diagnostic design

Use a dedicated fixed transcription/media stage event independent of generation traces, with an opaque request correlation ID and allowlisted stage result. Record only known MIME/container/codec enums, bounded byte/duration/channel/rate/packet/frame/gap **buckets or counters**, and booleans for validation reached/passed, provider started/returned and persistence reached. Avoid filenames, device data, hashes of user audio, waveform/sample data, transcripts, provider bodies, URLs, exception messages or tracebacks. Diagnostics must be opt-in/failure-safe and must not alter calls or public acceptance.

Suggested media categories: MEDIA_EMPTY, MEDIA_TOO_LARGE, MEDIA_MIME_UNSUPPORTED, MEDIA_CONTAINER_HEADER_INVALID, MEDIA_CONTAINER_STRUCTURE_INVALID, MEDIA_FORMAT_MISMATCH, MEDIA_STREAM_COUNT_INVALID, MEDIA_VIDEO_PRESENT, MEDIA_CODEC_UNSUPPORTED, MEDIA_PACKET_CORRUPT, MEDIA_FRAME_INVALID, MEDIA_SAMPLE_RATE_INVALID, MEDIA_CHANNEL_COUNT_INVALID, MEDIA_TIMESTAMP_DISCONTINUITY, MEDIA_DECLARED_DURATION_MISMATCH, MEDIA_TOO_SHORT, MEDIA_TOO_LONG, MEDIA_DECODE_FAILED and MEDIA_OTHER_INVALID. Distinguish packet-count/decode-work limits with a fixed dedicated category or fixed limit enum, not arbitrary errors. Separately classify post-provider transcript-empty/length/language rejection and transport failure, so a future 400 can establish whether a paid call happened. Retain safe public messages and fail-closed behavior.

## 14. Potential files and required tests

Future implementation would involve speaking_media.py for the confirmed walker fix and media categories, speaking_stt.py/routes/transcribe.py plus a small safe diagnostic helper for stage correlation. No evidence-authority/verifier/generation/S1 receipt/score/S4 review/Reading/Listening/Writing/database change is indicated. Frontend recorder/API changes are unnecessary without new proof; frontend tests can add native-compatible fixtures and final-flush scenarios.

Required regressions: unknown Segment with known clusters; one/many unknown-size sibling clusters with exact decoded preservation; mixed known/unknown clusters; optional omitted SeekHead/Cues/duration; bounded malicious/deep/oversize/truncated EBML; actual synthetic browser-like Opus fixtures across timeslices; PTS rounding/preroll, forward gaps and backward resets; sample-vs-wall-duration and declared-duration policy; all media branches; no client/no writes on rejection; transcript-validation versus media failure stage; MIME/filename/original-byte identity; final-data-before-stop handling; disabled/throwing diagnostic equivalence; private sentinel exclusion; owned receipt/CAS/recovery; full Speaking and unrelated-skill suites after a real fix.

## 15. Next real attempt and verdict

**Another real transcription is not justified now.** Correct the proven structural defect and implement safe stage diagnostics in a separately authorized task first; validate them offline and prepare a controlled browser-compatible fixture. Do not repeat either real failed POST, retrieve user audio or trigger provider/STT here. A future controlled test needs explicit authorization and useful telemetry. This task is diagnosis only: the defect has not been fixed.

SPEAKING S5 TRANSCRIPTION FORENSICS — MEDIA VALIDATOR DEFECT CONFIRMED
