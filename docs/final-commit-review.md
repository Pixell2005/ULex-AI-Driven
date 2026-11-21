# ULex final commit review

**Safe to proceed to explicit staging after separate authorization. No staging command was executed.**

## Current branch, HEAD and inventory

- Branch: `backup/reading-phase16f-stable`.
- HEAD: `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a` (`258e73b`), unchanged.
- Expanded status at start: **749 entries**, matching all paths in `final-stabilization-stage-classification.json` and `final-stabilization-git-status-after.txt`.
- Final expanded status including this document and the staging plan: **751 entries**: 46 modified tracked files and 705 untracked files. Default directory-collapsed `git status --short` has 750 entries.
- Index: **empty**. No deleted tracked file is awaiting staging.
- Current production hashes match the final stabilization evidence: all **175 current files**, with the same four allowed modifications/two removals relative to its 177-file baseline. No source, test, existing doc or configuration changed during this review.

The authoritative report, path classifications, status snapshot, production patch and preservation manifest were read and reconciled against the current working tree. This review creates only `docs/final-commit-staging-plan.md` and `docs/final-commit-review.md`.

## Candidate and exclusion decision

| Group | Paths | Decision |
| --- | ---: | --- |
| A — production/config | 31 | Include every approved current production/config path from the classification, including `.gitignore`, bounded Listening TTS reuse and accepted four-skill integration. |
| B — tests/support | 88 | Include every approved durable regression test, synthetic fixture and support adapter, including test-only runtime identity. |
| C — durable docs/evidence | 128 | Include 125 selected prior C paths, one explicitly corrected D snapshot, and these two requested review documents. Exact paths and commands are in the staging plan. |
| D — visible files excluded | 504 | Keep 389 original D paths and 115 conservatively omitted older C artifacts out of staging. Preserve all locally. |
| E — ignored secrets/private files | Excluded | Keep local environments, test credentials, private captures, rotation journal and live target locators outside staging. |

The proposed set is **247 exact files**. All 46 tracked modifications are included in A/B. No ignored file, generated run log, build output or dependency cache is proposed. No blanket docs/backend/frontend staging is proposed.

One classification correction is deliberate: `docs/speaking-score-parser-entry.py`, previously placed in D by a filename heuristic, is a required original source snapshot. `backend/tests/test_speaking_score_contract.py:156` reads it to compare unaffected parser functions and exercise historical score behavior. It has been reviewed and is explicitly proposed in C. No automatic staging or change to the authoritative classification JSON occurred. The remaining D references discovered in test/operator code are outputs, not required fixture inputs. Ten referenced inputs already tracked at HEAD do not need staging entries.

No Supabase/Edge/migration path currently differs from HEAD; canonical migrations 001–009 and existing auth/database integration remain tracked. No migration or live data operation is part of this commit preparation.

## Intentional removals

Both temporary production paths remain absent:

- `backend/app/routes/speaking_runtime_identity.py`
- `backend/app/core/speaking_runtime_identity.py`

`git ls-files --` returns no tracked entry for either path. They were untracked temporary implementation files, so there is **nothing to stage as a deletion**. The staging sequence checks their absence and does not issue an invalid removal command. `backend/app/main.py` already matches HEAD after removal of the temporary hook. The production endpoint must not be restored; equivalent identity support is included under tests.

## Candidate secret review

No actual secret/private locator was identified in proposed candidates. Checks covered local environment filenames, OpenAI key forms, Supabase secret/service-role forms, private-key literals, Bearer credentials, JWTs, passwords/credential-field assignments, recovery-token URLs and Storage object locators. No secret values were printed.

Seven reviewed literal matches were benign: an intentionally invalid redaction-test JWT, short non-JWT mocked-authentication values and fixture/documentation Storage URLs or templates. The quoted credential-field pass found 12 placeholder/dynamic expressions and 5 short synthetic test values, with zero unresolved credential literals. All selected source snapshots and final report/manifest files were included in the review, not just executable production source.

The existing ignored boundaries confirmed by filename/ignore metadata are `backend/.env`, `frontend/.env`, `.ulex-test-accounts.env`, `frontend/tests/.phase16e2a-targets.json`, `backend/.phase16e2a-rotation.json` and `backend/.diagnostics/private/`. Contents were not printed or proposed for staging. Zero non-example environment files are tracked; zero files are staged. This review does not certify all historical Git objects or inspect private ignored capture contents.

