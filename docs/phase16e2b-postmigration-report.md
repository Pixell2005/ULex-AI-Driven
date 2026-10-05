# ULex Phase 16E.2B post-migration verification

5 October 2026, Asia/Jakarta. Branch **development**. Changes remain uncommitted; main remains `43f380eeec8c6fededc83222d1a32a6ec1649c18`.

**Migration 005 is confirmed active. Phase 16E.2B is not fully closed live: the deployed Edge Functions still contain the previous implementation.** Read-only downloads show `approve-registration` uses neither the new provisioning RPCs nor the shared paginated Auth lookup; `create-teacher` also retains first-page-only Auth lookup. This is a confirmed deployment gap, not a skipped mutation test. No deployment was performed.

## Finding decisions

| Finding | Decision | Implementation and live evidence | Remaining verification limit |
|---|---|---|---|
| F5 recommendation review | **CLOSED in current implementation and live database architecture** | Backend uses one caller-JWT RPC, without compensated multi-write fallback. Live anonymous backend 401; Teacher/Student 403. Active Admin reaches the RPC: invalid decision gives 400/23514; valid decision against confirmed absent recommendation gives backend 404. Live function body exactly matches 005. Isolated PostgreSQL proves atomic approval plus CEFR update, rejection without CEFR change, duplicate denial and fault rollback. | Actual live approve/reject/duplicate mutations SKIPPED; no disposable Pending recommendation. No production Student CEFR changed. |
| F6 registration approval | **NOT CLOSED LIVE** | Private journal and both RPCs are active, with exact body matches, pinned search paths and role checks. Admin begin on existing Approved registration returns 400/23514; deployed Edge returns 409 without invitation. Browser journal denied. Local helper/entrypoint and SQL tests cover provenance, matching identity, retries, idempotent completed attempts, rejection race, conflict and atomic finalization. | Deployed approval Edge still runs old workflow. Live invite/reconciliation/completion mutations SKIPPED. Migration alone cannot make the old Edge use the new architecture. |
| F7 evaluation persistence | **CLOSED in current implementation** | Fresh zero/wrong returned-row reproducer gives 409, never success. All four skills update the validated same session; objective Reading/Listening answer keys remain server-side and deterministic, including zero scores. Writing/Speaking AI mocked. | Live evaluation writes SKIPPED; normal persistence and zero-match fault behavior verified through current-code HTTP tests. |
| F9 material delete | **CLOSED in current implementation** | Live missing material delete gives 404 for each role. Teacher ownership/taught-class/scoped locator checks retained. Tests verify Storage failure 502 prevents DB delete; zero-row DB delete 409; post-Storage DB error 502; confirmed matching row required for success. Direct Storage reads remain denied. | Real material deletion SKIPPED. Storage and PostgreSQL cannot commit atomically; explicit failure/retry semantics remain necessary if Storage succeeds before DB failure. |
| F11 capacity and Auth lookup | **PARTIALLY CLOSED; NOT FULLY CLOSED LIVE** | Capacity trigger is enabled on every class_students INSERT/UPDATE, including trusted writers; helper body matches 005 and locks class before counting. Composite enrollment PK intact. Isolated SQL covers below/full capacity, existing enrollment idempotency and competing finalizations. Local paginated lookup and both entrypoints pass later-page/empty-after-full-page/error/duplicate/conflict tests. | Both deployed Edge Functions still use first-page-only lookup. Live capacity inserts SKIPPED; true simultaneous multi-connection contention SKIPPED (PGlite single connection). |
| F12 StrictMode generation | **CLOSED in current implementation** | Six actual React component tests verify one request per logical Start action, shared same-action remount, ignored stale result, retry after failure and new explicit action. StrictMode remains enabled. Eight skill/locator generation checks use real private PDF extraction, one mocked AI call and two linked persistence calls each. | Live generation persistence SKIPPED to avoid paid AI and new data. Registry provides browser-runtime action deduplication, not distributed idempotency across full reloads, tabs or ambiguous network outcomes. |

These closure labels distinguish implemented fixes from live mutation acceptance. F6 and F11 deployment gaps prevent claiming that only F8/F10/F13 remain operationally open.

