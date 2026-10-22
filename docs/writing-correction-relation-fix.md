# Writing correction relationship contract fix

## Baseline and real evidence

- Branch: `backup/reading-phase16f-stable`; HEAD: `258e73b`.
- The working tree already contained substantial uncommitted work. No reset, commit, push, deployment, migration, live database mutation or real provider request was performed.
- This task starts from the previous Writing criteria/text contract fix, not from HEAD. Its production baseline is `writing-relation-baseline.json`, with the exact previous service in `writing-relation-before-openai_service.py.txt`.
- Operator evidence: both real evaluator attempts started and returned, then failed `WRITING_CORRECTION_RELATION_INVALID`; final stage `WRITING_FEEDBACK_PARSE`, HTTP 422, persistence not reached. No private provider output was inspected or reconstructed.

## Exact existing failure branch

Function: `backend/app/services/grounding.py::related_correction(fragment, correction, example, explanation)`.

```python
before, after = terms(fragment), terms(correction)
if (fragment.strip().casefold() == correction.strip().casefold()
        or not before or before != after
        or not after <= terms(example)):
    raise ValueError('Correction changes meaning or invents an issue')
```

The fixed message maps to `WRITING_CORRECTION_RELATION_INVALID` in the unchanged Writing diagnostic helper. The category alone does not distinguish these four disjuncts. It does not establish which real correction or field was responsible.

`terms()` case-folds, tokenizes with `\w+`, removes a fixed ignored-word set, applies the existing small alias dictionary, and returns a set. Consequently, evidence must have non-empty normalized content terms, correction must retain exactly that set while differing beyond case/outer whitespace, and the example must contain all corrected content terms. Arbitrary synonyms and inflections are not generally equivalent. This is conservative lexical validation, not a semantic proof; set equality alone does not preserve word order, multiplicity or every factual relationship.

Separate unchanged checks compare ordered integer-token and explicit `not|never|no` lists, raising `Correction changes factual meaning`. A token-level SequenceMatcher collects changed words; the explanation must mention at least one, otherwise `Explanation does not describe the edit`. Their existing categories remain distinct. Exact evidence membership, full-answer improved-version content, scores, criteria and text checks remain unchanged.

## Provider contract gap and repair

The earlier prompt requested grounding and preservation generally but did not explicitly communicate the validator's normalized-content-set requirement, reject unchanged/case-only corrections, or supply a relation-specific repair. The observed category confirms failure of that existing relationship contract; the exact private failing edit remains unknown.

Added Writing-only `WRITING_MINIMAL_CORRECTION_CONTRACT`, beginning `CORRECTION_MUST_BE_MINIMAL_EDIT_OF_EVIDENCE`. It requires:

- Original verbatim evidence, with no corrected text inside evidence.
- Only the smallest necessary edit for a genuine issue; preserve unrelated content words, entities, numbers, time expressions, negation, facts and intended meaning.
- No new ideas, important deletions, synonym substitutions or whole-sentence stylistic rewrites. It explicitly describes the conservative normalized-content requirement.
- A matching improved example containing all corrected content, preferably the corrected fragment itself; no unrelated additions.
- An explanation naming the actual edited words and why that edit fixes the issue.
- For acceptable English, `issue=null`, `correction=null`, `improved_example=null`, with honest reinforcement rather than invented weaknesses.

The contract is appended only to the Writing system instruction. The schema and all previous Writing contract constants are unchanged. No real Student text or synthetic example was put into production.

Added one fixed `WRITING_CORRECTION_RELATION_INVALID` repair beginning `CORRECTION_MUST_PRESERVE_ORIGINAL_MEANING_AND_CONTENT`, followed by the same minimal-edit contract and the existing generic retry instruction. It contains no rejected correction, evidence, answer, provider body, exception text or hidden reasoning. The original question/answer input is retained unchanged. Existing criteria/text category repairs are unchanged. Maximum attempts remain exactly two, SDK retries remain disabled, and model selection, timeout, temperature, token budget and JSON response mode remain unchanged.

## Production scope and preservation

Only production file changed in this task:

`backend/app/services/openai_service.py`

Task-relative changes are the new constant, one repair-map entry, and appending the constant inside the existing Writing-only branch. No parser or grounding changes were needed or made.

All 177 production files under `backend/app`, `frontend/src` and `supabase` were compared with the task-start hashes: only the service changed; the other 176 are byte-identical. All service functions except the existing productive evaluator are AST-identical. Speaking's legacy shared mode retains identical provider requests, and current Speaking evaluation, repeat-generation, STT, lifecycle, Result/History, Reading, Listening/TTS, frontend, Auth, PDF, Supabase and migrations are unchanged.

Existing Writing diagnostics and fixed category mappings are byte-identical. New tests confirm safe metadata contains no answer, correction, prompt, provider sentinel or user/session identifiers. No new logging was added.

Test/support changes:

- Added `backend/tests/test_writing_relation.py` (15 tests).
- Added `backend/tests/writing_relation_test_support.py`.
- Updated `backend/tests/writing_contract_test_support.py` to normalize only this exact approved prompt delta for older preservation audits. Both current and baseline hashes must match; no earlier approved baseline was overwritten.

Task-specific supporting artifacts use the `docs/writing-relation-` prefix: baseline, original service snapshot, approved hash, offline runner, preservation JSON and test/compile/diff logs. This report is `docs/writing-correction-relation-fix.md`. Older uncommitted files were preserved.

## Offline validation

All providers and database operations in these tests are mocked. The suite runner additionally blocks real synchronous/asynchronous httpx transport.

| Check | Result |
| --- | --- |
| New correction relationship tests | 15 passed |
| Previous Writing contract tests | 18 passed |
| Writing diagnostic tests | 14 passed |
| Writing-named evaluator/contract/diagnostic tests | 54 passed |
| Shared learning_review tests | 18 passed |
| Grounding/related_correction | Direct branches tested in the new suite, plus existing shared/diagnostic coverage |
| Speaking focused | 513 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,229 passed |
| Python compile (backend app and tests) | Passed |
| git diff --check | Passed; existing line-ending warnings only |
| Production hash preservation | Passed: 176/177 unchanged; only intended service delta |
| Frontend tests / TypeScript / build | Not rerun: frontend frozen; not requested for this task |
| Real provider / live Writing submission | Not performed |

Focused runs overlap the full suite and must not be added together. Executed suites have no failures or skips.

Synthetic coverage includes accepted exact-evidence minimal grammar correction; unrelated substitutions, new ideas and important deletions rejected; negation/number/time/entity changes rejected; ordered fact checks even when term sets match; unchanged/case-only, empty-content and missing-example-content rejection; explanation tied to an actual edit; honest no-issue treatment of acceptable English; fixed private-free attempt-two repair; diagnostics-disabled parity; valid second response succeeds and persists once to the same owned mocked session; two relation failures retain safe HTTP 422 with no persistence; previous criteria/text contracts and other skills remain intact.

Evidence: `writing-relation-focused-run.txt`, `writing-relation-contract-run.txt`, `writing-relation-diagnostic-run.txt`, `writing-relation-writing-run.txt`, `writing-relation-review-run.txt`, `writing-relation-speaking-run.txt`, `writing-relation-reading-run.txt`, `writing-relation-listening-run.txt`, `writing-relation-backend-run.txt`, `writing-relation-compile-run.txt`, `writing-relation-diff-run.txt`, `writing-relation-preservation.json`.

## Remaining limitations

This is an offline provider-contract repair, not proof that a real provider will comply. No private failing correction was inspected, so the precise failing disjunct remains unknown. A new real output may still fail the strict relation, quote, fact, explanation, improved-version, score, JSON or text checks; no validation was weakened to force acceptance.

In particular, the conceptual `playing` to `play` example is not accepted by the unchanged lexical aliases. A synthetic test explicitly preserves that limitation; the positive fixture uses the existing supported minimal destination-preposition edit instead. Some valid language corrections remain outside this conservative contract. Acceptable original language must still use no-issue fields; the prompt does not guarantee the model will never invent an issue, and lexical checks are not full semantic verification.

`WRITING_SUCCESS` identifies successful evaluator parsing. Existing generic persistence flags are not newly instrumented; use HTTP/Result behavior to assess completed route persistence. Speaking repeat-generation remains outside this task.

## Exactly one controlled manual retry

**Exactly ONE real Submit Answer retry on the SAME existing owned Writing session and unchanged answer is authorized for the operator. None was performed here.** One submission may make up to the existing two evaluator calls.

1. Ensure the updated backend is loaded; retain existing opt-in evaluation diagnostics in development/test if category evidence is needed. Keep the failed Writing page, same session and original answer intact. Do not refresh, regenerate, start new practice or change the answer. If that page/session/answer is unavailable, stop and report it rather than create a replacement.
2. If a backend restart is needed, the existing scoped development command from `backend/` is:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click **Submit Answer** once. Confirm one POST `/api/ai/evaluate`, the same session/answer, and no exercise generation request. Do not submit again or share request bodies/headers.
4. On success, confirm HTTP 200 and normal Result loading, four unique criterion rows and matching integer breakdown scores. Check exact original evidence is separate from minimal corrections, with null corrections/examples where no issue exists. Report aggregate observations only.
5. On failure, retain only safe stage/category/attempt flags and HTTP status. Do not share answer, evidence, correction, improved example/version, question, provider body, credentials or identifiers. An invalid second output must fail closed without persistence; do not attempt another submission.
6. Stop after this single submission regardless of outcome. No additional retry, live fixture mutation, migration, deployment, commit, push or unrelated skill change is included.

WRITING CORRECTION RELATION FIX COMPLETE — ONE REAL WRITING RETRY AUTHORIZED
