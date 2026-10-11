# Reading semantic-review meaning validation repair

**SEMANTIC REVIEW MEANING VALIDATION FIXED — READY FOR CONTROLLED REAL TEST**

Implementation and offline regression are complete. **Migration 009 must be applied manually before the next real test. It has not been applied live.** No provider request, failed-action retry, live Supabase modification, deployment, commit or push occurred.

Branch: `development`; HEAD `4be1b92`. The inherited dirty working tree remains. This report identifies only changes from this task's local baseline.

## 1. Exact real evidence

Request `810f5724-35ea-4008-981e-1c77732656a9`, action `fb73f851-1648-4f6e-a995-3dcd011a4249`. The matching ignored private capture has 13 structural rows. Three metadata rows passed; one failed; later rows were not locally validated. The supplied real trace reports transport 2xx, finish `stop`, no refusal, 4,761 prompt / 2,052 completion / 6,813 total tokens and matching expected/returned counts.

The failure is candidate **3**, authoritative **main_idea**, verdict **SUPPORTED**, relationship **EXPLANATION_STYLE_INCOMPATIBLE**, subreason **SEMANTIC_REVIEW_MAIN_IDEA_STYLE_CHECK_FAILED**, rule **MAIN_IDEA_MISSING_GLOBAL_SCOPE_CUE**. Failing option index and assessment are NULL because this is the correct explanation's type-style check, not an option-status failure.

## 2. Confirmed Main Idea lexical failure

The capture's validation order reaches the correct type-style gate after all four option structures, status matrices, explanation quality checks, distinctness and unique keyed support checks. The exact missing-scope-cue predicate is therefore proven. Persistence was never reached. Passage suitability/history, JSON transport/count, timeout, refusal and output truncation are not the demonstrated cause.

Explanation prose was intentionally not retained. This report does not claim that the historical wording was semantically correct; it proves that a lexical word-presence test was the rejecting gate.

## 3. Why wording is not semantic validation

A passage-wide summary can name the activities covered without saying “overall”, “whole” or “main”. Likewise, contextual meaning, causal relation and conservative implication have many valid formulations. Expanding synonym dictionaries would preserve the same defect. The existing bounded semantic verifier judges meaning; local code must enforce shape, safety and consistency rather than attempt semantic understanding through mandatory substrings.

## 4. Removed hard lexical gates

Removed from Python acceptance and the replacement SQL validator:

- Main Idea global-scope word requirements.
- Narrow-detail limitation word requirements and denial-of-mention phrase rejection.
- Vocabulary context-word requirements.
- Cause/Effect relation-word requirements.
- Inference/Implication caution-word requirements and direct-statement phrase rejection.

These rules were proxies for semantic meaning. The underlying requirements remain in the unchanged type-aware verifier instructions. No larger word list or replacement semantic phrase blacklist was introduced. Generic/internal-text quality checks remain separate and active.

## 5. Retained semantic and safety guards

Nonblank natural-language explanations, minimum useful length, maximum 240/180 characters, exactly four option assessments, unique indices, recognized enums, authoritative type, compatible status/type matrix, one keyed SUPPORTED option and no other SUPPORTED option remain mandatory. Distinct option explanations remain required.

Existing semantic approval, proposed-key agreement, uniqueness, reason/type contract, factual veto, reference-cardinality, provenance/hash/bounds and final-set blueprint rules remain. Prohibited internal terminology, evidence-ID leakage, provider terminology, hidden reasoning, chain-of-thought, answer-only/circular prose and generic comparison guidance still fail closed. No generic fallback replaces corrupt rich metadata.

## 6. Type-aware verifier instructions

Instructions are byte-identical to the task baseline. Detail still requires relevant factual support; Main Idea whole-passage coverage and narrow-detail distinction; Vocabulary local contextual meaning; Cause/Effect participants and direction; Inference/Implication supporting clues without presenting an inferred conclusion as directly stated. Sequence, Purpose and Interpretation instructions remain.

The prompt specifies semantic obligations and examples. The parser no longer treats example words as required tokens. Strict schema, provider payload, response shape, bounded fields and reason/type branches are unchanged.

## 7. Assessment matrix unchanged

Every type retains SUPPORTED, CONTRADICTED, NOT_SUPPORTED and TOO_BROAD. Additional statuses remain: Main Idea PARTIAL_OR_TOO_NARROW; Vocabulary WRONG_CONTEXTUAL_SENSE; Cause/Effect WRONG_CAUSAL_DIRECTION; Inference/Implication UNSUPPORTED_INFERENCE. Detail, Sequence, Purpose and Interpretation have no additional statuses. Exactly the key is supported.

The real failing assessment is NULL, so no enum broadening was justified or made. Tests cover all 72 type/status combinations, including rejection of a second SUPPORTED option.

