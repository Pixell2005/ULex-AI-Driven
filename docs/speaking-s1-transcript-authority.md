# Speaking S1: server transcript authority

## Outcome and baseline

Implemented on `backup/reading-phase16f-stable`, from checkpoint `1c7688cc7cb8ad85a2ad9033858dd2c20bde8357`. Tracked files were clean at the start; earlier untracked evidence was preserved. S1 changes are uncommitted. No real AI/STT/TTS calls, live Supabase access/mutations, migrations, deployment, commits or pushes occurred.

**No migration is required.** Existing `practice_sessions.writing_text`, `answers` JSONB and nullable `score`, with backend-only writes, provide the necessary authority and conditional-update invariant. Migrations 001–009 are unchanged. This completes S1 correctness/security, not real Speaking or microphone acceptance.

## Original vulnerability and new invariant

Previously a Student could create an authorized Speaking session, skip Whisper, send arbitrary typed `answer` to `/api/ai/evaluate`, and obtain a Speaking score. The transcript returned by `/api/ai/transcribe` was not bound to a practice session or persisted before evaluation. Writing client text through the backend did not prove its STT provenance.

Now an evaluatable Speaking response requires **an Active Student owner, a Speaking session, and a valid server-established transcript/receipt stored in that session**. The scorer loads the persisted prompt, CEFR and transcript. A browser cannot replace the transcript, prompt, rubric, score or reserved STT state. Admin's existing generic session-inspection override is not inherited by Speaking transcription/evaluation.

## Transcription contract and persistence

`POST /api/ai/transcribe` now requires multipart `audio`, `session_id` and `request_id`; `expected_receipt` is supplied for replacing a prior pending transcription. Both identifiers and supplied receipts must be UUIDs. The application had no other legitimate production caller for generic transcription, so the old unbound utility contract is removed.

Before STT, the endpoint checks authentication, Active profile, Student role, exact ownership, Speaking skill and pending score. Invalid/missing IDs, other owners/roles, wrong skills and completed sessions are rejected without a provider call. Existing MIME/size/service STT checks remain; S1 does not add decoding or acoustic assessment.

The service transcribes using the existing `whisper-1` path, then writes:

- `writing_text`: trimmed, nonempty server-produced transcript, at most 10,000 characters; no-speech placeholders are rejected.
- `answers._ulex_speaking_stt_v1`: server receipt UUID, caller operation UUID, monotonically increasing version, fixed provider identity, SHA-256 of received audio bytes and SHA-256 of the transcript.
- `score`: remains NULL. Transcription is not evaluation completion.

Audio bytes are transient; no permanent audio file, Storage object or public URL is created. The byte hash identifies retry payloads, not acoustic quality. Multipart handling can still temporarily spool to disk as noted in the audit; recorder/upload reliability remains S2.

Existing RLS/grants permit authenticated browser session reads but do not permit browser session writes. The receipt metadata is therefore protected by backend/service-role persistence, not by pretending the receipt is a secret. Own-session direct reads of this personal learning data remain governed by existing RLS. Service keys and hashes are not part of the new endpoint response.

The conditional PATCH matches session ID, Student owner, `skill='speaking'`, `score IS NULL` and the prior receipt through `answers->_ulex_speaking_stt_v1->>receipt`. First transcription requires that receipt to be NULL. The query contains only identifiers/receipt, never transcript text. Stored metadata is validated against the transcript hash and bounded version before it is used. Malformed state fails closed.

An isolated PostgreSQL fixture proves JSONB-path conditional updates permit the first transcription/replacement, reject stale writes/completions and reject changes after scoring. This fixture did not apply migrations or contact Supabase. Actual live PostgREST behavior is reserved for a later controlled test.

## Receipt, retranscription and recovery

The response contains success, session ID, transcript for display, receipt, version and completed status. It does not return raw audio, audio hashes, provider bodies or credentials. Version is bounded to 1–1,000 successful transcriptions; exhaustion fails safely.

Pending retranscription is allowed only through this authorized endpoint with the current receipt. A successful replacement produces a new receipt/version. A request that read an older state cannot overwrite a newer receipt: its conditional PATCH fails and readback returns a safe conflict. Concurrent requests against the same prior version do not both replace it; the successful database write wins.

Retrying the same `request_id` with the same bytes recovers the existing state without another STT call. Reusing it with different bytes is a conflict. A lost PATCH acknowledgement triggers readback: matching request ID/hash recovers the committed receipt; unconfirmed persistence returns 502, never a fabricated success. The frontend retains the operation ID for retrying the same in-memory recording. Older receipts cannot recover over a newer transcription.

`GET /api/ai/transcribe/session/{session_id}` provides minimal owner-only Speaking recovery, including pending or completed state. It does not perform STT/evaluation. Refreshing the current action can recover its existing session and transcript; no browser text needs to survive refresh for scoring. Navigating afresh without retaining an action/session identity can still create a new practice, as before.

After completion, no new transcription may replace the response. Historical sessions are not rewritten or retroactively certified. Existing completed History/review remains readable; legacy Speaking sessions without established STT metadata cannot obtain a new evaluation through the old arbitrary-text contract and should use a new practice.

