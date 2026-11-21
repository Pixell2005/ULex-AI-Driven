# ULex generalization coverage audit

Current working tree; offline only. Branch `backup/reading-phase16f-stable`, HEAD `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a`.

The former Writing v1 developmental contract blocker is **resolved offline**. This audit found separate generalization defects; it does not revert that conclusion. No production files, old fixtures, historical snapshots, accounts, schema or policies were changed.

## Evidence layers and decision

- **OFFLINE TECHNICAL COVERAGE:** executable matrix and full regression below.
- **OFFLINE PEDAGOGICAL CONTRACT TESTING:** positive/negative synthetic oracle controls test enforcement. Mocked semantic positives do not independently establish correct meaning, unique answers or advanced CEFR difficulty.
- **REAL PROVIDER VALIDATION: NOT_TESTED.** No paid or live generation/evaluation/STT/TTS calls.
- **HUMAN PEDAGOGICAL REVIEW: NOT_TESTED.** A future review checklist is provided below.

Acceptance findings remain FAIL even when their reproduction tests pass. Full regression success must not be read as universal product acceptance. The requested pytest invocation is BLOCKED: pytest is not installed in the existing backend venv. Dependencies were not changed; complete canonical unittest discovery was run instead. Full end-to-end persistence was not crossed with every matrix cell; route cases and UI reopening tests cover those boundaries separately.

## Actual CEFR support and authority

A1, A2, B1, B2, C1 and C2 are actually supported in `exercise_design.LEVELS` and Speaking CEFR contracts. Other values are outside the supported contract. Active Student `profiles.cefr_level`, fetched for the authenticated user, overrides request level/Student IDs at generation. Missing/unsupported Student level is rejected before generation. Teacher/Admin preview behavior is preserved and not exercised live.

Generation persists `p_level` with the session; evaluation uses `cefr_level_at_session`, falling back to B1 only for historical missing values. History displays the saved session level rather than the current profile. Six synthetic profile levels exercise generation authority. Forty-eight frontend tests cover all level/skill History combinations and Writing v1/v2 Result/PracticeDetail reopening after profile-level changes.

| Dimension | Reading | Listening | Writing | Speaking |
|---|---|---|---|---|
| Correct level recorded | Shared authorized profile/session contract | Shared contract | Shared contract | Shared contract |
| Generation demand | Six distinct LEVELS prompt descriptions and question blueprints | Same six blueprints; higher-level source requires relation signal | Six LEVELS descriptions; no deterministic semantic complexity checker | Six CEFR expectation strings and mode/source compatibility |
| Source language complexity | Exact Teacher excerpt, not rewritten; no proven CEFR vocabulary classifier | Exact Teacher script, not rewritten; bounded English/coherence gate | Quote membership only; G1/G6 gaps | Bounded source catalog and canonical visible context |
| Evaluation | Objective stored keys | Objective stored keys | CEFR passed; generic A1/A2 versus B2/C1/C2 instruction; no formal calibrated level rubric | CEFR expectations plus bounded semantic checks |
| Guidance | Grounded review metadata, semantic oracle mocked | Objective review/transcript | Five fixed developmental focuses; same wording for all levels (G4) | CEFR in evaluator/verifier; real accuracy unverified |
| Score | Correct count / five | Correct count / five | Four matched integer criterion scores and independent overall 0-100; no invented averaging rule | Equal-weight half-up integer mean |

Passing level propagation or blueprint validation does not prove appropriate lexical complexity, pedagogical calibration, or real provider compliance. A1 versus C1 generated fixtures are not claimed as an independently calibrated language benchmark.

## Executable matrix and materials

Seed: `16162026`. Ten distinct material fixtures, each with a SHA-256 in the JSON matrix. All are synthetic and independent of Daily Testing or any real Student. A common preparation/notes theme supplies explicit control facts; this is a deliberate fixture limitation, not evidence of unlimited topic generalization.

| Material category | Levels | Skills |
|---|---|---|
| daily routines | A1-C2 | Reading, Listening, Writing, Speaking |
| past events | A1-C2 | Reading, Listening, Writing, Speaking |
| descriptive writing | A1-C2 | Reading, Listening, Writing, Speaking |
| environment | A1-C2 | Reading, Listening, Writing, Speaking |
| academic subjects | A1-C2 | Reading, Listening, Writing, Speaking |
| business communication | A1-C2 | Reading, Listening, Writing, Speaking |
| procedures | A1-C2 | Reading, Listening, Writing, Speaking |
| grammar lessons | A1-C2 | Reading, Listening, Writing, Speaking |
| dialogue roleplay | A1-C2 | Reading, Listening, Writing, Speaking |
| mixed lists tables | A1-C2 | Reading, Listening, Writing, Speaking |

