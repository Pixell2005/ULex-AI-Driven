# ULex Listening L3 — speaker-aware dialogue TTS

## Baseline and outcome

Branch: `backup/reading-phase16f-stable`. HEAD: `25aef79ae78e112511239804145a660c2fa4dbc9`. The working tree already contained L1/L2 and earlier evidence; those changes were preserved. The task-local baseline is `listening-l3-baseline.json`. This report describes incremental L3 work, not every inherited uncommitted file.

Speaker-aware Listening audio is implemented and verified offline. No real provider, live Supabase operation, migration, permanent audio Storage, deployment, commit or push was performed. Perceptual voice distinction and real-provider compatibility remain for one controlled real audio test.

## Previous one-voice root cause and flow

The Student selects authorized material and Listening. Existing generation privately extracts the Teacher PDF, selects the L1 authoritative excerpt, applies L2 candidate validation and persists the script in `exercise_questions.reading_passage`. The pre-submit exercise response hides script and answer keys. The frontend requests `POST /api/ai/tts/session/{session_id}` without a body, receives an MP3 Blob and plays it in one audio element.

Previously the session endpoint passed the complete persisted script to `openai_service.generate_tts`. That function issued one `audio.speech.create` request with one configured narrator voice. Speaker labels had no effect on voice selection.

Now the endpoint still enforces Active account, UUID validity, session ownership and Listening skill before loading the saved script. L1 suitability validation still runs before synthesis. A dedicated Listening service parses explicit dialogue and returns one MP3. Ordinary prose still calls the original, unchanged `generate_tts(script, saved_cefr)` function. The unrelated generic `/api/ai/tts` endpoint remains unchanged.

## Parser and source fidelity

The parser accepts line-start explicit labels such as Sarah, Kevin, Teacher, Student, Speaker 1 and Speaker 2. Labels require a colon followed by whitespace or line end; a prose clock such as `12:30` does not create a speaker. Labels are drawn exclusively from the saved script. No AI identities or external lookup is used.

Each turn is an exact source slice ending at the next explicit label. Internal wording, numbers, punctuation and multiline text remain intact. Only the label and boundary whitespace are excluded from the spoken input. The stored script is never altered. Turn ordering is preserved; consecutive turns are not merged or reordered.

Empty turns, mixed/unsupported label structures, prose before dialogue, inline speaker changes and excessive turns fail closed with a controlled source error. The parser does not guess dialogue from quotation marks or general punctuation. Prose with no label signals uses the original full-text narrator path.

Bounds: 3,000 script characters, 24 turns, 8 MB per received segment, 300 seconds of decoded/combined audio, 60-second provider client timeout with zero SDK retries, and 180 seconds for the complete synthesis operation. Unknown or ambiguous structures may require source formatting correction rather than a paid retry.

L1 has two narrowly scoped label-recognition updates: numbered labels and labels on their own line are accepted; numbered labels are also excluded from English word counts. Instruction/metadata exclusion, contiguous source selection, suitability thresholds, source wording and the entire L2 implementation remain unchanged. A regression test rejects short content whose numbered labels would otherwise inflate suitability counts.

## Deterministic voice assignment

Distinct labels receive voices in first-appearance order: `nova`, `onyx`, `alloy`, `echo`, `shimmer`, `fable`, then deterministic reuse. A normalized label always retains its assigned voice across its turns. The same saved script yields the same assignment on repeated requests, across process restarts and sessions containing that identical script. No name/gender dictionary or gender claim is used. The invented Sarah/Kevin fixture maps Sarah to nova, Kevin to onyx and Sarah again to nova; neutral numbered speakers use the same contrasting assignment rule.

Prose retains the configured narrator voice and existing configuration fallback. CEFR remains server-loaded; TTS does not add a new pronunciation/speed mapping. CEFR personalization continues in the unchanged generation flow.

## Synthesis, combination and format

