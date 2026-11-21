# Speaking feedback score contract

## 1. Working baseline

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. All existing uncommitted Speaking work was retained. Entry production hashes: `speaking-score-baseline.json`; the entry learning-review implementation is recorded in `speaking-score-parser-entry.py` for offline preservation comparison.

No generation, source/context selection, task/verifier logic, pending recovery, media/STT, ownership/CAS, History, Progress, Reading/Listening/Writing flow, frontend or migration changes were made. The shared review parser changes are narrowly scoped to fixed error-location tagging for the current semantic Speaking path; non-Speaking and legacy non-semantic parser behavior is independently compared against entry code.

## 2. Latest real diagnostic and recoverability

Supplied request `2db5e10a-1dbb-4e2d-9ea8-b1a594fb9f37` returned HTTP 422 with FEEDBACK_SCORE_INVALID in BOTH FEEDBACK_PARSE attempts. Evaluator started/returned twice; feedback_parsed and all verifier flags remained false. Ownership, transcript, receipt, CEFR B1 and SELF_CONTAINED null-context input had passed. No persistence occurred.

A read-only whitelist inspection found one matching local metadata record: 422, two broad-score-failure attempts, verifier not started and no score-location field. No real provider response or learner content was inspected or printed.

**Confirmed invariant:** at least one required score failed strict Python-int / 0–100 validation in each attempt. **Not recoverable:** the original overall/criterion/breakdown location, exact offending criterion, type or value. The old validator reused one fixed message for three locations. Nothing in retained safe metadata identifies those details. This is not a renewed verifier investigation; the latest request never invoked it.

The fix covers all three score locations without coercion and adds location-only categories for any future failure. It is not a claim that the real provider output has been inspected or that real evaluation now succeeds.

## 3. Every score validation branch

All branches are in `learning_review.parse_corrective_feedback` / nested `score`, called from `speaking_feedback.parse` before semantic verification.

| Location / invariant | Accepted representation | New/current fixed category | Relationship check |
|---|---|---|---|
| `data.get('score')`: top-level advisory score, checked first | Required exact Python int, 0–100 inclusive | FEEDBACK_OVERALL_SCORE_INVALID | No equality with deterministic mean is required |
| `item.get('score')`: each criteria_reviews row | Required exact Python int, 0–100 inclusive | FEEDBACK_CRITERION_SCORE_INVALID | Compared to the matching breakdown value after both validate |
| `score_breakdown[name]`: each matching criterion value | Required exact Python int, 0–100 inclusive | FEEDBACK_BREAKDOWN_SCORE_INVALID | Must equal that row's integer |
| Both valid integers but unequal | Each is already valid; equality fails | Existing FEEDBACK_CRITERION_SCORE_MISMATCH | Exact equality, no tolerance |

`type(value) is int` excludes bool, float (including 75.0), numeric strings, percentages, labels, lists/objects and null. Negative and >100 integers fail. Missing overall/row scores become None and fail their required score checks. A missing breakdown key or malformed breakdown map fails the preceding exact four-key rubric check (FEEDBACK_RUBRIC_INVALID), not an individual score check. A malformed/duplicate criterion fails the preceding criterion check. These separate structural errors were not reclassified as score errors.

The row score is checked before its corresponding breakdown value. If both are bad, the first encountered invalid score produces its location category; the validator does not inspect/log every invalid value. All these failures precede the independent verifier and score persistence.

## 4. Advisory and deterministic overall authority

The existing top-level provider score is **required, range/type-validated, informational and redundant for the final Speaking total**. It is NOT compared to the server mean. After structural parsing, the evaluator replaces it with:

```python
(sum(data['score_breakdown'].values()) + 2) // 4
```

The verifier therefore checks the server-computed total; the existing wrapper recomputes that same total before returning. Four equally weighted Content/Grammar/Vocabulary/Organization scores remain authoritative. The provider's valid advisory total cannot override them. A valid advisory mismatch remains accepted structurally, as before; semantic quality still must pass independently.

Although the advisory field is an additional failure surface, removing/ignoring its validation would change the established accepted response contract. It was retained. No rounding of a provider float, numeric-string parsing, null default, clipping, score weighting or semantic change was introduced. Existing Writing total behavior was not changed.

## 5. Producer contract before and after

Before: top-level score said “integer 0–100; advisory only”; breakdown values said integer; row score only said “matches breakdown.” After a score failure, attempt two received the generic reassessment message rather than a numeric representation instruction. The trace establishes noncompliant score data but does not establish whether the provider used a float, string, null, invalid range or another representation.

Now the system prompt and descriptive field definitions explicitly require:

- EVERY required score at all three locations is a JSON integer 0–100 inclusive.
- No decimals/floats such as 75.0, numeric strings, percentages, bools, null or textual labels.
- Each row copies its matching score_breakdown integer exactly: two locations for one assessment, not separate estimates.
- The advisory overall remains required and integer; never emit a fractional average in that field. It cannot override the server total.

