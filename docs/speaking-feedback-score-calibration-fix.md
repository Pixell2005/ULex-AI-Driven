# Speaking feedback: bounded semantic score-calibration repair

## Baseline and confirmed failure

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73b`. All existing uncommitted stabilization work is preserved; no reset was performed. This task starts from the working tree after feedback-verdict diagnostics. Baseline hashes and original sources are stored in `feedback-calibration-baseline.json` and `feedback-calibration-before-*.txt`.

Operator evidence reports:

1. Attempt one: feedback provider returned; local feedback parsing passed; feedback verifier transport, envelope, JSON and verdict parsing passed. The valid semantic verdict was negative with reason **`SCORE_MISMATCH`**, and false checks **`transcript_faithful`** and **`scores_calibrated`**.
2. Attempt two: provider returned, but local parsing failed with **`FEEDBACK_CRITERIA_MISSING`**. The verifier did not run.
3. Final HTTP 422, persistence not reached.

The first failure is semantic score/claim calibration, **not structural score validation**. Local score types, ranges, criterion structure and quote/text checks passed on that attempt. The second category means the required four-row criteria structure was missing/malformed; the real private response was not inspected, so its exact omitted row or shape is not claimed. Synthetic tests use a three-row response to reproduce that branch.

No real Student transcript, feedback or provider body was inspected, logged or hard-coded. Fresh generation, recording and STT were already reported successful; this task does not re-test them live or alter their implementations.

No real provider call, live database mutation, generation/evaluation submission, migration, commit, push or deployment was performed.

## Existing retry flow and gap

`speaking_feedback.evaluate()` allows two evaluator attempts. It parses each response, calculates the authoritative overall from criterion scores, and submits parsed feedback to the semantic verifier. Existing parser failures select fixed score, score-matching, no-issue, quote or field-specific text repair instructions when applicable.

Previously, a valid negative feedback verdict returned only `False` to that evaluator. Its reason/check names were recorded solely in opt-in diagnostics. The evaluator then set `FEEDBACK_VERIFIER_REJECTED` and appended the generic retry instruction. It had no functional handoff of the semantic reason and no semantic-specific reminder requiring the complete four-criterion response.

That explains the code-level gap addressed here. It does not establish which real score or textual claim was wrong; neither the verifier's fixed reason nor this repair is a private linguistic adjudication.

## Safe functional verdict handoff

`speaking_semantics.verify()` now accepts an optional internal keyword-only `rejection` dictionary for feedback verification. It clears that dictionary at entry. `_verify()` populates it **only after strict verdict validation succeeds and the feedback result is false**, with exactly:

```text
reason_code: one existing REASONS value
failed_checks: tuple of false check names in FEEDBACK_CHECKS order
```

The strict parser has already guaranteed valid fixed enum/boolean values, so the tuple is bounded by the existing twelve feedback checks. Accepted and invalid verdicts leave the collector empty. Reusing a collector cannot retain previous facts because it is cleared on entry.

The evaluator creates a new dictionary for every attempt. It reads these validated facts directly; it never reads trace state, diagnostic flags, log files or sink output. Diagnostics continue recording the same independent metadata. Tests demonstrate the targeted repair works with diagnostics disabled and with a failed diagnostic sink.

No transcript, rejected feedback, correction, provider body, rationale, exception message or free-form verifier output enters this handoff. There is no HTTP/API schema or persistence change.

## Fixed semantic retry instructions

Every semantic-rejection retry begins with `SEMANTIC_RETRY_MUST_PRESERVE_COMPLETE_FEEDBACK_SCHEMA`. It requires the complete original object, not an abbreviated or score-only response:

- Exactly four `criteria_reviews`: `content`, `grammar`, `vocabulary`, `organization`, once each.
- No missing, duplicate or extra criterion.
- Exactly those four breakdown keys, with each row score matching its breakdown integer.
- All original required fields and text/null/list limits.

The reminder reuses the existing unchanged score, text, no-issue and exact-quote contracts. Those contracts were not rewritten or relaxed.

For validated `reason_code == SCORE_MISMATCH`, a bounded repair map selects the fixed `SCORES_MUST_MATCH_OBSERVED_TRANSCRIPT_PERFORMANCE` instruction. It requires reassessment against the **original authoritative server transcript**, actual task/trusted context and target CEFR:

- Content: actual task fulfillment, relevance, completeness, reasons/examples and supported context correctness. No credit for ideas absent from the transcript.
- Grammar: accuracy observable in transcript text.
- Vocabulary: word choice/range actually used, not words appearing only in the model answer.
- Organization: coherence and sequence visible in the response.

Non-empty responses, grammatical sentences or task attempts do not automatically justify strong scores. No desired score range is hard-coded: strong performance can remain high and weak performance can remain low. Acoustic features—pronunciation, accent, intonation, speaking rate, audio quality, pauses and delivery—cannot justify rewards or penalties because only transcript text is available.

When that score-mismatch verdict also marks `transcript_faithful` false, the fixed `FEEDBACK_MUST_BE_FAITHFUL_TO_AUTHORITATIVE_TRANSCRIPT` instruction is added. Strengths and issues must be grounded in the original transcript; evidence remains an exact original fragment. No invented ideas, contradictions, omissions, praise or stylistic errors may be used to justify scores. An omission can be claimed only when the actual task requires it and the transcript omits it.

The existing generic retry instruction remains the suffix. Original task/transcript/source input is retained. The rejected feedback/verifier response is not appended, and no dynamic private text is interpolated into the repair.

Other valid negative reasons retain the generic semantic retry plus the complete-schema reminder. No targeted correction was invented for every enum. The fixed map currently targets only `SCORE_MISMATCH`; there is no forced acceptance or special score override.

## Validation, scoring and retry preservation

The following are unchanged:

- `FEEDBACK_CHECKS`, `REASONS`, strict JSON/schema and `feedback_response_format()`.
- `verdict()` and its accepted/rejected boolean rules, consistency checks and error classifications.
- The verifier semantic policy and complete provider request payload/settings.
- Feedback parser, exact evidence membership, quote/text/null/list limits, no-issue behavior and acoustic-claim rejection.
- Integer-only 0–100 scores, row/breakdown matching and required advisory score.
- Authoritative overall calculation: `(sum(score_breakdown.values()) + 2) // 4`.
- Two evaluator attempts, verifier only after successful local parsing, no SDK retries, no third attempt, existing timeouts and output token budgets.

