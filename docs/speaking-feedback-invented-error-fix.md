# Speaking feedback: invented-error remediation

## Baseline and scope

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. The working tree already contained extensive uncommitted stabilization work; it was preserved. This task's production baseline is the 177-file inventory in `feedback-invented-baseline.json`, captured before the change, rather than a comparison with the older Git checkpoint. The initial Git status is recorded in `feedback-invented-git-status-before.txt`.

Only `backend/app/services/speaking_feedback.py` changed in production. No real provider calls, live database reads/mutations, migration, deployment, commit, push or reset occurred. No private capture was opened or adjudicated. Tests use invented transcripts, mock provider responses and in-memory persistence. The test runner blocks synchronous and asynchronous external HTTP through httpx.

## Latest real evidence and diagnosis

| Real attempt | Confirmed outcome | Interpretation |
| --- | --- | --- |
| 1 | `provider_started=true`, `provider_returned=false`, `feedback_parsed=false`; `EVALUATION_PROVIDER / PROVIDER_RESPONSE_INVALID`; no verifier | Separate bounded invalid-provider-output event. The available flags cannot identify the particular invalid envelope/JSON condition. |
| 2 | Evaluator returned; feedback parsed; verifier envelope, JSON and strict verdict all valid; negative `SCORE_MISMATCH` with `transcript_faithful` and `no_invented_error` failing | Usable evaluator output reached a functioning semantic gate but contained claims the verifier rejected as unfaithful/invented errors. `scores_calibrated` was not failing. |

Final HTTP 422 occurred before persistence. This is not evidence of a remaining score-type, verifier-schema, transport or score-calibration defect. The broad reason enum is less specific than the two failed check names. The exact disputed private claim remains unknown; no particular grammar, vocabulary or content mistake is inferred from these flags.

The current mapping was audited without changing it. `speaking_semantics.request()` validates the provider envelope and JSON before returning to `evaluate()`. Its invalid-envelope/JSON `ValueError` is mapped by `evaluation_diagnostics.failure()` at `EVALUATION_PROVIDER` to `PROVIDER_RESPONSE_INVALID`. Therefore the evaluation-level `provider_returned=false` does **not** prove that no SDK response arrived: that flag is set only after the request helper returns successfully. SDK transport exceptions follow the existing bounded unavailable path. No transport, timeout, output schema, token budget or retry adjustment is justified by attempt 1 alone.

## Issue and exact-evidence contract audit

The existing evaluator already said not to invent errors and allowed no-issue criteria. It did not explicitly separate an authentic quotation from proof of an actual error, or provide detailed category guidance for basic-but-correct language and global weaknesses. Four required criterion rows plus below-perfect rubric scores could still be misread as requiring four local correction bundles. This is a prompt ambiguity, not a requirement imposed by the parser.

For a non-null issue, the unchanged parser requires:

1. A nonempty issue string.
2. A nonempty exact contiguous original transcript fragment of at most 250 characters after outer trimming.
3. Nonempty correction and matching improved-example strings, plus required explanatory/tip text.
4. Exactly four unique criterion rows, matching integer breakdown scores, and the existing length/type/acoustic restrictions.

Those structural checks prove that a quote was uttered; they cannot prove the quoted language is erroneous. The independent semantic verifier must still establish that the claimed issue and correction are real and appropriate to the actual transcript/task/rubric. No lexical shortcut or forced semantic acceptance was added.

For `issue=null`, the parser requires `correction=null` and `improved_example=null`. **Evidence is allowed to be null or an exact positive transcript fragment.** It does not require evidence to be null in every no-issue row. Required `what_was_good`, `explanation` and `practice_tip` remain useful nonempty strings, with modest honest observations permitted. The new default instruction recommends all four nullable fields be null when no concrete error is defensible, explicitly preserving the existing optional positive-evidence allowance. Empty strings, false values and invented quotes remain invalid.

### Global weakness representation: no schema conflict

A genuine omission or global organization weakness need not be represented as a local `issue` correction bundle. Existing overall `feedback`, `improvements`, and useful criterion `explanation`/`practice_tip` can describe a supported global limitation while local issue/evidence/correction/example remain null. Scores can independently reflect the demonstrated limitation.

