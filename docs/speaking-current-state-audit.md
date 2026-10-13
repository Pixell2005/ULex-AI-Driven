# ULex Speaking current-state audit

## Executive summary and baseline

Audit completed on `backup/reading-phase16f-stable`, HEAD **`1c7688cc7cb8ad85a2ad9033858dd2c20bde8357`**, matching the requested checkpoint. Tracked working-tree changes were absent before inspection and remain absent after the audit. Numerous earlier untracked documentation/evidence files already existed; they were not treated as changes from this task.

Speaking has a real production path: authorized Teacher PDF → personalized AI prompt → actual browser microphone recording → Whisper transcription → AI transcript evaluation → durable score/feedback → Result/History/Progress. It is neither a fake recorder nor a wholly mocked skill. However, it is **not ready for full Speaking acceptance**: the scoring endpoint trusts browser-submitted transcript text without verifying that server transcription produced it for that session. Microphone lifecycle, format handling, replay, English suitability, feedback claim filtering and saved-review context also need focused work.

The implementation assesses text, not acoustic Speaking performance. No pronunciation, accent, intonation, acoustic fluency, rate, pauses, stress, articulation, prosody or voice-quality analysis exists. No acoustic criterion appears in the current scoring schema. The UI generally states the transcript-only boundary accurately, but the validator does not reject every unsupported acoustic claim and its “Whisper transcript” basis can label text that never passed through Whisper.

This was audit only. Production code, tests, Reading, Listening and migrations were not changed. No real provider request, live Supabase access/mutation, migration, deployment, commit or push was performed. Device/browser recording acceptance was not executed. Conclusions below distinguish code/fixture evidence from unverified real behavior.

## End-to-end implementation map

| Stage | Current implementation | Classification |
|---|---|---|
| Chapter/material | `ChooseChapter.tsx`, `ChooseMaterial.tsx`, `MaterialDetail.tsx`: Supabase rows, enrollment/class filtering and RLS; Student selects Speaking | Real |
| Start action | `GeneratePractice.tsx`: one action UUID; `Exercise.tsx` and `lib/practice-generation.ts`: deduplicated action generation | Real |
| Source/prompt | `/api/ai/exercise`, authorized private PDF extraction, selected source window, AI productive task, persistence RPC | Real, grounding partially validated |
| Recording | `Exercise.tsx`: `getUserMedia({audio:true})`, `MediaRecorder`, Blob in a ref | Real, lifecycle incomplete |
| Recording playback graphic | Play icon, fixed two-thirds progress bar, recorded wall-clock duration; no click handler/audio element for that recording | Decorative/simulated, playback missing |
| STT | `lib/backend.ts` multipart upload → `/api/ai/transcribe` → `whisper-1` | Real provider integration; audit transports mocked |
| Transcript | Returned to browser, displayed before submission, sent back as `answer` | Real text, browser-authoritative at scoring boundary |
| Evaluation | `/api/ai/evaluate` loads saved prompt/level; `_evaluate_productive(..., speaking=True)` | Real transcript-only AI evaluation |
| Persistence | Same session patched with score, feedback, rubric, `writing_text`, `answers`, reserved corrective review | Real; completed submission recovery exists |
| Result | `Result.tsx` fetches completed owner review; `ResultExperience.tsx`/`LearningReview.tsx` display saved feedback | Real, full prompt/transcript context missing |
| History/Progress | Completed session queries, per-skill averages, trends and overall averages | Real aggregates, not acoustic mastery |

Active Student pages in this path do not import `frontend/src/data/mock.ts`. Friendly labels, missing-title fallbacks and generic practice tips are presentation fallbacks, not invented scores. Comments in `Exercise.tsx:67` and `:343` saying Speaking evaluation is not implemented are stale: actual evaluation code exists. `speakingEvalPending` is an active error/retry flag despite its legacy name. The unused “transcribing” Submit phase does not perform STT automatically; transcription has its own button/state. The schema's `audio_url` field is unused by this flow. No `exercise_sets` table/service is used.

## Prompt authority, material and CEFR

`backend/app/routes/ai.py:160` derives Student CEFR from the Active profile, not the submitted browser level. The backend authorizes the material/class before private download/extraction. The selected chapter supplies navigation/material membership; its chapter description is not separately supplied to AI.

