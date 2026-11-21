# ULex Migration 007 live verification and manual reliability acceptance

Verification date: 2026-10-08. Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. The inherited dirty worktree was preserved. No production source or migration was changed, no migration reapplied, and no deployment, commit, push, merge or history reset was performed.

## Live migration verdict: MATCH

Migration 006 remains live and matches its canonical functions, generation-action ledger, constraints, RLS and explicit browser/service-role privileges. Migration 007 is live and **MATCHES** the local migration. Read-only catalog verification produced **239 canonical comparisons, 239 MATCH, 0 mismatches** across migrations 001–007. This is definition/security verification, not a claim that destructive live cleanup was exercised.

The query used `BEGIN READ ONLY`, catalog SELECT and `ROLLBACK`. It did not read private application content or issue application writes. Evidence: [catalog comparison](phase16f2-live-catalog-evidence.json), [read-only query](phase16f2-live-catalog.sql), [comparison tool](phase16f2-live-catalog-check.py), [isolated expected catalog](phase16f2-live-expected-catalog.json).

| Migration 007 requirement | Live catalog result |
| --- | --- |
| `materials.deletion_state` | MATCH: text, NOT NULL, default `active` |
| State constraint | MATCH: only `active` / `pending_delete` |
| Restrictive visibility | MATCH: pending rows require canonical Active Teacher/Admin helpers, alongside existing ownership policies |
| Browser state mutation | MATCH: trigger restricts state changes to service_role/postgres |
| Reactivation / pending locator replacement | MATCH: guarded against |
| History protection | MATCH: referenced material cannot enter pending deletion |
| New practice against pending material | MATCH: guard locks parent material and rejects pending state |
| Triggers | MATCH: definitions and enabled status |
| Helper security | MATCH: material guard SECURITY INVOKER; practice guard SECURITY DEFINER; explicit empty search_path |
| Grants/revokes | MATCH: explicit PUBLIC/anon/authenticated execute revokes; intended service privileges preserved |
| Migrations 001–006 | MATCH: canonical columns, constraints, functions, policies, triggers and RLS remain intact |

Normalization accounts for whitespace/schema qualification and PostgreSQL versions representing NOT NULL differently; column nullability is compared directly. Platform default table grants differ from the isolated fixture. Effective exercise-question browser denial is checked through the matching restrictive RLS policy; explicit ledger privilege revokes and migration-defined helper privileges are checked separately. These differences are not missing security guards.

Materials and payment-proof buckets remain private in the live catalog, with canonical Storage policies intact. This run did not repeat historical URL GET or role-session acceptance tests.

## R-01 through R-13

“CLOSED” below means the implemented remediation passes the current offline regression suites; live database definitions also match where applicable. Manual provider, browser and destructive workflow acceptance remains explicitly pending.

| Finding | Status | Current evidence |
| --- | --- | --- |
| R-01 private Result across identities | CLOSED | Ownership, identity/logout/Back and late-response regressions |
| R-02 novelty/history exhaustion | CLOSED | Bounded selective top-up and finite-source fallback |
| R-03 completion overwrite | CLOSED | Conditional immutable completion; identical-answer recovery, conflicting-answer rejection, zero-score handling |
| R-04 orphan persistence | CLOSED | Transactional RPC persistence and real isolated SQL rollback |
| R-05 ambiguous commit duplicates | CLOSED | Durable action uniqueness and recovery before PDF/provider calls |
| R-06 prefix-only source coverage | CLOSED | Bounded later source windows; stable same-action selection and Student independence |
| R-07 semantic/provider validation | CLOSED | Key/evidence/correction, negation/number and malformed-envelope regressions |
| R-08 invalid TTS media | CLOSED | Empty/JSON/HTML/wrong type/header and provider-failure regressions |
| R-09 invalid/empty Whisper | CLOSED | Strict transcript shape, no-speech retry and controlled provider errors |
| R-10 partial material deletion | CLOSED | Pending-first fault/retry tests, isolated SQL guards, and **live 007 catalog MATCH**; destructive live E2E pending |
| R-11 malformed stored review | CLOSED | Backend validation and real React malformed-review tests |
| R-12 transport deadline/response shape | CLOSED | Auth/body/cancellation deadlines, deliberate retry and invalid success DTO tests |
| R-13 diagnostic exposure | CLOSED | Safe typed user errors and sanitized diagnostic fault tests |

