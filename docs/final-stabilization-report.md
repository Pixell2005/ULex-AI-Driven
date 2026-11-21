# ULex final stabilization

## Decision and baseline

**Ready for final commit review.** No implementation blocker remains in this cleanup. Nothing was staged, committed, pushed, deployed or migrated. No real OpenAI/TTS/STT request, live Supabase read/write, practice regeneration, reset, checkout of old production files, broad cleanup or dependency update was performed.

Branch: `backup/reading-phase16f-stable`.

HEAD: `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a` (`258e73b`), unchanged.

The existing working tree was treated as the technical baseline. Before production edits, `final-stabilization-baseline.json` recorded SHA-256 values for 177 files in `backend/app`, `frontend/src` and `supabase`. Initial Git status is preserved in `final-stabilization-git-status-before.txt`; the initial inventory identified 1,393 visible status entries, including 43 tracked changes and 1,350 untracked files (59 backend, 1,279 docs, 12 frontend). No non-example environment file was tracked.

The final inventory has **175 production files: 171 byte-identical to the baseline, four modified and two removed**. No production source file was added. `.gitignore` is the only additional repository configuration change. See `final-stabilization-preservation.json`, `final-stabilization-approved-hashes.json` and `final-stabilization-production.patch` for exact evidence. The much larger diff against HEAD includes earlier approved stabilization work and must not be mistaken for this cleanup's delta.

## Existing real acceptance — preserved, not rerun

| Skill | Operator-confirmed real acceptance entering this task |
| --- | --- |
| Reading | Generation, material grounding, evaluation and Result stable. |
| Writing | Generation, submission, AI evaluation, corrective feedback, criterion scores and Result successful. |
| Speaking | Fresh/repeat generation, visible context/task, recording, STT, server transcript authority, evaluator/verifier, persistence, saved review and Result successful. Latest accepted trace ended `SUCCESS`, semantic acceptance true, persistence reached/succeeded true, HTTP 200. |
| Listening | Generation, material grounding, TTS, complete ordered playable audio, question flow, evaluation, transcript review and Result successful. First real request after segment reuse succeeded. |

These are supplied real-acceptance results, not new live tests by this task. All four functional implementations were frozen. No new real test is needed or authorized by this report.

## Temporary surfaces and diagnostic disposition

| Classification | Surface/module | Disposition |
| --- | --- | --- |
| A — useful bounded observability | Generation, evaluation, transcription, Speaking lifecycle and outbound-transport diagnostics | Retained. Existing fixed enums/stages, attempt flags, counts, time/status buckets and bounded output remain. No prompts, scoring or provider budgets changed. |
| A — useful bounded observability | Listening semantic/TTS, verifier and semantic-review diagnostics | Retained. Safe structural/gate/timeout metadata remains used by services and tests. Listening cache hit/miss summaries are unchanged. |
| B — test-only support | Loaded-code Speaking runtime identity | Moved from `backend/app/core` into `backend/tests/speaking_runtime_identity_test_support.py`. Equivalent loaded-code signature/flag tests and the offline expected-identity script remain. |
| B — synthetic test-only capture | `deep_generation_diagnostics` private excerpt capture | Restricted from development/test opt-in to **test-only opt-in**. Normal development, production, staging and unset environments cannot start private capture, even with both flags enabled. Existing harmless hooks, redaction/bounds and synthetic temporary-directory tests remain; AI behavior is unchanged. |
| C — temporary exposed debug surface | `/api/dev/speaking-runtime-identity` | Removed from application wiring, and its route module removed. It is no longer registered in any environment. |
| D — obsolete runtime identity wiring | Production identity helper/module and registration import | Removed after confirming that only tests/offline tooling needed identity data. No functional frontend depended on the endpoint. |

The runtime-identity tests now assert HTTP 404 in development, test, production, unknown and remote/loopback cases, verify route/module absence, and exercise identity directly in test code. The expected-identity command imports the test-only helper. No externally reachable endpoint is retained merely to support those tests.

Restricting private capture is an additional small diagnostic-hygiene change required by the no-private-source-exposure policy. Existing captured files were not opened, printed, deleted or uploaded. The capture implementation remains imported for harmless diagnostic hooks and synthetic test coverage; it is not broadly removed/refactored. Normal diagnostics do not gain any private fields.