## Regression evidence and behavior preservation

Use the completed final stabilization evidence: **1,371 backend tests passed**, **468 frontend tests across 38 files passed**, TypeScript/build/compile/diff checks passed. No provider call or live database acceptance was repeated, and no new test run was needed for this read-only content/path review. The supplied real Reading/Writing/Speaking/Listening acceptance remains authoritative. No behavior, UI, routing, auth, schema, policy, scoring, prompt, cache or test expectation was changed here.

## Explicit proposed staging sequence

The same complete exact-path sequence appears in `final-commit-staging-plan.md`, together with every excluded path. It is reproduced below for review only; it has **not** been executed. Obtain staging authorization separately, retain this HEAD/branch, and stop if candidates drift.

```powershell
Set-Location -LiteralPath 'D:\daniel\Semester 7\Skripsi 2\ULex'
if ((git branch --show-current) -ne 'backup/reading-phase16f-stable') { throw 'Unexpected branch; stop.' }
if ((git rev-parse HEAD) -ne '258e73bb57575b088ecc2f1deb1b3bf7347a6b9a') { throw 'HEAD changed; repeat review.' }
if (git diff --cached --name-only) { throw 'Index is no longer empty; review existing staged paths first.' }

# Preserve intentional absence. No deletion is currently stageable: both paths were untracked.
if (Test-Path -LiteralPath 'backend/app/routes/speaking_runtime_identity.py') { throw 'Removed debug route reappeared; stop.' }
if (Test-Path -LiteralPath 'backend/app/core/speaking_runtime_identity.py') { throw 'Removed runtime helper reappeared; stop.' }

# GROUP A: approved production/configuration
git add -- `
  '.gitignore' `
  'backend/app/core/deep_generation_diagnostics.py' `
  'backend/app/core/evaluation_diagnostics.py' `
  'backend/app/core/generation_diagnostics.py' `
  'backend/app/core/listening_tts_diagnostics.py' `
  'backend/app/core/outbound_transport_diagnostics.py' `
  'backend/app/core/speaking_lifecycle_diagnostics.py' `
  'backend/app/core/writing_evaluation_diagnostics.py' `
  'backend/app/routes/ai.py' `
  'backend/app/routes/evaluate.py' `
  'backend/app/routes/speaking_pending.py' `
  'backend/app/routes/transcribe.py' `
  'backend/app/services/grounding.py' `
  'backend/app/services/learning_review.py' `
  'backend/app/services/listening_audio.py' `
  'backend/app/services/openai_service.py' `
  'backend/app/services/speaking_feedback.py' `
  'backend/app/services/speaking_generation.py' `
  'backend/app/services/speaking_lifecycle.py' `
  'backend/app/services/speaking_semantics.py' `
  'backend/app/services/speaking_source.py' `
  'backend/app/services/speaking_state.py' `
  'backend/app/services/speaking_task.py' `
  'backend/app/services/speaking_viability.py' `
  'backend/app/services/supabase_service.py' `
  'frontend/src/components/LearningReview.tsx' `
  'frontend/src/components/PracticeLeaveGuard.tsx' `
  'frontend/src/components/SpeakingPracticeChoice.tsx' `
  'frontend/src/lib/speaking-pending.ts' `
  'frontend/src/pages/student/Exercise.tsx' `
  'frontend/src/pages/student/GeneratePractice.tsx'
if ($LASTEXITCODE -ne 0) { throw 'Group A staging failed; inspect the index.' }