No paid OpenAI, TTS or Whisper call was made. Lexical grounding is conservative, not a complete proof of linguistic quality; valid paraphrases may be rejected. Random source selection can repeat a window. TTS header checks do not replace full media decoding. Real provider quality/playback and heavy-history repeat behavior require the manual checks below.

## Final automated checks

| Check | PASS | FAIL | SKIPPED |
| --- | ---: | ---: | ---: |
| Frontend full suite (20 files) | 256 | 0 | 0 |
| Backend full suite | 184 | 0 | 0 |
| Isolated SQL suite, migrations 001–007 | 49 | 0 | 1 |
| TypeScript `tsc --noEmit` | PASS | — | — |
| Python compile, app and tests | PASS | — | — |
| Production Vite build | PASS | — | — |
| `git diff --check` | PASS | — | — |

SQL skip: true simultaneous multi-connection lock contention; PGlite has one connection. Sequential competing writes, row locks, rollback, idempotency and pending guards were tested. Do not interpret this as a multi-process concurrency pass. The build reports a non-blocking chunk-size warning; diff checking reports existing line-ending warnings without whitespace errors.

Logs: [frontend](phase16f2-live-frontend-run.txt), [backend](phase16f2-live-backend-run.txt), [SQL](phase16f2-live-sql-run.txt), [TypeScript](phase16f2-live-typescript-run.txt), [compile](phase16f2-live-compile-run.txt), [build](phase16f2-live-build-run.txt), [diff](phase16f2-live-diff-check.txt). Sanitized observations are in the corresponding `phase16f2-live-*-evidence.json` files. The SQL evidence inherits an older method label mentioning 001–005; its actual executed wrapper and results include 006 and 007. Prior-phase evidence was preserved by redirecting current test artifacts to new filenames.

## Remaining manual Student acceptance — NOT RUN here

Keep the heavy-history Student, existing material and history intact. Record the starting history count, then repeat the **same Student + same material + same skill** at least twice for each relevant skill. New practices may add history; never reset history to obtain a pass. Label each outcome PASS / FAIL / SKIPPED, recording the skill and sanitized HTTP/error result if it fails. Generating/evaluating practices and using audio providers incurs paid calls and persists data: perform these only during the separately authorized manual session.

- [ ] **Reading:** use the same existing material; generate exactly five questions, complete them, check detailed review, and repeat Reading. Both attempts succeed without novelty/history-only 422; questions vary where source content permits.
- [ ] **Listening:** five questions; audio plays and replays. Transcript is hidden during practice. After completion, Show Transcript and detailed review work. Repeat the same material/skill without a history blocker.
- [ ] **Writing:** material-based, CEFR-appropriate prompt; repeat successfully with variation where possible. Feedback quotes a real Student fragment and supplies a correction, explanation, example and practical tip.
- [ ] **Speaking:** record/transcribe. Empty/no-speech prompts rerecording. Valid transcript evaluates and receives detailed text-based feedback. No pronunciation, accent, intonation or speech-rate claims. Repeating the skill does not permanently block practice.
- [ ] **Identity safety:** complete/view Student A's Result, log out, log into another available account/role, then use browser Back. A's private result/transcript must not appear, including after delayed responses. SKIP if a second session is unavailable.
- [ ] **History:** Result refresh and History → PracticeDetail work. An existing score-zero practice is completed. Unfinished practice exposes neither answer keys nor transcript. If no suitable zero-score record exists, mark that live check SKIPPED rather than manufacture history; automated zero-score coverage passes.

## Remaining manual Teacher/Admin acceptance — NOT RUN here

