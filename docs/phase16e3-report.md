# ULex Phase 16E.3 — Final system acceptance

Audit execution: 2026-10-05; resumed and finalized 2026-10-06 (Asia/Jakarta). Decision: **ACCEPTED WITH NON-BLOCKING LIMITATIONS**, subject to the explicit verification limits below. No confirmed P0/P1 security, authorization, private-file, answer-key, privileged-workflow or core exercise blocker was found in the checks performed. This is acceptance of the current implementation and verified deployment components; it is not a claim that skipped live mutations or paid services were exercised.

## Git and source baseline

- Branch: **development**. Working tree began clean.
- HEAD, unchanged: `d0485ffc623bf6025b3b4c3d0320cbe6f642b233`.
- Main, unchanged: `43f380eeec8c6fededc83222d1a32a6ec1649c18`.
- Migrations 001–005 present. No production source, schema, RLS, Storage policy, dependency or deployment change in this acceptance phase.
- Current changes are new audit harnesses and evidence/report artifacts only. No commit, push, merge, rotation or Phase 17 work.
- Student/Teacher/Admin pages use Supabase/backend data, current Auth/profile context or real navigation results. No production mock import was found. Static public copy, reference options, empty-state labels and configuration defaults are not represented as database data.

## Findings F1–F13

PASS below means CLOSED at the implementation/deployed architecture level supported by the cited tests. Individual live verification gaps remain explicitly SKIPPED.

| Finding | Result | Evidence and limit |
|---|---|---|
| F1 material authorization | **PASS / CLOSED** | All three scoped material objects: direct authenticated GET 400 for Student, Teacher and Admin; anonymous current/retired GET 400 with no PDF. Historical Student unenrolled signing 403 and same-object direct GET 400. Authorized signing/GET 200. |
| F2 private generation | **PASS / CLOSED** | Service-role GET and actual PDF extraction succeed for all three materials. Four skills × legacy URL/private-path locator: 8/8 real private-extraction checks, with AI and persistence mocked afterward; public HTTP forbidden. |
| F3 developer AI exposure | **PASS / CLOSED** | Non-development backend test endpoint returns 404 before AI in regressions. Production bundle contains neither `/dev/ai-test` nor `/api/ai/test`; frontend route is DEV-gated. No production server deployment was performed. |
| F4 Pending-only recommendations | **PASS / CLOSED structurally** | Fresh live catalog has both restrictive and permissive Active-Teacher/own-teacher/taught-Student/Pending INSERT predicates. Isolated PostgreSQL allows Pending and denies Approved/Rejected. Live helper checks pass. Live INSERT remains SKIPPED. |
| F5 atomic recommendation review | **PASS / CLOSED** | Live RPC body matches 005; JWT-bound backend calls one transaction. Isolated approve/reject, stale state, inactive user, zero-match and second-write rollback tests pass. Browser-role denial and no-effect Admin invalid/missing-target checks pass. |
| F6 approval recovery/idempotency | **PASS / CLOSED** | Independently downloaded deployed approve-registration v5 matches local entry/shared helpers, uses begin/complete RPCs and paginated Auth lookup. Live 005 bodies match. Isolated reconciliation, retry, conflicting identity, rollback and duplicate-enrollment tests pass. Live non-Pending Edge request returns 409 without invitation. |
| F7 evaluation persistence | **PASS / CLOSED** | All four skills update the same owned session; zero/wrong returned row cannot report success. Regression suite verifies row identity and ownership; no live paid evaluation mutation. |
| F8 zero-score analytics | **PASS / CLOSED** | 31 component score tests cover zero/mixed/NULL/empty data. Student and Teacher live pages load; actual completed-zero detail shows 0%, unfinished detail shows no evaluated result. NULL is excluded from completed averages. |
| F9 material deletion | **PASS / CLOSED** | Storage failure preserves metadata; missing material 404; missing DB delete and post-Storage DB failure report honest errors. No-effect live missing-target DELETE returns 404 for all roles. Real deletion SKIPPED. |
| F10 password recovery | **PASS / CLOSED implementation** | Real provider reset request, recovery-only form, validation, password update, sign-out and login redirect covered by Auth tests. Ordinary Student session rejected live. Email delivery/link consumption/password change and localhost allow-list configuration remain unverified. |
| F11 capacity/Auth pagination | **PASS / CLOSED** | Live BEFORE INSERT OR UPDATE capacity trigger enabled; composite enrollment PK intact; trigger body matches 005. Both deployed Edge v5 functions use shared paginated lookup. Isolated capacity/seat-taken tests pass. True multi-connection contention SKIPPED. |
| F12 duplicate generation | **PASS / CLOSED within intended scope** | Six actual StrictMode/remount/retry/stale-response component tests pass. One logical Start shares one request; successful generation creates one linked session/question. This is not a full-reload/multi-tab distributed idempotency guarantee. |
| F13 readiness/direct-entry/unfinished detail | **PASS / CLOSED** | Honest Ready to start page verified live; no simulated completed-generation timer. Neutral Exercise fallback and preserved real metadata tested. Live NULL detail displays Practice not completed; zero remains a completed result. |