Speaking uses `services/source_windows.py`, not the frozen Reading/Listening selectors: up to 12,000-character overlapping windows with 600-character overlap, selected deterministically for owner/material/skill/action. Source-window metadata is recorded safely. Recent context is scoped to the same owner, material and skill: eight recent sessions, up to 40 prior prompts, eight completed scores. Average scores choose supported/standard/stretch difficulty inside the existing CEFR; generation does not promote the Student's level.

`openai_service.py:150` asks the configured generation model for one English Speaking task, instruction and supporting source quote. `exercise_design.py` checks nonempty bounded text and normalized quote membership in the selected source. **It does not prove that the task itself follows from that quote**, enforce prompt English/CEFR semantically, or preserve that source quote in the saved productive record. An unrelated task accompanied by a genuine source quote could satisfy the structural contract. Unlike Reading/Listening, there is no Speaking semantic verifier or authoritative persisted source excerpt.

Prompt authority at scoring is stronger: `evaluate.py:165–190` loads `exercise_questions.question_text` from the saved session. Browser prompt/skill/level fields do not select scoring context. Browser clients cannot write that table. A Student cannot replace the saved prompt merely by changing the frontend display or adding request fields. Evaluation receives the saved prompt and transcript, **not the Teacher PDF/source quote**, so source-factual correctness beyond the prompt is not independently checked.

## Microphone/audio lifecycle and UI

`Exercise.tsx:177–220` requests permission and creates a real recorder. Start clears prior recording/transcript refs. `ondataavailable` collects nonempty chunks; Stop changes the UI and `onstop` stops tracks and constructs the Blob. The timer increments every second while recording; it is wall-clock UI state, not measured acoustic duration or speaking rate.

Implemented: visible pulsing red microphone, elapsed timer, explicit Stop, recorded-duration label, transcription spinner, transcript display, Record Again, Submit/ref double-click protection and evaluation retry. Record Again clears the Blob/transcript and is disabled during STT/evaluation.

Missing or unsafe:

1. No unmount/navigation cleanup stops the recorder/tracks. The cleanup effect at `Exercise.tsx:155` is for Listening Blob URLs only. Leaving during recording can keep the microphone active. There is no cancellation guard if permission resolves after navigation.
2. Start has no in-flight permission/recorder lock. Rapid starts while awaiting permission can create more than one stream; shared chunk refs and overwritten recorder refs can mix state. Stop does not check recorder state. `MediaRecorder.onerror` is not handled.
3. If permission succeeds but MIME probing/recorder construction fails, catch displays a microphone-denied message and does not stop the acquired stream. Unsupported browser and constructor failures are therefore mislabeled.
4. There is no minimum/maximum duration, auto-stop, local byte cap or zero-Blob gate. `hasRecording=true` is set even for an empty final Blob. Timer alone is not audio validation.
5. Preferred format is WebM/Opus, then WebM, then browser default. In that last case the Blob is nevertheless labeled `audio/webm`, rather than using `mr.mimeType`. `handleTranscribe` chooses `.webm` or otherwise `.ogg`; an actual MP4/M4A default can therefore be mislabeled. Safari/mobile format reliability is unproven.
6. No recording replay exists. The apparent playback control at `Exercise.tsx:649–657` is a static graphic with fixed progress. There is no recording object URL to clean up, because no recording playback URL is created.
7. “Recording saved” means an in-memory Blob, not a durable upload. Reload/navigation loses it. Failed evaluation hides the specific safe error: the caught `msg` at `:291–297` is discarded in favor of a generic message.

The Speaking layout uses a single `max-w-2xl` column and English labels consistent with the current style. That is compatible with narrow screens structurally, but real desktop/mobile microphone behavior was **SKIPPED**. There are no live-region announcements for recording/errors/timer, no explicit microphone capability preflight and no accessible functional replay control. Functional lifecycle/replay issues take priority over optional visual polish. No redesign is recommended.

## STT, audio security and privacy

`backend/app/routes/transcribe.py:45` accepts multipart field `audio`, requiring verified JWT and an Active recognized role via `require_active_user`. It does **not** require a Speaking session/material or Student role; Active Teacher/Admin can also use it. It accepts arbitrary uploaded audio, not just the page's recorder output, and cannot associate it with another person's recording or an owned practice. Session ownership is enforced later for scoring, not for transcription.

`openai_service.py:575–643` implements Whisper, not a stub:

| Property | Actual code |
|---|---|
| Model | `whisper-1` |
| Formats | MIME allowlist: FLAC, M4A, MP3/MP4/MPEG/MPGA, OGG/Opus, WAV, WebM and video MP4/WebM |
| Validation | Nonempty bytes, maximum 25 × 1024 × 1024 bytes, MIME normalized before allowlist lookup |
| Media integrity | No magic-byte/container/decode/duration validation; MIME and filename are client declarations |
| English | No explicit `language="en"`, transcript-language or English suitability gate |
| Timeout/retries | SDK timeout 60 seconds, `max_retries=0`, one logical STT request |
| Output | Plain text or `.text`, trim; empty/non-string/“No speech detected” rejected |
| Persistence | No session update/receipt/transcript storage in this endpoint |

The route reads the complete upload before checking size. Its `_MAX_UPLOAD_BYTES` constant is **not an HTTP/FastAPI body-size limiter**, despite the comment. Over 25 MB + 512 bytes returns 413 after reading; the small interval above 25 MB is rejected by the service as 400. Missing multipart audio normally fails FastAPI validation with 422; missing filename has an explicit 400 path. Duration is unbounded. An arbitrary nonempty fake media payload with an allowed declared MIME can reach the provider.

The code does not intentionally retain raw audio or use Supabase Storage/public audio URLs. However, “entirely in memory” is too strong: installed Starlette multipart handling uses `SpooledTemporaryFile`, with a **1 MB** spool threshold, and can temporarily spill larger uploads to local disk before the handler reads/closes them. Application bytes remain transient; no permanent application audio record or recording hash exists. Audio goes to the STT provider; prompt/transcript go to the evaluation provider. Saved transcripts are personal data readable according to session RLS, including authorized Teacher/Admin policies. Normal diagnostics do not log raw audio/transcript or credentials. Explicit local deep diagnostics are a separate sensitive opt-in generation facility; they are not needed for Speaking acceptance.

## Transcript authority and scoring

**Critical S-01:** `transcribe.py:104–119` returns text to the browser only. `Exercise.tsx:99–101` saves it in React state and `:281–287` sends that string as `answer`. `evaluate.py:174` accepts any nonempty `body.answer`, rejects only empty/no-speech placeholders and passes it to AI. There is no server transcription receipt, audio hash or stored STT transcript comparison. An authenticated Student can score arbitrary typed text for their own session without recording or calling STT. The transcript is written server-side **from client text**, which does not make its provenance server-authoritative.

`answers.recorded`, recording duration and `answers.transcript` are also client metadata. Except for the reserved review key, they are persisted without checking them against `answer`. The final `writing_text` can disagree with `answers.transcript`. The generated review basis says “Whisper transcript text only” even when no Whisper call occurred. Ownership prevents a Student scoring another Student's session, but does not close this own-session bypass.

Scores are provider-generated integers 0–100. The exact rubric is content, grammar, vocabulary and organization. All four require integer scores matching their corresponding corrective-review entries. Text/list lengths, quote membership, corrected content words, numbers/negation and explanation edits are checked locally. Invalid/malformed output receives at most one corrective retry, then controlled 422. SDK retries are disabled.

There are **no defined criterion weights or enforced total-score formula**. An invented fixture with overall score 0 and every criterion 70 passes the pure validator. The backend protects against a client directly choosing the stored score, but a forged high-quality transcript can influence the AI score. Quotes/corrections are mechanically grounded in the submitted text, not verified acoustic evidence or a separate semantic assessment. CEFR affects model expectations; formal CEFR calibration or inter-rater reliability is not established.

Completion writes use `id`, owner and `score IS NULL`. An identical completed text submission returns its saved result without another AI call; different text returns 409. Lost database acknowledgements attempt readback recovery. This protects final durable completion, including zero scores. Two concurrent evaluations that both read NULL can still spend duplicate provider calls before one conditional PATCH wins; there is no productive-evaluation in-flight server lock. STT has no durable idempotency.

## Capability and feedback claim boundary

| Criterion/capability | Classification |
|---|---|
| Grammar, vocabulary | Supported by transcript text; AI quality still needs acceptance |
| Content relevance/completeness | Supported by prompt + transcript, included under content |
| Organization/coherence | Supported by transcript sequence; not acoustic fluency |
| Semantic/source accuracy | Partial: prompt/text available, original source absent at scoring |
| Pronunciation, accent, intonation, acoustic fluency/rate/pauses | Not implemented; no acoustic inputs/features |
| Voice quality, articulation, stress, prosody, audible confidence | Not implemented; cannot infer from text |

