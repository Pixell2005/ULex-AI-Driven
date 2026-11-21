# Temporary Speaking live-worker identity

## Baseline and evidence gap

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. All existing uncommitted Speaking stabilization is preserved. The earlier request `16acf627-c39e-41e0-90a6-95531713f1a8` emitted broad score diagnostics, while fresh offline imports emitted specific locations. Its trace lacked loaded-code identity. This task proves the worker's **current** implementation; it cannot reconstruct the implementation loaded during that historical request or identify the previously rejected score.

## Diagnostic design and security

Temporary `GET /api/dev/speaking-runtime-identity` is available only for `APP_ENV=development/test` **and** a loopback client address. Production, unknown environments and non-loopback clients receive 404. It is hidden from OpenAPI and returns `Cache-Control: no-store`. Identity calculation errors return a fixed 503 message, never exception details.

The existing AI developer diagnostic uses Admin authentication, which requires Supabase Auth/profile reads. This identity-only tool instead uses a stricter local transport boundary to avoid those reads. It does not consume forwarded headers itself; deployers must not configure untrusted proxies as trusted loopback clients. This is temporary local tooling, not an Admin or public debug API.

Only six fixed metadata fields are returned: version, fixed four-category list, three boolean identity flags and a 24-character hexadecimal signature. No paths, code, environment values, credentials, user identity, session, transcript, prompt, feedback, material or provider response is returned. No provider client, database helper, authentication dependency or session lookup is invoked. There is no startup log hook.

## Signature construction

`app.core.speaking_runtime_identity.runtime_identity` hashes stable representations of the **loaded** code objects for:

- `learning_review.parse_corrective_feedback` and `SpeakingScoreInvalid.__init__`;
- the parser and exception aliases actually bound in `speaking_feedback`;
- `speaking_feedback.parse` and `evaluate`;
- `evaluation_diagnostics.failure`.

The representation includes bytecode, recursively represented constants/nested code objects, names, argument metadata, flags and the exception table. Filenames, line metadata and source-file reads are excluded. Relevant diagnostic allowlists/mappings and binding-identity flags are included. SHA-256 is truncated to 24 hexadecimal characters. This is a code identity check, not a signature of provider data or a cryptographic attestation. Compare using the same project venv/Python version; bytecode may differ across Python versions.

The booleans are structural checks; the exact signature match is required alongside all flags and categories. A test changes the loaded parser code object and detects a different signature without changing any source file. Another prevents `inspect.getsource` usage. The offline subprocess helper and TestClient endpoint return identical metadata.

## Production files changed

1. `backend/app/main.py`: four-line temporary router registration hook only.
2. `backend/app/core/speaking_runtime_identity.py`: new loaded-code metadata builder.
3. `backend/app/routes/speaking_runtime_identity.py`: new environment/loopback-gated endpoint.

No score/parser/verifier/provider logic changed. No frontend change or migration. Existing production files other than `main.py` are checked against entry hashes.

Tests/evidence added: `backend/tests/test_speaking_runtime_identity.py`, `docs/speaking-worker-identity-expected.py`, task-specific suite helpers, logs and JSON evidence, and this report. Existing preservation allowlists in `test_speaking_score_contract.py`, `test_speaking_feedback_contract.py`, `test_speaking_feedback_verifier.py`, `test_speaking_pending.py` and `test_speaking_evaluation_422.py` acknowledge `main.py`; their functional assertions are unchanged. `speaking_visible_test_support.py` removes only the exact temporary hook for historical checks and verifies the restored bytes against the pre-hook hash, preserving the original line endings. A new test independently proves `main.py` differs from HEAD only by that hook.

## Temporary lifecycle

Remove the two new production modules and the four-line `main.py` hook before the final Speaking commit, unless an explicit project-wide development diagnostic policy is adopted. Remove their specific tests/helper and revert the preservation scope adjustments at the same time. Do not silently ship this endpoint.

## Tests and regressions

