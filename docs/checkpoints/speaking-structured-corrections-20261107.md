# Speaking structured corrections checkpoint

7 November 2026. This local checkpoint follows Writing UI commit `9ea3c448a8682693f58e5d77350abe1ad0339f07`, whose parent is Writing backend commit `5ee654265bf9f8960dc1405076d5b5e7c668f578`.

Native Speaking supports up to 20 transcript findings for grammar, vocabulary, and mixed language. The server resolves the quoted occurrence to Unicode code point positions and derives the finding ID. The stored sidecar binds to the session, owner, material, action, CEFR level, STT receipt, transcript, review, and canonical snapshot. It is saved with the evaluation and projected from the completed record. Invalid metadata falls back to the available saved review and score. Existing History without a sidecar keeps its previous projection.

GPT-5.5 remains the evaluator and independent verifier model. The evaluator has a 4,000 completion token limit and the verifier has a 1,600 completion token limit. Evaluation allows up to two evaluator/verifier pairs, with SDK retries set to zero. The four criteria and equal-weight half-up score calculation are preserved. The evaluator and verifier assess text from the authoritative STT transcript. Acoustic attributes, including pronunciation, are outside this assessment.

`INDEPENDENT_VERIFIER_ACCEPTED` records the independent AI verifier decision for the returned package. Human review, semantic quality, completeness of findings, and budget sufficiency across all possible 20-finding outputs remain unverified. The pre-commit checks used synthetic fixtures and provider mocks. They performed zero live provider or database operations.

## Review results

- Speaking backend tests had 45 PASS and one known preservation FAIL. The failing ID remains `test_speaking_feedback_schema.SchemaTests.test_identity_scope_unchanged_and_no_unrelated_production_changes`, which reports a production inventory mismatch.
- The Writing and shared regression suite had 174 PASS and the same seven baseline FAIL. The 15 historical preservation failures remain recorded. No test assertion, baseline, or preservation pin was changed to hide a failure.
- Five frontend fixtures matched the Python sidecar validator at counts 0, 1, 5, 10, and 20. Provider tests covered the unchanged call limits, fail-closed verification, receipt binding, atomic save, and completed recovery.

## Commit files

- `backend/app/routes/evaluate.py`
- `backend/app/services/speaking_feedback.py`
- `backend/app/services/speaking_saved_review.py`
- `backend/app/services/speaking_semantics.py`
- `backend/app/services/speaking_structured_feedback.py`
- `backend/tests/speaking_native_test_support.py`
- `backend/tests/speaking_structured_test_support.py`
- `backend/tests/test_speaking_structured_feedback.py`
- `backend/tests/test_speaking_structured_routes.py`
- `docs/checkpoints/speaking-structured-corrections-20261107.md`