# GROUP B: durable tests and test support
git add -- `
  'backend/tests/feedback_calibration_test_support.py' `
  'backend/tests/feedback_faithful_test_support.py' `
  'backend/tests/feedback_invented_test_support.py' `
  'backend/tests/feedback_verdict_diag_test_support.py' `
  'backend/tests/final_stabilization_test_support.py' `
  'backend/tests/generate_back_test_support.py' `
  'backend/tests/outbound_test_support.py' `
  'backend/tests/speaking_lifecycle_test_support.py' `
  'backend/tests/speaking_quote_test_support.py' `
  'backend/tests/speaking_repeat_test_support.py' `
  'backend/tests/speaking_runtime_identity_test_support.py' `
  'backend/tests/speaking_test_support.py' `
  'backend/tests/speaking_text_test_support.py' `
  'backend/tests/speaking_visible_test_support.py' `
  'backend/tests/test_deep_generation_diagnostics.py' `
  'backend/tests/test_final_stabilization.py' `
  'backend/tests/test_listening_audio.py' `
  'backend/tests/test_listening_concurrency.py' `
  'backend/tests/test_listening_l4.py' `
  'backend/tests/test_listening_provider_diagnostics.py' `
  'backend/tests/test_listening_retry.py' `
  'backend/tests/test_listening_segment_reuse.py' `
  'backend/tests/test_listening_tts_502.py' `
  'backend/tests/test_outbound_transport.py' `
  'backend/tests/test_phase16_security.py' `
  'backend/tests/test_phase16e2a_security.py' `
  'backend/tests/test_practice_leave.py' `
  'backend/tests/test_practice_recovery.py' `
  'backend/tests/test_speaking_anchor_compaction.py' `
  'backend/tests/test_speaking_evaluation_422.py' `
  'backend/tests/test_speaking_feedback_contract.py' `
  'backend/tests/test_speaking_feedback_schema.py' `
  'backend/tests/test_speaking_feedback_verdict_diagnostics.py' `
  'backend/tests/test_speaking_feedback_verifier.py' `
  'backend/tests/test_speaking_invented_error.py' `
  'backend/tests/test_speaking_lifecycle.py' `
  'backend/tests/test_speaking_material_variety.py' `
  'backend/tests/test_speaking_pending.py' `
  'backend/tests/test_speaking_quote.py' `
  'backend/tests/test_speaking_repeat.py' `
  'backend/tests/test_speaking_runtime_identity.py' `
  'backend/tests/test_speaking_s2.py' `
  'backend/tests/test_speaking_s3.py' `
  'backend/tests/test_speaking_s4.py' `
  'backend/tests/test_speaking_s5_diagnostics.py' `
  'backend/tests/test_speaking_score_calibration.py' `
  'backend/tests/test_speaking_score_contract.py' `
  'backend/tests/test_speaking_score_runtime.py' `
  'backend/tests/test_speaking_start_new.py' `
  'backend/tests/test_speaking_task_diagnostics.py' `
  'backend/tests/test_speaking_task_recovery.py' `
  'backend/tests/test_speaking_text.py' `
  'backend/tests/test_speaking_transcript_faithfulness.py' `
  'backend/tests/test_speaking_transcription_fix.py' `
  'backend/tests/test_speaking_verifier_hardening.py' `
  'backend/tests/test_speaking_visible_context.py' `
  'backend/tests/test_writing_branch_diagnostics.py' `
  'backend/tests/test_writing_contract.py' `
  'backend/tests/test_writing_diagnostics.py' `
  'backend/tests/test_writing_morphology.py' `
  'backend/tests/test_writing_relation.py' `
  'backend/tests/tts_concurrent_test_support.py' `
  'backend/tests/tts_provider_test_support.py' `
  'backend/tests/tts_retry_test_support.py' `
  'backend/tests/tts_reuse_test_support.py' `
  'backend/tests/writing_branch_test_support.py' `
  'backend/tests/writing_contract_test_support.py' `
  'backend/tests/writing_diag_test_support.py' `
  'backend/tests/writing_morphology_test_support.py' `
  'backend/tests/writing_relation_test_support.py' `
  'frontend/tests/account-missing-level.test.tsx' `
  'frontend/tests/final-stabilization.test.tsx' `
  'frontend/tests/generate-practice-back.test.tsx' `
  'frontend/tests/phase16e1-audit.test.tsx' `
  'frontend/tests/phase16e2b-generation.test.tsx' `
  'frontend/tests/phase16e2c-practice.test.tsx' `
  'frontend/tests/phase16f1-exercise.test.tsx' `
  'frontend/tests/practice-leave.test.tsx' `
  'frontend/tests/practice-recovery-sequential.test.tsx' `
  'frontend/tests/regression-fixtures/BeforeExercise.tsx' `
  'frontend/tests/regression-fixtures/BeforeLeaveGuard.tsx' `
  'frontend/tests/speaking-lifecycle.test.tsx' `
  'frontend/tests/speaking-pending-api.test.tsx' `
  'frontend/tests/speaking-pending.test.tsx' `
  'frontend/tests/speaking-s1.test.tsx' `
  'frontend/tests/speaking-s2-flow.test.tsx' `
  'frontend/tests/speaking-start-new-wire.test.tsx' `
  'frontend/tests/speaking-visible-context.test.tsx'
