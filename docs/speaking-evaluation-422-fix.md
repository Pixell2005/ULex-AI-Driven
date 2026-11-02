# Speaking evaluation HTTP 422: diagnosis and safe observability

## 1. Working baseline

Branch `backup/reading-phase16f-stable`, HEAD `258e73b` (`checkpoint: recover Speaking task context safely`). Existing uncommitted material-wide selection, required-context completeness, alternative generation and diagnostics were preserved. This task made no generation, STT/media, frontend, Reading, Listening, database or deployment changes.

`speaking-evaluation-422-baseline.json` records entry hashes for production files. A current preservation test checks every recorded file outside the two explicitly modified evaluation files. The new diagnostic module is the only added production file.

## 2. Real observations and recoverability

The user reports TWO real sessions with generation 200, accepted PERSONAL_DESCRIPTION / SELF_CONTAINED task, recording/replay success, transcription 200 and persisted transcript, followed by evaluation 422. The only retained evaluation log is `Request rejected status=422 category=HTTPException`.

**The exact real rejection is NOT recoverable from that log. No confirmed real root cause or functional fix is claimed.** No failed evaluation response body, session identifier or provider-boundary trace was supplied. Existing generation/transcription metadata cannot establish which evaluation gate fired. No prior evaluation-specific diagnostic file was available; the evaluation files created here are offline suite output. No private capture, transcript, prompt, provider body or live session data was inspected.

The historical 502 is a different observation. WatchFiles shutdown/reload exceptions are not evidence for the current 422.

## 3. Route control flow

1. FastAPI validates `EvaluateRequest`, duplicate JSON keys and authentication dependencies.
2. `_evaluate_session` validates session UUID and reads the session by UUID.
3. Speaking requires an Active Student profile and exact owner. The process lock serializes the session; the row is read again under that lock.
4. Skill and server CEFR are obtained from the session; missing CEFR retains the existing B1 fallback.
5. Question zero is loaded by session ID. No browser task is accepted.
6. `speaking_state.authoritative` validates persisted STT metadata, transcript hash and request receipt; only the saved transcript becomes the answer.
7. An already-completed matching submission returns its saved result without another provider call.
8. `speaking_source.load` loads the generation action by session, owner and skill; checks the unique row, CEFR, response session/skill/task/level; decodes the private v1/v2 snapshot.
9. `grading_source` projects v2 to exact saved public context, task, instruction, task mode and context requirement. SELF_CONTAINED projects null context.
10. `speaking_feedback.evaluate` validates CEFR and requests transcript-only corrective feedback. Structural parsing precedes independent feedback semantic verification.
11. Overall score remains `(sum(four criterion scores) + 2) // 4`.
12. The existing row is updated with owner, skill, null-score and receipt CAS filters. Lost acknowledgements recover only a matching completed submission; conflicts cannot overwrite another transcript/result.
13. The owner receives the persisted result/review. No new score row is inserted.

## 4. All evaluation 422 gates

| File / function | Fixed condition | Provider boundary | Compatible with reported sequence? |
|---|---|---|---|
| `routes/evaluate.py`, `EvaluateRequest`; FastAPI request validation | Missing/wrong-typed required session field; answer outside 1–10,000 characters; duration outside 0–86,400; invalid dictionary payload; receipt longer than 36 characters; malformed request JSON | Before | Possible from log alone. Current Speaking UI sends only session UUID and receipt; valid values pass offline. |
| `routes/evaluate.py`, `_evaluate_session` | Stored Speaking question text empty | Before | Possible only if persisted question is inconsistent; no such evidence supplied. |
| `services/speaking_source.py`, `load` | More than one action; owner/session/skill/CEFR mismatch; invalid safe_response; response session/task/skill/level mismatch | Before | Possible; accepted generation does not independently prove the subsequently loaded row. |
| `services/speaking_source.py`, `decode` / `validate` / `text` | Oversized encoded snapshot; malformed/duplicate-key JSON; wrong exact field set/version/task/level; missing/invalid/empty/oversized/control-bearing fields; invalid exact quote offsets; invalid mode/form; SELF_CONTAINED has public context or required-context-only mode; grounded public context missing/oversized/not containing quote | Before | Possible for corrupt/inconsistent data. Valid v2 null context is explicitly allowed and tested. |
| `services/speaking_feedback.py`, `evaluate` | CEFR outside A1–C2 | Before | Possible for inconsistent persisted CEFR; not shown by existing log. |
| `services/speaking_semantics.py`, `request` / `strict_json`, caught in feedback `evaluate` | Invalid provider envelope/content; refusal/truncation; malformed, duplicate-key or nonstandard-number JSON | After evaluation or verifier request | Possible. Bounded retries ultimately raise ValueError → route 422. |
| `services/learning_review.py`, `parse_corrective_feedback` | Invalid score; invalid required/non-nullable text or list; wrong rubric or criterion count; invalid/duplicate criterion; criterion/breakdown mismatch; quote not an exact short transcript fragment; correction lacks grounded fragment/example; correction supplied without issue; forbidden acoustic assessment | After evaluation request | Possible; each is an intentional integrity check. |
| `services/speaking_feedback.py`, `parse` | Further acoustic terms; feedback >500 characters; >4 strengths/improvements; criterion text >500; absent/example >900 characters | After evaluation request | Possible. No relaxation implemented. |
| `services/speaking_feedback.py`, `evaluate` | Valid semantic verdict rejects feedback; neither bounded attempt yields validated feedback | After evaluation and verifier requests | Possible; ultimately 422 after up to two attempts. |
| `routes/evaluate.py`, objective branch | Question indexes/count inconsistent; invalid options or answer key | Before | Not compatible with a correctly identified Speaking session. |
| `routes/evaluate.py`, writing branch / writing evaluator | Productive writing parse/validation ValueError | After writing provider request | Not compatible with a correctly identified Speaking session. |

