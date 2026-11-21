# Practice-leave regression recovery

## Decision

The shared navigation implementation has been surgically replaced and all offline sequential tests pass. **The reported real dependency timeouts have not been established as fixed.** No test or captured trace proves that the previous UI caused the real connection failure. Therefore this report does not authorize another paid real test and ends with the conservative NOT RECOVERED verdict.

## Baselines and exact scope

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. HEAD is not a usable full rollback target because substantial accepted stabilization is uncommitted. No reset, checkout, commit, push or deployment was performed.

The historical pre-leave reference is `docs/practice-leave-baseline.json` (173 production hashes). Hashes do not contain recoverable source, so no claim is made that a whole uncommitted Exercise file was restored from Git. Shared `backend.ts`, `practice-generation.ts`, backend `routes/ai.py`, `pdf_service.py` and `supabase_service.py` still match that pre-leave baseline exactly. AppShell has been restored byte-for-byte to its pre-leave hash.

The recovery-start snapshot is `practice-recovery-baseline.json` (175 production files). Before editing, `practice-recovery-allowlist.json` restricted changes to exactly:

1. `frontend/src/pages/student/Exercise.tsx`
2. `frontend/src/components/PracticeLeaveGuard.tsx`
3. `frontend/src/components/layout/AppShell.tsx`

Recovery changes exactly those three files. Exact reversal/replacement coordinates relative to the recovery-start files are retained in `practice-recovery-hunks.json`: guard hunks at old lines 1 and 37; AppShell removals at old lines 6 and 58; Exercise wrapper removal around old line 9, UI completion/factory separation around old line 94, and six pure return envelopes from old lines 419 through 833. Current anchors are Exercise line 17 (route component), line 93 (Speaking-only factory), line 96 (leaf rendering), guard line 12 (navigation confirmation), and AppShell line 59 (restored sign-out). All 172 other production files are unchanged, including every backend file and Supabase file. `practice-recovery-preservation.json` records the comparison. The recovery-start versions are retained in `practice-recovery-before-*.txt`; `practice-recovery-production.patch` contains exact before/after hunks and line coordinates. The before-implementation test fixtures are copies of those frontend sources, with only their imports relocated into the test directory.

## What was removed and restored

- Exercise's outer `<PracticeLeaveGuard><ExerciseContent /></PracticeLeaveGuard>` wrapper was removed. The route again owns Exercise's hooks directly.
- The Context provider, policy-registration hook/effect, globally registered external leave callback, external confirmation promise/resolver and separate external dialog path were removed.
- AppShell's leave import and awaited sign-out gate were removed. Its original navigation/Auth behavior and exact bytes were restored. Sign-out no longer waits on a global Exercise callback. Auth-forced redirects and sign-out retain their pre-leave behavior; custom confirmation covers Exercise router navigation, not an asynchronous Auth sign-out operation.
- Non-Speaking Exercise mounts no longer initialize the Speaking fresh-action factory. This was unnecessary local UUID/promise-factory setup, not a Speaking API call.
- The ordinary Reading/Listening `generateForAction(actionKey, request)` invocation, action identity, generation effect dependencies, fetch helper, timer/controller lifetime, promise deduplication and Listening TTS helper were not changed.
- GeneratePractice was audited and left unchanged: it navigates with the selected skill and a fresh practice action; it performs no API preparation itself.

Reading/Listening shared request behavior was tested successfully with the old guard removed **before** the replacement confirmation was added (`practice-recovery-removal-run.txt`: 9 passed). No old Resume UI was restored.

## Confirmed mechanisms versus unresolved real failure

Confirmed UI changes from the previous task were extra component/context/effect registration, globally deferred sign-out, and creation of a Speaking action factory even on Reading/Listening mounts. Router blocking deliberately retains an incomplete mounted exercise until Stay/Leave. The replacement removes the wrapper and global coordination.

Controlled instrumentation shows that the original guard **did not add Reading/Listening generation API calls or Speaking lifecycle requests**. Both before and after ordinary practice generation starts once. StrictMode runs the generation effect twice per logical mount, but the unchanged action-promise helper makes one request. Each actual authenticated fetch creates its own live AbortSignal. There was no stale aborted signal, duplicate PDF/provider preparation or duplicate generation request in the offline reproductions.

