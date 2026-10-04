# ULex Phase 16E.2A — F1–F4 local remediation

Local implementation and offline verification are complete. **Live acceptance is pending migration 004 and approved legacy rotation. F1 remains reproducibly exposed on the live project.** Branch: `development`; started clean at `fba59ab`. No commit, push, deployment, main merge, database mutation or Storage mutation was performed. `main` remains `43f380eeec8c6fededc83222d1a32a6ec1649c18`.

Evidence: [offline checks](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-offline-evidence.json>), [current read-only live checks](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-live-evidence.json>). The historical Phase 16E.1 report/evidence are retained unchanged. Its standalone acceptance harness was adapted to the private downloader, without changing F5/F7 acceptance requirements.

| # | Requested reporting item | Result and evidence |
|---|---|---|
| 1 | Exact files changed | 19 files, listed below. |
| 2 | F1 root cause | Migration 003 permitted any authenticated actor to SELECT/INSERT material objects; DELETE only required a nonempty path folder. Earlier cleanup also used unsafe predicate grouping/error swallowing. Public CDN caches still serve two legacy PDFs despite a private bucket. |
| 3 | F1 remediation | New transactional migration explicitly drops the three known policies. Restrictive guards deny material Storage SELECT/INSERT/UPDATE/DELETE to anon/authenticated, including stale permissive-policy grants. Browser material metadata INSERT/UPDATE/DELETE is denied to prevent forged locators being consumed with service-role authority. No read RLS is weakened. |
| 4 | Final Storage SELECT model | Backend/service-role private reads; authorized material endpoints issue 300-second signed URLs after existing role/class/enrollment checks. Browser Admin/Teacher/Student cannot directly SELECT materials through Storage. This is the intended post-migration model, not a live PASS yet. |
| 5 | Teacher INSERT/DELETE model | Authenticated backend POST validates an Active Teacher and current class ownership, chapter, PDF type/header and 20 MB cap. Backend supplies `added_by` from JWT and generates `class UUID/Teacher UUID/object UUID.pdf`. DELETE also requires the uploading Teacher, current class ownership and matching object prefix. Students, Admins and unrelated Teachers are denied writes. Existing upload wizard and viewer UI are retained. |
| 6 | Legacy remediation | All three current material locators are same-project legacy public URLs with flat one-segment PDF paths. Storage inventory contains seven flat objects, no folders; the four unreferenced objects all return anonymous GET 400 and are preserved. The tool rotates database-referenced objects only. Private downloads succeed. Rotation tool is implemented and dry-run inspected all three; **no live rotation executed**. Unscoped legacy DELETE returns 409 until rotation because the path alone cannot prove object ownership; Storage object-info did not expose ownership fields. |
| 7 | Anonymous actual GET | **FAIL, pre-migration:** two PDFs return 200, 1,215,697 and 96,427 bytes, CDN HIT, `public, max-age=3600`; third returns 400. HEAD is not used as acceptance evidence. Both current buckets are private. |
| 8 | Cross-class direct Storage | **Post-migration SKIPPED.** Historical 16E.1 Student: backend signing 403 but direct authenticated object GET 200 for an unenrolled class. The new guards are structurally tested; a fresh authenticated direct GET is required after SQL application. No claim of live remediation is made. |
| 9 | F2 root cause | Generation called the anonymous public-HTTP PDF helper against `file_url`; cached URLs masked the failure and bare private paths failed. |
| 10 | Private generation architecture | JWT → material metadata → existing material authorization → safe locator parsing → service-role private Storage download → actual pypdf extraction → AI → existing server-side session/question persistence. Public HTTP is forbidden in focused tests. |
| 11 | Legacy compatibility | Same configured Supabase origin and expected bucket URL prefixes are supported alongside plain object paths. Foreign hosts, wrong buckets, query/fragment-bearing URLs, traversal and malformed paths are rejected before download. All three existing live PDFs extract privately: 47/5/1 pages, 50,026/9,455/1,688 characters. |
| 12 | Reading | **PASS offline** for legacy URL and scoped plain path, actual extraction before mocked AI, two server inserts, no answer key in response. |
| 13 | Writing | **PASS offline**, same two locator cases and extraction/persistence boundary. |
| 14 | Listening | **PASS offline**, same two cases; stored objective key remains hidden. Existing authenticated TTS regression passes. |
| 15 | Speaking | **PASS offline**, same two cases; transcript-only evaluation and authenticated Whisper regression unchanged/passing. |
| 16 | Production `/api/ai/test` | **PASS offline:** production/staging/empty environment returns 404 before authentication/AI. Development requires verified Active Admin; missing JWT 401, Student/Teacher/inactive Admin 403. Only Active Admin invokes mocked AI. |
| 17 | Frontend `/dev/ai-test` | **PASS:** production route tree omits it, development wraps it in Admin RequireRole. Production JavaScript contains neither route nor test-endpoint string. Helper now uses authenticatedFetch. |
| 18 | Pending-only recommendation INSERT | **PASS offline predicate/structure:** actual new SQL predicate allows related Active Teacher Pending; Approved/Rejected, wrong identity, inactive or unrelated Teacher denied. Restrictive INSERT guard prevents broader stale INSERT policies bypassing it. Existing CEFR foreign keys, helper SECURITY DEFINER/search_path and Admin UPDATE workflow remain unchanged. **Live PostgreSQL policy checks SKIPPED.** SQLite predicate stand-ins are not PostgreSQL RLS execution. |
| 19 | `correct_index` | Existing backend response/evaluation regressions pass; new all-skill generation tests confirm hidden response keys. **Current live anonymous PASS:** exercise_questions returns zero rows. Trusted backend reads 26 question rows, 9 objective keys. Fresh Student/Teacher/Admin direct reads pending; historical audit denied all three. |
| 20 | Payment proofs | **PASS:** current anonymous actual GET denied (400) for both supported populated proof locators. Existing backend Admin-only, Active-profile, short-lived signing regressions pass. Proof Storage policies untouched. Fresh authenticated browser-role checks pending. |
| 21 | Student regression | Authenticated generation/evaluation/TTS/Whisper transports and material signing tests pass. All four unenrolled-skill attempts return 403 with no private download, AI request, session or question insertion. Complete paid browser E2E not executed. |
| 22 | Teacher regression | Backend upload/scoped identity, foreign class/role denial, inactive/missing JWT, invalid PDF, metadata failure rollback, owned delete, foreign object denial, legacy deletion hold and Storage failure handling pass. Frontend upload keeps browser multipart boundaries; deletion uses authenticated backend and reports rejection. Live destructive workflow skipped. |
| 23 | Admin regression | Existing Admin tests remain passing, including protected payment proofs. Admin material reading follows existing authorized signing; direct Storage is denied in intended model. Admin review implementation is untouched. |
| 24 | Frontend suite | **PASS: 68/68 across 7 files**, no skipped tests. Initial cold route import timeout resolved with a test-local 30-second allowance; full rerun passed. Historical F10/F12/F13 bad-behavior reproducers still pass because those defects are intentionally unchanged. |
| 25 | Backend suite / audit | **PASS: 65/65**, no skipped tests: original 41 plus 24 focused security/rotation tests. Updated 16E.1 acceptance probes: **41 PASS / 2 FAIL / 0 SKIPPED**; remaining failures are F5 and F7. |
| 26 | TypeScript / Python compile | **PASS:** `npx tsc --noEmit`; `.venv/Scripts/python.exe -m compileall -q app scripts tests`. |
| 27 | Production build | **PASS:** `npm run build`. JS 1,193.46 kB / 316.64 kB gzip. Existing >500 kB bundle and Vite native-loader config warnings remain; no unrelated build refactor. |
| 28 | Skipped live tests | SQL application; object rotation/deletion and post-retirement old/new actual GET; fresh Student/Teacher/Admin direct Storage/key checks; live Teacher Pending/Approved/Rejected INSERT; live cross-class upload/delete denial; authorized upload/delete E2E; complete paid four-skill generation/evaluation E2E. These are not counted as passed. |
| 29 | F5–F13 | Left for the next phase: F5 compensation consistency; F6 registration recovery; F7 zero-row evaluation; F8 zero scores; F9 broader deletion correctness; F10 password reset; F11 capacity/user pagination; F12 StrictMode duplicate generation; F13 readiness/direct-entry labels. F9 changed only as required to move Storage deletion to an authorized backend flow; deletion remains multi-step rather than transactional, and general zero-row/recovery handling was not redesigned. |

