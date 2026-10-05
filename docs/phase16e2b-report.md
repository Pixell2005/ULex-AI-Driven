# ULex Phase 16E.2B — implementation and offline verification

Date: **5 October 2026, Asia/Jakarta**. Branch: **development**. Starting tree was clean at `eb84cb1fac53964422eeca0540d55e4c570156ce`. Changes remain uncommitted. Main remains `43f380eeec8c6fededc83222d1a32a6ec1649c18`.

**Status: implementation verified offline; STOPPED for manual migration 005 application.** Migration 005 has not been applied to live Supabase. Nothing was deployed. No live account, invitation, recommendation decision, enrollment, material deletion, rotation or paid AI request was made. Live closure of F5/F6/F11 is not claimed. Backend recommendation review now requires 005; until it is applied, that local route fails closed rather than falling back to the old compensation workflow. Cloud Edge Functions remain at their previously deployed version.

The audit reviewed the Phase 16E.1 report, Phase 16E.2A final report/evidence, current backend tests and frontend reproducers before edits. Scope is F5/F6/F7/F9/F11/F12. F8/F10/F13 remain unchanged.

## Findings and final behavior

| Finding | Confirmed root cause | Replacement and verified result |
|---|---|---|
| F5 | Approved status and Student CEFR were written separately; failed compensation could preserve an inconsistent state. | One `review_level_recommendation(uuid,text)` transaction. Active Admin verified with `auth.uid()` and canonical `rls_is_admin()`. Locks the stored recommendation and Student; requires Pending and an Active Student; reads identity/target from the row; checks current CEFR where set. Approve changes both rows or neither; Reject changes only status. Duplicate/stale/inactive/zero-match cases fail. Fault injection after the Student write rolls it back if the recommendation transition fails. |
| F6 | External invitation, profile, enrollment and final status were separate operations. Existing Auth email blocked retries; status update lacked Pending compare-and-set/row confirmation; rollback results were ignored. | `begin_registration_approval` records a private, stable provenance nonce for a Pending registration and fixed class/person. Invite flow preserved. `complete_registration_approval` validates Auth email/provenance or an exact pre-existing Student identity, then atomically creates/reuses profile/enrollment and final Approved state. Conflicting identity, changed registration/class, rejection races and zero-match status fail without partial database provisioning. Completion replay for the same already-completed attempt is idempotent; a new begin on non-Pending is denied. |
| F7 | Evaluation ignored the returned row from UPDATE. | Requires a returned row with the same session ID; conditional UPDATE includes the previously validated owner. Missing/zero/wrong row returns **409**, never success. Same-session persistence for all four skills and intentional Admin ownership exception pass. Re-evaluation behavior is unchanged. |
| F9 | Delete helper accepted a successful HTTP response without confirming a deleted metadata row. Storage/DB were separate systems. | Authorization/class/uploader/scoped-locator checks remain. Storage removal runs first; failure retains metadata and returns **502**. Conditional metadata DELETE requests representation; no confirmed matching ID returns **409**. A database error after Storage removal returns **502** with explicit reload/retry cleanup semantics. Missing material returns **404**. No public-URL splitting assumptions were reintroduced. |
| F11 capacity | Capacity was fetched but not enforced at enrollment; an application count/check would race. | Final transaction locks the class row. A new enrollment trigger also locks the parent and counts capacity for every INSERT/UPDATE writer, including service-role writes. Below capacity succeeds; full capacity rejects; existing enrollment is idempotent even when full; a seat consumed between preparation and completion causes rollback. Two competing finalizations cannot exceed capacity in the serialized runtime. True multi-connection contention is **SKIPPED**, not claimed tested. |
| F11 Auth lookup | Both privileged functions checked one `listUsers` page and could confuse lookup error with absence. | Shared lookup normalizes email and explicitly requests successive `page`/`perPage:100` pages until a short/empty page, including page 12 and an empty page after exactly 100 users. Lookup failures stop invitations. Both Edge entrypoints use it. Teacher duplicate, profile lookup failure and returned/thrown rollback errors are tested. |
| F12 | A mount effect generated twice under development StrictMode, with no shared request or stale-response guard. | Each Start click assigns a navigation action ID and blocks duplicate clicks. A browser-runtime promise registry includes user/action/material/skill/level. StrictMode and same-action remounts share pending/completed responses; a new action gets a new request. Failed promises are removed for explicit Retry. Cleanup ignores stale responses and prevents late listening responses from initiating TTS. StrictMode remains enabled. |

Recommendation browser input remains strictly `{decision: approve|reject}` with extra fields forbidden. Backend forwards the already-verified caller JWT to the RPC, with the service key only as server-side API key. It does not execute the transaction as a substituted service-role identity. SQL returns only the intended result fields, and provider failures are sanitized. The old multi-write compensation and per-process locks were removed.

## Migration 005