if ($LASTEXITCODE -ne 0) { throw 'Group B staging failed; inspect the index.' }

# GROUP C: selected durable evidence and the two requested review documents
git add -- `
  'docs/feedback-calibration-approved-hashes.json' `
  'docs/feedback-calibration-baseline.json' `
  'docs/feedback-calibration-before-speaking_feedback.py.txt' `
  'docs/feedback-calibration-before-speaking_semantics.py.txt' `
  'docs/feedback-faithful-approved-hashes.json' `
  'docs/feedback-faithful-baseline.json' `
  'docs/feedback-faithful-before-speaking_feedback.py.txt' `
  'docs/feedback-faithful-before-speaking_semantics.py.txt' `
  'docs/feedback-invented-approved-hashes.json' `
  'docs/feedback-invented-baseline.json' `
  'docs/feedback-invented-before-speaking_feedback.py.txt' `
  'docs/feedback-invented-identity-expected.json' `
  'docs/feedback-verdict-diag-approved-hashes.json' `
  'docs/feedback-verdict-diag-baseline.json' `
  'docs/feedback-verdict-diag-before-evaluation_diagnostics.py.txt' `
  'docs/feedback-verdict-diag-before-speaking_semantics.py.txt' `
  'docs/final-commit-review.md' `
  'docs/final-commit-staging-plan.md' `
  'docs/final-stabilization-approved-hashes.json' `
  'docs/final-stabilization-backend-check.py' `
  'docs/final-stabilization-baseline.json' `
  'docs/final-stabilization-before-.gitignore.txt' `
  'docs/final-stabilization-before-backend__app__core__deep_generation_diagnostics.py.txt' `
  'docs/final-stabilization-before-backend__app__core__speaking_runtime_identity.py.txt' `
  'docs/final-stabilization-before-backend__app__main.py.txt' `
  'docs/final-stabilization-before-backend__app__routes__speaking_runtime_identity.py.txt' `
  'docs/final-stabilization-before-frontend__src__components__LearningReview.tsx.txt' `
  'docs/final-stabilization-before-frontend__src__pages__student__Exercise.tsx.txt' `
  'docs/final-stabilization-git-status-after.txt' `
  'docs/final-stabilization-git-status-before.txt' `
  'docs/final-stabilization-inventory-check.py' `
  'docs/final-stabilization-inventory.json' `
  'docs/final-stabilization-offline.cjs' `
  'docs/final-stabilization-preservation.json' `
  'docs/final-stabilization-production.patch' `
  'docs/final-stabilization-report.md' `
  'docs/final-stabilization-route-audit.json' `
  'docs/final-stabilization-stage-classification.json' `
  'docs/final-stabilization-static-scan.json' `
  'docs/generate-back-baseline.json' `
  'docs/generate-back-before-GeneratePractice.tsx.txt' `
  'docs/listening-context-baseline.json' `
  'docs/listening-l1-baseline.json' `
  'docs/listening-l2-baseline.json' `
  'docs/listening-l3-baseline.json' `
  'docs/listening-l4-baseline.json' `
  'docs/listening-tts-successful-segment-reuse.md' `
  'docs/listening-tts502-baseline.json' `
  'docs/outbound-transport-allowlist.json' `
  'docs/outbound-transport-baseline.json' `
  'docs/outbound-transport-before-supabase_service.py.txt' `
  'docs/practice-leave-allowlist.json' `
  'docs/practice-leave-baseline.json' `
  'docs/practice-leave-regression-recovery.md' `
  'docs/practice-recovery-allowlist.json' `
  'docs/practice-recovery-baseline.json' `
  'docs/reading-passage-suitability-baseline.json' `
  'docs/reading-passage-variety-baseline.json' `
  'docs/reading-reference-cardinality-baseline.json' `
  'docs/reading-semantic-review-baseline.json' `
  'docs/reading-semantic-review-meaning-baseline.json' `
  'docs/reading-semantic-review-observability-baseline.json' `
  'docs/reading-semantic-verifier-observability-baseline.json' `
  'docs/reliability-baseline.json' `
  'docs/reliability-preservation-evidence.json' `
  'docs/speaking-evaluation-422-baseline.json' `
  'docs/speaking-feedback-contract-baseline.json' `
  'docs/speaking-feedback-invented-error-fix.md' `
  'docs/speaking-feedback-schema-baseline.json' `
  'docs/speaking-feedback-verifier-baseline.json' `
  'docs/speaking-lifecycle-baseline.json' `
  'docs/speaking-material-variety-context-completeness.md' `
  'docs/speaking-pending-baseline.json' `
  'docs/speaking-pending-session-recovery.md' `
  'docs/speaking-quote-approved-hashes.json' `
  'docs/speaking-quote-baseline.json' `
  'docs/speaking-quote-before-speaking_feedback.py.txt' `
  'docs/speaking-repeat-approved-hashes.json' `
  'docs/speaking-repeat-baseline.json' `
  'docs/speaking-repeat-before-speaking_generation.py.txt' `
  'docs/speaking-repeat-before-speaking_semantics.py.txt' `
  'docs/speaking-s1-baseline.json' `
  'docs/speaking-s2-baseline.json' `
  'docs/speaking-s3-baseline.json' `
  'docs/speaking-s4-baseline.json' `
  'docs/speaking-s5-diagnostics-baseline.json' `
  'docs/speaking-score-baseline.json' `
  'docs/speaking-score-parser-entry.py' `
  'docs/speaking-text-approved-hashes.json' `
  'docs/speaking-text-baseline.json' `
  'docs/speaking-text-before-evaluation_diagnostics.py.txt' `
  'docs/speaking-text-before-learning_review.py.txt' `
  'docs/speaking-text-before-speaking_feedback.py.txt' `
  'docs/speaking-worker-identity-baseline.json' `
  'docs/speaking-worker-identity-expected.json' `
  'docs/speaking-worker-identity-expected.py' `
  'docs/tts-concurrent-approved-hashes.json' `
  'docs/tts-concurrent-baseline.json' `
  'docs/tts-concurrent-before-listening_audio.py.txt' `
  'docs/tts-provider-approved-hashes.json' `
  'docs/tts-provider-baseline.json' `
  'docs/tts-provider-before-listening_audio.py.txt' `
  'docs/tts-provider-before-listening_tts_diagnostics.py.txt' `
  'docs/tts-retry-approved-hashes.json' `
  'docs/tts-retry-baseline.json' `
  'docs/tts-retry-before-listening_audio.py.txt' `
  'docs/tts-retry-before-listening_tts_diagnostics.py.txt' `
  'docs/tts-reuse-approved-hashes.json' `
  'docs/tts-reuse-baseline.json' `
  'docs/tts-reuse-before-listening_audio.py.txt' `
  'docs/writing-branch-approved-hashes.json' `
  'docs/writing-branch-baseline.json' `
  'docs/writing-branch-before-grounding.py.txt' `
  'docs/writing-branch-before-writing_evaluation_diagnostics.py.txt' `
  'docs/writing-contract-approved-hashes.json' `
  'docs/writing-contract-baseline.json' `
  'docs/writing-contract-before-openai_service.py.txt' `
  'docs/writing-correction-relation-fix.md' `
  'docs/writing-diag-approved-hashes.json' `
  'docs/writing-diag-baseline.json' `
  'docs/writing-diag-before-openai_service.py.txt' `
  'docs/writing-grounding-morphology-fix.md' `
  'docs/writing-morphology-approved-hashes.json' `
  'docs/writing-morphology-baseline.json' `
  'docs/writing-morphology-before-grounding.py.txt' `
  'docs/writing-relation-approved-hashes.json' `
  'docs/writing-relation-baseline.json' `
  'docs/writing-relation-before-openai_service.py.txt'
if ($LASTEXITCODE -ne 0) { throw 'Group C staging failed; inspect the index.' }
```

## Verification commands AFTER staging

```powershell
git diff --cached --stat
git diff --cached --check
git diff --cached --name-status
```

Expected staged set: precisely 247 A/B/C paths, no runtime/secret/operator file and no whitespace error. Inspect the staged content before authorizing any commit. A failed explicit add may leave a partial index; inspect it rather than automatically resetting it.

## Proposed commit message and next step

`feat: complete ULex four-skill AI practice stabilization`

Review the explicit staging plan and authorize staging separately. No commit, push, deployment, migration, provider call, database mutation, new feature work, reset, clean or `git add` execution occurred. No staging blocker remains for the reviewed exact paths; the large accumulated commit still warrants manual review of its staged content.

ULex FINAL COMMIT REVIEW COMPLETE — SAFE TO STAGE EXPLICIT PATHS
