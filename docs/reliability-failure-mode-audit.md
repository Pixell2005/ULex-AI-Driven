# ULex Reliability & Internal Failure-Mode Audit

Audit-first inventory (before remediation): production changes are forbidden in this turn. Baseline and detailed evidence are in reliability-baseline.json. No proposed fix is implemented.

| Feature | Failure condition | Category | Expected | Source behavior / test coverage to verify | Risk / severity |
|---|---|---|---|---|---|
| Auth / profiles / route guards | missing, expired, inactive, unreadable profile; logout racing profile fetch | SECURITY / EXTERNAL | fail closed, cancel stale identity | backend Auth verification; frontend revision guard; existing auth tests | verify; no assumed compromise |
| Register / payment proof | upload succeeds but registration insert fails | EXTERNAL / INTERNAL | no false success, recover orphan safely | Register upload precedes insert; raw diagnostics partly sanitized | inspect partial side effect, P2 candidate |
| Registration approval | invitation succeeds, completion fails | EXTERNAL / INTERNAL | reconcile safely without duplicate invitation | journal begin/complete, shared Auth lookup; existing Edge/SQL tests | verify |
| Teacher creation | invitation succeeds, profile insert fails / retry | EXTERNAL / INTERNAL | honest status and account reconciliation | existing invitation and rollback; paginated lookup | verify partial side effect |
| Admin profile / initial CEFR / status | stale target, zero match, duplicate NIM | INTERNAL / PRODUCT STATE / SECURITY | no overwrite, no escalation | conditional PATCH and whitelist; account tests | verify |
| Class membership / capacity | last seat filled, duplicate, inactive class | PRODUCT STATE / INTERNAL | safe rejection, old membership preserved | composite PK and capacity trigger; SQL tests | verify |
| Materials upload / delete | Storage success followed by DB failure | EXTERNAL / INTERNAL | compensate/reconcile, no false success | upload compensation; Storage-first deletion; existing tests | inspect ambiguity, P1/P2 candidate |
| Storage / PDF | missing object, malformed locator, timeout, retired/public path | EXTERNAL / PRODUCT STATE / SECURITY | no public fallback, actionable retry | private extraction + strict locator; security tests | verify |
| Generation / history / all four skills | exact-repeat history exhaustion / malformed candidate | INTERNAL | bounded safe recovery, no novelty-only blocker | three attempts, exact-repeat veto, limited fallback | known 422, P1 candidate |
| Short / long source | finite concepts; first 12000 chars only | INTERNAL | reuse concepts safely; useful coverage | bounded source prefix; no source rotation | P1/P2 candidates |
| Reading / objective evaluation | missing indexes, invalid answer, replay after completion | SECURITY / INTERNAL | stored-key score, saved result integrity | strict indexes; UPDATE lacks score-NULL filter | replay integrity, P1 candidate |
| Listening / TTS | provider fault, wrong audio type, unfinished transcript | EXTERNAL / INTERNAL / SECURITY | retry audio, validate media, withhold script | session audio; no media-type validation; completion review gate | inspect |
| Writing / Speaking | malformed correction, false claim, timeout | EXTERNAL / INTERNAL | bounded grounded output, no false completion | two-call parser; restricted rubric / quote guards | verify |
| Whisper | empty / non-string transcript | EXTERNAL / INTERNAL | clear recoverable failure | transcript.strip; empty succeeds; UI placeholder | P1/P2 candidate |
| LearningReview / Result | malformed versioned review, refreshed URL, backend failure | INTERNAL / EXTERNAL | no crash / no fake result | version guard, navigation-state fallback; review tests | verify |
| History / PracticeDetail | 0 vs NULL, historical answers, back/forward, late response | INTERNAL / SECURITY | zero completed; safe fallback | explicit NULL checks; partial stale-response guard | verify |
| Recommendation / review | stale Pending, RPC fail, duplicate UI click | PRODUCT STATE / INTERNAL / SECURITY | atomic no-op/conflict; honest outcome | existing caller RPC and transactional SQL | verify |
| Password recovery | normal session, mismatched email, provider fails | SECURITY / EXTERNAL | recovery-only page; no secret return | recovery marker, canonical identity check; tests | verify |
| All frontend actions | offline, timeout, raw details, lost response | EXTERNAL triggering INTERNAL | clear errors, safe retry, loading ends | fetch has no timeout; error.message propagated in several flows | P1/P2 candidates |

