# ULex Reading reference cardinality contract fix

**READING REFERENCE CARDINALITY CONTRACT FIXED — READY FOR CONTROLLED REAL ACCEPTANCE**

The forward generation contract now enforces the existing server rule. The
historical malformed rows remain rejected. No provider request, live database
mutation, deployment, commit, push or Phase 16F.3 work was performed.

Branch: `development`. Existing inherited working-tree changes were preserved.

## 1. Confirmed real failure and affected type

The private capture for `9f06064b-7864-4915-86ca-f1454581aee1` is untruncated.
Its rejected rows and the matching normal metadata trace confirm:

| Attempt | Returned | Parsed | Cumulative retained | Rejected Vocabulary rows | References per rejected row |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 8 | 8 | 2 | 2 |
| 2 | 10 | 0 | 8 | 10 | 2 |

All **12** rejected rows are `vocabulary`, with
`multi_unit_allowed_for_type=false` and two references. Retained types after
both attempts are `detail`, `main_idea`, `cause_effect`, `inference`.

The reported HTTP outcome is `422 generation_invalid`, final stage
`CANDIDATE_VALIDATION`. The trace confirms two provider calls. There is no
semantic verifier input in the private capture: the missing Vocabulary
blueprint prevents the verifier call. No private questions/options/evidence are
printed or exported in the aggregate replay or report.

## 2. Initial versus top-up

Both paths use `reading_generation_messages` and the same
`reading_contract.response_format` builder. Initial B1 generation requests all
five blueprint types and budgets ten candidates across them. Once the eight
non-Vocabulary candidates are pending, missing-type logic requests only
Vocabulary; its ten-candidate budget therefore belongs entirely to Vocabulary.
This is intentional and unchanged.

The actual top-up request path is verified offline through mocked generation:
the second request has `requested_types=['vocabulary']`. The historical
capture's ten Vocabulary rejections agree with that control flow. The original
outgoing request body was not separately retained in this capture.

There was no separate broken top-up implementation: both paths shared the
same over-permissive evidence schema. Differences remain limited to requested
types, their candidate allocation, attempt/history data and existing pending
context. Both retain candidate ceiling 10, exactly four options, the same
server-owned passage/catalog, and the same type-specific citation rules.

## 3. Old prompt/schema/validator mismatch

| Layer | Before | After |
| --- | --- | --- |
| Prompt prose | Said Detail/Vocabulary use one local unit | Exact per-request type cardinality generated from the canonical mapping |
| Prompt JSON metadata | Generic `minItems=1,maxItems=2` | Keeps global bounds and adds explicit canonical `by_question_type` rules |
| Strict schema | Every type could emit 1–2 IDs | Nested branches couple question_type to its own ID bounds |
| Server resolver | One ID for Detail/Vocabulary; 1–2 only for main_idea/cause_effect/inference | Same limits, obtained from the canonical mapping |

Thus two-reference Vocabulary rows were schema-valid even though prompt prose
discouraged them and the server correctly rejected them. This was a generation
contract gap, not a semantic-verifier failure. The fix does not expand what the
server accepts.

## 4. Canonical cardinality matrix

`reading_reference_contract.py` supplies one immutable mapping. Its maximum
global count and each type's multi-unit flag are derived from the mapped bounds.

| Question type | Minimum | Maximum | Multi-unit allowed |
| --- | ---: | ---: | --- |
| detail | 1 | 1 | No |
| vocabulary | 1 | 1 | No |
| main_idea | 1 | 2 | Yes |
| cause_effect | 1 | 2 | Yes |
| inference | 1 | 2 | Yes |
| sequence | 1 | 1 | No |
| purpose | 1 | 1 | No |
| interpretation | 1 | 1 | No |
| implication | 1 | 1 | No |

These are the prior server limits for all nine CEFR blueprint types. Unknown
types retain the resolver's one-unit ceiling; generation/preparation separately
reject unknown types. Vocabulary's one reference must identify the local
context supporting the tested word; generated instructions explicitly say so.
Definition wording may differ from source wording. This does not authorize
a second citation or change contextual semantic verification.

## 5. Strict schema implementation

The builder groups requested types with identical `(minimum, maximum)` pairs.
`questions.items.anyOf` contains at most two complete strict object branches:
one for single-reference types and one for the approved 1–2-reference types.
Each branch constrains both `question_type.enum` and
`evidence.evidence_ids.minItems/maxItems`. A Vocabulary-only top-up has only
the single-reference branch.

Nested `anyOf` is supported by the official
[Structured Outputs schema subset](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat).
The root remains an object, every object requires all existing fields, and
additional properties remain forbidden. No `if`/`then`/`else`, `allOf`,
`uniqueItems` or unsupported conditional keyword was added. Catalog IDs,
option count, key bounds, difficulty, question/support bounds and the existing
schema name remain unchanged.

This enforcement applies to the existing strict-model allow-list. Unknown or
fine-tuned models keep the pre-existing `json_object` fallback: exact generated
instructions and authoritative server rejection still apply, but JSON mode
cannot mechanically guarantee type/cardinality coupling. No model substitution,
capability probe, schema downgrade or extra call was introduced.

Offline schema evaluation and SDK serialization pass. A future real request
must still verify provider acceptance/enforcement; no such call was made here.

## 6. Server validation and context preservation

The resolver reads minimum/maximum from the same mapping and derives its
diagnostic multi-unit flag from the maximum. Its behavior and diagnostic
ordering remain unchanged: malformed/global count, unknown/duplicate IDs,
type cardinality, adjacency/scope and quote-consistency checks all remain.
Two-reference Vocabulary and Detail still produce
`REFERENCE_TYPE_NOT_ALLOWED` when injected as local malformed fixtures.

