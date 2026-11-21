# Writing evaluator contract repair

## Baseline and confirmed failure

Branch `backup/reading-phase16f-stable`; HEAD `258e73b`. All existing uncommitted stabilization, Speaking, Writing diagnostics, Listening concurrency and frontend work was preserved. No reset, real provider call, live submission/database mutation, migration, commit, push or deployment was performed.

The operator's real trace confirms two returned evaluator responses that failed local validation: attempt one `WRITING_CRITERIA_MISSING`, attempt two `WRITING_TEXT_INVALID`, then WRITING_FEEDBACK_PARSE / HTTP 422 without reaching persistence. Generation, ownership, task loading and provider transport were not the failed boundaries.

The first category means `criteria_reviews` was absent/not a list or its length was not four; it does not reveal whether the actual response had three rows, five rows, null or another invalid shape. The second means a text helper rejected a value; its exact field/value remains unknown. No private answer/provider output was inspected or guessed.

## Confirmed contract gaps and repair

The prior descriptive schema showed **one** generic criterion object inside an array. The surrounding instruction requested each criterion, but did not make array length, uniqueness, exclusions and every required textual field as explicit as the parser. Strength/improvement item descriptors did not clearly distinguish an empty array from an empty string item, and required versus nullable text constraints were incomplete. The second attempt received only a generic validation reminder.

New Writing-specific constants in `backend/app/services/openai_service.py` define the schema, criteria/text/grounding instructions and fixed repairs. They are used only when `_evaluate_productive(..., speaking=False)` runs. The legacy `speaking=True` prompt/schema path remains identical, and the current independent Speaking evaluator is unchanged.

### Exactly four unique criteria

The descriptive schema now contains four explicit row descriptors with literal names: **content, grammar, vocabulary, organization**. The system instruction requires a JSON array of exactly four objects, every name once, with no duplicates, missing/extra rows or unknown names. `score_breakdown` has exactly the same four keys and each row's score must copy the matching breakdown integer.

The unchanged parser still accepts any ordering of those four unique criteria. It still rejects three/five/non-array/missing reviews, duplicate or unknown criteria and score mismatches. Provider instructions do not substitute for those checks.

### Writing text/null/list rules

| Field | Provider contract aligned with existing parser |
| --- | --- |
| `feedback` | Required non-empty string |
| `strengths`, `improvements` | JSON arrays of 0–8 non-empty strings; no items means `[]`, never `[""]`, null or a string |
| `what_was_good`, `explanation`, `practice_tip` | Useful required non-empty strings on every row |
| `issue`, `evidence_from_student_answer`, `correction`, `improved_example` | Non-empty strings or JSON null; never an empty-string null substitute |
| `improved_version` | Optional; null/missing remains accepted. If text is supplied, it must be non-empty and preserve original content/meaning |

Every text value remains subject to the existing **1500 raw-character ceiling** and non-whitespace requirement. Evidence additionally remains an exact original-answer substring of at most **250 trimmed characters**. Writing does not adopt Speaking's four-item/500-character limits or its required <=900-character model answer. Tests preserve Writing's eight-item lists, 1500-character text and optional/longer model-answer behavior.

There is no parser relaxation, type coercion, malformed-item filtering or conversion of empty strings to null. Missing/invalid fields still fail closed.

### Genuine issues and grounded corrections

For `issue=null`, correction and improved_example must both be null; evidence may be null or an exact positive answer fragment. The row still needs honest useful what_was_good, explanation and practice_tip. No weakness or praise is invented merely to populate fields.

For a genuine issue, evidence must copy one contiguous original Student-answer fragment verbatim, preserving grammar, case, punctuation, apostrophes and internal whitespace. Corrected wording belongs only in correction and its matching example. Explanation must describe the edit, and the tip must relate to it. Numbers, negation, factual/intended meaning and original content must be preserved; acceptable language is not rewritten merely for style.

`parse_corrective_feedback`, `related_correction`, exact evidence membership, number/negation checks, lexical content preservation and improved-version content checks are **unchanged**. Corrected or paraphrased text used as evidence is still rejected. Existing relationship/factual/explanation/content failures remain rejected.

## Bounded targeted second attempt

The existing Writing diagnostic mapping identifies the fixed local category, without relying on opt-in trace state:

- `WRITING_CRITERIA_MISSING` selects `CRITERIA_REVIEWS_MUST_CONTAIN_EXACTLY_FOUR_UNIQUE_ROWS` plus the exact-four and text contracts.
- `WRITING_TEXT_INVALID` selects `TEXT_FIELDS_MUST_MATCH_SCHEMA` plus the text and exact-four contracts.

The existing generic retry message follows the fixed repair. Unknown/other validation categories retain their previous generic retry; arbitrary provider errors do not gain retries. Rejected output, Student answer, evidence, exception text and hidden reasoning are not appended. The original question/answer remain only in their normal input message. Repair selection works even when diagnostics are disabled.

Maximum evaluator attempts remains **two**; no third attempt, SDK retry or transport retry was added. Client `max_retries=0`, timeout 60, model, JSON-object response format, `max_tokens=2500` and temperature 0.3 remain unchanged. Writing's top-level integer score continues to be returned as before, not replaced by Speaking's average. All scores still reject floats, strings, percentages, booleans and null and require integers 0–100 with exact row/breakdown matching.

