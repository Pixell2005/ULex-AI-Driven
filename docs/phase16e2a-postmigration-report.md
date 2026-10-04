# ULex Phase 16E.2A — post-migration live verification

**The direct authenticated Storage bypass is CLOSED in the tested Student, Teacher and Admin sessions. F1 is not fully closed: two legacy public URLs still serve cached PDF bytes.** No live data, objects, policies or application behavior were changed during this verification. Rotation was not run. Phase 16E.2B was not started.

Migration 004 was successfully applied by the user through SQL Editor. Its material read boundary is confirmed behaviorally: the historical direct GET that returned 200 now returns 400 despite a verified Active Student session and the object still existing. The migration is transactional, so the reported successful complete execution applies the full policy set. Direct policy-catalog access is separately unavailable through the configured REST API (406); an optional manual read-only catalog query was requested. Catalog confirmation and live INSERT/DELETE tests are not claimed as passed.

Evidence: [real browser sessions](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-postmigration-browser-evidence.json>), [live Storage/private generation](<D:/daniel/Semester 7/Skripsi 2/ULex/docs/phase16e2a-postmigration-server-evidence.json>). These contain sanitized counts/statuses, no credentials, object URLs or file contents. Tests used the [computer-use skill](<C:/Users/ASUS/.codex/plugins/cache/openai-bundled/computer-use/26.930.31730/skills/computer-use/SKILL.md>) and the existing browser sessions; tokens stayed inside the local browser harness.

| Actor / material | Direct authenticated Storage GET | Backend signing | Signed object GET | Private extraction |
|---|---:|---:|---:|---|
| Student, enrolled | 400; no PDF, 88-byte error | 200 | 200; PDF | 200; 47 pages, 50,026 characters |
| Student, exact historical unenrolled target | **400; no PDF, 88-byte error** | **403** | Not requested after authorization denial | Not requested |
| Teacher, taught class | 400; no PDF, 88-byte error | 200 | 200; PDF | 200; 47 pages, 50,026 characters |
| Admin, authorized material | 400; no PDF, 88-byte error | 200 | 200; PDF | 200; 47 pages, 50,026 characters |

The cross-class Student test uses the same material record as Phase 16E.1, confirmed outside the Student's enrollment from the live catalog. The old bypass was backend signing 403 plus direct authenticated GET 200; it is now **403 plus 400**. Direct requests use the actor's own verified JWT and the authenticated Storage object endpoint. They are not signed-URL requests. Each actor's direct Storage listing returns 200 with **zero objects**; HTTP 200 alone is not interpreted as permission. This Teacher teaches both current classes, so a separate unrelated Teacher material target is unavailable. Admin cross-class denial is not applicable to global authorized reading.

**Anonymous actual GETs for every current database-referenced legacy object**

| Target | Original public GET | PDF bytes returned | CDN/cache | Fresh query + no-cache GET |
|---|---:|---|---|---|
| 1 | 200 | Yes; 1,215,697 bytes | HIT; `public, max-age=3600` | 400; no PDF; BYPASS |
| 2 | 400 | No; 98-byte error | BYPASS | 400; no PDF; BYPASS |
| 3 | 200 | Yes; 96,427 bytes | HIT; `public, max-age=3600` | 400; no PDF; BYPASS |

These are GETs, not HEADs. Both buckets remain private. Fresh uncached anonymous reads fail for all three existing objects, and all actor direct material GETs fail. The remaining observed material exposure is the cached legacy public response. This does not establish that every possible URL variant or unrelated Storage object has been exhaustively tested, nor does it make the two cached 200 responses acceptable as final F1 closure. Cached access must be retired and rechecked.

**Private generation and authorized backend reads**

Service-role private GET succeeds (200 and PDF bytes) for all three current material objects. Student, Teacher and Admin real browser JWTs each successfully use the authorized backend signing and extraction endpoints. Short-lived signed URLs continue working without browser Storage SELECT.

Reading, Writing, Listening and Speaking each pass two generation probes: existing legacy URL and plain private object path, **8/8 PASS**. Each route invocation performs live material/profile/enrollment checks and actual service-role download/pypdf extraction of the existing PDF (50,026 characters). Public HTTP is configured to raise an error in the generation pipeline. AI and session/question persistence are mocked after extraction; no paid requests or real practice rows are created. The local route harness supplies a catalog-derived Student identity rather than exporting a browser JWT; browser JWT authorization is separately proven above. Unenrolled generation returns 403 with zero private downloads, AI calls or persistence calls.

