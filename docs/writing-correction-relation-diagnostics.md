# Writing correction relationship: safe branch diagnostics

## Baseline and current evidence

- Branch: `backup/reading-phase16f-stable`.
- HEAD: `258e73b`.
- Baseline includes all prior uncommitted work, including the Writing provider-contract and bounded morphology changes. No reset was performed.
- Operator evidence after the morphology fix still reports `WRITING_CORRECTION_RELATION_INVALID` on both returned provider attempts, HTTP 422, persistence not reached. The real failing condition is still unknown. The morphology limitation is **not proven to explain that real failure**.
- This task adds observation only. No private provider output, Student answer or live session content was inspected or reconstructed. No real retry, provider call, live database mutation, migration, commit, push or deployment was performed.

Task-start evidence: `writing-branch-baseline.json`, `writing-branch-before-grounding.py.txt` and `writing-branch-before-writing_evaluation_diagnostics.py.txt`.

## Branch-specific labels

The original aggregate relationship condition is split into four tests in exactly the same left-to-right short-circuit order:

| First failed existing condition | Fixed internal label |
| --- | --- |
| `fragment.strip().casefold() == correction.strip().casefold()` | `WRITING_CORRECTION_UNCHANGED` |
| `not before` | `WRITING_EVIDENCE_TERMS_EMPTY` |
| `before != after and not _minimal_verb_edit(fragment, correction)` | `WRITING_CORRECTION_CONTENT_MISMATCH` |
| `not after <= terms(example)` | `WRITING_EXAMPLE_MISSING_CORRECTED_CONTENT` |

`before` and `after` are still computed by the existing `terms()` calls. No relationship expression, morphology allowance, ignored words, aliases, tokenization, example coverage, number/negation sequence check or explanation check was changed.

When multiple conditions would fail, only the first reached label is reported, matching the old short-circuit behavior. This is not a list of every defect in the response. Number/negation failures can still encounter an earlier content mismatch, as before; the separate fact category remains in use when execution reaches that existing fact check.

## Typed error and compatibility

Added `CorrectionRelationInvalid(ValueError)` in `grounding.py`. Its only instance metadata is `category`, restricted to the four fixed labels. Unknown, non-string or private category input is refused with a fixed generic error; it is never echoed.

All four errors retain the exact original string and exception arguments:

```text
Correction changes meaning or invents an issue
```

The unchanged parser/evaluator catches the ValueError subclass. Its existing string-to-category mapping and targeted retry lookup continue to produce `WRITING_CORRECTION_RELATION_INVALID`. `openai_service.py` did not need any change.

The original provider prompt, schema, criteria/text/null/list requirements, exact evidence membership, score validation, no-issue rules, improved-version content check, two-attempt limit and fixed attempt-two repair are unchanged. Public HTTP behavior remains the existing safe 422 with no persistence after two rejected responses. A valid second response still succeeds normally and persists once in the mocked owned session.

## Safe trace format

The existing Writing diagnostic helper keeps the aggregate `category` and adds the optional **`relation_category`** field to the current attempt and top-level trace. For example, only fixed metadata is added:

```json
{
  "category": "WRITING_CORRECTION_RELATION_INVALID",
  "relation_category": "WRITING_CORRECTION_CONTENT_MISMATCH"
}
```

This deliberately preserves the existing aggregate category while providing the requested finer diagnosis. Inspect each entry in `attempts` to distinguish the first and second failures.

Only the typed local error can supply this branch label through `failure()`, and `observe()` checks the label against the allow-list again before recording it. Arbitrary exceptions with a similarly named attribute cannot inject a label; unknown/mutated values are ignored. A new attempt clears the top-level branch label, preventing a previous failure label from appearing as the current outcome after success. Earlier labels remain in their own attempt records.

No evidence, correction, example, answer, question, provider body, token list, identifier, credential, hidden reasoning or content-bearing exception message is recorded. No new sink, logging endpoint or configuration was added. The existing opt-in development/test evaluation diagnostics gate and safe sink are reused. Disabled or malformed diagnostic state cannot change evaluation behavior.

The fixed separate mappings remain:

- `Correction changes factual meaning` → `WRITING_CORRECTION_FACT_INVALID`.
- `Explanation does not describe the edit` → `WRITING_CORRECTION_EXPLANATION_INVALID`.
- `Improved version changes intended content` → `WRITING_IMPROVED_VERSION_CONTENT_CHANGED`.

## Production scope and cross-skill preservation

Exactly two production files changed relative to this task's baseline:

1. `backend/app/services/grounding.py`: fixed-label ValueError type and observational split of the existing aggregate condition.
2. `backend/app/core/writing_evaluation_diagnostics.py`: allowlisted branch metadata in the existing trace.

The other 175 of 177 production files are byte-identical. `terms()` and `_minimal_verb_edit()` are AST-identical. The provider service, parser, current Speaking semantic path, Reading, Listening generation/TTS, frontend, Supabase, Auth, PDF and migrations remain unchanged.

Current Speaking semantic parsing bypasses `related_correction()` under its existing `semantic_speaking=True` guard. Existing bypass tests and focused Speaking regressions are retained. Reading/Listening's shared `supported_answer` export is unchanged.