## Auth, pages and role boundaries

Fresh real Active Student, Teacher and Admin sessions were verified with Auth and profile reads. Each role's root and nested attempts to enter the other roles redirected to its own area. All page checks used fresh document navigation, including nested URLs, and waited for settled content without visible load failures. This verifies local Vite document routing; deployed-host SPA rewrite configuration remains a deployment concern.

Student pages passed: Dashboard, ChooseChapter, ChooseMaterial, MaterialDetail, GeneratePractice, History, Progress, Profile, Result missing-state safety, completed-zero PracticeDetail and unfinished PracticeDetail. Exercise/Result success paths are covered with component/backend tests; live paid generation and persistence were not triggered.

Teacher pages passed: Dashboard, Students, StudentAnalytics, Materials, AddMaterial, LevelRecommendation and Profile. The live Teacher sees two taught classes, three materials, its own profile plus the taught Student, and 24 permitted sessions: 18 taught-Student sessions plus six own historical sessions. Migration 002 explicitly permits own-session SELECT. The initial audit assertion omitted that allowance; only the audit expectation was corrected and rerun, with no product or policy change. No other Teacher-owned class exists for a live cross-Teacher negative fixture.

Admin pages passed: Dashboard, Registrations, RegistrationDetail, Classes, Students, StudentDetail, Teachers, Levels, Recommendations, Profile and RecommendationReview's safe missing-record state. Populated RecommendationReview is SKIPPED because there are zero current recommendations. Management counts match trusted inventory: seven profiles, two classes, one enrollment, three materials, 24 sessions, four registrations and zero recommendations. Admin browser answer-key visibility remains zero.

Inactive/invalid profile and recovery-session fail-closed behavior passes automated route/backend/SQL regression. Live inactive-account login is SKIPPED; no real profile was disabled for testing.

Logged-out completion on 2026-10-06: **21 PASS, 0 FAIL, 0 SKIPPED**. Landing, Login, Register, Forgot Password, Reset Password and Accept Invite load without a visible application error. Reset Password refuses an invalid/non-recovery context. Student/Teacher/Admin roots and nested profile routes redirect to Login; all child routes inherit the same tested role guard. Eight private-table anonymous reads return 200 with zero rows. No forms were submitted. The browser was left signed out at Login.

## Four-skill flow

| Skill | Verified path | Live paid E2E |
|---|---|---|
| Reading | Authorized private extraction → mocked generation → exactly one linked session/question; objective answer evaluated server-side → same owned session update → result/progress component handling | SKIPPED |
| Writing | Same private generation/persistence path; mocked rubric evaluation → same owned session update | SKIPPED |
| Listening | Same private generation/persistence path; objective evaluation → same owned session update; existing TTS integration retained | SKIPPED, including actual TTS playback |
| Speaking | Same private generation/persistence path; transcript-only evaluation → same owned session update; existing Whisper integration retained | SKIPPED, including actual microphone/Whisper execution |

The real private extraction checks and mocked evaluation/component tests establish successive parts of the flow; they are not one live database-writing end-to-end run. Unauthorized generation returns 403 before download, AI or persistence. Correct indices remain backend-only.

## Live RLS and Storage