Tests cover development/test availability, production/unknown denial, remote denial despite a forwarded loopback header, IPv6 loopback, fixed safe fields/categories, no-store, OpenAPI absence, hidden errors, loaded-bytecode change detection, offline equality, zero outbound HTTP/provider access, and unchanged `main.py` apart from registration.

| Check | Final result |
| --- | --- |
| New identity tests | PASS: 8 |
| Focused Speaking | PASS: 415 |
| Full backend | PASS: 1,007 |
| Full frontend | PASS: 410 tests / 32 files |
| TypeScript | PASS |
| Python compile | PASS |
| Vite production build | PASS; existing >500 kB chunk warning |
| `git diff --check` | PASS |
| Production preservation | PASS: only main hook and two new identity modules |
| Live identity GET and final recheck | PASS: HTTP 200, exact metadata/signature match |

The eight new tests and existing score-runtime route (4), score contract (18), feedback contract, verifier boundary, evaluation 422 and pending-recovery tests are included in focused/full totals; totals are not additive. `speaking-worker-identity-preservation.json` records the production comparison. Suite outputs use the `speaking-worker-identity-` prefix. No migrations were added or changed, including no Migration 010.

Initial identity test failures came from a socket guard blocking Windows asyncio's internal socket pair; the guard was corrected to block outbound HTTP transport instead. Initial focused-suite failures were preservation checks for the intentional hook and line endings, corrected without changing functional expectations. These intermediate failures are not counted as passing runs.

## Clean manual restart

No backend process was killed or restarted by this task. The running development server made the new endpoint available; the successful request establishes identity in the worker that answered it. For a clean restart:

1. Ctrl+C the current backend and wait for worker/reloader exit.
2. Confirm port 8000 is no longer listening:

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

3. If occupied, identify the reported owner first. Do not blindly kill all Python processes.
4. Start explicitly:

```powershell
Set-Location -LiteralPath 'D:\daniel\Semester 7\Skripsi 2\ULex\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --app-dir "D:\daniel\Semester 7\Skripsi 2\ULex\backend" `
  --reload `
  --reload-dir "D:\daniel\Semester 7\Skripsi 2\ULex\backend\app" `
  --host 0.0.0.0 `
  --port 8000
```

5. Call only the identity endpoint from a separate local terminal:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8000/api/dev/speaking-runtime-identity'
```

6. Compare with the offline helper (from `backend`):

```powershell
.\.venv\Scripts\python.exe ..\docs\speaking-worker-identity-expected.py
```

Require exact signature/categories/version and all three flags true. Any unavailable endpoint, failed flag or mismatch means **STOP; no evaluation retry**.

## Expected identity and live evidence

Expected signature: **`656f96035d5ff4a597979f08`**. Version 1; all flags true; exact categories:

1. `FEEDBACK_OVERALL_SCORE_INVALID`
2. `FEEDBACK_CRITERION_SCORE_INVALID`
3. `FEEDBACK_BREAKDOWN_SCORE_INVALID`
4. `FEEDBACK_CRITERION_SCORE_MISMATCH`

The initial local GET and a final recheck returned **HTTP 200**, the exact expected signature, categories/version and all flags true. `speaking-worker-identity-live-evidence.json` records the final safe comparison; `speaking-worker-identity-expected.json` records the offline output. The initial sandbox socket-denied attempt could not reach the server; both successful requests accessed this endpoint only. No evaluation, generation, STT or provider call was made.

The live worker is now proven to run the current score-tagging implementation at the time of this identity request. That statement is prospective, not a claim that the historical worker was stale.

## Controlled retry

Final regressions and live identity passed: exactly **ONE** manual controlled Retry Evaluation on the existing recovered, transcribed Speaking session is authorized. No new recording or generation, no automated evaluation in this task. Check identity again immediately before retry if the server restarts or code changes; stop on mismatch. Success is not guaranteed: the retry's safe category may identify a genuine provider score-contract failure. Preserve the new request ID and safe diagnostic metadata; do not share private feedback or transcript.

SPEAKING LIVE WORKER IDENTITY VERIFIED — ONE CONTROLLED RETRY AUTHORIZED
