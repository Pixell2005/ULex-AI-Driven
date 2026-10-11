# ULex Reading semantic reason contract fix

**SEMANTIC REASON CONTRACT FIXED — READY FOR CONTROLLED REAL ACCEPTANCE**

The forward request contract is aligned. This does **not** mean the historical
failed batch is now acceptable or that another real provider request has passed.
No provider call, database write, deployment, commit, push or Phase 16F.3 work
was performed.

Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`.
The extensive inherited working-tree changes were preserved.

## 1. Exact real mismatch

The bounded private structural capture for
`ca31fa8a-cd59-4a1c-b6f7-aa114698d3cf` is complete and untruncated.
Transport returned HTTP class `2xx`, finish reason `stop`, with content and no
refusal. Expected and returned counts are both **16**. The failure is
`VERIFIER_REASON_TYPE_MISMATCH` at `VERIFIER_RESULT_RELATIONSHIPS`.

| Question type | Verdict | Incompatible reason | Count |
| --- | --- | --- | ---: |
| detail | SUPPORTED | SUPPORTED_CONTEXTUAL_DEFINITION | 3 |

All 16 captured results declare uniqueness and match their original proposed
key. There is no transport, count, truncation or wrong-key explanation for this
specific failure. No private question, option, passage or evidence is included
in this report or aggregate artifacts.

## 2. Responsibility and semantic interpretation

The three Detail questions do not contain the checked meaning/definition task
markers; all three selected answer strings occur in their supplied contexts.
One question contains quotation marks, which alone do not make it Vocabulary.
These are aggregate local structural/text-pattern observations, not a new
semantic verdict or a human adjudication of all four options.

`SUPPORTED_CONTEXTUAL_DEFINITION` describes a Vocabulary contextual-sense task.
It is inappropriate for these declared Detail tasks under the intended
type-aware contract. A factual answer being copied from context is compatible
with `SUPPORTED_PARAPHRASE`, including exact factual restatement. This does not
establish that the answers themselves are wrong: the provider may have labeled
otherwise correct support with the wrong category.

The provider violated the intended type-aware reason classification. ULex also
contributed: its prompt said only “compatible SUPPORTED reason,” without
enumerating the mapping, and its schema permitted the incompatible combination.
The parser was not demonstrably too narrow for these captured Detail tasks.
The fix makes the intended classification explicit and enforceable rather than
retrospectively treating Vocabulary reasons as valid for all Detail questions.

## 3. Old three-layer disagreement

| Layer | Before | After |
| --- | --- | --- |
| Instructions | Type-aware semantic guidance, but no exact positive reason table | Same semantic guidance plus the generated exact matrix |
| Schema | Independent verdict/reason enums; any fixed reason could accompany any index | Per-pool index/verdict/reason branches from the matrix |
| Parser | Handwritten singleton positive mapping; shared negatives | Membership in that same canonical matrix |

Another small discrepancy existed: the prompt required `UNCERTAIN` for multiple
defensible options, while the parser already accepted the negative reason with
either `CONTRADICTED` or `UNCERTAIN`. The wording now permits `CONTRADICTED` when
the proposed answer is also contradicted. Both outcomes still reject the
candidate. Acceptance behavior is unchanged.

## 4. Canonical reason matrix

`reading_reason_contract.py` owns the immutable mapping and fixed enums.

| Question type | Allowed SUPPORTED reason |
| --- | --- |
| detail | SUPPORTED_PARAPHRASE |
| vocabulary | SUPPORTED_CONTEXTUAL_DEFINITION |
| main_idea | SUPPORTED_MAIN_IDEA |
| cause_effect | SUPPORTED_CAUSAL_RELATION |
| inference | SUPPORTED_CONSERVATIVE_INFERENCE |
| sequence | SUPPORTED_PARAPHRASE |
| purpose | SUPPORTED_PARAPHRASE |
| interpretation | SUPPORTED_PARAPHRASE |
| implication | SUPPORTED_CONSERVATIVE_INFERENCE |

For **every** listed type, `CONTRADICTED` and `UNCERTAIN` allow all eleven shared
negative reasons: `WRONG_ENTITY`, `WRONG_QUANTITY`, `WRONG_TIME`,
`NEGATION_CONTRADICTION`, `DIRECTION_CONTRADICTION`,
`UNSUPPORTED_CAUSAL_RELATION`, `UNSUPPORTED_MOTIVE_OR_PREFERENCE`,
`WRONG_CONTEXTUAL_SENSE`, `OVERBROAD_CLAIM`, `MULTIPLE_DEFENSIBLE_OPTIONS`,
`INSUFFICIENT_SUPPORT`.

The positive acceptance matrix is unchanged for all nine known CEFR blueprint
types. General semantic errors are not artificially confined to one type.
There is no new lexical/NLP acceptance rule, synonym list or semantic bypass.

## 5. Implementation and strict schema alignment

The exact prompt table is generated from the mapping, grouping identical
combinations for compactness. Parser relationship validation uses
`allowed_reasons`. The schema builder receives the actual pending pool and
groups server-owned candidate indices by their allowed verdict/reason sets.
It emits at most seven nested `anyOf` branches, with no provider-owned type
field, extra output field, schema repair or additional request.

The official [Structured Outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat)
supports nested `anyOf` with valid strict object branches; the root stays an
object. No unsupported `if`, `then`, `else`, `allOf`, `not` or dependent-schema
construct was introduced. Each branch requires all five existing fields and
forbids extras. Result array bounds equal the actual batch count; local index
coverage/duplicate checks remain necessary.

Negative branches require `unique_answer=false` and a null supported index,
matching the parser. Positive branches retain boolean uniqueness and nullable
indices so a valid negative outcome about uniqueness or the proposed key can
be observed and rejected locally without becoming a contract error.

Offline checks validate the emitted schema subset, exhaustive schema/parser
agreement and SDK model serialization, including a 20-candidate pool.
SDK validation is not a live provider capability test; the next controlled
request must confirm actual provider acceptance of the new schema.

## 6. Historical real-batch offline replay

The replay reconstructs the original five result fields from the bounded
structural projection only after checking required fields, extra-field counts,
indices and completeness. No captured verdict, reason, uniqueness value or key
is replaced. One-item validation views only reindex the local candidate to zero;
the complete 16-result replay preserves all original indices.

| Measure | Count/result |
| --- | ---: |
| Results structurally valid under corrected relationship contract | 13 |
| Results genuinely contract-invalid | 3 |
| Captured SUPPORTED | 16 |
| Captured CONTRADICTED | 0 |
| Captured UNCERTAIN | 0 |
| Uniqueness/key failures | 0 |
| Relationship-only retained main_idea | 4 |
| Relationship-only retained vocabulary | 3 |
| Relationship-only retained cause_effect | 4 |
| Relationship-only retained inference | 2 |
| Relationship-only retained detail | 0 |

The full unchanged batch fails the corrected schema and parser with
`VERIFIER_REASON_TYPE_MISMATCH`. A valid B1 blueprint is unavailable because
Detail is missing. **Nothing is persisted, converted into a practice session,
or accepted as a partial batch.** These counts describe recorded provider
judgments and contract compatibility, not independently measured semantic
accuracy. The fix prevents the old ambiguous contract going forward; it does
not manufacture a passing historical output.

## 7. Candidate versus batch failures and preservation

Valid `CONTRADICTED`/`UNCERTAIN` results reject only their candidate. A positive
reason with non-unique answers or a mismatched proposed key also rejects only
the candidate; the key is never repaired. Multiple defensible options remain a
rejection. Mixed valid rejection/approval batches retain eligible approvals.

Unknown fields/enums, duplicate/missing indices, impossible positive type/reason
combinations, incompatible verdict/reason pairs, and impossible negative field
relationships fail the whole verifier contract. No incomplete verification
returns approvals or reaches persistence. No fourth provider call or fallback
was added.

Hash checks preserve `target_word`, `context_for`, `factual_veto`, `prepare`,
`payload`, `finalize`, server passage and exercise design. Generation/history
scheduling is untouched and its existing source-preservation test passes.
The three-call ceiling, four-option generation, contextual semantic requirement,
uniqueness, factual veto, JWT, ownership, private storage, answer-key isolation,
idempotency and other skills are unchanged. Security/persistence/frontend/SQL
regressions continue to pass.

## 8. Regression results

| Check | Result |
| --- | --- |
| Full backend | **353 passed** |
| New reason contract tests | **5 methods passed; 432 type/verdict/reason combinations** |
| Full frontend | **256 passed, 20 files** |
| Isolated SQL/PGlite | **49 passed, 0 failed, 1 skipped** |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| git diff --check | PASS |

The full backend run includes semantic verifier/observability, provider contract,
server-passage/reference, diagnostics, actions/idempotency, critical/remaining
reliability and security tests. The new exhaustive matrix covers all nine
types, all positive and general negative reasons, invalid cross-type positives,
opposite-verdict reasons, wrong keys, non-uniqueness, mixed rejection batches,
reordered results, strict SDK schema serialization and actual mocked request
arguments. Frozen prior parser decision-parity tests still pass.

The first backend run had one failure in a new test's SDK serialization
assertion: Pydantic uses `schema_` internally and requires `by_alias=True` to
compare the API wire field `schema`. Correcting that assertion was followed by
a passing full 353-test rerun. No production acceptance rule was relaxed for it.

The SQL skip is true simultaneous multi-connection lock contention: PGlite has
one connection. Competing finalization/row-lock behavior remains tested. The
existing build warning about a JavaScript chunk over 500 kB is non-blocking.
Live semantic acceptance and provider enforcement of the new schema are
deliberately **not run**. All provider responses in tests are invented mocks.

## 9. Exact changed files and evidence

Production:

- `backend/app/services/reading_reason_contract.py` — new canonical contract.
- `backend/app/services/reading_semantics.py` — derived instructions/schema and
  canonical parser membership.

Tests:

- `backend/tests/test_reading_reason_contract.py` — new exhaustive tests.
- `backend/tests/test_reading_semantic_verifier.py` — schema test passes its pool
  and asserts its actual result bound.
- `backend/tests/test_reading_verifier_observability.py` — exclude the intentionally
  replaced schema from historical hashes; normalize only the intentional
  multiple-options wording before checking the unchanged base instruction hash.
  Existing observability and frozen parser-parity coverage remains.

Report/replay/check artifacts are in `docs/reading-semantic-reason-contract-*`:
this report, the local replay script and aggregate JSON, preservation JSON,
offline check runner and generated backend/frontend/SQL runners, redirected
suite evidence, expected SQL catalog, aggregate check JSON, and individual
backend/frontend/SQL/TypeScript/compile/build/diff logs. Earlier evidence was
preserved. No frontend production code, migration, database policy, deployment
or live object was changed.

## 10. One future controlled Reading acceptance

1. Restart the local backend on `development` to load this fix. Keep the same
   Student, material, CEFR level, history and provider configuration. Do not
   reset history or alter reference/generation behavior.
2. For this local capture only, use `APP_ENV=development`,
   `GENERATION_DIAGNOSTICS=true` and `GENERATION_DEEP_DIAGNOSTICS=true` with the
   existing ignored private capture directory. Never enable private deep capture
   in production or share its contents.
3. After authorizing the paid action, submit **one fresh Reading generation**.
   Do not press Retry, refresh to regenerate or initiate another skill.
   The existing schedule remains at most two generation calls plus one verifier.
4. Record only HTTP status and request ID publicly. Inspect the matching local
   traces for call count, measured history branch, verifier transport return,
   finish/refusal/count metadata and `VERIFIER_COMPLETE` or the exact fixed
   failure substage/reason. A schema rejection is a failure to investigate,
   not permission to broaden the matrix or automatically retry.
5. If the response succeeds, verify five mechanically and semantically approved
   questions satisfy the current blueprint, one durable practice exists, keys
   remain backend-only, and the server passage remains authoritative. Review
   all four options locally before claiming real semantic quality. If valid
   candidate rejections leave the blueprint incomplete, retain the existing
   fail-closed outcome and distinguish it from malformed verifier output.
6. If it fails, confirm no new incomplete practice was persisted. Preserve the
   bounded local capture, report only aggregate/fixed-enum findings, disable
   deep capture, and stop. Do not perform an automatic second paid request,
   deployment, commit, push or Phase 16F.3 work.

This task stops before that real acceptance action.