No new feedback fields or duplicated score forms were added. The transcript is sent unchanged. No acoustic criteria were introduced.

## 6. Structured-output audit and decision

The evaluator still uses JSON-object mode with the existing descriptive contract. A fresh local check confirmed OpenAI SDK 1.57.4 and configured gpt-4o-mini (`speaking-score-sdk-evidence.json`). The preceding verifier audit established response_format support, installed JSON-object/JSON-schema parameter types and an offline MockTransport serialization test, which also runs in this full regression. None proves that an entire new evaluator schema is accepted remotely or guarantees its live response representation.

Representability audit:

| Current requirement | Basic strict-schema representation / residual rule |
|---|---|
| Overall, four breakdown and row scores | Integer/range declarations can describe the numeric domain; the existing decoder must still yield exact Python ints, with no float coercion |
| Feedback text, strengths/improvements, model answer | String/array fields and required properties can describe shape; existing bounds/content checks still apply |
| Four criterion names and unique coverage | Enum can describe each name; arbitrary-order unique coverage requires more than a simple item enum |
| Nullable issue/evidence/correction/example | Nullable field types describe shape; null issue must additionally imply null correction and null criterion example |
| Row score matches breakdown | Cross-field equality is a relational check, not guaranteed by independent integer declarations |
| Exact learner fragments, real corrections, English/CEFR/no acoustics | Require the existing parser/semantic checks, not just response shape |

The full existing contract therefore cannot simply be replaced by a flat numeric schema. Conditional/relational enforcement and exact decoded representations have not been proven safe through the installed SDK/model's remote strict-output subset in this task. No paid capability test is allowed. The smallest compatible solution retains JSON-object mode, strengthens the producer contract and fixed bounded repair, and leaves all authoritative validation in place. No unsupported conditional-schema assumption, new model or global provider-helper change was made.

## 7. Fixed second-attempt repair

For a typed Speaking score error, attempt two gets the fixed **SCORES_MUST_BE_INTEGER_0_100** instruction. It requires every score to use the strict representation and matching duplicate row/breakdown values.

For the already-distinct valid-integer mismatch, attempt two gets **CRITERION_SCORES_MUST_MATCH_BREAKDOWN**, explicitly copying the matching criterion's integer rather than assessing the same field twice. Other failures retain their current handling, including CORRECTION_REQUIRES_ISSUE.

The hint includes no rejected value, criterion text/name from the response, exception message, rejected provider body, private diagnostic state or extra transcript snippet. It is generated from a fixed code condition, not from diagnostic output. Disabled diagnostics and sink failure cannot disable it. The original authorized task/transcript/CEFR/source/rubric payload is unchanged. There are still at most two evaluator attempts, no extra repair model, SDK retries zero and no third attempt.

## 8. Parser integrity and diagnostics

`SpeakingScoreInvalid(ValueError)` carries ONLY one fixed score-location category and the same generic `Invalid evaluation score.` message. It is raised only for `speaking and semantic_speaking` when the unchanged type/range guard fails. Other paths retain their previous ValueError type/message. Its fields do not retain the rejected score or learner content.

Evaluation diagnostics accept the three new fixed location categories and retain the existing mismatch category. Top-level and per-attempt records remain bounded and record no score value, data type, criterion text, transcript, feedback, provider body, prompt/context, credentials or exception text. Unknown attributes/categories are not copied into logs. The broad score category remains a safe compatibility fallback for older/generic failures.

The existing null-issue → null correction AND null improved_example rule, exact fragment requirement, acoustic exclusions and all feedback limits remain enforced. All six verifier categories/flags and independent semantic policy are byte-for-byte unchanged from this task's entry state, as are the pending recovery and STT/media implementations.

## 9. Persistence/idempotency

Only structurally valid feedback reaches the verifier. Only its semantic acceptance reaches the unchanged same-session owner/receipt/null-score CAS save. Invalid scores and exhausted semantic rejection persist nothing. No new session or history row is inserted. Completed duplicate evaluation recovers without another score write. Learner grammar remains in the original server transcript; improved_version is not substituted for it.

## 10. Exact task scope

Production modified:

1. `backend/app/services/learning_review.py`: score-location tags via a Speaking-only ValueError subclass; identical strict guard/equality and non-Speaking behavior.
2. `backend/app/services/speaking_feedback.py`: explicit score contract and fixed numeric/matching second-attempt hints; previous feedback correction repair and verifier error handling retained.
3. `backend/app/core/evaluation_diagnostics.py`: allow-listed location categories; no values/content recorded.

Tests added: `backend/tests/test_speaking_score_contract.py` (18 tests).