- Generation/evaluation matrix: **240 cells**, A1-C2 × ten materials × four skills, using actual production generators with explicit mocked responses/verdicts.
- Writing-specific matrix: **420 cells**, six levels × ten materials × seven branches (no issue, local correction, five developmental focuses).
- New backend methods: **756**; controls include adversarial groups/subtests, so this is not a count of unique provider outputs.
- Source selectors: **45 cells** across 15 source shapes at B1: {'PASS': 33, 'EXPECTED_REJECTION': 8, 'FAIL': 0, 'BLOCKED': 0, 'NOT_TESTED': 4}. These are selector outcomes, not successful exercise generation for every edge PDF. The JSON separately enumerates **315 NOT_TESTED** combinations in the wider six-level × 15-source-shape × four-skill edge space.
- Speaking mode extension: 30 level/mode cells plus four boundary tests. Context explanation is additionally covered in the 240-cell matrix.
- Frontend: 48 historical-level/review cases and 16 repeated-use cases added.

All candidate source references come from the actual selected catalog. Synthetic objective semantic verdicts are explicit oracles, not inferred approval of real-provider output. A sequence-control reference was corrected during test authoring to cite the sentence containing review/notes/before, rather than an unrelated earlier occurrence of before. No production validator was weakened.

## Writing v2 acceptance matrix

| Mode | Cells | Technical passes |
|---|---:|---:|
| NO_ISSUE | 60 | 60 |
| LOCAL_CORRECTION | 60 | 60 |
| DEVELOPMENTAL_FEEDBACK | 300 | 300 |

Strict exact quotation, reconstruction, operation/explanation/example safeguards remain unchanged. Unsupported past-tense and unlisted auxiliary operations remain safe rejections, not silently supported corrections. Developmental Content/Organization/Vocabulary rows reject model-authored factual corrections, fabricated quotes and invalid focuses. Grammar cannot use developmental mode. Contradictory NO_ISSUE plus developmental fields is rejected, but G3 demonstrates that a model can still omit an actual weakness entirely.

Existing v1 reader preservation, v2 serialization, actual mocked FastAPI completion and review retrieval, conditional completion filters, invalid-evaluation no-persistence, and real React Result/PracticeDetail rendering are included. Hypothetical examples remain labelled as not the Student's statement. No migration or reinterpretation of old fields occurred.

## Source/PDF edges and authorization

Text source cases cover short/long text, multiple-page separators, narrative, dialogue, dense academic prose, tables/lists, duplicate headings, repeated text, incomplete dialogue, missing antecedent context, sparse/empty text, punctuation and Unicode. Actual in-memory pypdf cases cover three pages, blank and image-only PDFs without OCR, invalid/corrupt bytes, private service-download extraction, exactly 20 MB and 20 MB + 1. Source-quality edge tests are B1 risk-based, not all six-level × edge combinations.

The upload endpoint's existing 20 MB limit and extraction constant remain unchanged. Unauthorized enrollment/access checks, denial before PDF/provider calls, backend private download instead of public HTTP, answer-key hiding, ownership and payment-proof boundaries are exercised by existing security suites. Live PostgreSQL/Storage policies were not contacted or re-verified. No OCR or dependencies were introduced.

Four source-quality outcomes remain NOT_TESTED at the full suitability boundary: Speaking accepts the incomplete-dialogue fragment locally; Reading and Speaking accept the missing-context fragment locally; Reading accepts the sparse fragment locally. Exact bounded selection alone does not prove these can yield valid exercises. Their downstream semantic sufficiency was not certified or repaired; they require focused acceptance review before any broad source-quality claim.

## Speaking, retries and media

Personal SELF_CONTAINED reflection, source-grounded explanation, scenario roleplay, dialogue response, source-personal comparison and oral summary are exercised with synthetic sources. One to four IDs remain permitted; five+, unknown IDs, IDs outside the current offered set, oversized required spans and incompatible modes reject. Exact contiguous context, 1200-character limit, antecedent expansion, multiple/no feasible windows and no evidence-dropping are covered by the new and existing tests.

An explicit UNANSWERABLE mock remains rejected after the bounded alternative. The earlier real SELF_CONTAINED/UNANSWERABLE behavior is **not declared resolved**. Mock positives are not evidence that a real task is answerable. STT receipt/transcript authority, four evaluation criteria, score calculation, no acoustic grading and ownership remain unchanged.