Main Idea may use distant endpoints under the existing semantic scope and is
judged against the bounded passage. Cause/Effect and Inference keep their
existing adjacent-or-one-intervening-unit/1600-character contiguous-span rule.
No reference union, quote repair, catalog change or passage reselection occurs.
Legacy quote compatibility remains unchanged.

Tests reverse only the canonical lookup substitutions in the resolver and
compare its complete AST to the pre-task baseline. All other passage functions
and every OpenAI service function except the generation message builder match
their pre-task AST hashes, including `_generate_reading`. Semantic verifier,
reason matrix and exercise-design file hashes are exactly unchanged.

## 7. Historical structural replay

The local replay reads existing structural `reference_facts` without changing
captured rows or exposing private text.

| Measure | Result |
| --- | ---: |
| Attempt-1 rows violating corrected cardinality | 2 |
| Attempt-2 rows violating corrected cardinality | 10 |
| Affected type | vocabulary |
| Reference count distribution | All 12 have 2 references |
| Correct Vocabulary cardinality | Exactly 1 |
| Historical rejected rows reinterpreted as accepted | 0 |
| Provider calls or persistence during replay | 0 |

Those outputs are impossible **under compliant enforcement of the corrected
strict schema**. This is a forward contract statement, not a claim of live
provider verification. The original batch remains invalid and Vocabulary
remains absent; no historical row or practice was repaired or persisted.

## 8. Regression results

| Check | Result |
| --- | --- |
| Full backend | **359 passed** |
| New cardinality contract tests | **6 methods passed**, including 36 type/count combinations |
| Full frontend | **256 passed, 20 files** |
| SQL/PGlite | **49 passed, 0 failed, 1 skipped** |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| git diff --check | PASS |

Full backend coverage includes provider contracts/top-ups, semantic verifier,
reason contract, observability, passage/reference rules, diagnostics,
actions/idempotency, critical/remaining reliability (R-01–R-13) and security.
The invented fixtures prove single-reference Vocabulary preparation,
two-reference Vocabulary/Detail rejection, allowed multi-reference preparation,
initial/top-up canonical parity, SDK serialization, and unchanged semantic code.

A malformed two-reference Vocabulary top-up exhausts two generation calls and
never reaches verification. Replacing only the invented fixture's top-up with
a valid one-reference response produces five approved questions in three
mocked calls. No real captured response or semantic verdict was fabricated.

The initial backend run passed 376 discovered tests but included 17 duplicate
tests exposed by importing a TestCase class directly. The test now imports its
module instead. The final full run reports **359 distinct tests**, all passing.

The SQL skip is true simultaneous multi-connection contention because PGlite is
single-connection; competing finalization/locking behavior remains tested.
The existing production bundle-size warning is non-blocking. Actual provider
schema enforcement and real semantic success remain deliberately untested.

## 9. Files changed

Production:

- `backend/app/services/reading_reference_contract.py` — new canonical mapping
  and generated instruction/metadata helpers.
- `backend/app/services/reading_contract.py` — type-specific strict schema branches.
- `backend/app/services/reading_passage.py` — canonical cardinality lookup,
  preserving all other resolver behavior.
- `backend/app/services/openai_service.py` — canonical generation instructions
  and per-type evidence metadata only.

Tests:

- `backend/tests/test_reading_reference_cardinality.py` — new invented contract,
  top-up, scope and preservation coverage.
- `backend/tests/test_reading_provider_contract.py` — inspect schema branches
  and assert each type's canonical bounds rather than generic properties.
- `backend/tests/test_reading_verifier_observability.py` — retain prior semantic
  checks; check untouched generation/passage functions against the pre-task
  baseline, excluding only the intentionally changed builder/resolver.

Report/evidence: this report and `docs/reading-reference-cardinality-*` baseline,
replay script/aggregate, preservation JSON, check runner, redirected backend and
frontend evidence, isolated SQL runner/catalog/evidence, aggregate check results
and backend/frontend/SQL/TypeScript/compile/build/diff logs. Earlier phase
artifacts are preserved. No semantic production file, frontend production code,
migration, RLS/Storage policy, credential or live record was changed.

## 10. One future controlled Reading acceptance

1. Restart the local backend on `development`. Keep the same Student, material,
   CEFR, history and provider configuration; do not reset anything.
2. For the single local capture, enable `GENERATION_DIAGNOSTICS=true` and
   `GENERATION_DEEP_DIAGNOSTICS=true` with `APP_ENV=development` and the existing
   ignored private directory. Do not enable deep capture in production.
3. After authorizing the paid action, initiate **one fresh Reading generation**.
   Do not Retry, regenerate on refresh or start another skill. The maximum
   remains two candidate-generation requests plus one semantic-verifier request.
4. Record HTTP status and request ID only. Inspect local metadata for the
   requested type set, candidate counts, Vocabulary reference-count distribution
   and retained blueprint. Vocabulary must have exactly one valid local ID in
   both initial and top-up output; compliant strict output must not produce two.
5. If the blueprint is complete, confirm the semantic verifier is reached and
   inspect its independent completion/failure metadata. A successful citation
   contract does not prove semantic correctness. Preserve all reason, factual,
   uniqueness and proposed-key checks, and review all four options locally
   before claiming real semantic acceptance.
6. On success, confirm five approved questions, the unchanged server passage,
   one durable practice and backend-only answer keys. On failure, confirm no
   incomplete practice persists, distinguish candidate-reference rejection from
   schema transport or semantic failure, preserve local bounded evidence and
   stop without another paid request or automatic repair.
7. Disable deep capture afterward and report aggregate/fixed-enum evidence only.
   Do not commit, push, deploy or begin Phase 16F.3.

This task stops before that future real acceptance action.
