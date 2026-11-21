# Reading semantic-review type contract investigation

**Verdict: BLOCKED**

The supplied real trace confirms a rich-review relationship failure, but the matching private capture discarded the values required to identify and replay it. No production fix is claimed. Changing the matrix or lexical validation without the missing operands would guess the cause and could make the already-live migration 008 reject newly accepted metadata at persistence.

Branch: `development`; HEAD `4be1b92`. The inherited working tree was already dirty. This task only adds audit/report artifacts. No provider request, failed-action retry, live database access/change, migration change, deployment, commit or push was performed.

## 1. Real failing candidate/type/status

Request `9874fadf-e9a6-45ae-af5e-a4ac7242d005`; action `b2c3d9f8-8fb8-4037-ae49-32114e7a6b76`. The supplied trace reports HTTP 422, three logical calls, two successful metadata validations and then `SEMANTIC_REVIEW_TYPE_INCOMPATIBLE` at `VERIFIER_RESULT_RELATIONSHIPS`. Persistence was not reached.

The capture has 13 server-input candidates and 13 structural output rows, with no capture truncation. The first two rows are Detail and the third row is candidate index **2**, **main_idea**, verdict **SUPPORTED**, reason **SUPPORTED_MAIN_IDEA**, unique answer true. The trace count and sequential parser make index 2 the inferred failing row. This is a trace inference, not a directly captured failure operand.

**Keyed assessment, each distractor assessment, exact rejected combination and exact failure branch are unavailable.** The capture's `semantic_verifier_output` stores field-presence information, verdict/reason, uniqueness and index relationships, but no `option_assessments` values or explanation/style check facts. Presence of those field names does not recover their contents. The terminal metadata only records the shared failure enum.

The shared enum can originate from invalid type/key, incompatible option status, narrow-detail explanation checks, or correct-answer type/style checks. Evidence provenance uses a separate failure reason and runs during finalization, after this verifier parsing stage; this trace therefore does not identify a provenance-scope failure. The available evidence cannot separate the other branches. No private question, option, key, prose, passage, evidence text or provider body is reproduced here.

## 2. Provider versus contract responsibility

| Question | Finding |
| --- | --- |
| Provider violated an explicit status contract? | UNKNOWN for this request: the actual statuses were not captured. |
| Schema permits statuses the parser rejects? | No mismatch found across the current 72 type/status combinations. |
| Schema permits text the parser rejects? | YES: schema checks bounded strings, while the parser also applies lexical rules. |
| Prompt permits/reasonably implies valid paraphrases rejected locally? | YES as a static risk: semantic wording requirements do not specify all mandatory parser substrings. |
| Parser unnecessarily lexical? | YES: fixed substring tests are not semantic adjudication. Whether they caused this request is UNKNOWN. |
| Mixed alignment defect caused this real failure? | Not established from retained evidence. |

The real response finished normally with 2xx, `stop`, no refusal and matching count. These facts exclude the reported transport/count/truncation explanations, but do not identify the lost review operands.

## 3. Existing compatibility matrix

General statuses for every type: `SUPPORTED`, `CONTRADICTED`, `NOT_SUPPORTED`, `TOO_BROAD`. Additional statuses:

| Authoritative type | Additional statuses |
| --- | --- |
| detail | None |
| main_idea | PARTIAL_OR_TOO_NARROW |
| vocabulary | WRONG_CONTEXTUAL_SENSE |
| cause_effect | WRONG_CAUSAL_DIRECTION |
| inference | UNSUPPORTED_INFERENCE |
| sequence | None |
| purpose | None |
| interpretation | None |
| implication | UNSUPPORTED_INFERENCE |

Exactly one option, matching the proposed key, must be SUPPORTED. Unsupported or contradicted distractors are normal metadata, not errors. The current matrix is already shared by prompt generation, schema status enums and Python validation. A label being potentially useful across types is not evidence that this request actually used it or that the authoritative context justified it.