`openai_service.py:513–516` explicitly prohibits pronunciation, accent, intonation, speech rate, fluency, timing, delivery and audio-quality judgments. `learning_review.py:159–166` scans generated feedback fields for unsupported terminology. Existing tests cover pronunciation/accent/intonation/rate/fluency/articulation-related exclusions. Result says “Transcript content and language only”; corrective review renders the same limitation.

**S-02, incomplete claim guard:** pure offline probes using existing invented fixtures reject pronunciation and articulation but accept “voice quality,” “word stress” and “You sound confident” claims. These are validator loopholes, **not evidence that a real provider emitted those claims**. No acoustic rubric is currently scored, but allowing such feedback would be a thesis/product accuracy defect. Avoid describing the current text rubric as an acoustic Speaking assessment. Old saved feedback is validated for review shape, not rechecked against every new claim restriction.

Real feedback includes strengths, improvements, four criterion reviews, exact student fragments, corrections, why explanations, practice tips and an improved answer example. Positive criteria may have no manufactured issue. Corrected versions use restrictive content-word equality; this can reject valid paraphrases and cause a corrective retry. No semantic verifier proves all feedback assertions. UI fallback summaries/tips are derived presentation text, not new provider evaluations.

## Saved results, History, Progress and database

Generation transactionally persists `practice_sessions` and one productive `exercise_questions` prompt through service-role-only RPCs. Action recovery/ownership protects retries from orphan or duplicate durable sessions. The saved session has level, material, score, feedback, strengths, improvements, criterion breakdown, JSON answers/review, `writing_text` and duration. `audio_url` exists but is not used. Speaking has no answer key; objective answer-key protection remains unchanged for the other skills.

Evaluation stores the submitted Speaking text in `writing_text`, client metadata in `answers` and the server-generated corrective review under `_ulex_review_v1`. The duration stored in `duration_seconds` is time on the exercise, not decoded recording duration. The client-reported recording timer cannot substantiate rate/pauses.

`Result.tsx` fetches the completed owner review and ignores unverified navigation-state scores. A failed fetch yields a safe empty state; zero is valid. `History.tsx` lists completed sessions only. `Progress.tsx`/Dashboard average completed scores, grouped by skill/week; pending sessions do not become zero-score completions. These are practice-score trends, not proof of CEFR mastery or acoustic improvement.

**S-03, saved context gap:** Speaking Result/PracticeDetail do not display the full original prompt or transcript. Productive review contains criterion feedback and basis, without a full `transcript` field; the transcript toggle in `LearningReview.tsx` serves objective Listening review. `PracticeDetail.tsx` does not select `writing_text` or fetch `question_text`. Learners see fragments/corrections but cannot reconstruct the complete Speaking response/context from these screens. Result/History retrieval itself incurs no AI/STT cost. There is no saved audio replay or incomplete-session recording recovery.

Current schema is adequate for text scoring/results. A minimal authority fix could reuse server-written `writing_text` and protected namespaced JSON metadata before completion, with explicit immutable STT state and no client overwrite. A migration is **not automatically required**. If durable multiple recording attempts, audio-hash receipts, concurrency/idempotency and distinct transcription lifecycle are needed, a dedicated server-only receipt/state structure may justify one. Decide S1's invariant first; do not add permanent audio storage or an acoustic subsystem just to fix text authority.

## Security and errors

JWT verification uses Supabase Auth; `authenticatedFetch` reads the current Supabase session/token at request time. Student routes use `RequireRole`. Material authorization and Active-profile checks precede extraction/generation. Evaluation uses Active-profile/owner enforcement, with an existing privileged Admin exception in `require_session_owner`; it is not a strictly Student-only backend gate. Completed detailed review is Student-owner-only. Structural RLS grants authenticated clients SELECT on sessions, with own/authorized Teacher/Admin policies; session scoring and question writes remain backend/service-role responsibilities. No live policy/catalog verification was performed in this audit.

