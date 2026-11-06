# WIP checkpoint before Exercise Result and AI Feedback

Date: 6 November 2026 (Asia/Jakarta). **This is a WIP recovery checkpoint, not stable acceptance or deployment approval.**

The operator authorized selective module commits on `fix/ulex-validator-hardening`, a normal push to the existing private repository after security/access checks, and creation of local `feature/exercise-feedback-improvement` only after its checkpoint tip is verified remotely. No Exercise Result/Feedback code is changed by this checkpoint operation.

## Starting points

- Pre-hardening checkpoint: `3d227428271e76fbef4ea681229a3e9695db9036`, retained on `feature/ulex-final-validation`.
- Starting HEAD: `53a6bed43b1d9e4d3f5f3bde9b333523351902e3`, the already committed Reading V1 narrow patch and review proposals. These two commits were not yet on the observed remote final-validation branch at audit time.
- All existing source/test bytes matched the 6 November audit before staging. Module commits below preserve those bytes, subject only to normal Git LF/CRLF blob normalization; they do not introduce new implementation changes.
- The checkpoint revision is the final commit containing this document. Do not substitute main or an older remote HEAD when creating the development branch. Its exact SHA is verified and reported operationally after commit/push; it is not self-embedded in this document.

## Known test status retained without altering baselines

- Backend audit: **300 PASS, 15 FAIL, 4 SKIPPED** across319 methods,0 loader/runtime errors.
- All15 failures are historical full-inventory preservation checks reporting `Production file inventory changed`. Two manifests predate six new account/intake/migration paths. The hardening manifest predates eight account edits; the Reading-only manifest also predates five validator edits.
- No failing test was deleted/skipped, no preservation hash or baseline was regenerated, and no scope exclusion was added to manufacture PASS. These failures remain unresolved in this WIP checkpoint.
- Four connected Singleflight PostgreSQL tests remain skipped in that audit. No database was started or production queried to remove those skips.
- Frontend/Edge:136 PASS,0 FAIL; TypeScript noEmit PASS; git diff whitespace check PASS.
- CEFR matrix:696 offline mock scenarios across24 combinations PASS. This is contract evidence, not proof of live GPT semantic quality; it is not added again to the319 backend test-method count.
- The unchanged-source audit results are reused. Committing files does not constitute a new execution of the suites or a fresh live readiness check.

### The15 unresolved preservation tests

- `test_listening_audio.PreservationTests.test_l3_scope_preserves_reading_generation_scoring_storage_and_migrations`
- `test_listening_segment_reuse.PreservationTests.test_raw_production_scope_and_integrity_parser_timeouts_unchanged`
- `test_speaking_feedback_contract.PreservationTests.test_only_feedback_contract_and_evaluation_metadata_changed`
- `test_speaking_feedback_schema.SchemaTests.test_identity_scope_unchanged_and_no_unrelated_production_changes`
- `test_speaking_feedback_verdict_diagnostics.PreservationTests.test_exact_production_scope_and_diagnostics_function_preservation`
- `test_speaking_feedback_verdict_diagnostics.PreservationTests.test_semantics_whole_ast_identical_after_removing_exact_observation`
- `test_speaking_feedback_verifier.PreservationTests.test_only_verifier_boundary_files_changed`
- `test_speaking_pending.PreservationTests.test_only_recovery_routes_and_speaking_ui_changed`
- `test_speaking_transcript_faithfulness.PreservationTests.test_entire_semantic_module_unchanged_except_explicit_role_contract`
- `test_speaking_transcript_faithfulness.PreservationTests.test_exact_scope_score_calibration_other_functions_constants_and_identity_frozen`
- `test_writing_ai_first.PreservationTests.test_exact_delta_pins_and_unknown_edits_fail_closed`
- `test_writing_ai_first_policy.PreservationTests.test_policy_delta_is_exact_and_unknown_changes_are_not_normalized`
- `test_writing_native_pdf.NativePreservationTests.test_approved_exact_delta_and_unknown_edits`
- `test_validator_remaining_contracts.RemainingContractTests.test_v1_paired_source_patch_and_historical_migrations_pinned`
- `test_reading_v1_preservation.ReadingV1PreservationTests.test_all_checkpoint_pins_and_negative_mutations`

## Feature status and boundaries

