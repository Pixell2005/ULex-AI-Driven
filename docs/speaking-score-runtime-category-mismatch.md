# Speaking score runtime category mismatch

## 1. Baseline and scope

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. Existing tracked and untracked stabilization changes were preserved. This task adds offline tests and evidence only. No real provider request, evaluation, generation, STT, live database mutation, migration, reset, commit, push or deployment was performed.

## 2. Real observation

The retained metadata record for request `16acf627-c39e-41e0-90a6-95531713f1a8` confirms both attempts ended at `FEEDBACK_PARSE`, category `FEEDBACK_SCORE_INVALID`, `feedback_parsed=false`, `verifier_started=false`. Final HTTP status 422; persistence was not reached. No score value or private provider feedback is available in this safe trace. Therefore the actual invalid score location and representation cannot be inferred.

## 3. Source-tree proof and existing diff

Current production files:

- `backend/app/services/learning_review.py`: `SpeakingScoreInvalid`, and `parse_corrective_feedback` tags overall, criterion and breakdown failures when `speaking=True, semantic_speaking=True`. Existing diff against HEAD: 11 additions, 3 deletions.
- `backend/app/services/speaking_feedback.py`: `parse` explicitly supplies both flags; `evaluate` preserves the exception through `diag.failure` before the route converts the exhausted validation failure into HTTP 422. Existing diff: 80 additions, 12 deletions, including earlier stabilization work.
- `backend/app/core/evaluation_diagnostics.py`: existing untracked module; `failure` overrides the generic message mapping with the allowlisted exception category. The mismatch message has its own fixed mapping.

These diffs predate this task. No production correction was made. `speaking-score-runtime-baseline.json` records entry hashes; the end comparison in `speaking-score-runtime-preservation.json` confirms zero changed production files across `backend/app`, `frontend/src` and `supabase`.

## 4. Fresh imported-code proof

Using `backend/.venv/Scripts/python.exe`, fresh imports resolve `learning_review`, `speaking_feedback`, `evaluation_diagnostics` and `routes.evaluate` to this checkout's `backend/app` files. Function code filenames match. The imported parser alias and exception class are identical to the definitions in `learning_review`. All four categories are allowlisted; the semantic flag and typed override are present. Evidence: `speaking-score-runtime-import-evidence.json`.

This proves a newly imported local process, **not** the in-memory code of the running Uvicorn worker. No endpoint revealing loaded code identity exists in the current diagnostic trace.

## 5. Every broad-category and generic-score path

Production search for `FEEDBACK_SCORE_INVALID`, `Invalid evaluation score.` and `SpeakingScoreInvalid` found:

1. `evaluation_diagnostics.PARSE_REASONS`: generic literal mapping to the broad category. `failure` replaces it for allowlisted typed score exceptions at `FEEDBACK_PARSE`.
2. `SpeakingScoreInvalid.__init__`: retains the safe generic exception message while carrying a fixed location category.
3. `parse_corrective_feedback.score`: the generic `ValueError` branch is reached only when either `speaking` or `semantic_speaking` is false. The three numeric calls in the semantic Speaking branch always raise the typed exception.
4. `speaking_feedback`: imports the class and uses it to choose bounded repair instructions. It does not discard the diagnostic category.

`openai_service._evaluate_productive` still calls the generic parser for Writing. Its generic Speaking mode is a legacy callable path; the current `evaluate_speaking` wrapper delegates to `speaking_feedback.evaluate`, not `_evaluate_productive`. The actual Speaking route calls that wrapper. No current production semantic Speaking branch legitimately emits the broad numeric category through this chain. Other malformed rubric fields have separate categories.

## 6. Propagation

`parse_corrective_feedback` -> typed exception -> `speaking_feedback.parse` -> `speaking_feedback.evaluate` catches `ValueError` -> `evaluation_diagnostics.failure` recognizes `.category` -> attempt/top-level fixed category -> bounded second attempt -> exhausted validation `ValueError` -> route HTTP 422 -> `traced` emits the accumulated category. No category loss was reproduced. Diagnostics matching does not depend on exception-class identity; it uses a fixed string allowlist.

## 7. Four actual-route offline reproductions

Invented fixtures and mocked SDK responses only. Each malformed response was returned twice through the actual evaluation wrapper and route, including source/receipt validation and diagnostic emission.

| Case | Diagnostic category on both attempts and final trace | HTTP | Verifier / persistence |
| --- | --- | --- | --- |
| Float advisory overall | `FEEDBACK_OVERALL_SCORE_INVALID` | 422 | Neither reached |
| String criterion score | `FEEDBACK_CRITERION_SCORE_INVALID` | 422 | Neither reached |
| Null breakdown value | `FEEDBACK_BREAKDOWN_SCORE_INVALID` | 422 | Neither reached |
| Valid integers disagree | `FEEDBACK_CRITERION_SCORE_MISMATCH` | 422 | Neither reached |

