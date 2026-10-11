# Reading mixed root-cause targeted repair

Verdict: **TARGETED REPAIR PASSED — READY FOR FINAL READING ACCEPTANCE**.

This is an offline implementation verdict, not a claim that real paid Reading acceptance has passed. No provider calls, live mutations, history resets, session deletion, material/CEFR changes, deployment, commit or push were performed. Phase 16F.3 was not started.

## 1. Sanitized baseline

Branch: `development`. Baseline HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. The extensive existing uncommitted work was preserved. The prior sanitized diagnosis is `docs/reading-deep-diagnostic-analysis.md`: 25 rejected real candidates, comprising seven genuine citation-contract errors, nine confirmed false validator rejections and nine semantically inconclusive candidates. Private candidate contents are excluded from this report and the fixtures.

## 2. Confirmed false-rejection mechanisms

Four contextual-reference failures involved a subject pronoun after an introductory modifier and a locally established named subject. Four polarity failures involved three positive causes attached to negative effects and one affirmative proposition preceding a negative subordinate proposition. One common-noun failure classified a sentence-initial capitalized plural as a proper name despite a supported singular counterpart and no quantity conflict.

## 3. Confirmed contract errors

Six passage quotations were absent from the authoritative displayed passage. One source quotation failed selected-source membership. These remain invalid. Exact normalized source and displayed-passage membership remain mandatory; fuzzy citation matching was not introduced.

## 4. Local adjudication of the nine inconclusive cases

The existing private capture was inspected locally only for these nine cases. No private text was printed, copied or exported. Mechanism counts: three distributed multi-proposition cases, three broader inference/main-idea cases, one causal answer with an extra anchor, one entity-detail ambiguity and one vocabulary-definition ambiguity.

No safe additional finite semantic allowance was established. All nine still reject under the repaired validator. They remain inconclusive rather than being relabeled as proven model errors. Each abstract negative fixture has a corresponding directly supported positive control. Those positive controls demonstrate an explicit supported relationship; they do not license the uncertain relationships in the capture.

## 5. Reference resolution

The resolver recognizes bounded introductory modifiers before a subject pronoun. It considers at most two preceding local propositions within a 250-character context window and requires a single named subject at the subject position. Named modifiers, multiple antecedents, distant antecedents, object/owner ambiguity and conflicting named subjects remain rejected. Inherited context supplies identity only; answer facts must still come from the selected evidence proposition.

## 6. Common nouns and entities

A closed ordinary-noun singular/plural mapping handles the demonstrated capitalization artifact. The exception is limited to initial/common-noun positions; noun-shaped proper actors and mid-question names remain protected. General lowercasing and unrestricted stemming were not added. Explicit numeric quantities and wrong proper names still reject.

## 7. Proposition polarity

Bounded subordinate/conjunction boundaries separate supported propositions. Question predicate and relevant subject/object select the proposition before its polarity is evaluated. A positive causal proposition can supply its own answer facts while the preceding effect supplies question relevance only. Negative effects do not automatically negate positive causes, and unrelated negative predicates do not negate affirmative answers. Direct negation, conflicting same-predicate propositions and unsupported causal actors remain rejected, including negative-question predicate controls.

## 8. Deterministic evidence references

New objective-generation prompts provide server-generated source units (`S1`, etc.). Units are exact slices of the selected 12,000-character source window, at most 120 units and 800 characters per unit. The model selects one to eight source IDs; the server joins their exact text in source order to form the authoritative passage/script, bounded to 3,000 characters. Displayed units receive deterministic `P` IDs. Top-ups receive the existing displayed-unit catalog.

Candidate source/passage IDs resolve server-side to exact quotations before the existing membership and grounding checks. Unknown IDs and conflicting explicit quotations reject. A bad candidate reference does not erase valid candidates. IDs are removed from parsed question evidence; no browser contract or database schema was added. Legacy quote outputs continue through the existing strict validation gates. This requires no additional provider call and sends only the already selected PDF window to the provider.

The reference contract deliberately uses verbatim selected text rather than trusting a newly invented passage and quotation pair. CEFR/blueprint validation remains authoritative; selection does not guarantee that arbitrary source language has been simplified to the target level.

## 9. Multi-proposition policy

No arbitrary union of facts across propositions was added. Directly stated supported facts pass their positive controls; distributed anchors with an unproven relationship remain rejected. Identity inheritance cannot import an answer fact from neighboring context.

## 10. Inference and main-idea policy

No lexical-overlap percentage, embeddings or AI verifier were added. Existing finite supported relationships remain available. Broader unproven interpretations remain fail-closed, including the locally adjudicated cases. Some valid English paraphrases may still be discarded.

## 11. Candidate budgeting and top-ups

