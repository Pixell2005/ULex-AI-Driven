# Reading semantic-review structural observability

**SEMANTIC REVIEW OBSERVABILITY COMPLETE — READY FOR ONE CONTROLLED CAPTURE**

Branch `development`, HEAD `4be1b92`. Observability only. No provider call, retry of the failed action, live Supabase access/change, migration modification, deployment, commit or push occurred. The previously failed real response remains unreconstructable; this work does not claim to fix its semantic contract failure.

## 1. Previous evidence gap

Request `9874fadf-e9a6-45ae-af5e-a4ac7242d005` recorded 13 structural results, two valid metadata rows and a `SEMANTIC_REVIEW_TYPE_INCOMPATIBLE` failure. Its capture omitted assessment values and style-check operands. It could not distinguish a disallowed status from an allowed status whose explanation failed a lexical check. The original capture was not reconstructed or modified.

## 2. New structural fields

Each future private verifier output row retains the existing candidate/verdict/reason/uniqueness/index structure and adds:

- `authoritative_question_type`, obtained from the server pool, never a provider type field.
- `correct_explanation_present`, `correct_explanation_length_bucket`, `correct_explanation_style_check_result`.
- `option_assessments_is_array`, bounded `option_assessment_count` and at most four option structures: `option_index`, `assessment_enum`, `explanation_present`, `explanation_length_bucket`, `explanation_style_check_result`.
- Actual `review_validation_result` and, on failure, `first_failure` containing candidate/type, optional option index/assessment, style rule, relationship, subreason and ordered validation gates.

Output is capped at 20 rows and four options per row. Unknown enum/string operands become NULL, never copied into diagnostics. Length buckets are `MISSING`, `NON_STRING`, `BLANK`, `SHORT`, `WITHIN_BOUND`, `OVER_BOUND`. Presence means a nonblank string; malformed non-string values are distinguishable by their bucket. Style status starts at `NOT_CHECKED`, becomes `PASS` after successful validation, or names the exact failed rule. Unvisited checks are not falsely marked as passing.

The snapshot is captured before local review validation. This preserves structural information about subsequent results even if an early row fails. Only actually validated rows receive pass/failure outcomes; remaining rows retain `NOT_CHECKED`. Neither snapshots nor diagnostics influence acceptance.

## 3. Status versus style

`STATUS_TYPE_INCOMPATIBLE` means an enum is recognized but absent from the unchanged canonical matrix for the authoritative type. `EXPLANATION_STYLE_INCOMPATIBLE` means the assessment is allowed, but an existing explanation guard fails. Key support and extra-supported-distractor failures have their own relationships. Invalid enums are reported by fixed subreason, with raw invalid strings omitted.

The existing main `verifier_reason` remains unchanged to preserve behavior and existing reporting contracts. The more precise `semantic_review_failure_subreason` and private relationship are additional diagnostic facts, not new semantic outcomes or public error messages.

## 4. Fixed failure subreasons

All begin with `SEMANTIC_REVIEW_`:

```text
STATUS_TYPE_INCOMPATIBLE
CORRECT_EXPLANATION_STYLE_INCOMPATIBLE
DISTRACTOR_EXPLANATION_STYLE_INCOMPATIBLE
MAIN_IDEA_STYLE_CHECK_FAILED
VOCABULARY_STYLE_CHECK_FAILED
CAUSE_EFFECT_STYLE_CHECK_FAILED
INFERENCE_STYLE_CHECK_FAILED
NARROW_DETAIL_STYLE_CHECK_FAILED
CORRECT_OPTION_STATUS_INVALID
DISTRACTOR_STATUS_INVALID
UNKNOWN_RELATIONSHIP_FAILURE
METADATA_SHAPE_INVALID
```

Normal diagnostics retain only the first subreason and safe type/assessment/rule fields. Later generic catches cannot overwrite that detail. Private row failures are also retained once recorded. Unknown exceptions record a fixed unknown relationship, never exception prose.

## 5. Existing lexical-rule observability

These rules now identify the existing rejecting predicate, without changing that predicate:

```text
MAIN_IDEA_MISSING_GLOBAL_SCOPE_CUE
MAIN_IDEA_NARROW_DETAIL_EXPLANATION_MISSING_LIMITATION_CUE
MAIN_IDEA_NARROW_DETAIL_DENIES_MENTION
VOCABULARY_CONTEXT_CUE_MISSING
CAUSE_EFFECT_RELATION_CUE_MISSING
INFERENCE_CAUTION_CUE_MISSING
INFERENCE_DIRECT_STATEMENT_PATTERN_REJECTED
GENERAL_EXPLANATION_INVALID
```

Inference missing-caution and direct-statement predicates remain in their original combined condition; if both are true, missing caution is recorded first, consistent with the original left-to-right short circuit. Narrow-detail denial of mention similarly precedes missing limitation wording. General explanation errors retain the original specific main reason (missing, length, generic or prohibited text), along with whether the operand was the correct explanation or an option explanation.

