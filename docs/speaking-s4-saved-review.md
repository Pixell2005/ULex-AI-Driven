# Speaking S4: complete saved review

## Baseline and scope

Branch: `backup/reading-phase16f-stable`. Checkpoint: `d884e8031194d1aceb7e3b81dc065a6770411aae` (`checkpoint: ground Speaking prompts and feedback`). Tracked working tree was clean at the start; existing untracked audit evidence was retained. S4 changes remain uncommitted.

This phase is read/display focused. No real generation, semantic verification, evaluation, STT or TTS requests; no live Supabase access/mutation; no database backfill, migration, deployment, commit, push or merge. All tests use invented fixtures and mocked external boundaries.

## Previous Result and PracticeDetail paths

`Result.tsx` already used the durable session ID in `/student/result?session=<id>` (with navigation sessionId as compatibility fallback) and fetched the owner-only backend review. Its identity checks prevented a previous user's result from rendering. It ignored navigation scores/transcripts, preserved zero and rejected missing/pending results. However, the review response contained aggregate feedback/review only: no original Speaking task, full saved transcript, material title, date, level or truthful saved duration context.

`PracticeDetail.tsx` loaded the session through Supabase with explicit session ID and Student ID filters, then fetched detailed review for scored sessions and queried material title. It displayed basic score/feedback, but not the Speaking prompt or full transcript. It had several stale-response gaps around optional material/error state and used the generic Duration label.

`LearningReview`, `review.ts` and `ResultExperience` supported the existing version-1 criteria contract. The generic result model derived a summary/selected observations rather than showing all saved Speaking feedback. There was no Speaking-specific context model. History already lists only `score IS NOT NULL`; Progress uses the same completed-score filter plus `hasScore`/`averageScore`, preserving zero. Those list/aggregate production files need no changes.

## Durable data sources and public contract

The existing authenticated `GET /api/ai/review/{session_id}` now adds `speaking_context` only for completed Speaking sessions. It contains exactly:

| Field | Durable source / meaning |
| --- | --- |
| version | Public context version 1 |
| prompt | `exercise_questions.question_text`, question_index 0, exact saved task |
| transcript | `practice_sessions.writing_text`, exact saved text |
| transcript_origin | server only if existing S1 receipt/hash state validates; otherwise legacy/unavailable |
| level | `cefr_level_at_session`, valid A1–C2 snapshot or null |
| material_title | Minimal `materials.title` lookup for the owned attempt, or null |
| created_at | Saved session date, or null |
| practice_seconds | Existing `duration_seconds`, bounded integer or null; not audio duration |

Existing score, feedback, strengths, improvements, score_breakdown and validated `answers._ulex_review_v1` are still read from the saved completed session. No browser value supplies any of these fields. The original task is fetched from the authoritative question row, not the navigation state or private action envelope. Only `question_text` is selected from that row; no key, source or verifier metadata is needed.

Owner and completion checks run before prompt/material context queries. S4 does not query `practice_generation_actions` or decode S3 evidence. The new helper is entirely read-only. Optional prompt/material query failures retain the basic saved result with null optional fields; main session query failure remains a safe 502. Missing session is 404, wrong owner/non-Student/inactive is 403, unauthenticated is 401 and pending is 409.

Speaking review JSON is projected onto known public version/basis/example/criterion fields. Unknown metadata in otherwise valid saved review JSON is excluded server-side. Raw answers, receipts, hashes, private source quote/context, expected-response outline, verdict/reason and the S3 envelope are never returned by this read path.

## Client normalization and saved presentation

`speaking-review.ts` provides a Speaking-specific public model while retaining the existing objective/Writing parser unchanged. It validates context version, object shape, required nullable fields, known CEFR, transcript origin, integer duration and bounded strings. Prompt <=3,000 characters, transcript <=10,000, material title <=500 and date <=100. Invalid context becomes null; unknown fields are projected away.

Detailed review still must pass `validReview`: known version, exactly four unique known criteria, bounded strings, arrays and integer scores. Speaking additionally checks criterion scores against the saved breakdown where available and the S1 half-up mean against the saved overall. This is a **defensive consistency check only**: it never replaces or recalculates the displayed saved overall. Contradictory details are omitted while basic saved score/feedback remain. Known saved breakdown values can still be displayed independently. Unknown acoustic criterion names are excluded. Invalid optional strengths/improvements are safely omitted; valid saved lists are shown as saved, without inventing replacement praise.

`getPracticeReview` normalizes/project Speaking responses only. POST evaluation/transcription behavior and non-Speaking success contracts are unchanged. `SpeakingSavedResult` also normalizes defensively for mounted presentation tests and fallback data.

Both Result and completed Speaking PracticeDetail use the same saved presentation:

- Skill, date, level and material title where available.
- Persisted Overall Score, including 0%, with deterministic existing score-band text rather than universal praise.
- Full exact **Speaking Task** and **Your Transcript**, preserving line breaks and rendering as text.
- All available saved criterion scores, overall feedback, strengths and areas to improve.
- Native expandable criterion review with real quoted fragments, correction, explanation and practical tip.
- **Improved Example**, explicitly an example response for learning, not what the Student said.
- Existing navigation to another practice or History; no evaluation/retranscription action on review pages.