Dialogue turns are synthesized serially through the existing provider client/model, one MP3 request per turn. Labels are not included in provider input. Each MP3 is decoded to 24 kHz mono PCM using PyAV, followed by a 200 ms silence between turns. The accumulated PCM is encoded into one MP3 container using libmp3lame at 96 kbps, with continuous timestamps and duration metadata. This uses PyAV audio frame/resampler/container facilities; see the [PyAV audio API](https://pyav.org/docs/develop/api/audio.html).

The implementation does not concatenate raw MP3 files or ID3 headers. Actual decoded frames, nonempty content, segment size, duration and the final combined container are validated. A declared-vs-decoded duration mismatch greater than 150 ms rejects a truncated source segment; the final decode must match expected PCM duration within 100 ms. These conservative checks must still be confirmed against one real provider response.

Everything is held in memory. Codec operations run in worker threads; no audio file is written. `av==16.0.1` is declared in backend requirements and was installed/tested in the local backend environment. The codec is checked before the first dialogue provider request. A backend runtime must install the updated requirements before the controlled test.

Public response: one `audio/mpeg` body with `Cache-Control: no-store`. The unchanged frontend response validator and Blob/player contract remain in use. The UI retains Play/Pause, progress, duration and replay. Offline media-event tests simulate browser playback; actual audible quality has not been claimed.

## Failure handling, privacy and cost

A failed middle turn, invalid media type, fake MP3 header, truncated container, codec failure, excessive audio or timeout produces a controlled error. Synthesis stops; no successful partial body is returned and later turns are not requested after a detected failure. A previously successful turn can still incur provider cost when a later turn fails. There is no automatic question regeneration or TTS retry.

The client sends only the existing session endpoint request. It cannot supply script, speaker text, mapping or answer keys. Extra client JSON is not used to select synthesized content. Ownership denial occurs before script lookup or synthesis, and inactive users are denied before session access. No new source/voice/provider detail is added to public JSON, logs or persistence. Transcript and key privacy before submission continue to be covered by existing generation, scoring and frontend tests.

The new frontend helper joins concurrent pending audio requests by authenticated account ID and session ID, with at most eight distinct pending requests. Entries are evicted on success/failure. Unmount/replacement cleanup now revokes the actual current Blob URL. Existing replay reuses that URL and does not request new audio.

Dialogue costs one request per turn, at most 24 per audio attempt; narrator prose still uses one request. This increases request overhead and latency without changing exercise generation/verifier call limits. There is no permanent cache, cross-tab/worker deduplication or retention after completion. A subsequent load, explicit retry after failure or process/browser restart may synthesize again and incur cost. Cancellation/timeout cannot undo provider work already performed.

## Regression results

| Check | Final result |
| --- | --- |
| New backend speaker/audio/security/preservation tests | 20 PASS |
| Listening L1/L2 plus L3 focused suite | 82 PASS |
| Full backend | 518 PASS; 0 failures/errors |
| New frontend audio deduplication/lifecycle/player tests | 8 PASS |
| Full frontend | 324 PASS across 24 files |
| TypeScript configured `tsc --noEmit` | PASS, exit 0 |
| Python compile, app and tests | PASS, exit 0 |
| Production frontend build | PASS, exit 0 |
| `git diff --check` | PASS, exit 0 |
| Real provider/perceptual audio/live Supabase | SKIPPED by task instruction |

Full backend coverage includes existing TTS, L1/L2 call limits, generation, scoring, security/ownership, idempotency, persistence and Reading regressions. Full frontend includes exercise, Result, History/Progress-related integration, auth/routes and Reading layout/review suites. Preservation guards retain all original hashes after reversing only the exact authorized Listening audio edits in the shared Exercise file; an unrelated Reading/UI edit still fails. The L3 baseline independently checks unchanged production generation/scoring/Reading/security files and migrations 001–009. SQL execution was not repeated because no SQL/migration changed.

Invented audio fixtures pass through the real local MP3 encoder and decoder. Tests verify source turn order, stable voices, neutral speakers, deterministic voice reuse, multiline text, label removal, ordinary prose, ambiguity rejection, incomplete audio failures, Active/owner enforcement, authoritative CEFR/script, MIME and no-store response. Tests also cover concurrent deduplication, failure eviction, account isolation, bounded pending requests, Blob revocation, duration, progress, pause and replay. Provider voices/audio are mocked, so these tests do not prove perceptual realism.

Frontend fork runners stalled in this environment; the final complete run used Vitest's thread pool with one worker and passed. Existing dependency deprecation, Vite JSON-import/large-chunk and Git LF/CRLF notices are non-blocking. Final logs: `listening-l3-focused-run.txt`, `listening-l3-backend-run.txt`, `listening-l3-frontend-threads-run.txt`, `listening-l3-typescript-run.txt`, `listening-l3-compile-run.txt`, `listening-l3-build-run.txt`, `listening-l3-diff-run.txt`. Aggregate results: `listening-l3-checks.json`. Task-scoped existing-suite outputs use `listening-l3-suite-*` and `listening-l3-frontend-evidence.json`.

## Exact incremental L3 files

Production:

1. Added `backend/app/services/listening_audio.py` — bounded parser, stable mapping, private serial TTS, PCM assembly and validated MP3 encoding.
2. `backend/app/routes/tts.py` — owned saved Listening script delegates to the new service; no-store audio response.
3. `backend/app/services/listening_source.py` — numbered/standalone explicit label recognition and exclusion from language word counts only.
4. `backend/requirements.txt` — pinned PyAV codec dependency.
5. Added `frontend/src/lib/listening-audio.ts` — bounded account/session pending-request deduplication.
6. `frontend/src/pages/student/Exercise.tsx` — Listening helper call and correct Blob cleanup; no UI redesign or Reading behavior changes.

Tests:

1. Added `backend/tests/test_listening_audio.py`.
2. `backend/tests/generation_test_support.py` — exact inverse of authorized Listening frontend edits for historical whole-file preservation hashes.
3. `backend/tests/test_listening_source.py` — uses that inverse; original Reading assertions retained.
4. `backend/tests/test_listening_semantics.py` — accounts for authorized L3 source/TTS scope; retains full frontend hash through the exact inverse.
5. `backend/tests/test_reading_passage_variety.py` — uses the same inverse; all Reading/generation function assertions retained.
6. Added `frontend/tests/listening-audio.test.tsx`.
7. `frontend/tests/phase16f1-exercise.test.tsx` — current-Blob cleanup and single-player media lifecycle tests.

Documentation/tooling: this report; `docs/listening-l3-baseline.json`, `docs/listening-l3-checks.json`, `docs/listening-l3-backend-check.py`, `docs/listening-l3-evidence-redirect.cjs`, and the task-scoped logs/evidence listed above. Inherited modifications such as `openai_service.py`, `ai.py` and earlier test/evidence files are not new L3 edits.

**NO NEW MIGRATION REQUIRED.** No Storage, database, Reading selector, semantic validator or renderer was changed.

## ONE controlled real dialogue audio test — not executed

1. Install the updated backend requirements and restart the local backend. Use an Active test Student who owns an already persisted Listening session whose authoritative source has alternating Sarah/Kevin or Speaker 1/Speaker 2 turns. Prefer the existing owned session to avoid another question-generation call.
2. In a separately authorized controlled test, request its session audio exactly once through the existing authenticated frontend client (`generateSessionAudio(sessionId)`, no script/body). Resume its existing Exercise page if supported; otherwise a local QA harness can play the returned Blob. Do not generate a new exercise merely to test TTS, print tokens/script, or retry automatically.
3. Confirm HTTP 200, `audio/mpeg`, one playable Blob, finite duration, natural turn pauses and stable distinguishable speaker voices. Labels must not be read aloud; spoken content must retain source wording/order without missing or repeated turns. Check this privately against the authorized completed transcript/source.
4. Play/Pause, inspect progress/duration and replay the same Blob. Replay must make no further TTS/generation request. Confirm pre-submit UI/JSON contains no transcript or correct indices. Existing five questions and saved CEFR must remain unchanged; submission/Result may be checked only if the session is still uncompleted.
5. Stop after this one audio attempt. On failure, retain only HTTP status, safe error and request identifier; do not trigger a paid retry. This implementation task has not authorized or performed that real call.

LISTENING SPEAKER-AWARE TTS COMPLETE — READY FOR CONTROLLED REAL AUDIO TEST