## 4. Corrected canonical matrix

**No matrix correction is justified by the retained real data.** The matrix remains as above. This is not a claim that the real review passed, or that the current contract can never need revision. Expanding specialized categories or accepting every status for every type would be speculative here and would also disagree with the existing SQL validator.

## 5. Lexical explanation validation

Python checks for limited words in correct explanations: Inference/Implication (`suggest`, `infer`, `clue`, `may`, `likely`); Main Idea (`overall`, `whole`, `main`, `together`, `several`, `throughout`, `central`); Vocabulary (`context`, `sentence`, `phrase`, `used`, `means`, `refers`, `meaning`); Cause/Effect (a limited list of relation words). Narrow-detail explanations also require a limited word list and reject certain lack-of-mention phrases. Inference additionally rejects “passage states/says” substrings even when a sentence might first describe a stated clue before drawing a cautious conclusion.

These are demonstrably lexical code paths, not meaning-level checks. Different legitimate formulations can avoid those lists. However, the real explanation was discarded; attributing this request to a particular missing word would guess. Migration 008 mirrors these checks, so removing them only in Python could move the failure to persistence. Generic/prohibited-text, completeness, unique-key, provenance and semantic-verdict guards must remain in any eventual repair.

## 6. Prompt/schema/parser alignment audit

An offline audit exercises **all 72 combinations** of nine types and eight statuses with invented metadata. It verifies prompt matrix lines, per-candidate SUPPORTED schema branch enums and parser acceptance/rejection against `semantic_review_contract.ALLOWED`. All 72 pass.

The strict schema uses existing bounded nested `anyOf` branches and adds no unsupported conditional keywords. Branches group candidate indices by verdict/reason set; the current grouped positive types have identical assessment sets. Student review still translates validated metadata by whitelisting public prose rather than displaying assessment enums. No production schema, parser, prompt or Student projection was changed.

## 7. Historical real-batch offline replay

| Available replay component | Result |
| --- | --- |
| Captured result rows | 13 |
| Available field/index/verdict/reason/uniqueness/proposed-key relationships | 13 pass, 0 fail |
| Literal factual veto using captured context | No additional veto found |
| Conditional type coverage from those relationships | Detail, Main Idea, Vocabulary, Cause/Effect, Inference |
| Full review metadata validity | NOT REPLAYABLE |
| Metadata-valid count under any repaired contract | UNKNOWN |
| Metadata-invalid count under any repaired contract | UNKNOWN |
| Exact affected review status/type combinations | UNKNOWN |

The captured contexts were processed locally and never emitted. No explanation or assessment was fabricated to fill the missing fields. The available relationships passing does **not** mean all 13 rich results are valid or that the final blueprint would have succeeded. Full raw result replay and semantic prose adjudication are impossible from this structural capture. No capture or practice was persisted or modified.

## 8. Migration 008

Migration 008 is live according to the user. It was not reapplied or changed by this task, and no migration 009 was created. Isolated regression applies 001–008 successfully. This pre-persistence trace provides no proof of a real persistence-schema failure and does not justify a live database change.

It is premature to promise that any eventual lexical/matrix repair will need no SQL change: 008 enforces the same restrictive relationships. A Python-only relaxation must not bypass that deployed contract. The exact failure operands are needed before choosing a repair consistent with the live validator.

## 9. True WHY preservation

No WHY metadata or UI behavior was removed. Correct rich review retains the grounded explanation; incorrect review retains both the correct WHY and the actual selected-distractor WHY. All four option explanations remain mandatory, bounded and distinct. Historical NULL metadata keeps explicit limited fallback; corrupt rich metadata does not silently become generic comparison guidance. No Result design change was made.

## 10. Provider budget

Unchanged: maximum three logical requests; SDK retries disabled; existing 45-second verifier deadline; 12,000-token output budget and 60,000-character response cap. The captured usage is 4,696 prompt / 2,142 completion / 6,838 total tokens with normal completion. Nothing here justifies a budget increase. No real provider call or retry occurred.