Existing Listening tests cover real local MP3 codecs, ordered speaker turns, cache admission/integrity, bounded workers, successful-segment reuse, transport failure and absence of partial successful audio. No audible real playback, microphone recording, STT or provider TTS occurred.

## Repetition, metamorphic isolation and lifecycle

The actual React Exercise component is tested for each skill through partial → Stay → continue → complete → fresh complete; partial → Leave → fresh → Leave → fresh; failed evaluation → Stay → Leave without a result; and material/skill change then return with distinct action IDs. These are mocked UI transitions, not a real browser/Supabase campaign. Result and History are verified separately with actual components/routes.

Existing 206 four-skill tests plus four failure-boundary tests cover seeded generation/evaluation variants, retries and fail-closed semantic verdicts. Additional history-query tests exercise two synthetic identities × ten materials × four skills; generated foreign-material evidence is rejected. Existing lifecycle tests cover pending/completed/abandoned transitions, STT receipts, action recovery, CAS conflicts and no duplicate completion. The fresh flow retains no Resume behavior. No account level was changed: level transitions were simulated through mocked profile/session data only.

## Confirmed findings and minimum repair review

### G1 — FAIL

Unrelated Writing prompt accepted with a valid source quote. Reproduction: `test_generalization_writing_v2.ObservedGapTests.test_observed_unrelated_writing_prompt_with_real_quote_is_accepted` (PASS).

Minimum next review: Design a bounded Writing task-to-source grounding check; quote membership alone is insufficient. Do not add lexical exceptions for individual chapters.
### G2 — FAIL

Invented factual claim in root Writing feedback survives evaluation. Reproduction: `test_generalization_writing_v2.ObservedGapTests.test_observed_unrelated_root_factual_claim_survives_evaluation` (PASS).

Minimum next review: Review server-owned summaries or a separately authorized bounded claim-validation contract for all feedback fields. Preserve local operations and current budgets.
### G3 — FAIL

NO_ISSUE can omit a known task-coverage weakness when the provider does not report it. Reproduction: `test_generalization_writing_v2.ObservedGapTests.test_observed_no_issue_cannot_independently_detect_task_omission` (PASS).

Minimum next review: Review task-coverage evidence and quality assurance independently of mode schema; do not infer correctness from null issue or valid scores.
### G4 — FAIL

Writing developmental guidance is identical across A1-C2. Reproduction: `test_generalization_writing_v2.ObservedGapTests.test_observed_feedback_guidance_does_not_adapt_to_level` (PASS).

Minimum next review: Review authored level-aware developmental guidance without relaxing factual protections.
### G5 — FAIL

Provider can request 500 words while UI always shows 80-120 and enables submission from 20. Reproduction: `test_generalization_writing_v2.ObservedGapTests.test_observed_provider_word_target_can_contradict_fixed_ui_target` (PASS).

Minimum next review: Define one authoritative per-task word-count contract and consume it consistently. Do not invent CEFR word bands during this audit.
### G6 — FAIL

Metadata-only nonempty Writing source can be accepted. Reproduction: `test_generalization_writing_v2.ObservedGapTests.test_observed_metadata_only_writing_source_can_be_accepted` (PASS).

Minimum next review: Review a pre-provider Writing source-suitability gate, separately from exact quote membership.

These findings are not the former v1 schema blocker. No fixes were automatically applied. Source selectors for Reading and Listening and Speaking semantics were not changed.

## Full regression and tools

| Check | Result |
|---|---|
| Backend complete canonical unittest discovery | 2422 run; 0 failures; 0 errors; 0 skips; 94 modules |
| Frontend complete unfiltered Vitest | 580/580 passed; 43 files; 0 failures; 0 skipped |
| Requested pytest runner | BLOCKED — module not installed; command attempted, no dependency installed |
| TypeScript | exit 0 |
| Production build, temporary output | exit 0; existing large-bundle warning only |
| Python compile | 217 files; 0 errors |
| git diff --check | exit 0 |

Baseline was 1666 backend and 516 frontend/41 files. New cases increase totals; no existing test file was excluded. Backend execution details and unique test IDs are in `ulex-generalization-regression.json`; frontend test names/statuses are in `ulex-generalization-frontend.json`. External HTTP transports were blocked and existing diagnostic/doc outputs redirected to temporary locations. The production-preservation result is recorded separately in `ulex-generalization-preservation.json` after the last test.

Discovery accounting: 2422 successful backend executions correspond to **2409 unique IDs**. Thirteen pre-existing `test_generation_diagnostics.DiagnosticTests` methods are discovered twice because `test_reading_verifier_observability.py` imports that TestCase at module scope. This duplication also existed in the 1666 baseline; it was not removed or counted as new coverage. All 756 newly added backend methods have unique IDs. No tests were filtered to obtain green results.