Anonymous reads of profiles, classes, class_students, materials, practice_sessions, level_recommendations, registrations and exercise_questions returned HTTP 200 with **zero rows**. This is successful RLS filtering, not data exposure. Student returned rows were checked against own/enrolled inventory; Teacher against taught relationships plus the existing own-session allowance. Admin received intended management inventory. Every browser role, including Admin, received zero exercise_questions/correct_index rows. Trusted backend/service-role reads still returned 30 question rows, including 11 objective keys; values were not printed.

Both material and payment-proof buckets are private. All three database material locators match their rotated scoped destinations and recorded source hashes. Service GET returns 200/PDF and real extraction produces respectively 47 pages/50,026 characters, one page/1,688 characters and five pages/9,455 characters.

Actual anonymous GET of **all three current and all three retired material locators** returns 400/no PDF bytes. Cache-busted current GETs also return 400; observed CDN status is BYPASS. No residual legacy cached PDF exposure was observed. No rotation was executed.

Direct Student/Teacher/Admin material GETs return 400, including otherwise authorized materials. Direct listing returns 200 with zero objects. Authorized backend signing and signed PDF GET return 200 for enrolled Student materials and all three Teacher/Admin-authorized materials. Signed URLs are separate from direct browser Storage authorization.

Both inventoried payment proofs return anonymous actual GET 400. Student and Teacher direct proof GET return 400 and backend signing returns 403. Admin direct GET returns 400; authorized backend signing and signed GET return 200 for the tested proof.

Direct live Storage INSERT/DELETE is SKIPPED without a disposable fixture; restrictive browser write denial is verified structurally/isolated. Authorized writes remain backend endpoints. No existing object was deleted or replaced.

## Privileged workflows and deployed state

Fresh read-only live catalog checks confirm migration 005's review, begin-approval, complete-approval and capacity function bodies exactly match local SQL. SECURITY DEFINER functions retain explicit empty search_path. Intended authenticated RPC ACLs, private provisioning journal RLS/no browser read grants, enabled capacity trigger and enrollment composite key are present. Canonical Active-profile helpers are retained.

Independent deployed source download confirms approve-registration **v5 ACTIVE** and create-teacher **v5 ACTIVE**, with all expected entry/shared files matching normalized local hashes. Both use shared paginated Auth lookup; no first-page-only lookup remains. Approval uses begin/complete provisioning RPCs and retry/reconciliation protection. Teacher creation retains trusted Admin authorization, duplicate identity checks and failure handling. No deployment was performed in this phase.

Live Student/Teacher approval/review probes return 403; anonymous review returns 401. Admin invalid review decision returns 400/23514; missing backend review returns 404. Missing begin/complete targets return raw PostgREST 500/P0002, the expected controlled no-row SQL exception, without mutation. Already Approved registration begin returns 400/23514 and deployed Edge approval returns 409. Browser journal access is denied. No invitations, accounts, enrollment, CEFR, approvals or recommendation rows were created/changed.

Anonymous registration INSERT remains constrained to Pending status/payment, no assigned class and no rejection reason. Teacher Pending submission alone cannot update Student CEFR; Admin review is atomic. Live registration, Teacher creation and recommendation mutation E2E are SKIPPED; isolated SQL and mocked Edge/component tests cover success, retries and failure paths.

## Password recovery and source security scan

ForgotPassword calls resetPasswordForEmail with the current origin's `/reset-password`, waits for provider success and uses neutral wording. ResetPassword requires a verified matching recovery context, rejects ordinary sessions, validates length/matching passwords, calls updateUser, clears recovery state, signs out and redirects to Login. Error and partial sign-out-failure paths are tested.

**Local Supabase redirect allow-list: UNVERIFIED**; the user has not confirmed `http://localhost:8443/reset-password`, and Dashboard configuration was not changed. Actual email delivery/callback/password-change E2E is SKIPPED. Production redirect is **not applicable until deployment**, when the real HTTPS callback and SPA rewrite must be configured. These are explicit operational verification limits; provider recovery is not claimed live-complete.

