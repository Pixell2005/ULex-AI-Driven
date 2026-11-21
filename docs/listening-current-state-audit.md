# ULex Listening current-state audit

Date: 2026-10-11. Branch confirmed: `backup/reading-phase16f-stable`. HEAD: `25aef79ae78e112511239804145a660c2fa4dbc9`.

Tracked working tree was clean at inspection and remains unchanged. Untracked historical documentation/evidence was already present. This task adds this report and ignored offline test logs only. No production code, Reading code, migrations or live database were changed. No paid provider, deployment, commit or push was performed.

## Assessment

Listening is an implemented vertical slice, not a mock-only placeholder. Material selection, five-question generation, private server-side script storage, authenticated session TTS, MP3 playback, objective scoring, saved Result, History and Progress are connected.

It is ready for a focused Listening implementation/hardening phase. It is not yet demonstrated as final real-provider acceptance: semantic quality remains on the older heuristic pipeline; English-only content is not enforced; audio recovery/accessibility/lifecycle need work; and detailed feedback is limited compared with Reading. These are identified implementation tasks, not a reason to rebuild the existing flow.

## 1. Student flow: material to Result

1. `/student/practice` lists chapters; chapter selection leads to materials filtered to the Student's enrolled class IDs.
2. MaterialDetail checks chapter/material identity and class enrollment. The Student selects Listening and continues to the generation confirmation page.
3. Start Practice creates an opaque `practiceActionId` and navigates to Exercise with the selected skill/material context.
4. Exercise uses the Student profile level and `generateForAction` to POST `/api/ai/exercise`. Same-action generation promises are shared across StrictMode/remounts, and failed promises can be retried.
5. Backend authorizes the material, reads the verified profile CEFR, checks durable action recovery, privately extracts the Teacher PDF, loads Student/material/skill history, generates questions and atomically stores the session and questions.
6. The safe response supplies the session ID and questions/options; Listening `script` is null. Exercise POSTs `/api/ai/tts/session/{session_id}`, creates a Blob URL and renders its custom audio player.
7. The Student answers all five questions using Previous/Next navigation. Submit is disabled when an answer is missing or audio generation is unavailable.
8. `/api/ai/evaluate` scores the stored keys and completes that same session. Result reloads the owned saved review through the backend rather than trusting navigation-state scores.

Sources: [MaterialDetail](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/MaterialDetail.tsx:145>), [GeneratePractice](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/GeneratePractice.tsx:13>), [Exercise](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/Exercise.tsx:110>), [generation route](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/ai.py:153>), [Result](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/Result.tsx:17>).

## 2. Audio and TTS

Production TTS is implemented. `generate_tts` calls `client.audio.speech.create`, with configurable model/voice (code defaults `tts-1`/`alloy`), MP3 output, a 3,000-character input cap, disabled SDK retries and a 60-second client timeout. It reads the response bytes and rejects empty, malformed or inappropriate media. The frontend independently checks MP3 MIME/header structure before playback.

The Student flow uses the session endpoint. Backend loads the private script from question index 0's `reading_passage` field and the saved `cefr_level_at_session`; it does not accept a browser script for this flow. Bytes are returned directly as `audio/mpeg`, held in memory and a browser Blob URL. There is no saved audio object, durable audio locator or backend TTS cache. A second endpoint, `/api/ai/tts`, accepts arbitrary text from an Active authenticated user; its frontend wrapper exists but has no current application caller.

The implementation is real; mocked MP3 and provider responses occur in tests. No real audio was generated or listened to during this audit, and environment credentials/model availability were not checked. There is one configured voice per request, no multi-speaker rendering, no CEFR-specific speed parameter and no pronunciation assessment. Those latter capabilities are not required to establish the existing thesis flow.

Sources: [TTS routes](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/tts.py:27>), [TTS service](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/openai_service.py:645>), [frontend audio API](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/backend.ts:281>).

## 3. Teacher material and script grounding

The source is the selected, authorized Teacher-uploaded PDF, downloaded through backend/service-role private Storage access. Neither anonymous public PDF GET nor a mock script is necessary. The generic source-window selector chooses a bounded PDF region using owner/material/skill/action identity.

The Listening prompt requests `passage_source_ids`: 1–8 source units. `resolve_passage` resolves them from the server catalogue, preserves source order, joins their exact text with newlines and limits the script to 3,000 characters. Questions cite resolved source/displayed evidence. This grounds the normal ID-based path in Teacher content.

Important limits: selected units need not be adjacent, so exact sentences can still form an incoherent listening script. Listening does not use Reading's suitability, speaker-boundary/artifact cleanup or passage-history selector. A legacy provider-returned script path remains accepted when source IDs are absent; evidence/answer guards apply, but the entire script is not thereby proven to be an exact, coherent Teacher excerpt. There is no separate English-language gate before TTS, so non-English PDF content may be spoken. Teacher audio uploads are not implemented or necessary for the current PDF-to-TTS design.