Valid first-attempt provider requests and results are identical before/after. Verifier requests, true/false outcomes and invalid-verdict error classifications also match the baseline. Tests accept both strong and weak calibrated mock verdicts without score suppression and confirm the verifier receives the same server-computed overall returned to the Student.

Both genuine semantic rejections still fail closed with safe HTTP 422 and no persistence. A second parser failure still stops after three total provider calls: evaluator, verifier, evaluator. A valid second candidate still requires independent verifier acceptance before persistence.

## Diagnostics and privacy

`evaluation_diagnostics.py` is byte-identical. The existing per-attempt `feedback_verifier_reason_code` and `feedback_verifier_failed_checks` remain independent observations. New-attempt clearing still removes latest-attempt metadata; a second parser failure never inherits attempt one's verifier metadata. Earlier records retain their own fixed reason/check list.

No new logging or private capture was added. Tests assert repair/trace absence of synthetic Student/provider text, source/task content and user/session identifiers. No repair includes a rejected response, exception text, reasoning or credentials.

## Production and test scope

Exactly two production files changed:

1. `backend/app/services/speaking_semantics.py`: optional fixed-fact feedback collector.
2. `backend/app/services/speaking_feedback.py`: fresh per-attempt collector and fixed semantic/schema retry instructions.

The other 175 of 177 production files are byte-identical. Speaking generation/source/viability/task retry planning, `SELF_CONTAINED` policy, start-new/no-Resume/abandonment, recorder/media/STT/transcript authority, shared parser, saved review/Result/History/Progress, Writing, Reading, Listening/TTS, frontend, Supabase/Auth/PDF and migrations are untouched.

All pre-existing feedback contract/repair constants are AST-identical. `parse()` and all semantic functions except the handoff-bearing `verify()`/`_verify()` are unchanged. No parser or lifecycle change was needed.

The existing temporary runtime identity naturally has a new evaluator source signature because evaluator bytecode changed. A new task-specific expected identity snapshot is used in two tests; all non-signature flags/categories are unchanged. Neither identity production code nor old identity snapshots were modified.

Test/support changes:

- Added `backend/tests/test_speaking_score_calibration.py` and `feedback_calibration_test_support.py`.
- Updated `feedback_verdict_diag_test_support.py` to normalize only this exact authorized delta for historical scope checks.
- Updated scope/AST-only comparisons in `test_speaking_repeat.py` and `test_speaking_feedback_verdict_diagnostics.py`; the latter now expects the required structural semantic-retry prefix while retaining the generic suffix/privacy assertions.
- Updated only expected-runtime-identity references in `test_speaking_feedback_schema.py` and `test_writing_diagnostics.py`.

Current/baseline hashes must both match before historical normalization. Earlier approved manifests and source snapshots were preserved. Evidence: `feedback-calibration-preservation.json`, `feedback-calibration-production.patch`, baseline/original sources, approved hashes and the new identity snapshot.

## Mock-only regression

The 13 new tests cover the confirmed score/transcript rejection repair, complete four-row reminder, privacy, second-attempt criteria failure, two semantic rejections/no persistence, non-targeted fallback, diagnostics-disabled/broken-sink behavior, fresh/reused collectors, unchanged verifier requests/booleans/errors, strong/weak/server-rounded totals, score types/row matching, acoustic rejection, valid first-attempt request preservation and production/contract scope.

All external provider/database interactions are mocked. Actual synchronous/asynchronous httpx transport is additionally blocked by the test runner. Initial test-harness request copying was corrected to compare plain request dictionaries; no functional expectation was relaxed.

| Check | Final result |
| --- | --- |
| New semantic repair tests | 13 passed |
| Speaking feedback-focused | 61 passed |
| Speaking score-focused | 35 passed |
| Speaking quote-focused | 19 passed |
| Speaking text-focused | 14 passed |
| Speaking semantic-verifier-focused | 71 passed |
| Speaking evaluation-focused | 11 passed |
| Speaking repeat-generation | 13 passed |
| Full Speaking focused | 555 passed |
| Writing focused | 91 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,308 passed |
| Python compile | Passed |
| git diff --check | Passed; existing line-ending warnings only |
| Production preservation hashes | Passed: intended two files only |
| Frontend / TypeScript / production build | Not rerun: frozen and not requested |
| Real providers / live mutation | Not performed |

Focused totals overlap the full suite and must not be added together. Task evidence logs use `feedback-calibration-`: focused-final, feedback, score, quote, text, verifier, evaluation, repeat, Speaking, Writing, Reading, Listening, backend, compile and diff logs.

## Limits and one manual evaluation retry

No real evaluation was performed. The repair guides reassessment; it does not determine which real criterion/claim was wrong, guarantee model compliance or replace semantic judgment. A new response can still fail structural, quote/text or semantic checks. The original real transcript remains uninspected. The exact shape of the real second-attempt criteria error is unknown beyond its fixed category. Listening TTS remains separate.

All final offline suites passed with no failures or skips. Exactly **ONE Retry Evaluation** on the **same existing owned/transcribed Speaking session** is authorized for the operator. None was executed here. No new generation, recording or transcription is required or authorized for this acceptance.

1. Load the updated backend with the existing safe development/test evaluation diagnostics if metadata capture is needed. Keep the current transcribed Speaking session and server transcript unchanged. Do not start a new practice, regenerate, record again, retranscribe or edit/replace the transcript. If that session/retry UI is unavailable, stop and report it rather than manufacture a fixture.
2. If a backend restart is needed, from `backend/` use the existing scoped command:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click **Retry Evaluation** once. Confirm one POST `/api/ai/evaluate` using the same session/transcription authority, with no generation or transcription request. Do not click again. The request may use at most the existing two evaluator/verifier pairs.
4. On success, confirm HTTP 200 and normal Result loading, four unique criterion rows, matching integer scores and the server-computed overall. Report only aggregate observations; do not share transcript/feedback text.
5. On failure, retain only safe attempt/stage/category flags, fixed verifier reason/check names, verifier/parse status, persistence flag and HTTP outcome. If attempt two fails parsing, its verifier metadata should be absent. Do not paste transcript, issue/evidence/correction/example, source/task, provider output, exception messages, identifiers, credentials, headers or reasoning.
6. Stop after this single submission regardless of outcome. No additional retry, generation, recording, transcription, fixture mutation, migration, deployment, commit, push or new targeted repair is included.

SPEAKING FEEDBACK SCORE CALIBRATION FIX COMPLETE — ONE REAL EVALUATION RETRY AUTHORIZED
