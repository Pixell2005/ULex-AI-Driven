# Phase 16F.2.2A — Critical Reliability Hardening

Date: 7 October 2026. Decision: **CRITICAL HARDENING PASSED** for the reviewed local implementation and offline regressions. **Migration 006 is NOT live.** This is not deployment or Phase 16F.3 acceptance.

## 1. Baseline and preservation

Branch `development`, HEAD `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`, unchanged. The worktree intentionally already contained Phase 16F.2 reviews, Admin account management, StudentDetail refinement, the reliability audit, and the local credential ignore rule. No reset, revert, commit, push, merge, deploy, rotation, live SQL, password change, invitation or application-data mutation occurred.

The source baseline is recorded in `critical-reliability-baseline.json` and the original `reliability-baseline.json`. Of 104 previously protected source/configuration files, **97 remain byte-identical** and seven contain the authorized changes listed below; **zero unexpected inherited source changes**. New files are additional to that manifest. Existing Admin, learning-review component/service, account-management service and .gitignore work was retained. Audit reproducers were updated to assert corrected invariants and write separate `critical-reliability-*` artifacts; the historical audit report/results remain historical evidence, not new acceptance results.

## 2. Exact files changed in this phase

Production files modified:

- `backend/app/routes/ai.py`
- `backend/app/routes/evaluate.py`
- `backend/app/services/exercise_design.py`
- `backend/app/services/openai_service.py`
- `frontend/src/lib/backend.ts`
- `frontend/src/pages/student/Exercise.tsx`
- `frontend/src/pages/student/Result.tsx`

Production files added:

- `backend/app/services/generation_persistence.py`
- [Full migration 006 SQL](../supabase/migrations/006_critical_reliability.sql)

Tests modified (existing coverage retained; superseded defect expectations corrected):

- `backend/tests/test_phase16_security.py`
- `backend/tests/test_phase16e2a_security.py`
- `backend/tests/test_phase16f1_generation.py`
- `backend/tests/test_reliability_audit.py`
- `frontend/tests/phase16e2b-generation.test.tsx`
- `frontend/tests/phase16e2c-practice.test.tsx`
- `frontend/tests/phase16f2-review.test.tsx`
- `frontend/tests/reliability-audit.test.tsx`

Tests/harnesses added:

- `backend/tests/generation_test_support.py`
- `backend/tests/test_critical_reliability.py`
- `backend/tests/critical_reliability_sql.mjs`
- `backend/tests/critical_reliability_live_read.py`
- `frontend/tests/critical-reliability-result.test.tsx`

Documentation/evidence added:

- `docs/phase16f2-critical-reliability-hardening.md`
- `docs/critical-reliability-baseline.json`
- `docs/critical-reliability-preservation.json`
- `docs/critical-reliability-audit-evidence.json`
- `docs/critical-reliability-frontend-evidence.json`
- `docs/critical-reliability-live-read-evidence.json`
- `docs/critical-reliability-sql-evidence.json`
- `docs/critical-reliability-backend-run.txt`
- `docs/critical-reliability-frontend-run.txt`
- `docs/critical-reliability-sql-run.txt`
- `docs/critical-reliability-live-run.txt`
- `docs/critical-reliability-typescript-run.txt`
- `docs/critical-reliability-build-run.txt`

These are phase-specific changes; the entire Git diff also includes inherited work and must not be mistaken for this phase's change list.

## 3–5. R-01: root cause, fix and actual component tests

Result previously merged private navigation-state feedback/review with a backend result and used cached review when the current user's GET failed. A correct backend 403 therefore did not prevent disclosure in the shared browser.

Result now uses navigation state only to obtain a session locator. Private score, feedback, answer review and transcript come exclusively from the authenticated backend review endpoint. Saved responses are bound to both the current user ID and session ID, checked during render before effects can clear state. Identity changes invalidate requests; stale responses cannot repopulate the page. 401/403/error responses do not unlock private fallback. A missing session locator stays empty, even if history state contains a score. No private data was added to localStorage.

Actual Result + RequireRole tests verify A's authorized zero-score result, transcript toggle, switch to B without a page refresh, stale Back navigation, 401/403 denial, logout then Back, login A again and fresh authorized retrieval, and delayed A response after B signs in. A's synthetic feedback, questions, correct answers and transcript are absent for B/logged-out states. The original cached-state reproduction now verifies denial rather than disclosure.

