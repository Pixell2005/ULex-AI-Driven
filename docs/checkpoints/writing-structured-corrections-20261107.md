# Writing structured corrections — local checkpoint

Date: 7 November 2026. Branch: `feature/exercise-feedback-improvement`.
Parent checkpoint: `26c7671bb652917fe5fc72ac5bfe2d4935ad53f9`.

This checkpoint preserves the locally reviewed Writing backend implementation. It is not stable acceptance, deployment approval, or proof of live AI feedback quality. The UI is saved in the following, separate Writing UI commit.

## Contract and safety boundaries

- The active Writing provider wire is version 3, with at most 20 structured findings. Saved review v5 remains exact-key and backward compatible. A separate `_ulex_writing_corrections_v1` JSONB sidecar holds the complete returned findings and explicit partial coverage.
- Categories cover Grammar, Punctuation, Vocabulary, Spelling and Mixed Language. Each item carries its original text, suggested correction, explanation, priority, error/improvement kind and server-derived Unicode code-point span. Missing task requirements remain in the existing coverage contract.
- Sidecar binding includes session, owner, material/action, CEFR and answer/review hashes. Client metadata is discarded. Metadata is saved atomically with completion and projected only after the existing canonical authorization checks.
- Exact provenance is not semantic certification. Status remains **`MODEL_SELF_CHECK_ONLY`**. The independent semantic feedback verifier has **not** been implemented or authorized. A model can incorrectly assert its self-checks; the synthetic fact-changing-correction control deliberately preserves this limitation.
- GPT-5.5 remains the model. Maximum provider attempts remain **two**, including the existing repair opportunity; SDK retries remain zero and the completion budget remains 8,000 per attempt. No third call, new model, or verifier stage is introduced.
- Writing scoring, rubric, equal weights, saved answers/scores and old History are unchanged. Completed recovery does not reevaluate the answer. Old records without the sidecar retain the existing fallback.
- No production migration, live Supabase operation, deployment or paid API call is part of this checkpoint. JSONB is reused; deployed compatibility is not inferred from the local tests.

## Validation and unresolved baseline

Pre-commit source/test hashes match the reviewed implementation. The targeted backend rerun produced **174 PASS, 7 FAIL, 0 ERROR, 0 SKIPPED across 181 methods**, with exactly the same seven failing IDs as the reviewed baseline:

1. `test_phase16f2_review.RouteTests.test_failed_persistence_returns_no_review`
2. `test_phase16f2_review.RouteTests.test_historical_missing_answers_no_fabricated_review`
3. `test_phase16f2_review.RouteTests.test_productive_feedback_persisted_recovered_and_client_metadata_ignored`
4. `test_phase16f2_review.RouteTests.test_reading_evaluation_60_persisted_before_review_no_stored_keys`
5. `test_writing_feedback_generalization.MatrixTests.test_preservation_only_recognizes_the_exact_approved_delta`
6. `test_writing_feedback_safeguards.SafeguardTests.test_exact_preservation_delta_does_not_hide_unapproved_changes`
7. `test_writing_feedback_experience.FeedbackContractTests.test_only_exact_reviewed_delta_is_normalized_for_historical_comparisons`

The first four are the documented legacy route-fixture mismatches. The latter three also failed when tested against checkpoint production bytes during the prior review. They were not repaired, hidden or reclassified as passing.

The separate **15 historical preservation FAIL** remain unresolved as documented in [the prior WIP checkpoint](../checkpoint-before-exercise-feedback.md). No preservation pins, expected hashes or historical baseline were rewritten. The seven targeted failures and those 15 historical failures are not a new full-suite total.

Tests cover counts 0/1/5/10/20, A1–C2, repeated/overlapping spans, Unicode, model-disclosed self-check failures, deliberate semantic blind spots, client forgery, binding, atomic save/readback, old History and completed recovery. Mock acceptance does not establish GPT quality in production.

## Backend implementation manifest

This commit contains these 15 implementation/test files plus this checkpoint document:

- `backend/app/routes/evaluate.py`
- `backend/app/services/writing_ai_first.py`
- `backend/app/services/writing_saved_review.py`
- `backend/app/services/writing_structured_feedback.py`
- `backend/tests/test_writing_ai_first.py`
- `backend/tests/test_writing_evidence_contract_repair.py`
- `backend/tests/test_writing_feedback_generalization.py`
- `backend/tests/test_writing_feedback_safeguards.py`
- `backend/tests/test_writing_no_issue_contract.py`
- `backend/tests/test_writing_reliability_recovery.py`
- `backend/tests/test_writing_saved_review.py`
- `backend/tests/test_writing_structured_feedback.py`
- `backend/tests/test_writing_structured_routes.py`
- `backend/tests/test_writing_typed_contract.py`
- `backend/tests/writing_structured_test_support.py`

Shared-route edits are restricted to the Writing sidecar and response projection; behavior of the other skills is not changed. Registration, Approval 013, Edge v7, public intake and validator V1–V5 work are outside this checkpoint's changes. Private diagnostics, environment files, local databases, screenshots and generated test artifacts are not part of the commit.
