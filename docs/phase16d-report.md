# ULex Phase 16D — Admin real-data integration

Verified 2026-10-04 on `development`. Started from a clean working tree at `cf05d86` (Phase 16C). All changes remain uncommitted. No push, merge, deployment, schema/policy migration, bucket change, or Phase 16E work was performed.

Implementation is complete with the live verification limitations below. The existing Admin layout, cards, responsive lists, and navigation remain. No production page imports `mock.ts`; the file itself remains available.

## Audit before editing and final page results
   
| Page | Initial classification / mock references | Final sources and behavior |
|---|---|---|
| Dashboard | Mock/hardcoded: `registrations`, `recommendations`, `adminStudents`, `adminTeachers`; fixed metrics | `profiles.role` counts Students/Teachers; `registrations.status=Pending`; `classes.status=Active`; actual recent registrations and pending recommendations; `materials` count; completed `practice_sessions.score IS NOT NULL`; rounded average including zero scores. |
| Registrations | Already real | Existing registration fields and descending `created_at` list retained. Empty-state wording now reflects the all-status list. |
| RegistrationDetail | Already real | Existing identity, payment/status metadata, notes and class selection retained. Private proof through backend signing. Trusted approval Edge Function retained; partial/warning responses no longer show success. Rejection requires a matched Pending row. Route changes clear stale proof/action state. Class read failures are explicit. |
| Classes | Already real; unsupported Inactive/deletion operations | Actual class name/description/capacity/status, Teacher from `profiles`, enrollment count from `class_students`. Create, name/description edit and Teacher assignment retained. Required Teacher matches database NOT NULL; capacity must be a positive integer. Updates must return a matched row. Teacher-fetch failures no longer masquerade as an empty Teacher list. |
| Students | Mock: `adminStudents` | Student `profiles`, all enrolled class names via `class_students` and `classes`; actual CEFR/status. Completed count and mean are derived only from scored sessions. Search, loading/error/retry/empty states retained or added within existing structure. |
| StudentDetail | Mock: `adminStudents`, `adminClasses`, `cefrLevels`; local fake save | Real target Student identity/NIM/email/phone, enrollment, CEFR label, completed count, mean and status. Missing level/history displays `—`/0. Unsupported Edit/Deactivate controls disabled; no fake success toast. No exercise-question query. |
| Teachers | Already real | Existing real Teacher profiles and trusted `create-teacher` invite flow retained. Creation requires explicit success; duplicate/invite failures remain errors. Existing list has no assigned-class-count field; assignments remain displayed on Classes. |
| Levels | Mock: `cefrLevels`, `adminStudents` | Actual `cefr_levels.code,label,tier,description`; Student counts from `profiles.cefr_level`. Canonical A1–C2, informational/read-only. Fixed tier captions/colors are presentation constants, not invented analytics. |
| Recommendations | Mock: `recommendations` | Persisted `level_recommendations`; names resolved from `profiles`; actual levels/date/status; Pending/Approved/Rejected views. Reason/snapshot/trend are available in detail. Honest empty states. |
| RecommendationReview | Mock: `recommendations`; local-only Approved/Rejected state | Reads stored reason, level pair, `performance_snapshot`, `trend_note`, `created_at`, Student/Teacher names. Missing/invalid snapshot entries are omitted honestly. Admin-only trusted backend review persists decisions. Loading/not-found/error/in-flight/already-processed states; stale requests cannot show success on a different route. |
| Profile | Partially real context identity with hardcoded fallbacks and fake save | Actual Admin profile/name/role/status, current authenticated email with stored-email fallback. Read-only account fields and disabled Save; no fake identity or save toast. |

Six mock-backed pages and the partially real Profile were converted. Four already-real pages were preserved with small defect fixes; none of the eleven Admin page files is entirely unchanged. Existing Edge Functions, database migrations, AppContext, route guards, AppShell, Supabase client, Student production pages, and AI/exercise routes remain unchanged.

## Trusted workflows and consistency

