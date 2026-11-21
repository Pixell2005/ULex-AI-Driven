# Speaking feedback semantic-verdict diagnostics

## Baseline and latest real evidence

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73b`. All prior uncommitted stabilization work is retained; no reset was performed. The task starts from the working tree after the repeat-generation fix. Baseline hashes and original sources are saved in `feedback-verdict-diag-baseline.json` and `feedback-verdict-diag-before-*.txt`.

Operator evidence reports successful fresh Speaking generation, recording, STT and feedback parsing. Both evaluation attempts then received structurally valid negative feedback-verifier verdicts: provider returned, envelope/JSON/verdict valid, `semantic_accepted=false`, category `FEEDBACK_VERIFIER_REJECTED`. Final HTTP status was 422; persistence was not reached.

The actual negative reason/checks were not recorded. This task does not infer the reason or inspect private transcripts, feedback, source material or provider output. It adds safe observation only, not a correction to evaluation semantics. No real provider call, evaluation, live database mutation, migration, commit, push or deployment was performed.

## Existing verifier contract

The unchanged `FEEDBACK_CHECKS` are:

```text
transcript_faithful
corrections_real
explanations_match
source_claims_supported
no_invented_error
no_acoustic_claim
improved_answer_relevant
improved_answer_consistent
cefr_suitable
scores_calibrated
praise_supported
english_suitable
```

The unchanged `REASONS` are:

```text
ACCEPTED
UNGROUNDED
NON_ENGLISH
CEFR_MISMATCH
NOT_PRODUCTIVE
UNANSWERABLE
UNSUPPORTED_FACT
INVENTED_ERROR
INVALID_CORRECTION
ACOUSTIC_CLAIM
IRRELEVANT_EXAMPLE
SCORE_MISMATCH
UNSUPPORTED_PRAISE
UNCERTAIN
```

Strict schema/verdict parsing still requires exactly the existing keys, integer candidate index 0, actual JSON booleans, an existing reason enum and consistent accepted/rejected status. All checks true requires `ACCEPTED`; a negative verdict requires a negative reason and at least one false check. Nothing is repaired or coerced.

## Confirmed gap and observational hook

Task verification already records a fixed reason and failed-check names. Feedback verification recorded validity flags, while the feedback evaluator recorded only the aggregate rejection category. Consequently, a valid semantic rejection was distinguishable from schema/transport failure, but its actual branch remained unknown.

Added one hook in `_verify()` **after successful verdict parsing and the existing `verifier_verdict_valid=True` observation**, guarded by:

```python
if kind == 'feedback' and not result:
    evaluation_diag.feedback_rejection(
        data['reason_code'], [key for key in checks if not data[key]]
    )