## Migration 005 live evidence

Authenticated CLI Management API executed only `BEGIN READ ONLY`, catalog SELECTs and `ROLLBACK`. All four public function bodies match migration 005 exactly after newline normalization:

- `review_level_recommendation(uuid,text)`
- `begin_registration_approval(uuid,uuid)`
- `complete_registration_approval(uuid,uuid,uuid)`
- `enforce_class_capacity()`

All are SECURITY DEFINER with explicit empty search_path. Three RPCs grant authenticated execution, revoke anon/service execution and independently enforce Active Admin. Trigger helper has no browser execution grant. `registration_provisioning` exists with RLS and no anon/authenticated SELECT grant; no journal contents were inspected or printed. Capacity trigger is enabled and BEFORE INSERT OR UPDATE. Enrollment PK is `(class_id,student_id)`.

Admin raw missing-record begin/complete RPC probes returned **HTTP 500, PostgreSQL P0002**. These are expected controlled SQL errors for confirmed absent targets; they are not claimed as HTTP 404. The backend review route correctly maps its missing-record error to **404**. Teacher/Student RPC probes deny before any mutation. The all-zero target was independently confirmed absent in live catalog queries.

## Fresh security and private-material regression

All three material database locators match rotated private/scoped destinations in the retirement journal. All three current objects are readable by service role and parse successfully: **47 pages/50,026 characters; 1 page/1,688 characters; 5 pages/9,455 characters**. No PDF content or object URLs are included in evidence.

Anonymous actual GET of **all three current and all three retired locators returned 400, no PDF bytes, CDN BYPASS**. Cache-busted current requests also returned 400/no PDF. There is no observed remaining cached PDF exposure in this run. Both materials and payment-proofs buckets remain private.

Admin and Teacher direct GETs of all three current objects returned **400/no PDF**. Their authorized backend signing, signed GET and private extraction each returned **200**. Student direct GETs of both enrolled materials and the same historical unenrolled material also returned **400/no PDF**. Enrolled signing/signed GET/private extraction returned **200**. The exact historical cross-class reproduction remains closed: **unenrolled backend signing 403 → direct authenticated Storage GET 400/no PDF** for the same material.

Reading/Writing/Listening/Speaking each reached private PDF extraction for both legacy URL syntax and plain scoped private path (**8/8 PASS**). These use the current private object, real service-role download/parser and local route invocation with catalog-derived authorization; AI and inserts are mocked. Public HTTP is forbidden in the harness. Unauthorized generation returns 403 before private download, AI or persistence.

Anon and authenticated browser queries for exercise_questions/correct_index expose **zero rows**, rather than an HTTP authorization error; service-role access returns 30 rows including 11 objective keys. Direct proof GETs are 400. Admin authorized proof signing and signed GET are 200; Teacher/Student proof signing is denied. Anonymous actual GETs for both existing proof objects return 400.

Teacher Pending-only recommendation enforcement is confirmed in the **live PostgreSQL policy catalog**: permissive and restrictive INSERT policies require canonical Active Teacher, own teacher_id, taught Student and `status='Pending'`. Isolated PostgreSQL Pending succeeds and Approved/Rejected fail. Live INSERT remains **SKIPPED**, not a live mutation PASS. Canonical Active Teacher/relationship helpers were executed successfully. Teacher direct Storage INSERT/DELETE mutation checks also remain SKIPPED without a disposable fixture; structural restrictive policies and offline regressions remain passing.

Non-development `/api/ai/test` returns 404 before AI in regression tests. Production build developer-route/client strings remain absent; this is a build/code check, not a new remote production deployment test.

## Test results

| Suite/check | PASS | FAIL | SKIPPED |
|---|---:|---:|---:|
| Complete frontend (10 files) | 94 | 0 | 0 |
| Complete backend | 69 | 0 | 0 |
| Isolated PostgreSQL migrations 001â€“005 | 29 | 0 | 1 |
| Focused frontend F6/F11/F12 (subset of full suite) | 26 | 0 | 0 |
| Focused backend F5/F7/F9/security (subset of full suite) | 39 | 0 | 0 |
| Admin live browser | 26 | 0 | 3 |
| Teacher live browser | 27 | 0 | 4 |
| Student live browser | 24 | 0 | 2 |
| Combined live browser probes | **77** | **0** | **9** |

