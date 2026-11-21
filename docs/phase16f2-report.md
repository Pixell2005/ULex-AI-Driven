# ULex Phase 16F.2 — corrective feedback and learning review

Implemented and verified offline on 2026-10-06. No deployment, live writes, paid AI calls, commit, push or merge. Phase 16F.3 and Phase 17 were not started.

## Git baseline

- Branch: `development`, unchanged.
- Starting working tree: clean.
- HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15` — Phase 16F.1 checkpoint, unchanged.
- Main: `43f380eeec8c6fededc83222d1a32a6ec1649c18`, unchanged.
- Changes remain uncommitted for review.

## Audit and persistence contract

The original Result page used navigation state only. PracticeDetail fetched the Student-owned session and displayed existing feedback. History selected completed sessions, including score zero, and did not load questions. Teacher analytics consume numeric score breakdowns; this remains compatible.

Existing `practice_sessions` fields persist score (nullable integer), feedback (text), strengths/improvements (JSON arrays), score_breakdown (numeric JSON object), answers (JSON), writing_text (text, also used for Speaking transcript), and optional duration. `exercise_questions` stores the question index, text, options, correct_index and reading_passage; Phase 16F.1 also stores the private Listening script in reading_passage.

No schema change was needed. Productive submissions preserve their existing answer metadata and add a documented, reserved server-owned `answers._ulex_review_v1` object with `version: 1`. Client values for that key are discarded. Numeric `score_breakdown`, textual feedback, strengths and improvements retain their original shapes. Review and score are saved in the same session UPDATE; the response is released only after persistence returns the expected session ID.

Objective sessions keep only validated submitted selections in `answers`. Correct answer text and Listening scripts are **not** copied into browser-readable session rows. Their review is reconstructed server-side from protected exercise_questions and saved selections. Authorized Teacher/Admin session visibility remains governed by existing RLS, and their aggregate interfaces are unchanged.

## Requested results

1. **Exact files changed:** listed below, including tests and this report.
2. **Schema:** unchanged; migrations 001–005 and all policies untouched. No migration 006.
3. **Objective architecture:** deterministic scoring from every stored correct_index. Post-evaluation `review` contains version, correct_count, total_questions, question_reviews and optional Listening transcript. Question reviews include index/question, selected option index/text, correct answer text, correctness, explanation, evidence and tip. No raw correct_index field is returned.
4. **Reading:** PASS. A five-question submission with three correct scores 60; all five receive review, including correct answers. Exact supporting sentences are quoted when identified.
5. **Listening:** PASS. Same deterministic five-question review. Existing Exercise tests confirm the script remains absent from the exercise DOM and audio comes from the authenticated session-audio endpoint.
6. **Transcript after completion:** `GET /api/ai/review/{session_id}` checks JWT, Active Student role, session ownership and score-not-NULL before reading any questions. Result and PracticeDetail offer Show/Hide Transcript, initially collapsed.
7. **Unfinished transcript protection:** PASS. Score NULL returns 409 before the protected question query. No transcript or answer review is returned. PracticeDetail does not request review for an unfinished session.
8. **Writing structure:** one evaluation produces existing score/feedback/strengths/improvements/numeric breakdown plus four criteria reviews: content, grammar, vocabulary, organization. Each has score, what_was_good, nullable issue, exact student evidence, correction, explanation, improved example and practice tip. All scores must be integer 0–100 and criterion scores must match the breakdown.
9. **Writing example:** optional improved_version is persisted and explicitly labelled “Improved version — AI learning example.” Prompts require preservation of meaning and CEFR. Corrections and examples are null when there is no issue. The mocked example corrects “I go campus every morning.” to “I go to campus every morning.” and explains go to + place.
10. **Speaking:** same four text-observable criteria. Basis explicitly states Whisper transcript text only; no audio assessment. Actual student fragments are required for issues.
11. **Pronunciation/audio claims:** PASS. Prompt restrictions plus output validation reject pronunciation, accent, intonation, speech rate, fluency/timing, microphone/audio quality and tested speed claims. Checks cover overall feedback, strengths, improvements, criterion explanations/tips and improved versions. Invalid output is not persisted.
12. **CEFR:** prompts use the stored session level, simple short explanations/examples for A1/A2, and permit nuanced explanations for higher levels. Unit tests verify low-level instructions; live pedagogical quality was not measured.
13. **PracticeDetail recovery:** GET reconstructs objective review from durable selections/questions and retrieves versioned productive feedback from answers. Both pages use the same review component. Exercise adds a session query parameter to Result so a refresh can recover the saved result without navigation state.
14. **Historical compatibility:** PASS. Missing/unknown review versions or unrecoverable objective submissions return review null. Existing scores, feedback, strengths and improvements still display; no detailed review is invented. Historical navigation-only Result remains supported.
15. **Post-evaluation security:** new GET is Student-owner-only. Anonymous gets 401; Teacher/Admin, inactive users and wrong owners get 403. Existing evaluation authorization is preserved; review is omitted when an Admin evaluates another user's session. The GET never exposes raw session answers, owner IDs or storage metadata.
16. **Answer-key regression:** PASS offline. Real migrations in isolated PostgreSQL deny SELECT of all five protected question keys to every browser role. Generation/pre-completion payload behavior remains covered by existing suites. Browser code does not query exercise_questions.
17. **Completed zero:** PASS. Score 0 permits saved review/transcript and remains displayed as 0%.
18. **Unfinished NULL:** PASS. No review/transcript; the original unfinished-session display remains.
19. **AI cost:** Reading/Listening reviews make zero AI calls. Writing/Speaking normally use one call for score and detail; malformed or unsupported output permits exactly one retry (maximum two calls). API failures do not trigger extra retries. Expanded evaluation output uses a 2,500-token ceiling to accommodate detail.
20. **Frontend:** 176 PASS, 0 FAIL, 0 SKIPPED across 15 files. Includes 11 new review/component/recovery tests and three new authenticated-client tests. Existing multi-question, transcript-hiding and StrictMode tests pass.
21. **Backend:** 112 PASS, 0 FAIL, 0 SKIPPED, including 18 new review/quality/authorization/persistence tests. AI and database transports are mocked for these route tests. Isolated PostgreSQL: 29 PASS, 0 FAIL, 1 SKIPPED; real migrations 001–005, no network/live writes. The SQL skip is true simultaneous multi-connection contention, unsupported by the single-connection PGlite harness.
22. **TypeScript:** PASS, `npm exec tsc -- --noEmit`.
23. **Build and compile:** PASS, `npm run build`; Python `compileall -q app tests`; `git diff --check`. Existing Vite native-config compatibility and large-bundle warnings remain non-blocking.
24. **Live/quality checks:** paid live AI, new live Student review sessions and live mutations were SKIPPED. The known grammar example, exact-fragment validation, structured response parsing, deterministic answer review and production React components were exercised with safe fixtures. These are automated correctness observations, not live teaching-quality certification.
25. **Phase 16F.3:** not started. Any later work requires a separate request. Potential later acceptance work is human pedagogical review of representative real responses, particularly inference explanations and CEFR/meaning preservation.

## Security verification boundaries and limitations

JWT/authorization helpers, route guards, private PDF/Storage implementation, migrations and privileged Edge workflows have no changes. The fresh isolated SQL run verifies private buckets/direct browser material/proof denial, five-key isolation, Pending-only Teacher recommendations and privileged consistency regressions. It does not claim a new live-project verification; previous live acceptance evidence is preserved.

Objective evidence is intentionally conservative: only an actual stored sentence containing the complete correct answer is labelled supporting evidence. For paraphrases/inference or historical sessions without source text, evidence is null and the explanation states that no exact supporting sentence was identified. This prevents invented quotations but leaves those reviews less specific than a teacher's interpretation. No objective explanation AI call was added.

Productive validation guarantees supported rubric structure and exact short student fragments. Prompt instructions prohibit fabricated mistakes and unrelated improvements, but automated validation cannot prove every linguistic judgment, semantic correction or preservation of intended meaning. The Speaking guard is a conservative lexical safeguard plus prompt restrictions, not a formal proof against every possible paraphrase of an unsupported audio claim. A human quality review remains useful; none of these gaps weakens the completed-only authorization boundary.

Historical sessions missing saved answers or structured review show original feedback. Historical Listening sessions without a stored script do not manufacture a transcript. On backend-review failure, PracticeDetail keeps its saved feedback and explains the unavailable detail; Result can use the already-confirmed evaluation navigation state. New Result URLs support refresh recovery; an old bare Result URL without state/session ID retains the safe empty state.

No blocker was found for this implementation. All required automated checks pass; the live/semantic-quality limitations above remain explicitly unverified.

## Exact changed files

Modified:

- `backend/app/routes/evaluate.py`
- `backend/app/services/openai_service.py`
- `frontend/src/lib/backend.ts`
- `frontend/src/pages/student/Exercise.tsx`
- `frontend/src/pages/student/PracticeDetail.tsx`
- `frontend/src/pages/student/Result.tsx`
- `frontend/tests/backend-client.test.tsx`

Added:

- `backend/app/services/learning_review.py`
- `backend/tests/test_phase16f2_review.py`
- `backend/tests/phase16f2_sql.mjs`
- `frontend/src/components/LearningReview.tsx`
- `frontend/tests/phase16f2-review.test.tsx`
- `docs/phase16f2-sql-evidence.json`
- `docs/phase16f2-report.md`

Reproduce from frontend: `npm test -- --maxWorkers=2`, `npm exec tsc -- --noEmit`, `npm run build`.

Reproduce from backend: `.venv/Scripts/python.exe -m unittest discover -s tests`, `.venv/Scripts/python.exe -m compileall -q app tests`.

Reproduce SQL from repository root: `node backend/tests/phase16f2_sql.mjs` (uses the already available PGlite runtime). `git diff --check` verifies tracked changes.