- [ ] **Teacher:** Dashboard, Students, Materials and Level Recommendation show authorized data only; other classes/Students are inaccessible. Pending deletion is clearly represented and unusable for generation.
- [ ] **Admin:** StudentDetail and Teacher management render correctly; failures have friendly messages, without raw backend/provider details.
- [ ] **Admin mutations, dedicated fixtures only:** Set Initial Level is available only for NULL; an existing CEFR cannot be directly overwritten. Check Edit Profile, class membership and status using disposable accounts with known starting values; restore permissible changes afterward. Do not alter the heavy-history Student's level, status or membership.
- [ ] **Recommendation:** verify Pending-only Teacher submission and authorized Admin decisions using a separately approved disposable fixture if mutations are needed; do not apply a recommendation to the stress Student solely for testing.
- [ ] Account creation/invitations and recommendation/status decisions are live writes (and may send email); they require a separately authorized session. This report does not authorize or execute them.

## Disposable material deletion plan — DO NOT EXECUTE YET

Legend: **READ** = read-only inspection; **WRITE** = live database/Storage mutation or attempted mutation; **PAID** = provider call. Do not use any important thesis material. The current delete endpoint authorizes the **uploading Active Teacher in their own class**. Admin deletion returns 403; Admin read access is allowed. No Admin deletion feature is introduced by this verification.

1. **WRITE:** the test Teacher uploads a dedicated disposable PDF A through the authenticated backend. **READ:** record fixture ID privately, confirm scoped locator, ownership/class and zero practice references. Do not publish object URLs or tokens.
2. For the smallest retry scenario, use a separately reviewed, fixture-specific test harness that calls the real endpoint but injects a one-time metadata-deletion confirmation failure **after real Storage cleanup**, only for A. **WRITE:** request authorized Teacher deletion; verify pending transition precedes Storage cleanup. Do not change global permissions, production code, or unrelated requests. This harness is a proposal, not created/executed here.
3. **READ:** A remains `pending_delete`, its Storage object is absent and the endpoint reported a controlled failure rather than false success. An authorized Student's signing/generation attempt must reject the pending material before PDF/AI/provider execution (**no PAID call**). Browser roles cannot reactivate it or replace its locator. Do not mutate state directly to simulate this on live data.
4. **WRITE:** retry the authenticated Teacher delete. Already-absent Storage is treated as successful cleanup; conditional pending metadata deletion completes. **READ:** confirm both object and metadata absent. This proves the missing-object retry path. A normal successful cleanup can be checked with a second unused disposable material only if separately authorized.
5. **Attempted WRITE, expected no effect:** an Admin delete request is denied with 403 under the current contract. An unrelated Teacher is also denied. Reconcile any desire for Admin deletion separately before changing this expectation.
6. History-protection test needs a separate disposable material B with genuine authorized practice history. Creating that history is **WRITE**, and normal generation may be **PAID**; alternatively use a separately reviewed non-paid test fixture. Do not create either now. **READ:** confirm references. **Attempted WRITE:** authorized Teacher delete must return 409 before Storage cleanup. **READ:** B, its object and all practice history remain intact. Never delete history to force cleanup; keep B as a protected fixture.

The transient pending state in a normal successful request is better observed through the controlled fixture failure than assumed from final absence. There is no automatic cleanup worker: reconciliation is an authorized explicit retry. True simultaneous generation/deletion contention should be checked separately in an isolated multi-connection PostgreSQL environment.

## Readiness and blockers

**Ready for manual reliability acceptance:** 006/007 match live, R-01–R-13 regression checks pass, and no confirmed code or catalog blocker was found. Heavy-history data was not written/reset by this run. Starting tracked/untracked source, migration and prior evidence hashes are checked in [preservation evidence](phase16f2-live-preservation.json).

**Manual acceptance is still pending**, especially heavy-history repeat generation, real provider output quality/audio/no-speech behavior, browser identity safety, role UI and disposable cleanup E2E. Paid tests and live mutations are deliberately not counted as passes. True multi-connection concurrency remains an isolated test gap.

**Phase 16F.3 remains gated:** finish and review the manual outcomes, resolve any failures, and obtain the user's instruction to proceed. This report does not declare full manual acceptance complete and does not begin Phase 16F.3.

Only new `docs/phase16f2-live-*` verification/report artifacts were created in this turn. No rotation, deployment, commit or push was performed. Stop after this report.
