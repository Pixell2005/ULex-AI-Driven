# Reading real-acceptance type and passage boundary repair

Date: 2026-10-11. Branch: `development`; starting HEAD: `4be1b92`. The working tree already contained substantial earlier work. The files listed below describe this task, rather than the entire diff against HEAD. No provider request, live Supabase change, deployment, commit or push was performed.

## 1. Successful real acceptance evidence

The user reports that the latest controlled Reading exercise generated, persisted, completed and displayed rich semantic WHY feedback. The reported incorrect Detail answer had a correct-answer explanation, a distractor-specific explanation and exact passage evidence. This is user-supplied real acceptance evidence, not a new live test performed here. Migration 009 is already live according to the user.

## 2. Exact real type mismatch

The reported question, “What do Sarah and Kevin plan to do later?”, with answer “Have dinner together”, asks for a specific explicitly stated event. It is Detail. Its Main Idea review focus and whole-passage practice tip were incorrect even though the answer and WHY could be correct.

That exact question was not found verbatim in the latest retained private capture. This audit does not assign it a speculative capture candidate index. Its classification follows the supplied question and acceptance evidence; the corresponding invented regression exercises the same specific-plan defect.

## 3. Type ownership and root cause

| Stage | Ownership before this repair |
| --- | --- |
| Requested blueprint | `exercise_design.LEVELS` and `openai_service.reading_generation_messages` request the level's types. |
| Provider candidate | Provider returns `question_type` for the requested slot. |
| Mechanical preparation | `reading_semantics.prepare` checks allowed/requested labels, candidate structure, evidence and mechanical parsing. |
| Semantic verification | Server sends the candidate type and authoritative context. Answer support and WHY are checked, but there was no explicit, required independent type-compatibility result. |
| Final selection | `select_candidates` groups by the accepted candidate label; `finalize` verifies the ordered blueprint and accepted object identity. |
| Persistence | Server creates `review_metadata.question_type` and exact provenance, then uses the existing atomic persistence path. |
| Completed review | `semantic_review_contract.student_review` projects stored authoritative metadata. |
| Result | `resultExperience.reviewFocus` uses the rich review's authoritative type. Focus drives guidance, outcomes, breakdown, strengths and practice priorities. |

The gap was semantic validation of the actual question task. Label membership and answer support could allow a Detail question into a Main Idea slot. Frontend presentation then faithfully propagated the incorrect server label.

## 4. Semantic compatibility design

Every row in the existing strict semantic-verifier response now requires `type_compatible: boolean`. The existing call independently judges question meaning against the claimed type: specific stated fact (Detail), whole-passage central message (Main Idea), contextual word meaning (Vocabulary), causal relation (Cause/Effect), or a clue-supported unstated conclusion (Inference). The remaining level types also receive explicit definitions.

This is a meaning-based provider check, not a local keyword classifier. Uncertain or incompatible type returns false. Missing or non-boolean values fail the response contract. False rejects the candidate before public review metadata is attached, even if the proposed answer is supported and its WHY is otherwise valid. It never changes the question, key or type label.

The check extends the existing bounded verifier request. Provider call limits, SDK retry settings, timeout and output bounds remain unchanged; no fourth request was added. Observability records a fixed incompatibility reason and a structural boolean, without adding private text to aggregate diagnostics.

## 5. Blueprint preservation

A false Main Idea candidate cannot fill that slot. Selection can use a compatible replacement already in the accepted pool; without a complete set it fails closed through the existing blueprint path. B1 remains one Detail, Main Idea, Vocabulary, Cause/Effect and Inference. Tests cover replacement and failure when the genuine Main Idea replacement is absent.

## 6. Result and analytics correctness

For newly generated Reading sets, only candidates passing the semantic type check reach finalization and stored rich review metadata. Existing Result focus, practice guidance, strengths, improvement areas and type breakdown therefore consume the checked server type. No frontend wording-based classification or Result redesign was added.

The inspected Teacher views do not currently consume these question types for their aggregate skill/session summaries. No unsupported claim of a Teacher type-analytics change is made. Previously persisted labels are not rewritten or retrospectively verified; historical mislabeled sessions can retain their old labels.

## 7. Leading source-unit root cause

Local inspection of capture `e06369af-0919-431b-83b9-8bd4fc984276` found the reported instructional source-label fragment as source unit 0, offsets `[0, 42)`, followed by a speaker unit. The old classifier returned no exclusion reason and classified it as prose. Consequently it entered the contiguous content run and displayed passage.

It is an orphaned instructional source-label fragment in the retained extracted text. The original PDF is not available locally, and the retained capture begins at the selected passage. Its physical PDF section and the earlier cause of the fragment's truncation cannot be established here.

## 8. Trailing source-unit root cause

The same retained passage contains a standalone `6.` as unit 30, offsets `[1107, 1109)`, at the end after a complete sentence. The old classifier returned no exclusion reason. Although it was non-prose, non-prose alone did not exclude a unit from the run; density scoring allowed the useful dialogue to carry it into the passage.

Its exact physical meaning (page, exercise or unit number) is unknown without the PDF. The established defect is inclusion of a structurally isolated terminal number, not proof that it was page 6 or exercise 6.

## 9. Deterministic cleanup

Cleanup works on complete source units with context. A narrowly matched, unlabelled source-practice fragment is excluded only beside a following speaker/section boundary. An isolated number with terminal punctuation is excluded only when its preceding and following boundaries support that interpretation. A numeric value following an incomplete clause is retained.

Inline numeric content such as Room 6, Chapter 6 and “at six thirty” remains untouched. Speaker-labelled substantive content is retained. For windows containing two distinct speaker labels, selection starts at the first complete labelled turn and excludes an incomplete trailing unit. Repeated prose headings alone do not trigger dialogue trimming.

