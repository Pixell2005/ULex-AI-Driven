# ULex Phase 16E.2A — final verification after rotation

Verification date: 4 October 2026, Asia/Jakarta. Branch: `development`. The user completed rotation before this verification. **Rotation was not invoked again, even in dry-run mode.** This verification performed only live reads and local tests; no live database/Storage mutations, production-code changes, commit, push, merge or deployment. Phase 16E.2B was not started.

| Finding | Final status | Closure evidence / limit |
|---|---|---|
| F1 — material Storage authorization / legacy exposure | **CLOSED for the confirmed finding** | Current scoped objects are private and readable by backend; direct authenticated reads are denied; all three current and all three retired legacy anonymous GETs are denied, with no PDF bytes or remaining cache HIT. Read authorization and historical cross-class behavior are verified in real browser sessions. Storage write guards are structurally tested; live upload/delete mutation probes remain skipped. |
| F2 — generation depended on public HTTP | **CLOSED** | Eight successful live private-PDF extraction/generation-layer probes: all four skills, scoped plain paths and legacy URL syntax resolving to the current private object. Public HTTP is forbidden; AI and persistence are mocked after real extraction. |
| F3 — public / production AI developer endpoint | **CLOSED** | Non-development route configuration returns 404 before AI. Development requires verified Active Admin. Production route tree and compiled JavaScript omit `/dev/ai-test` and its test API client. |
| F4 — Teacher recommendation status forgery | **CLOSED at implementation/policy level, structurally verified** | Both applied INSERT predicates require Active Teacher, own identity, taught Student and Pending. Approved/Rejected predicates are denied offline. Canonical role/relationship helpers work live. **Live INSERT mutation verification remains SKIPPED**; this is not represented as a fully live-tested denial. |

Evidence: [final server/live Storage checks](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-final-server-evidence.json>) and [final real browser checks](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-final-browser-evidence.json>). Historical pre-rotation evidence is preserved separately; its former cached-200 results are superseded by the current actual GET results below, not silently rewritten. No credential, answer-key value, object URL or file content is printed in the final evidence.

| # | Requested confirmation | Final result |
|---|---|---|
| 1 | Three material rows use rotated private/scoped locators | **PASS.** Exactly three rows; each plain locator matches its retired journal destination and has the verified class UUID / uploader UUID / object UUID.pdf scope. |
| 2 | Three current objects readable by backend/service-role | **PASS.** All three private GETs return 200 and PDF bytes. SHA-256 for each matches the source digest recorded during rotation. |
| 3 | Authorized signed URLs work | **PASS.** Real Active Teacher and Admin sessions sign/read all three materials; real Student session signs/reads its two enrolled materials. Signing and signed GET return 200. Signed requests are distinct from direct browser Storage requests. |
| 4 | Student direct Storage GET denied | **PASS.** Enrolled and historical unenrolled current object paths return 400 without PDF bytes. |
| 5 | Teacher direct Storage GET denied | **PASS.** All three taught-class material paths return 400 without PDF bytes. |
| 6 | Admin direct Storage GET denied | **PASS.** All three current material paths return 400 without PDF bytes. Admin reads through protected backend signing. |
| 7 | Historical Student cross-class bypass closed | **PASS.** The same historical unenrolled material remains backend signing 403 plus direct authenticated Storage GET 400, no PDF. Enrollment is checked against current live catalog. |
| 8 | Anonymous actual GET for CURRENT and OLD locators denied | **PASS.** Six actual GETs return 400, no PDF bytes, CDN BYPASS: three current plus three old journal source paths. Current cache-busting requests also return 400/BYPASS. No HEAD-only acceptance. |
| 9 | Private PDF extraction for all three | **PASS.** 47 pages / 50,026 characters; 1 page / 1,688 characters; 5 pages / 9,455 characters. Real Teacher/Admin backend content endpoints also extract all three. |
| 10 | Four skills reach private extraction without public HTTP | **PASS, 8/8.** Reading, Writing, Listening, Speaking each use the current scoped plain locator and a compatible same-project legacy public-URL syntax pointing at that current object. No anonymous download occurs. The retired old object is intentionally not reused. |
| 11 | `/api/ai/test` unavailable outside development | **PASS in actual route/configuration tests.** Production, staging, blank and uppercase production configurations return 404, with zero mocked AI invocations. Current local environment is development; no production deployment was performed. |
| 12 | Production `/dev/ai-test` absent/gated | **PASS.** Production route tree excludes it, and build JavaScript contains neither developer-route nor test-endpoint string. Development route has Admin RequireRole; backend independently requires Active Admin. |
| 13 | Teacher recommendation INSERT starts Pending | **PASS structurally.** Both INSERT policies use `public.rls_is_teacher()`, `teacher_id = auth.uid()`, `public.rls_teacher_sees_student(student_id)` and `status = 'Pending'`. Canonical Active-profile and pinned search_path helpers remain unchanged. |
| 14 | Approved/Rejected Teacher INSERT denied | **PASS structural/predicate tests; live INSERT SKIPPED.** Both predicates reject Approved/Rejected, inactive role, wrong Teacher and unrelated Student. No recommendation row was created. Read-only live Teacher helper calls return true for the verified Teacher and its taught Student. |
| 15 | `correct_index` hidden from browser actors | **PASS.** Anonymous, Student, Teacher and Admin SELECT including the key returns 200 with zero rows. Trusted backend reads 26 question rows including nine objective keys, reporting counts only. Generated public responses omit the key. |
| 16 | Payment proofs private | **PASS.** Bucket private; both existing supported anonymous proof GETs return 400. Student/Teacher direct GET 400 and backend signing 403. Admin direct GET 400, authorized signing/signed GET 200. |
| 17 | Tests, TypeScript, compile, build pass | **PASS.** Frontend 68/68 across seven files; backend 67/67; focused Phase 16E.2A security 17/17. TypeScript, backend compile and production build pass. No skipped tests in these suites. |

