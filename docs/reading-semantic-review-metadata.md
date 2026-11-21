# Reading semantic review metadata and grounded WHY feedback

**Verdict: READING SEMANTIC WHY FEEDBACK COMPLETE — READY FOR CONTROLLED REAL TEST**

Implementation and offline acceptance are complete. Migration 008 has **not** been applied live. No real provider request, deployment, commit, push, history rewrite or other phase was performed.

Git baseline: `development`, HEAD `4be1b92`. The checkout already contained substantial changes from earlier work. The task-local baseline and preservation evidence distinguish this task's changes from that inherited working tree.

## 1. Previous blocker

The existing dynamic Result experience could identify the correct and selected answers but could only offer comparison templates. The generation pipeline discarded semantic context and option-specific justifications. A frontend template could not truthfully explain WHY an answer was supported or why the actual selected distractor was inferior.

## 2. Persisted-data limitation

Before this task, exercise questions retained question text, options, server-only key and passage, but lacked durable authoritative Reading type, semantic explanations and validated context provenance. Practice sessions retained completion, selections and score. Productive feedback uses the existing `_ulex_review_v1` payload; that contract remains unchanged. Historical Reading records cannot acquire genuine semantic explanations without reconstruction, which this task deliberately does not perform.

## 3. Generation-time data available

The existing pipeline has authoritative question type, question/options/proposed key, evidence/reference identities, bounded context, server-owned passage, semantic verdict, supported option, reason code, uniqueness and factual veto. Vocabulary candidates also carry their contextual target. Review uses the same bounded context supplied to the existing verifier. Server validation binds accepted public metadata to the final passage; provider-supplied evidence identifiers are not trusted as provenance.

## 4. No-chain-of-thought design

The verifier requests short public pedagogical justifications only. It explicitly forbids reasoning steps, hidden reasoning, scratchpads and deliberation. No free-form analysis field exists. Explanations reject internal identifiers, enum terminology, provider terminology, URLs and recognizable deliberation patterns. These textual guards are defense in depth, not a claim that regexes can prove semantic grounding or detect every possible unwanted formulation.

## 5. Existing verifier extension

The existing batch call now returns `correct_answer_explanation` and four `option_assessments` for accepted candidates. Rejected candidates use null/empty review fields. Existing verdict, uniqueness, proposed-key agreement, reason/type matrix, factual veto and reference checks run first. Review metadata cannot rescue a rejected candidate. Missing or malformed metadata fails closed; no review-repair request is added. Mechanical finalization, blueprint and candidate selection remain authoritative.

## 6. Correct-answer explanation contract

Natural English, normally one or two short sentences, maximum 240 characters. The explanation must identify the relevant fact, contextual meaning, relationship or supported conclusion. Blank, overlong, answer-only, circular and generic comparison guidance is rejected. Metadata validation cannot independently prove every factual claim in arbitrary English: semantic grounding remains the responsibility of the existing context-bounded semantic verifier.

## 7. Distractor explanation contract

Every option requires a distinct non-empty explanation, maximum 180 characters. Exactly four unique indices cover 0–3. The completed review chooses only the explanation for the Student's actual wrong selection. A correct selection does not receive a wrong-answer explanation. No generic rich-review fallback is permitted when stored metadata is present but invalid.

## 8. Option assessment model

The canonical internal enum has eight values: `SUPPORTED`, `CONTRADICTED`, `NOT_SUPPORTED`, `PARTIAL_OR_TOO_NARROW`, `TOO_BROAD`, `WRONG_CONTEXTUAL_SENSE`, `WRONG_CAUSAL_DIRECTION`, `UNSUPPORTED_INFERENCE`. Exactly the keyed option must be `SUPPORTED`; multiple supported options are rejected. The other statuses are restricted by authoritative type. These enums are never projected to Student review.

## 9. Question-type rules