Exact changed files (relative to `D:/daniel/Semester 7/Skripsi 2/ULex`):

- [.gitignore](<D:/daniel/Semester 7/Skripsi 2/ULex/.gitignore>)
- [backend/app/routes/ai.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/ai.py>)
- [backend/app/routes/materials.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/routes/materials.py>)
- [backend/app/services/supabase_service.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/app/services/supabase_service.py>)
- [backend/scripts/rotate_legacy_materials.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/scripts/rotate_legacy_materials.py>) (new)
- [backend/tests/phase16e1_audit.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/phase16e1_audit.py>)
- [backend/tests/test_phase16_security.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_phase16_security.py>)
- [backend/tests/test_material_rotation.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_material_rotation.py>) (new)
- [backend/tests/test_phase16e2a_security.py](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/test_phase16e2a_security.py>) (new)
- [frontend/src/lib/backend.ts](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/lib/backend.ts>)
- [frontend/src/pages/teacher/AddMaterial.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/teacher/AddMaterial.tsx>)
- [frontend/src/pages/teacher/Materials.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/pages/teacher/Materials.tsx>)
- [frontend/src/routes.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/src/routes.tsx>)
- [frontend/tests/backend-client.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/backend-client.test.tsx>)
- [frontend/tests/phase16e2a-routes.test.tsx](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/phase16e2a-routes.test.tsx>) (new)
- [supabase/migrations/004_phase16e2a_storage_and_rls.sql](<D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/004_phase16e2a_storage_and_rls.sql>) (new)
- [docs/phase16e2a-live-evidence.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-live-evidence.json>) (new)
- [docs/phase16e2a-offline-evidence.json](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-offline-evidence.json>) (new)
- [docs/phase16e2a-report.md](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-report.md>) (new)

