# Writing evaluation diagnostics

## Baseline and real failure

Branch `backup/reading-phase16f-stable`; HEAD `258e73b`. All existing uncommitted stabilization, Speaking feedback/text/quote work, Listening concurrency and frontend work was preserved. No reset, real provider/evaluation call, live database mutation, migration, commit, push or deployment was performed.

The supplied real Writing generation persisted successfully, but submit returned HTTP 422. The prior trace ended at TASK_LOAD with owner validation passed. That did **not** prove the evaluator/provider was never reached: the route emitted TASK_LOAD, while the legacy Writing evaluator emitted none of its provider/parse stages. Its two validation attempts could therefore finish and raise the existing aggregate error without updating the trace. The actual real validation category is still unknown until one controlled retry is captured.

## Existing flow, unchanged

The route validates session ownership, loads the saved question/CEFR and calls `evaluate_writing(question, student_answer, level)`, which delegates to `_evaluate_productive(..., speaking=False)`.

That function creates the existing client with `max_retries=0, timeout=60.0`, builds the unchanged Writing prompt/schema and normal question/answer payload, then performs at most two evaluator calls with the same model, `response_format={"type":"json_object"}`, `max_tokens=2500`, and `temperature=0.3`.

Each returned response is decoded as JSON; it must be an object. The unchanged `parse_corrective_feedback(..., speaking=False)` checks scores, text, lists, rubric, evidence, correction relationships and improved-version content. On the first local validation failure, the original fixed retry message is appended unchanged. On the second failure, the original aggregate ValueError is raised; the route/global handler preserve the same safe HTTP 422. SDK authentication/rate/API failures still stop through the original RuntimeError/502 handling rather than becoming a new validation retry.

After a valid evaluation, the existing route performs the same conditional UPDATE and result recovery/return. No new persistence operation or verifier was added. Writing still uses its existing lexical correction/meaning checks; this task does not modify those checks or adopt the Speaking semantic verifier.

## Diagnostic integration and scope

Exactly one existing production file changed:

- `backend/app/services/openai_service.py`: a Writing-only import and guarded synchronous observation calls inside `_evaluate_productive`. Every hook is gated by `not speaking`. The existing parse catch binds its error only to classify it; its caught types, retry body and raised error remain unchanged.

One small production helper was added:

- `backend/app/core/writing_evaluation_diagnostics.py`: fixed stages/categories and bounded attempt metadata, written into the existing opt-in evaluation ContextVar. It uses the existing route decorator/output sink and adds no file handler, separate JSONL file, environment option, provider call or content capture.

`backend/app/core/evaluation_diagnostics.py` is **unchanged**. The separate helper avoids extending Speaking's category/stage allowlists or changing its runtime signature. Speaking feedback, parser, diagnostics and runtime identity remain unchanged. `learning_review.py`, `grounding.py`, route/HTTP/persistence code, Reading, Listening, frontend, Auth, Supabase, PDF access and migrations are unchanged. No Migration010 was created.

The existing gate remains `GENERATION_DIAGNOSTICS` plus development/test APP_ENV via the route's trace decorator. With no active trace, Writing observations are no-ops. Each Writing attempt contains only number, provider_started, provider_returned, feedback_parsed and an allowlisted outcome category. At most two attempts are stored. Top-level fixed stages and flags update the existing trace, alongside its original route/HTTP metadata. Unknown fields/categories/stages/types are discarded; helper failures and sink failures cannot change evaluation results.

## Stages and interpretation

1. `WRITING_EVALUATION_PROVIDER`: before awaiting the evaluator, provider_started=true.
2. `WRITING_EVALUATION_PROVIDER_RETURNED`: the call returned, provider_returned=true.
3. `WRITING_FEEDBACK_PARSE`: before response-envelope/JSON/parser validation.
4. `WRITING_SUCCESS`: parsing completed and the evaluator can return its existing result, feedback_parsed=true.

`WRITING_SUCCESS` means **evaluator success**, not a recorded database commit. No WRITING_PERSISTENCE stage was added because the existing service boundary does not observe the route's UPDATE and modifying that route was unnecessary. The common trace's legacy persistence flags are still not instrumented for Writing; false values there must not be interpreted as proof of an attempted/failed UPDATE. Use the route's HTTP outcome and existing persistence behavior. Tests verify actual mocked UPDATE calls separately. A parsing failure prevents reaching persistence, as verified by the 422 route tests.

## Audited parser failure matrix