[005_phase16e2b_consistency.sql](<D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/005_phase16e2b_consistency.sql>) is transactional (`BEGIN`/`COMMIT`) and ready for manual application after 001–004. It adds three authenticated, Active-Admin-checked RPCs, the private `registration_provisioning` journal, and the capacity trigger/helper. Every SECURITY DEFINER function pins `SET search_path = ''`; table references are qualified. Broad/public/anon/service-role RPC execution is revoked; intended caller-authenticated execution is granted. The trigger helper is not exposed for direct browser execution. The journal has RLS enabled, no browser policies, and revoked browser grants.

Migration 001, 002, 003 and 004 were **not modified**. Existing RLS and Storage policies were not replaced or weakened. Canonical helper `public.rls_is_admin()` exists with zero arguments in 002, calls the Active-role helper, and was executed successfully in the isolated database. New functions and signatures were executed as authored, not modeled in SQLite.

All migrations 001–005 were applied to an **isolated in-memory PostgreSQL/PGlite 0.5.8 database**, with fixture Auth/Storage schemas and roles. 005 was reapplied successfully. This checks real PostgreSQL DDL, PL/pgSQL, transactions, triggers, row policies and ACLs. It does not certify an unseen live deployment or replace a multi-connection concurrency test. PGlite was installed only in a temporary test directory, with no production dependency/lockfile change. The reproducible SQL harness accepts `PGLITE_MODULE` or defaults to the temporary package path.

Supabase's documented `listUsers` pagination uses explicit page/perPage parameters: [official API reference](https://supabase.com/docs/reference/javascript/auth-admin-listusers). The installed SDK implementation was also inspected; the helper deliberately does not depend on Link-header page parsing.

## Recovery and operation limits

Auth invitation is outside the PostgreSQL transaction. If invitation succeeds but database finalization fails, the private provenance journal and matching invited user remain available for retry. No Auth deletion is attempted for registration recovery, and no rollback of an already-sent email is claimed. An unrelated Auth account with only the same email is never adopted. Pre-005 partial provisioning can be reconciled when its existing Active Student profile matches stored name/email/NIM; an Auth-only legacy account without verifiable provenance fails safely and needs separate Admin reconciliation.

Preparation is not a seat reservation. A class can fill, or registration can be rejected, after an invitation has been sent. Finalization then fails without creating a new profile/enrollment or overwriting the rejection; the external invitation may still exist. A journal update failure rolls back all database provisioning. Ambiguous network results return an unconfirmed-outcome error and require persisted readback/retry. A refreshed already-Approved registration cannot begin again; concurrent completion of the same verified attempt can confirm its existing result. Teacher account cleanup now distinguishes confirmed removal from returned/thrown deletion failures, and explicitly says an invitation email cannot be recalled.

Storage and PostgreSQL cannot commit together. If Storage removal succeeds but metadata deletion fails, metadata may temporarily reference a removed object. The response is an explicit failure with cleanup retry instructions. Idempotent Storage removal permits retry while metadata exists; zero-row metadata deletion is never success. No new tombstone schema or broad lifecycle refactor was introduced.

The generation registry is scoped to the current browser runtime, retaining successful actions to avoid same-action navigation duplicates. It contains no credentials or answer keys. It does not provide distributed idempotency across a full browser reload, multiple tabs or a network timeout after server commit. Backend remains the sole persistence owner. The tests prove one request per logical mounted/navigation action plus one session/question write per successful backend request; no live exact-once row count is claimed.

## Verification results

| Execution | PASS | FAIL | SKIPPED | Evidence/limit |
|---|---:|---:|---:|---|
| Frontend full suite | **94** | **0** | **0** | 10 files; includes 6 actual Exercise lifecycle/StrictMode tests, 13 Auth/approval helper tests and 7 actual Edge-entrypoint tests with injected SDK/env. |
| Focused generation component tests | **6** | **0** | **0** | Included in the full suite; not additional unique passes. |
| Backend full unittest suite | **69** | **0** | **0** | Includes Admin RPC transport, zero-row evaluation, deletion failure/recovery and existing security/private extraction tests. |
| Isolated PostgreSQL checks | **29** | **0** | **1** | [SQL evidence](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2b-sql-evidence.json>); skipped true multi-connection contention. |
| Frontend TypeScript | **PASS** | — | — | `npm exec tsc -- --noEmit`. |
| Edge TypeScript | **PASS** | — | — | Both real entrypoints/helpers checked against installed Supabase types with minimal Deno ambient declarations; Deno CLI is unavailable. |
| Python compile | **PASS** | — | — | `python -m compileall -q app scripts tests`. |
| Production build | **PASS** | — | — | Existing Vite native-loader and >500 kB chunk warnings remain. Developer route/client strings absent from built JS. |
| Diff/migration integrity | **PASS** | — | — | `git diff --check`; earlier migrations unchanged. |

Isolated SQL security regressions verify anonymous private-table reads denied; populated answer keys hidden from anon/Student/Teacher/Admin; direct material/proof reads denied; journal browser access denied; Pending Teacher recommendation insert succeeds while Approved/Rejected fail; Active Admin-only RPCs and ACLs hold. Backend tests verify cross-owner evaluation denied, unenrolled generation denied before download/AI, private PDF extraction across Reading/Writing/Listening/Speaking with both locator formats, scoped Teacher authorization, Admin proof signing, and production `/api/ai/test` returning 404 before AI.