## 6–10. R-02: finite-source generation and history

Root cause: exact-history similarity was a hard veto on every attempt. Three valid but repeated responses became a novelty-only 422.

History remains Student/material/skill scoped and bounded. Ordered first-five question records receive the strongest avoidance preference; next 15 receive a weaker penalty; older records receive a smaller penalty. This is an explicit question-recency heuristic rather than an age-in-days guarantee. Current profile CEFR remains authoritative; within-level difficulty still uses bounded completed scores, including zero.

Reading/Listening prompt for a pool of ten candidates, two per CEFR blueprint type. Members are validated independently for text, four distinct options, strict integer key range, difficulty and verbatim source/passage quote membership. Hard-invalid members are discarded. Valid members for the same passage are retained across at most three application calls; top-up messages include retained questions, unchanged passage/script and missing types. Questions from different passages are never merged. The selector minimizes recency penalties while retaining the five required types and excluding equivalent questions inside the new practice; final output passes the existing strict five-question parser. Similarity/penalties are precomputed so selection does not repeatedly compare the same strings. Pools remain bounded at 30 retained members.

When a valid alternative arrives, recent exact repetition is avoided. If only an otherwise hard-valid old set/task can be formed after bounded attempts, history alone does not invalidate it. Exact same-set reuse is a last resort, not the first choice. This fallback does not clear history, relax source quote validation, change CEFR, fabricate questions or combine unsupported passages. Structural answer-key and evidence guards were preserved; the broader semantic-grounding limitations identified in R-07 still require later work.

Regression stress covers all four skills at 0/5/20/50 prior practices, and the updated audit at 0/1/5/10/20/50 plus 30 seeded histories. Old exact-repeat fixtures now return valid exercises within three calls. Short source and a moderate extended-source fixture succeed at A2/B1/B2; their level blueprints remain distinct. Missing type, invalid evidence and duplicate questions remain rejected. A four-valid/one-invalid pool plus a one-question valid top-up succeeds without discarding the good four. A larger pool prefers fresh valid angles.

Generation alone configures the SDK with `max_retries=0` and a 45-second transport timeout, so its three application attempts are not multiplied by hidden SDK retries. This configuration has a regression assertion. Other AI workflows retain their existing client settings; their broader timeout/retry hardening remains later work. The generation budget is per request, not a global billing guarantee across concurrent requests.

Writing/Speaking use the same recency preference and least-repeated hard-valid fallback for one grounded task; recent prompts trigger another attempt and a different angle wins when available. Speaking remains transcript-only, with no pronunciation scoring added.

Read-only real-account evidence: the Student still has **24 observed sessions**; no history was removed. Replaying the stored Writing/Speaking prompts against their real bounded history with **mocked model transport** now returns **PASS after three calls**. These are service replays, not paid natural-model or live PDF-quality acceptance. Reading/Listening real replay was SKIPPED because the latest historical sessions were not usable modern five-question/script fixtures; offline tests cover both.

Genuine malformed/insufficient material or unavailable provider failures use controlled generation error codes and friendly messages. The generation client exposes that message and code/status metadata rather than raw internal validator/provider details. No Student-facing novelty-exhaustion wording remains in the production generator.

## 11–14. R-03: durable completion and retry

Root cause: evaluation did not load completion state and updated by session/owner without requiring an unfinished score.

The endpoint now loads score and durable submission/result fields. A completed row includes score zero. Objective submissions must still pass complete canonical selection validation against stored question indexes/options; their validated map is compared to the stored map. Writing/Speaking compare persisted submission text with edge whitespace stripped; punctuation, case and substantive text remain significant. Changing duration or incidental recording metadata does not change the submitted answer identity or rewrite the stored result.

An identical completed submission reconstructs the existing score/feedback/review without an UPDATE or another paid evaluation call. A different submission receives **409**. Initial completion uses `id + student_id + score IS NULL` in one PostgREST conditional UPDATE. A competing write that returns no row is reread; the same winner can be recovered, and a different winner cannot be overwritten. A lost PATCH acknowledgement is also reread before reporting an unconfirmed outcome. If the database remains unavailable, the response honestly asks the Student to retry the same submission.