Only fixed local messages/types are mapped; no rejected values, dynamic class names or exception text are serialized.

| Existing branch / fixed local message | Writing category |
| --- | --- |
| `Invalid evaluation score.` | WRITING_SCORE_INVALID |
| `Invalid corrective feedback text.` | WRITING_TEXT_INVALID |
| `Invalid feedback list.` | WRITING_LIST_INVALID |
| `Invalid rubric.` | WRITING_RUBRIC_INVALID |
| `Missing corrective criteria.` | WRITING_CRITERIA_MISSING |
| `Invalid criterion.` | WRITING_CRITERION_INVALID |
| `Criterion score mismatch.` | WRITING_SCORE_MISMATCH |
| `Feedback quote is not an exact short student fragment.` | WRITING_QUOTE_INVALID |
| `A correction must be grounded in the submitted answer.` | WRITING_CORRECTION_UNGROUNDED |
| `Do not invent corrections for a criterion without an issue.` | WRITING_CORRECTION_WITHOUT_ISSUE |
| `Correction changes meaning or invents an issue` | WRITING_CORRECTION_RELATION_INVALID |
| `Correction changes factual meaning` | WRITING_CORRECTION_FACT_INVALID |
| `Explanation does not describe the edit` | WRITING_CORRECTION_EXPLANATION_INVALID |
| `Improved version changes intended content` | WRITING_IMPROVED_VERSION_CONTENT_CHANGED |
| `Invalid evaluation structure.` (JSON root not an object) | WRITING_PROVIDER_STRUCTURE_INVALID |
| JSONDecodeError / UnicodeDecodeError during response decoding | WRITING_PROVIDER_JSON_INVALID |
| Existing structural catch: TypeError/KeyError/IndexError/AttributeError; unknown local validation message fallback | WRITING_PROVIDER_STRUCTURE_INVALID |

The first ten checks come from `learning_review.parse_corrective_feedback`. The next three are the complete set of fixed ValueError branches in `grounding.related_correction`: identical/empty/different lexical content or example mismatch; changed number/negation sequence; and an explanation not referencing an actual edit. Improved-version failure compares the existing lexical term sets. None of those rules was relaxed or repaired.

Malformed structure can arise from a missing choices/message/content envelope or an unsupported JSON/content shape. The fallback category identifies that broad catch boundary, not an inferred offending field. An empty/null content string still follows the original `or '{}'` behavior and can consequently become WRITING_SCORE_INVALID; this diagnostic is not proof that a numeric value rather than a missing field was present.

Provider categories follow the existing exception handling: WRITING_PROVIDER_AUTHENTICATION, WRITING_PROVIDER_RATE_LIMIT, WRITING_PROVIDER_TRANSPORT_FAILURE for known SDK APIConnectionError (including APITimeoutError), and WRITING_PROVIDER_UNAVAILABLE for remaining APIError failures. The installed SDK wraps httpx transport failures in APIConnectionError/APITimeoutError. No new catch/retry/conversion of other exceptions was added. Success is the fixed WRITING_SUCCESS category.

## Proof of observational behavior and privacy

An independent new test removes only the exact `if not speaking` observation calls/import and the new parse-catch binding, then compares the **entire service module AST** with its saved pre-task source. It matches, including Writing prompts/schema, arguments, attempts, retry message, scores, quote/correction/improved-version logic, other skill functions and the Speaking dispatcher.

A second test executes the saved pre-task evaluator and current evaluator against the same mocked responses. Complete provider request snapshots, results and errors match for first-attempt success, failed-first/valid-second response, and two failures. This checks actual request content/parameters and retry counts rather than only AST shape.

Privacy tests reject unknown metadata and verify that synthetic student/provider/question/quote sentinels, session/user IDs and exception messages do not appear in traces. Fixed parser-message strings are used only as internal lookup keys. No student answer, task, feedback, correction, improved version, provider body, prompt, headers, tokens or credentials are stored by the helper. Writing failure categories are diagnostic metadata, not new UI error fields.

All **176 task-start production files** were hashed. Final inventory is 177 files: only openai_service.py changed and only the Writing helper was added, with zero unexpected changes. Existing baselines were preserved. Historical hash/AST tests now recognize only the exact approved observation delta and verified new helper; separate new tests enforce actual current scope and whole-module AST equivalence. Earlier runtime identity expectations required no update and still match.

## Offline checks

Providers/storage mocked; real HTTP transports blocked. Existing TTS test defaults are set only in runner memory. Counts overlap and must not be summed.

