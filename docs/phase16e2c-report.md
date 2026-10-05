# ULex Phase 16E.2C final report

5 October 2026, Asia/Jakarta. Branch **development**. Started from clean checkpoint `6f06e108853745b97978ad946b4e97c64a7132df`. All changes are uncommitted and ready for review.

**F8, F10 and F13 are closed in the implementation.** No remaining confirmed defect in those scoped findings. Recovery email delivery/redirect configuration remains a disclosed manual acceptance check; this report does not claim live recovery E2E.

## Audit and changes

**F8 root cause:** score existence was inferred from numeric truthiness or `> 0`. Missing skill/class averages defaulted to zero, conflating absence with real zero. Student Progress also explicitly excluded zero from weak areas; Teacher Dashboard excluded zero-average classes from its aggregate; Student Profile initialized best score to zero and could omit a valid all-zero best skill.

Shared `averageScore` returns NULL when no finite scored values exist, includes real zero, and excludes NULL. `hasScore` defensively filters unfinished rows alongside existing SQL `score IS NOT NULL` predicates. Student Dashboard/Progress/Profile and Teacher Dashboard/Students/StudentAnalytics use these semantics. Per-skill charts carry NULL for missing data and zero for real zero. Teacher overall average retains its existing average-of-class-averages calculation and now includes zero-average classes while excluding NULL classes. At-risk Student logic retains zero as below threshold. Zero-score skills appear in Areas to Practice; scores NULL never become completed zeroes. Layouts are preserved.

Student tests verify only zero, 0+80 => 40, empty rows and NULL-only rows across Dashboard/Progress/Profile. Teacher tests verify the same on Dashboard/Students/StudentAnalytics; two class averages 0 and 100 yield 50. Trend test confirms a Reading zero remains a real point; NULL excluded and missing Listening remains NULL. **Live Student Progress shows Reading 0% and Reading practice**, History includes existing completed zeroes, and a real zero PracticeDetail displays 0%, breakdown and feedback. No data was created to produce this evidence.

**F10 root cause:** ForgotPassword submitted only local `setSent(true)` and never called Auth. It now validates trimmed email, calls `supabase.auth.resetPasswordForEmail`, blocks duplicate submission with a ref plus disabled loading button, and reports success only after provider success. The success message is account-neutral: if an account exists, a link will be sent. Returned and thrown provider failures give an honest generic error without account enumeration or logging credentials.

The new public **/reset-password** route handles completion separately from AcceptInvite. A PASSWORD_RECOVERY event marks only its user ID in sessionStorage; no token, URL or password is stored there. The page checks that marker against server-verified `getUser()` and revalidates immediately before `updateUser({password})`. An ordinary signed-in session is insufficient. It requires an 8-character password and matching confirmation, prevents duplicate updates, clears password inputs/marker on successful update, signs out and redirects to Login. Login shows the success notice. Provider errors allow retry; sign-out failure after confirmed update reports that specific partial outcome. Password inputs exist only in React form state, are not persisted or logged. This does not alter Active-profile/role validation: recovery-session events with missing/inactive/invalid profiles still fail protected-route checks.

Auth tests cover validated request/redirect, success, returned/thrown provider errors, in-flight duplicate prevention, normal session denial, identity mismatch/expiration, recovery event after mount, short/mismatched passwords, successful/failed update, retry, duplicate update and sign-out failure. Existing AcceptInvite remains separate; its success/password setup and absent-session error are tested. Login/Register render in the live browser without submission. Register's writes and Login's credential/profile validation are unchanged; no real account or invitation created.

### Required redirect configuration / manual checks

The request sets `redirectTo` to **the current app origin plus /reset-password**. In Supabase Dashboard, Authentication URL Configuration must allow `http://localhost:8443/reset-password` for local testing and the deployed app's HTTPS `/reset-password` URL for production; an already permitted matching origin wildcard may cover it. SITE_URL must be the intended application URL. Confirm these settings manually before relying on recovery links. Dashboard configuration was not inspected/changed or silently assumed to be present. Custom recovery email templates must preserve Supabase's recovery confirmation URL/type so the SDK can establish PASSWORD_RECOVERY. Actual email delivery, callback consumption, password policy/rate limits and live password change are **SKIPPED**; mocked provider tests establish implementation correctness without sending email.

**F13 readiness:** removed fake delay timers, progress steps and claims of completed generation. The same configuration summary/card now says **Ready to start**, explains generation starts with Start Practice, and preserves chapter -> material -> skill -> Start -> Exercise. Start keeps the existing duplicate-click ref and new action ID; no AI is called on the configuration page.

**F13 direct entry:** Exercise now uses neutral **Practice Material / Chapter** fallback labels rather than Daily Conversation(s). Real navigation titles/skill remain preferred; existing missing-material error remains. No generation/evaluation/persistence architecture changed.

**F13 unfinished detail:** score NULL renders **Practice not completed**, no percentage, and no evaluated feedback, strengths, improvements or score breakdown even if stale fields exist. Safe date/title/skill/duration/level remain. Real zero renders normal 0% plus evaluated results. History retains completed-only query and Result's existing NULL-safe empty state.

## Regression coverage