**Manual SQL application and approval boundary**

No safe SQL execution connector is configured. Apply the entire [migration 004](<D:/daniel/Semester 7/Skripsi 2/ULex/supabase/migrations/004_phase16e2a_storage_and_rls.sql>) through the Supabase SQL Editor, then confirm application. No database password is requested. The migration is transactional, changes policies/bucket privacy only, and does not rotate/delete files. Migration 003 is unchanged. Apply once; a duplicate-policy error rolls back the transaction rather than being swallowed.

The [rotation tool](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/scripts/rotate_legacy_materials.py>) defaults to read-only dry-run. From `backend`, after SQL application and explicit approval for live file retirement:

```powershell
.venv/Scripts/python.exe scripts/rotate_legacy_materials.py
# LIVE MUTATION — only after approval:
.venv/Scripts/python.exe scripts/rotate_legacy_materials.py --apply
```

The tool checks bucket privacy before mutation, saves a durable local journal before writes, uploads without overwrite, verifies private SHA-256 equality and actual anonymous denial for the new object, conditionally changes the locator, reads it back, and removes the old object only after no database reference remains. Shared sources are deferred and revisited. Interrupted copies/locator changes resume from the journal. Verification/conditional-write failures retain the source. Keep the ignored `backend/.phase16e2a-rotation.json` journal for reconciliation; it contains locators but no credentials. Never run concurrent rotations or edit the journal manually.

Retirement is not immediate CDN revocation. An old public GET may remain 200 during cache retention (observed max-age 3600). The journal records the actual old GET after deletion; recheck until denied, and use the project's supported cache purge procedure if retention persists. A 200 response is still exposure, not acceptance PASS.

**Stopped at Phase 16E.2A pending manual migration confirmation and separate live rotation approval. No Phase 16E.2B work started.**

**Migration 004 correction following SQL Editor error 42883**

The original 004 incorrectly called nonexistent `public.rls_is_role('teacher')` in both recommendation INSERT policies. Only SQL lines 34 and 39 changed: both now call the canonical `public.rls_is_teacher()`. No helper was added or redefined; migrations 001/002/003 remain unchanged.

Every function reference in 004 was checked. `public.rls_is_teacher()` is defined at migration 002 line 100; `public.rls_teacher_sees_student(p_student_id uuid)` is defined at line 145 and receives the UUID `student_id` column from migration 001. `auth.uid()` is a Supabase Auth platform function already used throughout 002; it is not a helper created by 002. No other function is called by 004. The Teacher wrapper delegates to `public.rls_is_active_role(required_role text)` (002 line 78), which checks caller identity, Teacher role and `status = 'Active'`. Existing helpers retain `STABLE SECURITY DEFINER SET search_path = ''`.

Offline tests now validate helper existence, schema, signatures, UUID input type, Active enforcement, pinned search_path, existing DROP POLICY targets and BEGIN/COMMIT boundaries. Both recommendation predicates are tested for Pending allowance and Approved/Rejected rejection. The corrected complete backend suite passes **67/67**, including **4 migration checks**. These are static/predicate checks, not live PostgreSQL execution; the earlier SQLite-only stand-in failed to detect the nonexistent function.

If the entire failed migration was executed including BEGIN, the missing-function error aborted its transaction: preceding bucket/policy changes cannot be partially committed. They roll back when the aborted transaction is rolled back or its connection ends. Live transaction cleanup was not inspected. The corrected file retains one BEGIN/COMMIT transaction and is ready for manual execution after 001–003. No live verification, SQL application or rotation was performed during this correction; waiting for manual application confirmation.
