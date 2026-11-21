# Writing correction-only morphology fix

## Baseline and confirmed failure

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73b`.

The task starts from the existing uncommitted Writing prompt/repair work, not from a clean HEAD. All prior production work was retained. The task-start production hashes and exact original grounding source are saved in `writing-morphology-baseline.json` and `writing-morphology-before-grounding.py.txt`.

Operator evidence reports successful provider returns on both evaluator attempts, followed by `WRITING_CORRECTION_RELATION_INVALID` twice, with persistence not reached. No private Student answer or provider output was inspected or reconstructed. That category establishes failure of the relationship branch; it does not identify the precise failed disjunct or prove that the actual rejected output contained a morphology edit.

No real provider call, live submission, database mutation, migration, reset, commit, push or deployment was performed.

## Existing terms() and relationship audit

`terms()` in `backend/app/services/grounding.py` remains unchanged. It case-folds the text, tokenizes with `re.findall(r'\w+', ...)`, excludes the fixed ignored tokens, then applies the existing aliases and returns a **set**.

The ignored-word set is:

```text
a an the it they them he she i we you this that is are was were be
to of in on at and or for from with what which why how does do can
about passage script sentence main subject mean inferred choosing best describes
```

The source contains `describes` twice; set construction removes the duplicate. `am`, for example, is not ignored. No ignored tokens were added or removed.

The existing alias dictionary is:

```text
quiet/peaceful -> calm
enjoy/enjoys/likes -> like
visits -> visit
flowers -> flower
mornings -> morning
carries/carried -> carry
benefit/helps -> help
choosing -> choice
went/goes -> go
studies/studied -> study
```

No aliases were changed. Some existing aliases represent semantic equivalences; this task adds no new synonyms to them.

Previously, `related_correction()` required all of the following:

1. Correction differs from evidence after trimming and case-folding.
2. Evidence has non-empty content terms.
3. Evidence and correction have identical normalized content-term sets.
4. Every correction content term occurs in the example's normalized terms.

Failure raises the fixed message `Correction changes meaning or invents an issue`, still mapped to `WRITING_CORRECTION_RELATION_INVALID`.

The separate fact loop compares **ordered lists** of integer tokens (`\b\d+\b`) and explicit negation (`\b(?:not|never|no)\b`). A difference raises `Correction changes factual meaning`. These exact checks and messages remain unchanged.

For the explanation, `SequenceMatcher` compares lower-case surface word tokens. Tokens on either side of non-equal operations form the edit set. At least one must occur as a word in the explanation; otherwise the unchanged `Explanation does not describe the edit` error is raised. This requires an edit reference, not proof of a linguistically correct explanation.

The limitation was inconsistent inflection coverage: `studies` already mapped to `study`, but `studying` did not; `goes` already mapped to `go`, but `playing/play`, `watching/watch` and `wakes/wake` could have different content sets. Prompt repair alone cannot make those pairs satisfy exact set equality.

## Narrow normalization design

Only `backend/app/services/grounding.py` changed in production.

Added a correction-only explicit verb-form table:

| Family | Exact allowed forms |
| --- | --- |
| play | play, plays, played, playing |
| study | study, studies, studied, studying |
| watch | watch, watches, watched, watching |
| wake | wake, wakes, waking |

There is no suffix stripping, arbitrary stemmer, fuzzy similarity, external NLP dependency, provider request or new general noun-plural normalization. `woke` is deliberately unsupported by the new table. Existing `goes/go` and `went/go` behavior is retained through the old aliases.

The private `_minimal_verb_edit()` helper is considered **only when the original content-term sets differ**. It requires:

- Identical word-token counts in evidence and correction.
- Exactly one differing token position after case-folding.
- Both edited surface tokens lower-case and explicitly listed in the same verb family.
- Every other word token identical after case-folding, preserving content order and multiplicity as well as entities, time expressions, number tokens and explicit negation outside that one edit.

The original set-mismatch rejection is bypassed only for this narrowly recognized relationship. All other original rejection conditions still run, including example coverage with the **existing, unexpanded** `terms(correction)` and `terms(example)`. A pre-correction example does not automatically count as a matching corrected example. Number/negation sequence and surface-edit explanation checks still run afterward.

The fallback is stricter than set equivalence on other tokens: it cannot accompany an inflection edit with another word substitution, addition, deletion or reordering. No existing set-equal path was broadened. The helper does not alter public `terms()`, shared `supported_answer`, the ignored-word set or the old aliases.

## Preserved restrictions and contracts

Newly accepted edits cannot introduce an unrelated content word, remove an important word, substitute `work/study`, `watch/see`, `home/campus`, `morning/evening` or `Monday/Friday`, or combine multiple inflection edits through the fallback. Case-only/unchanged corrections, missing example content and unrelated explanations remain rejected. The requested whole-sentence stylistic paraphrase remains rejected.

The existing parser still requires exact Student evidence membership. Number order, explicit negation order and the existing factual-error branch are unchanged. Entities and explicit time expressions outside the one listed inflection must retain their tokens. Capitalized edited tokens are excluded from the new fallback to avoid introducing name normalization.

`openai_service.py`, parser/schema, Writing diagnostics, four-criteria contract, text/null/list rules, matching scores, no-issue behavior, fixed relation retry repair and two-attempt maximum are byte-identical to the task baseline. No extra prompt changes were needed.

## Cross-skill preservation

The current Speaking evaluation dispatches to `speaking_feedback`, whose parser uses `semantic_speaking=True`. In `learning_review.parse_corrective_feedback`, the call to `related_correction` is guarded by `not (speaking and semantic_speaking)`. Consequently, current Speaking semantic evaluation never enters the changed validator.

A new test replaces the shared correction function with a raising mock and checks the actual Speaking parser with both a valid review and an invalid quote: valid remains accepted, invalid remains rejected, and the mock is never called. Speaking production files and the shared parser are byte-identical, and the complete focused Speaking suite passes. Historical direct calls to the lexical helper or legacy non-semantic mode can inherit the bounded morphology extension; those are distinct from the current semantic evaluation path.

Reading and Listening use the unchanged `supported_answer` export from `answer_grounding`; the object identity is tested. Global `terms()` is AST-identical, with equal representative outputs before/after. Reading/Listening selectors, generation, TTS, frontend, PDF, Auth, Supabase and migrations are untouched.

The 177-file production hash check found only the intended grounding delta; the other 176 files are byte-identical. Evidence is in `writing-morphology-preservation.json` and `writing-morphology-production.patch`.

## Tests and regression results

All provider and persistence interactions in these tests are mocked. The task runner additionally blocks actual synchronous and asynchronous httpx transport.

| Check | Result |
| --- | --- |
| New morphology tests | 21 passed |
| Existing Writing contract tests | 18 passed |
| Existing Writing diagnostics | 14 passed |
| Existing correction relation tests | 15 passed |
| Writing-named evaluator/contract/diagnostic tests | 75 passed |
| Shared learning_review tests | 18 passed |
| Existing grounding/relation coverage | Included in existing Writing and shared-review suites |
| Speaking focused | 513 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,250 passed |
| Python compile | Passed |
| git diff --check | Passed; existing line-ending warnings only |
| Production hash preservation | Passed: grounding.py only |
| Frontend / TypeScript / build | Not rerun; frozen and not requested in this task |
| Real provider / live mutation tests | Not performed |

These totals overlap and must not be summed. No executed suite failures or skips remain.

The new tests cover base/ing, third-person and explicit past/base pairs; unrelated words/synonyms; additions/deletions; multiplicity/order; multiple edits; number and negation changes; existing ordered fact rejection; entities/time/location changes; capitalized names, unknown forms and unsupported nouns; unchanged/case-only output; missing corrected example terms; unrelated explanation; style rewrites; real Writing parser quote enforcement; mocked Writing evaluator success; unchanged full-answer checking; and current Speaking bypass.

One earlier test intentionally documented the former `playing/play` limitation. Its assertion now accepts the explicitly authorized pair and retains rejection of an unsupported `running/run` pair. No other behavioral expectation was relaxed. Historical scope tests normalize only this exact approved grounding delta through `writing_morphology_test_support.py`; the approved current hash and original-source baseline hash are both checked. Earlier manifests were not overwritten.

Test/support files changed or added:

- Added `backend/tests/test_writing_morphology.py`.
- Added `backend/tests/writing_morphology_test_support.py`.
- Updated `backend/tests/writing_relation_test_support.py` for the exact historical hash adapter.
- Updated preservation hashing in `backend/tests/test_writing_contract.py`, `test_writing_diagnostics.py` and `test_writing_relation.py`.
- Updated the single obsolete morphology-limit assertion in `test_writing_relation.py` as described above.

Task evidence uses `docs/writing-morphology-*`: baseline, original source, approved hash, offline runner, preservation JSON, production patch, focused/contract/diagnostic/relation/writing/review/speaking/reading/listening/full-backend logs and compile/diff logs. The main report is `docs/writing-grounding-morphology-fix.md`.

## Remaining limitations

This is a bounded lexical relationship extension, not a grammatical correctness or semantic truth verifier. The finite forms can be ambiguous in natural language; matching a family does not prove that changing tense/aspect is appropriate. Existing token-based fact checks do not establish every possible factual relationship. No new synonym equivalence or unrestricted morphological matching was introduced.

The new fallback supports one lower-case edit only. Unknown verbs, uppercase edited tokens, irregular `woke`, auxiliary removal and simultaneous multi-word repairs may still fail closed. Existing ignored-word/alias and set-based behavior is preserved rather than redesigned.

The optional full-answer `improved_version` remains governed by the original `terms(improved) == terms(answer)` rule. A morphology change accepted in a localized correction can still fail there if the provider supplies it in a full rewritten answer. JSON null or omission remains allowed by the unchanged Writing contract; this task did not loosen the full-answer rule or modify the prompt. A controlled real retry may therefore still fail safely on that or another strict validation category.

No real acceptance has been performed. The exact private cause of the previous real output remains unknown. A successful mocked evaluation proves the integrated local path, not future provider compliance. `WRITING_SUCCESS` still marks evaluator parsing; HTTP 200/Result behavior is needed for route completion, since no persistence diagnostics were added.

## One controlled manual retry

**Exactly ONE real Submit Answer retry on the same existing owned Writing session and unchanged answer is authorized for the operator. None was executed in this task.** A single submission may invoke the evaluator at most twice under the unchanged retry budget.

1. Ensure the updated backend is loaded, using the existing development/test diagnostic setting if safe category evidence is needed. Retain the current failed Writing page, session and original answer. Do not regenerate, refresh, start a new practice or change the answer. If the page/session/answer is unavailable, stop and report that instead of creating a replacement.
2. If a restart is needed, from `backend/` use the existing command:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click **Submit Answer** once. Confirm one POST `/api/ai/evaluate`, no generation request and the same existing session/unchanged answer. Do not click again or share request bodies/headers.
4. If successful, confirm HTTP 200 and normal Result loading, four unique criterion reviews with matching integer scores, exact original evidence, minimal corrections and honest null no-issue fields. Share only aggregate observations.
5. If unsuccessful, retain only safe stage/category/attempt flags and HTTP outcome. Do not share the Student answer, evidence, correction, examples, improved version, question, provider output, credentials or identifiers. An invalid second output must still fail closed without persistence. Do not submit again.
6. Stop after this one submission regardless of outcome. No additional retry, fixture mutation, migration, deployment, commit, push or unrelated skill change is included.

WRITING GROUNDING MORPHOLOGY FIX COMPLETE — ONE REAL WRITING RETRY AUTHORIZED