Two new route-level synthetic tests pass through the unchanged parser and a mocked accepting verifier: an explicitly required reason missing from the transcript, and task-required sequence reported out of order. Both retain null local correction fields and avoid attaching an arbitrary quote. Thus no parser/schema change is needed, and the stop condition about an unrepresentable global weakness was not encountered. Mock acceptance demonstrates representability and gating, not the real verifier's semantic accuracy.

## Implemented rules

- **Grammar:** simplicity, repetition, limited complexity, grammatical informal wording and valid alternative phrasing are not automatically errors. Do not rewrite acceptable English for sophistication.
- **Vocabulary:** incorrect/inappropriate word use can justify a grounded correction. Limited range or basic correct words can affect range scores or a practice tip without a fabricated word-misuse claim.
- **Organization:** describe supported global development/sequencing limitations honestly; do not turn an arbitrary local quote into an organization error.
- **Content:** an omission requires an actual public-task requirement and genuine absence in the authoritative transcript. Extra model-answer detail, hidden Teacher context, an ideal answer or CEFR expectation alone cannot create that requirement.
- **Praise and guidance:** strengths and current-performance claims remain observable and modest. Prospective guidance may be newly generated, while a correction requires a real issue. Invented praise cannot replace invented errors.
- **Scores:** below 100 does not imply a concrete correctable error. Existing independent criterion calibration remains unchanged.

## Targeted retry and preservation

`ERROR_EVIDENCE_CONTRACT` is appended to the evaluator's primary system instructions. `_semantic_repair()` now additionally appends a fixed `INVENTED_ERROR_REPAIR` whenever the validated functional handoff includes `no_invented_error`, regardless of the broad negative reason enum. Its marker is:

`ONLY_REPORT_ERRORS_DEMONSTRATED_BY_AUTHORITATIVE_TRANSCRIPT`

It requires rereading the original authoritative transcript, removing unsupported issues, distinguishing quote authenticity from error validity, using existing null/no-issue structure, preserving all four criteria, independent calibrated scores and honest strengths. No rejected candidate, transcript, task, identifier, exception, provider body or free-form verifier text is interpolated into the repair. It is selected through the functional rejection handoff, independently of the diagnostic sink.

`SCORE_CALIBRATION_REPAIR`, including `SCORES_MUST_MATCH_OBSERVED_TRANSCRIPT_PERFORMANCE`, all existing score contracts/bands/rubric, and the recent shared `FEEDBACK_FIELD_ROLE_CONTRACT` are unchanged. Existing reason-based score/faithfulness repair selection is retained; the new failed-check branch complements it rather than changing it.

All twelve verifier checks remain mandatory: `transcript_faithful`, `corrections_real`, `explanations_match`, `source_claims_supported`, `no_invented_error`, `no_acoustic_claim`, `improved_answer_relevant`, `improved_answer_consistent`, `cefr_suitable`, `scores_calibrated`, `praise_supported`, `english_suitable`. The complete semantic module is byte-for-byte unchanged in this task. Every negative check is tested to block persistence; none is automatically true.

The loop remains two evaluator attempts maximum, with no SDK retries, at most the existing verifier call per parsed candidate, evaluator 2,800-token budget/temperature 0.3, verifier 600-token budget, unchanged timeouts and server-computed total. A second candidate still needs valid independent verifier acceptance. Two failures still return safe failure without persistence. No partial-success bypass was added.

## Files changed in this task

Production:

- `backend/app/services/speaking_feedback.py`: two fixed contracts, one failed-check retry branch and one primary-system suffix. See `feedback-invented-production.patch` for the exact task delta; current anchors are lines 119, 136, 151 and 200.

Tests/support added:

- `backend/tests/test_speaking_invented_error.py`
- `backend/tests/feedback_invented_test_support.py`

Existing test/support files adjusted:

- `backend/tests/feedback_faithful_test_support.py`: chain the exact approved new source delta before older historical snapshot checks.
- `backend/tests/test_speaking_score_calibration.py`: exclude only the exact authorized evaluator policy suffix from historical prompt equality; all other request fields/budgets/results remain compared.
- `backend/tests/test_speaking_transcript_faithfulness.py`: normalize the exact approved subsequent delta for its historical AST comparison and reference the current runtime signature.
- `backend/tests/test_speaking_feedback_schema.py` and `backend/tests/test_writing_diagnostics.py`: reference the new expected evaluator runtime identity. All non-signature identity fields are unchanged; no Writing behavior changed.

Evidence added under `docs/`:

- This report; `feedback-invented-backend-check.py`; baseline, approved hashes, before-source snapshot, expected runtime identity, initial Git status, production patch and preservation JSON with prefix `feedback-invented-`.
- Separate `feedback-invented-*-tests.log` files for new, feedback, verifier, score, quote, faithfulness, evaluation, repeat, Speaking, Writing, Reading, Listening and full backend runs; compile and diff-check logs with the same prefix.

Historical manifests were not overwritten. Source normalization requires exact current approved SHA-256 and exact baseline snapshot SHA-256. New tests compare the raw current production inventory and exact AST delta, so historical adapters do not conceal broader changes. No rejection expectation was relaxed.

## Offline verification

All final runs passed with no failures or skips:

| Suite | Passed |
| --- | ---: |
| New invented-error tests | 22 |
| Speaking feedback (`test_speaking_feedback*.py`) | 61 |
| Speaking verifier (`test_speaking*verifier*.py`) | 88 |
| Speaking score | 35 |
| Speaking quote | 19 |
| Speaking transcript faithfulness | 14 |
| Speaking evaluation | 11 |
| Speaking repeat generation | 13 |
| Full Speaking, including practice-leave regressions | 591 |
| Writing focused | 91 |
| Reading focused | 179 |
| Listening focused | 205 |
| Full backend | 1,344 |

Focused suites overlap and are not added to the full backend total. New coverage includes acceptable simple grammar/basic vocabulary, real grammar and word misuse, all-null and optional positive-evidence rows, exact quotes with invented style errors, genuine task omissions versus extra model-answer content, global organization, unsupported praise, every negative reason triggering the invented-error repair when its check fails, disabled/broken sinks, privacy-safe fixed repair, all twelve negative gates, invalid second verdict, and the real-shaped invalid-provider-output then semantic-rejection sequence. It also proves before/after request/result equivalence except for the explicit evaluator policy suffix and verifies exact production/AST preservation.

Python compile and `git diff --check` pass. Git emits existing line-ending conversion warnings, with no whitespace errors. Production preservation: **177 files inventoried, exactly one changed, 176 byte-identical**. Reading/Writing/Listening, Speaking generation/source/viability/tasks/retry planning/start-new/no-Resume/recording/STT/media/transcript authority, frontend, Supabase/Auth/PDF and migrations remain unchanged. Frontend/TypeScript/build were not rerun because this task freezes frontend and requests backend-only regression; their passing status is not newly claimed.

The first sandboxed Python launch stalled and was stopped before producing test results; the successful offline runs used the same HTTP-blocked runner outside the sandbox. No partial/failed run is counted as a pass.

## Limits and one controlled manual retry

The exact private disputed issue remains unknown. Prompt hardening addresses the confirmed failure class but does not guarantee real evaluator compliance or verifier agreement. Mocked semantic decisions verify contracts, budgets, parsing and fail-closed behavior; they are not evidence that a real model recognizes every acceptable sentence or invented error. Attempt 1 may recur as an independent invalid-output event. No real acceptance test was performed here.

Exactly **ONE operator Retry Evaluation** is authorized on the **same existing owned/transcribed Speaking session**, retaining its original server transcript and receipt. No new generation, recording or transcription is authorized by this procedure.

1. Ensure the running backend loads the updated `speaking_feedback.py`, preserving the existing session and receipt. If the original Retry Evaluation/session is unavailable, stop and report that; do not create a replacement fixture.
2. If needed, restart using the existing command from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click **Retry Evaluation once**. Confirm one POST `/api/ai/evaluate` for the original owned/transcribed session, with no exercise-generation or transcription request. Allow only the existing two-attempt internal flow.
4. On HTTP 200, confirm normal Result loading, four unique criteria, matching integer row/breakdown scores and the server-computed total. Review aggregate observations about grounded claims, honest no-issue rows and distinct model guidance.
5. On failure, retain only safe attempt/stage/category flags, fixed verifier reason/check names, parse/verifier status, persistence flags and HTTP outcome. Do not share transcript/task/source/feedback text, quotations, corrections/examples, identifiers, provider bodies/reasoning, exceptions, credentials, headers or tokens. Do not infer an exact private error from the enum alone.
6. Stop after this single submission regardless of outcome. No additional evaluation retry, generation, recording, transcription, live fixture mutation, migration, deployment, commit or push is included.

SPEAKING FEEDBACK INVENTED-ERROR FIX COMPLETE — ONE REAL EVALUATION RETRY AUTHORIZED