`parse_corrective_feedback`'s lexical correction/whole-answer equivalence checks are NOT used when `semantic_speaking=True`; they cannot explain this Speaking shape. Semantic verdict schema/boolean/reason inconsistency raises RuntimeError → **502**, not this 422. Transport failures also return 502. Missing questions return 404; STT missing/invalid/stale/conflicting state returns 409; owner/profile failures return 403; UUID/skill failures return 400; persistence conflicts/unconfirmed saves return 409/502. None explains a correctly observed HTTPException 422 by itself.

## 5. v2, v1 and STT compatibility

Synthetic tests exercised the actual HTTP route, source loader, evaluation wrapper, parser and verifier with mocked SDK responses:

- v2 SELF_CONTAINED + null public context: 200; evaluation and verification reached; saved once.
- v2 CONTEXT_GROUNDED: 200; provider receives the exact saved public context.
- v1 snapshot: 200; existing compatibility retained.
- Missing/invalid receipt or corrupt hash: 409 before provider.
- Conflicting browser text: 409 before provider; matching text succeeds using the server value.
- Mismatched action task: 422, zero provider calls.
- Invalid corrective feedback: 422 AFTER two mocked evaluation calls, no persistence.
- Semantic feedback rejection: 422 AFTER evaluation/verifier calls, no persistence.

The current frontend sends session ID and transcription receipt, not an answer transcript. Successful transcription writes `writing_text` and `answers._ulex_speaking_stt_v1`; evaluation uses the same version/provider/receipt/hash contract. Hashes are used only internally. The first transcribed session with null score qualifies; duration is not required. Learner language is passed unchanged, not corrected before assessment.

## 6. Input contract and identity

Evaluation uses the exact stored task, server transcript, session CEFR, rubric and server-loaded source projection. v2 removes hidden quote, private source window and expected-response evidence from the grading source. SELF_CONTAINED does not require public context; grounded tasks use exact saved public text. v1 keeps its established private-evidence compatibility.

The source loader validates owner, session, skill, task and CEFR identity. It does not independently compare material_id or generation-action state; those fields are not queried in this established loader. This is a stated audit boundary, not evidence of the current 422. No identity checks were bypassed or weakened.

## 7. Safe diagnostics added

`core/evaluation_diagnostics.py` records bounded stage history, a generated request UUID, fixed category/CEFR, booleans for transcript/receipt/context presence, owner match, evaluation provider boundary, persistence and HTTP status. It does not record session UUIDs, content, user identity, hashes, arbitrary exception messages or tracebacks.

Stages cover session load, ownership, skill, task, STT authority, snapshot load, input, evaluation provider/return, feedback parse/verify, persistence and success. Fixed categories distinguish source failure, invalid CEFR, envelope/JSON failure, semantic rejection/unavailability and thirteen known parser failures. Unknown parser messages map to a generic fixed category; their message never enters output.

Enabled only when `GENERATION_DIAGNOSTICS=True` AND APP_ENV is development/test. Output is `backend/.diagnostics/evaluation.jsonl`, with 64 KiB rotation and three backups. The final category describes the last failure, which can also precede a successful bounded repair; use HTTP status and stages together. `provider_returned` means decoded response JSON reached feedback parsing, not merely that an HTTP response arrived. FEEDBACK_VERIFY marks the independent verifier boundary; there is no separate verifier-spend counter.