Four existing frontend `console.log` calls remain: each emits only the fixed text `ULex Exercise: request event`. Existing error-event logging also uses fixed text. They do not log transcripts, answers, receipts, identifiers, headers or provider bodies. Legitimate safe server logging was retained.

### Route/API review

`final-stabilization-route-audit.json` records the runtime route inventory without issuing a provider/application request. No `/api/dev/` route remains. Health and existing legitimate application/status/API-documentation routes were preserved.

The existing `/api/ai/test` smoke-test route remains protected by both development-environment and Active Admin dependencies; it is unavailable outside development. The frontend `/dev/ai-test` route remains conditional on `import.meta.env.DEV` and Admin authorization and is absent from the production route set. Neither was invoked. Existing Vite/Figma development-only tooling was not redesigned or deployed.

## Environment, runtime and repository hygiene

- Tracked-file metadata confirms **zero tracked non-example `.env`/environment files** and **zero staged paths**. No secret contents were printed.
- The existing ignore rules already cover `.env`/`.env.*` except safe examples, test-account credentials, `backend/.diagnostics/`, logs, Python caches/bytecode/venvs, Node dependencies, frontend build output, local rotation journals and live-audit target identifiers.
- The only `.gitignore` additions cover generated `docs/*-run.txt`, interrupted-run files, suite-generated JSON, `.pytest_cache/` and `frontend/.vite/`. Files remain on disk; no `git clean` or mass deletion was used. The two deliberately removed production modules are the specifically authorized temporary identity surface.
- Durable reports, source/hash baselines, approved manifests and preservation snapshots are retained. Snapshot files needed by tests are not ignored by the new run-log rules.
- Local audio blobs, provider dumps and private captures are not proposed for staging. Historical operator tools/evidence require deliberate per-file review; this report does not authorize bulk staging.

Static scanning of production source and available safe environment examples found **zero secret-literal candidates**. Rules covered OpenAI/Supabase secret-key forms, private-key literals, hard-coded Bearer strings and service-role JWTs. Matches are recorded by file/line/category only in `final-stabilization-static-scan.json`; no matched value is printed. Service-role/OpenAI-key references were reviewed as server-side configuration access, authorization/security code, redaction patterns or SQL grants/revocations, not embedded credentials. No production `print`, `debugger`, temporary TODO/FIXME or runtime-identity implementation remains. This is a current-tree hygiene scan, not a scan of every historical Git object or private ignored file.

## Listening duration display

The existing local `fmt` helper in `frontend/src/pages/student/Exercise.tsx` computed the remainder from the fractional duration. That caused output such as `01:16.311999999999998`.

The helper now checks finiteness, clamps negative values to zero and floors to whole seconds **only for display**. Both minutes and seconds use zero padding:

| Input | Display |
| --- | --- |
| 0 | `00:00` |
| 5 | `00:05` |
| 65 | `01:05` |
| 76.312 | `01:16` |
| 3599.9 | `59:59` |
| NaN / positive or negative Infinity / negative values | `00:00` |

The existing before-metadata placeholder remains. Actual duration state, playback position, media events, progress/seek calculations, requests, TTS and evaluation are untouched. Existing integer recording-duration displays use the same helper without changing their normal output.

## Review / Explore inner-container polish

`frontend/src/components/LearningReview.tsx` is shared by Reading/Listening objective Result reviews. It was changed once, without duplicating a Listening implementation.

Only two existing class attributes changed:

1. The native question `<details>` gets top spacing, a subtle gray top divider and top padding.
2. Its existing expanded-content `<div>` gets a light existing-brand background, subtle brand border, rounded corners, inner padding, minimum-width protection and word wrapping.

The original outer Question card remains. The native `<summary>` control, marker, labels and structure remain; no new accordion, wrapper component, state, effect, handler, API call or navigation was introduced. Review focus, explanation, evidence and practice-tip content are unchanged. The existing `.result-review` overflow-wrap/min-width rules combine with the inner box's `min-w-0`/`break-words` classes; no fixed desktop width was introduced.

Importantly, the actual pre-existing default is retained: **incorrect answers' “Review this answer” starts open; correct answers' “Explore this answer” starts collapsed**. Both toggle open/closed with the same native control. This task did not reinterpret the requested preservation as a requirement to collapse incorrect answers.

### Proof of presentation-only changes