| Error path | Current behavior / gap |
|---|---|
| Microphone denied/unsupported/constructor failure | Caught, but all labeled access denied; no acquired-stream cleanup in catch |
| Recording runtime failure/navigation | No `onerror`/unmount stop or navigation cancellation |
| Empty audio | Service rejects; UI may mark zero-byte recording saved |
| Too short/too long | No duration check; byte cap only, enforced after complete read |
| Invalid/spoofed MIME | Declared unsupported type rejected; no byte-level codec validation |
| STT timeout/429/provider failure | Controlled RuntimeError → safe 502; no SDK retry |
| Empty/malformed STT text | Rejected, no successful empty transcript; no language check |
| Evaluation malformed JSON/feedback | One corrective retry, then controlled 422 |
| Database failure/lost acknowledgement | Safe error or matching-completion readback; no fabricated score |
| Duplicate Submit | Frontend synchronous ref guard; saved completion recovery; concurrent provider spending remains possible |
| Expired/invalid JWT | 401; frontend safe error mapping |
| Missing/wrong-owner/inactive session | 404/403 before evaluation work; no automatic fake result |

Some route/helper exception strings include upstream error text internally (`transcribe.py:89`, session/profile fetch helpers), but global `safe_errors.py` allowlisting and `main.py` controlled-failure handling replace unapproved public messages with safe fixed text and log types/status rather than payloads. Those protections must be preserved. No provider key or private payload was printed during this audit. There is no session-bound quota/rate-limit logic in the transcription route.

## Provider calls and cost

One ordinary successful attempt uses one generation call, one STT call, one evaluation call: **three**. Speaking generation permits up to three logical calls for invalid output/history preferences, with 45-second SDK timeout; evaluation up to two for corrective schema validation, 60-second timeout; STT one, 60-second timeout. Thus the bounded maximum is **six logical provider calls for one generation + one transcription + one evaluation sequence**. SDK retries are disabled. Frontend AI request deadline is 240 seconds per request.

Manual STT/evaluation retries, repeated recordings and concurrent requests can increase cumulative calls without a global attempt cap. STT uses React state disabling rather than a synchronous dedup/ref lock. Evaluation Submit has a ref lock, but another tab/request can race. Generation action recovery prevents repersistence but does not promise zero duplicate generation work during an initial concurrent race. Result, History, Progress and saved-review GETs do not call providers. There is no Speaking recording replay cost because replay is not implemented; a later local Blob replay should remain free.

## Existing offline tests and results

Backend coverage inspected and executed: `test_phase16_security.py` (JWT, inactive STT and cross-owner/material authorization); `test_phase16f1_generation.py` (productive tasks, persistence/personalization); `test_phase16f2_review.py` (Speaking claim rejection, valid corrections, CEFR, malformed retry, persisted productive review); `test_reliability_audit.py` (bad STT/provider responses and shared flows); `test_remaining_reliability.py` (placeholder transcript, provider timeout/429/500, safe public errors); `test_critical_reliability.py` (productive completed-submit immutability/recovery), plus the full shared suite.

Frontend coverage includes `backend-client.test.tsx`, `remaining-reliability.test.tsx`, `phase16f2-review.test.tsx`, `dynamic-result.test.tsx`, `phase16e2c-practice.test.tsx` and shared auth/generation/missing-level tests. No existing test directly exercises `getUserMedia`/MediaRecorder Speaking lifecycle, recording MIME fallback or real recording replay. Transport fixtures are not proof of real STT accuracy.

| Run | Exact result |
|---|---|
| Initial full backend with local `.env` | 592 run: **590 pass, 2 fail**, 0 skipped |
| Voice-only isolation (intermediate) | 592 run: **591 pass, 1 fail**, 0 skipped |
| Full backend with process-only test defaults | **592 pass, 0 fail, 0 skipped** |
| Full frontend | **324 pass, 0 fail**, 24 files |
| Pure audit validator probes | Six invented cases; four accepted, two rejected as documented above |

The initial failures were two frozen Listening tests expecting narrator `alloy`, while local configuration uses `nova`. Pinning only voice revealed one test also expects speed 1.0 rather than local 0.95. The final process sets `LISTENING_NARRATOR_VOICE=alloy` and `LISTENING_TTS_SPEED=1.0`, without editing `.env`, tests or production. These are environment-dependent test assertions, not diagnosed Speaking production failures. Initial and intermediate evidence is preserved; do not describe the unmodified local-environment run as fully passing.

