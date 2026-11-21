# Speaking feedback verifier strict-schema fix

## 1. Baseline and confirmed real failure

Branch `backup/reading-phase16f-stable`, HEAD `258e73b`. Existing uncommitted stabilization and temporary identity tooling are preserved. No real evaluation, generation, STT, verifier request, live endpoint check, database mutation, migration, commit, push or deployment was performed.

User-supplied safe trace `647a9b7e-55cb-4b60-badf-764bd91c8d7d`: first evaluator attempt returned and passed feedback parsing. At `FEEDBACK_VERIFY`, verifier return/envelope/JSON/verdict-reached flags were true, but verdict-valid was false; category `FEEDBACK_VERIFIER_SCHEMA_INVALID`, HTTP 502, persistence not reached. B1 and a null SELF_CONTAINED context are valid. The exact malformed field/value is **unknown** from that metadata; this report does not infer it.

## 2. Exact current local contract

Exactly **14 keys**, no additional keys:

- `candidate_index`: strict Python integer equal to 0; string `"0"`, float `0.0`, boolean, null and integer 1 are rejected.
- Twelve strict boolean checks, unchanged:
  1. `transcript_faithful`
  2. `corrections_real`
  3. `explanations_match`
  4. `source_claims_supported`
  5. `no_invented_error`
  6. `no_acoustic_claim`
  7. `improved_answer_relevant`
  8. `improved_answer_consistent`
  9. `cefr_suitable`
  10. `scores_calibrated`
  11. `praise_supported`
  12. `english_suitable`
- `reason_code`: strict string in the existing 14-value enum: `ACCEPTED`, `UNGROUNDED`, `NON_ENGLISH`, `CEFR_MISMATCH`, `NOT_PRODUCTIVE`, `UNANSWERABLE`, `UNSUPPORTED_FACT`, `INVENTED_ERROR`, `INVALID_CORRECTION`, `ACOUSTIC_CLAIM`, `IRRELEVANT_EXAMPLE`, `SCORE_MISMATCH`, `UNSUPPORTED_PRAISE`, `UNCERTAIN`.

All twelve checks are true **iff** reason is `ACCEPTED`. All true with a negative reason, or any false with `ACCEPTED`, is an invalid verdict. A well-formed negative verdict returns false and retains the existing bounded evaluation retry/422 behavior. Malformed verdicts remain unavailable/502; they never reach persistence.

## 3. Task versus feedback contract and design cause

Both use `speaking_semantics.request`, the same configured model and the installed AsyncOpenAI chat-completions path. Before this task, task verification selected `task_response_format()` with strict JSON Schema; feedback verification selected JSON object mode. JSON object mode cannot enforce this exact field/type/enum contract. That provider/local contract gap is confirmed in code and permits the observed class of schema drift. It does not establish which individual field failed in the real response.

After this task:

| Call | Response format |
| --- | --- |
| Task verifier | Existing dedicated strict `ulex_speaking_task_verdict`, unchanged |
| Feedback verifier | New dedicated strict `ulex_speaking_feedback_verdict` |
| First evaluator / generation | Existing JSON object mode, unchanged |

## 4. Strict provider schema

`feedback_response_format()` derives properties and required fields directly from the existing `FEEDBACK_CHECKS` and `REASONS` constants, separately from the task schema:

```python
properties = {
    'candidate_index': {'type': 'integer', 'enum': [0]},
    **{key: {'type': 'boolean'} for key in FEEDBACK_CHECKS},
    'reason_code': {'type': 'string', 'enum': list(REASONS)},
}
schema = {
    'type': 'object', 'properties': properties,
    'required': list(properties), 'additionalProperties': False,
}
response_format = {
    'type': 'json_schema',
    'json_schema': {
        'name': 'ulex_speaking_feedback_verdict',
        'strict': True, 'schema': schema,
    },
}
```