Frontend TypeScript, Edge TypeScript, Python compile, production build and git diff check **PASS**. Edge checks use installed Supabase SDK types with minimal test-only Deno ambient declarations; Deno CLI is unavailable. Existing Vite native-loader/chunk-size warnings remain. SQL skip is true multi-connection lock contention, not an implementation failure. Browser skips cover unavailable role target and safe write fixtures; see browser evidence for exact per-role counts.

## Remaining work and boundaries

F8 zero-score analytics display, F10 fake Forgot Password and F13 fake readiness/direct-entry fallback/unfinished PracticeDetail remain unchanged. Additionally, the verified Phase 16E.2B local Edge changes need separately authorized deployment and subsequent acceptance checks before F6/F11 can be declared closed live. No deployment or Phase 16E.2C work was started.

No live database/Storage/Auth mutations, invitations, paid AI, rotation, migration edits, commit, push or merge occurred during this verification. CLI-created temporary project-link cache was removed. Historical pre-migration report/evidence remains unchanged and is superseded by this post-migration report for live status.

## Evidence artifacts

- `docs/phase16e2b-live-catalog-evidence.json`: deployed SQL bodies, ACLs, journal, trigger, PK and Pending policies.
- `docs/phase16e2b-deployed-source-evidence.json`: read-only deployed Edge inspection and confirmed deployment gap.
- `docs/phase16e2b-postmigration-server-evidence.json`: fresh anonymous actual GET/private extraction/generation checks.
- `docs/phase16e2b-postmigration-browser-evidence.json`: real-session role checks and exact HTTP statuses.
- `docs/phase16e2b-postmigration-test-evidence.json`: suite totals and boundaries.
- `docs/phase16e2b-sql-evidence.json`: refreshed isolated SQL results, including one explicit concurrency skip.

## Exact files changed

The preceding implementation changed these 26 files (still uncommitted):

```
backend/app/routes/admin.py
backend/app/routes/evaluate.py
backend/app/routes/materials.py
backend/app/services/supabase_service.py
backend/tests/phase16e1_audit.py
backend/tests/test_admin_review.py
backend/tests/test_phase16_security.py
backend/tests/test_phase16e2a_security.py
backend/tests/test_phase16e2b_persistence.py
backend/tests/phase16e2b_sql.mjs
backend/tests/phase16e2b-deno.d.ts
frontend/src/lib/practice-generation.ts
frontend/src/pages/student/Exercise.tsx
frontend/src/pages/student/GeneratePractice.tsx
frontend/tests/phase16e1-audit.test.tsx
frontend/tests/phase16e2b-generation.test.tsx
frontend/tests/phase16e2b-edge.test.tsx
frontend/tests/phase16e2b-edge-entrypoints.test.tsx
supabase/functions/approve-registration/index.ts
supabase/functions/create-teacher/index.ts
supabase/functions/_shared/auth-users.ts
supabase/functions/_shared/registration-approval.ts
supabase/migrations/005_phase16e2b_consistency.sql
docs/phase16e2b-report.md
docs/phase16e2b-offline-evidence.json
docs/phase16e2b-sql-evidence.json
```

This post-migration verification adds only these 12 audit/report files:

```
backend/tests/phase16e2b_deployed_source.py
backend/tests/phase16e2b_live_catalog.py
backend/tests/phase16e2b_live_catalog.sql
backend/tests/phase16e2b_postmigration.py
frontend/tests/phase16e2b-live.html
frontend/tests/phase16e2b-live.ts
docs/phase16e2b-deployed-source-evidence.json
docs/phase16e2b-live-catalog-evidence.json
docs/phase16e2b-postmigration-browser-evidence.json
docs/phase16e2b-postmigration-server-evidence.json
docs/phase16e2b-postmigration-test-evidence.json
docs/phase16e2b-postmigration-report.md
```

The existing isolated SQL evidence was regenerated; ignored frontend target inventory and build/Python caches were refreshed. Production code and migration 005 were not changed during verification. No dependencies, lockfiles or earlier migrations changed.