- V2: existing Listening prose/dialogue detection hardening preserved.
- V4: existing Speaking Feedback Verifier stop-only envelope check and allowlisted diagnostics preserved. Evaluator/model/budgets are not newly changed here.
- V5: existing Unicode ellipsis/internal-pause and generation-only terminal completeness checks preserved; saved-script compatibility remains explicit.
- V3: **BLOCKED**. The40-case synthetic corpus and rejected alternatives are research artifacts, not an activated fix. `listening_source.py` remains unchanged from the pre-hardening checkpoint.
- V1: already committed in starting HEAD; historical Python/SQL parity differences and paired rollout constraints remain. Reading SQL forward/full-body proposals remain NONDEPLOYABLE; this Git checkpoint does not activate them.
- Public registration: **WIP, not enabled/deployed by this operation**. `submit-registration` remains fail-closed unless `REGISTRATION_INTAKE_ENABLED` is explicitly true. No environment/secret flag was changed. Anti-abuse/permit decisions and larger security SQL are unfinished; proposals remain NONDEPLOYABLE.
- Create Teacher and Admin account validation are local source/test work. No new Edge deployment or invitation is implied.
- Migration013 was previously applied on4 November; see [the deployment record](deployments/013_optional_class_approval.md). Do not run it again. Old proposal status text is historical; it does not override that explicit record.

## Main frontend differs from the reviewed outside demo

The comparison uses the preserved sibling `ULex-approval-demo-20261104/releases/teacher-validation-20261104` artifact. No main frontend file is copied from that artifact during checkpointing.

| File | Main repository | Outside demo |
| --- | --- | --- |
| `frontend/src/pages/admin/RegistrationDetail.tsx` | Optional Class selector, `selectedClass || null`, large correction summary | No Class selector; always Class NULL; per-field corrections |
| `frontend/src/pages/auth/Register.tsx` | WIP form calls gated public intake | Reviewed immutable demo form; public submission disabled |
| `frontend/src/pages/admin/Teachers.tsx` | Preserved local validation implementation | Different reviewed demo variant with subsequent UI validation work |

Offline PASS for main source does not prove it is the same frontend used in the successful demo. Reviewing/synchronizing these variants is a separate task.

## Dependency and staging policy

All module commits use exact path manifests and cached-diff/secret/dependency checks. No bulk add is used. Shared account contracts precede account/approval consumers. Mixed public tests are committed after account/approval dependencies; V3 tests follow their hardening support and corpus. These mixed files are preserved intact rather than partially staged or rewritten:

- `frontend/tests/account-validation.test.tsx` covers contracts, intake and approval.
- `frontend/tests/account-validation-ui.test.tsx` covers Register and Teacher.
- `frontend/tests/phase16e2b-edge-entrypoints.test.tsx` and `phase16e2b-edge.test.tsx` span Edge components.
- `backend/tests/test_validator_remaining_contracts.py` mixes inactive Reading proposal and V3 research.

## Exact module commit manifests

### 1. `wip(ai): checkpoint V2 V4 V5 validator hardening`

Commit: `a8739ca5c2317d03c13dc31d6e0e5eb1b838256b`

- `backend/app/core/speaking_evaluation_provider_diagnostics.py`
- `backend/app/services/listening_audio.py`
- `backend/app/services/listening_native.py`
- `backend/app/services/listening_spoken.py`
- `backend/app/services/speaking_semantics.py`
- `backend/tests/fixtures/speaking_semantics_checkpoint.py.txt`
- `backend/tests/fixtures/validator_hardening_checkpoint.json`
- `backend/tests/test_generation_validation_flexibility.py`
- `backend/tests/test_listening_audio.py`
- `backend/tests/test_listening_script_termination.py`
- `backend/tests/test_listening_segment_reuse.py`
- `backend/tests/test_reading_generation_diagnostics.py`
- `backend/tests/test_reading_provider_contract.py`
- `backend/tests/test_speaking_envelope_metadata.py`
- `backend/tests/test_speaking_feedback_contract.py`
- `backend/tests/test_speaking_feedback_schema.py`
- `backend/tests/test_speaking_feedback_verdict_diagnostics.py`
- `backend/tests/test_speaking_feedback_verifier.py`
- `backend/tests/test_speaking_pending.py`
- `backend/tests/test_speaking_transcript_faithfulness.py`
- `backend/tests/test_validator_hardening.py`
- `backend/tests/test_writing_ai_first.py`
- `backend/tests/test_writing_ai_first_policy.py`
- `backend/tests/test_writing_native_pdf.py`
- `backend/tests/validator_hardening_preservation_support.py`