| Type | Required public meaning | Additional compatible assessment |
| --- | --- | --- |
| Detail | Explain the relevant source fact | Base statuses |
| Main Idea | Whole passage versus a mentioned narrow detail | PARTIAL_OR_TOO_NARROW |
| Vocabulary | Meaning in the supplied context | WRONG_CONTEXTUAL_SENSE |
| Cause/Effect | Cause or condition and result, preserving direction | WRONG_CAUSAL_DIRECTION |
| Inference | Supporting clues and cautious conclusion | UNSUPPORTED_INFERENCE |
| Sequence | Supported event order | Base statuses |
| Purpose | Supported purpose | Base statuses |
| Interpretation | Context-supported interpretation | Base statuses |
| Implication | Context-supported cautious implication | UNSUPPORTED_INFERENCE |

Base statuses are support, contradiction, lack of support and excessive breadth. B1's five primary types have invented concrete WHY fixtures. All nine types remain represented in the schema, server contract and authoritative UI focus labels. Type-specific style checks supplement the semantic verifier; they do not replace it.

## 10. Strict schema

The existing reason/type `anyOf` response branches retain their approval rules and now require bounded explanation fields and strict option objects. All objects reject additional properties. Supported rows require four assessments; negative rows require null/empty metadata. Schema and parser both enforce the contract. [OpenAI Structured Outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat) informed the strict required-fields and bounded nested-schema design. No model or SDK retry setting was changed.

## 11. Persistence and Storage design

One nullable JSONB column, `exercise_questions.review_metadata`, holds version 1 metadata: authoritative type, correct explanation, four option assessments and server-owned evidence provenance. Only the final five selected questions are persisted. Their metadata is included in the existing atomic session/questions/action RPC. No new Storage objects or Storage policy changes are introduced. The safe generation response and durable recovery response exclude review metadata and answer keys.

## 12. Manual migration

`supabase/migrations/008_reading_semantic_review.sql` is transactional and safely reapplies after 001–007. It adds the nullable column, a pure immutable validator with explicit secure `search_path`, a nullable historical CHECK and the updated existing persistence RPC. Validator/RPC execution remains service-only; browser access is not granted. It uses PostgreSQL's core SHA-256 function without introducing an extension dependency.

The migration has **not** been applied live. Apply it manually before running the updated backend against the database. Coordinate the backend change and SQL application, pausing Reading generation during that transition: the old backend cannot supply the newly required metadata for new Reading writes, while the new backend needs the new column. Previously committed actions can still recover their safe responses. There is no historical UPDATE or answer-key rewrite.

## 13. Historical fallback

Old rows remain NULL and readable. Their review declares `legacy_review=true` and explicitly says a detailed explanation is unavailable for that attempt. Existing limited comparison guidance remains available without being labeled as semantic WHY. Rich metadata that is malformed raises a controlled failure rather than silently becoming legacy feedback. Listening's prior objective review remains unchanged.

## 14. Completed-review API

Existing answer/correctness fields remain available after authorized completion. Rich Reading adds `legacy_review=false`, authoritative `question_type`, `explanation`, optional `selected_explanation` and optional exact `evidence`. The projection returns only the correct explanation and the actual selected distractor explanation. It does not return the other option assessments, raw metadata, provenance/hash, evidence IDs, semantic verdict/reason enums or `correct_index`. Correct-answer display after completion is intentional.

## 15. Pre-submission answer-leak verification

Ownership and completion gates run before rich review access. Tests deny unfinished sessions, a different Student and Teacher access. Generation and action recovery projections contain no metadata, key or explanation. The frontend receives semantic WHY only through the completed-review API; it has no generation payload or pre-submit state containing the new metadata. Isolated SQL denies question/metadata reads to anon, Student, Teacher and Admin browser roles.

## 16. Dynamic Result integration

The existing score bands, dynamic message, counts, strengths/priorities, skill copy, navigation, responsive layout and native review accordions remain. Rich correct cards show “Why is this correct?”; rich incorrect cards show both “Why is the correct answer correct?” and “Why isn't your answer the best choice?”. Tips remain secondary. Rich breakdowns use authoritative type instead of guessing from question wording. Result page and Reading exercise layout files were not changed by this task.

## 17. Evidence behavior