The captured validation order follows the **actual existing code**, not a redesigned order:

```text
TYPE_AND_KEY → CORRECT_EXPLANATION → OPTION_COUNT
→ [OPTION_FIELDS → OPTION_INDEX → STATUS_ENUM → STATUS_MATRIX
   → OPTION_EXPLANATION → NARROW_DETAIL_STYLE] for each option
→ DISTINCT_EXPLANATIONS → KEY_SUPPORTED → SOLE_SUPPORTED
→ CORRECT_TYPE_STYLE → COMPLETE
```

Failure records stop at the first rejecting gate. No later style rule runs to supersede the failure.

## 6. Normal/private privacy boundary

Normal generation diagnostics add only `semantic_review_failure_subreason`, `semantic_review_failing_question_type`, `semantic_review_failing_assessment_enum` and `semantic_review_failing_style_rule`. Existing valid/invalid counts remain bounded. No candidate/option indices, explanation strings, question/options, passage/evidence text, raw request/response, credentials or exception messages are added to normal diagnostics.

Private **output** snapshots add only the whitelisted structures described above. They contain no explanation, question, option, passage or evidence bodies and no chain-of-thought. The existing opt-in deep input/excerpt capture remains unchanged and remains sensitive; this report does not claim the entire older deep-capture format is prose-free. Never paste that file into public logs or commit it.

The existing development/test environment gate, parent diagnostics flag, explicit deep flag, ignored `backend/.diagnostics/` directory, exclusive capture creation, secret filtering, cross-process capture lock and aggregate 262,144-byte cap remain. New observations are size-checked before replacing a snapshot. Oversized observations mark truncation and keep the previous snapshot. Diagnostic hooks remain harmless on write or observation failures.

## 7. Behavior parity and scope

An AST comparison strips only diagnostic calls and additional diagnostic arguments from the instrumented validator and proves all prior acceptance predicates and their order identical. A differential test executes the saved pre-instrumentation validator on 153 invented cases across all nine types and compares return values, exception classes and main verifier reasons. All match.

The saved contract also proves identical instructions, fields/schema and matrix. Existing policy/payload preservation tests pass. The verifier still has the same prompt, provider payload, strict schema, maximum three logical calls, SDK retries zero, 45-second timeout, 12,000-token output budget and 60,000-character response cap. No generation-selection, scoring, persistence, answer-key, history, suitability, reference, Result UI or productive evaluation contract changes were made. Main exceptions and public HTTP handling remain unchanged; diagnostic exception attributes are never projected to the response.

Four existing production files gained observation hooks, one new module holds safe structural allowlists/helpers, and a new test file exercises the instrumentation. Task-local hashes confirm 105 existing production files unchanged, including **all frontend files and migrations**.

## 8. Offline failure matrix

Eight new test methods cover five successful primary types, 14 explicit failure scenarios, unknown exceptions, privacy/size/first-failure safety, development gating and differential parity.

| Invented case | Precise result |
| --- | --- |
| Valid Detail/Main Idea/Vocabulary/Cause-Effect/Inference | PASS, all four option structures retained |
| Detail with narrow-detail assessment | STATUS_TYPE_INCOMPATIBLE at STATUS_MATRIX |
| Main Idea missing global cue | MAIN_IDEA_STYLE_CHECK_FAILED |
| Vocabulary missing context cue | VOCABULARY_STYLE_CHECK_FAILED |
| Cause/Effect missing relation cue | CAUSE_EFFECT_STYLE_CHECK_FAILED |
| Inference missing caution cue | INFERENCE_STYLE_CHECK_FAILED / INFERENCE_CAUTION_CUE_MISSING |
| Inference with a rejected direct-statement pattern | INFERENCE_STYLE_CHECK_FAILED / INFERENCE_DIRECT_STATEMENT_PATTERN_REJECTED |
| Narrow detail missing limitation cue | NARROW_DETAIL_STYLE_CHECK_FAILED, exact option/index/assessment |
| Narrow detail denying mention | NARROW_DETAIL_STYLE_CHECK_FAILED / denial-of-mention rule |
| Keyed option unsupported or invalid enum | CORRECT_OPTION_STATUS_INVALID |
| Extra supported distractor or invalid distractor enum | DISTRACTOR_STATUS_INVALID |
| Generic correct explanation | CORRECT_EXPLANATION_STYLE_INCOMPATIBLE |
| Generic option explanation | DISTRACTOR_EXPLANATION_STYLE_INCOMPATIBLE |
| Unexpected local relationship exception | UNKNOWN_RELATIONSHIP_FAILURE; no exception message |