Sources: [source windows](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/source_windows.py:44>), [source-unit resolution](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/evidence_units.py:41>), [Listening generation prompt](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/openai_service.py:147>).

## 4. Question generation and CEFR

Listening runs the generic generation pipeline, with up to three logical generation requests, SDK retries disabled, candidate-local mechanical rejection, retention/top-up of missing types, final five-question validation and bounded history preferences. Recent context is scoped to this Student, material and skill: up to eight prior sessions, forty prior question texts and eight completed scores. An already hard-valid set can be returned as a history fallback rather than failing solely for repetition.

The saved Student profile CEFR overrides the browser's requested level. Missing Student CEFR returns 409 before provider work. A1/A2 use Detail/Main Idea/Vocabulary/Sequence/Purpose; B1 uses Detail/Main Idea/Vocabulary/Cause–Effect/Inference; B2 uses Detail/Main Idea/Vocabulary/Purpose/Inference; C1/C2 use Interpretation/Main Idea/Vocabulary/Purpose/Implication. Score history chooses supported (<50 average), standard or stretch (>=80), within the same CEFR.

CEFR is actively used for prompt constraints, question blueprint and difficulty. It is not a measured guarantee that source language/audio difficulty matches the level. Exact PDF excerpts are selected rather than reliably simplified. TTS accepts the saved CEFR but does not map it to speed/voice settings.

Listening does **not** call Reading's semantic verifier. Its answer grounding remains the older local heuristic/lexical path; claimed question types are checked as blueprint labels, not independently verified against question meaning. This can reject valid paraphrases or fail to catch subtler type/support/ambiguity defects. English-designer prompting exists, but explicit end-to-end English-only validation does not.

Sources: [generic generation](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/openai_service.py:309>), [CEFR/history/guards](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/exercise_design.py:13>), [legacy grounding](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/grounding.py:1>).

## 5. Scoring and answer-key protection

Objective evaluation is deterministic and requires no paid evaluation call. The backend loads stored questions in index order, verifies a complete canonical answer map, rejects duplicate JSON keys, extra/missing indexes, booleans/non-integers and out-of-range choices, then computes `round(correct_count / total * 100)`. New sessions have five questions; 4/5 scores 80 and 0/5 scores zero. Legacy one-question compatibility is explicitly bounded.

Keys remain in private `exercise_questions`; frontend generation receives questions/options without `correct_index`. The Listening script is also withheld until completed owner review. SQL RLS provides no browser policies for exercise questions, and persistence/recovery RPC execution is service-role-only. Completed review legitimately reveals answer text and transcript after submission; that is distinct from exposing a key before submission.

Source review found no pre-submission answer-key response path in the Student Listening flow. This audit verified repository policy definitions, not the current live project's policy catalogue.

Sources: [evaluation](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/evaluate.py:199>), [exercise-question RLS](</D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/002_rls_security.sql:374>), [safe persistence projection](</D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/008_reading_semantic_review.sql:103>).

## 6. Persistence, History and Progress

Generation uses the existing transactional session/questions/action RPC. Listening's private script is stored in `exercise_questions.reading_passage`; the field name is shared storage, not a Reading-only runtime dependency. Stable action recovery avoids creating another session when persistence acknowledgement is ambiguous. Audio synthesis happens afterwards, so a TTS failure can leave an already-created, uncompleted session.

Completion writes validated answers, duration, score and feedback to the same owner-scoped session. Same-submission completion recovery is allowed; a different completed submission is rejected. Result uses saved backend review. History lists completed owned sessions, including zero scores. PracticeDetail reloads saved score and review; Progress/Dashboard aggregate completed skill scores and trends, with Listening included.

Missing pieces: no durable audio cache, no saved playback position or answer draft, and no visible History resume path for an uncompleted audio-failure session. Generation is action-idempotent; TTS itself is not. A remount can synthesize the same session again. Skill/context relies on router state; opening the bare Exercise URL without that state defaults to Reading rather than recovering Listening from a session identifier.

Sources: [RPC boundary](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/generation_persistence.py:7>), [action cache](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/practice-generation.ts:5>), [History](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/History.tsx:59>), [PracticeDetail](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/PracticeDetail.tsx:109>), [Progress](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/Progress.tsx:123>).

## 7. Result feedback

Result is a real dynamic shared experience: score/performance band, counts, outcomes, strengths/practice priorities, per-question selected/correct answers, limited evidence context and a completed-only Show Transcript control. History can reload this data. Backend feedback describes the number correct and comprehension score; exact-answer sentence lookup can attach a transcript excerpt.