| Area | Result and limit |
|---|---|
| Student Dashboard / Progress / Profile | PASS component fixtures for zero/mixed/NULL/empty data; live Progress/Profile read checks passed. |
| GeneratePractice / Exercise | PASS honest readiness, real navigation metadata/action ID and neutral direct-entry label. Existing six actual StrictMode/remount/retry/stale-response tests pass. No paid generation. |
| Result / History / PracticeDetail | PASS zero remains completed, NULL result absent, NULL detail unfinished with no feedback; live zero History/detail passed. Live NULL fixture not used. |
| Teacher Dashboard / Students / StudentAnalytics | PASS all zero/mixed/NULL/empty fixtures and zero-class aggregate. Live Teacher role-specific checks SKIPPED; no role change requested or real fixtures created. Recommendation workflow unchanged. |
| Login / Register / ForgotPassword | Live read/render checks PASS without credentials or submission. Reset request tested with mock Auth. Registration mutation/auth credential E2E skipped. |
| Recovery / AcceptInvite / role guards | PASS mocked update/error/session cases, separate invite regression and three new recovery/profile fail-closed checks. Live ordinary Student session was refused recovery form. |
| Security/core | Full frontend/backend and real isolated SQL suites PASS. JWT helpers, RLS, private Storage, hidden answer keys, private material download, migration 005, Edge source, action generation registry and RequireRole/AppContext are unchanged. No new browser exercise_questions query. |

Non-development /api/ai/test still returns 404 before AI in backend regressions. Production bundle has no /dev/ai-test or /api/ai/test strings. Isolated SQL reconfirms private Storage/answer-key/journal policies, Pending-only recommendation INSERT and 005 transactions. No fresh anonymous CDN/Storage HTTP scan was needed for these frontend changes; prior Phase 16E.2B live evidence remains the latest transport evidence and is not relabeled as new passes.

## Final verification

| Execution | PASS | FAIL | SKIPPED |
|---|---:|---:|---:|
| Complete frontend, 13 files | **152** | **0** | **0** |
| Focused F8 score/component tests | **31** | 0 | 0 |
| Focused Auth/reset/invite tests | **18** | 0 | 0 |
| Focused F13 practice component tests | **6** | 0 | 0 |
| Existing actual StrictMode tests | **6** | 0 | 0 |
| New recovery role/profile checks | **3** | 0 | 0 |
| Complete backend | **69** | **0** | **0** |
| Isolated PostgreSQL migrations 001–005 | **29** | **0** | **1** |

Focused tests are included in the full 152, not additional unique passes. Combined four focused F8/Auth/F13/StrictMode files: **61/61**. SQL skip is true simultaneous multi-connection contention (PGlite is single connection). Existing SQL evidence was regenerated, verified identical and preserved; no earlier report/evidence changed.

Frontend TypeScript (`npm exec tsc -- --noEmit`), Edge TypeScript (unchanged Edge SDK types with test-only Deno ambient), Python compile, production build and git diff check **PASS**. Deno CLI remains unavailable. Production JS approximately 1,197.37 kB (317.67 kB gzip); existing native-config and >500 kB chunk warnings remain. A temporary PracticeDetail encoding/line-ending issue found by build/diff checks was repaired; final sources are valid UTF-8 and checks pass.

## Exact files changed in this phase

- `docs/phase16e2c-evidence.json`
- `docs/phase16e2c-report.md`
- `frontend/src/lib/password-recovery.ts`
- `frontend/src/lib/scores.ts`
- `frontend/src/pages/auth/ForgotPassword.tsx`
- `frontend/src/pages/auth/Login.tsx`
- `frontend/src/pages/auth/ResetPassword.tsx`
- `frontend/src/pages/student/Dashboard.tsx`
- `frontend/src/pages/student/Exercise.tsx`
- `frontend/src/pages/student/GeneratePractice.tsx`
- `frontend/src/pages/student/PracticeDetail.tsx`
- `frontend/src/pages/student/Profile.tsx`
- `frontend/src/pages/student/Progress.tsx`
- `frontend/src/pages/teacher/Dashboard.tsx`
- `frontend/src/pages/teacher/StudentAnalytics.tsx`
- `frontend/src/pages/teacher/Students.tsx`
- `frontend/src/routes.tsx`
- `frontend/tests/auth-routes.test.tsx`
- `frontend/tests/phase16e1-audit.test.tsx`
- `frontend/tests/phase16e2a-routes.test.tsx`
- `frontend/tests/phase16e2c-auth.test.tsx`
- `frontend/tests/phase16e2c-practice.test.tsx`
- `frontend/tests/phase16e2c-scores.test.tsx`

New implementation files: scores.ts, password-recovery.ts and ResetPassword.tsx. New focused tests: phase16e2c-scores/auth/practice. Historical defect-reproducer expectations were updated to assert the repaired behavior; route mocks now supply the Auth observer required by the new recovery helper. AppContext/RequireRole, backend, migrations, deployed Edge Functions, Supabase client credentials/config and dependency manifests/lockfiles remain untouched.

No deployment, database policy/schema change, live email/password/account mutation, invitation, rotation, commit, push or merge. No Phase 16E.3 work started. **Stopped after Phase 16E.2C.**