No nullable fields, aliases, free-text explanations or alternative enum. Full generated provider schemas are in `speaking-feedback-schema-sdk-contract.json`. The existing task schema already uses integer `enum: [0]`; the feedback schema uses the same construction. Boolean/reason consistency remains locally enforced, not delegated to the schema.

## 5. Local authority and safe subcategories

Every existing local key/type/index/enum and consistency predicate remains intact. Strict JSON parsing, refusal/truncation/envelope handling, transport classification, internal failures and the six boundary flags remain intact. Scores, transcript authority, source/context, first-provider prompt/parser, pending recovery, receipt/hash checks and deterministic total are unchanged.

Broad `FEEDBACK_VERIFIER_SCHEMA_INVALID` remains the functional exception/trace category. A new allowlisted `schema_failure` field in the attempt and top-level trace distinguishes actual existing branches:

| Branch | Fixed `schema_failure` |
| --- | --- |
| Object/exact key set | `FEEDBACK_VERIFIER_KEYS_INVALID` |
| Integer index exactly 0 | `FEEDBACK_VERIFIER_INDEX_INVALID` |
| Strict boolean check type | `FEEDBACK_VERIFIER_CHECK_TYPE_INVALID` |
| String reason enum | `FEEDBACK_VERIFIER_REASON_INVALID` |

No actual key, check name, rejected value, reason text, provider body or learner content is recorded. Unknown subcategory values are discarded. Both inconsistent-verdict branches retain `FEEDBACK_VERIFIER_VERDICT_INVALID`, not a schema subcategory. All six existing broad verifier categories and all six boundary flags are preserved.

## 6. Installed SDK proof

Installed OpenAI SDK: **1.57.4**; configured model path: **gpt-4o-mini**. `SDKCompatibilityTests.test_installed_sdk_serializes_feedback_format_without_network` invokes the actual `AsyncOpenAI.chat.completions.create` path via `verify`/`request`, using `httpx.MockTransport`, an offline placeholder key and an offline.invalid base URL. The handler decodes the serialized HTTP request and asserts its complete response format equals the dedicated strict schema, with 600 tokens and temperature 0. Separate schema tests assert all 14 required fields, all 12 boolean properties, exact index enum, exact reason enum and additionalProperties=false. No network or credential disclosure occurs.

This proves installed SDK serialization and request routing. It is not a live claim that a provider returned valid schema or accepted this particular request; that requires the controlled retry.

## 7. Runtime identity impact

The temporary identity implementation is preserved unchanged. Its function list hashes the learning-review parser/exception, feedback parser/evaluator and diagnostic `failure`, plus existing category maps. It does **not** hash `speaking_semantics.request`, `verdict` or the schema builder, nor `evaluation_diagnostics.observe`. Existing hashed functions/maps were not changed here.

Expected score-path identity therefore remains **`656f96035d5ff4a597979f08`**, confirmed by the offline helper and identity tests; `speaking-feedback-schema-identity-expected.json` records it. This signature alone does **not** certify that the new verifier format is loaded. Do not mistake an unchanged signature for verifier deployment proof. A clean backend shutdown/restart from the explicit current checkout is required before the next retry, followed by the existing identity check. No live identity GET was performed in this offline-only task.

## 8. Exact production scope

Only these existing production files changed:

1. `backend/app/services/speaking_semantics.py`: dedicated strict feedback format, selection for feedback-verifier calls only, fixed branch detail observation.
2. `backend/app/core/evaluation_diagnostics.py`: fixed subcategory allowlist and field filtering.

No frontend, route, evaluator, learning-review parser, source selector, recorder, STT, recovery or identity code change. No Reading/Listening/Writing behavior change. Entry hashes are in `speaking-feedback-schema-baseline.json`; preservation checks compare all other existing production files.