Listening does not persist Reading-style validated rich WHY metadata or authoritative question type. Result therefore uses its limited-review branch and a wording-based focus heuristic. It cannot provide verified, distractor-specific semantic WHY, and type-derived presentation is not authoritative Listening analytics. A missing exact answer sentence is correctly treated as limited evidence rather than proof of semantic support. Result/History have no audio player or seek-to-evidence link despite tips advising replay.

Migration 008's metadata constraint permits rich metadata only for `skill='reading'`. Extending that storage to Listening would require an explicitly designed, authorized schema/policy change; it must not be achieved by silently weakening Reading validation. Rich semantic WHY is a possible subsequent improvement, not proof that the existing basic Result/history thesis flow is missing.

Sources: [objective review](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/learning_review.py:62>), [Result focus](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/resultExperience.ts:15>), [review/transcript UI](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/components/LearningReview.tsx:24>), [metadata constraint](</D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/008_reading_semantic_review.sql:59>).

## 8. Authorization and security

Student routes use the existing role guard. Backend requests acquire a current Supabase access token; Auth validation uses Supabase Auth's user endpoint. Material generation checks Active profile, role and class access before private PDF extraction/provider work. The materials bucket's browser read/write denial model is defined in migration 004. The material preview button actually obtains a backend signed URL; its old public-URL comment is stale.

Session TTS requires an Active recognized account and `require_session_owner`: Students/Teachers must own the session, while Admin has an explicit administrative override. Wrong owner is rejected before script read/TTS. Scoring has session authorization. Detailed review requires an Active Student owner and a completed score; Teacher/Admin browser clients cannot use the detailed Student review endpoint.

Follow-up boundaries: no per-user TTS rate/concurrency quota or audio idempotency was found. Generic `/tts` allows Active accounts to synthesize supplied text unrelated to a material. Session playback checks session ownership rather than rechecking current material enrollment, so a previously authorized retained session has a different revocation lifecycle from new material generation. These warrant deliberate policy/cost decisions; they are not evidence of a cross-class key leak. Live RLS/Storage denial and revoked-enrollment playback were not exercised here.

Sources: [routes](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/routes.tsx:57>), [session/Active authorization](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/core/authorization.py:159>), [Auth validation](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/core/auth.py:86>), [material Storage guards](</D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/004_phase16e2a_storage_and_rls.sql:4>), [completed review gate](</D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/evaluate.py:309>).

## 9. Mobile/desktop and audio reliability

The existing responsive shell and centered `max-w-2xl` Listening cards work structurally on desktop and mobile: flex-based player, full-width answer buttons, Previous/Next/Submit navigation and the existing Listening color scheme. The same real HTML audio element drives play/pause/time/duration; replay is available after playback finishes. No simulated timer is the actual audio source. No redesign is needed.

Confirmed source-level gaps:

- Audio-generation error has no dedicated retry action. Initial generation awaits TTS before clearing `aiLoading`, so the dedicated TTS loading card is normally hidden behind the overall loading screen.
- The audio element has no `onError`; `play()` failures are swallowed. A valid-looking Blob that the browser cannot decode can leave the page appearing audio-ready, including an enabled Submit button.
- The icon-only play button has no accessible label. There are no seek, restart or playback-speed controls; these are usability options, not all mandatory thesis features.
- Unmount cleanup captures the initial null `audioUrl` in an empty-dependency effect, so it does not reliably revoke a later-created URL. State resets for a replacement audio source are incomplete.
- Answers and playback progress are component-local; no listening-consumption requirement is enforced. That last behavior is a learning-policy choice, not an answer-key vulnerability.

Mobile Safari/Android decoding, user-gesture restrictions, screen-reader behavior and narrow-screen visual fit remain **NOT VERIFIED**: no live exercise was opened, generated or played during this audit. Offline component tests do not constitute real-device audio acceptance.

Source: [Listening player/lifecycle](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/Exercise.tsx:163>), [playback](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/Exercise.tsx:473>), [responsive shell](</D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/components/layout/AppShell.tsx:139>).

## 10. Thesis-scope comparison

| Thesis requirement | Current state |
| --- | --- |
| Student chooses material and Listening | IMPLEMENTED; navigation-state recovery needs hardening. |
| Authorized Teacher-material-derived content | IMPLEMENTED private PDF/normal source-ID path; script coherence, legacy path and language need stronger guarantees. |
| Student listens to audio | IMPLEMENTED real TTS and player; real-provider/device acceptance not run. |
| Personalized Student CEFR exercises | IMPLEMENTED profile authority, blueprint and score-history difficulty; actual suitability/type semantics not independently verified. |
| Objective backend scoring | IMPLEMENTED and offline tested. |
| Result, History and Progress | IMPLEMENTED and offline tested; basic/limited Listening review, no historical audio player. |
| No pre-submission answer keys | IMPLEMENTED safe projection/RLS architecture and offline route tests; live policy state not re-audited. |
| English only | UI/prompt intention present; no strict content/audio guarantee. INCOMPLETE. |
| Existing UI style | Already consistent; retain it and fix functional/accessibility details. |
| Do not change Reading | Preserved in this audit; future work must be explicitly Listening-scoped. |