Tests assert exact fixed subreason/type/assessment/rule, first gate, and no prose leakage. They inject diagnostic failures, malicious unknown enum/field values, oversized result arrays and a too-small byte cap. They verify first-failure retention and production gating. Invented fixtures are not used to manufacture missing real response data or claim provider accuracy.

## 9. Migration 008 and WHY preservation

Migration 008 remains byte-identical to the task baseline; migration 009 was not created. No live SQL was executed. Isolated 001–008 regression preserves schema/RLS/Storage restrictions, metadata CHECK, atomic commit/rollback and safe action recovery.

Correct WHY, selected-distractor WHY, all four distinct assessments, unique key, semantic grounding requirement, historical limited fallback and completed-owner authorization remain. No generic-rich fallback was introduced. The previous real failure remains unresolved until a future capture supplies exact structural evidence.

## 10. Final regression

| Check | Result |
| --- | --- |
| New observability tests | 8 pass |
| Full backend (includes the 8 new tests) | 416 pass, 0 failed |
| Full frontend | 316 pass, 23 files |
| SQL/PGlite migrations 001–008 | 59 pass, 0 failed, 1 skipped |
| Internal R-01–R-13 reliability observations in backend run | 91 PASS |
| Validator differential parity | 153 invented cases match |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| git diff --check | PASS |

SQL skip: true simultaneous multi-connection lock contention, unavailable in single-connection PGlite; serialized competition and rollback remain tested. Build retains the existing non-blocking large-chunk warning. Existing true WHY, security/ownership, reference/reason, suitability/history, atomicity and idempotency suites pass. Suite totals overlap and should not be summed as unique cases.

Evidence logs/JSON use `reading-semantic-review-observability-*` in this directory. Earlier reports/evidence are preserved. No live mutation or real-provider test was run.

## 11. ONE future controlled capture

These are instructions for the next separately authorized manual test; no test is executed here.

1. Use the local backend with this instrumentation and the already-live migration 008. Set `APP_ENV=development` (or test), `GENERATION_DIAGNOSTICS=true`, and `GENERATION_DEEP_DIAGNOSTICS=true`. Restart the local backend so its configuration is loaded. Keep the frontend's existing Student authorization and private-material path.
2. Generate **one new Reading action** manually. Do not Retry the earlier failed action `b2c3d9f8-8fb8-4037-ae49-32114e7a6b76`, clear history or run an automated loop. The normal pipeline may use its existing maximum of three logical requests; do not initiate another action if it fails.
3. Retain the request ID and resulting HTTP status only. Inspect the matching ignored local file `backend/.diagnostics/private/<request_id>.json` locally. Do not paste the full file, provider body or private prose. If no capture was produced, inspect whether the opt-in gates, lock or size cap prevented capture; do not trigger another paid request just to compensate.
4. For failure, extract only the structural output row's `first_failure`, authoritative type, option assessment enums, presence/length buckets and style-check results. The normal subreason should agree with that first gate. These facts can now distinguish disallowed status from allowed status rejected by lexical/style validation.
5. For success, confirm the normal completed-owner review still shows grounded correct WHY and selected-distractor WHY, and that pre-submit responses contain no metadata/key. Do not infer semantic prose accuracy from the enum-only snapshot alone.
6. Disable `GENERATION_DEEP_DIAGNOSTICS` after that single capture and restart the local backend. Keep captured files private and ignored. No production environment should enable deep capture.

## Task files

Modified existing production files:

```text
backend/app/core/deep_generation_diagnostics.py
backend/app/core/verifier_diagnostics.py
backend/app/services/reading_semantics.py
backend/app/services/semantic_review_contract.py
```

New code/tests:

```text
backend/app/core/semantic_review_diagnostics.py
backend/tests/test_semantic_review_observability.py
```

New report and offline evidence/runners:

```text
docs/reading-semantic-review-observability.md
docs/reading-semantic-review-observability-baseline.json
docs/reading-semantic-review-observability-preservation.json
docs/reading-semantic-review-observability-backend-check.py
docs/reading-semantic-review-observability-sql-check.mjs
docs/reading-semantic-review-observability-evidence-redirect.cjs
docs/reading-semantic-review-observability-focused.log
docs/reading-semantic-review-observability-backend.log
docs/reading-semantic-review-observability-frontend.log
docs/reading-semantic-review-observability-sql.log
docs/reading-semantic-review-observability-sql-evidence.json
docs/reading-semantic-review-observability-expected-catalog.json
docs/reading-semantic-review-observability-suite-phase16f2b-audit-evidence.json
docs/reading-semantic-review-observability-typescript.log
docs/reading-semantic-review-observability-compile.log
docs/reading-semantic-review-observability-build.log
docs/reading-semantic-review-observability-diff.log
```

The inherited dirty working tree remains; it is not represented as this task's changed-file list.

**SEMANTIC REVIEW OBSERVABILITY COMPLETE — READY FOR ONE CONTROLLED CAPTURE**