Excluded units break contiguous runs. Selection does not stitch across exclusions, rewrite dialogue, fabricate speaker labels, reorder text or ask AI to clean it. Suitability scoring weights and quality-over-novelty selection remain unchanged.

## 10. Provenance and evidence

Re-selection of the captured passage yields source bounds `[43, 1106)` and 29 catalogue units, instead of 31. The chosen text equals that exact contiguous slice of the retained source. Both reported artifacts are excluded and substantive dialogue remains verbatim.

Existing passage selection rebuilds the catalogue, source bounds and hash from the final text. Tests assert each catalogue offset, resolved evidence, review provenance and completed-review evidence against that cleaned displayed passage. History/variety, suitability, reference-cardinality and source provenance regressions pass. Aggregate local evidence is in `reading-type-boundary-source-evidence.json`; private dialogue/candidate bodies are omitted from this report.

## 11. WHY preservation

The existing semantic review contract and Migration 009 meaning/paraphrase validation are unchanged. Accepted candidates still require answer support, uniqueness, the proposed key, compatible reason codes, correct-answer explanations, option assessments, distractor-specific explanations and valid evidence provenance. The new type check is an additional acceptance condition.

Correct and incorrect answer review, public projection, ownership, answer-key hiding and dynamic Result regressions pass. No explanation simplification or lexical style gate was added.

## 12. Migration conclusion

**NO NEW MIGRATION REQUIRED.**

This is generation/selection and diagnostic contract work. No persisted-schema field is required: only checked candidate objects reach the existing metadata/persistence path. Migrations 001–009 are byte-for-byte unchanged from the task baseline. No Migration 010 was created or applied, and no live Supabase operation was performed.

## 13. Regression results

| Check | Result |
| --- | --- |
| New focused type/boundary tests | 8 PASS, 0 FAIL; included in the backend total |
| Full backend | 428 PASS, 0 FAIL |
| Full frontend | 316 PASS across 23 files, 0 FAIL |
| Isolated PostgreSQL, actual migrations 001–009 | 63 PASS, 0 FAIL, 1 SKIPPED |
| R-01 through R-13 fault-injection observations | 91 PASS, 0 FAIL; included in backend evidence |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

The suites cover semantic verifier/reason contracts, WHY and paraphrase validation, observability, suitability, variety, source units/provenance, references, objective scoring/review, Result/type outcomes, security/ownership, action/idempotency and atomic persistence. External providers are mocked; simulated provider failures in test logs are offline fixtures.

SQL's single skip is true simultaneous multi-connection lock contention: PGlite is single-connection. Serialized competing finalizations and row-lock logic were exercised. The frontend initially hit resource limits while running concurrently; its final sequential, single-worker run passed. The production build retains the existing large-chunk warning.

Semantic fixture verdicts are controlled booleans. They prove strict parsing, rejection, selection and downstream contracts; they do not measure the real provider's classification accuracy. No paid/provider test was run.

The preservation inventory compares 111 baseline production/source/migration files: only the four intended production files differ; the other 107 are unchanged. Frontend source and migrations are unchanged. See `reading-type-boundary-preservation.json` and the task-prefixed logs/evidence.

## 14. Exact files changed by this task

Production files modified:

- `backend/app/services/reading_semantics.py`
- `backend/app/services/reading_suitability.py`
- `backend/app/core/verifier_diagnostics.py`
- `backend/app/core/deep_generation_diagnostics.py`

Existing test files modified:

- `backend/tests/test_reading_semantic_verifier.py` — transport fixtures include the required boolean.
- `backend/tests/generation_test_support.py` — offline semantic transport emits the new field.
- `backend/tests/test_reading_verifier_observability.py` — differential contract reference includes the field.
- `backend/tests/test_reading_passage_variety.py` — permits this explicitly authorized suitability change in preservation checks.

New regression test:

- `backend/tests/test_reading_type_boundary.py`

New report, offline runners and evidence:

- `docs/reading-real-acceptance-type-and-boundary-fix.md`
- `docs/reading-type-boundary-baseline.json`
- `docs/reading-type-boundary-preservation.json`
- `docs/reading-type-boundary-source-evidence.json`
- `docs/reading-type-boundary-backend-check.py`
- `docs/reading-type-boundary-evidence-redirect.cjs`
- `docs/reading-type-boundary-sql-check.mjs`
- `docs/reading-type-boundary-expected-catalog.json`
- `docs/reading-type-boundary-sql-evidence.json`
- `docs/reading-type-boundary-suite-phase16f2b-audit-evidence.json`
- `docs/reading-type-boundary-focused.log`
- `docs/reading-type-boundary-backend.log`
- `docs/reading-type-boundary-frontend.log`
- `docs/reading-type-boundary-sql.log`
- `docs/reading-type-boundary-typescript.log`
- `docs/reading-type-boundary-compile.log`
- `docs/reading-type-boundary-build.log`
- `docs/reading-type-boundary-diff.log`

Generated frontend build output is disposable/ignored. No unrelated inherited changes were reverted.

## 15. Controlled real test still required

One separately authorized controlled real Reading test is still required to evaluate the provider's new type judgement. Use a new generation action; do not treat an already persisted exercise as newly verified. Confirm the five B1 tasks genuinely match their types, no isolated boundary artifacts appear, passage text is exact, persistence/scoring works and rich correct/incorrect WHY plus evidence remain valid. Inspect safe aggregate type-rejection diagnostics if generation fails.

This task has not triggered that test. Historical labels, unavailable physical PDF origin, simulated semantic verdicts, single-connection SQL concurrency and the existing build chunk warning are explicit limitations, not hidden passes.

**READING TYPE AND PASSAGE BOUNDARY FIXED — READY FOR CONTROLLED REAL TEST**