## Final evidence and scope — 6 October 2026

### 1. Git baseline

Branch `development`; HEAD `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. The tree was intentionally dirty before this audit. `reliability-baseline.json` records its exact status and 104 SHA-256 source/configuration hashes. No branch switch, reset, commit, push, merge, deployment, rotation, schema change or production-code edit occurred.

### 2. Inherited work preserved

Phase 16F.2, Admin Account Management, StudentDetail refinement and the local credential ignore rule remain intact. Final comparison: **104/104 protected files unchanged; every inherited Git-status entry retained; branch and HEAD unchanged**. See `reliability-preservation-evidence.json`. Audit SQL writes a new evidence filename rather than overwriting the inherited account-management evidence. Credentials remained ignored; they were consumed privately for role authentication and never included in output or evidence. No application rows, account passwords, enrollments or Student history were changed.

### 3. Areas tested and method

Source inventory above was written before the new reproducers. Existing full suites were rerun, with additional fault injection into actual services, FastAPI routes, React components and the shared backend client. Only external boundaries were mocked. Synthetic identities/content were used for UI privacy reproductions. Seed: `160603`. Real role authentication and read-only Supabase queries supplemented offline tests. There were **zero paid AI calls and zero live application mutations**. Auth logins created test sessions; they did not reset another browser's session.

Reproducer assertions intentionally describe current defects: a passing test proves the defect was reproduced, not that the requirement passed. `reliability-backend-evidence.json` separately records **48 PASS / 41 FAIL observations**, many belonging to the same finding (for example 20 history stress failures). Those observations are not additional unique unittest totals. Frontend product observations are separately recorded in `reliability-frontend-evidence.json`.

### 4. Final failure-mode matrix

The initial matrix records expected behavior. This table resolves current behavior, coverage and confirmed risk. `R-*` refers to findings below. PASS means the stated boundary was verified, not blanket acceptance of that feature.

| Feature / condition | Category | Current result | Coverage | Risk / severity |
|---|---|---|---|---|
| Auth/profile absent, wrong role, inactive; late profile | SECURITY / EXTERNAL | fail closed; auth revision prevents stale profile | full auth/backend suites; live Active profile reads | PASS; pending-request logout navigation remains source-only gap |
| Route guards; Result history after identity switch | SECURITY / INTERNAL | guard allows new Student; old state still displays after 403 | actual RequireRole + Result fixture | FAIL R-01 P0, local shared-browser privacy |
| Public registration upload before insert | EXTERNAL / INTERNAL | two independent side effects; DB failure cannot undo sent/uploaded data automatically | source inspection | orphan proof risk, P2 candidate; new rollback injection SKIPPED |
| Registration approval retry/non-Pending/conflict | PRODUCT STATE / SECURITY / EXTERNAL | journal/reconciliation, paginated Auth lookup, safe conflicts | Edge orchestration and SQL suites | PASS tested cases; real invite mutation SKIPPED |
| Teacher provisioning rollback/lookup | EXTERNAL / INTERNAL / SECURITY | paginated lookup; incomplete cleanup reported honestly | Edge entrypoint tests | PASS honesty; emailed invitation cannot be recalled |
| Admin edit, initial CEFR, status | PRODUCT STATE / SECURITY | whitelist, NULL-only CEFR; representation required; Active enforcement | account backend/UI + SQL | PASS tested cases; general concurrent field edits not versioned |
| Enrollment duplicate/capacity/inactive class | PRODUCT STATE / SECURITY | constraints and transactional capacity check reject | account + SQL fixtures | PASS; simultaneous multi-process contention SKIPPED |
| Private PDF/path/auth failure | SECURITY / EXTERNAL | no public fallback; authorization before download/generation | backend private extraction/security tests | PASS tested cases; live Storage fresh replay SKIPPED |
| Material upload metadata failure | EXTERNAL / INTERNAL | best-effort object compensation | source/existing private upload tests | failed compensation orphan candidate, P2; new dual-fault test SKIPPED |
| Material deletion DB failure after object removal | EXTERNAL triggering INTERNAL | 502, metadata may point to removed object | actual route injection | FAIL R-10 P2; no false success, manual cleanup needed |
| Four-skill heavy history / exact repeats | INTERNAL | three attempts then 422 | 24 stress scenarios, 4 actual route cases, real productive-history replay | FAIL R-02 P1 |
| Generation partial insert/lost commit response | EXTERNAL triggering INTERNAL | orphan session or duplicate retry; 502 reported | actual route injection | FAIL R-04/R-05 P1 |
| Long source | INTERNAL | same first 12,000 characters every attempt | prompt fixture + source | FAIL R-06 P2 |
| Malformed AI questions | INTERNAL / EXTERNAL | invalid sets rejected; valid retry succeeds; mixed set discarded | 15 variants and JSON cases | PASS validation; FAIL R-07 P2 recovery/grounding |
| OpenAI outages | EXTERNAL | controlled runtime error for tested provider errors | timeout/connection/429/500/502/503 mocks | PASS wrapper rejection; default SDK latency remains a risk |
| TTS wrong media / empty media | EXTERNAL triggering INTERNAL | empty rejected, nonempty invalid bytes accepted | actual service mocks | FAIL R-08 P2 |
| Whisper empty/missing/non-string text | EXTERNAL triggering INTERNAL | empty succeeds; non-string raises AttributeError | service injection + UI source | FAIL R-09 P2 |
| Objective evaluation after completion | SECURITY / INTERNAL | accepts second answer set and overwrites score | actual route/DB boundary fixture | FAIL R-03 P1 integrity |
| Writing/Speaking correction quality | INTERNAL / EXTERNAL | shape, fragments and prohibited claims checked; unrelated correction passes | productive parser mocks | FAIL R-07 P2 semantic grounding |
| Stored review malformed v1 | INTERNAL | API trusts version; React `.map` crashes | actual endpoint + component | FAIL R-11 P2 |
| score 0 vs NULL; historical results | INTERNAL / SECURITY | 0 completed, NULL unfinished; historical missing reviews omitted | backend 20 combinations; existing UI/SQL | PASS |
| Network rejected/pending/wrong success shape | EXTERNAL triggering INTERNAL | errors reject; no app deadline; `{}` accepted | helper 8-status × 4-action matrix, UI pending fixture | FAIL R-12 P2 |
| Double-click/remount/stale generation | INTERNAL | same action deduplicated, stale generation ignored | existing StrictMode/UI tests | PASS local scope; server idempotency FAIL R-05 |
| Recommendation Pending/review race | PRODUCT STATE / SECURITY | Pending-only Teacher policy, atomic privileged review | SQL/backend/client tests | PASS; live mutations SKIPPED |
| Password recovery failures / normal session | SECURITY / EXTERNAL | recovery gate; provider failure does not claim success | actual recovery UI/backend tests | PASS fixtures; real email/recovery delivery SKIPPED |
| Raw diagnostic wording | INTERNAL triggered by EXTERNAL | multiple direct error-message paths remain | 35 source matches + synthetic transport errors | FAIL R-13 P2, sites require context review |

### 5. Classification

**INTERNAL** means ULex can control validation, state handling, retry, persistence protocol or UX. **PRODUCT STATE** means a valid denial (missing CEFR, full class, inactive profile, unavailable/unowned material), which should remain denied with actionable wording. **EXTERNAL** means provider/network failure ULex cannot prevent. **SECURITY** means authorization/privacy/integrity must fail closed. A provider outage is external; exposing its raw message or retrying a committed write without identity is an internal handling defect. Categories can overlap; the matrix marks both trigger and controllable failure.

### 6. Repeated-use stress

All four skills were tested at 0, 1, 5, 10, 20 and 50 simulated prior practices. History is capped at 40 question texts; a separate seeded 30-case run covered history lengths 0–79. The 50-practice fixture contains more than 40 source question records before truncation. Zero-history valid output succeeds on one call. At each positive history size, an otherwise-valid exact repeated candidate is vetoed on all three attempts. This confirms a conditional recurring blocker; it does not claim all natural generations fail once a particular count is reached.

No infinite wrapper retry or unbounded history prompt was observed. History queries scope Student + material + skill; authoritative CEFR comes from the profile. Immediate exact repeats are avoided, but there is no final exact-history fallback. Similar-but-nonidentical valid candidates can be accepted after retries. Session persistence only begins after generation validation; the separate persistence-failure cases show duplicate/orphan risks despite that safeguard.

### 7. Real heavy-history 422 result

Read-only inspection found **24 existing Student sessions**: Reading 8, Listening 8, Writing 3, Speaking 5 (query cap 1,000; not a universal historical count). The real bounded context contained respectively 8, 11, 1 and 3 recent question records. Controlled model replay of real stored Writing/Speaking prompts reproduces the exact novelty exception after three calls. Reading/Listening real replay was **SKIPPED** because the latest records did not form a valid modern five-question/script fixture.

Separately, actual `/api/ai/exercise` route tests with valid synthetic repeated responses return **HTTP 422 for Reading, Writing, Listening and Speaking**, with three calls and no insert. This corroborates the user's historical live failure. **No new paid live OpenAI HTTP-422 run was performed**; real-history service replay and offline HTTP reproduction must not be presented as natural live model failure.

### 8. Short material

The finite short-text fixture is reused across the history stress cases. Its valid five-fact candidate succeeds initially, then exact-repeat-only responses fail. Prompts demand different source aspects and discourage close paraphrase; concept reuse from a different angle is requested, and nonidentical fallback exists. Exhausted exact wording nevertheless remains fatal. Quote validation alone cannot ensure meaningful, non-hallucinated questions (R-07). Natural model saturation time and a real tiny-PDF paid generation run were **SKIPPED**; the audit does not infer a universal number of possible unique questions.

### 9. Long material/source window

The long fixture confirms `source_material = material_text[:12000]` on every attempt. No window rotation or exploration of later content exists. Later useful text is excluded even when an early window has saturated. History is bounded at 40 × 1,000 characters plus source/instructions; these are character limits, not exact tokenizer budgets. R-06 is confirmed.

### 10. Malformed AI fault injection

Fifteen objective variants covered missing/1/4 questions, 3/5 options, duplicate options/questions, bool/negative/out-of-range keys, unsupported/punctuation evidence, wrong blueprint/malformed type, and four valid plus one invalid question. Invalid JSON, empty and truncated output were also injected. Normal validation failures retry within three attempts; valid second response succeeds; invalid sets are not persisted. One bad member discards the entire set. Missing provider `choices` raises IndexError outside the controlled parser path; route test returns plain 500 without persistence.

A structurally valid incorrect answer key with a real but non-supporting source quote passes. Productive injections reject missing/invalid score, incomplete rubric, fabricated student quote and prohibited pronunciation/accent/intonation/rate claims. A semantically unrelated correction with an exact student fragment passes. These checks establish structural provenance, not pedagogical correctness. Malformed corrective output has at most two application calls.

### 11. OpenAI fault injection

Timeout, connection failure and 429/500/502/503 reject through the generation service without fabricated exercise or persistence. Provider error bodies are hidden in the tested generation wrapper. Application retry counts exclude SDK transport retries: installed `AsyncOpenAI` defaults were inspected locally: **max_retries=2; read/write/pool timeout=600 seconds; connect=5 seconds**. ULex supplies no explicit timeout/retry override. Worst-case end-to-end latency was not measured; bounded application calls do not establish short response time.

### 12. TTS

Empty bytes fail. Nonempty JSON-like bytes are accepted as audio and labelled MP3 by the route. Timeout/429 reject. The generic text TTS path can include a provider message; owned-session audio catches failures with a generic error. R-08/R-13. Live browser decoding and paid playback **SKIPPED**.

### 13. Whisper

Empty string or missing response text succeeds as an empty transcript; non-string text raises AttributeError. Exercise source turns empty text into `(No speech detected)`, a nonempty value that can become an answer. The empty service result is reproduced; subsequent placeholder scoring was identified in source, not tested through paid audio/evaluation. Treat empty recognition as a recoverable state, not spoken work. R-09 P2; no observed live corrupted score is claimed.

### 14. Database partial failures

Reproduced: session created → question insert fails → rollback fails (502; orphan); session committed → response lost → retry creates another logical session (502 then 200); Storage delete succeeds → metadata delete fails (502 with explicit ambiguity). Existing persistence tests also reject zero-row/wrong-session evaluation updates and prevent false success. These safeguards do not make separate REST calls atomic. Successful evaluation save gates review release, but repeated evaluation is not protected (R-03).

### 15. Frontend network behavior

Eight HTTP statuses (400/401/403/404/409/422/429/500) across review, generation, evaluation and initial-level helpers reject. Offline and connection-reset mocks reject. Empty HTTP200 JSON throws; well-formed `{}` succeeds without schema validation. A pending fetch leaves Result loading; absence of a deadline/abort is verified in source, not a 600-second browser measurement. Caller error messages retain raw technical details.

**Coverage gap:** the complete offline/timeout/error-status Cartesian matrix was not run in each registration, upload, deletion, sign-in, recommendation and Admin UI. Those paths were inspected and existing relevant tests rerun; shared-helper coverage is not a substitute for every browser interaction. Live transient Supabase faults were not induced.

### 16. Idempotency and double actions

Existing StrictMode tests pass for one logical mount, pending/successful same-action remount, double Retry, fresh action and stale/unmounted generation. Recovery form prevents duplicate pending submissions. Server generation has no stable request identifier spanning ambiguous commits/hard refresh. `practice-generation.ts` stores successful promises without eviction; source-confirmed long-running memory retention, not measured heap exhaustion. Completed evaluation replay can replace an already committed result. Registration journal/constraints handle tested reconciliation retries and duplicate enrollment.

### 17. Stale state

Late generation cannot overwrite changed-material UI and unmounted generation starts no TTS. Auth revisions reject stale profile loads. SQL tests reject already-finalized recommendation/registration and capacity conflicts. Account writes require returned representations; initial-level assignment cannot overwrite a concurrent existing value. Ordinary field editing has no client-supplied row version; full two-browser Admin edit concurrency was **SKIPPED**. Exercise evaluation completion lacks an explicit auth-revision guard before navigation (source risk, not an additional confirmed privacy finding). Result cached-state cross-identity display is confirmed separately.

### 18. Auth/session edges

Full suites exercise absent/invalid auth, missing profile, inactive roles, mismatched identity, wrong role and refreshed-token reads. No-session helpers make no request. New live reads verified Active profiles for Student, Teacher and Admin. Cross-user generation history remains scoped correctly. Fresh browser expired-token/network-partition/logout-mid-write checks **SKIPPED**; no claim of exhaustive auth-provider failure simulation.

### 19. Score 0 versus NULL

PASS: twenty score/answers combinations at NULL/0/20/100 and malformed/historical answer maps. NULL review access returns 409 before question lookup; 0 is completed and allows owned review. No `correct_index` is returned. Existing UI and SQL fixtures preserve this distinction and completed-only progress calculations.

### 20. Result/History/navigation recovery

Existing tests pass refreshed query recovery, historical no-review fallback, safe empty state and transcript toggling after completion. Denied review with no state is safely empty. **Denied review with old navigation state still renders the old result**, including transcript when toggled, under a different active Student (R-01). This is a client-cache/history leak; no API owner check was bypassed. Navigation state is not an authenticated ownership proof. Malformed versioned reviews can crash rendering (R-11). Browser hard-refresh/back/forward under real role switches was not executed in this run.

### 21. Storage consistency

Private locator parsing rejects unsafe paths/foreign URLs, authorized private download uses the service boundary, and all four skills are tested without public HTTP fallback. Isolated SQL enforces material/proof browser denial. Partial deletion remains inconsistent (R-10); upload compensation is best effort and dual failure can leave a private orphan (source candidate). Fresh live direct/old-CDN object GET tests **SKIPPED** in this audit; prior successful rotation evidence is historical, not a new live result.

### 22. Admin account edge cases

Rerun tests confirm NULL-only CEFR, edit whitelist excluding role/level/email, duplicate NIM constraint, unsupported status denial, active/inactive authorization, non-Admin denial, target not found/wrong role, canonical Auth/profile email for password reset, missing-level UI and enrollment capacity/duplicates. Real password change, invitation, enrollment removal, deactivation and destructive fixtures **SKIPPED**. No production fixture was manufactured.

### 23. Raw-error UX

`reliability-raw-error-sites.json` lists **35 source matches** (not 35 independently reproduced leaks). Examples: backend material exceptions using `detail=str(exc)`, provider TTS/Whisper message wrapping, shared `Backend error <status>: <detail>`, Exercise generation/evaluation/transcription messages and Admin/Teacher error-message displays. Login special-cases invalid login; recovery screens sanitize several provider failures. Synthetic transport diagnostics reproduced unfiltered helper wording. There is no demonstrated secret disclosure in these tests; exposure of technical wording is P2. Normal business denials should be mapped to useful actions without exposing raw upstream bodies.

### 24. Security regressions

Fresh isolated SQL and backend/UI tests PASS for browser-hidden answer keys, private material/proof policies, Active profiles, roles, cross-class authorization before download, Pending-only Teacher recommendation INSERT, transactional recommendation/registration guards and capacity. Non-development `/api/ai/test` returns 404 before AI; production dev page gating is tested. Fresh live role `exercise_questions?select=correct_index` reads returned **HTTP200 with zero rows for Student, Teacher and Admin**: filtering denies data; HTTP200 is not exposure. Anonymous and service-role boundaries were tested offline/SQL, not newly queried live here. Existing invariants remain mandatory; R-01 and R-03 are new client privacy / score-integrity gaps despite passing old regressions.

### 25. Real Student/Teacher/Admin browser checks

**SKIPPED for all three roles.** Browser initialization returned no usable surface/documentation, so secure credential injection and actual UI actions could not be performed. Credentials were instead consumed securely by a read-only Python harness: all three authenticated, Active profiles and scoped tables read HTTP200, answer-key rows stayed empty. This is live REST evidence, explicitly **not browser acceptance**. Real heavy history was preserved. No recovery links, tokens, object URLs, file bytes or credential values appear in evidence.

### 26–29. Exact final checks

| Check | PASS | FAIL | SKIPPED | Evidence |
|---|---:|---:|---:|---|
| Full frontend suite | 217 | 0 | 0 | `reliability-frontend-test-run.txt`; 18 files |
| Full backend unittest suite | 149 | 0 | 0 | `reliability-backend-test-run.txt` |
| Isolated PostgreSQL/PGlite regression | 32 | 0 | 1 | `reliability-sql-evidence.json` |
| TypeScript `npx tsc --noEmit` | 1 | 0 | 0 | empty diagnostics; exit 0 |
| Python compileall app + tests | 1 | 0 | 0 | exit 0, including finalizer |
| Frontend production build | 1 | 0 | 0 | `reliability-build-run.txt`; exit 0 |
| `git diff --check` | 1 | 0 | 0 | exit 0 |
| Source/inherited status preservation | 1 | 0 | 0 | 104 hashes unchanged |

Do not sum categories into one acceptance total. New audit tests contribute 15 frontend and 17 backend tests already included above; focused runs are not added again. SQL skip: true simultaneous multi-connection lock contention; PGlite is single-connection. Build has inherited Vite configuration and large-chunk warnings (1,220.06 kB main JS); no build failure. The first frontend run had all 217 assertions passing but an audit evidence-writer hook failed because of a URL scheme. Only the new test harness was corrected; final full rerun passes all 18 files. This was a harness failure, not a production defect.

### 30. Confirmed P0

**R-01 — Cross-identity cached Result disclosure (SECURITY / INTERNAL).** An active Student B can render A's synthetic feedback and reveal A's cached transcript from old navigation state even after review HTTP403. Source: `frontend/src/pages/student/Result.tsx`, state merge and review fallback; `RequireRole` validates B's role but not state ownership. Reproduced with actual components. P0 under the requested privacy classification; requires access to the same browser history/cache, not remote unauthorized API access. No real Student content was exposed during testing. Remove identity-unbound fallback and clear/isolate private state across sign-out/user changes before acceptance.

### 31. Confirmed P1

- **R-02 — Novelty-only generation blocker (INTERNAL).** Exact prior candidate rejected three times then 422, across four skills and real productive history replay. Recovery must preserve authorization, answer hiding and valid grounding; history deletion is not a remedy.
- **R-03 — Completed score can be overwritten after key release (SECURITY / INTERNAL).** Actual evaluate route fixture: first submission score 0 releases review; second submission using disclosed answers returns 200 and changes the same row to 100. Two writes; update has no incomplete-only/CAS guard. Make completion immutable or explicitly controlled and idempotent; do not rely on disabling a button.
- **R-04 — Failed generation compensation leaves orphan (INTERNAL triggered by EXTERNAL).** Failed question insert plus failed session delete is swallowed; caller sees 502 but no reconciliation protocol resolves orphan session.
- **R-05 — Ambiguous commit retry creates duplicate logical session (INTERNAL triggered by EXTERNAL).** First creation commits but response is lost; retry creates another session. Need stable logical request identity and atomic/reconcilable persistence.

### 32. Confirmed P2

- **R-06:** fixed first source window excludes later content and encourages saturation (INTERNAL).
- **R-07:** quote presence does not establish correct key/meaning; mixed-valid sets discarded; malformed provider envelope produces uncontrolled 500 (INTERNAL, externally triggered where applicable). Never salvage an invalid key or weak evidence simply to improve completion rate.
- **R-08:** invalid nonempty TTS bytes accepted (INTERNAL handling of EXTERNAL output).
- **R-09:** empty/missing Whisper treated as success; non-string crashes; UI placeholder could be submitted (INTERNAL handling of EXTERNAL output).
- **R-10:** Storage-first delete can leave metadata pointing at a removed object; 502 is honest but reconciliation is absent (INTERNAL/EXTERNAL).
- **R-11:** stored v1 review is not shape-validated; actual LearningReview render crashes (INTERNAL).
- **R-12:** no app transport deadline/cancellation and success-shape validation (INTERNAL/EXTERNAL); pending spinner and `{}` acceptance reproduced, duration inferred.
- **R-13:** raw provider/backend diagnostics can reach normal UX (INTERNAL, EXTERNAL trigger).

### 33. P3 and unconfirmed candidates

**No separately confirmed P3 finding.** Successful action promises have no eviction (source-confirmed risk; no measured memory exhaustion). Upload compensation failure and public-registration orphan proof are source candidates, not newly reproduced dual-fault results. Two-browser stale Admin edits, logout-mid-evaluation navigation and real browser audio playback remain verification gaps. Do not upgrade these to confirmed corruption without targeted tests.

### 34. Controllable findings

R-01–R-13 require changes to ULex state boundaries, completion immutability, persistence protocol, bounded safe fallback, parsing/media validation, source coverage and UX. Provider availability cannot explain the exact-repeat veto or cross-identity cached result. All remedies should keep backend ownership, Active enforcement, private Storage and answer-key isolation intact.

### 35. External limitations and skips

No forced live provider outages, paid generation/transcription/TTS, invitation delivery, password recovery delivery, account mutation, destructive Storage write/delete or live recommendation mutation was performed. The three live browser role checks, Reading/Listening real-history replay, fresh live Storage/anonymous old-URL replay, true concurrent SQL connections and the per-screen full network Cartesian matrix are explicitly skipped. Existing deployed-source reports were not redownloaded in this run. These gaps do not negate controlled defect reproduction, but they must be revisited after hardening; this audit is not deployment acceptance.

### 36. Prioritized remediation order (proposal only)

1. Close cached-result identity leakage (R-01); add real cross-account history/logout browser verification.
2. Enforce one durable completion / replay policy for evaluations (R-03), including concurrent submissions and lost response retry.
3. Design atomic/reconcilable generation with stable action identity (R-04/R-05).
4. Add a safe finite-source novelty fallback and rotating source coverage (R-02/R-06); retain private access, authoritative CEFR, strict keys and grounding.
5. Validate provider envelopes, stored reviews and media/transcripts; strengthen semantic checks and selective repair where safe (R-07–R-09/R-11).
6. Resolve material side-effect reconciliation, frontend timeouts/cancellation/schema checks and friendly error mapping (R-10/R-12/R-13).
7. Verify skipped browser, recovery, concurrency and provider-delivery cases with disposable fixtures and agreed paid budgets, then perform acceptance separately.

### 37. Blockers before Phase 16F.3

R-01 privacy, R-03 score integrity, R-02 repeat-use blockage and R-04/R-05 persistence consistency require hardening before claiming reliable multi-question practice acceptance. Lower-priority defects also need a tracked disposition. Automated suite PASS does not override reproduced product FAIL. No audit infrastructure blocker prevents documenting these findings; live browser coverage remains a limitation.

### 38. Exact audit files added

No inherited file was modified by the audit. New files only:

- `backend/tests/test_reliability_audit.py`
- `backend/tests/reliability_live_read.py`
- `backend/tests/reliability_sql.mjs`
- `backend/tests/reliability_finalize.py`
- `frontend/tests/reliability-audit.test.tsx`
- `docs/reliability-failure-mode-audit.md`
- `docs/reliability-baseline.json`
- `docs/reliability-backend-evidence.json`
- `docs/reliability-frontend-evidence.json`
- `docs/reliability-live-read-evidence.json`
- `docs/reliability-sql-evidence.json`
- `docs/reliability-preservation-evidence.json`
- `docs/reliability-raw-error-sites.json`
- `docs/reliability-backend-test-run.txt`
- `docs/reliability-frontend-test-run.txt`
- `docs/reliability-sql-run.txt`
- `docs/reliability-typescript-run.txt`
- `docs/reliability-build-run.txt`

## Final decision

**READY FOR HARDENING.** The audit has a reproducible, prioritized reliability picture with explicit coverage gaps. This is **not Phase 16F.3 acceptance**. Production changes and further phases were not started. Stop here for review.