The new frontend tests remove only the two authorized class additions and compare the entire component with its pre-task source snapshot. That comparison proves all JSX expressions, state, conditional correctness, text, data, transcript review and event behavior are otherwise unchanged. Reading and Listening component tests verify defaults, expand/collapse twice, identical content/data, inner-box ownership inside each original card and zero fetches.

A parallel whole-file comparison substitutes only the old `fmt` helper into the current Exercise file and requires exact equality with the pre-task snapshot. This proves its confirmation/navigation, recording, generation, API, playback, seek and evaluation code did not change.

No edits were made to `PracticeLeaveGuard`, AppShell, route definitions, beforeunload/blocker logic, Back, Start New/Try Another Practice, no-Resume or abandon behavior. Independent production hashes verify those files remain byte-identical; lifecycle tests also pass.

## Exact production/configuration changes in this cleanup

| File | Exact purpose |
| --- | --- |
| `backend/app/main.py` | Remove only the temporary identity router import/registration/comment. Other application wiring is unchanged. |
| `backend/app/routes/speaking_runtime_identity.py` | Remove temporary HTTP route module. |
| `backend/app/core/speaking_runtime_identity.py` | Remove runtime helper after moving equivalent code to test-only support. |
| `backend/app/core/deep_generation_diagnostics.py` | Tighten private-capture activation to test only and update its documentation. No candidate/semantic logic changes. |
| `frontend/src/pages/student/Exercise.tsx` | Fix only the existing duration display formatter. |
| `frontend/src/components/LearningReview.tsx` | Add only the two approved presentation class attributes. |
| `.gitignore` | Ignore generated run output/cache directories; preserve files and required snapshots. |

New tests/support are `backend/tests/test_final_stabilization.py`, `final_stabilization_test_support.py`, `speaking_runtime_identity_test_support.py` and `frontend/tests/final-stabilization.test.tsx`. Existing identity tests/imports, deep-capture environment expectations and historical preservation inventories were adapted to the exact approved cleanup. `docs/speaking-worker-identity-expected.py` now imports test-only support.

Historical preservation manifests were not overwritten. Test adapters restore only the approved source deltas/removed modules for earlier snapshot comparisons; they do not exempt unrelated production edits. The new raw inventory test independently requires the exact six-path production delta, and the new frontend whole-file tests constrain both UI edits. Functional skill assertions were not weakened.

## Final offline regression

All final executed suites pass with **zero failures and zero skips**:

| Backend suite | Passed |
| --- | ---: |
| New raw cleanup/preservation checks | 4 |
| Removed-route/test-only identity checks | 8 |
| Private synthetic diagnostic coverage | 16 |
| Reading focused | 179 |
| Writing focused | 91 |
| Speaking focused, including practice leave | 591 |
| Listening focused, including segment reuse/TTS | 228 |
| Practice lifecycle/leave/recovery | 36 |
| Auth/security selection | 108 |
| **Full backend** | **1,371** |

Focused sets overlap; they must not be summed into the full backend total. Backend transport is blocked by the task runner; provider/DB boundaries are mocked or use explicit local MockTransport/fixtures. No real AI/audio or live SQL acceptance was repeated.

| Frontend/tooling check | Result |
| --- | --- |
| Focused formatter/Review/Explore tests | 13 passed |
| Existing full Vitest suite, including new tests | **468 passed across 38 files** |
| TypeScript: installed `tsc --noEmit` | PASS |
| Production Vite build: existing `npm run build` | PASS |
| Python `compileall` for app/tests | PASS |
| `git diff --check` | PASS |
| Lint | SKIPPED: no lint script/configured lint command; formatting was not run as a substitute. |

Full frontend command used the existing Vitest configuration with two thread workers. The test/build preload blocks actual outbound HTTP/fetch; no package download or test-framework installation occurred. Frontend coverage includes route protection, Student practice/Result, all four skills, Listening audio, Teacher/Admin pages and account workflows. TypeScript/build compile the production route and page graph.

The initial backend run reported stale historical expectations for the deliberately removed debug modules; after adapting test-only inventory/identity checks, the full rerun passed. The initial Windows preload path also required slash correction before the full frontend run. Neither required changes to accepted skill behavior. Initial backend output is retained as ignored local evidence, rather than counted as a pass.

## Preservation by functional area