Registration approval still calls `approve-registration` with the Admin's personal JWT and publishable API key. The existing Edge Function verifies an active Admin, checks Pending registration/active class, creates the Auth invitation and Student profile/enrollment, and updates registration status with compensation for earlier failures. Its final status-write failure can return HTTP 207 with a warning; the frontend now displays that warning as incomplete work rather than approval success. This existing multi-service flow is not atomic. Live account creation, new invitations and real registration status transitions were not performed in this run.

Teacher creation still calls `create-teacher`, which verifies an active Admin and handles privileged Auth/profile creation server-side. No password or service-role key is put in browser code. Failed or unconfirmed responses cannot display creation success.

New local backend route: `POST /api/admin/recommendations/{UUID}/review`, body `{decision: "approve" | "reject"}`. It uses the existing verified JWT identity and active-profile gate; Students/Teachers receive 403 and unauthenticated requests 401. The request cannot supply a Student ID, target level, role, or extra privileged fields.

Approval validates the stored Student and canonical target, rejects stale non-null current levels, conditionally claims the Pending recommendation using its stored Student/level pair, and updates only the Student CEFR using a comparison against the previously read value. An unset initial CEFR uses `is.null`, supporting the existing Teacher form's A1 baseline without inventing a stored current level. Persisted Student and recommendation are read back before success. Failure restores the recommendation to Pending when safe; uncertain/failed compensation reports reconciliation, never success. Changed recommendation targets or Student IDs cannot use stale reads.

Rejection conditionally persists Rejected and never writes the Student profile. Completed recommendations cannot be processed twice. Teacher recommendations remain advisory until review.

**This is compensated REST persistence, not a SQL transaction.** Bounded per-process locks and conditional row filters reduce duplicate/concurrent writes, but a process crash or network ambiguity between operations can leave Approved with an unchanged CEFR. An administrator must reconcile such a case; automatic crash recovery is not implemented. Existing direct Admin recommendation UPDATE policy also remains, so direct administrative changes can bypass the two-row workflow. Production should eventually use a database transaction/RPC if atomicity is required; no such migration was added here.

Offline tests verify approval, rejection, CEFR changes, stale/conflicting records, duplicate processing, zero matched updates, rollback failures, and a timeout after a committed write. **Real Teacher-created recommendation approval/rejection and resulting live CEFR changes were SKIPPED:** the deployed recommendation table contained zero rows. Simulated persisted-state tests are not counted as live E2E.

## Schema compatibility and unsupported fields

The actual `cefr_levels` columns are `code,label,tier,description`, confirmed against both migration and deployed field names. The existing Teacher recommendation form queried nonexistent `name` and `sort_order`. Its only production-page compatibility change is selecting `name:label` and ordering by `code`; no Teacher workflow/security/layout rewrite.

- Class schema permits only Active; no real Inactive toggle exists. Existing capacity display/create and Teacher assignment remain. No DELETE class grant/policy or existing delete control exists; this report does not claim full destructive CRUD.
- Profile status supports Active/Needs Attention, not Inactive. Browser profile UPDATE is not granted/policy-supported. Student editing/deactivation and Admin profile editing remain disabled.
- No recommendation rejection-note/reviewer/review-time columns exist. The rejection panel states that a note is not stored; it no longer collects a fake persisted reason.
- No growth/comparison percentages or invented history are shown. Dashboard weekly activity means distinct Students with scored sessions whose **created_at** falls since local Monday midnight; there is no completion-time or login-activity field. Overall practice metrics count all scored rows as specified.
- New aggregate loaders paginate in batches of 500, preserving zero scores and failing on query errors rather than reporting fabricated zero metrics. Existing registration/Teacher/class lists retain their earlier Supabase list queries and remain subject to the server row limit at larger scale.

## Live access and Storage evidence

Used the user's existing authenticated Admin session at `http://localhost:8443`; credentials/tokens/signed URLs were never printed. A dev-only harness outside production entrypoints performs checks and emits only status/count results.

