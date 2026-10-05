# ULex Phase 16E.2B final deployment verification

5 October 2026, Asia/Jakarta. Branch **development**. Changes remain uncommitted. **F5 CLOSED; F6 CLOSED; F7 CLOSED; F9 CLOSED; F11 CLOSED; F12 CLOSED**, at the implementation/deployed architecture level described below. Migration 005 is live. The previously reported Edge deployment gap is resolved.

No real invitation, account creation, registration approval, CEFR change, enrollment, material deletion or rotation was performed. Mutation E2E remains SKIPPED without a designated disposable fixture. Closure does not claim that skipped E2E or simultaneous multi-connection testing was performed.

## Deployed version and source verification

Independent read-only Management API downloads confirm:

| Function | Deployed version | Status | Files exactly matching tested local source |
|---|---:|---|---|
| approve-registration | **5** | **ACTIVE** | index.ts, _shared/registration-approval.ts, _shared/auth-users.ts |
| create-teacher | **5** | **ACTIVE** | index.ts, _shared/auth-users.ts |

Each file matches after newline normalization and is individually SHA-256 fingerprinted in `phase16e2b-deployed-source-evidence.json`. Bundles were downloaded independently, preventing a shared helper from a different function masking a missing deployed file. Agent performed no deployment.

Approval entrypoint invokes the shared approval workflow. That workflow calls `begin_registration_approval`, uses `findAuthUser`, sends an invitation only when lookup confirms absence, reconciles ambiguous invitation outcomes through another lookup, and calls `complete_registration_approval`. It requires confirmed final Approved persistence. Both bundles include the shared successive-page loop with explicit `page` and `perPage:100`; a full page continues to the next page and an empty/short page ends lookup. No old no-argument `admin.listUsers()` remains.

Fresh read-only live catalog checks confirm all four migration 005 function bodies match the migration: review_level_recommendation(uuid,text), begin_registration_approval(uuid,uuid), complete_registration_approval(uuid,uuid,uuid), enforce_class_capacity(). SECURITY DEFINER functions pin empty search_path. RPC authorization grants and Active Admin checks remain intact. The journal exists, has RLS, and has no browser SELECT grants. Its private contents were not printed. The capacity guard remains enabled BEFORE INSERT OR UPDATE on class_students, including trusted/service-role writes; enrollment PK remains (class_id,student_id). Migration 005 was not edited or reapplied by the agent.

## Closure decisions and acceptance limits

| Finding | Final result | Verified evidence | Live mutation limit |
|---|---|---|---|
| F5 | **CLOSED** | Current backend uses one caller-JWT SQL transaction without old compensated writes. Fresh full/focused tests verify atomic approval/CEFR change, rejection without CEFR change, duplicates, stale/zero-match rows and rollback. Live SQL body matches. Earlier real-role probes confirm anon 401, Teacher/Student 403, Admin reaches intended path. | Real Pending approve/reject remains SKIPPED; no disposable recommendation. |
| F6 | **CLOSED at deployed architecture level** | Exact deployed workflow plus live SQL journal/guards implement retry/reconciliation, verified identity/provenance, Pending-only begin, rejection protection, atomic provisioning, replay and conflict rejection. Composite PK and idempotent enrollment prevent duplicates. Isolated SQL and helper/real-entrypoint tests rerun successfully. | Invitation, account creation, completion/reconciliation and identity-conflict mutations remain SKIPPED live. Earlier Admin non-Pending RPC returned 400/23514; that live SQL body is unchanged. New Admin Edge non-Pending E2E was not rerun; exact deployed-source matching and entrypoint tests supply architecture evidence. |
| F7 | **CLOSED** | Missing/zero/wrong session UPDATE returns 409, never success. Same session persistence for all four skills and deterministic Reading/Listeningâ€”including zero scoresâ€”pass. Keys remain server-side. | Live evaluation writes SKIPPED; current-code HTTP tests exercise persistence with injected transport/AI. |
| F9 | **CLOSED** | Missing material 404; Teacher ownership/taught-class/scoped guards retained. Storage failure 502 prevents metadata delete; zero-row metadata 409; post-Storage DB failure 502; success requires matching deleted row. Direct browser Storage remains denied. | Real deletion SKIPPED. Storage/DB cannot commit together; explicit failure and cleanup retry remain documented. |
| F11 | **CLOSED at deployed architecture level** | Both deployed functions use tested paginated lookup. Later-page match, full-then-empty, errors, duplicate Teacher and conflicting Student tests pass. Live capacity trigger/helper/PK verified; isolated SQL below/full capacity, idempotency and competing finalizations pass. | Live enrollment/capacity mutations SKIPPED; one SQL simultaneous multi-connection contention check SKIPPED because PGlite is single connection. |
| F12 | **CLOSED** | Six actual React StrictMode lifecycle tests pass: one logical Start request, shared same-action remount, stale suppression, failure retry, new action. StrictMode remains enabled. Backend skill/locator cases confirm one linked session/question write pair per request using mocked persistence. | Live generation writes SKIPPED to avoid paid AI/new data. Browser-runtime deduplication is not distributed idempotency across reloads/tabs/ambiguous server outcomes. |