All four tests passed. They assert two mocked calls, parse-stage failure, no verifier start and no persistence. `backend/tests/test_speaking_score_runtime.py` and `speaking-score-runtime-route-run.txt` contain the evidence.

## 8. Read-only process audit

Initial process snapshot on 2026-10-15:

- PID 7876: project venv launcher, parent 13092, created 07:53:32 +07; `-m uvicorn app.main:app --reload`, port 8000.
- PID 15964: launcher child/reloader, created 07:53:32 +07, Python 3.13 base interpreter. The venv uses that base interpreter; this alone is not proof of an incorrect interpreter.
- PID 25596: spawned worker, parent 15964, created 07:53:33 +07.
- One listener: `0.0.0.0:8000`, owner PID 15964. A reloader owning the listening socket is normal.

Only filtered executable paths, IDs, creation times and recognized flags were printed. No full command lines or credentials were exposed. No process was stopped or restarted. A later filtered snapshot found the two launcher/reloader processes, no initial worker PID, and no explicit `--app-dir` or `--reload-dir`; worker continuity is therefore not established. Process evidence cannot establish its working directory, imported module identity or code at the time of the real request.

The three changed score files were last written around 2026-10-14 15:36:49–50 UTC, **before** the initial worker creation. The retained log file's last-write time was 2026-10-15 00:55:43 UTC; it is a file timestamp, not a recorded request timestamp. Thus an old worker predating the fix is not proven. No independent competing Uvicorn tree was found in the initial snapshot. `speaking-score-runtime-process-flags.json` records the later launch flags.

## 9. Root-cause conclusion

**Unresolved runtime identity mismatch.** The current source and fresh imports produce specific categories through all four full-route cases. The real saved trace produces the broad category. No untagged semantic branch, category-collapse defect or wrong parser mode was reproduced in current code. Stale or alternate loaded code remains a hypothesis, not a confirmed root cause. The trace has no loaded-code fingerprint, and a fresh offline import cannot inspect a live worker's memory. The task's requirement to prove the actual cause offline is not satisfied.

## 10–11. Fix and files changed

No production fix, score coercion, rubric change or diagnostic relaxation. New files are the runtime test above and `docs/speaking-score-runtime-*` evidence/helpers/logs, plus this report. Existing stabilization, STT authority, pending recovery, context, History/Progress, verifier diagnostics and score semantics remain intact.

## 12–13. Checks

| Check | Result |
| --- | --- |
| New full-route score-location diagnostics | PASS: 4 tests |
| Focused Speaking, including score contract, feedback contract, verifier boundary, evaluation 422 and pending recovery | PASS: 407 tests |
| Full backend | PASS: 999 tests |
| Full frontend | PASS: 410 tests / 32 files |
| TypeScript `tsc --noEmit` | PASS |
| Python `compileall -q app tests` | PASS |
| Vite production build | PASS; existing >500 kB chunk warning |
| `git diff --check` | PASS; Git line-ending notices only |
| Production/migration entry-hash comparison | PASS: no changes |

The focused and full backend totals include the four new route tests; they are not additive. The 18 existing score-contract tests are included in both totals. Sandbox backend test invocations stalled before output and were interrupted; equivalent offline tests passed outside the sandbox. Initial frontend runs, including a thread-pool attempt, stalled at worker startup and were interrupted. The final outside-sandbox run with standard Node worker settings completed successfully in 95.53 seconds. Interrupted invocations are not counted as passes. No production or test configuration was changed to obtain these results.

## 14. Migration

No migration is needed or applied. Existing migrations and live data remain unchanged.

## 15. Manual clean restart procedure

This is a diagnostic next step, not proof that restart fixes the observed failure. Do not press Retry.

1. In the terminal that launched this project's backend, press Ctrl+C and wait for both worker and reloader to exit. Check port 8000 is no longer listening. If it remains occupied, identify the owner before stopping anything; do not indiscriminately kill Python processes.
2. Start from the explicit backend directory:

```powershell
Set-Location -LiteralPath 'D:\daniel\Semester 7\Skripsi 2\ULex\backend'
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir 'D:\daniel\Semester 7\Skripsi 2\ULex\backend' --reload --reload-dir 'D:\daniel\Semester 7\Skripsi 2\ULex\backend\app' --host 0.0.0.0 --port 8000
```

3. Confirm clean startup in that terminal. The original broad trace does not prove loaded-code identity. Resolve that evidence gap with a separately authorized safe in-process code identity diagnostic or mocked live-worker probe before any paid retry. Do not expose session text, feedback, tokens or secrets in such a probe.

## 16. Retry authorization

**No additional real retry is authorized by this report.** The earlier controlled retry has already been consumed. Current offline propagation passes, but the cause of the real mismatch remains unproven; a further paid request would not resolve that evidence gap safely.

SPEAKING SCORE RUNTIME MISMATCH BLOCKED — live worker code identity at the failed request is unproven