| Live check | Observed result |
|---|---|
| Verified active Admin | PASS; Auth identity and active Admin profile verified in-page |
| Admin SELECT profiles/classes/registrations/practice_sessions/cefr_levels/materials/class_students | PASS; HTTP 200 with visible stored rows |
| Admin SELECT level_recommendations | PASS for request availability (200, zero rows); populated-history visibility remains unverified |
| Admin and anonymous exercise_questions including correct_index | PASS; 200 with zero rows for both. Trusted read-only existence check independently confirmed **7 non-null answer-key rows**. No key values fetched into the report. |
| Anonymous profiles/practice_sessions/registrations/classes/materials/class_students SELECT | PASS; 200 with zero rows, while Admin can see stored rows |
| Anonymous recommendations SELECT | PASS for zero-row result; table is empty, so populated-table isolation relies on unchanged policy inspection until a real recommendation exists |
| Admin same-value class description / registration status UPDATE | PASS; 200, exactly one matched row each. Values unchanged; updates can still fire triggers. |
| Admin UPDATE real recommendation | SKIPPED; no stored recommendation |
| Anonymous recommendation review | PASS; 401 |
| Admin trusted review endpoint with nonexistent UUID | PASS; authenticated 404, safe missing-row handling |
| Materials and payment-proofs public object URLs | PASS; unauthenticated HEAD 400 for existing stored objects |
| Admin materials/payment-proofs signed URLs | PASS; authenticated signing followed by HEAD 200; URLs/tokens not displayed |
| Bucket metadata (trusted read-only check, not role-policy test) | Both `public=false` |

Live UI observations: Dashboard shows 2 Pending registrations, 1 Student, 5 Teachers, 2 Active classes, 13 completed sessions, 46% average, 3 materials, and 1 active Student this week. Student detail shows actual enrollment, missing CEFR honestly, 8 completed sessions and 36% mean; nested-route reload stays on Admin detail. Levels displays all six database levels. All three recommendation status views show honest empty states. Missing recommendation detail displays not-found. Profile is real/read-only. Class creation requires a Teacher. Registration list shows actual status/date records; a processed registration hides review actions and its signed proof image decodes successfully. Teacher list displays actual profiles.

The live harness reports **26 PASS, 0 FAIL, 1 SKIPPED**. UI observations and trusted metadata/existence checks above are supporting evidence, not additional counted automated cases.

No RLS, Storage policy, bucket privacy, JWT verification, answer-key handling or route guard was modified. Admin production code never queries `exercise_questions`/`correct_index`. No Admin/Student/Teacher viewer uses `getPublicUrl`. The unchanged public registration upload code still uses `getPublicUrl` to construct the stored object locator; this is not a public proof-read authorization, and the private bucket rejects that URL.

## Regression checks and test totals

| Check | Result |
|---|---|
| Frontend `npm test` | **60 PASS, 0 FAIL, 0 SKIPPED**, 5 files: auth/routes 26, backend-client 11, Admin data 9, Admin review UI 9, registration UI 5 |
| Backend unittest discovery | **41 PASS, 0 FAIL, 0 SKIPPED**: existing security/evaluation 17, Admin review/conditional persistence 20, private proof route 4 |
| Combined automated cases | **101 PASS, 0 FAIL, 0 SKIPPED**; no live E2E claim from mocks |
| Live audit probes | **26 PASS, 0 FAIL, 1 SKIPPED** as above |
| `npm exec tsc -- --noEmit` | PASS, exit 0; no new suppressions/broad any |
| `npm run build` | PASS, exit 0; existing Vite configuration compatibility and >500 kB bundle warnings remain |
| Backend `compileall -q app tests` | PASS, exit 0 |
| Role route guards | Automated matrix PASS: logged-out Admin redirect, Student/Teacher denial, Admin access/nested restore, loading/session race handling. Live Admin nested refresh PASS. AppShell uses verified context role; unchanged. |
| Storage authorization | Offline Student/Teacher proof signing denial, inactive Admin denial, missing JWT denial and authorized short-lived Admin signing PASS; live Admin/private/public checks above |
| Student regression | Source inspection/build/shared auth/client/security tests PASS. Dashboard, History, PracticeDetail, Progress, Profile, materials and Result/exercise persistence paths remain unchanged. No Student mock imports. Live Student page walkthrough SKIPPED. |
| Teacher regression | Source inspection/build/shared auth/security tests PASS; Dashboard, Students, StudentAnalytics, Materials, AddMaterial and Profile unchanged. Recommendation form receives only the proven CEFR-column fix. No Teacher mock imports. Live Teacher walkthrough SKIPPED. |
| Production mock imports | Student 0, Teacher 0, Admin 0; `rg` finds no production `src` import of mock.ts. File retained. |
| Git whitespace validation | `git diff --check` PASS; normal Windows line-ending warnings are not failures |