The tracked-source scan examined 188 files: no tracked private environment file, OpenAI key literal, Supabase secret literal, JWT literal or private-key pattern; no production mock import, browser answer-key query, unsafe HTML injection or explicit token logging pattern found. Normal publishable Supabase configuration is not a secret. This is a current-tree pattern/source audit, not a complete Git-history secret audit.

Register.tsx still uses getPublicUrl to construct a stored payment-proof locator. It neither makes the bucket public nor performs a public read; backend signing parses the locator and live anonymous GET is denied. This is legacy locator naming, not confirmed exposure. Existing diagnostics log session IDs/scores or provider errors, not explicit access/refresh tokens; no claim is made that every possible third-party error payload is exhaustively audited.

## Test and build results

All complete suites were freshly run during Phase 16E.3; focused subsets are included, not additional unique tests.

| Suite/check | PASS | FAIL | SKIPPED |
|---|---:|---:|---:|
| Frontend, 13 files (`npm test`) | **152** | **0** | **0** |
| Complete available backend unittest suite | **69** | **0** | **0** |
| Isolated PostgreSQL/PGlite migrations 001–005 | **29** | **0** | **1** |
| Student live Storage/RPC + RLS/pages | **54** | **0** | **3** |
| Teacher live Storage/RPC + RLS/pages | **47** | **0** | **5** |
| Admin live Storage/RPC + RLS/pages | **57** | **0** | **4** |
| Logged-out public routes + RLS | **21** | **0** | **0** |

Frontend TypeScript, Edge TypeScript, Python compile, production build and git diff --check: **PASS**. Edge checks use installed SDK TypeScript definitions and a test-only Deno ambient declaration; Deno CLI itself is unavailable. SQL skip is true simultaneous multi-connection contention: PGlite is single-connection, although serialized competing finalizations and locking code are tested. The original historical Phase 15F 35-test suite is not separately present in this checkout; 69 is the complete available backend suite, not an invented 104 total.

Production JS is approximately 1,197.37 kB (317.67 kB gzip). Existing native-config and >500 kB chunk warnings remain non-blocking. Developer test routes are absent from the built bundle. Python compile and diff checks were repeated after audit artifacts were added; production code was unchanged.

## Limits and final decision

Skipped live work: paid OpenAI/Whisper/TTS E2E and resulting persistence; real invitations/accounts/registration approval/recommendation review/capacity mutations; direct Storage writes/deletes; live Teacher Pending/Approved/Rejected INSERT; inactive-account login; cross-Teacher fixture; populated Admin recommendation review; password recovery email/link/password change. Admin cross-class material denial is not applicable because Admin is authorized for every class. Allow-list configuration remains unverified. Production hosting/recovery configuration is pending deployment. None of these skips is silently converted to a live PASS.

No new confirmed application blocker was found. F1–F13 remain CLOSED at the scope stated in the findings matrix. **Final decision: ACCEPTED WITH NON-BLOCKING LIMITATIONS.** No deployment, commit, push, merge or Phase 17 work was performed.

Evidence files: phase16e3-browser-evidence.json, phase16e3-server-evidence.json, phase16e3-live-catalog-evidence.json, phase16e3-deployed-source-evidence.json, phase16e3-sql-evidence.json and phase16e3-source-scan.json in this directory. Browser evidence stores counts/statuses, not credentials, identifiers, private contents or object URLs.

## Exact files added in Phase 16E.3

- backend/tests/phase16e3_acceptance.py
- backend/tests/phase16e3_inventory.py
- backend/tests/phase16e3_source_scan.py
- backend/tests/phase16e3_sql.mjs
- docs/phase16e3-browser-evidence.json
- docs/phase16e3-deployed-source-evidence.json
- docs/phase16e3-live-catalog-evidence.json
- docs/phase16e3-report.md
- docs/phase16e3-server-evidence.json
- docs/phase16e3-source-scan.json
- docs/phase16e3-sql-evidence.json
- frontend/tests/phase16e3-live.html
- frontend/tests/phase16e3-live.ts

The ignored local target inventory was refreshed for the read-only harness; it contains no credentials and is not part of the production build. Prior reports/evidence and all tracked production files remain unchanged. Temporary CLI download metadata was removed. Completed Student/Teacher/Admin checks and automated suites were preserved across the interruption and were not rerun on resumption.