| Check | Result |
| --- | --- |
| New Writing diagnostic tests | 14 passed |
| Writing-named evaluator/regression tests | 21 passed |
| Shared learning_review/review tests | 18 passed |
| Speaking focused | 513 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,196 passed |
| Python compile | Passed |
| git diff --check | Passed |
| Production preservation | 176 existing files checked; one changed, one added |
| Frontend / TypeScript / build | Not rerun: no frontend changes; not requested for this observational backend task |
| Real evaluation / live mutation | Not performed |

The new tests cover valid metadata/output, every fixed local parser/relationship branch, invalid quote then successful retry, score mismatch, correction without issue, grounding, changed improved version, invalid JSON/envelope/structure, transport/auth/rate/API failures, bounded attempts, privacy, unknown metadata filtering, unavailable trace, disabled diagnostics, broken sink, legacy Speaking exclusion, exact pre/post functional equivalence, authenticated route success/UPDATE and safe repeated 422 without persistence.

The initial test expectation used the route's internal parse error rather than the existing global sanitized public 422; it was corrected to the actual unchanged public response. Initial cross-skill/full runs then found five historical AST expectations that included the new observation calls. Test-only adapters were updated to recognize that exact approved addition while the new full-module equivalence test remains independent. No further production change was needed.

All final executed suites passed, with no failures or skipped tests. The real retry remains unexecuted.

Test/support changes: new `test_writing_diagnostics.py` and `writing_diag_test_support.py`; `speaking_text_test_support.py`, `speaking_test_support.py`, `test_speaking_s3.py`; and scope-map adapters in `test_listening_concurrency.py`, `test_listening_provider_diagnostics.py`, `test_listening_retry.py`, `test_outbound_transport.py`, `test_practice_leave.py`, `test_practice_recovery.py`, `test_speaking_quote.py`, `test_speaking_text.py`. These preservation updates do not change functional assertions or replace earlier baselines. Task-local runners/artifacts use the `writing-diag-` prefix.

Evidence: `writing-diag-focused-final-run.txt`, `writing-diag-writing-run.txt`, `writing-diag-review-run.txt`, `writing-diag-speaking-final-run.txt`, `writing-diag-reading-final-run.txt`, `writing-diag-listening-final-run.txt`, `writing-diag-backend-final-run.txt`, `writing-diag-compile-run.txt`, `writing-diag-diff-run.txt`, `writing-diag-baseline.json`, `writing-diag-approved-hashes.json`, `writing-diag-preservation.json` and the original service snapshot.

## Remaining unknown and one controlled retry

This task does **not fix Writing evaluation**. The real validation failure remains unknown; one new trace can distinguish the fixed local category from transport or JSON/structure failures. No inference about the Student's answer or provider feedback has been made.

After final offline checks pass, **exactly one real Writing Submit retry on the same existing owned session and unchanged answer is authorized for the operator**, not executed by this task. One request retains the existing maximum of two evaluator calls.

1. Ensure the updated local backend is loaded and the existing opt-in evaluation diagnostics are enabled in development/test. Keep the test Student's failed Writing page and answer intact. Do not refresh/leave, start new practice, regenerate, change the answer to fit a guessed failure, or manufacture a session fixture. If the page/answer/session is no longer available, stop and report that.
2. From `backend/`, scope development reloads to app code to avoid test-edit restarts; no startup configuration was changed:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click the existing **Submit Answer** button once. Confirm one POST `/api/ai/evaluate`, no new generation request, and the same existing practice session. Do not click again or paste request bodies/headers.
4. Retain only the safe evaluation trace stages, attempt flags, fixed categories and HTTP outcome from the existing evaluation JSONL sink. Do not share student/provider text, question, quote, correction, improved version, payload, credentials or session/user/material identifiers.
5. If HTTP 422 recurs, identify the category for each provider-returned attempt and whether feedback_parsed stayed false. If successful, WRITING_SUCCESS establishes evaluator success; HTTP 200 and normal Result loading establish the route's successful outcome. Do not treat the uninstrumented legacy Writing persistence flags as evidence.
6. Stop after this single attempt regardless of outcome. Use its fixed category to plan a later targeted behavior change; no Writing rule/prompt repair, additional retry, live mutation fixture, migration, deployment or commit is authorized by this diagnostic task.

WRITING EVALUATION DIAGNOSTICS COMPLETE — ONE REAL WRITING RETRY AUTHORIZED