## 11. Evidence and checks performed

- Repository/source/policy audit on the requested branch.
- Existing focused backend suites: **33 PASS, 0 FAIL**. Includes objective scoring, complete answer validation, server-side script TTS, missing/inactive/wrong-owner denial, generation/history/CEFR, MP3 media guards and zero-score completed Listening review. All provider/database boundaries were mocked; the subset also exercises shared Reading behavior.
- Existing frontend subset: **80 PASS across 4 files, 0 FAIL**: `phase16f1-exercise`, `backend-client`, `phase16f2-review`, `dynamic-result`. Covers session audio request, Blob player wiring, audio-failure submission blocking, JWT/media handling, five-question submission and saved Result/review presentation. No real audio/provider was invoked.
- `git diff --exit-code -- backend frontend supabase`: PASS; no tracked production/test/schema changes.

Ignored logs: `docs/listening-audit-backend.log`, `docs/listening-audit-frontend.log`. This was a focused audit, not a fresh full-system acceptance run. Full suites/build, live database/catalogue, provider credentials/output quality, real playback and real-device responsive checks were not rerun and are not represented as passes.

## 12. Numbered implementation plan

1. **Define the Listening contract and acceptance fixtures.** Preserve the current selection/session/scoring architecture. Define an English-only coherent script, five CEFR tasks, transcript disclosure only after completion, bounded provider calls and explicit error/retry behavior. Pin existing Reading behavior with regressions.
2. **Harden Listening source selection independently.** Select coherent English Teacher-source units with deterministic boundaries; reject unsuitable instructional/non-English/no-readable-content sources before TTS. Remove the unrestricted legacy-script acceptance from the hardened Listening path or validate its whole-script provenance explicitly. Keep Reading selectors unchanged.
3. **Add bounded Listening semantic candidate validation.** Verify actual task type, unique answer/key support and passage-wide versus local context using a Listening-specific orchestration path. Reject individual invalid candidates, retain valid replacements and fail if the true CEFR blueprint cannot be completed. Design the total generation/verifier budget before adding any provider call; do not copy Reading wholesale or weaken shared quality rules.
4. **Repair audio lifecycle and recovery using the same owned session.** Separate generation/audio loading states, add audio-only retry, surface play/decode failures and gate submission on actual audio readiness. Revoke Blob URLs correctly and reset timing/play state when replacing a source. Avoid re-generating questions to retry audio; deduplicate in-flight session-audio requests. Start with ephemeral reuse; durable audio Storage is a separate decision, not a prerequisite migration.
5. **Make Listening navigation/resumption reliable.** Recover skill/session from an authorized durable identifier rather than a default Reading router-state assumption. Decide how uncompleted sessions and answer drafts can be resumed without creating another paid generation action. Keep identity changes/logout isolated.
6. **Keep Result feedback honest and Listening-specific.** Retain score/outcomes/transcript History today. Stop presenting wording-derived focus as authoritative task analytics. If rich grounded WHY/type metadata is included in the approved next scope, design Listening metadata and an additive migration separately; current SQL permits rich metadata only for Reading. Do not weaken or alter Reading's meaning validation. Decide whether completed-session audio replay is necessary before adding it.
7. **Finish access, quota and accessibility boundaries.** Label play/pause controls; define Active-user/session quota and generic-TTS exposure policy; decide whether revoked enrollment should affect historical playback. Verify keyboard/mobile play, error recovery and narrow-screen layout using the existing UI style. Speed, seeking and multi-voice narration are optional improvements rather than minimum missing thesis requirements.
8. **Run offline regression, then separately authorized real acceptance.** Exercise private PDF extraction, English/coherent scripts, CEFR sets, malformed output/MP3, candidate isolation, ownership/cross-class denial, hidden keys/transcript, idempotency/atomic completion, zero scores, Result/History/Progress and unchanged Reading. After explicit authorization, perform a bounded real Listening/TTS exercise on desktop/mobile; never claim mocked media proves audible quality.

No implementation blocker was found for starting this focused work. Live-provider quality and device checks remain acceptance gaps, and any richer persisted Listening review requires a schema decision before implementation.

LISTENING READY FOR IMPLEMENTATION
