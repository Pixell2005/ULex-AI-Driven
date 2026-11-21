# Reading provider-contract hardening

**PROVIDER CONTRACT HARDENED — READY FOR ONE FINAL DEEP READING ACCEPTANCE**

This verdict covers implementation and offline validation. Real-provider success
is still unverified. No paid provider request or acceptance action was executed.

## Scope and Git baseline

Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`.
The working tree already contained 299 modified/untracked entries on entry.
Existing work was preserved. No commit, push, deployment, history reset, session
reset, CEFR/material change, database mutation, or Phase 16F.3 work occurred.

## 1. Real deep-capture baseline

The existing sanitized analysis of request
`8ffea716-0910-4e9a-8a80-3579a7d4a9ed` established 22 returned rows,
one retained question, and 21 rejected candidates over three provider calls.
Primary rejections: INVALID_OPTIONS 9, ANSWER_NOT_SUPPORTED 7,
EVIDENCE_NOT_IN_PASSAGE 4, INVALID_STRUCTURE 1.
The authoritative passage was server-selected; all observed R references were
catalog-valid. There was no shared passage failure or confirmed resolved-span
corruption. No private capture content was copied into this report.

## 2. Confirmed three-option failure

All nine INVALID_OPTIONS candidates had exactly three options, six in attempt 2
and three in attempt 3. Another reference-rejected row also had three options.
At least 11/21 rejected rows had a confirmed structural contract defect. No
parser/schema incompatibility or false validator positive was confirmed for
the nine option failures. Seven semantic failures remain inconclusive.

## 3. Top-up ambiguity audit

The previous Reading example already showed four options and the parser required
four. No variable mechanically set options to the missing-type count. However,
the prompts/DTO used “Candidate alternatives per type” and
`alternatives_per_type`; this was a plausible language ambiguity, not a proven
cause of the real provider's behavior. Reading now uses `candidate_count`,
`candidate_count_by_type`, and `option_count`. Initial and top-up prompts explicitly
state that counts of candidates, missing types, and answer options are unrelated.
Listening's existing source-selection contract remains unchanged.

## 4. Structured schema mechanism

Local configuration inspection found `gpt-4o-mini` and OpenAI Python SDK 1.57.4.
The installed SDK exposes `ResponseFormatJSONSchema` and accepts its schema
through Chat Completions `response_format`. The configured base model supports
strict structured output according to the
[official OpenAI documentation](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat).

Reading now sends `type=json_schema`, `strict=true`, name
`ulex_reading_candidates`. All object properties are required and objects have
`additionalProperties=false`. The schema constrains question index to integer
0–9, type to requested CEFR types, difficulty to the current band, question and
option strings to contain non-whitespace, options to exactly four, integer
correct_index to 0–3, and evidence IDs to one/two catalog-enumerated strings.
The retained answer_support field is required in the provider schema and bounded
to 1–500 characters by a string pattern.

Only explicitly recognized compatible base model names select strict format;
unverified/fine-tuned models use JSON-object format with the same local guards.
This fallback is selected before a call, without a paid capability probe.
An API HTTP 400 on Reading fails closed as fixed PROVIDER_CONTRACT_FAILURE,
returning the route's safe generation_invalid response; it never downgrades
schema and retries. Refusal/incomplete output is also a fixed contract failure
within the existing three-call budget. Other transport/auth/rate errors retain
their existing safe behavior. Malformed JSON/envelopes retain the fixed
MALFORMED_PROVIDER_ENVELOPE category. No provider body is logged or returned.

Normalized option uniqueness, sequential indexes, string bounds, reference
uniqueness/adjacency/type rules, and grounding stay authoritative on the server.
Unsupported JSON-schema uniqueItems/conditional keywords were not introduced.
The existing safe legacy quote/S/P resolver compatibility path remains: it can
resolve only the server-selected displayed passage and cannot import another
source region. New provider schemas request local R IDs and prohibit quote or
passage fields; old offline compatibility fixtures may omit answer_support.

## 5. Exact four-option enforcement

Before Reading reference resolution, the mechanical boundary rejects any options
value other than a list of exactly four nonempty normalized strings, each at most
500 characters, distinct after existing normalization. It rejects missing,
noninteger (including bool/string), or out-of-range keys. Question text and band
are checked before evidence resolution; retained answer_support is bounded and
nonempty when supplied. The existing candidate parser and final five-question
parser still independently enforce options/keys and grounding.
No fourth option is synthesized and no coercion or semantic repair occurs.

## 6. Initial/top-up parity

Both paths use the same `reading_generation_messages` builder and the same
response-format builder. Top-ups narrow only requested types; the four-option
schema, key bounds, band, evidence rules, authoritative passage and R catalog
are identical. The final top-up instruction repeats EXACTLY 4 options and
`option_count=4`. Offline tests inspect both rendered prompts and actual mocked
provider-call arguments across all three attempts.

## 7. Candidate-budget terminology

Each attempt requests up to ten QUESTION CANDIDATES, allocated by
`candidate_count_by_type`; EACH candidate has exactly four answer options.
`candidate_count=10` and `option_count=4` appear in initial and top-up DTOs.
One to ten returned candidates can make progress; exactly five questions in the
CEFR blueprint are still required for a final exercise.

## 8. Reference diagnostic subreasons

Fixed reasons now cover REFERENCE_MISSING, REFERENCE_MALFORMED,
REFERENCE_DUPLICATE, REFERENCE_UNKNOWN, REFERENCE_NON_ADJACENT,
REFERENCE_TYPE_NOT_ALLOWED, REFERENCE_EXPLICIT_QUOTE_CONFLICT, and
REFERENCE_CARDINALITY_INVALID. Normal metadata contains a bounded fixed reason
counter and at most ten structural fact records per attempt:
reference_count (0–1000), duplicate_reference_flag, adjacent_reference_flag,
multi_unit_allowed_for_type, explicit_quote_present, explicit_quote_consistent.
Facts that cannot yet be established are omitted, rather than guessed.

No IDs, text, option/question content, raw exception strings, or provider bodies
enter normal metadata. The opt-in private capture also receives the fixed
reference facts/subreason and original option count before its four-option
content cap. This distinguishes five-option output from clipping and preserves
reference provenance. Invalid option rows fail before reference checks, so their
reference admissibility is not claimed to have been evaluated.

## 9. Category separation

Reading local-reference structure/admissibility errors now use INVALID_REFERENCE
with the fixed secondary reason. A known ID rejected for type, adjacency,
cardinality, duplication, or explicit quote contradiction is no longer labelled
EVIDENCE_NOT_IN_PASSAGE. Literal source/displayed membership checks retain
EVIDENCE_NOT_IN_SOURCE / EVIDENCE_NOT_IN_PASSAGE and are not weakened.
Valid references still resolve to the exact contiguous span of the authoritative
passage. Invalid rows remain isolated from good neighboring candidates.

## 10. Real-shape offline regression

All fixtures are invented. The 1→8→4 malformed regression retains the initial
valid detail question, rejects all eight and four three-option rows as
INVALID_OPTIONS, and ends safely invalid after exactly three calls. Retained
progress is 1→1→1; malformed output is never accepted.

The corrected 1→8→4 fixture uses genuinely grounded four-option questions.
Two bad inference references in attempt 2 are isolated while the other three
types make progress. Attempt 3 supplies valid inference. Retained progress is
1→4→5; all five B1 types are assembled with the same passage/catalog in three
calls. Duplicate rows do not manufacture distinct progress.

The matrix covers 27 invalid shapes: 0/1/2/3/5 options, null/string options,
empty/whitespace/nonstring/normalized-duplicate items, key -1/4/string/bool/null/
missing, malformed/missing evidence, invalid text/support bounds, difficulty,
index and type. Every shape is also tested through the mocked route: HTTP 422,
safe generation_invalid, at most three calls, no persistence RPC (only action
recovery). Valid keys 0 and 3 pass in initial and top-up paths without changing
which option is actually supported. All eight reference subreasons and private
capture provenance are exercised.

## 11. Grounding intentionally unchanged

`answer_grounding.py` was not edited. No synonyms, thresholds, entity/number/
polarity relaxation, arbitrary clause union, embeddings, or extra AI verifier
were added. The seven real ANSWER_NOT_SUPPORTED cases remain inconclusive and
were not reclassified as valid. Shape correctness does not establish semantic
correctness or guarantee success on the next real request.

## 12. Security and reliability invariants

Full regressions preserve exactly five final questions, four distinct options,
integer keys, CEFR blueprint/band, server-owned passage/catalog across attempts,
exact derived spans and existing membership/grounding safeguards, bounded three
calls with SDK retries disabled, private PDF reads, JWT/Active/ownership guards,
answer-key isolation, transactional persistence, immutable evaluation, and
R-01 through R-13. Listening, Writing, Speaking and evaluation were covered by
the full backend suite. No migrations or frontend production files were edited.
Local deep diagnostics remained disabled outside temporary test fixtures.

## 13. Checks and totals

| Check | Result |
| --- | --- |
| New focused contract/top-up/reference tests | 12 passed |
| Full backend (includes the 12 focused tests) | 298 passed, 0 failures |
| Full frontend | 256 passed across 20 files, 0 failures |
| Isolated PostgreSQL/PGlite | 49 passed, 0 failures, 1 skipped |
| TypeScript `tsc --noEmit` | PASS |
| Python compile (`app`, `tests`) | PASS |
| Production Vite build | PASS |
| `git diff --check` | PASS |
| Paid provider / real deep acceptance | NOT RUN, as requested |

The SQL skip is genuine simultaneous multi-connection contention: isolated
PGlite has one connection. Existing competing-finalization/row-lock checks pass;
this is not a claim of multi-process verification. The production build retains
the existing >500 kB chunk warning, a non-blocking size limitation.

Evidence is in `reading-provider-contract-focused-run.txt`,
`reading-provider-contract-backend-run.txt`,
`reading-provider-contract-frontend-run.txt`,
`reading-provider-contract-sql-evidence.json`, and
`reading-provider-contract-checks.json`. The backend was rerun after the final
two provenance tests were added; its final total is 298, not the earlier 296.
Earlier evidence files were preserved by prefixed offline runners.

### Files changed by this task

Production: `backend/app/services/reading_contract.py` (new),
`backend/app/services/openai_service.py`,
`backend/app/services/exercise_design.py`,
`backend/app/services/reading_passage.py`,
`backend/app/core/generation_diagnostics.py`,
`backend/app/core/deep_generation_diagnostics.py`.

Tests: `backend/tests/test_reading_provider_contract.py` (new),
`backend/tests/test_reading_server_passage.py`,
`backend/tests/test_reading_contract_fix.py`,
`backend/tests/test_reading_mixed_repair.py`,
`backend/tests/test_evidence_reference_investigation.py`.
The four existing test files changed only expectations for Reading terminology
and the corresponding prompt delimiter.

New report/runners/evidence under `docs/`:
`reading-provider-contract-hardening.md`,
`reading-provider-contract-checks.py`, `reading-provider-contract-checks.json`,
`reading-provider-contract-backend-check.py`,
`reading-provider-contract-evidence-redirect.cjs`,
`reading-provider-contract-sql-check.mjs`,
`reading-provider-contract-expected-catalog.json`,
`reading-provider-contract-sql-evidence.json`,
`reading-provider-contract-frontend-evidence.json`,
`reading-provider-contract-suite-phase16f2b-audit-evidence.json`,
and run logs with suffixes `focused-run.txt`, `backend-run.txt`,
`frontend-run.txt`, `sql-run.txt`, `typescript-run.txt`, `compile-run.txt`,
`build-run.txt`, `diff-run.txt`, each prefixed `reading-provider-contract-`.

## 14. One controlled final deep acceptance

One separately authorized controlled deep Reading acceptance is justified:
the confirmed mechanical defects are now schema-constrained, local guards remain
strict, reference provenance is available, and all offline regressions pass.
It has NOT been performed or scheduled. Keep the same Student, CEFR, material,
and history. If separately authorized, enable development-only deep diagnostics
for one normal generation action (maximum three provider calls), then disable
them again. Inspect fixed metadata first; keep private capture local. Verify
five valid questions, schema/option counts, same server passage/catalog across
top-ups, reference subreasons, grounding decisions, and successful transactional
persistence before claiming real-provider acceptance. Stop after that one action
if it fails; do not retry automatically or weaken grounding.