## 11. Security and preservation

No production source or migration was edited. Pre-submit isolation, completed-owner review, server-only keys/metadata, atomic finalization, idempotent action recovery, Reading blueprint/reference/reason/history/suitability logic, private Storage, adaptive Reading layout and dynamic Result remain intact. Speaking remains transcript-only. Production and migration hashes are checked against the task-local baseline; the private capture hash is checked for unchanged contents. The inherited dirty working tree is preserved.

## 12. Regression results

| Check | Result |
| --- | --- |
| Offline nine-type/eight-status alignment audit | 72 pass |
| Full backend | 408 tests pass |
| Full frontend | 316 tests pass, 23 files |
| Isolated PostgreSQL/PGlite, real migrations 001–008 | 59 pass, 0 fail, 1 skipped |
| Internal reliability R-01–R-13 audit observations in backend suite | 91 PASS |
| TypeScript | PASS |
| Python compilation | PASS |
| Production build | PASS |
| git diff --check | PASS |

The SQL skip remains true simultaneous multi-connection contention: PGlite has one connection. Serialized competition and rollback are tested. The build retains the existing non-blocking chunk-size warning. The suite includes true WHY, reason/reference, verifier/observability, suitability/variety, ownership, incomplete-review denial, atomicity and recovery tests. These passing existing contracts do not close the unresolved real-provider failure.

Final evidence uses the `reading-semantic-review-type-contract-*` namespace in this directory. Earlier evidence files are preserved. No real provider accuracy claim follows from invented matrix fixtures.

## 13. Exact task files

New audit/report runners:

```text
docs/reading-semantic-review-type-contract-fix.md
docs/reading-semantic-review-type-contract-audit.py
docs/reading-semantic-review-type-contract-backend-check.py
docs/reading-semantic-review-type-contract-sql-check.mjs
docs/reading-semantic-review-type-contract-evidence-redirect.cjs
```

New evidence:

```text
docs/reading-semantic-review-type-contract-audit.json
docs/reading-semantic-review-type-contract-preservation.json
docs/reading-semantic-review-type-contract-backend.log
docs/reading-semantic-review-type-contract-frontend.log
docs/reading-semantic-review-type-contract-sql.log
docs/reading-semantic-review-type-contract-sql-evidence.json
docs/reading-semantic-review-type-contract-expected-catalog.json
docs/reading-semantic-review-type-contract-typescript.log
docs/reading-semantic-review-type-contract-compile.log
docs/reading-semantic-review-type-contract-build.log
docs/reading-semantic-review-type-contract-diff.log
docs/reading-semantic-review-type-contract-suite-phase16f2b-audit-evidence.json
```

**Production files changed: none. Migration files changed: none.** All 109 compared production/migration files and the private capture remained unchanged. The preservation artifact lists exact generated filenames and production hash comparison results.

## 14. Next evidence and eventual controlled acceptance

Do not Retry the failed action or issue another provider request to reconstruct lost data. If another already-retained local artifact for this same request contains the original assessment enums and explanation check operands, inspect it locally without printing private prose. That would permit the required exact root-cause decision and unmodified offline replay. The user was asked only for the path of such an existing artifact.

If none exists, this capture cannot fulfill the requested exact diagnosis. A separately authorized safe structural observability improvement could record candidate/type, enum-only option relationships and fixed style-check failures for a future capture, without storing public explanation bodies or hidden reasoning. That instrumentation is not implemented or a paid request authorized here.

Only after an evidence-backed contract repair and its regression should ONE future controlled real Reading acceptance be authorized, with a new action, existing budget, no hidden retries, and checks for grounded WHY, distractor differences, final-five atomic persistence and no pre-submit leak. This report does not instruct the user to run that request now.

**BLOCKED**