Reproduction commands (existing dependencies only):

```powershell
cd backend
./.venv/Scripts/python.exe tests/generalization_offline_runner.py
cd ../frontend
node tests/generalization-offline-runner.cjs
cd ..
backend/.venv/Scripts/python.exe backend/tests/generalization_coverage.py
```

## Future real campaign — PLAN ONLY

Do not start until high-priority Writing findings have separate repair review, offline checks pass, accounts/material authorization and ledger budgets are approved. Use dedicated authorized A1, B1 and C1 accounts, not ad-hoc changes to real Student levels; later expand A2/B2/C2. Select three authorized materials spanning narrative, explanation and dialogue/workplace language. Use every skill. A first low-budget smoke gate must pass before the repeated campaign below; it is not additive authorization to exceed the following ceilings.

Nine level/material pairs × four skills = 36 cells. Per cell: at most three generations (one deliberately abandoned plus two completed), two evaluations. Keep the same backend process while alternating skills and preserve History. Real human recording is required for Speaking unless permitted task-relevant synthetic audio is separately approved. Confirm real audible Listening playback and desktop/mobile navigation, without claiming jsdom tests established those properties.

| Budget | Application requests | Maximum provider calls |
|---|---:|---:|
| Reading generation | 27 | 81 (two generation + one semantic batch maximum per request) |
| Listening generation | 27 | 81 (two generation + one semantic batch) |
| Writing generation | 27 | 81 (three maximum) |
| Speaking generation | 27 | 108 (two generation/verifier pairs) |
| Objective evaluations | 36 | 0 |
| Writing evaluations | 18 | 36 |
| Speaking evaluations | 18 | 72 |
| Speaking STT | 18 | 18 (SDK retries disabled) |
| Listening session audio | 27 | 675 conservative ceiling (24 dialogue turns + one transient retry; narrator ceiling is six chunks + one retry) |
| TOTAL | 225 | 1152 |

These are upper bounds, not targets. Successful cache reuse may lower calls but must not be assumed. Signing/history/leave requests add non-paid application IO and require separate ledger accounting. No pricing estimate or unlimited retry is authorized.

Use an external durable ledger outside the checkout, flushed before each request: campaign/case ID, pseudonymous account role and authorized level, material identifier/hash, action/session identifiers, request ordinal/type, reserved worst-case call budget, actual safe call counters, HTTP status, completion status and stop reason. Never store tokens, credentials, private answer text or provider bodies. Stop globally on first unexpected failure, inspect safe diagnostics, reproduce offline, and require separate authorization after any repair. A retry must consume its existing reserved budget; restarts must reload the ledger.

## Human review checklist for later real outputs

This is a test-review rubric, not a new production scoring rule. Reviewers record PASS/FAIL/UNCERTAIN and cite authorized evidence privately: source/task match; overall Main Idea scope; explicit Cause/Effect; inference clue and bounded conclusion; single supported objective answer; level expectations from the existing product descriptions; correct real Student quotation/correction; genuine developmental need and useful guidance; no invented facts/praise; clear hypothetical labels; Speaking answerability from the exact Student view; transcript faithfulness; real audio completeness/intelligibility and UI accessibility. An UNCERTAIN result requires review, not automatic semantic acceptance. Real Speaking evaluation remains transcript-only and must not acquire pronunciation/acoustic scores.

## Preservation and final status

No production modifications were made. All pre-existing unstaged/untracked work and ignored diagnostic evidence are compared to the pre-task hashes. Branch/HEAD and approved staged paths/content must remain unchanged. Approved index: 247 paths; SHA-256 `8a3820051c12b46ec10535ecf24f593222f7403ccca10472d992d2cadc545c48`. All new fixtures, tests, ledgers and this report remain unstaged. No commit, push, migration, schema/RLS change or deployment.

Final verified preservation: 2449 pre-existing files checked; 0 changed; 0 deleted; 1308 diagnostic-evidence files unchanged. Production unchanged: True. Branch `backup/reading-phase16f-stable`, HEAD `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a`, staged count 247 and staged SHA `8a3820051c12b46ec10535ecf24f593222f7403ccca10472d992d2cadc545c48` match the baseline. New-file inventory is in the preservation JSON.

The executable coverage is complete at its stated synthetic boundaries; universal material/answer coverage and real pedagogical reliability are not established. Acceptance review remains blocked by the reproduced high-priority Writing gaps, and pytest-specific execution remains unavailable in the unchanged environment.

ULex GENERALIZATION MATRIX BLOCKED — REVIEW REQUIRED