## 8. Direct facts preceding an inference

An explanation can accurately report a stated clue and then draw a cautious conclusion. The local “passage states/says” phrase rejection cannot distinguish that from falsely claiming the conclusion itself is explicit. That distinction remains the verifier's context-bounded semantic responsibility. The phrase rejection and mandatory caution-word test are removed; no new blacklist is introduced. An invented direct-fact-then-conclusion fixture passes.

## 9. Parser responsibilities

The parser now checks structure, safety, quality and consistency. It does not adjudicate explanation truth through word presence. Removing a lexical gate does not make any arbitrary text semantically correct: valid metadata still originates from the existing semantic verifier, whose meaning judgment and contextual instructions remain authoritative. Human review of real WHY quality is still required at controlled acceptance.

## 10. Migration 008 audit

The already-applied migration source contains all mirrored lexical gates in `public.valid_semantic_review(jsonb,text,integer)`: Main Idea, Vocabulary, Cause/Effect, Inference/Implication and narrow-detail checks. Python-only repair would move the failure into persistence. The user reports 008 live; this task audits its applied source and isolated behavior, without querying or modifying the live project.

Migration **008 remains byte-identical**. No prior migration, historical question, answer key, score or session was rewritten.

## 11. Migration 009

New file: `supabase/migrations/009_semantic_review_meaning_validation.sql`.

It uses BEGIN/COMMIT and CREATE OR REPLACE for the existing validator signature. It removes only the obsolete type-wording predicates and retains all structural, general quality, enum/key and evidence checks. The existing CHECK and persistence RPC continue referencing the same function; neither is replaced. The function remains immutable with explicit empty search_path and service-only execution. Existing grants are restated without broadening them. No columns, policies, triggers or historical UPDATE statements are added.

For consistency with the existing Python length guard, SQL now bounds the **raw** explanation length while requiring at least 25 trimmed characters. Previously SQL bounded only trimmed length, allowing padding beyond the Python limit. An explicit padding-overlong parity fixture proves rejection in both layers. This preserves the stated maximum-length safety contract.

009 safely reapplies after 008. Isolated tests compare historical scores, selections, passages, keys and metadata before/after; all unchanged. Validator ACL/search_path and policies remain unchanged.

## 12. Python/SQL parity

106 shared invented cases run through Python `stored()` and isolated PostgreSQL `valid_semantic_review()`: eight paraphrase/narrow-detail/direct-fact examples, ten bad explanations, all 72 type/status combinations and sixteen malformed/unsafe/provenance mutations. Every expected outcome agrees. The SQL suite additionally proves that repaired Main Idea metadata commits five questions atomically, recovers the same safe action response and rolls back on a late invalid question. Browser execution/read boundaries remain denied.

This is measured parity for the tested cases, not proof that two different regex engines and Unicode normalization operations are universally equivalent. SQL remains a structural defense; neither layer independently proves arbitrary English semantic truth.

## 13. Observability preserved

The structural diagnostic framework, first-failure retention, enum allowlists, privacy gates, size cap and harmless write behavior remain. Status/type incompatibility, invalid keyed support, malformed/generic/prohibited text and unknown relationship failures still report precise safe facts.

Old wording rules/subreasons and gate names remain solely for historical compatibility and are explicitly marked by `DEPRECATED_STYLE_RULES`, `DEPRECATED_STYLE_SUBREASONS` and `DEPRECATED_GATES`. Active style rules contain only GENERAL_EXPLANATION_INVALID. New validation does not emit the retired lexical failure gates. Tests prove repaired paraphrases produce PASS with no retired-style failure field.

The safe real-shape replay records 13 captured status matrices valid and the exact retired Main Idea rule. No missing historical prose was fabricated or attached to those rows. Full historical metadata replay and semantic adjudication remain unavailable; only the proven lexical gate's removal is claimed.

## 14. Invented paraphrase acceptance

Fixtures exercise Main Idea without any old scope cue, Vocabulary without any old context cue, Cause/Effect without any old relation cue, and Inference/Implication without any old caution cue. They also exercise narrow-detail wording without fixed limitation words and a direct fact followed by an inferred conclusion. Fixture explanations are tied to invented contexts; they are not recovered historical output.

Tests assert selected-distractor WHY remains the exact explanation for that selection, correct WHY remains available, and other assessment internals are not projected to Student review. No actual paid generation occurred.

## 15. Bad explanations still rejected

The tests retain rejection for answer-only, circular, generic and internal text, including “The correct answer is B.”, “B is correct.”, “Your answer is wrong.”, “Compare the options.”, “Read the passage.”, stored-answer terminology and raw SUPPORTED. Missing, blank, overlong, malformed, duplicate-index, missing/extra-option, unknown-enum, incompatible-type, unsupported-key, duplicate-explanation and invalid-provenance cases remain rejected.