Current live objects are flat legacy paths. Plain-path probes use those existing private objects; new scoped `class/Teacher/object.pdf` paths are covered by focused offline extraction tests, not newly created live files. No scoped live object was uploaded or rotated for this audit.

**Storage writes and Teacher recommendations**

The applied migration's restrictive material Storage INSERT/DELETE guards deny anon/authenticated actors, including Teacher. The intended allowed upload/delete path remains the authenticated backend, which validates Active Teacher, taught class, uploader and scoped object ownership. Offline tests pass for these restrictions, JWT/role/class checks and error handling.

**Live Teacher direct INSERT/DELETE: SKIPPED.** There is no dedicated disposable Storage fixture; no production material was uploaded or deleted as a probe. Live backend upload/delete E2E is likewise untested. These are explicit remaining verification gaps, not PASS results.

**Recommendation Pending / Approved / Rejected:** both actual migration predicates pass offline checks: related Active Teacher Pending allowed; Approved and Rejected denied; wrong identity, inactive Teacher and unrelated Student denied. Existing CEFR constraints remain in place. **All three live INSERTs are SKIPPED:** there is no configured transaction/rollback fixture, and no test or forged recommendation row was inserted. PostgreSQL catalog inspection via REST returns 406 because `pg_catalog` is not exposed; no SQL executor, new RPC or broadened schema was introduced. Optional SQL Editor catalog output remains pending.

**Answer-key and payment-proof regressions**

Anonymous, Student, Teacher and Admin browser SELECT of `exercise_questions` including `correct_index` returns 200 with zero rows. Trusted backend/service-role still reads 26 question rows and nine objective keys; key values are never printed. All eight anonymous private-table probes return zero rows.

Anonymous actual GET of both supported existing proof objects is denied (400). Student and Teacher direct proof GET return 400 and protected backend signing returns 403. Admin direct proof GET is also 400; authorized Admin signing and signed proof GET both succeed (200). Existing proof policies and protected endpoints are unchanged.

**Verification results**

| Check | Result |
|---|---|
| Real browser probes | 29 PASS / 0 FAIL / 6 SKIPPED; includes duplicate anonymous-key probes per actor |
| Original anonymous legacy material GETs | 1 PASS / **2 FAIL** due to cached PDFs |
| Fresh anonymous material GETs | 3/3 denied; no PDF bytes |
| Live-private-layer generation | 8/8 PASS; AI/persistence mocked |
| Focused security suite | 17/17 PASS |
| Rotation safety tests, offline only | 9/9 PASS; script `--apply` never executed |
| Complete frontend suite | 68/68 PASS across 7 files; 0 failed/skipped |
| Complete backend suite | 67/67 PASS; 0 failed/skipped |
| TypeScript | `npx tsc --noEmit`: PASS |
| Backend compile | `python -m compileall -q app scripts tests`: PASS |
| Production build | PASS; 1,193.46 kB JS / 316.64 kB gzip |
| Build warnings | Existing large chunk and Vite native-loader config warnings remain |

The browser skip count includes write probes, Teacher recommendation INSERT, unavailable unrelated Teacher class and inapplicable Admin cross-class target. SQL catalog access, live scoped-object generation, safe-fixture write tests and paid full AI E2E are additional stated gaps; none is counted as passed. F5–F13 remain unchanged, including the previously documented F5/F7 acceptance failures.

**Rotation recommendation and stop boundary**

Legacy rotation is **recommended as the next F1 remediation step, subject to explicit approval**: private downloads and extraction work, signed authorized reads work, direct actor reads are blocked, and fresh public reads are denied. The reviewed tool verifies copy hashes and new anonymous denial before conditionally updating metadata and retiring referenced old objects. Do not treat a successful rotation alone as cache revocation: the old GET must also be checked until denied after retirement/cache expiry. No rotation or file retirement was performed in this verification.

This verification added only audit artifacts and ignored local target configuration; no application or migration edits:

- [.gitignore](<D:/daniel/Semester 7/Skripsi 2/ULex/.gitignore>) — ignore local audit target identifiers/paths.
- [Browser harness HTML](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/phase16e2a-live.html>) and [TypeScript](<D:/daniel/Semester 7/Skripsi 2/ULex/frontend/tests/phase16e2a-live.ts>).
- [Read-only server probes](<D:/daniel/Semester 7/Skripsi 2/ULex/backend/tests/phase16e2a_postmigration.py>).
- The two evidence JSON files linked above and this report.

Branch remains `development`; no commit, push, merge or deployment. Main remains `43f380eeec8c6fededc83222d1a32a6ec1649c18`. **Stopped after the post-migration report. No Phase 16E.2B work.**
