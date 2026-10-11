# ULex Phase 16F.2.2B — Remaining Reliability Hardening

**RELIABILITY HARDENING PASSED — implementation and offline regression acceptance.** Migration 006 is live and matches. Migration 007 is offline only; this report does **not** claim live closure of the new deletion workflow. No deployment, commit, push, merge, rotation, history deletion, paid AI call or live application mutation was performed.

## 1. Baseline

Date: 2026-10-07. Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`, unchanged. The repository started with inherited uncommitted Phase A and earlier work. Initial status and 238 file hashes are in `phase16f2b-baseline.json`. Phase-specific inventory compares these starting hashes, rather than attributing the entire HEAD diff to Phase B.

## 2. Migration 006 live verification

**MATCH**, verified before application edits using a Supabase CLI 2.117.0 linked catalog query inside `BEGIN READ ONLY` / `ROLLBACK`. No SQL migration was applied or reapplied live. Five comparison groups passed: definitions, function security, ledger permissions, columns and integrity constraints. Evidence: `phase16f2b-live006-evidence.json`.

Live `assert_generation_access`, `recover_generated_practice` and `persist_generated_practice` signatures and normalized bodies match local 006. Each is SECURITY DEFINER with explicit empty search_path, denies anon/authenticated execution and permits service-role execution. The generation ledger has RLS, no browser policies or browser privileges, eight expected NOT NULL columns, action primary key, unique session ID, expected owner/material/level/session foreign keys and skill check. Service-role SELECT/INSERT remains allowed.

## 3. Exact files changed in this phase

The existing files below differ from the captured Phase B starting hashes. Earlier uncommitted changes remain present; this inventory does not erase or reclassify them.

- [backend/app/core/authorization.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/core/authorization.py>)
- [backend/app/main.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/main.py>)
- [backend/app/routes/ai.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/ai.py>)
- [backend/app/routes/evaluate.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/evaluate.py>)
- [backend/app/routes/materials.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/materials.py>)
- [backend/app/services/exercise_design.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/exercise_design.py>)
- [backend/app/services/learning_review.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/learning_review.py>)
- [backend/app/services/openai_service.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/openai_service.py>)
- [backend/tests/test_phase16e2a_security.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_phase16e2a_security.py>)
- [backend/tests/test_phase16e2b_persistence.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_phase16e2b_persistence.py>)
- [backend/tests/test_reliability_audit.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_reliability_audit.py>)
- [frontend/src/components/LearningReview.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/components/LearningReview.tsx>)
- [frontend/src/components/admin/AccountManagement.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/components/admin/AccountManagement.tsx>)
- [frontend/src/lib/backend.ts](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/backend.ts>)
- [frontend/src/pages/admin/Classes.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Classes.tsx>)
- [frontend/src/pages/admin/RecommendationReview.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/RecommendationReview.tsx>)
- [frontend/src/pages/admin/RegistrationDetail.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/RegistrationDetail.tsx>)
- [frontend/src/pages/admin/Registrations.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Registrations.tsx>)
- [frontend/src/pages/admin/Teachers.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Teachers.tsx>)
- [frontend/src/pages/auth/AcceptInvite.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/auth/AcceptInvite.tsx>)
- [frontend/src/pages/auth/Login.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/auth/Login.tsx>)
- [frontend/src/pages/auth/Register.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/auth/Register.tsx>)
- [frontend/src/pages/dev/AITest.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/dev/AITest.tsx>)
- [frontend/src/pages/student/ChooseChapter.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/ChooseChapter.tsx>)
- [frontend/src/pages/student/ChooseMaterial.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/ChooseMaterial.tsx>)
- [frontend/src/pages/student/Exercise.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/Exercise.tsx>)
- [frontend/src/pages/student/History.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/History.tsx>)
- [frontend/src/pages/student/MaterialDetail.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/MaterialDetail.tsx>)
- [frontend/src/pages/student/PracticeDetail.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/PracticeDetail.tsx>)
- [frontend/src/pages/student/Progress.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/student/Progress.tsx>)
- [frontend/src/pages/teacher/AddMaterial.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/teacher/AddMaterial.tsx>)
- [frontend/src/pages/teacher/LevelRecommendation.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/teacher/LevelRecommendation.tsx>)
- [frontend/src/pages/teacher/Materials.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/teacher/Materials.tsx>)
- [frontend/src/pages/teacher/Students.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/teacher/Students.tsx>)
- [frontend/tests/account-missing-level.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/account-missing-level.test.tsx>)
- [frontend/tests/admin-accounts.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-accounts.test.tsx>)
- [frontend/tests/admin-pages.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-pages.test.tsx>)
- [frontend/tests/admin-registration.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-registration.test.tsx>)
- [frontend/tests/backend-client.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/backend-client.test.tsx>)
- [frontend/tests/critical-reliability-result.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/critical-reliability-result.test.tsx>)
- [frontend/tests/phase16e2b-generation.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/phase16e2b-generation.test.tsx>)
- [frontend/tests/phase16f2-review.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/phase16f2-review.test.tsx>)
- [frontend/tests/reliability-audit.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/reliability-audit.test.tsx>)

Added Phase B source, tests, migration and evidence files:

- [backend/app/core/safe_errors.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/core/safe_errors.py>)
- [backend/app/services/grounding.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/grounding.py>)
- [backend/app/services/source_windows.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/source_windows.py>)
- [backend/tests/remaining_reliability_sql.mjs](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/remaining_reliability_sql.mjs>)
- [backend/tests/test_remaining_reliability.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_remaining_reliability.py>)
- [docs/phase16f2b-audit-evidence.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-audit-evidence.json>)
- [docs/phase16f2b-backend-run.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-backend-run.txt>)
- [docs/phase16f2b-baseline.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-baseline.json>)
- [docs/phase16f2b-build-run.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-build-run.txt>)
- [docs/phase16f2b-checks.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-checks.json>)
- [docs/phase16f2b-compile-run.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-compile-run.txt>)
- [docs/phase16f2b-diff-check.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-diff-check.txt>)
- [docs/phase16f2b-frontend-evidence.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-frontend-evidence.json>)
- [docs/phase16f2b-frontend-run.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-frontend-run.txt>)
- [docs/phase16f2b-git-status.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-git-status.txt>)
- [docs/phase16f2b-live006-evidence.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-live006-evidence.json>)
- [docs/phase16f2b-preservation.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-preservation.json>)
- [docs/phase16f2b-reliability-hardening.md](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-reliability-hardening.md>)
- [docs/phase16f2b-sql-evidence.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-sql-evidence.json>)
- [docs/phase16f2b-sql-run.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-sql-run.txt>)
- [docs/phase16f2b-typescript-run.txt](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16f2b-typescript-run.txt>)
- [frontend/src/lib/errors.ts](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/errors.ts>)
- [frontend/src/lib/review.ts](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/review.ts>)
- [frontend/tests/remaining-reliability.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/remaining-reliability.test.tsx>)
- [supabase/migrations/007_material_delete_reconciliation.sql](<D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/007_material_delete_reconciliation.sql>)

No baseline file was removed. All inherited evidence files, migrations 001–006 and Edge Function sources retain their starting hashes. See `phase16f2b-preservation.json` and the complete dirty status in `phase16f2b-git-status.txt`.

## 4. R-06 source coverage architecture

Private PDF extraction still precedes generation. The authorized route selects a source region from that same material using the authenticated user ID, material ID, skill and immutable action UUID. Windows are at most 12,000 characters with up to 600 characters of neighboring overlap. Paragraph/sentence boundaries are preferred; a hard cut is used when no practical boundary exists. Empty regions are skipped. Short material is supplied complete. There is no vector database or new source-selection schema.

Mutable history is deliberately excluded from window selection so a retry cannot select a different region after another practice completes. Recent questions and scores still influence question selection and within-level difficulty. Durable action recovery remains before PDF extraction or paid generation.

## 5. Long-material rotation results

PASS: short, medium and long sources, including 13,000- and 90,000-character fixtures; bounded regions reach the final sentinel. Consecutive test action UUIDs cover every region. The same action remains stable, and Student/material/skill scoping is independent. New random action UUIDs sample all regions rather than always taking the prefix; an occasional repeated region is possible. This is deterministic action-based sampling, not a claimed persistent round-robin cursor.

## 6. R-07 semantic/output validation

The objective candidate and final-set guards now check that correct-option content is supported by both quoted source and passage/script evidence, with a small explicit equivalence vocabulary. They reject contradictory negation/numbers and questions unrelated to their cited topic, while allowing bounded named-subject context for pronouns. Existing four-distinct-option, blueprint, difficulty, evidence-membership and within-set diversity guards remain.

Productive corrections must retain the quoted fragment's content, change actual wording, preserve numbers/negation, appear in the improved example, and have an explanation referring to the actual edit. Unchanged fabricated corrections, unrelated Mars rewrites, unrelated explanations/examples and changed factual content are rejected. Improved versions must preserve submitted content. Existing exact-fragment and transcript-only assessment restrictions remain.

These are conservative lexical checks, **not proof of perfect semantic or linguistic correctness**. They can reject valid paraphrases outside the supported equivalences; bounded repair is preferable to accepting an ungrounded key or correction. Human review of language quality remains necessary.

## 7. Malformed provider envelope results

PASS: missing/empty choices, missing message/content, empty/invalid/truncated JSON and wrong shapes fail in a controlled way. Generation retains independently valid candidates for selective top-up and uses at most three model calls with SDK retries disabled and 45-second SDK timeout. Productive feedback has at most two calls, SDK retries disabled and 60-second timeout. No extra semantic verification call was added. Historical finite-source novelty fallback still passes.

## 8. R-08 TTS validation

PASS: audio-like ID3/MPEG fixtures accepted; empty bytes, non-byte payloads, JSON, HTML and invalid headers/content types rejected. Before returning MP3, the service checks bytes, minimum header size, ID3 version/synchsafe size bytes or MPEG frame prefix, and provider content type where available. Browser audio handling also checks media shape. Provider timeout/429/500 failures are controlled, with bodies hidden. This is header/media validation, not full audio decoding. The service uses the friendly retry message: “Audio could not be prepared right now. Please try again.”

## 9. R-09 Whisper handling

PASS: valid string/object text is trimmed; empty/whitespace, missing/null, numeric/object text and synthetic no-speech placeholders are rejected. Empty speech returns “No speech was detected. Please record your answer again.” A route regression confirms the sanitizer preserves this message. Provider timeout/429/500 failures are controlled and do not leak bodies. The frontend clears failed transcripts and keeps recording retry available; the evaluation route independently denies synthetic placeholder submissions before AI evaluation.

## 10. R-10 material deletion reconciliation

The authorized uploading Teacher must still own the class and scoped object. Existing Admin read access is preserved; destructive privileges were not broadened. A material referenced by practice history is rejected before Storage cleanup, preserving Student history.

For unused materials, a conditional database write durably sets `pending_delete` **before** Storage deletion. Pending material access/signing/generation is rejected after role/class authorization; an unenrolled Student still receives 403 before cleanup state is disclosed. Storage batch deletion supports an absent object through its normal successful empty result. Conditional metadata deletion finishes cleanup; failure leaves an explicit pending row and a truthful error. Retry uses the same immutable locator and skips reactivation. A Teacher list labels pending cleanup and provides the existing deletion action for retry.

PASS: Storage success + DB failure leaves pending state; retry with absent Storage completes metadata cleanup; marking failure never touches Storage; history references block cleanup; all read roles are denied pending content. No public fallback exists.

## 11. Migration 007 status

`007_material_delete_reconciliation.sql` is **created and tested offline, NOT applied live**. It adds one non-destructive state column/check, a restrictive pending-visibility policy using existing Active-profile role helpers, and triggers preventing browser state changes, reactivation, locator replacement and practice creation against pending materials. Parent SHARE locks coordinate practice creation with retirement. Functions have explicit empty search_path; browser function execution is revoked. Migration is transactional and passes after 001–006 in isolated PostgreSQL.

The SQL harness supplies standard service-role table privileges in its fixture to model Supabase defaults; these fixture grants do not alter the live database. Apply 007 manually only after review, before enabling the new deletion path. Until then, an attempted state write fails closed before Storage deletion. No live application is attempted by this phase.

## 12. R-11 stored review validation

PASS: backend and frontend validate version, array shape/counts, required text, nullable fields, rubric names/scores, objective indices/options/count consistency and correction relationships. Wrong criteria/question arrays, unknown versions, missing fields, null required fields and old shapes omit detail. Aggregate score (including zero), feedback, strengths and improvements remain available. Historical NULL feedback becomes an empty string so a valid zero score still satisfies the client contract. React no longer crashes on `.map`. Completed-owner and Listening transcript gates remain intact.

## 13. R-12 deadlines/cancellation

Normal shared backend requests have a 30-second application deadline; generation/evaluation/transcription/TTS have 240 seconds. The deadline covers session retrieval, fetch headers and response-body buffering. AbortController is forwarded to fetch and honors caller cancellation. Timers/listeners are cleaned up. Tests cover stalled fetch, stalled body, stalled session, cancellation, subsequent successful retry and no late request after auth timeout.

No request is automatically replayed. Generation's existing in-flight map releases failures so a manual retry reuses the same durable action ID. The redundant unbounded submit-time session lookup was removed; the authenticated client still obtains the current JWT for each backend request, and the backend still verifies it.

## 14. Successful response-shape validation

PASS: HTTP200 `{}` is rejected for generation, evaluation, review and account actions. Generation requires the expected session/material/skill/instruction and objective question structure, distinct options and no answer key/script exposure. Evaluation/review require aggregate result fields. Corrupt detailed review is omitted. Account confirmation requires explicit success; recommendation confirmation still checks expected ID/status. Transcription, material upload, signed locator and audio responses have explicit guards. No large schema framework was introduced.

## 15. R-13 user-safe errors and diagnostics

The shared client produces typed ACTION_REQUIRED, ACCESS_DENIED, NOT_FOUND, VALIDATION, TEMPORARY_SERVICE, NETWORK and TIMEOUT errors. UI catches use the same safe mapper; upstream strings are never rendered verbatim. Previously identified raw-error sites are covered by frontend mapping or the backend HTTP exception boundary. Request-validation internals are hidden. Unexpected backend failures return a controlled 500 without propagating diagnostic bodies to server logging.

Developer-authored business messages are allowlisted; arbitrary HTTP details and extra diagnostic payload fields are dropped. Known application codes can remain. Provider logs contain operation, numeric status and exception type only. UI diagnostics contain fixed component/site labels, never raw error objects, private URLs, tokens, passwords or keys. Tests exercise raw provider/PostgREST/stack/URL payloads across HTTP 400/401/403/404/409/422/429/500/502 and unexpected exceptions.

## 16. Actionable product-state messaging

PASS: missing CEFR tells the Student to contact the administrator; class full asks for another class; duplicate Student identifier is specific; already-completed/different submission points to the saved result; no-speech prompts rerecording. Failed/unconfirmed privileged actions keep controls and show reload/retry guidance, without success notices or automatic replay.

## 17. R-01–R-05 regressions

PASS: cross-identity cached Result denial, logout/stale Back/late response handling and return after fresh authorization; bounded finite-source novelty fallback; immutable zero/100 completion and same-submission recovery; transactional question/session persistence; lost commit acknowledgement recovered using the same action without additional AI work. Real 006 SQL constraints/denials and backend RPC-only persistence remain passing. Live 006 verification is reported separately and is not added to automated totals.

## 18. Security regressions

The full frontend/backend and SQL suites still exercise JWT/Active profile/role gates, Student session ownership, cross-class material authorization, key isolation/browser exercise_questions denial, private material/proof boundaries, Listening completion-only transcript review, Pending-only Teacher recommendation insertion, Admin recommendation review, registration reconciliation, paginated Auth lookup, Teacher creation architecture, capacity, Admin account management and recovery guards. Migrations 001–006 and deployed-source files were not rewritten. These are offline regression results; this phase does not claim renewed browser-role acceptance or deployed-function verification beyond the live 006 catalog check.

## 19. Frontend totals

**256 PASS / 0 FAIL / 0 SKIPPED**, 20 files. Full `npm test -- --run --maxWorkers=1`, not a sum of focused subsets. Evidence: `phase16f2b-frontend-run.txt`, plus sanitized audit observations.

## 20. Backend totals

**184 PASS / 0 FAIL / 0 SKIPPED**. Full `python -m unittest discover -s tests`. Evidence: `phase16f2b-backend-run.txt`, plus sanitized audit observations. Focused subsets are not double-counted.

## 21. SQL totals

**49 PASS / 0 FAIL / 1 SKIPPED**. `remaining_reliability_sql.mjs` executes the inherited security/workflow/account/006 checks and new 007 checks in real isolated PostgreSQL/PGlite. The skip is true simultaneous multi-connection contention: PGlite exposes a single connection. Sequential competing finalizations, locks, conditional completion and rollback are tested. Evidence: `phase16f2b-sql-evidence.json` and run log.

## 22. TypeScript, build, compile and diff

PASS: TypeScript (`tsc --noEmit`), Python compilation of app/tests, production Vite build and `git diff --check`. Commands completed with exit 0. Build retains existing chunk-size and Vite config-loader warnings; no build failure. Verification initially encountered host/process memory failures; final frontend, TypeScript and build checks passed after limiting workers and running local offline checks outside the restricted process. SQL passed using a single V8 pool with baseline WASM compilation. These are tooling adjustments, not skipped product assertions.

## 23. Skipped/live limitations

No paid AI/TTS/Whisper call, destructive live Storage/material/account operation, invitation, new account or history fixture was created. New browser manual acceptance, actual provider linguistic/audio quality and live cleanup mutations were not run. Migration 007 live verification is SKIPPED because it has not been applied. Only live 006 catalog verification was performed. These live limitations are distinct from the automated suite's explicit one SQL skip.

## 24. Final finding statuses

“CLOSED” below means implementation closure supported by regression tests; it does not mean unperformed live mutations passed.

| Finding | Status | Regression evidence |
|---|---|---|
| R-01 cached cross-identity Result | CLOSED | Real React identity/logout/Back/late-response tests; backend ownership |
| R-02 novelty exhaustion | CLOSED | Bounded finite-source fallback and mixed-candidate top-up |
| R-03 completion overwrite | CLOSED | Conditional completion and same-answer recovery; zero/100 SQL |
| R-04 orphan persistence | CLOSED | Real transactional rollback and RPC-only route tests |
| R-05 ambiguous commit duplicates | CLOSED | Durable action uniqueness/recovery before PDF or AI |
| R-06 prefix-only source coverage | CLOSED | Bounded later-region coverage/action stability/Student independence |
| R-07 semantic/provider handling | CLOSED | Wrong key, unrelated evidence/corrections, negation/numbers and malformed envelope tests; linguistic limits remain |
| R-08 invalid TTS media | CLOSED | JSON/HTML/empty/wrong header/type/provider failure tests |
| R-09 invalid/empty Whisper | CLOSED | Shape/no-speech/provider faults, friendly route response and placeholder evaluation denial |
| R-10 deletion partial failure | CLOSED in implementation; LIVE PENDING 007 | Pending-first DB/Storage fault + absent-object retry; real SQL guards |
| R-11 malformed review crash | CLOSED | Backend stored-shape and actual React malformed-review regressions |
| R-12 transport and wrong success shape | CLOSED | Deadline/session/body/cancellation/retry and `{}` DTO tests |
| R-13 diagnostic UX exposure | CLOSED | Safe typed HTTP/product-state mapping and payload/log fault injection |

## 25. Blockers before Phase 16F.3

No failing local implementation check remains. **Live rollout dependency: manually review/apply 007 and verify its catalog and authorized cleanup behavior before considering the new deletion workflow live-ready.** Do not deploy a destructive cleanup path ahead of its schema. True multi-connection contention and provider linguistic/media quality remain unverified here. This phase does not authorize or begin Phase 16F.3.

## 26. Manual acceptance still required

After separately authorized manual 007 application: verify state column/check, restrictive visibility and trigger definitions/permissions read-only. Verify authorized unused-material cleanup and fault/retry behavior only with a dedicated disposable fixture; verify used-material history remains intact. Confirm Student/Teacher/Admin pending-material denial and Teacher cleanup label/retry. Exercise timeout/network retries and empty recording UX in a browser. Review CEFR-appropriate objective reasoning and productive correction meaning with representative long PDFs; paid calls require separate authorization. Run real multi-connection retirement/generation contention on an isolated PostgreSQL instance.

**Final decision: RELIABILITY HARDENING PASSED (implementation/offline). Live deletion rollout remains pending migration 007 and post-migration acceptance. Stop here; no further phase, deployment or Git publication.**