### 2. `wip(accounts): checkpoint admin input validation`

Commit: `33470b2bc0daed0f71447fc5171168d072731ce4`

- `backend/app/routes/admin.py`
- `backend/tests/test_admin_accounts.py`
- `frontend/src/components/admin/AccountManagement.tsx`
- `frontend/src/lib/account-validation.ts`
- `frontend/src/pages/admin/Teachers.tsx`
- `frontend/tests/admin-accounts.test.tsx`
- `supabase/functions/_shared/account-validation.ts`
- `supabase/functions/_shared/registration-issues.ts`
- `supabase/functions/create-teacher/index.ts`

### 3. `wip(approval): preserve nullable-class integration and migration 013`

Commit: `fb753514ca26da4a78ac56484ce9feffed177b0d`

- `docs/proposals/optional-class-approval.minimum.README.md`
- `docs/proposals/optional-class-approval.minimum.draft.sql`
- `docs/proposals/optional-class-approval.rollback.draft.sql`
- `frontend/src/pages/admin/RegistrationDetail.tsx`
- `frontend/tests/admin-registration.test.tsx`
- `supabase/functions/_shared/registration-approval.ts`
- `supabase/functions/approve-registration/index.ts`
- `supabase/migrations/013_optional_class_approval.sql`

### 4. `wip(registration): preserve gated intake and security drafts`

Commit: `c7eaefc754783ea52ec5933198fea51088da5b5f`

- `docs/account-validation-registration.md`
- `docs/proposals/account-registration-security.README.md`
- `docs/proposals/account-registration-validation.draft.sql`
- `docs/proposals/pending-registration-remediation.README.md`
- `frontend/src/pages/auth/Register.tsx`
- `frontend/tests/account-validation-ui.test.tsx`
- `frontend/tests/account-validation.test.tsx`
- `frontend/tests/phase16e2b-edge-entrypoints.test.tsx`
- `frontend/tests/phase16e2b-edge.test.tsx`
- `frontend/tests/registration-intake-security.test.tsx`
- `supabase/functions/_shared/registration-submit.ts`
- `supabase/functions/submit-registration/index.ts`

### 5. `wip(listening): preserve blocked V3 language experiments`

Commit: `355baac71f7b8016ac22f2840d481f89b224d1af`

- `backend/tests/fixtures/validator_remaining_language_corpus.json`
- `backend/tests/test_validator_remaining_contracts.py`

### 6. `docs: record WIP checkpoint and deployment provenance`

- `docs/checkpoint-before-exercise-feedback.md`
- `docs/deployments/013_optional_class_approval.md`

## Security, local-only files and external backup

The pre-commit audit inspected tracked/untracked text and the changed Git blob versions in the two unpublished starting commits. No high-confidence real credential was found; synthetic URL/email fixtures were reviewed. This is a heuristic check, not a guarantee that every historical secret or binary has been certified. Credentials, environment files, private diagnostics, payment receipts, local databases, caches and unreviewed screenshots are excluded from this checkpoint.

The394 generated/unreviewed diagnostic/helper/media paths remain present and visibly untracked. They were not deleted, relocated or hidden through new ignore rules. Application source, tests and proposals selected by the audit are saved in the module manifests above. Local logs, immutable demo releases and other worktrees are not protected by this repository push.

The private repository and authorized outside write collaborator are checked before push; no access setting is changed. Push only `fix/ulex-validator-hardening`, without force/main/all-branch push. The new development branch is local only and must not be created until the exact checkpoint SHA is verified remotely.

For a separate demo backup, preserve existing artifact directories unchanged. Prepare an allowlisted archive containing reviewed source, tests, launcher/config without secrets, public assets and manifests. Exclude .env, tokens, credentials, private diagnostics/payment data, node_modules, caches and local databases. Use an already available encryption tool, store the password separately, verify SHA-256 and a restore to another directory, and retain a second independent encrypted copy. No such archive or restore is performed by checkpointing; do not claim the external artifact is backed up merely because Git push succeeded.

No production SQL/write/deployment, invitation, OpenAI call, environment edit, server restart, preservation-baseline modification, source synchronization or Exercise Result/Feedback implementation occurs in this checkpoint task.
