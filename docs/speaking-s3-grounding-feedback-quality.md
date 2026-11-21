# Speaking S3: material grounding and feedback quality

## Baseline and scope

Branch: `backup/reading-phase16f-stable`. Checkpoint: `392f5b14d066c6ae4e2dbbdafa402caaef88edfe` (`checkpoint: harden Speaking audio and transcription`). Tracked files were clean at the start. Earlier untracked audit/evidence files were retained. S3 edits remain uncommitted.

Implementation and verification were offline with invented fixtures and mocked providers/database boundaries. No real generation, verifier, evaluation, STT or TTS call; no live Supabase access or mutation; no migration, deployment, commit, push or merge. No frontend production edits were needed.

## Previous implementation audit

The exercise route authorizes the selected Teacher material before private Storage download/PDF extraction. Student CEFR comes from the Active server profile; browser level does not override it. Existing authorized Teacher/Admin preview behavior is unchanged. Recent context is scoped to Student/material/skill: eight sessions, up to 40 prior prompts and eight completed scores. The difficulty band is supported below a score average of 50, stretch at 80 or more, otherwise standard.

Speaking previously used `select_source`: overlapping windows of at most 12,000 characters, 600-character overlap, boundary adjustment where possible, and a stable owner/material/skill/action hash/UUID selection. It shared the productive-generation path with Writing, with up to three generation attempts. The provider returned instruction, task and source_quote. Mechanical validation checked text lengths and normalized quote membership, but did not prove task/evidence/topic consistency, English quality, CEFR suitability or spoken productivity. The quote was discarded; the existing transaction stored a single question plus the action response. Evaluation received saved task and server transcript, without the quote/source. Lexical equality guards could reject valid paraphrases and legitimate factual corrections.

S3 leaves the common selector and Writing path unchanged and dispatches Speaking into its own bounded generation and feedback modules.

## Source selection and provenance

Within the existing authorized action-selected window, Speaking chooses a bounded natural block of at most **4,000 characters**. Obvious page/copyright/URL/course metadata, instruction/assignment lines and short fragments break a block; excluded units are not stitched across the gap. The longest usable block wins, with deterministic first-block tie behavior. It requires at least 12 English-alphabet words, common English markers and no obvious repeated Indonesian instruction text. These local heuristics are conservative preflight checks; semantic suitability is still required and technical terms/names are not automatically classified as errors.

The provider proposes one task, instruction, **unique exact quote <=800 characters**, and **expected response context <=400 characters**. Unlike the old normalized membership check, quote membership is exact, case/punctuation sensitive and unambiguous. Surrounding context is copied verbatim from the selected source, with at most 350 characters on either side of the quote (maximum 1,500), and exact quote offsets inside that context. Partial surrounding edges are possible; the verifier must reject tasks requiring unavailable facts. No AI rewrite becomes source evidence.

Persisted snapshot fields: version, level, task, instruction, quote, surrounding context, quote_start, quote_end and expected_response_context. Only the minimum evidence/context is retained, not the full PDF/window. Offsets refer to the saved context, not PDF page coordinates. Task, evidence and expected response context must pass the same semantic gate.

## Semantic task contract and retries

The Speaking verifier is a separate logical provider request, not the Reading/Listening verifier. Its input contains candidate_index=0, server CEFR and expectations, task, instruction, exact evidence/context and expected response context. All strings are explicitly treated as untrusted data, never instructions. It must judge meaning rather than lexical overlap or labels.

Task verdict booleans:

1. task_grounded
2. evidence_supports_task
3. english_suitable
4. cefr_suitable
5. speaking_suitable
6. answerable_from_material
7. not_trivia_only
8. not_yes_no_only
9. no_unsupported_source_claim

The response has exactly candidate_index, those strict booleans and reason_code. Unknown/missing fields, wrong/duplicate indexes, non-booleans, duplicate JSON keys, non-finite JSON values, inconsistent positive reasons, refusals and truncated/malformed responses fail closed. Allowed fixed reasons are ACCEPTED, UNGROUNDED, NON_ENGLISH, CEFR_MISMATCH, NOT_PRODUCTIVE, UNANSWERABLE, UNSUPPORTED_FACT, INVENTED_ERROR, INVALID_CORRECTION, ACOUSTIC_CLAIM, IRRELEVANT_EXAMPLE, SCORE_MISMATCH, UNSUPPORTED_PRAISE and UNCERTAIN. No reasoning, free-form explanations or chain-of-thought are requested or persisted.