## Evaluation and role policy

For Speaking, `POST /api/ai/evaluate` requires session ID and `transcription_receipt`. `answer` is no longer required. For compatibility, if an `answer` is supplied it must exactly match the trimmed saved transcript; a mismatch returns 409 before evaluation. Missing server state or a stale/foreign receipt also returns 409. A receipt from session A cannot establish state in session B, even for the same owner.

The backend supplies the loaded transcript to AI and uses it for durable completion recovery. It preserves the server STT namespace when adding `_ulex_review_v1`. Browser `answers`, forged review/STT metadata, recorded flags and recording durations cannot overwrite those fields. Speaking duration metadata is not accepted into the completion write; no acoustic timing is invented. A new Speaking session's duration can remain unavailable until a reliable policy is implemented in S2. Writing's answer and metadata behavior is unchanged.

Completion is conditional on the exact current receipt and pending score. If retranscription wins during evaluation in another worker, the stale evaluation cannot complete the newer response. If completion wins, retranscription cannot mutate the scored transcript. Identical completed session/receipt recovery returns saved feedback without another AI call; a different receipt or conflicting text returns 409. Lost completion acknowledgement retains existing matching-response recovery.

| Action | Role policy |
|---|---|
| Transcribe / recover Speaking transcript | Active Student owner only |
| Evaluate Speaking / recover completed Speaking submission | Active Student owner only |
| Completed detailed review | Existing Active Student-owner rule |
| Teacher/Admin overview reads | Existing RLS policy; no new transcription/evaluation override |
| Writing/Reading/Listening | Existing authorization behavior unchanged |

## Feedback claims and score consistency

Speaking continues to evaluate only transcript content and language. The existing model prompt explicitly excludes acoustic assessment. The generated-claim guard now also rejects voice/vocal quality/confidence/pitch/tone, word/syllable/sentence stress, stress placement/pattern and “sound confident” variants, in addition to pronunciation, accent, intonation, rate, fluency, pauses, timing, delivery, articulation, prosody and related terms. Known loopholes are covered across overall feedback, strengths/improvements and criterion feedback fields. Evidence quotations remain excluded from claim scanning as before.

Grammar, vocabulary, relevance, completeness, organization, coherence, word choice and sentence-structure feedback remain allowed. Ambiguous “fluency” is avoided rather than relabeled as acoustic evidence. This is a deterministic claim guard and prompting boundary, not a semantic/acoustic classifier capable of proving every possible paraphrase. Calibration and more contextual feedback validation remain S3.

New review basis: **“Server-generated speech transcript text only; no audio assessment.”** The existing UI presents the concise transcript-content/language limitation. No pronunciation/accent/intonation subsystem was added. Historical reviews retain their original metadata and are not backfilled.

Speaking overall score is now server-derived:

`overall = (content + grammar + vocabulary + organization + 2) // 4`

All four criteria are equally weighted; integer arithmetic implements nearest-integer, half-up rounding. For 80/70/60/90 the result is 75 even if the provider proposes 20 or 100. Criterion integers, 0–100 ranges, required/unique criteria and matching criterion-detail scores remain enforced. Provider envelope validity is still required, but its independent total cannot override the Speaking total. Writing total behavior and the shared productive evaluator are unchanged.

Invalid feedback/schema retains at most one corrective retry. Generation, STT and evaluation SDK retry settings/model choices are unchanged. No additional semantic provider call was introduced.

## In-flight lock, privacy and errors

A narrow per-session/event-loop lock serializes Speaking transcription/evaluation and reloads session state inside the evaluation lock. It has at most 256 active entries and eight holders/waiters per entry, and releases entries on success, error or cancellation. A duplicate evaluation waits, then recovers completion without another AI call in that process. Excess work receives a safe busy response.

The lock is **process-local**, not a distributed queue. Separate workers can still spend duplicate provider calls before receipt/score conditional writes select a winner. Database conditions protect response correctness across workers; offline tests do not prove simultaneous multi-worker contention or eliminate all duplicate cost. An unconfirmed STT save followed by manual retry can still incur another provider call if no durable acknowledgement/state is observable. No unbounded automatic retry was added.

Public controlled cases include missing authoritative transcript, stale receipt, browser text mismatch, wrong owner/skill/role, inactive profile, completed retranscription, conflicting operation audio, corrupt state, failed persistence and busy conditions. Safe-error allowlisting was extended for these messages. Unexpected/provider/database exception bodies remain hidden by global handlers. Ordinary logs do not contain transcripts, raw audio, provider request bodies, secrets or hashes.

## Frontend scope

The existing Speaking screen records and transcribes as before. Minimal changes add session/operation/current-receipt multipart fields, receipt state, pending recovery and receipt-only Submit. In-flight STT is guarded and asynchronous results are applied only to the current session/recording operation. Displayed/browser-edited text is not scoring authority. Record Again keeps the prior server receipt as the expected replacement version and generates a new operation ID for the new recording.

No UI redesign, microphone lifecycle repair, local replay or MIME/decode work was performed. A recovered transcript is available to Submit, but its raw recording is not recovered; existing recording-card duration/replay decoration limitations remain for S2. No new full-transcript Result design was added.