## Files and preservation

**Only `backend/app/services/openai_service.py` changed in production.** It adds Writing constants, selects the new descriptive schema/instructions only for Writing and prepends a fixed category-based repair to the existing retry message.

All 177 production files were hashed before editing and remain in the final inventory. Exactly that one existing file changed, with no unexpected additions/removals/changes. `learning_review.py`, `grounding.py`, Writing diagnostics, evaluation routes/persistence, Speaking feedback/STT/lifecycle/recorder/Result/History/no-Resume, Reading, Listening generation/TTS/concurrency, frontend, Auth, Supabase, PDF and migrations are unchanged. Speaking repeat-generation was not investigated or changed. No Migration010 was created.

All other service function/class behavior remains outside the modified productive contract path; independent function AST checks and a before/after legacy Speaking request comparison pass. Current Speaking runtime identity remains unchanged. Writing diagnostic stages, attempt flags/categories, privacy and output sink are preserved byte-for-byte.

Tests/support: new `backend/tests/test_writing_contract.py` and `backend/tests/writing_contract_test_support.py`; updated `writing_diag_test_support.py` and `test_writing_diagnostics.py`. Historical diagnostic/hash/AST checks normalize only the exact approved contract delta to verified task-start bytes; earlier baselines were not overwritten. The earlier pre/post request comparison now explicitly permits the authorized system-contract change while retaining exact provider-setting, user-input, unrelated retry and output/error assertions. New tests independently validate the live current contract, two targeted repairs and production scope.

## Offline checks

Providers/storage mocked and real HTTP transports blocked. Existing TTS test defaults are applied only in runner memory. Counts overlap and must not be summed.

| Check | Result |
| --- | --- |
| New Writing contract tests | 18 passed |
| Writing evaluator/contract/diagnostic tests | 39 passed |
| Shared learning_review/review tests | 18 passed |
| Grounding/related_correction branches | Covered by new contract and existing diagnostic/shared-review tests |
| Speaking focused | 513 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,214 passed |
| Python compile | Passed |
| git diff --check | Passed |
| Production hashes | 177 files; only openai_service.py changed |
| Frontend / TypeScript / build | Not rerun: frontend unchanged; not requested |
| Real provider / live submission | Not performed |

New tests cover exact-four/permuted unique rows, missing/non-array/three/five reviews, duplicate/unknown criteria, row score mismatch, empty lists and malformed items, all required/nullable text fields, genuine grounded issues, honest no-issue rows, corrected/paraphrased evidence rejection, current optional improved-version/length/list semantics, strict score types, unchanged Writing total, preserved correction relation/fact/explanation/content checks, both fixed repairs, no third attempt, safe repeated 422/no persistence, valid second response persisted once to the same owned session, diagnostic privacy/disablement and unchanged legacy Speaking input.

All executed suites passed, with no failures or skipped tests. Real acceptance remains unexecuted.

Evidence: `writing-contract-focused-run.txt`, `writing-contract-writing-run.txt`, `writing-contract-review-run.txt`, `writing-contract-speaking-run.txt`, `writing-contract-reading-run.txt`, `writing-contract-listening-run.txt`, `writing-contract-backend-run.txt`, `writing-contract-compile-run.txt`, `writing-contract-diff-run.txt`, `writing-contract-preservation.json`, task-start baseline/source snapshot and approved hashes.

## Remaining limits and one manual retry

This repairs the provider contract for the two observed local failures; it does not guarantee future provider compliance. The exact real criteria shape and text field remain unknown. Other strict lexical grounding, quote, score, JSON or text failures can still return the safe 422. No validation rule was weakened to force acceptance. The existing diagnostic WRITING_SUCCESS stage means evaluator success; Writing's generic persistence flags remain uninstrumented, so use the HTTP/Result outcome for route completion.

**Exactly one real Submit Answer retry on the SAME existing owned Writing session and unchanged answer is authorized for the operator. This task performs none.** One endpoint request can make at most the existing two evaluator calls.

1. Ensure the updated backend is loaded, with existing opt-in evaluation diagnostics enabled in development/test if category evidence is needed. Keep the current failed Writing page and original answer intact. Do not refresh/leave, regenerate, start new practice, change the answer or manufacture a replacement session. If that page/answer/session is no longer available, stop and report it.
2. From `backend/`, the existing development command can scope reloads to application code; no startup configuration was changed:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click **Submit Answer** once. Confirm one POST `/api/ai/evaluate`, no new generation request and the same existing session/answer. Do not click again or share request bodies/headers.
4. On success, confirm HTTP 200 and normal Result loading, with four unique criterion rows, matching integer breakdown scores, grounded original evidence separated from corrections and honest null no-issue corrections/examples. Report only aggregate observations.
5. On failure, retain only safe stage/category/attempt flags and HTTP outcome from the existing diagnostic sink. Do not share the answer, feedback, quote, correction, improved version, provider body, prompt, credentials or user/session/material identifiers. An invalid second response must still fail closed without persistence; do not attempt a third evaluation.
6. Stop after this single attempt regardless of outcome. No additional retry, fixture/data change, migration, deployment, commit or unrelated Speaking fix is authorized by this procedure.

WRITING EVALUATION CONTRACT FIX COMPLETE — ONE REAL WRITING RETRY AUTHORIZED