This evidence does not support claiming that the UI caused backend ConnectTimeout. The exact real causal mechanism remains unconfirmed. The task's reported slowdown, repeat-practice 502/500 and recovery after restarting are user observations; they were not independently reproduced with remote services.

Read-only inspection of existing local metadata found:

| Skill | Saved final stage | HTTP | Provider calls | Persistence reached |
| --- | --- | --- | --- | --- |
| Reading | SUCCESS | 200 | 3 | Yes |
| Reading | PDF_EXTRACTION | 500 | 0 | No |
| Listening | SUCCESS | 200 | 3 | Yes |
| Listening | SEMANTIC_VERIFIER | 502 | 3 | No |
| Reading | MATERIAL_LOAD | 500 | 0 | No |
| Reading | SUCCESS | 200 | 3 | Yes |

The filtered evidence is `practice-recovery-existing-metadata.json`; no URLs, IDs, content, tokens or provider bodies were exported. These records place different failures at different server stages, and include a later Reading success. They do not prove that the success followed a worker restart, that the Listening verifier error was a ConnectTimeout, or why a remote connection stalled. No reliable per-stage latency was present; no OpenAI-latency benchmark was performed.

There is a confirmed **existing** server error-handling gap: `supabase_get_one` and `supabase_download_object` use `httpx.Client` and do not wrap `httpx.ConnectTimeout` as RuntimeError. The material/PDF route catches RuntimeError, so an escaping HTTPX exception reaches the global unexpected-error handler and yields HTTP 500. Offline probes prove this behavior in the actual unchanged helpers. This explains how that exception class can produce the observed 500, but not the underlying reason the connection timed out or a causal link to leave confirmation. The helpers match their pre-leave hashes. They were **not modified**, in compliance with the backend freeze.

A mocked PDF failure and a mocked material-load ConnectTimeout are each followed by a successful request in the **same ASGI process, thread and event loop**, without restarting anything. Thus no persistent worker-poisoning mechanism was reproduced. No delay, timeout increase, blind retry, extra retry loop or real backend restart was introduced to obtain a pass.

## Minimal replacement confirmation

PracticeLeaveGuard is now a leaf rendered alongside the unchanged Exercise content, not a provider/wrapper around the route component. It receives an incomplete/completed UI flag and an optional explicit Speaking leave callback. It imports no generation, API, action-cache or material-loading helper, creates no AbortController and owns no generation promise, signal or request ref.

The dialog retains the exact requested wording and Stay / Leave Practice buttons. Stay resets only the attempted navigation, retaining answers, player, recording and transcript. Leave for Reading/Listening/Writing only proceeds with router navigation; their callback is undefined. Speaking invokes exactly one authenticated abandonment callback after confirmation, and proceeds only after acknowledgement. A safe error keeps the current exercise mounted. The in-flight ref/button disable prevents duplicate leave calls. The existing current-page evaluation retry remains usable after Stay.

An Exercise-scoped router blocker is retained for Back/POP and supported menu/navigation, rather than installing a new app-wide interception. Its generation passivity is demonstrated by source boundaries and before/after native-fetch instrumentation. Mounting or displaying it initiates zero API work; it does not await or control generation. The generation effect dependency list is unchanged. A UI-only beforeunload listener uses no network operation. Successful evaluation disables warning synchronously before Result navigation. No browser history manipulation or new global router configuration was added.

## Speaking preservation

No Speaking backend file was changed. In particular, `speaking_source.py`, `speaking_generation.py` and `speaking_viability.py` retain their exact recovery-start hashes. The locally bounded source/task compatibility, source variety, smarter second attempt, two-generation/two-verifier cap, visible-context/anchor completeness and strict semantic verifier remain intact.

No-Resume remains in force. Fresh Speaking preparation still belongs exclusively to its existing Speaking generation branch and mount-local factory. It does not run because confirmation mounted. Legacy retirement, ownership/CAS, explicit leave abandonment, STT receipts/media, evaluation, feedback/score contracts and temporary runtime identity were preserved. No pending/resume API was added to Reading/Listening.

## Performance and request-count evidence

The frontend sequence tests use the actual `generateForAction -> generateExercise -> authenticatedFetch -> mocked fetch` path, including native AbortSignals. Saved before/after sources run under StrictMode with distinct logical actions. No real network is used.

