# Speaking evaluation: correction-without-issue contract fix

## 1. Working baseline

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. All existing uncommitted Speaking stabilization and pending-session recovery were preserved. Entry hashes are in `speaking-feedback-contract-baseline.json`. The new preservation test verifies every recorded production file except the two explicitly changed files below.

No changes to generation, material-wide source selection, task/context recovery, pending recovery, recorder/media/STT, server transcript storage, ownership/CAS, History, Progress, Reading, Listening, Writing, frontend code or migrations.

## 2. Confirmed real diagnostic

The user supplied a safe trace from exactly one real retry on an already-transcribed recovered session:

- Session/owner/task/STT/source/input stages succeeded.
- `owner_match`, `transcript_present`, `receipt_present`, `provider_started` and `provider_returned` were true.
- CEFR was B1; `context_present=false` correctly represented SELF_CONTAINED.
- Two evaluation-provider/return/FEEDBACK_PARSE sequences occurred.
- No FEEDBACK_VERIFY or PERSISTENCE stage occurred; persistence flags were false.
- Final fixed category: **FEEDBACK_CORRECTION_WITHOUT_ISSUE**; HTTP 422.

This confirms an evaluation feedback-parser rejection after the provider boundary, rather than auth, receipt, source or null-context rejection. No private provider response/transcript/capture was read or printed. The trace retained only the last category: the precise first-attempt category, offending criterion and whether correction, improved_example or both were populated cannot be independently recovered from that trace. Both attempts did fail structural parsing; the final failure is the confirmed invariant targeted here.

## 3. Exact parser rule and field representations

`learning_review.parse_corrective_feedback`, called by `speaking_feedback.parse` with `semantic_speaking=True`, normalizes these criterion fields:

| Field | Existing representation / role |
|---|---|
| `issue` | Nonempty text identifying a real learner issue, or Python None / JSON null. Empty strings, booleans, lists and objects are invalid text. Missing nullable fields currently normalize through `item.get` to None. |
| `evidence_from_student_answer` | Exact short transcript fragment, or null. Any supplied fragment must occur verbatim in the unchanged answer and be at most 250 characters. |
| `correction` | Corrected fragment text, or null. |
| `improved_example` | Criterion-level example demonstrating the identified correction, or null. |
| `explanation` | Required nonempty text; explains a real correction or reinforces a valid no-issue criterion. |
| `practice_tip` | Required nonempty practical next step. |
| `improved_version` | Separate top-level CEFR model/example answer; not a claim that the learner said it. Speaking requires a nonempty value, at most 900 characters. |

Exact unchanged rejection:

```python
if not row['issue'] and (row['correction'] or row['improved_example']):
    raise ValueError('Do not invent corrections for a criterion without an issue.')
```

After text validation, a falsy issue is None. Thus the confirmed normalized state is no issue with at least one non-null corrective field. The diagnostic maps the fixed reason to FEEDBACK_CORRECTION_WITHOUT_ISSUE. A non-null issue also still requires an exact learner fragment, correction and improved_example. No parser representation bug was found, and the parser is unchanged.

## 4. Why the two attempts did not complete

Both responses stopped in structural parsing, preventing semantic verification and persistence. The previous provider contract used “Strong criteria **may** set issue, correction, improved_example to null,” and described improved_example merely as “example or null.” This allowed an interpretation that a helpful general example could occupy a criterion's corrective slot without an identified issue.

The old second-attempt message was generic: reassess the original transcript, use real fragments and avoid invented errors. It did not identify the no-issue/corrective-field contradiction. No rejected response was supplied for local inspection; the exact provider reasoning is unknown. The fix addresses the explicit producer/parser contract ambiguity and the confirmed final rejection, without inventing a new explanation for other unrecorded fields.

## 5. Provider contract changes

For EACH criterion the system instruction and existing descriptive output schema now specify:

- Actual issue: nonempty issue text, an exact server-transcript fragment, a grounded correction, an example illustrating that SAME correction, and matching explanation/tip.
- No actual issue: JSON `issue:null`; **correction:null AND improved_example:null are mandatory**. Do not use empty strings, false, lists or “none” as the no-issue representation. Do not manufacture an issue to retain a correction/example.
- Acceptable learner wording must not be rewritten as an error merely for stylistic preference.
- Positive what_was_good, explanation and reinforcement/future-development tips remain available without fake errors. A positive exact quotation is permitted without requiring correction.
- Criterion improved_example is explicitly a correction example. A general model answer belongs in the existing top-level improved_version.

No response fields, review version or rubric were added. Content/Grammar/Vocabulary/Organization and the score bands remain unchanged. Actual learner language is sent unchanged; the example answer is never substituted into the submitted transcript.

## 6. Fixed bounded second-attempt repair

