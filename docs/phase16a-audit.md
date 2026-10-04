# ULex Phase 16A — route protection and direct-access audit

Date: 2026-10-04 (Asia/Jakarta). Branch: `development`.

Reporting finalized at the user's request. This finalization changed only this report and used previously collected test/access evidence plus a read-only Git inventory. No further live probes, application changes, RLS/Storage/database policy changes, commits, pushes, or Phase 16B work were performed. Unverified cases below are coverage limitations, not an instruction to continue testing.

## Outcome

Frontend route protection is implemented. Live anonymous Supabase checks **failed security expectations**: private records and non-null answer keys are readable, and same-value updates to existing sessions/classes/materials succeed. Known files in both Storage buckets are publicly accessible. Database/Storage remediation is required before full-system security acceptance.

No migrations, deployed policies, backend application code, mock pages, or existing layouts were redesigned. No merge, push, deployment, or change to `main` was performed. Changes are uncommitted.

## Exact changed/added files

Verified against `git diff --name-only` and `git ls-files --others --exclude-standard`: **15 files total — 7 modified tracked files and 8 new files**. The working tree contains these uncommitted Phase 16A changes; it is not clean.

- `frontend/src/components/auth/RequireRole.tsx` (new)
- `frontend/src/context/AppContext.tsx`
- `frontend/src/components/layout/AppShell.tsx`
- `frontend/src/pages/auth/Login.tsx`
- `frontend/src/routes.tsx`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/pnpm-lock.yaml`
- `frontend/vitest.config.ts` (new)
- `frontend/tests/auth-routes.test.tsx` (new)
- `frontend/tests/backend-client.test.tsx` (new)
- `frontend/tests/supabase-audit.html` (new)
- `frontend/tests/supabase-audit.ts` (new)
- `backend/tests/test_phase16_security.py` (new)
- `docs/phase16a-audit.md` (new)

Vitest/jsdom are development-only dependencies. The pnpm lockfile also brings the already-declared Supabase dependency into its importer. A local ignored backend virtual environment was created for regressions; backend requirements were not changed.

## Route architecture

`RequireRole` wraps each existing role layout and its descendants. It waits for initial auth/profile loading, requires both a session and a matching validated profile, redirects unauthenticated/invalid-profile access to `/login`, and redirects a wrong-role visitor to their own dashboard with history replacement. Public/auth routes stay public.

`AppContext` accepts only matching profiles with `status = Active` and role `student`, `teacher`, or `admin`. Failed profile reads deny access. Request revisions prevent stale responses after logout/account changes from restoring access; cleanup invalidates pending requests. Same-user token refresh does not unmount an active exercise. Profile changes on refresh can still revoke access.

Login no longer injects a separately constructed user into context. Supabase auth events plus validated profile reads are the context's authority. AppShell no longer infers roles from URL paths. These UI guards do not enforce database permissions and do not replace backend checks or RLS.

## Frontend direct Supabase operation inventory

Source paths below are relative to `frontend/src`. All `.from`, storage, raw `fetch`, and auth usages were searched; no frontend RPC/upsert was found.

| Resource | SELECT/read callers | INSERT callers | UPDATE callers | DELETE callers |
|---|---|---|---|---|
| profiles | `context/AppContext.tsx`, `pages/auth/Login.tsx` (own profile); `pages/admin/Classes.tsx` (teachers), `pages/admin/Teachers.tsx`; joined student profiles in `pages/teacher/Students.tsx` | None | None | None |
| classes | `pages/admin/Classes.tsx`, `pages/admin/RegistrationDetail.tsx`, `pages/teacher/AddMaterial.tsx`, `pages/teacher/Materials.tsx`, `pages/teacher/Students.tsx`; class queries embed enrollment counts where needed | `pages/admin/Classes.tsx` | `pages/admin/Classes.tsx`: name/description and teacher assignment | None |
| class_students | `pages/student/ChooseChapter.tsx`, `ChooseMaterial.tsx`, `MaterialDetail.tsx`; `pages/teacher/Students.tsx`; embedded counts in admin class queries | None | None | None |
| registrations | `pages/admin/Registrations.tsx`, `RegistrationDetail.tsx` | `pages/auth/Register.tsx` (public registration) | `pages/admin/RegistrationDetail.tsx` (rejection/status/reason metadata) | None |
| chapters | Student `ChooseChapter.tsx`, `ChooseMaterial.tsx`, `MaterialDetail.tsx`; teacher `AddMaterial.tsx`, `Materials.tsx` | None | None | None |
| materials | Student `ChooseChapter.tsx`, `ChooseMaterial.tsx`, `MaterialDetail.tsx`; teacher `Materials.tsx` | `pages/teacher/AddMaterial.tsx` | None | `pages/teacher/Materials.tsx` |
| practice_sessions | None in production frontend | None | None | None |
| exercise_questions | None in production frontend | None | None | None |
| level_recommendations | None; relevant pages still use mocks | None | None | None |
| cefr_levels | None; relevant pages still use mocks/static data | None | None | None |
| Storage payment-proofs | Public URL constructed by `Register.tsx`; viewed from registration details | Upload in `Register.tsx` | No overwrite (`upsert: false`) | Upload rollback in `Register.tsx` |
| Storage materials | Public URL constructed by `AddMaterial.tsx`; material links open PDFs | Upload in `AddMaterial.tsx` | No overwrite (`upsert: false`) | Upload rollback in `AddMaterial.tsx`; removal in `Materials.tsx` |

`getPublicUrl` constructs a URL; it is not itself a permission check or file download. UI filtering by user/class is not security enforcement.

Other operations: password sign-in/sign-out, auth-state subscription, session reads, and invite password update use Supabase Auth. `RegistrationDetail.tsx` and `Teachers.tsx` call the `approve-registration` and `create-teacher` Edge Functions using the current bearer token. Their checked-in implementations verify active admin identity before service-role operations. They are not direct browser table writes; deployed function behavior was not revalidated here.

## Live access results

Method: local test harness at `/tests/supabase-audit.html`, using the same frontend publishable key, direct Data API requests, and **no Authorization header** for anonymous checks. At most two rows per SELECT were examined; only HTTP statuses, counts, and presence of keys were displayed. No tokens, passwords, secrets, IDs, or record contents were printed.

| Anonymous operation | Actual result | Interpretation |
|---|---|---|
| SELECT profiles | 200; 2 rows | Private profile rows exposed |
| SELECT practice_sessions | 200; 2 rows | Session records exposed |
| SELECT exercise_questions with `correct_index=not.is.null` | 200; 2 rows containing non-null `correct_index` | **Answer-key confidentiality fails** |
| SELECT registrations | 200; 2 rows | Registration records exposed |
| SELECT classes | 200; 2 rows | Class records readable |
| SELECT materials | 200; 2 rows | Material records readable |
| SELECT class_students | 200; 1 row | Enrollment record exposed |
| SELECT chapters | 200; 2 rows | Catalog readable; intended audience must be specified |
| SELECT cefr_levels | 200; 2 rows | Catalog readable; may be intentional |
| SELECT level_recommendations | 200; 0 rows | **Inconclusive**: no known target; not evidence of effective RLS |
| PATCH practice_sessions.score to its existing value | 200; 1 returned row | Anonymous UPDATE permission applies to an existing session |
| PATCH classes.description to its existing value | 200; 1 returned row | Anonymous UPDATE permission applies to an existing class |
| PATCH materials.description to its existing value | 200; 1 returned row | Anonymous UPDATE permission applies to an existing material |
| HEAD known materials public object URL without credentials | 200 | Known PDF publicly retrievable |
| HEAD known payment-proofs public object URL without credentials | 200 | Known payment proof publicly retrievable |

Update probes resubmitted existing field values; they did not intentionally change scores/descriptions, but update triggers may have executed. They establish UPDATE access, not unrestricted arbitrary-column writes. The reusable harness additionally checks the original field value in its PATCH filter to avoid overwriting concurrent changes. No INSERT/DELETE or Storage upload/delete probe was performed against live data.

An initial answer-key sample included null keys; the definitive follow-up explicitly selected non-null keys and confirmed disclosure. An initial CEFR query used a nonexistent `id` column (400 / 42703); rerunning with the actual `code` column succeeded. Neither initial result is counted as a security pass.

### Student session limitation

The user reported an existing Student session at localhost:8443, but the connected browser inventory exposed no existing ULex tab. The available in-app browser was anonymous. A tab was opened for Student sign-in; authenticated Student checks were not completed. No service-role impersonation or credential extraction was used. Per the final reporting-only instruction, no further sign-in or testing is being pursued.

Thus, these specific bearer-token cases are **not verified**: reading another profile/session/registration/recommendation; reading answer keys as `authenticated`; updating own/another session; modifying classes/materials. The harness supports these cases when an active Student signs in. Empty results require known fixtures before declaring a boundary secure.

**Can a Student obtain `correct_index` directly? Yes: the demonstrated anonymous Data API path needs only the publicly available publishable key, so a Student can omit their JWT and obtain it.** Whether the authenticated role itself also permits the same SELECT is still unverified. Do not confuse this distinction with protection of the answer key.

### Evidence scope and sanitized request shapes

The observed SELECTs requested these columns: `profiles(id)`, `practice_sessions(id,score)`, `exercise_questions(id,correct_index)`, `registrations(id)`, `classes(id,description)`, `materials(id,description,file_url)`, `level_recommendations(id)`, `class_students(class_id)`, `chapters(id)`, and `cefr_levels(code)`. Separate one-row URL lookups selected `materials.file_url` and `registrations.payment_proof_url` for the Storage checks. These results establish access to the sampled rows and columns; they do not prove that every column or every row is readable.

The decisive answer-key request was:

```text
GET /rest/v1/exercise_questions?select=id,correct_index&correct_index=not.is.null&limit=2
apikey: [frontend publishable key, omitted from report]
Authorization: absent
Result: HTTP 200; 2 rows; non-null correct_index values present
```

The three UPDATE probes used `PATCH /rest/v1/<table>?id=eq.<sampled-id>&select=id`, the publishable key with no Authorization header, JSON containing the existing `score` or `description`, and `Prefer: return=representation`. Each returned HTTP 200 and one row. Actual IDs and values are intentionally omitted. This demonstrates an anonymous update reaching an existing row; it does not establish INSERT, DELETE, arbitrary value changes, or arbitrary-column access. The later concurrency-filter addition to the reusable harness was not a further live test.

Storage probes used credential-free `HEAD` requests to known `/storage/v1/object/public/materials/<object>` and `/storage/v1/object/public/payment-proofs/<object>` URLs. Both returned HTTP 200. Object contents were not downloaded, and bucket listing, upload, and deletion permissions were not tested. Public file access is confirmed at these URLs; deployed bucket settings and policy definitions were not independently exported.

## RLS findings and minimum proposed remediation (not applied)

The checked-in migration explicitly excludes RLS, Storage policies, and Auth triggers. Live access proves deployed restrictions are insufficient, but the Data API does not establish whether RLS is disabled, grants are broad, or permissive policies are responsible. No authoritative `pg_policies`/table-RLS flag export was available in this audit.

Before continuing security acceptance, obtain a read-only export of table RLS flags, grants, policies, Storage bucket flags, and Storage policies; then make reviewed, scoped migrations with role fixtures and dependent-flow tests:

1. **exercise_questions:** block anon/authenticated direct table access first. Current frontend has no direct dependency. Backend service-role generation/evaluation remains the only answer-key reader/writer. RLS filters rows, not columns: permitting a Student to SELECT their question row would still expose its key. If question reads become necessary, introduce a separately reviewed safe projection that cannot expose keys; that feature is outside 16A.
2. **practice_sessions:** deny direct anon/client INSERT/UPDATE/DELETE; backend owns generation/evaluation. Permit authenticated reads only for own sessions and explicitly approved teacher/admin scopes when required. Guard score, ownership, skill, and level against client modification.
3. **profiles / class_students:** remove anonymous reads; active users may read their own required records; teachers see only students in assigned classes, admins their management scope. Deny client changes to role/status/level/enrollment. Avoid recursive profile-policy lookups; review any helper's security and search path.
4. **classes / materials:** deny student/anonymous writes; preserve active-admin class management, teacher access to authorized classes and material insert/delete, and enrolled-student reads. INSERT policies must check class assignment and `added_by = auth.uid()`; use matching ownership checks for changes.
5. **registrations:** preserve the existing public submission flow with narrowly constrained INSERT (Pending state, no approval fields). SELECT and status updates are admin-only. Review abuse controls separately. Test registration upload failure cleanup before restricting deletion.
6. **level_recommendations:** no legitimate current browser writes depend on this table; deny anonymous access and unauthorized student access pending explicit teacher/admin workflow requirements. Do not declare empty-query results secure.
7. **chapters / cefr_levels:** establish whether catalog reads should be public or active-user-only; deny unauthorized writes while preserving material selection.
8. **Storage:** payment proofs need private read access limited to authorized administrative workflows. Materials need private reads if class access must protect the PDFs themselves. Changing public bucket flags alone will break current public URLs (including backend PDF download); plan signed/authenticated reads and compatible teacher upload/delete and registration rollback flows together. Do not flip bucket visibility blindly.

This is broader than an isolated policy correction. No policy/schema/bucket changes were applied in 16A.

## Developer AI endpoint

`POST /api/ai/test` remains unauthenticated, mounted unconditionally in `app/main.py`, and called publicly by the dev test frontend. `APP_ENV` exists but currently does not gate it. Recommend disabling this endpoint outside an explicitly configured development environment, with a fail-closed production configuration. If remote diagnostics are required, additionally require an active admin; ordinary authentication alone still permits student quota consumption. Left unchanged to preserve potential external Phase 15 tests.

## Verification and limits

- **33/33 frontend automated tests passed:** 26 route/auth lifecycle tests plus 7 protected backend-client regression tests.
- Route matrix: logged out redirects on all three roles; each role can enter its own group and is redirected from the other two (12 cases). Nested refresh loading/preservation covers all three roles. Additional cases cover invalid/inactive/missing/mismatched profiles, query/network failure, sign-out races, account switching, refresh revocation, and no remount on token refresh.
- **3/3 live anonymous route checks passed:** `/student`, `/teacher`, `/admin` all reached `/login` in the actual application.
- **17/17 backend offline security regressions passed:** missing/invalid authentication, inactive audio endpoints, material enrollment, session ownership, admin exception, answer-key response schemas, and all four skill evaluations updating the existing session.
- **50/50 automated tests total**, plus 3 browser route checks and 15 final anonymous Data API/Storage probes. Access probes are observations, **not security passes**; most show exposure.
- Frontend production build passed. Existing Vite configuration compatibility and large-bundle warnings remain.
- Backend compile check passed for application and tests.
- `authenticatedFetch` and all backend application files are unchanged. FastAPI generation/evaluation response models still omit `correct_index`, despite the separate direct-DB disclosure.
- The standalone TypeScript check reports 10 diagnostics in unchanged teacher pages: `Dashboard.tsx:87` (9 indexing errors) and `Students.tsx:110` (joined-profile cast). A compiler run using the original HEAD versions of the changed source files reproduced exactly the same 10 diagnostics; they predate the route changes.
- The original reported **35/35 Phase 15F suite is not checked in**, so it was not rerun. The new 17-test suite is explicitly a focused regression subset, not a replacement claim for the historical baseline.
- All four evaluation paths and frontend request helpers passed mocked regressions. No paid live OpenAI generation/evaluation, microphone recording, or full authenticated browser exercise cycle was performed; complete end-to-end flow acceptance remains pending.

Commands (PowerShell):

```powershell
cd frontend
npm test
npm run build
npm exec tsc -- --noEmit
cd ../backend
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe -m compileall -q app tests
```

To repeat the live audit, start the existing Vite app and open `/tests/supabase-audit.html` in the same browser profile as the test Student. The harness verifies the session with Auth and requires an Active Student profile for authenticated checks. It is not imported into the production bundle. Use the read button first; same-value update probes are a separate explicit action. Never use a service-role key in the browser.

Final disposition: **Phase 16A reporting complete; security acceptance blocked by confirmed direct-access exposures.** Remaining limitations are the incomplete authenticated Student/teacher/admin live policy matrix, unavailable original 35-test suite, pre-existing TypeScript diagnostics, and untested live AI/audio cycles. The remediation plan is a recommendation only and has not been implemented. Work stops here: no Phase 16B or mock-data conversion started.