Tests cover NULL→completion; immutable 0 and 100; 0→disclosed-key replay denied; identical replay; lost commit acknowledgement; competing completion; changed Writing/Speaking text rejected; and identical productive retries without another model call. Isolated SQL confirms that a real incomplete-only UPDATE cannot replace zero or 100 after the first completion. Concurrent productive requests may both begin AI while the row is unfinished; only one result can become authoritative. This phase does not claim single provider billing for simultaneous pre-completion requests.

## 15–20. R-04/R-05: action identity and atomic persistence

Root causes: separate session/question REST inserts required unreliable compensation; a committed insert with lost acknowledgement had no durable logical action identity.

The browser sends a required UUID `action_id`. Existing Start Practice UUIDs now reach the backend; Retry reuses that UUID. Direct Exercise navigation creates an opaque UUID and replaces the browser history state to preserve it across reload/restored navigation. In-memory StrictMode deduplication remains, but it is only an optimization. A different Start action gets a different UUID. Requests without an action ID fail before RPC/PDF/AI.

Migration 006 adds a private, browser-inaccessible generation action ledger and service-role-only RPCs. The action UUID is globally unique; owner/material/skill/CEFR are stored alongside its one durable session and safe response. The backend still authenticates JWT, checks Active profile and material access, and computes authoritative CEFR before action recovery. SQL independently checks current profile/context and material permissions. A second Student cannot recover or claim another owner's action ID, even when both are enrolled; mismatched material/skill/CEFR rejects reuse. An action ID is never an identity credential.

`recover_generated_practice` retrieves an authorized prior safe result **before PDF extraction or AI**. `persist_generated_practice` takes an action-scoped transaction advisory lock, checks for a prior result, inserts the session, required five/one questions, and the action ledger in **one database transaction**. The UUID primary key and unique session reference are additional integrity boundaries. Any question failure rolls back everything, including previously inserted questions and the session. No REST compensation fallback exists. Listening script and raw keys remain stored server-side; the safe response has neither. RPC grants exclude PUBLIC, anon and authenticated, and every SECURITY DEFINER function specifies an empty search_path.

Lost-response regression: a simulated successful commit followed by a failed acknowledgement returns a controlled unconfirmed response; Retry of the same action recovers the same session and does not call PDF/AI again. SQL tests verify same-ID recovery, different legitimate IDs, collision denial, context mismatch and denied browser execution/table reads. A failure deliberately injected in the last question after earlier inserts leaves **no session, no questions, no action**. Existing historical orphan rows were not deleted; the guarantee applies to the new transaction path.

**Migration status: CREATED, OFFLINE TESTED, NOT APPLIED LIVE.** It applies after 001–005 and reapplies in PGlite. Existing migrations/policies were not rewritten. Independent REST writes cannot supply this atomic cross-table/idempotency guarantee, which is why the authorized migration is necessary.

Manual step required later: open `supabase/migrations/006_critical_reliability.sql`, review its complete BEGIN/COMMIT SQL, and run it manually through the intended Supabase project's SQL Editor **after 001–005**. Confirm both RPCs are visible in PostgREST before enabling/deploying the dependent application version. If schema discovery lags, refresh the PostgREST schema cache. Do not enable the new generation flow against a production project without 006. The new backend fails closed with a friendly unavailability message when the RPC is missing; it never reverts to old partial inserts. No live migration or dependent deployment was performed here.

## 21. Security regressions

Full backend/frontend and isolated SQL suites retain JWT verification, Active checks, Student ownership, cross-class material denial before download/AI, private PDF extraction without public HTTP, all five browser-hidden answer keys, payment-proof privacy, completed-only review, NULL versus zero behavior, Pending-only Teacher recommendation policies, atomic privileged recommendation review, registration reconciliation/paginated Auth lookup, class capacity, account management and recovery gates.

Fresh secure role reads returned Active Student/Teacher/Admin profiles and **HTTP200 with zero exercise-question rows** for browser-role key queries (filtered data, not key exposure). No credentials/tokens/cookies/recovery links/object URLs or question content were printed. New action ledger/RPC browser denials are additionally verified in SQL. Authoritative CEFR is tested despite a client C2 request when the profile is B1. Listening still has five questions, authenticated session audio, no exercise transcript, and post-completion review at zero.

## 22–25. Exact final checks