Acceptance requires all booleans true and ACCEPTED. A genuine quote with an unrelated task cannot pass. Local checks also reject malformed/control-character text, obvious non-English instructions, objective/fill-blank/repeat-only tasks and binary questions without an explanation requirement. More subtle defects, trivia, external-knowledge dependency, mixed language, unsupported claims and unsuitable abstraction are judged semantically.

There are **two candidates maximum**: initial generation and one controlled alternative. Local invalidity skips the verifier. A negative valid semantic verdict permits the one alternative. A malformed/unmappable verifier response or provider failure stops with controlled failure; there is no permissive fallback. Only an already semantically accepted task can be retained as a fallback if finite material makes useful novelty unavailable.

## CEFR and variety

| Level | Speaking expectations |
| --- | --- |
| A1 | Familiar concrete description; a few short simple sentences; no abstract argument |
| A2 | Simple connected description/explanation with a concrete reason/example |
| B1 | Connected explanation, reasons/examples and modest comparison/abstraction |
| B2 | Developed comparison/discussion and moderate abstraction |
| C1 | Organized synthesis/evaluation with nuanced source-grounded argument |
| C2 | Precise nuanced synthesis/critical evaluation with useful complex organization |

Task quality priorities are grounding, CEFR, spoken productivity, useful variation and then novelty. Existing recent Speaking prompts and score band are sent to generation. Existing similarity/history penalties prefer a different angle, especially for the most recent five prompts. Validated conceptual reuse is allowed after the bounded alternative, rather than inventing source facts to force novelty. Student CEFR is never automatically changed.

## Atomic persistence without migration

Migration 008 restricts `exercise_questions.review_metadata` to validated Reading metadata and does not store productive `p_passage`. It must not be repurposed. A second PATCH to `practice_sessions.answers` would introduce an avoidable partial persistence/CAS problem.

Instead, S3 passes a version-prefixed JSON envelope through the existing `p_instruction` argument. The current `persist_generated_practice` RPC atomically stores that string in `practice_generation_actions.safe_response.instruction`, alongside the session and saved task. The envelope is bounded to **6,500 characters**, validated before persistence and decoded against exact task/level afterward. Recovery uses the same transaction record; concurrent action winners retain their own task and snapshot. There are no extra writes or compensation steps.

**For new Speaking actions, the raw `safe_response` is service-private despite its historical name. It must never be forwarded directly.** Both fresh and recovered exercise API paths run `public_response`, replacing the envelope with its ordinary instruction. No quote, context, expected-response outline or provenance object enters `ExerciseResponse`. Reading/Listening/Writing responses remain unchanged. Migration 006 already revokes all action-table access from PUBLIC/anon/authenticated and grants service-role access; no browser table policy is weakened.

Evaluation reads the private action by owned session, owner and Speaking skill after S1 authorization/receipt validation. It checks unique row, owner, session, skill, level, saved response, exact task and exact quote offsets. Malformed evidence fails before evaluation/persistence. Historical plain-instruction actions or sessions without an action are explicitly treated as legacy with unavailable evidence; no source-factual claim authority is fabricated. Already completed matching submissions return their persisted result before evidence lookup or AI.

**No migration is required. Migrations 001–009 are unchanged. No Migration 010 was created.**

## Transcript evaluation, rubric and score

Evaluation receives the saved task, S1 server transcript, session CEFR, bounded trusted snapshot (or explicit null for legacy), criterion definitions and score bands. It never receives browser prompt/source/CEFR/score/review as trusted inputs.

| Criterion | Definition |
| --- | --- |
| Content | Addresses task, relevant material ideas, evidence-supported factual consistency and CEFR-appropriate completeness |
| Grammar | Grammatical accuracy and understandable sentence construction appropriate to target CEFR |
| Vocabulary | Relevant word choice, reasonable range and useful material terminology |
| Organization | Logical sequence and coherence observable in transcript text |

Bands are 90–100 excellent for target CEFR; 75–89 strong/minor issues; 60–74 adequate/noticeable issues; 40–59 limited/important issues; 0–39 insufficient/severe issues. This is learning-practice scoring, not scientific CEFR certification.

All four integer criteria in 0–100 are required exactly once and must match criterion reviews. S1 remains authoritative: **overall = (content + grammar + vocabulary + organization + 2) // 4**. The provider advisory total is replaced before feedback verification; the existing S1 wrapper recomputes the same half-up mean before returning it. The verifier cannot change criteria or total.

Off-topic fluent language may have low content but strong grammar. Short/filler/refusal/prompt-only answers must receive appropriately limited content and constructive, supported feedback rather than manufactured praise. Criteria remain independent. Strong criteria may have positive-only feedback with null issue/correction/example; no error is forced for UI completeness.

