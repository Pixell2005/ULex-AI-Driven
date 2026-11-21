# Speaking S2: audio and transcription reliability

## Baseline and scope

Branch: `backup/reading-phase16f-stable`. Checkpoint: `7b468d1444313ad5023b53ee97a32db696d2c6b7` (secure Speaking transcript authority). Implementation and all checks were offline. No real AI/STT/TTS requests, live Supabase reads or mutations, migrations, commits, pushes or deployments were performed.

S2 covers recording, temporary local replay, media integrity and completed-file transcription. It does not add acoustic grading, pronunciation or accent assessment, a Speaking semantic verifier, realtime streaming, permanent audio storage, or a Result redesign.

## Recorder defects and lifecycle

The previous recorder could race during permission startup, assumed WebM, lacked complete failure/cancellation handling and usable bounds, and displayed decorative playback. The server accumulated the whole upload before checking size and relied on MIME rather than decoded audio. Transcription used the legacy model without an independent Speaking setting.

`SpeakingRecorder` now synchronously guards startup/recording and checks mediaDevices, getUserMedia, MediaRecorder and supported MIME before requesting permission. Startup, permission denial, initialization, interruption, unsupported formats and short/large recordings have distinct safe English messages. State, timer, errors and replay have accessible text/status/alert or native controls.

An operation epoch rejects stale permission resolutions. Late streams are stopped without constructing a recorder or updating an unmounted component. Stop, Record Again, errors, unexpected termination, session replacement and unmount stop every acquired track idempotently, detach handlers, discard invalid chunks and clear timers. One failing track stop does not prevent cleanup of other tracks. A three-second finalization watchdog rejects missing stop events. Duration ends when Stop is requested, excluding delayed finalization.

Transcription also has synchronous in-flight protection and a session epoch/AbortController. An old session response cannot update the replacement practice or leave its UI stuck. Aborting the browser request does not guarantee cancellation or refund of an already started backend/provider operation.

## MIME, browser support and replay

Preference order is WebM Opus, WebM, MP4 AAC, MP4, WAV. The actual `MediaRecorder.mimeType` is authoritative when present; the selected supported type is the fallback. Centralized mappings use `.webm`, `.m4a`, `.mp3`, or `.wav`. Unknown formats fail locally. The backend supports corresponding WebM, MP4/M4A, MP3/MPEG and WAV aliases and canonicalizes the upload name/type without changing bytes. OGG/FLAC and video are deliberately unsupported in this bounded contract; they are not mislabeled as WebM.

Chromium WebM and Safari-style MP4 behavior are covered with browser mocks. This is not real-device certification.

After valid finalization, the Blob receives a local object URL used by a labeled native audio control. Play, Pause and replay require no upload or provider request. Record Again, replacement, session change and unmount release the audio element and revoke the URL. Playback errors discard invalid local state. Recovered server transcripts without a local Blob are labeled as recovered rather than presented as a replayable recording.

## Duration, size and local media gate

The practical recording range is **2–120 seconds**, suitable for the existing short Speaking responses. The visible timer is UX only; it is not a fluency or speaking-rate measurement. Recording automatically stops at 120 seconds. Empty and too-short recordings cannot transcribe. The frontend byte cap is **20 MiB**, mirrored from the authoritative server constant and below the documented provider file limit.

`bounded_read` reads in chunks of at most **64 KiB**, stops after at most **MAX_BYTES + 1** accumulated bytes, and returns controlled HTTP 413 without trusting Content-Length or calling STT. Multipart infrastructure may already spool a temporary file; audio is not claimed to remain exclusively in RAM. No permanent application audio storage is added.

Before provider setup, PyAV validation runs locally in a worker thread. It checks:

- MIME/container agreement and WAV/MP4/WebM boundaries; MP3 frame/gapless integrity through the unchanged Listening MP3 utility.
- Exactly one decodable audio stream, no video, bounded supported codec combinations, 8–192 kHz and one or two channels.
- Corrupt packets/frames, bounded packet/container counts, nonzero decoded samples and timestamp continuity.
- Duration from decoded sample counts, with **150 ms** min/max codec tolerance (1.85–120.15 seconds).
- Where declared stream duration exists, a declared-minus-decoded discrepancy over 500 ms rejects incomplete content. Container duration is not the primary duration authority.