| Check | PASS | FAIL | SKIPPED | Evidence |
|---|---:|---:|---:|---|
| Full frontend | 223 | 0 | 0 | 19 files; `critical-reliability-frontend-run.txt` |
| Full backend unittest | 165 | 0 | 0 | `critical-reliability-backend-run.txt` |
| Isolated PostgreSQL/PGlite | 42 | 0 | 1 | `critical-reliability-sql-evidence.json` |
| TypeScript | 1 | 0 | 0 | `npx tsc --noEmit`, exit 0 |
| Python compile | 1 | 0 | 0 | `compileall -q app tests`, exit 0 |
| Production frontend build | 1 | 0 | 0 | build exit 0 |
| Git diff check | 1 | 0 | 0 | `git diff --check`, exit 0 |

Focused tests are already included in these unique suite totals. Product observation counts in audit JSON are not extra tests. Initial full runs exposed older expectations of the defects and older REST mocks; those fixtures/contracts were updated, not silently skipped. Final reruns pass. Build retains non-blocking native-config and large-chunk warnings; no UI redesign or bundle optimization was undertaken.

## 26. Skips, live limitations and later manual test

- True simultaneous multi-connection SQL contention: SKIPPED because PGlite is single-connection. Real transactional rollback, ordered same-action requests, PK constraints, advisory-lock invocation and conditional completion are tested; backend competing-winner fixtures are also tested.
- Real browser Student/Teacher/Admin acceptance and recovery email delivery: SKIPPED in this phase. Actual React component/session-switch fixtures and secure live REST role reads are distinct evidence.
- Real Reading/Listening heavy-history service replay: SKIPPED for unusable historical latest-record shapes; offline all-four-skill fixtures pass.
- Live migration/RPC mutation and dependent deployment: NOT PERFORMED by instruction.
- Paid generation, TTS, Whisper and evaluation, real invitations/password/enrollment/status mutations, Storage deletion/rotation: NOT PERFORMED.

After manual migration and approved activation, a minimal manual acceptance plan is: use the same heavy-history Student, same material and skill; approve one paid generation call; confirm success and one durable session; retry the same browser action to confirm the same session without another generation call; complete once, retry identical input, then verify different input gets conflict; sign out, sign in as another Student and use Back to verify no old result/transcript. Additional paid skills require an explicit budget/authorization. Preserve the existing history throughout.

## 27–31. Finding status

| Finding | Final implementation status | Regression evidence | Live status |
|---|---|---|---|
| R-01 | **CLOSED** | actual Result/RequireRole A→B/logout/Back/401/403/late-response/A-again | real browser acceptance pending |
| R-02 | **CLOSED** | old repeat fixtures succeed; four-skill stress; partial top-up; short/moderate source; real productive history mock replay | paid natural-model acceptance pending |
| R-03 | **CLOSED** | immutable 0/100, same/changed submissions, lost acknowledgement, competing winner, productive no-AI retry, real SQL conditional writes | real live mutation skipped |
| R-04 | **CLOSED** | real SQL last-question failure rolls back entire transaction; route has no compensation path | requires manual 006 before live closure |
| R-05 | **CLOSED** | same-ID SQL recovery, lost response route recovery, distinct IDs, cross-owner/context denial, browser action persistence | requires manual 006 before live closure |

CLOSED here means the old defect has a tested corrected invariant in the proposed implementation. It does **not** assert the migration-dependent fixes are already active in the live project.

## 32. Remaining lower-priority work

R-06 source-window coverage remains OPEN (first 12,000 characters). R-07 semantic answer/correction grounding remains OPEN; independent candidate selection and generation envelope handling improved as required for R-02, but quote membership does not prove pedagogical correctness. R-08 TTS media validation, R-09 empty/malformed Whisper handling, R-10 Storage side-effect reconciliation, R-11 stored review shape validation, R-12 general transport deadlines/schemas and R-13 broad raw-error UX cleanup remain OPEN. Friendly generation errors were narrowed to this critical flow. No lower-priority phase was started automatically.

## Final decision

**CRITICAL HARDENING PASSED.** R-01 through R-05 have regression-tested local implementation fixes. Manual migration 006 and subsequent live acceptance remain required. Stop here; no Phase 16F.3, Phase 17, deployment, commit, push or merge.