Evidence: `writing-branch-preservation.json`, `writing-branch-approved-hashes.json` and `writing-branch-production.patch`. Earlier baselines/approved manifests were not overwritten.

Test/support scope:

- Added `backend/tests/test_writing_branch_diagnostics.py`.
- Added `backend/tests/writing_branch_test_support.py`.
- Updated `backend/tests/writing_morphology_test_support.py` and `writing_diag_test_support.py` to normalize only the exact approved observational delta for older preservation checks.
- Updated the historical production hash comparison in `backend/tests/test_writing_morphology.py` to use that adapter. Its behavior tests remain unchanged.

Both the current approved hash and original-source baseline hash must match before normalization. No functional assertion was relaxed to hide a validation change.

## Tests

All tests use synthetic text and mocked providers/persistence. The task runner also blocks actual synchronous and asynchronous httpx transport.

The 16 new tests cover all four fixed labels, identical/case-only variants, first-failure precedence, accepted preposition and morphology cases, preserved fact/explanation categories, typed-error allow-list enforcement, metadata privacy, disabled/broken diagnostics, per-attempt labels without stale success metadata, identical provider requests/retry text, unchanged safe HTTP 422/two calls/no persistence, and valid second-response persistence.

Differential testing compares **450 synthetic combinations** against the exact task-start validator. Acceptance/rejection and fixed error strings are identical. The exception subclass/allowlisted metadata is the intended observational difference.

| Check | Result |
| --- | --- |
| New branch diagnostics tests | 16 passed |
| Existing Writing diagnostics | 14 passed |
| Writing contract | 18 passed |
| Writing relation | 15 passed |
| Writing morphology | 21 passed |
| Writing-named evaluator/contract/diagnostic tests | 91 passed |
| Shared learning_review | 18 passed |
| Speaking focused | 513 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,266 passed |
| Python compile | Passed |
| git diff --check | Passed; existing line-ending warnings only |
| Production hashes | Passed: intended two files only |
| Frontend / TypeScript / build | Not rerun: frozen and not requested |
| Real provider / live retry | Not performed |

The initial full run executed 1,266 tests but had four errors from Git subprocess exits (`3221226091`) while reading historical snapshots; there were no assertion failures. The focused Speaking run passed. The interrupted focused matrix left Reading unfinished and Listening unstarted. The sequential full rerun passed all 1,266 tests; Reading passed 179 and Listening passed 205. No code changes were needed to resolve those process errors. All final listed suites passed with no failures or skips. The original error log is retained as `writing-branch-backend-run.txt`.

Final evidence logs use `writing-branch-focused-run.txt`, `writing-branch-diagnostic-run.txt`, `writing-branch-contract-run.txt`, `writing-branch-relation-run.txt`, `writing-branch-morphology-run.txt`, `writing-branch-writing-run.txt`, `writing-branch-review-run.txt`, `writing-branch-speaking-run.txt`, `writing-branch-reading-final-run.txt`, `writing-branch-listening-final-run.txt`, `writing-branch-backend-final-run.txt`, `writing-branch-compile-run.txt` and `writing-branch-diff-run.txt`. Focused totals overlap the full suite and must not be summed.

## Limits and one diagnostic-only manual retry

This task does **not** repair or identify the actual private rejected correction. It makes the existing first failed relationship condition visible for the next controlled capture. All existing lexical and full-answer limitations remain; no new successful real evaluation is claimed. The label itself does not explain why the provider produced the invalid relationship or establish linguistic correctness.

Final offline checks passed. Exactly **ONE** manual **Submit Answer** retry on the **same existing owned Writing session and unchanged answer** is authorized **solely to capture branch-specific metadata**. No real retry was performed here. A single endpoint submission can still make at most the existing two evaluator calls.

1. Ensure the updated backend is loaded with the existing opt-in evaluation diagnostic setting enabled in development/test. Keep the current failed Writing page, same session and original answer intact. Do not refresh, regenerate, start a new practice or edit the answer. If the original page/session/answer is unavailable, stop and report that rather than create a replacement.
2. If a backend restart is needed, use the existing command from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click **Submit Answer** once. Confirm one POST `/api/ai/evaluate`, no generation request, and the same existing session/unchanged answer. Do not share request bodies or headers.
4. Capture only the safe attempt number, stage, aggregate `category`, **`relation_category`**, provider-started/returned flags, parsed flag and HTTP status. If the aggregate relation failure recurs, record the branch label separately for each attempt. If another category occurs, report it without inferring a relation label.
5. Do not share answer/evidence/correction/example text, question, provider output, token lists, credentials or identifiers. Do not add private captures. If successful, note HTTP 200/Result loading; `WRITING_SUCCESS` alone marks evaluator parsing, not independently instrumented persistence.
6. Stop after that single submission regardless of outcome. No second submission, new fixture, provider experiment, database mutation, migration, deployment, commit, push or unrelated development is authorized by this procedure.

WRITING CORRECTION RELATION DIAGNOSTICS COMPLETE — ONE REAL WRITING RETRY AUTHORIZED