The eight four-skill/locator cases each confirm exactly one `practice_sessions` insert and one `exercise_questions` insert linked to the returned session. Evaluation updates that same ID, including a zero Reading/Listening score. Subjective Writing/Speaking AI is mocked; PDF parsing uses real fixture bytes and the private downloader transport. Rejection frontend regressions still pass, including zero-match Pending transitions and no false approval from ambiguous responses.

No fresh live tests were performed in this phase. Live migration/RPC/registration/recommendation decisions, invitations, CEFR mutations, destructive deletes, generation row counts and live capacity races are **SKIPPED** pending manual application and safe fixtures. Current/legacy anonymous HTTP GETs and browser-role/proof HTTP regressions are also **not freshly rerun** here; the last real live evidence remains the Phase 16E.2A final report (three current + three old material GETs 400/no PDF, all role direct GETs denied, authorized signed/private reads working). Those earlier observations are not counted as new passes. SQL Storage rows/policies do not simulate the CDN or signed-file HTTP transport.

## Requested final-report checklist

| Requested item | Result |
|---|---|
| Exact files / migration status | Listed below; 005 verified offline, not applied live. |
| F5 root cause / architecture / approve / reject / atomic failure | Separate writes replaced with one transaction; both/one-row outcomes and rollback verified in real isolated SQL. |
| F6 root cause / normal / retry / reconciliation / non-Pending | Verified through real helper orchestration and isolated SQL, with the Auth boundary and legacy-provenance limits above. |
| Capacity / Auth pagination | Enforced under lock and trigger; full/competing/idempotent cases pass; later-page lookup and failure handling pass. |
| F7 / F9 / F12 | Zero-row evaluation 409; honest deletion/error semantics; StrictMode one request with retry/stale guards. |
| Exactly one session/question | Offline per-action + per-request checks pass; live persisted row-count run skipped. |
| Security / Storage / correct_index | Offline SQL/API regressions pass; no new live/CDN claim. F1–F4 protections retained. |
| Registration / recommendation regression | Pending-only entry, no rejection overwrite, no duplicate enrollment, conflicting user denied, atomic approve/reject pass; live mutations skipped. |
| Tests / TypeScript / compile / build | Totals above; all executed checks pass. |
| Remaining F8/F10/F13 | Zero-score analytics display, fake Forgot Password, fake readiness/direct-entry fallback/unfinished PracticeDetail remain unfixed by scope. Their retained reproducers do not mean acceptance. |

## Exact changed files

Production implementation:

1. `backend/app/routes/admin.py`
2. `backend/app/routes/evaluate.py`
3. `backend/app/routes/materials.py`
4. `backend/app/services/supabase_service.py`
5. `frontend/src/lib/practice-generation.ts` (new)
6. `frontend/src/pages/student/Exercise.tsx`
7. `frontend/src/pages/student/GeneratePractice.tsx` (action lifecycle only; readiness UI unchanged)
8. `supabase/functions/approve-registration/index.ts`
9. `supabase/functions/create-teacher/index.ts`
10. `supabase/functions/_shared/auth-users.ts` (new)
11. `supabase/functions/_shared/registration-approval.ts` (new)
12. `supabase/migrations/005_phase16e2b_consistency.sql` (new)

Tests/audit code:

13. `backend/tests/test_admin_review.py` (obsolete compensation tests replaced by RPC checks; atomic-state tests moved to real SQL harness)
14. `backend/tests/test_phase16_security.py` (confirmed row/owner expectation)
15. `backend/tests/test_phase16e2a_security.py` (confirmed deletion and one linked session/question assertions)
16. `backend/tests/test_phase16e2b_persistence.py` (new)
17. `backend/tests/phase16e2b_sql.mjs` (new)
18. `backend/tests/phase16e2b-deno.d.ts` (new; test-only ambient typing)
19. `backend/tests/phase16e1_audit.py` (adapt F5 probe to replacement transport; historical evidence unchanged)
20. `frontend/tests/phase16e1-audit.test.tsx` (F12 fixed expectation; F10/F13 reproducers retained)
21. `frontend/tests/phase16e2b-generation.test.tsx` (new)
22. `frontend/tests/phase16e2b-edge.test.tsx` (new)
23. `frontend/tests/phase16e2b-edge-entrypoints.test.tsx` (new)

Reports/evidence:

24. `docs/phase16e2b-sql-evidence.json` (new)
25. `docs/phase16e2b-offline-evidence.json` (new)
26. `docs/phase16e2b-report.md` (new)

No dependency manifest, package lockfile, earlier migration, Phase 16E.2A report/evidence or F8/F10/F13 implementation was edited. Generated frontend dist/Python caches are ignored.

**Manual next step:** Run the complete migration 005 file through the Supabase SQL Editor and confirm its result. Section 9 of the supplied request requires stopping here until that confirmation. No migration-dependent live test, Edge deployment, commit, push, merge, rotation or Phase 16E.2C work will proceed automatically.