New tests: `backend/tests/test_speaking_feedback_schema.py`. Existing tests changed only for the intended format/scope: `test_speaking_feedback_verifier.py` now expects strict feedback format in route and SDK tests; `test_speaking_verifier_hardening.py` freezes every historical request field except the intentional format change; `test_speaking_score_contract.py` acknowledges the verifier file in its preservation allowlist. Task-specific helpers/logs/JSON evidence use `speaking-feedback-schema-`; this report is the additional Markdown artifact.

## 9. Tests and full regression

New tests cover exact schema, every existing reason code, missing/extra keys, all invalid index representations, string/numeric/null booleans, unknown reason, both consistency failures, privacy filtering, well-formed semantic rejection, valid same-session persistence once and completed duplicate recovery with no second provider/verifier call. Success checks require the ordered provider-return/parse/verify/persistence/success stages and prove the first evaluator remains JSON object mode.

| Check | Final result |
| --- | --- |
| New strict-feedback-schema tests | PASS: 12 |
| Complete focused Speaking | PASS: 427 |
| Full backend | PASS: 1,019 |
| Full frontend | PASS: 410 tests / 32 files |
| Installed SDK MockTransport serialization | PASS, included in focused/full suites |
| Runtime identity tests | PASS, included in focused/full suites |
| TypeScript | PASS |
| Python compile | PASS |
| Vite production build | PASS; existing >500 kB chunk warning |
| `git diff --check` | PASS |
| Production preservation | PASS: exactly the two listed production files changed |

The totals are not additive. Focused/full suites include score-runtime, score-contract, feedback-contract, verifier-boundary, evaluation-422, pending recovery, S1/S2/S3/S4, material-wide variety, visible-context, task diagnostics and temporary identity checks. Logs use `speaking-feedback-schema-*-run.txt`; the production comparison is `speaking-feedback-schema-preservation.json`. No live boundaries or paid providers were exercised.

An intermediate focused run retained the historical JSON object expectation already loaded in that test process; the rerun uses the updated assertion that allows only response-format change and freezes all other request fields. This is not an acceptance-logic relaxation.

## 10. Migration and remaining limits

No migration is required or created; no Migration 010, live data change, commit, push or deployment. Exact historical schema defect remains unknown. Strict schema prevents structural drift where honored, but cannot guarantee semantic acceptance; local fail-closed checks remain authoritative. Real provider behavior is intentionally untested here. The temporary diagnostic must still be removed or intentionally adopted before the final Speaking commit.

## 11. Manual procedure and controlled retry

Final regressions passed. Exactly **ONE** manual controlled Retry Evaluation on the same recovered/transcribed session is authorized, subject to this restart/check sequence:

1. Ctrl+C the current backend; wait for worker/reloader shutdown.
2. Confirm port 8000 is no longer listening. If occupied, identify the owner; do not blindly kill Python processes.
3. Start from the current checkout:

```powershell
Set-Location -LiteralPath 'D:\daniel\Semester 7\Skripsi 2\ULex\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --app-dir "D:\daniel\Semester 7\Skripsi 2\ULex\backend" `
  --reload `
  --reload-dir "D:\daniel\Semester 7\Skripsi 2\ULex\backend\app" `
  --host 0.0.0.0 `
  --port 8000
```

4. In a separate terminal, run only the safe identity request and compare with the helper:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8000/api/dev/speaking-runtime-identity'
# Run the offline helper from backend:
.\.venv\Scripts\python.exe ..\docs\speaking-worker-identity-expected.py
```

Require exact metadata/signature match and all three flags true. Stop on mismatch or unavailable endpoint; do not retry evaluation. The clean restart, not the unchanged score-only signature, is the step that loads the new verifier code.
5. With the existing Student session and saved transcript, perform **one** Retry Evaluation. Do not regenerate or re-record. Preserve request ID, HTTP status, safe category/subcategory, boundary flags and persistence booleans. Do not share transcript, feedback, provider body, tokens or credentials. No real retry was performed by this task.

SPEAKING FEEDBACK VERIFIER SCHEMA FIX COMPLETE — ONE CONTROLLED RETRY AUTHORIZED