Auth invitations are outside the PostgreSQL transaction. A delivered invitation cannot be recalled; journal provenance enables safe retry when finalization fails. Unverifiable legacy Auth-only identities fail safely. Capacity preparation is not a seat reservation; completion rechecks under lock. These are explicit operational boundaries, not claims of external-system rollback.

## Critical security regression

Fresh server checks reconfirm private materials and payment-proofs buckets, anonymous actual GET denial for current/retired PDFs, private service-role reads/parsing, and trusted answer-key access. Fresh Student browser checks reconfirm direct Storage denial and cross-class authorization. The immediately preceding Admin/Teacher live evidence is retained as earlier evidence, not counted as new post-deployment passes; their policies and migration architecture remain unchanged and the rerun isolated SQL covers every browser role.

- All three current and all three old material locators: anonymous actual GET **400/no PDF**, CDN **BYPASS**. All current database locators match scoped private rotation destinations; service-role GET **200** and parsing succeeds for all three.
- Student direct current-object GETs, enrolled and historical unenrolled: **400/no PDF**. Historical cross-class signing **403**. Enrolled backend signing/signed GET/extraction **200**. Earlier Teacher/Admin direct GETs for all three were **400**, signing/signed GET/extraction **200**.
- Reading/Writing/Listening/Speaking reach real private PDF extraction with legacy URL syntax and plain scoped locator, public HTTP forbidden (**8/8 PASS**); AI and inserts mocked, no paid AI/live persistence. Unauthorized generation denies before extraction/AI.
- Existing proof anonymous actual GETs **400**. Student direct proof GET **400**, signing **403**; earlier Teacher **400/403**, Admin signing/signed GET **200**. Both buckets remain private.
- Anon/Student answer-key queries return HTTP **200 with zero visible rows**; earlier Teacher/Admin also zero. Isolated SQL verifies all browser roles. Trusted backend/service-role keys remain functional. Do not interpret empty RLS results as an HTTP 403.
- Non-development `/api/ai/test` returns **404** before AI in backend regression tests. Production bundle contains neither `/dev/ai-test` nor `/api/ai/test` strings. No remote production app deployment was performed.
- Fresh live PostgreSQL catalog confirms restrictive and permissive Teacher INSERT policies require canonical Active Teacher, own teacher_id, taught Student and **Pending** status. Isolated SQL permits Pending and denies Approved/Rejected. Live INSERT remains **SKIPPED**, so structural policy closure is distinguished from the mutation verification gap.

## Final test totals

| Execution | PASS | FAIL | SKIPPED |
|---|---:|---:|---:|
| Complete frontend, 10 files | **94** | 0 | 0 |
| Complete backend | **69** | 0 | 0 |
| Isolated PostgreSQL migrations 001â€“005 | **29** | 0 | **1** |
| Focused Edge/helpers/StrictMode, subset of frontend | **26** | 0 | 0 |
| Focused backend review/persistence/security, subset of backend | **39** | 0 | 0 |
| Fresh post-deployment Student browser | **24** | 0 | **2** |

Frontend TypeScript, Edge TypeScript, Python compile and production build **PASS**. Edge typing uses installed Supabase SDK types plus minimal test-only Deno ambient declarations; Deno CLI is unavailable. Existing Vite native-loader and bundle-size warnings remain. Developer strings are absent from production JS. Focused totals are subsets, not additional unique test counts.

## Remaining scope and changed files

Only the original application findings **F8/F10/F13** remain unresolved: zero-score analytics display, fake Forgot Password, and fake readiness/direct-entry fallback/unfinished PracticeDetail. The Phase 16E.2B Edge deployment gap is now resolved. Skipped live mutation/concurrency checks remain acceptance evidence limits, not hidden passes.

No production code or migration was modified during this deployment verification. The deployed-source audit was strengthened in `backend/tests/phase16e2b_deployed_source.py`; refreshed artifacts are `docs/phase16e2b-deployed-source-evidence.json`, `docs/phase16e2b-live-catalog-evidence.json`, `docs/phase16e2b-postmigration-server-evidence.json` and regenerated `docs/phase16e2b-sql-evidence.json`. New final artifacts are this report and `docs/phase16e2b-final-evidence.json`. Ignored target/build/Python caches were refreshed; CLI-created local project-link cache was removed. The exact 38-file preceding implementation/post-migration inventory is preserved in `docs/phase16e2b-postmigration-report.md`; that historical report's deployment-gap conclusion is superseded here.

Stopped after verification. No Phase 16E.2C, commit, push, merge, invitations, accounts, database/Storage mutations or rotation.