Historical test support changes: explicit learning_review allowance in speaking_visible_test_support.py and the preservation sets of test_speaking_feedback_contract.py, test_speaking_feedback_verifier.py, test_speaking_pending.py and test_speaking_evaluation_422.py. The two synthetic empty-response expectations now correctly assert OVERALL_SCORE_INVALID because their known fixture omits the top-level score; this does not infer the real request's location. New current-scope entry hashes and differential parser tests independently protect all other code/behavior.

New evidence artifacts use speaking-score-: baseline, entry parser snapshot, runners/redirect, targeted/focused/full suite logs, compile/TypeScript/frontend/build evidence and suite audit output. All prior work and artifacts were preserved; changes remain uncommitted.

## 11. Synthetic tests and full regression

New coverage includes 0/75/100; floats including mathematically integral values; numeric/percentage/label strings; bools; null/missing values; negative/>100; each of the three score locations; valid-integer mismatch; advisory mismatch; fixed numeric versus matching repair; malformed/malformed 422 without verifier/save; repaired feedback + semantic accept saves once; repaired feedback + semantic reject does not save; deterministic half-up mean; disabled/broken diagnostics; privacy; unchanged transcript; correction-without-issue/acoustic rejection; JSON-object contract; and AST/differential non-Speaking review preservation.

| Check | Final result | Evidence |
|---|---|---|
| New score-contract tests | 18 passed, 0 failed | speaking-score-targeted-run.txt |
| Complete focused Speaking | 403 passed, 0 failed | speaking-score-focused-run.txt |
| Full backend | 995 passed, 0 failed | speaking-score-backend-run.txt |
| Full frontend | 410 passed across 32 files | speaking-score-frontend-run.txt |
| TypeScript | PASS, exit 0 | speaking-score-typescript-run.txt |
| Python compile | PASS, exit 0 | speaking-score-compile-run.txt |
| Production build | PASS, exit 0 | speaking-score-build-run.txt |
| Git diff whitespace check | PASS | Final git diff --check |

The suites include correction-without-issue, all verifier boundaries/flags, evaluation-422, pending recovery, S1/S2/S3/S4, material-wide variety, visible context and task/verifier diagnostics. Full backend tests retain the preceding runner's seven test-only Listening defaults; no `.env` or production configuration is edited. Checks were serialized to avoid the prior machine memory exhaustion. The build passed using process-local RAYON_NUM_THREADS=1 and a 512 MiB JS heap; frontend source/config remained unchanged. The existing >500 KiB chunk warning is non-blocking. No real provider acceptance is included in these totals.

## 12. Migration, limitations and controlled retry

No migration is needed or created. Migrations 001–009 are unchanged. No real evaluation/verifier/generation/STT, live Supabase reads/mutations, commit, push or deployment was performed. Only privacy-safe local metadata was inspected.

Limitations: original score field/type remains unrecoverable; prompt/repair compliance is probabilistic; repeated invalid output still fails closed; no real provider acceptance after this change is claimed. The earlier verifier 502 may still recur after valid score parsing and is now independently diagnosable. Frontend source/config remains unchanged; a memory-blocked build must be reported rather than worked around with application edits.

After the final offline score-contract regression, **exactly ONE controlled manually initiated Retry Evaluation on the SAME already-transcribed owned pending session is authorized** to test this contract and, if needed, capture the new fixed score location. This authorization is for a bounded real acceptance/diagnostic check; it does not assert that the original field or a successful real result has been proven. Codex has not executed it.

Manual procedure:

1. Use the owning test Student and SAME material/Speaking session. Load the updated backend in development with evaluation diagnostics enabled.
2. Keep DevTools request blocking for `*/api/ai/exercise` and the POST transcription URL `*/api/ai/transcribe` so opening the page cannot accidentally start paid replacement generation/STT. Leave resumed evaluation unblocked.
3. Recover from Practice and confirm the SAME saved task/instruction and accepted transcript. No generation, recording or transcription is needed. Stop if pending lookup is empty/errors or the session is wrong.
4. Click Retry Evaluation ONCE: `/api/ai/evaluate/speaking-resume/<existing-session-uuid>`. Do not double-click or retry again.
5. If score parsing fails, report ONLY attempt number, stage, one fixed location/mismatch category and verifier/persistence flags. Do not report values, criterion content, learner transcript or provider response. Stop.
6. If a verifier failure/rejection occurs, stop and report ONLY its existing fixed category/flags. Do not bypass it or retry.
7. If accepted, confirm FEEDBACK_PARSE → FEEDBACK_VERIFY → PERSISTENCE → SUCCESS, saved Result, reloaded review and completed History/Progress on the same session. Do not invoke another evaluation to inspect the result.

SPEAKING FEEDBACK SCORE CONTRACT FIX COMPLETE — ONE CONTROLLED RETRY EVALUATION AUTHORIZED