## Exact files

Production modified:

1. `backend/app/routes/transcribe.py` — owned/session-bound STT, pending state, receipt CAS and recovery GET.
2. `backend/app/routes/evaluate.py` — Speaking owner/receipt authority, process lock, metadata protection and receipt-bound completion/recovery.
3. `backend/app/services/learning_review.py` — known acoustic-claim loopholes and truthful new basis.
4. `backend/app/services/openai_service.py` — Speaking-only server total; all other existing functions unchanged by AST comparison.
5. `backend/app/core/safe_errors.py` — fixed safe S1 errors.
6. `frontend/src/lib/backend.ts` — session-bound STT/recovery response validation and evaluation receipt type.
7. `frontend/src/pages/student/Exercise.tsx` — minimal Speaking receipt/recovery/submission state.

Production added: `backend/app/services/speaking_state.py` — receipt validation, Student-owner checks, public-state projection and bounded local lock.

Tests added: `backend/tests/test_speaking_s1.py`, `backend/tests/speaking_test_support.py`, `frontend/tests/speaking-s1.test.tsx`.

Existing tests modified: `backend/tests/test_phase16_security.py`, `test_phase16f2_review.py`, `test_critical_reliability.py`, `test_remaining_reliability.py`; `frontend/tests/backend-client.test.tsx`, `remaining-reliability.test.tsx`. Legitimate Speaking fixtures now establish server STT state/receipt instead of relying on the old bypass; no test expectation was changed to match local `.env`.

Historical preservation adapters modified: `backend/tests/generation_test_support.py`, `test_listening_audio.py`, `test_listening_context.py`, `test_listening_l4.py`, `test_listening_semantics.py`, `test_listening_source.py`, `test_listening_tts_502.py`, `test_reading_passage_variety.py`. These reconstruct checkpoint bytes only for the explicit S1 shared-file allowlist; an exact AST adapter recognizes the new Speaking-only score wrapper. They account for authorized later-phase edits while retaining earlier semantic/functional expectations. New S1 checks compare actual current generation functions, Reading/Listening UI blocks, objective/Writing scoring blocks and all unaffected production files against the S1 baseline. Git source reads use raw blobs with explicit UTF-8/line-ending handling.

Documentation/evidence: this report, `speaking-s1-baseline.json`, task-scoped backend/frontend runner wrappers, `speaking-s1-cas-check.mjs`, CAS evidence and `speaking-s1-*` logs/scoped suite evidence. Earlier task evidence remains intact. Migrations, Reading selectors/verifiers/WHY, Listening L1–L4/TTS pipeline and frontend Result/History/Progress production files are unchanged.

## Final offline validation

| Check | Result |
|---|---|
| Focused S1 tests | **33 passed**, 0 failures |
| Full backend | **625 passed**, 0 failures |
| Full frontend | **329 passed**, 25 files, 0 failures |
| Isolated PostgreSQL receipt/score conditions + structural grant check | **8 passed**, 0 failures |
| TypeScript | PASS |
| Python compilation | PASS |
| Production frontend build | PASS |
| `git diff --check` | PASS |

The SQL fixture skips true simultaneous multi-worker transactions because PGlite is single-connection. No migration suite was applied. Backend runs use process-only frozen Listening defaults (`alloy`, speed 1.0), preserving local `.env`. Intermediate fixture/preservation/type failures were resolved; final suites are passing. The build retains the existing large-bundle warning. Focused tests cover receipt authority/races/recovery, forbidden claims and valid textual feedback, formula/boundaries/rounding/invalid criteria, bounded duplicate-call behavior and frozen skill blocks.

## Remaining S2/S3/S4 and later controlled test

S2: microphone cleanup/navigation/start races, actual MIME/browser codec selection, duration/size/decode gates, English STT suitability, real recording replay and device acceptance. S3: task/source semantic grounding, retained productive source evidence, contextual feedback guard quality and rubric calibration. S4: complete saved prompt/transcript review and clearer historical/error/duration presentation. S1 does not imply real STT accuracy, provider-response quality or acoustic capability has been accepted.

Do not execute a paid test as part of this implementation. After later authorization, use one Active Student's fresh authorized Speaking practice:

1. Create the practice once. A typed-answer evaluation before STT must fail without evaluation cost.
2. Record/transcribe once. Verify an owned pending transcript/receipt is returned and persists while score remains NULL; confirm owner recovery after refreshing the same action. Do not expose private text/tokens in logs.
3. If checking forged text, an invented mismatching `answer` with the real receipt must return conflict without AI evaluation. Normal Submit must send session/receipt, then produce one bounded transcript-based evaluation.
4. Verify the score is the half-up mean of the four criterion scores, no acoustic claims appear, and Result/History/Progress reflect one completed session. Repeating identical completion should recover without another evaluation; completed retranscription must be denied before STT.
5. Stop after the one controlled recording/evaluation attempt. No automatic paid retries. Record untested retranscription/device/multi-worker conditions separately; microphone issues belong to S2.

SPEAKING S1 COMPLETE — READY FOR S2
