# ULex explicit final staging plan

Review only. **None of the commands below was executed.** No commit, push, deployment, migration, provider call or database mutation is authorized by this plan.

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a`. The index was empty. The authoritative stabilization artifacts and all 749 expanded status entries matched at review start. Creating the two requested review documents makes the final expanded count **751** (46 modified tracked files, 705 untracked files); the default directory-collapsed short status has 750 entries.

Proposed staging: **247 exact file paths**: A=31, B=88, C=128. **504 existing visible paths are excluded**; ignored runtime/private files are excluded in addition. No broad directory staging or wildcards are used.

## Selection and test dependency review

A and B include every current path from their authoritative classifications. All tracked modifications are covered by A/B. There are no changed Supabase/migration files to add: the canonical database/Edge/Auth integration through migrations 001–009 is already tracked and unchanged. `backend/app/main.py` also matches HEAD after debug-hook removal, so it needs no staging entry.

C is deliberately narrower than the prior 240-file review bucket: 125 existing C entries are selected as test/test-support dependencies or durable final implementation evidence, and 115 are left out. The two requested documents are new C additions. One original D entry is **explicitly reclassified**, not silently swept into staging: `docs/speaking-score-parser-entry.py` is an original parser source snapshot read and executed by `backend/tests/test_speaking_score_contract.py:156`. It is required regression input, has been reviewed, and contains no private capture/credential. This corrects the earlier heuristic classification without editing that historical classification file. No other D/E path is proposed for staging.

Literal docs references and dynamic `*-before-` snapshot prefixes were checked across backend/frontend tests and support. Ten referenced docs inputs outside current status are already tracked, not missing from this proposal. The other D references are generated outputs or historical live-operator outputs and remain excluded. Original manifests/snapshots are retained; no existing documentation or test file was edited.

## GROUP A — production/configuration (31 paths)

- `.gitignore`
- `backend/app/core/deep_generation_diagnostics.py`
- `backend/app/core/evaluation_diagnostics.py`
- `backend/app/core/generation_diagnostics.py`
- `backend/app/core/listening_tts_diagnostics.py`
- `backend/app/core/outbound_transport_diagnostics.py`
- `backend/app/core/speaking_lifecycle_diagnostics.py`
- `backend/app/core/writing_evaluation_diagnostics.py`
- `backend/app/routes/ai.py`
- `backend/app/routes/evaluate.py`
- `backend/app/routes/speaking_pending.py`
- `backend/app/routes/transcribe.py`
- `backend/app/services/grounding.py`
- `backend/app/services/learning_review.py`
- `backend/app/services/listening_audio.py`
- `backend/app/services/openai_service.py`
- `backend/app/services/speaking_feedback.py`
- `backend/app/services/speaking_generation.py`
- `backend/app/services/speaking_lifecycle.py`
- `backend/app/services/speaking_semantics.py`
- `backend/app/services/speaking_source.py`
- `backend/app/services/speaking_state.py`
- `backend/app/services/speaking_task.py`
- `backend/app/services/speaking_viability.py`
- `backend/app/services/supabase_service.py`
- `frontend/src/components/LearningReview.tsx`
- `frontend/src/components/PracticeLeaveGuard.tsx`
- `frontend/src/components/SpeakingPracticeChoice.tsx`
- `frontend/src/lib/speaking-pending.ts`
- `frontend/src/pages/student/Exercise.tsx`
- `frontend/src/pages/student/GeneratePractice.tsx`

## GROUP B — tests/test support (88 paths)

- `backend/tests/feedback_calibration_test_support.py`
- `backend/tests/feedback_faithful_test_support.py`
- `backend/tests/feedback_invented_test_support.py`
- `backend/tests/feedback_verdict_diag_test_support.py`
- `backend/tests/final_stabilization_test_support.py`
- `backend/tests/generate_back_test_support.py`
- `backend/tests/outbound_test_support.py`
- `backend/tests/speaking_lifecycle_test_support.py`
- `backend/tests/speaking_quote_test_support.py`
- `backend/tests/speaking_repeat_test_support.py`
- `backend/tests/speaking_runtime_identity_test_support.py`
- `backend/tests/speaking_test_support.py`
- `backend/tests/speaking_text_test_support.py`
- `backend/tests/speaking_visible_test_support.py`
- `backend/tests/test_deep_generation_diagnostics.py`
- `backend/tests/test_final_stabilization.py`
- `backend/tests/test_listening_audio.py`
- `backend/tests/test_listening_concurrency.py`
- `backend/tests/test_listening_l4.py`
- `backend/tests/test_listening_provider_diagnostics.py`
- `backend/tests/test_listening_retry.py`
- `backend/tests/test_listening_segment_reuse.py`
- `backend/tests/test_listening_tts_502.py`
- `backend/tests/test_outbound_transport.py`
- `backend/tests/test_phase16_security.py`
- `backend/tests/test_phase16e2a_security.py`
- `backend/tests/test_practice_leave.py`
- `backend/tests/test_practice_recovery.py`
- `backend/tests/test_speaking_anchor_compaction.py`
- `backend/tests/test_speaking_evaluation_422.py`
- `backend/tests/test_speaking_feedback_contract.py`
- `backend/tests/test_speaking_feedback_schema.py`
- `backend/tests/test_speaking_feedback_verdict_diagnostics.py`
- `backend/tests/test_speaking_feedback_verifier.py`
- `backend/tests/test_speaking_invented_error.py`
- `backend/tests/test_speaking_lifecycle.py`
- `backend/tests/test_speaking_material_variety.py`
- `backend/tests/test_speaking_pending.py`
- `backend/tests/test_speaking_quote.py`
- `backend/tests/test_speaking_repeat.py`
- `backend/tests/test_speaking_runtime_identity.py`
- `backend/tests/test_speaking_s2.py`
- `backend/tests/test_speaking_s3.py`
- `backend/tests/test_speaking_s4.py`
- `backend/tests/test_speaking_s5_diagnostics.py`
- `backend/tests/test_speaking_score_calibration.py`
- `backend/tests/test_speaking_score_contract.py`
- `backend/tests/test_speaking_score_runtime.py`
- `backend/tests/test_speaking_start_new.py`
- `backend/tests/test_speaking_task_diagnostics.py`
- `backend/tests/test_speaking_task_recovery.py`
- `backend/tests/test_speaking_text.py`
- `backend/tests/test_speaking_transcript_faithfulness.py`
- `backend/tests/test_speaking_transcription_fix.py`
- `backend/tests/test_speaking_verifier_hardening.py`
- `backend/tests/test_speaking_visible_context.py`
- `backend/tests/test_writing_branch_diagnostics.py`
- `backend/tests/test_writing_contract.py`
- `backend/tests/test_writing_diagnostics.py`
- `backend/tests/test_writing_morphology.py`
- `backend/tests/test_writing_relation.py`
- `backend/tests/tts_concurrent_test_support.py`
- `backend/tests/tts_provider_test_support.py`
- `backend/tests/tts_retry_test_support.py`
- `backend/tests/tts_reuse_test_support.py`
- `backend/tests/writing_branch_test_support.py`
- `backend/tests/writing_contract_test_support.py`
- `backend/tests/writing_diag_test_support.py`
- `backend/tests/writing_morphology_test_support.py`
- `backend/tests/writing_relation_test_support.py`
- `frontend/tests/account-missing-level.test.tsx`
- `frontend/tests/final-stabilization.test.tsx`
- `frontend/tests/generate-practice-back.test.tsx`
- `frontend/tests/phase16e1-audit.test.tsx`
- `frontend/tests/phase16e2b-generation.test.tsx`
- `frontend/tests/phase16e2c-practice.test.tsx`
- `frontend/tests/phase16f1-exercise.test.tsx`
- `frontend/tests/practice-leave.test.tsx`
- `frontend/tests/practice-recovery-sequential.test.tsx`
- `frontend/tests/regression-fixtures/BeforeExercise.tsx`
- `frontend/tests/regression-fixtures/BeforeLeaveGuard.tsx`
- `frontend/tests/speaking-lifecycle.test.tsx`
- `frontend/tests/speaking-pending-api.test.tsx`
- `frontend/tests/speaking-pending.test.tsx`
- `frontend/tests/speaking-s1.test.tsx`
- `frontend/tests/speaking-s2-flow.test.tsx`
- `frontend/tests/speaking-start-new-wire.test.tsx`
- `frontend/tests/speaking-visible-context.test.tsx`

## GROUP C — durable docs/evidence (128 paths)

These include required preservation snapshots/manifests, selected implementation reports, the authoritative final audit artifacts, reproducible offline check helpers and these two review documents. Source snapshots that describe the removed debug endpoint are historical `.txt` test inputs, not production modules or HTTP registrations.

- `docs/feedback-calibration-approved-hashes.json`
- `docs/feedback-calibration-baseline.json`
- `docs/feedback-calibration-before-speaking_feedback.py.txt`
- `docs/feedback-calibration-before-speaking_semantics.py.txt`
- `docs/feedback-faithful-approved-hashes.json`
- `docs/feedback-faithful-baseline.json`
- `docs/feedback-faithful-before-speaking_feedback.py.txt`
- `docs/feedback-faithful-before-speaking_semantics.py.txt`
- `docs/feedback-invented-approved-hashes.json`
- `docs/feedback-invented-baseline.json`
- `docs/feedback-invented-before-speaking_feedback.py.txt`
- `docs/feedback-invented-identity-expected.json`
- `docs/feedback-verdict-diag-approved-hashes.json`
- `docs/feedback-verdict-diag-baseline.json`
- `docs/feedback-verdict-diag-before-evaluation_diagnostics.py.txt`
- `docs/feedback-verdict-diag-before-speaking_semantics.py.txt`
- `docs/final-commit-review.md`
- `docs/final-commit-staging-plan.md`
- `docs/final-stabilization-approved-hashes.json`
- `docs/final-stabilization-backend-check.py`
- `docs/final-stabilization-baseline.json`
- `docs/final-stabilization-before-.gitignore.txt`
- `docs/final-stabilization-before-backend__app__core__deep_generation_diagnostics.py.txt`
- `docs/final-stabilization-before-backend__app__core__speaking_runtime_identity.py.txt`
- `docs/final-stabilization-before-backend__app__main.py.txt`
- `docs/final-stabilization-before-backend__app__routes__speaking_runtime_identity.py.txt`
- `docs/final-stabilization-before-frontend__src__components__LearningReview.tsx.txt`
- `docs/final-stabilization-before-frontend__src__pages__student__Exercise.tsx.txt`
- `docs/final-stabilization-git-status-after.txt`
- `docs/final-stabilization-git-status-before.txt`
- `docs/final-stabilization-inventory-check.py`
- `docs/final-stabilization-inventory.json`
- `docs/final-stabilization-offline.cjs`
- `docs/final-stabilization-preservation.json`
- `docs/final-stabilization-production.patch`
- `docs/final-stabilization-report.md`
- `docs/final-stabilization-route-audit.json`
- `docs/final-stabilization-stage-classification.json`
- `docs/final-stabilization-static-scan.json`
- `docs/generate-back-baseline.json`
- `docs/generate-back-before-GeneratePractice.tsx.txt`
- `docs/listening-context-baseline.json`
- `docs/listening-l1-baseline.json`
- `docs/listening-l2-baseline.json`
- `docs/listening-l3-baseline.json`
- `docs/listening-l4-baseline.json`
- `docs/listening-tts-successful-segment-reuse.md`
- `docs/listening-tts502-baseline.json`
- `docs/outbound-transport-allowlist.json`
- `docs/outbound-transport-baseline.json`
- `docs/outbound-transport-before-supabase_service.py.txt`
- `docs/practice-leave-allowlist.json`
- `docs/practice-leave-baseline.json`
- `docs/practice-leave-regression-recovery.md`
- `docs/practice-recovery-allowlist.json`
- `docs/practice-recovery-baseline.json`
- `docs/reading-passage-suitability-baseline.json`
- `docs/reading-passage-variety-baseline.json`
- `docs/reading-reference-cardinality-baseline.json`
- `docs/reading-semantic-review-baseline.json`
- `docs/reading-semantic-review-meaning-baseline.json`
- `docs/reading-semantic-review-observability-baseline.json`
- `docs/reading-semantic-verifier-observability-baseline.json`
- `docs/reliability-baseline.json`
- `docs/reliability-preservation-evidence.json`
- `docs/speaking-evaluation-422-baseline.json`
- `docs/speaking-feedback-contract-baseline.json`
- `docs/speaking-feedback-invented-error-fix.md`
- `docs/speaking-feedback-schema-baseline.json`
- `docs/speaking-feedback-verifier-baseline.json`
- `docs/speaking-lifecycle-baseline.json`
- `docs/speaking-material-variety-context-completeness.md`
- `docs/speaking-pending-baseline.json`
- `docs/speaking-pending-session-recovery.md`
- `docs/speaking-quote-approved-hashes.json`
- `docs/speaking-quote-baseline.json`
- `docs/speaking-quote-before-speaking_feedback.py.txt`
- `docs/speaking-repeat-approved-hashes.json`
- `docs/speaking-repeat-baseline.json`
- `docs/speaking-repeat-before-speaking_generation.py.txt`
- `docs/speaking-repeat-before-speaking_semantics.py.txt`
- `docs/speaking-s1-baseline.json`
- `docs/speaking-s2-baseline.json`
- `docs/speaking-s3-baseline.json`
- `docs/speaking-s4-baseline.json`
- `docs/speaking-s5-diagnostics-baseline.json`
- `docs/speaking-score-baseline.json`
- `docs/speaking-score-parser-entry.py`
- `docs/speaking-text-approved-hashes.json`
- `docs/speaking-text-baseline.json`
- `docs/speaking-text-before-evaluation_diagnostics.py.txt`
- `docs/speaking-text-before-learning_review.py.txt`
- `docs/speaking-text-before-speaking_feedback.py.txt`
- `docs/speaking-worker-identity-baseline.json`
- `docs/speaking-worker-identity-expected.json`
- `docs/speaking-worker-identity-expected.py`
- `docs/tts-concurrent-approved-hashes.json`
- `docs/tts-concurrent-baseline.json`
- `docs/tts-concurrent-before-listening_audio.py.txt`
- `docs/tts-provider-approved-hashes.json`
- `docs/tts-provider-baseline.json`
- `docs/tts-provider-before-listening_audio.py.txt`
- `docs/tts-provider-before-listening_tts_diagnostics.py.txt`
- `docs/tts-retry-approved-hashes.json`
- `docs/tts-retry-baseline.json`
- `docs/tts-retry-before-listening_audio.py.txt`
- `docs/tts-retry-before-listening_tts_diagnostics.py.txt`
- `docs/tts-reuse-approved-hashes.json`
- `docs/tts-reuse-baseline.json`
- `docs/tts-reuse-before-listening_audio.py.txt`
- `docs/writing-branch-approved-hashes.json`
- `docs/writing-branch-baseline.json`
- `docs/writing-branch-before-grounding.py.txt`
- `docs/writing-branch-before-writing_evaluation_diagnostics.py.txt`
- `docs/writing-contract-approved-hashes.json`
- `docs/writing-contract-baseline.json`
- `docs/writing-contract-before-openai_service.py.txt`
- `docs/writing-correction-relation-fix.md`
- `docs/writing-diag-approved-hashes.json`
- `docs/writing-diag-baseline.json`
- `docs/writing-diag-before-openai_service.py.txt`
- `docs/writing-grounding-morphology-fix.md`
- `docs/writing-morphology-approved-hashes.json`
- `docs/writing-morphology-baseline.json`
- `docs/writing-morphology-before-grounding.py.txt`
- `docs/writing-relation-approved-hashes.json`
- `docs/writing-relation-baseline.json`
- `docs/writing-relation-before-openai_service.py.txt`

## GROUP D — explicitly excluded runtime/generated/operator artifacts

Do not stage these paths automatically. All files remain on disk.

### Original D paths kept excluded (389)

- `docs/admin-accounts-sql-evidence.json`
- `docs/critical-reliability-audit-evidence.json`
- `docs/critical-reliability-frontend-evidence.json`
- `docs/critical-reliability-live-read-evidence.json`
- `docs/critical-reliability-sql-evidence.json`
- `docs/dynamic-result-backend-check.py`
- `docs/dynamic-result-browser-check.mjs`
- `docs/dynamic-result-browser-evidence.json`
- `docs/dynamic-result-desktop.png`
- `docs/dynamic-result-evidence-redirect.cjs`
- `docs/dynamic-result-frontend-evidence.json`
- `docs/dynamic-result-mobile.png`
- `docs/feedback-calibration-backend-check.py`
- `docs/feedback-calibration-final-checks.json`
- `docs/feedback-calibration-production.patch`
- `docs/feedback-faithful-backend-check.py`
- `docs/feedback-faithful-final-checks.json`
- `docs/feedback-faithful-production.patch`
- `docs/feedback-invented-backend-check.py`
- `docs/feedback-invented-git-status-before.txt`
- `docs/feedback-invented-production.patch`
- `docs/feedback-verdict-diag-backend-check.py`
- `docs/feedback-verdict-diag-final-checks.json`
- `docs/feedback-verdict-diag-production.patch`
- `docs/generate-back-backend-check.py`
- `docs/generate-back-evidence-redirect.cjs`
- `docs/listening-context-backend-check.py`
- `docs/listening-context-checks.json`
- `docs/listening-context-evidence-redirect.cjs`
- `docs/listening-context-forensics.py`
- `docs/listening-context-real-structural-evidence.json`
- `docs/listening-l1-backend-check.py`
- `docs/listening-l1-checks.json`
- `docs/listening-l1-frontend-evidence.json`
- `docs/listening-l2-backend-check.py`
- `docs/listening-l2-checks.json`
- `docs/listening-l2-evidence-redirect.cjs`
- `docs/listening-l2-real-failure.json`
- `docs/listening-l2-sql-check.mjs`
- `docs/listening-l2-sql-evidence.json`
- `docs/listening-l2-structural-replay.json`
- `docs/listening-l2-structural-replay.py`
- `docs/listening-l3-backend-check.py`
- `docs/listening-l3-checks.json`
- `docs/listening-l3-evidence-redirect.cjs`
- `docs/listening-l4-backend-check.py`
- `docs/listening-l4-checks.json`
- `docs/listening-l4-checks.py`
- `docs/listening-l4-evidence-redirect.cjs`
- `docs/listening-l4-sql-check.mjs`
- `docs/listening-l4-sql-evidence.json`
- `docs/listening-tts502-backend-check.py`
- `docs/listening-tts502-checks.json`
- `docs/listening-tts502-evidence-redirect.cjs`
- `docs/listening-tts502-offline-after.json`
- `docs/listening-tts502-offline-before.json`
- `docs/listening-tts502-offline-probe.py`
- `docs/listening-tts502-sample-probe.py`
- `docs/listening-tts502-session-structure.json`
- `docs/manual-reading-422-backend-check.py`
- `docs/manual-reading-422-fix-backend-check.py`
- `docs/manual-reading-422-fix-checks.json`
- `docs/manual-reading-422-fix-checks.py`
- `docs/manual-reading-422-fix-evidence-redirect.cjs`
- `docs/manual-reading-422-fix-frontend-evidence.json`
- `docs/manual-reading-422-fix-sql-check.mjs`
- `docs/manual-reading-422-fix-sql-evidence.json`
- `docs/manual-reading-422-offline-evidence.json`
- `docs/manual-reading-422-offline.py`
- `docs/manual-reading-422-preserve.py`
- `docs/manual-reading-422-read-evidence.json`
- `docs/manual-reading-422-read.py`
- `docs/manual-reading-diagnostic-backend-check.py`
- `docs/manual-reading-diagnostic-checks.json`
- `docs/manual-reading-diagnostic-checks.py`
- `docs/manual-reading-diagnostic-evidence-redirect.cjs`
- `docs/manual-reading-diagnostic-frontend-evidence.json`
- `docs/manual-reading-diagnostic-preserve.py`
- `docs/manual-reading-diagnostic-sql-check.mjs`
- `docs/manual-reading-diagnostic-sql-evidence.json`
- `docs/outbound-transport-backend-check.py`
- `docs/outbound-transport-checks.json`
- `docs/outbound-transport-client-audit.json`
- `docs/outbound-transport-evidence-redirect.cjs`
- `docs/outbound-transport-production.patch`
- `docs/phase16f2-live-backend-check.py`
- `docs/phase16f2-live-backend-evidence.json`
- `docs/phase16f2-live-catalog-check.py`
- `docs/phase16f2-live-catalog-evidence.json`
- `docs/phase16f2-live-catalog.sql`
- `docs/phase16f2-live-diff-check.txt`
- `docs/phase16f2-live-evidence-redirect.cjs`
- `docs/phase16f2-live-frontend-evidence.json`
- `docs/phase16f2-live-sql-check.mjs`
- `docs/phase16f2-live-sql-evidence.json`
- `docs/phase16f2-sql-evidence.json`
- `docs/phase16f2b-audit-evidence.json`
- `docs/phase16f2b-checks.json`
- `docs/phase16f2b-diff-check.txt`
- `docs/phase16f2b-frontend-evidence.json`
- `docs/phase16f2b-git-status.txt`
- `docs/phase16f2b-live006-evidence.json`
- `docs/phase16f2b-sql-evidence.json`
- `docs/practice-leave-backend-check.py`
- `docs/practice-leave-checks.json`
- `docs/practice-leave-evidence-redirect.cjs`
- `docs/practice-recovery-backend-check.py`
- `docs/practice-recovery-checks.json`
- `docs/practice-recovery-evidence-redirect.cjs`
- `docs/practice-recovery-existing-metadata.json`
- `docs/practice-recovery-hunks.json`
- `docs/practice-recovery-production.patch`
- `docs/practice-recovery-sequence-evidence.json`
- `docs/reading-adaptive-layout-browser.json`
- `docs/reading-adaptive-layout-browser.mjs`
- `docs/reading-adaptive-layout-build.txt`
- `docs/reading-adaptive-layout-evidence-redirect.cjs`
- `docs/reading-adaptive-layout-frontend-evidence.json`
- `docs/reading-adaptive-layout-laptop.png`
- `docs/reading-adaptive-layout-mobile.png`
- `docs/reading-adaptive-layout-tests.txt`
- `docs/reading-adaptive-layout-typescript.txt`
- `docs/reading-calibration-after.json`
- `docs/reading-calibration-before.json`
- `docs/reading-calibration-matrix.py`
- `docs/reading-deep-diagnostic-backend-check.py`
- `docs/reading-deep-diagnostic-checks.json`
- `docs/reading-deep-diagnostic-checks.py`
- `docs/reading-deep-diagnostic-evidence-redirect.cjs`
- `docs/reading-deep-diagnostic-frontend-evidence.json`
- `docs/reading-deep-diagnostic-sql-check.mjs`
- `docs/reading-deep-diagnostic-sql-evidence.json`
- `docs/reading-evidence-reference-backend-check.py`
- `docs/reading-evidence-reference-checks.json`
- `docs/reading-evidence-reference-checks.py`
- `docs/reading-evidence-reference-evidence-redirect.cjs`
- `docs/reading-evidence-reference-frontend-evidence.json`
- `docs/reading-evidence-reference-head.txt`
- `docs/reading-evidence-reference-sql-check.mjs`
- `docs/reading-evidence-reference-sql-evidence.json`
- `docs/reading-evidence-reference-working-tree.txt`
- `docs/reading-final-deep-analysis-metadata.json`
- `docs/reading-final-deep-local-analysis.py`
- `docs/reading-grounding-calibration-backend-check.py`
- `docs/reading-grounding-calibration-checks.json`
- `docs/reading-grounding-calibration-checks.py`
- `docs/reading-grounding-calibration-evidence-redirect.cjs`
- `docs/reading-grounding-calibration-frontend-evidence.json`
- `docs/reading-grounding-calibration-sql-check.mjs`
- `docs/reading-grounding-calibration-sql-evidence.json`
- `docs/reading-isolation-backend-check.py`
- `docs/reading-isolation-evidence-redirect.cjs`
- `docs/reading-isolation-sql-check.mjs`
- `docs/reading-isolation-sql-evidence.json`
- `docs/reading-isolation-structural-replay.json`
- `docs/reading-isolation-structural-replay.py`
- `docs/reading-mixed-repair-backend-check.py`
- `docs/reading-mixed-repair-checks.json`
- `docs/reading-mixed-repair-checks.py`
- `docs/reading-mixed-repair-evidence-redirect.cjs`
- `docs/reading-mixed-repair-frontend-evidence.json`
- `docs/reading-mixed-repair-sql-check.mjs`
- `docs/reading-mixed-repair-sql-evidence.json`
- `docs/reading-passage-suitability-backend-check.py`
- `docs/reading-passage-suitability-checks.json`
- `docs/reading-passage-suitability-checks.py`
- `docs/reading-passage-suitability-evidence-redirect.cjs`
- `docs/reading-passage-suitability-frontend-evidence.json`
- `docs/reading-passage-suitability-offline.json`
- `docs/reading-passage-suitability-offline.py`
- `docs/reading-passage-suitability-sql-check.mjs`
- `docs/reading-passage-suitability-sql-evidence.json`
- `docs/reading-passage-variety-backend-check.py`
- `docs/reading-passage-variety-checks.json`
- `docs/reading-passage-variety-evidence-redirect.cjs`
- `docs/reading-passage-variety-frontend-evidence.json`
- `docs/reading-passage-variety-offline.json`
- `docs/reading-passage-variety-offline.py`
- `docs/reading-passage-variety-sql-check.mjs`
- `docs/reading-passage-variety-sql-evidence.json`
- `docs/reading-provenance-backend-check.py`
- `docs/reading-provenance-checks.json`
- `docs/reading-provenance-checks.py`
- `docs/reading-provenance-deep-analysis-metadata.json`
- `docs/reading-provenance-deep-local-analysis.py`
- `docs/reading-provenance-evidence-redirect.cjs`
- `docs/reading-provenance-frontend-evidence.json`
- `docs/reading-provenance-sql-check.mjs`
- `docs/reading-provenance-sql-evidence.json`
- `docs/reading-provider-contract-backend-check.py`
- `docs/reading-provider-contract-checks.json`
- `docs/reading-provider-contract-checks.py`
- `docs/reading-provider-contract-evidence-redirect.cjs`
- `docs/reading-provider-contract-frontend-evidence.json`
- `docs/reading-provider-contract-sql-check.mjs`
- `docs/reading-provider-contract-sql-evidence.json`
- `docs/reading-reference-cardinality-backend-check.py`
- `docs/reading-reference-cardinality-checks.json`
- `docs/reading-reference-cardinality-checks.py`
- `docs/reading-reference-cardinality-evidence-redirect.cjs`
- `docs/reading-reference-cardinality-frontend-evidence.json`
- `docs/reading-reference-cardinality-replay.json`
- `docs/reading-reference-cardinality-replay.py`
- `docs/reading-reference-cardinality-sql-check.mjs`
- `docs/reading-reference-cardinality-sql-evidence.json`
- `docs/reading-semantic-reason-contract-backend-check.py`
- `docs/reading-semantic-reason-contract-checks.json`
- `docs/reading-semantic-reason-contract-checks.py`
- `docs/reading-semantic-reason-contract-evidence-redirect.cjs`
- `docs/reading-semantic-reason-contract-frontend-evidence.json`
- `docs/reading-semantic-reason-contract-replay.json`
- `docs/reading-semantic-reason-contract-replay.py`
- `docs/reading-semantic-reason-contract-sql-check.mjs`
- `docs/reading-semantic-reason-contract-sql-evidence.json`
- `docs/reading-semantic-review-backend-check.py`
- `docs/reading-semantic-review-browser-evidence.json`
- `docs/reading-semantic-review-browser.mjs`
- `docs/reading-semantic-review-budget.json`
- `docs/reading-semantic-review-desktop.png`
- `docs/reading-semantic-review-evidence-redirect.cjs`
- `docs/reading-semantic-review-frontend-evidence.json`
- `docs/reading-semantic-review-meaning-backend-check.py`
- `docs/reading-semantic-review-meaning-check.py`
- `docs/reading-semantic-review-meaning-evidence-redirect.cjs`
- `docs/reading-semantic-review-meaning-parity-fixtures.json`
- `docs/reading-semantic-review-meaning-replay.json`
- `docs/reading-semantic-review-meaning-sql-evidence.json`
- `docs/reading-semantic-review-mobile.png`
- `docs/reading-semantic-review-observability-backend-check.py`
- `docs/reading-semantic-review-observability-evidence-redirect.cjs`
- `docs/reading-semantic-review-observability-sql-check.mjs`
- `docs/reading-semantic-review-observability-sql-evidence.json`
- `docs/reading-semantic-review-sql-evidence.json`
- `docs/reading-semantic-review-type-contract-audit.json`
- `docs/reading-semantic-review-type-contract-audit.py`
- `docs/reading-semantic-review-type-contract-backend-check.py`
- `docs/reading-semantic-review-type-contract-evidence-redirect.cjs`
- `docs/reading-semantic-review-type-contract-sql-check.mjs`
- `docs/reading-semantic-review-type-contract-sql-evidence.json`
- `docs/reading-semantic-verifier-backend-check.py`
- `docs/reading-semantic-verifier-checks.json`
- `docs/reading-semantic-verifier-checks.py`
- `docs/reading-semantic-verifier-evidence-redirect.cjs`
- `docs/reading-semantic-verifier-frontend-evidence.json`
- `docs/reading-semantic-verifier-observability-backend-check.py`
- `docs/reading-semantic-verifier-observability-checks.json`
- `docs/reading-semantic-verifier-observability-checks.py`
- `docs/reading-semantic-verifier-observability-evidence-redirect.cjs`
- `docs/reading-semantic-verifier-observability-frontend-evidence.json`
- `docs/reading-semantic-verifier-observability-sql-check.mjs`
- `docs/reading-semantic-verifier-observability-sql-evidence.json`
- `docs/reading-semantic-verifier-private-replay.json`
- `docs/reading-semantic-verifier-private-replay.py`
- `docs/reading-semantic-verifier-sql-check.mjs`
- `docs/reading-semantic-verifier-sql-evidence.json`
- `docs/reading-server-deep-analysis-metadata.jsonl`
- `docs/reading-server-deep-local-analysis.py`
- `docs/reading-server-passage-backend-check.py`
- `docs/reading-server-passage-checks.json`
- `docs/reading-server-passage-checks.py`
- `docs/reading-server-passage-evidence-redirect.cjs`
- `docs/reading-server-passage-frontend-evidence.json`
- `docs/reading-server-passage-sql-check.mjs`
- `docs/reading-server-passage-sql-evidence.json`
- `docs/reading-type-boundary-backend-check.py`
- `docs/reading-type-boundary-evidence-redirect.cjs`
- `docs/reading-type-boundary-source-evidence.json`
- `docs/reading-type-boundary-sql-check.mjs`
- `docs/reading-type-boundary-sql-evidence.json`
- `docs/reading-vocabulary-backend-check.py`
- `docs/reading-vocabulary-benchmark-artifacts.json`
- `docs/reading-vocabulary-benchmark-check.py`
- `docs/reading-vocabulary-benchmark-checks.json`
- `docs/reading-vocabulary-benchmark-cross-scores.json`
- `docs/reading-vocabulary-benchmark-dataset.json`
- `docs/reading-vocabulary-benchmark-fixtures.py`
- `docs/reading-vocabulary-benchmark-hybrid-runtime.json`
- `docs/reading-vocabulary-benchmark-metrics.json`
- `docs/reading-vocabulary-benchmark-nli-scores.json`
- `docs/reading-vocabulary-benchmark-private-aggregate.json`
- `docs/reading-vocabulary-benchmark-sts-scores.json`
- `docs/reading-vocabulary-checks.json`
- `docs/reading-vocabulary-checks.py`
- `docs/reading-vocabulary-evidence-redirect.cjs`
- `docs/reading-vocabulary-frontend-evidence.json`
- `docs/reading-vocabulary-model-probe-evidence.json`
- `docs/reading-vocabulary-model-probe.py`
- `docs/reading-vocabulary-provision-evidence.json`
- `docs/reading-vocabulary-semantic-benchmark.py`
- `docs/reading-vocabulary-sql-check.mjs`
- `docs/reading-vocabulary-sql-evidence.json`
- `docs/reliability-backend-evidence.json`
- `docs/reliability-frontend-evidence.json`
- `docs/reliability-live-read-evidence.json`
- `docs/reliability-raw-error-sites.json`
- `docs/reliability-sql-evidence.json`
- `docs/speaking-audit-backend-check.py`
- `docs/speaking-audit-evidence-redirect.cjs`
- `docs/speaking-audit-probe-evidence.json`
- `docs/speaking-audit-probe.py`
- `docs/speaking-evaluation-422-backend-check.py`
- `docs/speaking-evaluation-422-evidence-redirect.cjs`
- `docs/speaking-feedback-contract-backend-check.py`
- `docs/speaking-feedback-contract-evidence-redirect.cjs`
- `docs/speaking-feedback-schema-backend-check.py`
- `docs/speaking-feedback-schema-evidence-redirect.cjs`
- `docs/speaking-feedback-schema-sdk-contract.json`
- `docs/speaking-feedback-verifier-backend-check.py`
- `docs/speaking-feedback-verifier-evidence-redirect.cjs`
- `docs/speaking-feedback-verifier-sdk-evidence.json`
- `docs/speaking-lifecycle-backend-check.py`
- `docs/speaking-lifecycle-evidence-redirect.cjs`
- `docs/speaking-material-variety-backend-check.py`
- `docs/speaking-material-variety-evidence-redirect.cjs`
- `docs/speaking-pending-backend-check.py`
- `docs/speaking-pending-evidence-redirect.cjs`
- `docs/speaking-quote-backend-check.py`
- `docs/speaking-repeat-backend-check.py`
- `docs/speaking-repeat-final-checks.json`
- `docs/speaking-repeat-production.patch`
- `docs/speaking-s1-backend-check.py`
- `docs/speaking-s1-cas-check.mjs`
- `docs/speaking-s1-cas-evidence.json`
- `docs/speaking-s1-evidence-redirect.cjs`
- `docs/speaking-s2-backend-check.py`
- `docs/speaking-s2-evidence-redirect.cjs`
- `docs/speaking-s3-backend-check.py`
- `docs/speaking-s3-evidence-redirect.cjs`
- `docs/speaking-s4-backend-check.py`
- `docs/speaking-s4-evidence-redirect.cjs`
- `docs/speaking-s5-diagnostics-backend-check.py`
- `docs/speaking-s5-diagnostics-evidence-redirect.cjs`
- `docs/speaking-s5-evidence-backend-check.py`
- `docs/speaking-s5-evidence-evidence-redirect.cjs`
- `docs/speaking-s5-offline-replay.json`
- `docs/speaking-s5-offline-replay.py`
- `docs/speaking-s5-transcription-evidence-redirect.cjs`
- `docs/speaking-s5-transcription-fix-backend-check.py`
- `docs/speaking-s5-transcription-fix-evidence-redirect.cjs`
- `docs/speaking-s5-transcription-media-evidence.json`
- `docs/speaking-s5-transcription-media-probe.py`
- `docs/speaking-s5-verifier-hardening-backend-check.py`
- `docs/speaking-s5-verifier-hardening-evidence-redirect.cjs`
- `docs/speaking-s5-verifier-offline-evidence.json`
- `docs/speaking-s5-verifier-offline-forensics.py`
- `docs/speaking-s5-verifier-safe-metadata.json`
- `docs/speaking-score-backend-check.py`
- `docs/speaking-score-evidence-redirect.cjs`
- `docs/speaking-score-runtime-backend-check.py`
- `docs/speaking-score-runtime-evidence-redirect.cjs`
- `docs/speaking-score-runtime-import-evidence.json`
- `docs/speaking-score-runtime-inspect.py`
- `docs/speaking-score-runtime-process-flags.json`
- `docs/speaking-score-sdk-evidence.json`
- `docs/speaking-start-new-backend-check.py`
- `docs/speaking-start-new-evidence-redirect.cjs`
- `docs/speaking-text-backend-check.py`
- `docs/speaking-visible-backend-check.py`
- `docs/speaking-visible-compaction-backend-check.py`
- `docs/speaking-visible-compaction-evidence-redirect.cjs`
- `docs/speaking-visible-compaction-safe-metadata.json`
- `docs/speaking-visible-evidence-redirect.cjs`
- `docs/speaking-visible-real-422-offline-evidence.json`
- `docs/speaking-visible-real-422-offline.py`
- `docs/speaking-visible-real-422-safe-metadata.json`
- `docs/speaking-visible-recovery-backend-check.py`
- `docs/speaking-visible-recovery-evidence-redirect.cjs`
- `docs/speaking-visible-recovery-safe-metadata.json`
- `docs/speaking-visible-task-backend-check.py`
- `docs/speaking-visible-task-evidence-redirect.cjs`
- `docs/speaking-worker-identity-backend-check.py`
- `docs/speaking-worker-identity-evidence-redirect.cjs`
- `docs/speaking-worker-identity-live-evidence.json`
- `docs/tts-concurrent-backend-check.py`
- `docs/tts-provider-backend-check.py`
- `docs/tts-retry-backend-check.py`
- `docs/tts-reuse-backend-check.py`
- `docs/tts-reuse-git-status-before.txt`
- `docs/tts-reuse-production.patch`
- `docs/tts-reuse-size-audit.py`
- `docs/tts-reuse-size-evidence.json`
- `docs/writing-branch-backend-check.py`
- `docs/writing-branch-final-checks.json`
- `docs/writing-branch-production.patch`
- `docs/writing-contract-backend-check.py`
- `docs/writing-diag-backend-check.py`
- `docs/writing-morphology-backend-check.py`
- `docs/writing-morphology-production.patch`
- `docs/writing-relation-backend-check.py`

### Earlier C paths conservatively omitted (115)

These are not labeled secrets. They are older/redundant manifests, scratch evidence or reports not needed for the selected regression inputs and final evidence set. Preserve them locally; any future inclusion requires a separate explicit review.

- `docs/critical-reliability-baseline.json`
- `docs/critical-reliability-preservation.json`
- `docs/dynamic-result-baseline.json`
- `docs/dynamic-result-preservation.json`
- `docs/feedback-calibration-identity-expected.json`
- `docs/feedback-calibration-preservation.json`
- `docs/feedback-faithful-preservation.json`
- `docs/feedback-invented-preservation.json`
- `docs/feedback-verdict-diag-preservation.json`
- `docs/generate-back-preservation.json`
- `docs/generate-practice-back-button.md`
- `docs/listening-context-before-evidence.json`
- `docs/listening-l2-expected-catalog.json`
- `docs/listening-l4-expected-catalog.json`
- `docs/listening-tts-bounded-concurrency-fix.md`
- `docs/listening-tts-provider-502-diagnostics.md`
- `docs/listening-tts-read-timeout-fix.md`
- `docs/manual-reading-422-fix-expected-catalog.json`
- `docs/manual-reading-422-preservation.json`
- `docs/manual-reading-diagnostic-expected-catalog.json`
- `docs/manual-reading-diagnostic-preservation.json`
- `docs/outbound-connect-timeout-diagnostics.md`
- `docs/outbound-transport-preservation.json`
- `docs/phase16f2-live-baseline.json`
- `docs/phase16f2-live-expected-catalog.json`
- `docs/phase16f2-live-preservation.json`
- `docs/phase16f2b-baseline.json`
- `docs/phase16f2b-preservation.json`
- `docs/practice-leave-and-speaking-final-fix.md`
- `docs/practice-leave-preservation.json`
- `docs/practice-recovery-before-AppShell.tsx.txt`
- `docs/practice-recovery-before-Exercise.tsx.txt`
- `docs/practice-recovery-before-PracticeLeaveGuard.tsx.txt`
- `docs/practice-recovery-preservation.json`
- `docs/reading-calibration-baseline.py`
- `docs/reading-deep-diagnostic-baseline.json`
- `docs/reading-deep-diagnostic-expected-catalog.json`
- `docs/reading-evidence-reference-expected-catalog.json`
- `docs/reading-grounding-calibration-expected-catalog.json`
- `docs/reading-isolation-baseline.json`
- `docs/reading-isolation-expected-catalog.json`
- `docs/reading-isolation-preservation.json`
- `docs/reading-mixed-repair-expected-catalog.json`
- `docs/reading-passage-suitability-expected-catalog.json`
- `docs/reading-passage-suitability-preservation.json`
- `docs/reading-passage-variety-expected-catalog.json`
- `docs/reading-passage-variety-preservation.py`
- `docs/reading-provenance-expected-catalog.json`
- `docs/reading-provider-contract-expected-catalog.json`
- `docs/reading-reference-cardinality-expected-catalog.json`
- `docs/reading-reference-cardinality-preservation.json`
- `docs/reading-semantic-reason-contract-expected-catalog.json`
- `docs/reading-semantic-reason-contract-preservation.json`
- `docs/reading-semantic-review-expected-catalog.json`
- `docs/reading-semantic-review-meaning-expected-catalog.json`
- `docs/reading-semantic-review-meaning-preservation.json`
- `docs/reading-semantic-review-observability-expected-catalog.json`
- `docs/reading-semantic-review-observability-preservation.json`
- `docs/reading-semantic-review-preservation.json`
- `docs/reading-semantic-review-type-contract-expected-catalog.json`
- `docs/reading-semantic-review-type-contract-preservation.json`
- `docs/reading-semantic-verifier-expected-catalog.json`
- `docs/reading-semantic-verifier-observability-expected-catalog.json`
- `docs/reading-semantic-verifier-observability-preservation.json`
- `docs/reading-server-passage-expected-catalog.json`
- `docs/reading-type-boundary-baseline.json`
- `docs/reading-type-boundary-expected-catalog.json`
- `docs/reading-type-boundary-preservation.json`
- `docs/reading-vocabulary-expected-catalog.json`
- `docs/speaking-evaluation-422-fix.md`
- `docs/speaking-evaluation-feedback-contract-fix.md`
- `docs/speaking-feedback-quote-invalid-fix.md`
- `docs/speaking-feedback-schema-identity-expected.json`
- `docs/speaking-feedback-schema-preservation.json`
- `docs/speaking-feedback-score-calibration-fix.md`
- `docs/speaking-feedback-score-contract-fix.md`
- `docs/speaking-feedback-text-invalid-fix.md`
- `docs/speaking-feedback-transcript-faithfulness-fix.md`
- `docs/speaking-feedback-verifier-502-fix.md`
- `docs/speaking-feedback-verifier-diagnostics.md`
- `docs/speaking-feedback-verifier-schema-fix.md`
- `docs/speaking-lifecycle-preservation.json`
- `docs/speaking-live-worker-identity.md`
- `docs/speaking-quote-identity-expected.json`
- `docs/speaking-quote-preservation.json`
- `docs/speaking-repeat-generation-stability-fix.md`
- `docs/speaking-repeat-preservation.json`
- `docs/speaking-s5-generation-failure-forensics.md`
- `docs/speaking-s5-transcription-400-forensics.md`
- `docs/speaking-s5-verifier-failure-forensics.md`
- `docs/speaking-score-runtime-baseline.json`
- `docs/speaking-score-runtime-category-mismatch.md`
- `docs/speaking-score-runtime-preservation.json`
- `docs/speaking-start-new-422-fix.md`
- `docs/speaking-start-new-baseline.json`
- `docs/speaking-start-new-preservation.json`
- `docs/speaking-text-identity-expected.json`
- `docs/speaking-text-preservation.json`
- `docs/speaking-unfinished-practice-lifecycle.md`
- `docs/speaking-visible-anchor-compaction-fix.md`
- `docs/speaking-visible-real-422-forensics.md`
- `docs/speaking-worker-identity-preservation.json`
- `docs/tts-concurrent-before-listening_tts_diagnostics.py.txt`
- `docs/tts-concurrent-preservation.json`
- `docs/tts-provider-preservation.json`
- `docs/tts-retry-preservation.json`
- `docs/tts-reuse-preservation.json`
- `docs/writing-branch-preservation.json`
- `docs/writing-contract-preservation.json`
- `docs/writing-correction-relation-diagnostics.md`
- `docs/writing-diag-preservation.json`
- `docs/writing-evaluation-contract-fix.md`
- `docs/writing-evaluation-diagnostics.md`
- `docs/writing-morphology-preservation.json`
- `docs/writing-relation-preservation.json`

### Ignored runtime/generated boundaries — excluded

- `backend/.diagnostics/` metadata logs, except the private subdirectory also listed under E.
- Python `__pycache__`, `.pyc`, virtual environments and `.pytest_cache/`.
- `node_modules/`, `frontend/node_modules/`, `frontend/.vite/`, `frontend/dist/`.
- Generated `*.log`, docs run/interrupted-run output and suite-generated JSON.
- Local audio/blob/provider dumps and operator output, wherever ignored.

The patterns here describe exclusions only; no staging command uses them.

## GROUP E — explicitly excluded secrets/environment/private boundaries

The following currently exist and are ignored. Their contents were not printed or copied into the review:

- `backend/.env`
- `frontend/.env`
- `.ulex-test-accounts.env`
- `frontend/tests/.phase16e2a-targets.json`
- `backend/.phase16e2a-rotation.json`
- `backend/.diagnostics/private/`

Also exclude any root/other local `.env` or non-example variant, actual credentials, authorization headers, private JWTs, recovery links, signed/private object locators and raw captures. Safe intentional example files already tracked are not secret candidates; no example-file modification is proposed. There are zero tracked non-example environment files and zero staged files.

## Intentional production removals

- `backend/app/routes/speaking_runtime_identity.py` — absent, never tracked at this HEAD.
- `backend/app/core/speaking_runtime_identity.py` — absent, never tracked at this HEAD.

There is **no Git deletion to stage** for either file. Their absence is represented by the checks in the command block and by the final stabilization preservation evidence. Do not recreate them or run unconditional `git rm`/`git add` against these nonexistent untracked paths. For a genuinely tracked deletion in a future review, the appropriate explicit command is `git add -- 'exact/deleted/path'`; there is no such path in this current review. Test-only identity code stays in B.

## Secret review result

No actual OpenAI key, service-role key/private JWT, password, Bearer credential, recovery link, private object locator or authorization-header value was found in the selected A/B/C files. The seven literal pattern matches reviewed were invalid redaction-test JWTs, short synthetic mocked-authentication values, and fixture/documentation storage URLs; no value is reproduced here. A supplementary quoted credential-field scan identified only dynamic expressions/placeholders (12) and short synthetic fixtures (5), with zero unclassified credential literals. A filename/ignore review confirms local secrets/private dumps are outside the selected set.

Review scope is candidate content and current filesystem/index metadata, not private ignored files or every historical Git object. If any candidate changes or an actual secret is identified later, stop and repeat review before staging.

## Proposed PowerShell sequence — DO NOT RUN UNTIL STAGING IS AUTHORIZED

The following commands list every path explicitly. No force-add, broad-directory add, index reset or removal command is included. Existing source/tests/docs stay unchanged.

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

## Verify immediately AFTER staging

```powershell
git diff --cached --stat
git diff --cached --check
git diff --cached --name-status
```

Expected: only the 247 selected A/B/C paths, no D/E path, and no whitespace-check failure. Review the staged content as well as filenames. A staging failure may leave a partial index; stop and inspect it rather than automatically resetting it. Do not commit, push or deploy.

## Proposed final commit message

`feat: complete ULex four-skill AI practice stabilization`

The subject covers accepted Reading/Writing/Speaking/Listening practice, protected backend/database integration and regression hardening; it does not imply a new migration or a fresh live provider audit.