- **Reading:** generation, source/grounding, suitability, semantic verifier, variety, evaluation, scores, persistence, History and Progress are byte-identical. Only shared objective-review presentation changes. Private capture activation is restricted without altering generated/evaluated data.
- **Writing:** generation, evaluator, strict parser, quote/correction relation/morphology rules, four criteria, scores, saved Result and persistence are byte-identical. No Writing presentation change was added.
- **Speaking:** source/viability/task/context, repeat retry planner, recorder/media/STT, transcript authority, evaluator/score/faithfulness/no-invented-error contracts, verifier, persistence/saved Result, History/Progress and lifecycle are byte-identical. Only temporary runtime identity was removed from the application and retained for tests.
- **Listening:** generation, material grounding, source/script, voices/model, 60-second provider and 180-second outer limits, two-worker concurrency, one-retry budget, segment cache/key/128-entry/32-MiB/900-second bounds, media validation, order/pauses, question/evaluation/transcript-review logic, persistence/History/Progress are byte-identical. Only duration text and shared review presentation changed.
- **Database/Supabase:** every Supabase file, Edge source, policy and migration is byte-identical. SQL migrations remain exactly 001–009; no 010 was created, no schema/RLS/Storage policy was changed, and no SQL was applied.

## Git status and proposed stage classification

All work remains uncommitted. The final status snapshot and file-by-file classification are `final-stabilization-git-status-after.txt` and `final-stabilization-stage-classification.json`. Final visible status count: **749**; classification counts: **A=31, B=88, D=390, C=240**. Nothing is staged. The decrease from the initial count reflects generated-run ignore rules and targeted debug removal, not mass deletion of approved work.

| Group | Proposed handling |
| --- | --- |
| A — production source/configuration | Review and eventually stage the approved production implementation, its shared frontend dependencies and `.gitignore` explicitly by path. This includes earlier approved stabilization work, not just today's small delta. |
| B — tests | Review and eventually stage the regression tests, synthetic fixtures and test-support adapters, including the moved identity helper. No live account/target secrets belong in this group. |
| C — durable docs/evidence | Retain and review implementation/audit reports, task baselines/hashes, approved manifests, original source snapshots required by preservation tests, expected identity data, allowlists and final reproducible checks. Required snapshots are test inputs, not disposable logs. |
| D — local/runtime/generated/operator artifacts | Do not bulk-stage run logs, suite-generated JSON, diagnostics, private dumps, blobs, build/dependency/cache output or historical live-operator tools. Existing files remain; useful sanitized historical evidence can be deliberately promoted after review. |
| E — secrets/environment | Never stage local `.env` variants, test credentials, tokens, headers, recovery links, private object locators or captures. Safe intentional example files require placeholder review. No current tracked/staged environment-file issue was found. |

The classification manifest is a review aid, not an automatic staging command or a complete privacy certification for every historical document. In particular, do not stage all of `docs/` or run `git add .`.

## Non-blocking limitations and recommended next step

- No fresh provider calls, live role acceptance, live mutation or real browser playback were performed. The supplied four-skill real acceptance was preserved; synthetic/component/offline regression provides this task's new evidence.
- UI behavior is covered by native-control component tests and exact source comparisons. No new pixel/screenshot or physical-device acceptance is claimed; responsive classes preserve the existing layout and wrapping approach.
- The production build retains pre-existing warnings about a large main bundle and Vite's future native config loader (`__dirname`/JSON import attributes). Build succeeds; dependency/config/chunk refactoring was outside scope.
- Listening's process-local cache limitations remain: reload/restart/other worker/expiry/eviction can require synthesis again; simultaneous identical misses can duplicate bounded work. No cache/retry behavior was changed during cleanup.
- Historical reports and source snapshots are numerous because preservation tests depend on them. They were retained. The full proposed commit still needs deliberate path-by-path review to separate approved source/tests/durable evidence from local operator/runtime artifacts.
- This pass did not audit all Git history or inspect private ignored files. No hard-coded production credential, tracked environment file, unwanted identity endpoint, functional regression or migration change was found.

**Exact next step:** review `final-stabilization-production.patch` against this task's baseline, then review the full accumulated working-tree diff and `final-stabilization-stage-classification.json`. Select explicit approved production/test/durable-document paths, inspect the proposed staged diff for unintended/private data, and authorize the final commit separately. No staging or commit was performed here. No further feature phase, real AI/TTS/STT retest, migration or deployment is part of this task.

ULex FINAL STABILIZATION COMPLETE — READY FOR FINAL COMMIT REVIEW