```

The helper records only:

- `feedback_verifier_reason_code`: one existing negative reason enum.
- `feedback_verifier_failed_checks`: a list of 1–12 unique existing feedback-check names, ordered by `FEEDBACK_CHECKS`.

Accepted verdicts and malformed/inconsistent verdicts do not invoke the hook. No new semantic reason is manufactured for transport, envelope, JSON, schema, verdict-consistency or internal failures. Their existing categories/statuses remain unchanged.

## Safe metadata and attempt isolation

`evaluation_diagnostics.feedback_rejection()` reads the existing verifier constants through a local import, avoiding a module initialization cycle and duplicate enum definitions. It rejects unknown/non-string reasons, `ACCEPTED`, malformed/empty/oversized lists, duplicate names, non-string entries and unknown check names. It does not accept arbitrary content fields or serialize input/exception messages.

Validated metadata is copied to the current attempt and the top-level trace. Lists are copied independently, so input or latest-attempt list mutation cannot alter an earlier attempt record.

When `observe(attempt=...)` creates a new attempt, it removes the two top-level fields. Earlier attempt records retain their own values; a newly accepted or schema-invalid second attempt has neither field. These two top-level fields therefore describe only a negative verdict from the latest attempt. Existing unrelated top-level category/flag behavior is not redesigned.

Illustrative fixed metadata only:

```json
{
  "category": "FEEDBACK_VERIFIER_REJECTED",
  "feedback_verifier_reason_code": "INVALID_CORRECTION",
  "feedback_verifier_failed_checks": ["corrections_real", "explanations_match"]
}
```

The helper and existing diagnostic writer fail safely if diagnostic state or the sink is unavailable. Existing opt-in development/test gating and trace sink are reused. No new sink, endpoint, configuration or private capture was added.

## Privacy

Only fixed enum/check names are added. The hook receives no transcript, feedback text, strengths, improvements, criterion prose, issue, quote/evidence, correction, explanation, improved answer, source, task/prompt, provider body, user/session/material identifier, header, credential, exception message or reasoning.

Tests reject unknown/private sentinel values and verify that real-route traces contain none of the synthetic transcript/source/task/feedback/example text or identifiers. Every invalid schema test lacks semantic reason metadata. Diagnostics-disabled and broken-sink cases retain the same functional outcome.

## Production scope and behavior preservation

Only these production files changed:

1. `backend/app/services/speaking_semantics.py`: the guarded observation hook.
2. `backend/app/core/evaluation_diagnostics.py`: the allowlisted helper and clearing of its two latest-attempt fields.

`speaking_feedback.py` is byte-identical. No evaluator/verifier prompt, policy, score rule, quote/text contract, response format, parser, reason/check enum, verdict acceptance rule, provider setting, attempt limit or generic retry instruction changed. A valid rejection still returns false and uses the same existing second-attempt path. No verifier-specific repair was added.

The entire semantic module AST is identical to baseline after removing the exact new observation hook. This includes the recent `SELF_CONTAINED` policy, task-only rejection collector and every generation-verifier rule. Direct before/after tests compare complete feedback-verifier provider request arguments, accepted/rejected booleans and invalid-schema error classifications; they match.

Existing generation/source viability/task-mode retry planning, start-new/no-Resume/abandonment, recording/media/STT/transcript authority, Result/History/Progress, Writing, Reading, Listening/TTS, frontend, Supabase/Auth/PDF and migrations are unchanged. The 177-file production comparison confirms the intended two-file delta and **175 byte-identical files**. The existing diagnostic `failure()`, sink and route decorator functions are AST-identical.

Evidence: `feedback-verdict-diag-preservation.json`, `feedback-verdict-diag-production.patch`, exact baseline/source snapshots and approved hashes. Earlier approved manifests were not overwritten.

Test/support files:

- Added `backend/tests/test_speaking_feedback_verdict_diagnostics.py`.
- Added `backend/tests/feedback_verdict_diag_test_support.py`.
- Updated `backend/tests/speaking_repeat_test_support.py` to normalize only this exact observational delta for historical scopes.
- Updated the scope-only hash comparison in `backend/tests/test_speaking_repeat.py` to use that adapter. Its generation behavior tests are unchanged.

Normalization checks both exact current approved hashes and original task-baseline hashes. It does not permit arbitrary future changes or relax functional expectations.

## Mock-only validation

The 16 new tests cover accepted/no-rejection-metadata behavior; exact single/multiple failed checks; every existing negative reason, including `UNSUPPORTED_PRAISE`, `SCORE_MISMATCH` and `UNCERTAIN`; two differently rejected attempts; rejected then accepted; invalid schema/verdict without invented reasons; disabled/broken diagnostics; copied lists; unknown/malformed/private metadata rejection; unchanged requests/booleans/errors; safe HTTP 422 without persistence after two rejections; normal HTTP 200/persistence after a valid second response; privacy; AST and production scope.

All provider and database operations are mocked. The runner additionally blocks actual synchronous/asynchronous httpx transport. No real evaluation was performed.

| Check | Final result |
| --- | --- |
| New feedback-verdict diagnostics | 16 passed |
| Speaking feedback-focused tests | 61 passed |
| Speaking evaluation-focused tests | 11 passed |
| Speaking semantic-verifier-focused tests | 71 passed |
| Full Speaking focused | 542 passed |
| Writing focused | 91 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,295 passed |
| Python compile | Passed |
| git diff --check | Passed; existing line-ending warnings only |
| Production preservation hashes | Passed: intended two files only |
| Frontend / TypeScript / production build | Not rerun: frozen and not requested |
| Live evaluation / mutation | Not performed |

Focused counts overlap the full suite and must not be added together. Evidence uses the `feedback-verdict-diag-` prefix: offline runner; focused, feedback, evaluation, verifier, Speaking, Writing, Reading, Listening and backend logs; compile/diff logs; baseline/source snapshots; approved hashes; production patch and preservation JSON.

## Remaining unknown and one controlled manual retry

The actual real rejection reason and false checks remain unknown until the next controlled capture. The new metadata describes the verifier's fixed verdict; it is not hidden reasoning or independent proof that a correction/score was wrong. This task does not claim the real evaluation failure is fixed and intentionally adds no targeted repair yet. Genuine invalid feedback still fails closed after the existing two attempts; malformed/unavailable verifiers retain their existing failure behavior. Listening TTS remains a separate issue.

All final offline suites passed with no failures or skips. Exactly **ONE Retry Evaluation** on the **same existing owned, already-transcribed Speaking session** is authorized solely to capture `feedback_verifier_reason_code` and `feedback_verifier_failed_checks`. None was performed here. No new generation, recording or transcription is required or authorized by this procedure.

1. Ensure the updated backend is loaded with the existing opt-in evaluation diagnostics enabled in development/test. Preserve the existing transcribed Speaking session and server transcript. Do not start a new practice, generate, record again, retranscribe or replace/edit transcript text. If that session/retry UI is unavailable, stop and report it rather than manufacture a fixture.
2. If a backend restart is needed, from `backend/` use the existing scoped command:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click the existing **Retry Evaluation** once. Confirm one POST `/api/ai/evaluate`, using the same owned session and existing transcription authority. There must be no exercise-generation or transcription request. Do not click again.
4. Capture per attempt only the safe attempt number, stage, aggregate category, verifier/parse/accepted flags, the two new metadata fields and HTTP outcome. A valid negative verdict should show its fixed reason and exact false-check names; an accepted or structurally invalid attempt should have no new rejection metadata. Use per-attempt records rather than infer an earlier reason from the latest top-level fields.
5. On success, report HTTP 200/normal Result loading in aggregate and stop. On failure, report only safe metadata/status; two valid negative verdicts must still return safe 422 without persistence. Do not paste transcript/feedback/source/task text, quotes, corrections, model answer, provider body, identifiers, credentials, headers, exception text or reasoning.
6. Stop after this one evaluation submission regardless of outcome. The existing request can make at most two evaluation/verifier pairs. No additional retry, generation, recording, transcription, live fixture mutation, migration, deployment, commit, push or new targeted repair is included.

SPEAKING FEEDBACK VERIFIER DIAGNOSTICS COMPLETE — ONE REAL EVALUATION RETRY AUTHORIZED