FastAPI authentication/request validation dependencies run before the endpoint decorator. Those failures retain existing safe HTTP logs and do not produce this endpoint trace. Generation diagnostics, selectors and semantic rules were untouched.

Disabled-diagnostic and failing-sink tests pass. Unknown keys/values are dropped; diagnostic observation or emission failure cannot turn a valid evaluation into a failure.

## 8. Persistence and retry limits

CAS, receipt binding, completed-score recovery and process locking are unchanged. A successful duplicate evaluation recovers without another evaluation/verifier call. Failed validation never persists a score. Provider/validation failures may already have incurred paid calls; a later retry would incur new spend. No cross-worker pre-provider lock or durable cache for failed provider outputs is introduced. Database CAS remains the cross-worker safety boundary.

## 9. Exact task scope

Production:

1. Added `backend/app/core/evaluation_diagnostics.py`.
2. Modified `backend/app/routes/evaluate.py`: trace decorator and observations only; source failure has a separate observation boundary and preserves the original exception/status.
3. Modified `backend/app/services/speaking_feedback.py`: observations and fixed failure-category mapping only; unchanged feedback schema, prompts, budgets, retry count, parser, semantic rules and rubric.

Tests:

- Added `backend/tests/test_speaking_evaluation_422.py` (11 tests).
- Extended explicit historical observability allowances in `backend/tests/speaking_visible_test_support.py`; existing pre-task allowances retained.
- Updated the historical S4 route snapshot check in `backend/tests/test_speaking_s4.py` to its pre-observability checkpoint. The new current preservation test independently freezes all non-evaluation production entry hashes.

Evidence helpers/files use the `speaking-evaluation-422-` prefix: baseline JSON, backend runner, frontend evidence redirect, targeted/focused/full backend logs, frontend evidence/log, TypeScript/compile/build logs and this report. Test runners redirect suite-generated audit evidence to this prefix instead of replacing previous phase evidence. Offline diagnostic files stay separate from live generation/transcription files.

All prior uncommitted work remains uncommitted. No migration is needed or created. No live read/mutation, real provider call, generation, STT, invitation, commit, push or deployment was performed.

## 10. Regression results

| Check | Final result | Evidence |
|---|---|---|
| New evaluation cases | 11 passed, 0 failed | Included in focused/full final runs; `speaking-evaluation-422-targeted-run.txt` |
| Complete focused Speaking | 334 passed, 0 failed | `speaking-evaluation-422-focused-run.txt` |
| Full backend | 926 passed, 0 failed | `speaking-evaluation-422-backend-run.txt` |
| Full frontend | 397 passed across 30 files | `speaking-evaluation-422-frontend-run.txt` |
| TypeScript | PASS, exit 0 | `speaking-evaluation-422-typescript-run.txt` |
| Python compile | PASS, exit 0 | `speaking-evaluation-422-compile-run.txt` |
| Production build | PASS | `speaking-evaluation-422-build-run.txt` |
| Git diff whitespace check | PASS | Final `git diff --check` |

The focused suite includes S1 receipt/transcript authority, S3 grounded evaluation, S4 saved review, v2 tasks, CAS, material-variety generation and transcription regressions. The full runner isolates seven local Listening configuration values to their documented defaults in the test process only, as the prior phase runner did; it does not change `.env` or production configuration. Initial focused failures were four historical frozen-file snapshot expectations for the newly instrumented evaluation route. Narrow historical adapters were updated, and final focused/full suites pass with the new current-scope preservation test. The existing Vite chunk >500 KiB warning remains non-blocking. Paid/live acceptance is NOT run and remains unresolved, rather than being counted as passed.

## 11. Retry decision and manual procedure

**One controlled real Retry Evaluation is NOT authorized by this task.** The exact real root cause is still unknown; successful synthetic v2 evaluation disproves an unconditional v2/null-context rejection but does not explain the real failures.

Next, retain the existing transcribed session. Do not regenerate, rerecord or retranscribe. If a prior failed request response is still available, inspect only its safe status/fixed category without exposing content or credentials. Otherwise obtain separate explicit authorization for one diagnostic paid retry; enabling diagnostics alone does not authorize spend. After that authorization, confirm the backend uses the updated code with local diagnostics enabled, click Retry Evaluation once on the existing session, and stop. Review only the bounded evaluation metadata category/stage/provider/persistence flags. Do not share request bodies, provider bodies or transcript text. Diagnose that exact gate before further calls. If it succeeds, verify the saved Result and reloaded review without another evaluation call.

SPEAKING EVALUATION 422 DIAGNOSIS COMPLETE — RETRY NOT YET AUTHORIZED