When FEEDBACK_PARSE raises the exact known local correction-without-issue reason, attempt two receives the fixed action instruction **CORRECTION_REQUIRES_ISSUE**. It explicitly requires both corrective fields to be null for a null issue, rejects fabricated issues, and directs general model answers to improved_version.

This instruction is derived from the fixed parser condition ONLY. The exception text, rejected provider response, criterion text and additional transcript snippets are not forwarded. The original authorized input remains the normal evaluation payload. Other failures keep the existing generic repair instruction.

Functional stage tracking is local to the evaluator and independent of opt-in diagnostics. Disabled diagnostics or a failing sink do not disable repair. There are still at most two evaluation attempts, SDK retries remain zero and there is no extra repair model or third attempt. Existing evaluation/verifier token and temperature budgets are unchanged.

## 7. Structured-output decision

This evaluation path currently uses `speaking_semantics.request` with `response_format={type:"json_object"}`. The displayed feedback “schema” is descriptive JSON inside the prompt, not provider-enforced JSON Schema. Strict JSON Schema is used separately for task-verifier calls; that path was not changed.

JSON mode cannot be treated as enforcement of the issue/correction relationship. The minimal fix keeps existing JSON mode, makes the prompt/descriptive field definitions unambiguous, and preserves local strict parsing plus independent semantic verification. No conditional-schema support is assumed, and no change was made to the shared request helper, SDK, model or task/generation schema.

## 8. Parser and semantic integrity

`learning_review.py` and the `speaking_feedback.parse` function are unchanged. Still rejected:

- null issue with correction and/or improved_example;
- issue without exact learner evidence/correction/example;
- invented quotations;
- invalid scores, mismatched criteria/rubric and oversized text;
- forbidden acoustic assessment.

The semantic verifier is also unchanged. It remains the independent final check after valid structural parsing: transcript faithfulness, real corrections, matched explanations, supported source claims/praise, relevant model answer, English/CEFR and calibrated scores. A structurally valid candidate rejected by the verifier cannot persist a score.

## 9. Diagnostics refinement

Evaluation diagnostics now retain at most two safe attempt records. Each contains a fixed number (1 or 2), stage/category and booleans for provider started/returned, feedback_parsed and semantic_accepted. This distinguishes first-attempt parser rejection, second-attempt repair/acceptance and a repeated second failure.

No issue/correction/example text, transcript, prompt/context, source, hashes, credentials, provider bodies or arbitrary exception strings enter metadata. Unknown fields/values and invalid attempt numbers are discarded. Existing request stages, privacy gating, bounded rotation and non-fatal emission are preserved.

The top-level category remains the last recorded failure category; it may therefore be present in an ultimately successful bounded repair. Assess HTTP status, persistence flags and per-attempt records together. A successful repaired request can show attempt 1 correction-without-issue, attempt 2 feedback_parsed/semantic_accepted true, PERSISTENCE/SUCCESS and HTTP 200.

## 10. Persistence/idempotency

No evaluation route, pending retry endpoint, S1 receipt authority or CAS code changed. A valid accepted retry updates the SAME practice session. Duplicate completed submission recovery avoids a second evaluation and score write. A two-attempt parser failure or two semantic rejections returns 422 without persistence. Learner transcript bytes in writing_text remain unchanged.

SELF_CONTAINED null context is preserved and tested. Context recovery and generation are not the bug. No STT, recording or new session is required for the next manual test.

## 11. Exact production files changed by this task

1. `backend/app/services/speaking_feedback.py`: explicit no-issue/correction/model-example contract; fixed targeted second-attempt repair; diagnostic-independent local stage; attempt parse/verifier observations.
2. `backend/app/core/evaluation_diagnostics.py`: bounded per-attempt metadata and parse/verifier flags.

Added `backend/tests/test_speaking_feedback_contract.py` with 16 tests. Updated only the historical allowed-file set in `backend/tests/test_speaking_pending.py` for these two later production changes; the new current baseline preservation test independently freezes pending recovery and all other production files.

New evidence helpers/artifacts use `speaking-feedback-contract-`: baseline JSON, backend runner, frontend evidence redirect, targeted/focused/full suite logs, TypeScript/compile/build evidence and suite audit output. The initial concurrent build failure log is retained separately. Prior task artifacts and all uncommitted changes remain intact.

## 12. New synthetic coverage

Tests exercise invented learner grammar, not the real user's transcript:

1. Null issue + correction, criterion example, or both: parser rejects with the fixed category.
2. Null issue + null corrective fields: valid; invalid nullable text representations remain rejected.
3. Positive exact quotation without fake correction: valid.
4. Mixed criterion feedback with a genuine exact-fragment grammar correction and no fabricated content/vocabulary/organization issue: valid.
5. Ungrounded issue/invented quotation/missing correction/example: rejected.
6. Acoustic claims: rejected.
7. Contradiction then valid repair: actual HTTP route reaches semantic verifier, persists once, deterministic score and duplicate recovery hold.
8. Two contradictions: exactly two mocked evaluation calls, 422, no verifier/persistence.
9. Fixed repair contains no rejected-response sentinel, exception reason or extra learner snippets.
10. Valid first response + SELF_CONTAINED null context: verifies and saves; unchanged learner grammar is present in provider input and persisted transcript.
11. Prompt explicitly encodes the mandatory null relationship and separates general model example.
12. Two semantic rejections: no third attempt and no persistence.
13. Browser perfect-language substitution: rejected before provider; server transcript remains authority.
14. Disabled diagnostics and failed sink: repair/result unaffected.
15. Bounded attempt records and content privacy.
16. Production-scope preservation against the current uncommitted entry hashes.

Mocked acceptance proves contract/control-flow behavior, not real-model grading quality; semantic quality still requires the controlled provider test.

## 13. Final regression

| Check | Final result | Evidence |
|---|---|---|
| New feedback-contract tests | 16 passed, 0 failed | `speaking-feedback-contract-targeted-run.txt` |
| Complete focused Speaking | 368 passed, 0 failed | `speaking-feedback-contract-focused-run.txt` |
| Full backend | 960 passed, 0 failed | `speaking-feedback-contract-backend-run.txt` |
| Full frontend | 410 passed across 32 files | `speaking-feedback-contract-frontend-run.txt` |
| TypeScript | PASS, exit 0 | `speaking-feedback-contract-typescript-run.txt` |
| Python compile | PASS, exit 0 | `speaking-feedback-contract-compile-run.txt` |
| Vite build, standalone | PASS | `speaking-feedback-contract-build-run.txt` |
| Git diff whitespace check | PASS | Final `git diff --check` |

Focused/full suites include the evaluation-422, pending recovery, S1/S2/S3/S4, material-wide variety, visible context, task/verifier diagnostics and transcription regressions. The runner uses the previous test-only isolation of seven local Listening settings to documented defaults, without editing `.env` or production configuration. The initial concurrently run build failed on native memory allocation; its log is retained in `speaking-feedback-contract-build-concurrent-run.txt`. The identical build command passed when rerun alone after other checks completed. Existing large-chunk warnings remain; no application fix was needed for that environmental failure. No real provider acceptance is counted as passed.

## 14. Migration conclusion

No migration is necessary or created. Existing review/session/action schema and migrations 001–009 are unchanged. No live Supabase reads or mutations, paid calls, generation, STT, commits, pushes or deployments were performed by Codex.

## 15. Remaining limitations

- The clarified prompt cannot guarantee a probabilistic provider's compliance. Repeated malformed feedback continues to fail closed at 422.
- The original capture lacks the exact first rejection and offending field/criterion. No private output was fabricated or exposed to fill that gap.
- Real semantic grading/persistence acceptance has not yet been run after this fix.
- Existing bounded evaluation may invoke up to two evaluator calls and two verifier calls. One authorized HTTP retry is not necessarily one provider call.
- Existing Vite large-chunk warning remains non-blocking.

## 16. Exactly one controlled manual retry

After all final checks pass, **exactly ONE manually initiated Retry Evaluation is authorized on the SAME already-transcribed, owned recovered Speaking session**. Codex has not performed it. No new generation, recording, transcription, row repair or migration is authorized.

1. Use the owning test Student and the same material/Speaking practice. Backend must load the updated code in development with evaluation diagnostics enabled.
2. Retain browser request blocking for `*/api/ai/exercise` and the POST transcription URL `*/api/ai/transcribe` during this test, preventing accidental fresh paid flow. Keep the explicit resumed evaluation endpoint unblocked.
3. Recover from Practice; confirm the SAME saved prompt/instruction and already-accepted transcript. There should be a safe pending GET and no generation/STT POST. If recovery is empty, errors or selects the wrong session, STOP.
4. Click Retry Evaluation ONCE. It uses `/api/ai/evaluate/speaking-resume/<existing-session-uuid>` with server-loaded receipt/transcript and unchanged evaluation core. Do not double-click or retry again.
5. On success, confirm FEEDBACK_PARSE → FEEDBACK_VERIFY → PERSISTENCE → SUCCESS, HTTP 200 and saved Result. If attempt 1 failed, inspect the fixed category and attempt 2 parsed/accepted flags. Confirm reloaded review, completed History and Progress without another evaluation call.
6. On any failure, STOP. Report only safe stage/category, attempt number, HTTP status and provider/parse/verifier/persistence booleans. Do not send transcript, prompt/context, correction/issue text, provider bodies, hashes, credentials or logs containing secrets.

SPEAKING FEEDBACK CONTRACT FIX COMPLETE — ONE CONTROLLED RETRY EVALUATION AUTHORIZED