The original historically reported 35-test Phase 15F suite is not in this checkout. The existing 17 backend regressions were run with the new tests; this report does not claim to rerun that absent suite.

Additional unexecuted live verification groups (SKIPPED, not passed):

1. Teacher-created recommendation approval and live CEFR read-back.
2. Teacher-created recommendation rejection and unchanged live CEFR read-back.
3. Fresh registration approval, Auth invitation, profile/enrollment and final status verification.
4. Actual Pending registration rejection transition.
5. Teacher invitation creation/duplicate-email/failure E2E.
6. Class create/edit/reassignment with changed values (same-value UPDATE permission probes passed).
7. Student role page walkthrough for the seven focused regression areas above.
8. Teacher role page walkthrough for the seven focused regression areas above.
9. Live Student proof denial.
10. Live Teacher proof denial.
11. Live Student exercise-question/correct_index denial and class mutation denial.
12. Live Teacher exercise-question denial and unrelated Admin resource mutation denial.
13. Live Student access to /admin denial.
14. Live Teacher access to /admin denial.
15. Live logged-out /admin redirect (the signed-in Admin was not logged out).
16. Cross-Teacher/cross-Student negative tests; carried forward for Phase 16E.

These are **16 skipped verification groups**, separate from the harness's one skipped probe. Only the Admin session was available. No test account, invitation email, class or recommendation fixture was created to manufacture E2E evidence. No stored CEFR changed in this run.

## Exact files changed

All paths below are relative labels linked to the absolute workspace files. This is the complete Git-visible Phase 16D change set (including this report); build output/bytecode are generated ignored artifacts.

- [backend/app/main.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/main.py>)
- [backend/app/routes/admin.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/admin.py>)
- [backend/app/services/supabase_service.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/supabase_service.py>)
- [backend/tests/test_admin_review.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_admin_review.py>)
- [backend/tests/test_admin_storage.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_admin_storage.py>)
- [docs/phase16d-report.md](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16d-report.md>)
- [frontend/src/components/admin/DataState.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/components/admin/DataState.tsx>)
- [frontend/src/lib/admin-data.ts](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/admin-data.ts>)
- [frontend/src/lib/backend.ts](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/backend.ts>)
- [frontend/src/pages/admin/Classes.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Classes.tsx>)
- [frontend/src/pages/admin/Dashboard.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Dashboard.tsx>)
- [frontend/src/pages/admin/Levels.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Levels.tsx>)
- [frontend/src/pages/admin/Profile.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Profile.tsx>)
- [frontend/src/pages/admin/RecommendationReview.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/RecommendationReview.tsx>)
- [frontend/src/pages/admin/Recommendations.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Recommendations.tsx>)
- [frontend/src/pages/admin/RegistrationDetail.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/RegistrationDetail.tsx>)
- [frontend/src/pages/admin/Registrations.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Registrations.tsx>)
- [frontend/src/pages/admin/StudentDetail.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/StudentDetail.tsx>)
- [frontend/src/pages/admin/Students.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Students.tsx>)
- [frontend/src/pages/admin/Teachers.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/admin/Teachers.tsx>)
- [frontend/src/pages/teacher/LevelRecommendation.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/teacher/LevelRecommendation.tsx>)
- [frontend/tests/admin-data.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-data.test.tsx>)
- [frontend/tests/admin-live-audit.html](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-live-audit.html>)
- [frontend/tests/admin-live-audit.ts](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-live-audit.ts>)
- [frontend/tests/admin-pages.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-pages.test.tsx>)
- [frontend/tests/admin-registration.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/admin-registration.test.tsx>)
- [frontend/tests/backend-client.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/backend-client.test.tsx>)

Stopped after Phase 16D. All changes are left for review on development.