**Current and retired material GET evidence**

| Target | Current anonymous GET | Old anonymous GET | Current private GET | Private hash/extraction |
|---|---:|---:|---:|---|
| 1 | 400; no PDF; BYPASS | 400; no PDF; BYPASS | 200; PDF | Matches source; 47 pages / 50,026 characters |
| 2 | 400; no PDF; BYPASS | 400; no PDF; BYPASS | 200; PDF | Matches source; 1 page / 1,688 characters |
| 3 | 400; no PDF; BYPASS | 400; no PDF; BYPASS | 200; PDF | Matches source; 5 pages / 9,455 characters |

The rotation journal was read, not executed. It contains three entries marked retired; each current database locator matches the corresponding destination. Trusted GET of all three old objects also returns 400 without PDF bytes. These results independently corroborate the user's post-rotation dry-run outcome. They close the historical cached-PDF exposure for the known database-referenced material paths; they do not claim an exhaustive audit of unrelated orphan objects or every possible URL variant.

**Generation test boundaries**

The read-only server harness invokes the real generation route with a catalog-derived Student identity, real live profile/enrollment checks, real service-role download and actual pypdf extraction. AI and session/question writes are mocked after extraction. Browser JWT authentication is separately exercised by the real Student material endpoints. This proves the private access layer for all four skills without paid calls or new practice rows; it is not a paid full AI/evaluation E2E run. Unauthorized generation returns 403 before private download, AI or persistence (all zero calls).

**F4 closure boundary and remaining live gaps**

The successful transaction application of migration 004 installs the Pending-only predicates and restrictive guard. Static checks validate referenced helper schemas/signatures against migration 002, Active enforcement through `rls_is_active_role('teacher')`, existing `SECURITY DEFINER SET search_path = ''`, UUID Student arguments, transaction boundaries and policy targets. No generic helper or schema weakening was introduced. Live `rls_is_teacher()` and `rls_teacher_sees_student(p_student_id uuid)` calls succeed for the Active test Teacher and its enrolled Student.

Live Pending/Approved/Rejected INSERT attempts remain skipped: no transaction/rollback or dedicated disposable recommendation fixture is configured. PostgreSQL policy-catalog reads through REST still return 406; no new SQL RPC or exposed schema was created. Thus **the F4 implementation/policy finding is structurally closed, while live mutation verification is still an explicit gap**. No skipped check is counted as a pass, and no forged rows are left behind.

Direct Storage INSERT/DELETE and authorized backend upload/delete mutation probes likewise remain skipped without disposable fixtures. Their policy predicates and backend authorization are covered by offline tests. Teacher has no unrelated material class in this dataset (it teaches both classes); Admin's global read authorization makes an unrelated Admin class inapplicable. These fixture limits do not replace the tested Student cross-class denial.

**Regression execution**

Final real browser probes: **46 PASS, 0 FAIL, 6 SKIPPED** — Admin 15/0/2, Teacher 17/0/3, Student 14/0/1. Skips are inapplicable cross-class checks or live mutation checks without safe fixtures; they are not counted as passes.

Commands rerun: `npm test`, `python -m unittest discover -s tests -v`, focused `test_phase16e2a_security.py`, `npx tsc --noEmit`, `python -m compileall -q app scripts tests`, and `npm run build`. Production JS remains 1,193.46 kB / 316.64 kB gzip. Existing large-chunk and Vite native-loader `__dirname`/JSON import warnings remain; no unrelated build refactor was performed.

F5–F13 were not fixed or expanded. Their earlier acceptance findings remain separate from closing F1–F4. In particular, passing regression/reproducer tests do not resolve the documented F5 compensation or F7 zero-row persistence behavior.

Only audit code/artifacts changed during final verification:

- [Read-only server harness](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/phase16e2a_postmigration.py>) — added `--final` read-only journal/locator/hash/old-GET checks; compatible legacy URL syntax uses the current scoped object.
- [Browser harness](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/phase16e2a-live.ts>) — verifies every authorized current material and reads the existing canonical Teacher helpers.
- The two final evidence files linked above and this final report. Ignored local target metadata was refreshed; no credentials are stored there.

**Stop:** no further rotation, live data mutation, production-code edit, commit, push or Phase 16E.2B work. Main remains unchanged at `43f380eeec8c6fededc83222d1a32a6ec1649c18`.