Each attempt requests ten alternatives distributed across only the missing blueprint types. Five missing types receive two each; three receive 4/3/3, two receive 5/5, and one receives ten. Every hard-valid candidate remains retained. Top-ups preserve the authoritative passage and request no already-satisfied type. Maximum provider calls remain three and SDK retries remain zero. Invalid alternatives are tolerated; insufficient valid coverage still fails rather than persisting an incomplete exercise.

## 12. Positive fixtures

Invented neutral fixtures cover four introductory-pronoun references, four proposition-polarity structures and one initial common-plural structure. All nine confirmed false-negative shapes pass. Nine additional directly supported semantic controls pass. Reference-contract Reading and Listening generation assemble five questions in one mocked call. A Reading partial-pool/top-up fixture assembles all five B1 types in three mocked calls while retaining its original passage.

## 13. Negative/adversarial fixtures

Controls reject ambiguous/distant/object antecedents, contextual answer-fact borrowing, wrong names, wrong quantities, noun-shaped proper-name substitution, same-proposition negation, contradictory same-predicate propositions, wrong causal actors, negative-question predicate mismatch, unsupported semantic combinations and invalid/conflicting IDs.

## 14. Genuine model-error fixtures

Six missing-passage and one missing-source quotation fixtures still fail their membership gates. IDs cannot legalize an invented explicit quotation. Per-member rejection preserves other valid rows.

## 15. Diagnosis-shaped regression

The explicit 25-case abstract matrix yields **9 accepted confirmed false-negative shapes, 7 rejected citation errors, and 9 rejected inconclusive shapes**. The latter outcome is the documented conservative adjudication. These are invented regression cases, not a replay of private PDF contents or a real provider generation.

## 16. Safety and security invariants

Existing suites continue to cover exactly five objective questions, four distinct options, integer answer indices 0–3, B1 type coverage, CEFR authority, duplicate-question rejection, selected-source/displayed-passage membership, quantity/entity/polarity safeguards, external-knowledge rejection and the three-call limit. Private PDF access, material authorization, Active-profile enforcement, browser answer-key isolation, Migration 006 transactional persistence, immutable evaluation and R-01 through R-13 remain passing. No frontend, SQL, authorization or persistence implementation was changed in this repair.

## 17. Final verification totals

| Check | Result |
|---|---|
| Focused Reading contract and mixed-repair tests | 39 passed |
| Full backend, refreshed after final regression | 252 passed, 0 failed |
| Full frontend | 256 passed across 20 files, 0 failed |
| Isolated SQL | 49 passed, 0 failed, 1 skipped |
| TypeScript | PASS |
| Python compilation | PASS |
| Production build | PASS |
| `git diff --check` | PASS |

The SQL skip is true simultaneous multi-connection lock contention: PGlite is single-connection. Competing finalizations and row locking were exercised, but multi-process concurrency was not. Full backend coverage includes calibration, diagnostics, all four skill flows and reliability regressions. Evidence artifacts use the `docs/reading-mixed-repair-*` prefix; earlier evidence artifacts were preserved. Backend and compilation were refreshed after the last negation/matrix test; unaffected frontend/SQL/TypeScript/build checks were not unnecessarily repeated.

## 18. Remaining semantic limitations and changed files

The validator remains a bounded English structural heuristic, not general semantic entailment. Closed noun aliases, local reference limits and strict propositions can reject valid paraphrases. Verbatim evidence selection cannot simplify an arbitrarily complex source. Ten alternatives improve rejection tolerance without guaranteeing real-provider coverage. The next real acceptance remains necessary.

Implementation files changed in this task:

- `backend/app/services/answer_grounding.py`
- `backend/app/services/evidence_units.py` (new)
- `backend/app/services/exercise_design.py`
- `backend/app/services/openai_service.py`

Test files:

- `backend/tests/test_reading_contract_fix.py`
- `backend/tests/test_reading_mixed_repair.py` (new)
- `backend/tests/fixtures/reading_mixed_repair.py` (new)

Documentation/check artifacts comprise this report and the `docs/reading-mixed-repair-*` offline runners, redirected evidence and logs. The repository's other dirty files predate this repair.

## 19. Private capture handling

Deep diagnostics remain false by default and in the current local configuration. No new deep capture was made. The existing capture was left untouched. Its required local adjudication is complete; it is safe to delete manually if no further private forensic inspection is desired. No automatic deletion was performed.

## 20. Final paid acceptance decision

Exactly **one** user-controlled final paid Reading acceptance is justified by the passing offline repair. Use the same Student, material, B1 authority and retained history; keep deep diagnostics false. This turn did not perform that call. If it fails, stop and use retained normal diagnostic metadata before authorizing any additional call. Real paid acceptance and subsequent Phase 16F.3 remain unperformed.