Logs: `docs/speaking-audit-backend-run.txt`, `speaking-audit-backend-isolated-run.txt`, `speaking-audit-backend-defaults-run.txt`, `speaking-audit-frontend-run.txt`, and `speaking-audit-probe-evidence.json`. Audit-only wrappers scope generated evidence/diagnostics to this task. No SQL migrations/check harness, build or real device/provider test was run for this audit. Production/test tracked diff is empty.

## Thesis alignment

| Expected feature | Status |
|---|---|
| Student selects authorized material and Speaking | IMPLEMENTED |
| Teacher-material/CEFR personalized English prompt | PARTIALLY IMPLEMENTED: source quote and instructions, incomplete semantic/language proof |
| Record and transcribe spoken English | PARTIALLY IMPLEMENTED: real APIs, missing lifecycle/media/language reliability |
| Server-authoritative audio → transcript → score | NOT IMPLEMENTED: browser transcript bypass |
| AI relevance/grammar/vocabulary/coherence feedback | IMPLEMENTED, with validation/calibration limitations |
| Durable score/history/progress | IMPLEMENTED |
| Complete prompt/transcript review and audio replay | PARTIALLY IMPLEMENTED / replay NOT IMPLEMENTED |
| Pronunciation/acoustic Speaking assessment | NOT IMPLEMENTED; describing text scoring that way would be TOO STRONG |
| “Whisper transcript” provenance for every evaluated response | IMPLEMENTED BUT CLAIM IS TOO STRONG under current bypass |

This comparison uses the product expectations supplied in this request, not an independently inspected full thesis proposal. Appropriate thesis wording is “microphone recording and speech-to-text, followed by AI-supported evaluation of transcript content and language.” Do not call it pronunciation assessment or acoustically measured fluency.

## Prioritized implementation plan

1. **S1 — transcript/session authority and claim correctness.** Bind STT to an Active authorized owned Speaking session; persist an immutable server transcript/receipt and evaluate that server value. Reject arbitrary browser text replacement and conflicting recordings/metadata; preserve retry recovery and explicit role behavior. Complete unsupported-claim safeguards and state the actual scoring basis honestly. Define a consistent overall-score rubric. First decide whether existing fields suffice or a bounded receipt migration is justified.
2. **S2 — recorder/STT reliability.** Permission/start lock, capability and actual MIME detection, reliable Stop/onerror, stream cleanup on failure/unmount/navigation, bounded recording bytes/duration, empty/minimum checks, functional local replay and STT dedup. Validate media on the server before paid STT and define an English-transcription/suitability policy. Keep the existing UI style.
3. **S3 — prompt/evaluation quality.** Verify the productive task's relationship to its source quote and CEFR; retain bounded source provenance. Use trusted prompt/transcript context for feedback, require source-factual claims only when evidence is available, and test calibration/claim rejection without building an acoustic assessment feature.
4. **S4 — complete saved review.** Owner-authorized original prompt/full transcript, consistent recording/practice duration labels, precise safe retry errors and historical fallback behavior. Preserve server scores and existing History/Progress; no redesign or unnecessary permanent audio retention.
5. **S5 — one controlled real acceptance after offline gates.** With explicit later authorization, one owned Student recording → real STT → bounded evaluation → saved review/history/progress, plus browser/mobile lifecycle checks. Report transcript accuracy, content feedback and failures separately; no automatic paid retry and no unsupported acoustic claims.

Likely files: `frontend/src/pages/student/Exercise.tsx`, `frontend/src/lib/backend.ts`, `frontend/src/pages/student/Result.tsx`, `frontend/src/pages/student/PracticeDetail.tsx`, `frontend/src/components/LearningReview.tsx`, `frontend/src/components/ResultExperience.tsx`, `frontend/src/lib/review.ts`; `backend/app/routes/transcribe.py`, `backend/app/routes/evaluate.py`, productive portions of `backend/app/routes/ai.py`, `backend/app/services/openai_service.py`, `backend/app/services/exercise_design.py`, `backend/app/services/learning_review.py`, `backend/app/services/grounding.py`, and ownership helpers only if explicit role rules require it. Add focused Speaking tests later. Freeze Reading/Listening branches and migrations 001–009. Any migration should be a separately justified new file, never an audit change.

Ready means the audit provides enough evidence to begin those narrow phases; it does not mean Speaking is accepted for production/thesis completion. No fix was implemented in this task.

SPEAKING READY FOR IMPLEMENTATION