The existing general explanation validator is AST-identical to its task baseline. The authorized lexical change is isolated to type-specific acceptance; tests adapt the earlier observability parity baseline only by removing those same type-specific predicates and preserve every remaining decision.

## 16. Final regression results

| Check | Result |
| --- | --- |
| Focused meaning/metadata/observability | 27 tests passed |
| Full backend | 420 passed, 0 failed |
| Full frontend | 316 passed, 23 files |
| SQL/PGlite migrations 001–008 then 009 | 63 passed, 0 failed, 1 skipped |
| Python/SQL shared parity | 106 cases agree |
| Internal R-01–R-13 observations in backend suite | 91 PASS |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| git diff --check | PASS |

The SQL skip remains true simultaneous multi-connection lock contention, unavailable in single-connection PGlite; serialized competition and transaction rollback pass. Build retains the existing non-blocking large-chunk warning. All existing reason/reference, suitability/history, semantic verifier, true WHY, auth/ownership, action/idempotency, atomicity, Storage and productive-flow regressions pass. Counts overlap and must not be added into one unique-test total.

Preservation evidence confirms 108 existing production files unchanged, all frontend and prior migrations unchanged, and identical isolated RLS policies/triggers/buckets. Scoring, CEFR, public response projection and Speaking transcript-only behavior remain unchanged.

Provider budget remains maximum three logical calls, no repair call, SDK retries zero, 45-second verifier deadline, 12,000-token output budget and 60,000-character response cap. No budget increase was made for this failure.

## 17. Exact task files

Modified existing code/tests:

```text
backend/app/services/semantic_review_contract.py
backend/app/core/semantic_review_diagnostics.py
backend/tests/test_semantic_review_metadata.py
backend/tests/test_semantic_review_observability.py
```

New implementation/tests:

```text
supabase/migrations/009_semantic_review_meaning_validation.sql
backend/tests/test_semantic_review_meaning.py
backend/tests/semantic_review_meaning_sql.mjs
```

New report, runners and evidence:

```text
docs/reading-semantic-review-meaning-fix.md
docs/reading-semantic-review-meaning-baseline.json
docs/reading-semantic-review-meaning-check.py
docs/reading-semantic-review-meaning-backend-check.py
docs/reading-semantic-review-meaning-evidence-redirect.cjs
docs/reading-semantic-review-meaning-parity-fixtures.json
docs/reading-semantic-review-meaning-replay.json
docs/reading-semantic-review-meaning-preservation.json
docs/reading-semantic-review-meaning-focused.log
docs/reading-semantic-review-meaning-backend.log
docs/reading-semantic-review-meaning-frontend.log
docs/reading-semantic-review-meaning-sql.log
docs/reading-semantic-review-meaning-sql-evidence.json
docs/reading-semantic-review-meaning-expected-catalog.json
docs/reading-semantic-review-meaning-suite-phase16f2b-audit-evidence.json
docs/reading-semantic-review-meaning-typescript.log
docs/reading-semantic-review-meaning-compile.log
docs/reading-semantic-review-meaning-build.log
docs/reading-semantic-review-meaning-diff.log
```

The full current Git status contains inherited work from earlier tasks and is not this task's change list. No previous report is overwritten.

## 18. Manual SQL application

Pause Reading generation during the transition. In the Supabase SQL Editor, manually run the **entire** `009_semantic_review_meaning_validation.sql` after the already-live 008. Do not rerun/edit 008 or apply fragments. 009 is transactional and replaces the validator while preserving its signature, grants and secure search_path.

After successful application, restart/use the local backend with this repair. Do not run a paid Reading request while SQL still enforces 008's obsolete lexical gates. This task did not apply 009 or independently verify its live catalog after application; that status remains pending user application.

## 19. ONE future controlled real acceptance

After manual 009 success, authorize one new local Reading action with the normal Student/private material authorization. Keep development/test diagnostics and the private deep flag enabled for that single capture. Do not Retry `fb73f851-1648-4f6e-a995-3dcd011a4249` or run loops.

Record request ID, HTTP status and fixed structural outcomes. For success, verify final-five atomic persistence, safe action recovery, completed-owner review, correct WHY and actual selected-distractor WHY, and no metadata/key before completion. Inspect actual review meaning against its authorized context locally; enum/structure success alone does not establish pedagogical accuracy. For failure, stop after the one action and inspect only fixed first-failure facts. Do not create missing prose or automatically trigger another request. Disable deep capture afterward and keep its sensitive file ignored.

The proven lexical failure is removed. Real semantic quality and the repaired deployed SQL path still require that next controlled acceptance.

**SEMANTIC REVIEW MEANING VALIDATION FIXED — READY FOR CONTROLLED REAL TEST**