The server records exact bounded context offsets and a SHA-256 hash of the authoritative passage. Local contexts allow an exact passage excerpt; passage-scoped Main Idea, Purpose, Interpretation and Implication review does not manufacture a short quotation. Bounds are 1,600 characters for local context and 3,000 for passage context. Stored validation rechecks hash, offsets and scope. Identical repeated contexts resolve deterministically to their first exact occurrence. Internal evidence identities never reach the UI.

## 18. Provider-call and token budget

Maximum 20 candidates, maximum three logical generation requests, one existing semantic-verification call and SDK retry zero remain. No evaluation-time provider call is introduced. The verifier output budget increases from 4,000 to 12,000 tokens; response text cap increases from 24,000 to 60,000 characters. The existing 45-second deadline remains. Truncation, malformed output, refusal or transport failure fails closed without a fourth request.

The 20-candidate strict schema grows from 3,996 to 7,943 bytes. A synthetic response with all explanation fields at their bounds is 28,311 bytes; an approximate ordinary-English byte/3 estimate is 9,437 tokens. This is sizing evidence, not a tokenizer guarantee or latency measurement. Longer output can increase cost/latency even though call count is unchanged. A controlled real acceptance must verify this budget and quality.

## 19. Safe observability

Normal diagnostics add an expected-metadata boolean, bounded valid/invalid candidate counts and fixed `SEMANTIC_REVIEW_*` failure enums: missing/long explanation, wrong count, duplicate index, invalid status, unsupported key, multiple supports, missing distractor explanation, incompatible type, malformed metadata, prohibited text, generic explanation and invalid provenance. No prose, option text, passage, token or provider body is added to normal logs. Deep diagnostics recognize the new field structure but do not capture explanation bodies through this extension.

## 20. True WHY acceptance

Invented fixtures cover Detail, Main Idea, Vocabulary, Cause/Effect and Inference with source-specific explanations. Each of the four selected options is exercised; different distractors select different explanations. Guards reject answer-only/circular/comparison-only patterns. Main Idea explains narrow detail versus whole topic, Vocabulary explains contextual meaning, Cause/Effect explains the relation, and Inference uses cautious clues. UI tests cover all six attainable scores, all-correct/all-wrong/mixed reviews, legacy disclosure and malformed-rich denial. These prove contracts and display behavior, not real-model semantic accuracy.

## 21. Security and atomicity

Route tests prove sanitized completed-owner review, incomplete/wrong-owner/Teacher denial, no generation leak and failure before persistence when one final question lacks metadata. SQL tests seed actual pre-008 completed rows and prove unchanged passage/key/score/answers and NULL metadata after applying 008 twice. Rich sessions/questions/metadata/action commit together; a late malformed question rolls everything back. Idempotent recovery remains safe. Direct malformed service writes fail the CHECK. Browser grants and secure search paths remain intact; catalog comparison confirms prior RLS policies, triggers and bucket configuration unchanged.

## 22. Final regression results

| Check | Final result |
| --- | --- |
| Full backend unittest discovery | 408 passed, 0 failed |
| Full frontend Vitest | 316 passed, 23 files, 0 failed |
| Isolated PostgreSQL/PGlite, migrations 001–008 | 59 passed, 0 failed, 1 skipped |
| Internal reliability audit observations (included in backend run) | 91 PASS |
| Browser preview: 360/1366 px, scores 0/40/100, normal/reduced motion | 12 passed, 0 failed |
| TypeScript `tsc --noEmit` | PASS |
| Python compileall app/tests | PASS |
| Frontend production build | PASS |
| `git diff --check` | PASS |

SQL skip: true simultaneous multi-connection lock contention; PGlite is single-connection. Serialized competing requests and transaction rollback were tested. SQL uses fixture Auth/Storage schemas and platform-style service grants in an isolated database, not live Supabase. Browser previews use invented local fixtures, with keyboard accordion behavior and no horizontal overflow. Screenshots accompany the browser evidence. The build retains a non-blocking large-chunk warning. Live migration, real-provider semantic accuracy/latency and production acceptance are not claimed.