The existing ULex cards, colors, spacing and maximum content width are retained. Long content uses pre-wrap, minimum-width handling and `overflow-wrap:anywhere`, without HTML injection or horizontal transcript overflow from unbroken words. Headings label each section; criteria use native details/summary disclosure state; errors/limited details use status messages. Score meaning is visible in text and number, not color alone.

## Transcript basis and audio behavior

For valid S1 transcript provenance: **“Transcript generated from your recording.”** and **“Based on the server-generated speech transcript; audio features are not assessed.”** No claim of exact speech, STT perfection, pronunciation, accent, intonation, acoustic fluency, rate, pauses, pitch, volume or delivery confidence is introduced.

Legacy text is labeled as a saved transcript with unavailable transcription details. A historical basis string does not become proof of modern STT or S3 validation. Missing text displays an unavailable fallback. No model name, source-factual certification or modern semantic-verifier claim is added retroactively.

The UI states **“Audio is not stored after transcription.”** Saved Result/PracticeDetail never contain an audio element, fake player, historical replay link, Blob URL or audio-duration estimate. S2 live-page local Blob replay remains unchanged and is still tested separately. No permanent audio storage was added.

## Duration semantics

The prior frontend submission timer represents elapsed practice time. Current S1 Speaking evaluation explicitly ignores client `duration_seconds`; S2 validates decoded recording duration but does not durably persist it. Therefore modern Speaking sessions may have no historical duration at all.

S4 maps an existing bounded saved duration to **Practice Time** only. It is never labeled Speaking Duration or Recording Duration and is not inferred from transcript length. Missing/invalid saved duration is omitted in completed Speaking presentation; zero, when actually saved, remains 0:00. Pending detail uses Practice Time with its safe unavailable marker. The current-page S2 recording timer remains recording UX; its code is untouched.

## Legacy, malformed and missing data

Older completed records retain their actual saved score and feedback, exact task/text if available, and useful consistent detailed review. No STT receipt is invented and no missing source evidence is backfilled. Missing task/transcript uses concise unavailable text; missing material uses Speaking Practice; missing improved example omits that section. Invalid/mismatched detailed review shows available basic feedback instead of crashing or inventing content.

Malformed optional JSON/context is rejected by the client parser without discarding a valid aggregate score. An invalid Speaking numeric score from the PracticeDetail session query is rejected before a result renders; a numeric string cannot masquerade as a saved score. Detailed review transport failure can retain the explicitly owner-filtered basic session data with a visible limited-review notice. Authorization/not-found/pending errors hide result content rather than using that fallback.

Legacy saved prose is not re-evaluated or silently rewritten. It is shown as historical saved feedback, not certified as meeting current S3 semantics. Real STT errors remain possible; the read page does not correct them using AI.

## Refresh, direct navigation and stale response safety

Result reconstructs from the real query session ID with no prior React state, localStorage transcript, in-memory Blob or route-state score. Forged navigation score/prompt/transcript is ignored. Direct reload performs the same owner-authorized saved GET, with no provider calls.

PracticeDetail retains explicit owner/session filters. It clears old context/title when the identity or session changes, guards async state updates and verifies the backend returned the requested session and Speaking skill. Render-time identity tagging hides the previous session before the replacement fetch finishes. A late response for the old session cannot replace the new task/transcript. Shared loader error handling now distinguishes access denied, not-found, pending and transport failure with application-owned safe messages.

Pending transcription-only sessions are not completed results: Result rejects 409; PracticeDetail shows Practice not completed without a zero score or detailed-review read. Neither route auto-evaluates.

## History, Progress and preservation

History remains a lightweight completed list with material/skill/date/level/score and actual attempt navigation. Zero is retained; pending transcript sessions remain excluded by the existing `not(score,is,null)` query. Progress still calculates only completed scored sessions; reading a review cannot mutate its averages or session count. No production change to History or Progress was necessary.

S1 transcript authority, receipt/version CAS, completion immutability, half-up score and claim guard; S2 recorder/replay/MIME/bounds/media/model/language; and S3 selection, private provenance, generation/task verifier/evaluation/feedback verifier are frozen. All generation, STT, evaluation and migration files outside the GET-review addition remain unchanged. Reading/Listening selectors, semantic logic, generation, scoring and successful review presentation, Writing evaluation, auth and migrations 001–009 remain unchanged. Shared Result/PracticeDetail loader error and stale-response defenses support the S4 read flow without adding writes or providers.

## Provider and database budget

| Read/display action | AI / STT / TTS provider calls |
| --- | --- |
| Result / PracticeDetail | 0 |
| History / Progress | 0 |
| Refresh / direct navigation | 0 |
| Criterion disclosure / transcript display | 0 |

The completed Speaking backend GET performs a session read, then at most a prompt read and material-title read. Receipt provenance is checked locally. PracticeDetail may also use its existing owner-filtered session/material queries for the lightweight/fallback path. There is no write RPC, automatic evaluation, backfill, new field or storage bucket.