| Metric for one Reading/Listening logical practice | Before | Recovered |
| --- | --- | --- |
| Exercise generation HTTP requests | 1 | 1 |
| Speaking pending/start/cleanup HTTP requests | 0 | 0 |
| Generation effect executions under StrictMode | 2 | 2 |
| Speaking fresh-factory initializations under StrictMode | 2 | 0 |
| Initial observed effect executions, Reading fixture | 20 | 16 |
| Initial observed effect executions, Listening fixture | 18 | 14 |
| Listening TTS requests | 1 | 1 |
| Reading TTS requests | 0 | 0 |

For every two-practice pair, generation requests are exactly 2, lifecycle requests 0, generation effects 4, and signals distinct/non-aborted. This holds for Reading->Reading, Listening->Listening, Reading->Listening and Listening->Reading. Staying does not restart generation. Menu display does not generate. The same-worker backend tests assert one private-PDF extraction and one mocked generation-service invocation per successful action (two each for a successful pair). Provider SDK calls/latency inside the mocked generation service are not being benchmarked or redefined; focused suites retain the original bounded provider behavior. No browser-to-remote-Supabase integrated test was performed.

`practice-recovery-sequence-evidence.json` contains the measured counts. `practice-recovery-removal-run.txt` proves the unguarded stage first, and `practice-recovery-navigation-run.txt` proves the replacement navigation tests.

## Tests and exact preservation

| Check | Result |
| --- | --- |
| Unguarded removal-stage sequential frontend checks | 9 passed before replacement |
| Replacement navigation / sequence / StrictMode / no-Resume tests | 49 passed across 5 files |
| Before/after native-request sequential comparisons | All 4 pairs pass in both variants; 1 request per action |
| Focused Reading backend | 179 passed |
| Focused Listening backend | 156 passed |
| Focused Speaking including prior lifecycle/viability tests | 480 passed |
| Writing-named backend subset | 6 passed; shared cases also in full suite |
| New same-worker, preservation and transport probes | 9 passed |
| Full frontend | 447 passed across 36 files |
| Full backend | 1,081 passed |
| TypeScript | Passed |
| Python compile | Passed |
| Vite production build | Passed; existing large-chunk warning only |
| git diff --check | Passed; existing LF/CRLF conversion warnings only |
| Production preservation | 3 allowed frontend changes; 172 other files unchanged; 0 unexpected changes |
| Remote sequential acceptance | Not run; not authorized while real failure cause remains unresolved |

Focused counts are subsets and must not be added to full-suite totals. The before/after fixture checks are mock measurements, not live remote performance measurements.


New tests: `frontend/tests/practice-recovery-sequential.test.tsx`, its two before-source fixtures, and `backend/tests/test_practice_recovery.py`. The existing leave test replaces the removed global sign-out callback expectation with zero-API-work-at-confirmation-mount coverage. The historical S2 skill-JSX preservation check strips only the six pure `renderExercise(...)` return envelopes, then still requires the original Reading/Listening JSX to match exactly. No Reading/Listening generation, scoring or semantic assertion was weakened.

All backend modules, Reading/Listening source/semantic/audio/TTS logic, PDF extraction, material retrieval, Auth, scoring, Result, History, Progress and migrations remain byte-for-byte unchanged from recovery start. Supabase migrations 001-009 remain intact; no migration was added. Shared frontend request/deduplication helpers remain unchanged. No new sleep, delay, retry policy, timeout, worker restart or provider call exists in the production patch.

## Remaining blocker and real acceptance

The requested navigation isolation/minimization and offline sequential acceptance have been completed. **The real 502/ConnectTimeout regression is not proven fixed.** Its connection-failure cause and the reported restart dependence are not established by available traces. Passing mocks cannot certify those remote conditions.

Sequential paid real acceptance is **not authorized by this report**. Do not retry generation simply to obtain more evidence. The useful next evidence is an already-retained sanitized timeout stack identifying the failing dependency/function (no URL, credentials or bodies), or separately authorized safe transport diagnostics. Changing the frozen Supabase helpers, PDF layer or backend timeout handling would require a separate explicit scope decision; this task does not make those changes.

No real provider calls, live Supabase mutation, migration, commit, push or deployment was performed. All work remains uncommitted, with prior Speaking stabilization preserved.

PRACTICE LEAVE REGRESSION NOT RECOVERED — DO NOT REAL TEST