The exact validated original upload bytes go to STT and retain the S1 audio hash identity. Invalid files fail before a paid call. Unknown-length streaming WebM cannot prove absence of every possible omitted tail; checks reject detectable structural/decode defects, not claim forensic completeness. Media validation does not assess speech quality or acoustics.

## Model, SDK contract and English policy

`SPEAKING_STT_MODEL` defaults to **`gpt-transcribe`**, independent of text, semantic and Listening TTS settings. Only `.env.example` was updated; the real `.env` was not touched. Existing installations without the key receive the default. Optional `whisper-1` uses the same wrapper and media/transcript gates; existing Whisper receipts remain accepted.

Installed OpenAI SDK **1.57.4** accepts the model string and JSON transcription response but has no named `languages` argument. The supported SDK extension `extra_body={"languages":["en"]}` is used for `gpt-transcribe`; legacy Whisper uses `language="en"`. They are never sent together. A real installed AsyncOpenAI client with an HTTPX MockTransport verified multipart `languages[]`, exact file bytes, JSON text extraction and optional language metadata. No SDK upgrade was needed.

Contract references: [Speech-to-text guide](https://developers.openai.com/api/docs/guides/speech-to-text), [transcription API reference](https://developers.openai.com/api/reference/resources/audio/subresources/transcriptions/methods/create), [gpt-transcribe model](https://developers.openai.com/api/docs/models/gpt-transcribe).

The request uses transcription, never translation. Reliable detected non-English codes with no English are rejected; English present is acceptable. Missing, empty or uncertain metadata does not establish language certainty. A conservative local check rejects obvious foreign text only when repeated known markers appear with no English grammatical markers. It does not classify accents or reject names/isolated borrowed words. English suitability cannot be guaranteed when metadata is absent or ambiguous.

Empty/whitespace, known no-speech placeholders and transcripts over 10,000 characters are rejected. Interior words and newlines are preserved; no grammar correction, rewriting or second GPT call occurs. Provider objects, usage, hashes and error bodies do not enter the browser response.

One successful Transcribe action makes **one logical STT call**, with a **60-second timeout** and **zero SDK automatic retries**. Provider setup/call failures become fixed safe errors. There is no hidden language-detection or cleanup call.

## S1 authority, privacy and preservation

JWT, Active Student, ownership, Speaking skill, pending/completed checks, receipt/version CAS and server transcript authority remain intact. Same-Blob retries keep their request ID and persisted success can recover without STT; new recordings receive a new ID. Record Again clears local audio but preserves the prior server receipt until authorized successful replacement. Invalid retranscription leaves the old transcript recoverable. Browser text cannot become scoring authority; completed transcripts cannot be replaced.

The public response remains application-owned session/transcript/receipt/version/completion data. No raw audio, transcripts, hashes, private prompts, credentials or provider bodies are logged by the new code. Temporary browser audio is released; no audio bucket or permanent files are introduced. Existing process-local concurrency limits remain: multi-worker in-flight paid-call deduplication is not newly guaranteed.

Speaking scoring remains transcript-only with the existing deterministic overall score and claim guard. Reading selectors/semantic logic, Listening generation/TTS, Writing, generation recovery, Result, History and Progress production behavior are unchanged. Preservation tests compare frozen functions/UI sections and authority files against the checkpoint rather than treating all modified shared files as unchanged.

**No migration is required. Migrations 001–009 are unchanged; no Migration 010 was created.**

## Exact production files

Modified:

1. `backend/.env.example`
2. `backend/app/core/config.py`
3. `backend/app/core/safe_errors.py`
4. `backend/app/routes/transcribe.py`
5. `backend/app/services/openai_service.py` — Speaking STT wrapper/constants only; generic TTS and generation preserved.
6. `backend/app/services/speaking_state.py` — accepts modern and legacy receipt provider labels.
7. `frontend/src/lib/backend.ts` — optional transcription abort signal.
8. `frontend/src/pages/student/Exercise.tsx` — Speaking recorder/replay/request lifecycle only.

Added:

1. `backend/app/services/speaking_media.py`
2. `backend/app/services/speaking_stt.py`
3. `frontend/src/lib/speaking-recorder.ts`

## Exact test changes and evidence

Added tests/support:

1. `backend/tests/test_speaking_s2.py`
2. `backend/tests/speaking_media_test_support.py`
3. `backend/tests/speaking_s2_test_support.py`
4. `frontend/tests/speaking-s2.test.tsx`
5. `frontend/tests/speaking-s2-flow.test.tsx`

Modified tests/support:

1. `backend/tests/speaking_test_support.py`
2. `backend/tests/test_speaking_s1.py`
3. `backend/tests/test_listening_l4.py`
4. `backend/tests/test_reliability_audit.py`
5. `backend/tests/test_remaining_reliability.py`

Historical guards use explicit checkpoint adapters for the permitted S2 edits, backed by new actual-source preservation checks. Provider failure/empty-response tests now use valid local WAV instead of fake bytes so they reach their intended provider boundary. Listening expectations and production behavior were not changed.

Task evidence includes `docs/speaking-s2-baseline.json`, `docs/speaking-s2-backend-check.py`, `docs/speaking-s2-evidence-redirect.cjs`, scoped suite evidence and `docs/speaking-s2-*-run.txt`. Scoped runners avoid overwriting historical evidence. Earlier initial/focused run logs may show pre-final counts; the final full runs below are authoritative.

| Final check | Result |
| --- | --- |
| Focused Speaking backend | PASS: 57 (33 S1 + 24 S2) |
| New Speaking frontend, included in full run | PASS: 34 (26 controller + 8 mounted flow) |
| Existing S1 frontend, included in full run | PASS: 5 |
| Full backend | PASS: 649, zero failures |
| Full frontend | PASS: 363 across 27 files, zero failures |
| TypeScript `tsc --noEmit` | PASS |
| Python compile | PASS |
| Production frontend build | PASS |
| `git diff --check` | PASS |

Full backend tests used process-only `LISTENING_NARRATOR_VOICE=alloy` and `LISTENING_TTS_SPEED=1.0`; no `.env` change. All providers were mocked. The existing build chunk-size warning is non-blocking. Final TypeScript execution passed after automatic approval timed out before an attempted rerun started. No check remains blocked.

## Limits and one later controlled test

Real microphone hardware, permission behavior on physical desktop/mobile devices, account access to the chosen model, provider latency/accuracy and the live end-to-end receipt workflow were **NOT RUN**. Browser mocks and generated local media do not certify every browser codec. No production/device/provider success is claimed from offline results.

Run later, only with explicit authorization for one paid acceptance attempt:

1. Sign in as an Active Student; open a fresh owned Speaking practice.
2. Record one natural English response between 2 and 120 seconds, below 20 MiB. Check startup state, timer and Stop; confirm the microphone indicator turns off after Stop. Navigation cleanup and duration auto-stop can be checked locally without transcription.
3. Play, Pause and replay the local recording. Confirm actual audio and no transcription/network request from replay.
4. Press Transcribe **once**. Confirm `gpt-transcribe`, upload success, reasonably faithful original English transcript and no translation/correction. If it fails, stop and retain safe status/response evidence; do not automatically retry.
5. Confirm the receipt persists and recovery after refresh works without another STT request. Do not replace or forge it.
6. Submit **once**. Confirm server transcript authority, deterministic score and transcript-only feedback without pronunciation, accent or acoustic claims.
7. Check Result, History and Progress, then navigate away and confirm microphone cleanup.

No part of this controlled provider test was executed during S2. All current edits remain uncommitted on the requested branch.

SPEAKING S2 COMPLETE — READY FOR S3