Evidence: `reading-semantic-review-backend.log`, `reading-semantic-review-frontend.log`, `reading-semantic-review-sql-evidence.json`, `reading-semantic-review-browser-evidence.json`, `reading-semantic-review-preservation.json`, `reading-semantic-review-budget.json` and `reading-semantic-review-build.log` in this directory. Reliability observations are in `reading-semantic-review-suite-phase16f2b-audit-evidence.json`. Counts overlap by suite; they are not summed into a misleading single total.

## 23. Exact task changes

Existing production files modified:

```text
backend/app/core/deep_generation_diagnostics.py
backend/app/core/verifier_diagnostics.py
backend/app/routes/ai.py
backend/app/routes/evaluate.py
backend/app/services/exercise_design.py
backend/app/services/learning_review.py
backend/app/services/reading_semantics.py
frontend/src/components/LearningReview.tsx
frontend/src/components/ResultExperience.tsx
frontend/src/lib/backend.ts
frontend/src/lib/resultExperience.ts
frontend/src/lib/review.ts
```

New production files:

```text
backend/app/services/semantic_review_contract.py
supabase/migrations/008_reading_semantic_review.sql
```

Existing test files updated to supply the now-required mocked metadata and preserve unaffected contracts:

```text
backend/tests/generation_test_support.py
backend/tests/test_reading_semantic_verifier.py
backend/tests/test_reading_reason_contract.py
backend/tests/test_reading_verifier_observability.py
backend/tests/test_reading_suitability.py
backend/tests/test_reading_reference_cardinality.py
backend/tests/test_reading_passage_variety.py
backend/tests/test_critical_reliability.py
backend/tests/test_phase16e2a_security.py
backend/tests/test_phase16f1_generation.py
```

New tests and preview files:

```text
backend/tests/test_semantic_review_metadata.py
backend/tests/semantic_review_sql.mjs
frontend/tests/semantic-why-review.test.tsx
frontend/tests/semantic-why-fixtures.ts
frontend/tests/semantic-why-preview.html
frontend/tests/semantic-why-preview.tsx
```

New task report, check runners and evidence:

```text
docs/reading-semantic-review-metadata.md
docs/reading-semantic-review-baseline.json
docs/reading-semantic-review-preservation.json
docs/reading-semantic-review-backend-check.py
docs/reading-semantic-review-backend.log
docs/reading-semantic-review-focused.log
docs/reading-semantic-review-evidence-redirect.cjs
docs/reading-semantic-review-frontend.log
docs/reading-semantic-review-frontend-evidence.json
docs/reading-semantic-review-sql.log
docs/reading-semantic-review-sql-evidence.json
docs/reading-semantic-review-expected-catalog.json
docs/reading-semantic-review-suite-phase16f2b-audit-evidence.json
docs/reading-semantic-review-budget.json
docs/reading-semantic-review-build.log
docs/reading-semantic-review-diff.log
docs/reading-semantic-review-browser.mjs
docs/reading-semantic-review-browser-evidence.json
docs/reading-semantic-review-mobile.png
docs/reading-semantic-review-desktop.png
```

The focused log is an earlier intermediate diagnostic run; final acceptance uses the final full backend log. Task preservation evidence records 90 existing production files unchanged and the 12 authorized existing production changes. All existing exercise-design functions, objective scoring, Reading reason/reference/suitability/history logic, authorization and Storage architecture are preserved; the dataclass merely adds an optional server-only metadata field. Prior migrations are unchanged. The full current Git status includes inherited work and must not be represented as this task's diff.

## 24. Future controlled real acceptance

One future controlled real-provider Reading acceptance is required after manual migration 008 and coordinated backend activation. Inspect a newly completed rich session for grounded correct WHY, different actual-distractor WHY, all B1 type behavior, server provenance, no pre-submit leakage, output budget/deadline and safe retry recovery. This task did not authorize or execute that paid request. No real-model quality guarantee is inferred from synthetic fixtures. No other phase is begun.

**READING SEMANTIC WHY FEEDBACK COMPLETE — READY FOR CONTROLLED REAL TEST**