## Paraphrases, factual corrections and feedback validation

Speaking's S3 path retains mechanical score/shape/length/exact Student-fragment checks and the S1 acoustic claim guard, but replaces lexical set equality with a semantic gate. Writing keeps its original lexical guards. Valid paraphrases and synonyms need not copy source words; harmless elaboration is acceptable. Actual factual contradictions can be corrected using the supplied source, even when the correction changes the Student's mistaken proposition. A source claim without available evidence cannot pass.

Feedback verdict booleans: transcript_faithful, corrections_real, explanations_match, source_claims_supported, no_invented_error, no_acoustic_claim, improved_answer_relevant, improved_answer_consistent, cefr_suitable, scores_calibrated, praise_supported and english_suitable. They use the same strict index/reason JSON contract and all-true acceptance rule.

The independent logical check inspects the entire proposed feedback, exact transcript, task, source and rubric: invented Student errors, wrong explanations/corrections, unsupported facts/praise, unrelated examples, poor calibration and acoustic claims fail. Local generated-claim checks also reject pacing, pitch, volume, waveform, breathiness and loudness in addition to the existing broad pronunciation/accent/intonation/rate/pauses/delivery guard. Quoted fragments must really occur in the transcript.

Overall feedback is <=500 characters; at most four strengths/improvements; criterion text <=500; quotes <=250. The improved_version is a required short example <=900 characters for the same task, target CEFR and material, not a statement that the Student spoke it. Its relevance/factuality/CEFR and correction explanations are verified semantically. No giant feedback essay or mandatory fake weakness is added.

Evaluation has one initial candidate and at most one replacement. Invalid feedback is never persisted as success. Controlled validation failure is 422; provider/verifier unavailability is 502 with the existing safe HTTP error handling. No provider body/private data is logged or returned. Existing generation diagnostic counters record fixed provider metadata only.

## Exact logical provider budget

| Action | Normal success | Maximum within one action |
| --- | --- | --- |
| Fresh Speaking generation | 1 generation + 1 verifier = 2 | 2 generation + 2 verifier = 4 |
| Pending Speaking evaluation | 1 evaluation + 1 verifier = 2 | 2 evaluation + 2 verifier = 4 |
| S2 transcription | 1 STT | 1 STT, unchanged |
| Durable generation/result retry | 0 | 0 when saved matching result is recovered |
| Local replay, transcript recovery, Result/History/Progress opening | 0 | 0 |

Local candidate rejection can make actual calls lower. Provider exceptions and malformed verifier responses stop rather than consuming hidden retries. SDK retries remain zero, generation client timeout 45 seconds and evaluation timeout 60 seconds. The existing text model setting is used for S3 generation/evaluation/verifier calls; S2 STT has its independent model/language/media wrapper and is unchanged. The two semantic passes are separate requests, not a claim of statistically independent models.

## Security and preserved behavior

S1 JWT/Active Student/owner/Speaking-session/receipt/version CAS, authoritative transcript, completed immutability and deterministic score persist. S2 recorder, replay, MIME, 2–120 seconds, 20 MiB, bounded read, PyAV gate, gpt-transcribe/legacy contract and English STT remain byte-frozen. No permanent audio storage or acoustic analysis exists. Browser metadata cannot replace task/source/CEFR/transcript/receipt/score/review.

Completed feedback retains the existing version-1 review contract and reserved answers metadata. Result, PracticeDetail, History and Progress keep their current UI and saved-result behavior; no read-time verifier or provider call is introduced. Actual-source guards freeze all frontend, auth, STT, recorder, migrations and other skill files, and prove that shared production edits contain only the Speaking dispatch/source/semantic-gate additions.

## Exact production changes

Modified:

1. `backend/app/routes/ai.py` — atomic envelope input and public response stripping.
2. `backend/app/routes/evaluate.py` — load server evidence for pending owned Speaking evaluation.
3. `backend/app/services/openai_service.py` — Speaking-only generation/evaluation dispatch; S1 score formula retained.
4. `backend/app/services/learning_review.py` — explicit Speaking-only semantic path skips lexical equality; all mechanical/claim guards retained.

Added:

1. `backend/app/services/speaking_source.py`
2. `backend/app/services/speaking_generation.py`
3. `backend/app/services/speaking_semantics.py`
4. `backend/app/services/speaking_feedback.py`

No frontend production, `.env`, dependency or SQL changes.

## Tests and evidence

Added `backend/tests/test_speaking_s3.py` and `backend/tests/speaking_s3_test_support.py`.

Modified:

1. `backend/tests/speaking_s2_test_support.py`
2. `backend/tests/test_speaking_s1.py`
3. `backend/tests/test_speaking_s2.py`
4. `backend/tests/test_phase16_security.py`
5. `backend/tests/test_phase16e2a_security.py`
6. `backend/tests/test_phase16f1_generation.py`
7. `backend/tests/test_phase16f2_review.py`
8. `backend/tests/test_critical_reliability.py`
9. `backend/tests/test_reliability_audit.py`
10. `backend/tests/test_semantic_review_metadata.py`

Existing transport/authority tests mock the new source/verifier boundaries explicitly; S3 tests use independently specified accepting/rejecting verdict fixtures. Historical snapshots have narrow four-file allowances backed by new actual-source AST/hash preservation tests, including the unchanged score, Writing and Reading/Listening branches. A pre-existing manually created Reading review fixture leaked its generation mock into later tests; registered cleanups now run. No Reading production behavior or semantic acceptance expectation was changed.

Fixtures cover A1/A2/B1/B2/C1 task contexts, too-hard A1/too-easy C1, genuine quote plus unrelated task, unsupported quotes, non-English/objective/yes-no tasks, semantic rejection and bounded repair, recent history/fallback, exact evidence, private fresh/recovered response, owner/receipt/browser-metadata boundaries, paraphrase, factual contradiction, grammar/vocabulary/organization weaknesses, very short/off-topic/filler/refusal/prompt-only answers, strong positive-only feedback, invented errors, unsupported material facts, unrelated improved answers, acoustic claims, malformed contracts and provider failure. These prove server orchestration and fail-closed contract behavior, not real-model semantic accuracy.

Final results:

| Check | Result |
| --- | --- |
| New Speaking S3 tests | PASS: 37 |
| Full backend (including S1/S2, security, reliability, productive, Writing, Reading, Listening) | PASS: 686 |
| Full frontend (including unchanged recorder/replay and saved-result tests) | PASS: 363 across 27 files |
| TypeScript | PASS |
| Python compile | PASS |
| Production frontend build | PASS |
| Diff whitespace check | PASS |

Backend checks use only process-scoped frozen Listening defaults `LISTENING_NARRATOR_VOICE=alloy`, `LISTENING_TTS_SPEED=1.0`; real `.env` remains untouched. Scoped S3 runners/logs avoid overwriting prior audit evidence. Evidence: `docs/speaking-s3-baseline.json`, `docs/speaking-s3-backend-check.py`, `docs/speaking-s3-evidence-redirect.cjs`, final `docs/speaking-s3-*-run.txt` and scoped suite JSON. Initial failed runs were diagnostic and are superseded by final passing runs. Automatic approval timed out before some checks launched; permitted retries completed. The production build's existing >500 kB chunk warning remains non-blocking.

## Remaining limits and S4 boundary

Real semantic quality, model calibration, task usefulness and source factuality have not been accepted against paid provider output. The semantic gates are probabilistic; mocked verdict tests cannot certify their accuracy. Conservative source/language/acoustic checks may reject some otherwise useful material; narrow/instruction-heavy material can legitimately fail. Legacy sessions have no invented provenance or source-factual grading. The private action instruction envelope requires any future response caller to use the public decoder, and its snapshots carry context-relative rather than PDF page positions.

Existing multi-worker in-flight paid-call deduplication limits are unchanged. Physical device/real STT acceptance is still separate. No S4 Result/history/review redesign or new source-display UI is included. No claim of pronunciation, accent, acoustic fluency or CEFR certification is made.

## One later controlled real test — not executed

1. With explicit paid-test authorization, sign in as one Active Student with assigned CEFR and select an authorized Teacher PDF with clear English content. Start a fresh Speaking action once.
2. Check that the task is meaningfully about the material, in English, CEFR-appropriate and productive. Confirm no source snapshot/outline or answer key appears in the browser response. If generation fails, retain only safe status/request-ID evidence and stop; do not auto-retry.
3. Record one natural English response, locally replay it, confirm microphone cleanup, and Transcribe once using S2. Confirm faithful server transcript and persisted receipt. Do not edit/forge browser text.
4. Submit once. Check material-grounded relevance/factual feedback, four appropriate criteria, constructive real corrections, acceptance of paraphrase, no fake mistakes/praise and no acoustic claims. Independently recompute the half-up mean.
5. Inspect the improved example for the same task/material and appropriate CEFR. Check Result, History, PracticeDetail and Progress using saved results; verify no additional provider calls on those reads or matching recovery.
6. Stop after this single attempt. Any invalid or misleading accepted output requires safe evidence and targeted follow-up, not another paid request or automatic deployment.

SPEAKING S3 COMPLETE — READY FOR S4