**No migration is needed; no Migration 010 was created.** All edits are local and uncommitted.

## Exact production files

Modified:

1. `backend/app/routes/evaluate.py` — GET review context columns and Speaking-only public projection; evaluation write path unchanged.
2. `frontend/src/lib/backend.ts` — optional Speaking context type and saved-GET normalization.
3. `frontend/src/components/ResultExperience.tsx` — dispatch Speaking to its saved presentation; other skill body unchanged.
4. `frontend/src/pages/student/Result.tsx` — safe saved-read error distinctions.
5. `frontend/src/pages/student/PracticeDetail.tsx` — Speaking saved presentation, identity/stale-response handling, safe score validation and truthful duration label.

Added:

1. `backend/app/services/speaking_saved_review.py`
2. `frontend/src/lib/speaking-review.ts`
3. `frontend/src/components/SpeakingSavedResult.tsx`

`LearningReview.tsx`, `review.ts`, `resultExperience.ts`, History, Progress, Exercise, recorder/STT, generation/verifiers, SQL and real `.env` are unchanged.

## Exact tests and evidence

Added:

1. `backend/tests/test_speaking_s4.py`
2. `backend/tests/speaking_s4_test_support.py`
3. `frontend/tests/speaking-s4.test.tsx`
4. `frontend/tests/speaking-s4-api.test.tsx`

Modified:

1. `backend/tests/speaking_s3_test_support.py`
2. `backend/tests/test_speaking_s3.py`
3. `frontend/tests/dynamic-result.test.tsx`
4. `frontend/tests/phase16f2-review.test.tsx`

Historical snapshot allowances cover only the five named S4 edited production files and are backed by actual-source hash/AST guards. Current guards prove that the backend evaluation route differs only in GET read/projection and all S1/S2/S3/other production files remain frozen. Speaking UI expectations now assert actual saved feedback/example labels; an old fixture total of 70 with criterion mean 78 was corrected to match S1 for Speaking only. Writing and objective expectations are retained.

Fixtures cover exact task/full transcript, modern/legacy provenance, score zero, criteria, all saved feedback lists/example, no acoustic criterion or private metadata, direct/refresh reads, forged navigation state, pending/wrong-owner/anonymous/non-Student/inactive/not-found/transport outcomes, missing/invalid review/context, unknown private fields, contradictory criteria, bounds, no historical audio, long safe text, native disclosure, stale session replacement, History attempt link and completed-only Progress.

Final verification:

| Check | Result |
| --- | --- |
| New backend S4 tests | PASS: 14 |
| Full backend including S1/S2/S3, auth/security, Writing, Reading and Listening | PASS: 700 |
| New frontend S4 UI/API tests | PASS: 30 |
| Full frontend | PASS: 393 across 29 files |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

Backend runs use process-only frozen Listening defaults `LISTENING_NARRATOR_VOICE=alloy`, `LISTENING_TTS_SPEED=1.0`; no real `.env` edits. The existing build chunk-size warning remains non-blocking. Scoped evidence includes `docs/speaking-s4-baseline.json`, `docs/speaking-s4-backend-check.py`, `docs/speaking-s4-evidence-redirect.cjs`, final `docs/speaking-s4-*-run.txt` and scoped suite evidence. Initial/focused logs can contain pre-final counts; final full logs are authoritative. No live/device/provider acceptance was claimed from mocked results.

## Remaining S5 acceptance limits

Real-provider generation/STT/semantic feedback quality, physical microphone/device behavior and live session/Storage/RLS reads were not tested in S4. Responsive wrapping/accessibility were checked through DOM/native-control behavior and the build, not physical-device screenshots or a screen-reader certification. Legacy missing data remains unavailable; no audio history or reliable durable recording duration is introduced. No S5 implementation is included.

## One later controlled end-to-end test — not run

1. With explicit authorization for one paid attempt, sign in as an Active Student with assigned CEFR and select an authorized Teacher material. Start one fresh Speaking practice and check task grounding/English/CEFR usefulness.
2. Record one natural English response within S2 bounds, confirm Stop releases the microphone, and test local replay. Transcribe once and inspect the saved transcript/receipt; stop on failure without automatic paid retry.
3. Submit once and independently verify the four criteria/half-up overall, material-relevant feedback, legitimate corrections/paraphrase tolerance and no acoustic claims.
4. Inspect Result: exact saved task, full transcript, feedback/lists/criterion review, improved example, truthful basis and no historical audio or private provenance.
5. Refresh and open `/student/result?session=<owned-id>` directly. Open the same attempt from History; compare task/transcript/score/review. Confirm these reads/disclosures trigger zero provider calls and do not alter Progress.
6. Inspect a pre-existing legacy/pending record where available: safe missing context, no fabricated modern provenance, pending not rendered as zero. Do not manufacture or backfill fixtures. Stop after the one attempt and retain only safe evidence for any defect.

SPEAKING S4 COMPLETE — READY FOR S5
