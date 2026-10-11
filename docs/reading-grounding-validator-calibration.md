# Reading grounding validator calibration

Verdict: **CALIBRATED — READY FOR ONE FINAL READING RETEST**

This is an offline readiness decision, not a claim that real-provider acceptance now passes. No paid call, live database mutation, history reset, deployment, commit or push was performed. Phase 16F.3 was not started.

## 1. Second real trace

User-supplied evidence: Reading/B1, Daily Testing, the same heavy-history Student; 9,455 extracted characters, source window [0,9455), four scoped sessions, eight recent questions, three completed scores. All three provider calls succeeded. Similarity was zero throughout. Persistence was never reached.

| Attempt | Returned | Parsed | Retained | Primary rejections |
|---|---:|---:|---:|---|
| 1 | 5 | 0 | 0 | ANSWER_NOT_SUPPORTED 4; NEGATION_MISMATCH 1 |
| 2 | 10 | 0 | 0 | ANSWER_NOT_SUPPORTED 7; NEGATION_MISMATCH 1; source membership 1; passage membership 1 |
| 3 | 10 | 0 | 0 | ANSWER_NOT_SUPPORTED 9; passage membership 1 |

Total: 25 returned, zero hard-valid; ANSWER_NOT_SUPPORTED 20, NEGATION_MISMATCH 2, EVIDENCE_NOT_IN_SOURCE 1, EVIDENCE_NOT_IN_PASSAGE 2. The response was HTTP 422 / generation_invalid.

## 2. Comparison with the first trace

The first trace returned 19 candidates and retained three hard-valid candidates: ANSWER_NOT_SUPPORTED 8, EVIDENCE_NOT_IN_PASSAGE 5, NEGATION_MISMATCH 1, EVIDENCE_NOT_IN_SOURCE 1, QUESTION_NOT_RELEVANT 1. Acceptance fell from 3/19 to 0/25 after the previous fix. This is a practical acceptance regression; earlier unit-test success does not negate it.

## 3. Why the previous fix was insufficient

The prompt/top-up repair did not adequately calibrate natural answer wording against the hard validator. Successful provider transport and extraction led to candidate rejection, before persistence. With zero hard-valid candidates, blueprint failure is downstream. The supplied metadata does not include actual candidate text, so it cannot establish that all 20 answer-support rejections were false negatives or that a particular rule caused each rejection. The offline corpus confirms concrete normalization defects independently.

## 4. Exact pre-calibration path and logic

The baseline was audited and frozen in `backend/tests/fixtures/reading_grounding_before_calibration.py` before production behavior changed. The pre-change matrix is `docs/reading-calibration-before.json`.

`generate_exercise` decodes each response and parses candidate rows. `_parse_question` checks structure, four distinct options, integer correct_index, difficulty, type and evidence membership, then calls `supported_answer` on the keyed option. Final `parse_exercise` repeats the same grounding gate alongside five-question/blueprint/duplicate checks. Candidate errors carry fixed primary categories into metadata counters. The request is rejected if no complete hard-valid set survives within three calls.

Before calibration, `_answer_terms` expanded won't/can't/cannot/n’t, removed possessive ’s/'s, case-folded text and extracted a **set** of regex `\w+` tokens through `terms`. Punctuation and token order disappeared; numbers remained literal tokens, so `three` and `3` differed.

The exact ignored set was: `a an the it they them he she i we you this that is are was were be to of in on at and or for from with what which why how does do can about passage script sentence main subject mean inferred choosing best describes`. It also removed `did been being` afterwards. Articles/copulas and some pronouns were ignored, but `by`, `has`, `have`, `had` and ordinary words such as `located` could remain unsupported lexical requirements.

Closed aliases were quiet/peaceful→calm; enjoy/enjoys/likes→like; visits→visit; flowers→flower; mornings→morning; carries/carried→carry; benefit/helps→help; choosing→choice; went/goes→go; studies/studied→study. A second map covered arrives/arrived, works/worked, walks/walked, uses/used, opens/opened, grows/grew, visiting/carrying, and students/teachers/books/bags/gardens. It did not cover walking, began/started, purchased/bought, resides/lives, constructed/built, decision/decided or development/developed comprehensively.

`_proposition` removed negation tokens from answer facts, split evidence at sentence boundaries/newlines and **every** but/and/whereas/while, and required **every** remaining answer token to be contained in one clause. Capitalized words were heuristically treated as names, excluding question-introduction words. If a clause mentioned a question name, clauses explicitly mentioning another name were excluded. It then compared answer negation presence against every relevant clause and returned the first clause. Coordinated objects could be split into separate fragments.

Every direct condition producing **ANSWER_NOT_SUPPORTED** was: (a) no answer facts remain; (b) no source clause contains all answer facts after normalization/name filtering; (c) no passage-evidence clause contains all answer facts after normalization/name filtering. No confidence threshold or semantic entailment model was involved.

Source and passage quotes were checked separately. Source-quote membership in extracted material and passage-quote membership in displayed passage happened first, with separate primary categories. Question relevance was checked against the selected passage clause, with a limited preceding-text pronoun-name lookup. Negation conflict produced NEGATION_MISMATCH, and question/topic or name mismatch produced QUESTION_NOT_RELEVANT. `answer_support` was bounded optional explanation text after the gate; it never supplied evidence or relaxed validation.

## 5. Confirmed weaknesses

The frozen corpus accepted only 19/33 supported examples and rejected 17/18 negative controls. Missing inflections/closed aliases, passive `by`, copular wording, nominalization, possessive paraphrase, word-versus-digit quantities and splitting coordinated objects caused false rejections. One fabricated causal relationship passed the frozen baseline. The corpus contains only toy facts, not private PDF, provider output or Student text.

## 6. Calibrated architecture

`answer_grounding.py` separates grammatical form from normalized fact anchors. Articles, auxiliaries, common pronouns, copular/voice scaffolding and question scaffolding do not require literal overlap. Remaining names, quantities, nouns, key verbs and adjectives require support within an evidence proposition. All normalized hard answer anchors must still be supported; there is no permissive overlap percentage, generic stemming, embedding or additional model call.

Bounded rules add explicit inflections, the requested closed verb aliases and nominal forms, located-in normalization, explicit ownership equivalence and number words zero–twenty. Independent gates check quantity/noun pairing, explicit actor roles for recognized predicates, question action patterns, scoped polarity, question topic/names and causal linkage. Unknown meaningful words fail closed. Productive correction validation still uses the unchanged `terms`/`related_correction` rules in `grounding.py`.

## 7. Clause selection

Sentence and contrast boundaries remain separate. An `and` fragment without a recognized predicate or named entity may join the preceding coordinated object phrase, allowing “a book and a bag.” Clauses with another actor/action stay separate. Selection checks full answer anchors and explicit question/answer entities, rather than borrowing separate numbers or entities across clauses. Quantity/noun pairs prevent a book count from being borrowed from an umbrella count. Known active/passive actor roles prevent actor reversal.

An initial pronoun in an evidence clause may resolve to exactly one named entity in the immediately preceding clause within 250 characters of the actual source/passage. Multiple possible names are rejected. Empty sentence fragments are ignored; recognized weekday/date vocabulary is excluded from actor-name detection. Actual source and displayed passage contexts are supplied independently by both parser paths.

## 8. Negation

Polarity is evaluated on matching propositions, not on quote-wide negation presence. “He carried a blue bag, but he did not carry an umbrella” supports “a blue bag”; “yes” for carrying an umbrella fails. “He didn't walk to school” cannot support “He walked to school.” Opposing occurrences of the same unresolved fact fail conservatively. Adjacent negation for a clearly different named actor does not invalidate a supported fact.

## 9. Grammatical normalization and prompt consistency

The corpus covers walk/walks/walked/walking; study/studies/studied; carry/carries/carried; garden/gardens; is/was located in/is in; began/started; purchased/bought; resides/lives; constructed/built; decision/decided; development/developed; teacher articles/plurals; John's book/book belonging to John; 2012/Jakarta/three students/school garden; because/purpose phrases; pronouns and active/passive voice.

The existing improved prompt remains unchanged: short focused source/passage quotes, the same atomic proposition, each tested fact in the displayed passage, ordinary grammar instead of unnecessary paraphrase, explicit causal links, direct inference and literal vocabulary-target membership. Missing-type top-up still requests two candidates per missing type and retains the authoritative displayed passage. The validator permits the tested normal grammatical transformations without relying on perfect prompt obedience. Unspecified noun plurality is normalized; explicit numerical quantities remain hard constraints.

## 10. Factual safeguards

Wrong entities, wrong dates/numbers, polarity reversal, unsupported synonyms, invented nouns/causes/ownership, outside knowledge, fabricated inference, role reversal and unrelated question actions fail. Evidence absent from either source or displayed passage fails before answer validation. Explanatory answer_support cannot override these gates. A named question about purchasing cannot be supported merely by a clause about carrying a book.

## 11. Positive calibration matrix

| Corpus | Before accepted | After accepted |
|---|---:|---:|
| Handwritten supported examples | 19/33 | **33/33** |
| Seeded supported transformations, seed 16222 | Not a baseline metric | **140/140** |

The deterministic transformations cycle through tense, articles/plural subjects, possession, active/passive purchase, closed residence aliases, carry forms and garden plurality. Row-level labels/expected outcomes are preserved in `reading-calibration-before.json` and `reading-calibration-after.json`.

## 12. Negative/adversarial matrix

| Controls | Before rejected | After rejected |
|---|---:|---:|
| Handwritten factual contradictions | 17/18 | **18/18** |
| Seeded number/entity/polarity/noun mutations, seed 16222 | Not a baseline metric | **140/140** |

Additional tests verify source/passsage membership despite answer_support, ambiguous pronoun rejection, explicit question-action mismatch, duplicate questions/options, bool answer keys and blueprint mismatch. Existing adversarial and prior real-trace-shaped tests continue passing without changing their expectations.

## 13. Real-trace-shaped regression

Test-only representative grammatical candidates produce pools of 5/10/10. With the frozen validator, parsed and retained counts are 0/0/0 and generation fails after three mocked calls. With the calibrated validator, all 25 representative rows pass the answer grounding gate independently; the generator assembles detail/main_idea/vocabulary/cause_effect/inference in **one** mocked call. This reproduces the zero-retention shape, not the exact real candidate text or the real rejection-category distribution. Repeated candidates in later synthetic pools are not permission to duplicate a final practice; final duplicate guards remain active.

The original 19-candidate adversarial fixture also retains its expected 2/0/1 parsed and 2/2/3 retained counts and primary rejection counts. Corrected missing-type top-up completes in three mocked calls. Reading and Listening share the calibrated objective gate; Writing and Speaking remain covered by the full suite.

## 14. Privacy-safe diagnostic counters

Each attempt adds `answer_failures` with fixed secondary reasons: ANSWER_ENTITY_MISMATCH, ANSWER_NUMBER_MISMATCH, ANSWER_POLARITY_MISMATCH, ANSWER_ANCHOR_MISSING and ANSWER_LEXICAL_SUPPORT_LOW. Existing primary categories remain unchanged.

`answer_anchor_count` and `supported_anchor_count` are capped aggregate integer counts of normalized anchors/check overlap, across source/passage checks and revalidation; they are not distinct candidate totals or proof of semantic entailment. Role/polarity failure can occur despite full lexical overlap. No words, token lists, questions, options, quote text, PDF contents, provider bodies, credentials or histories are logged. Tests check all five reasons and the absence of toy content in serialized metadata. Existing development/test gating, bounded rotation and request correlation are unchanged.

## 15. Preserved invariants and scope

Exactly five final questions, four distinct options, integer correct_index 0–3, B1 type blueprint, within-set duplicate rejection, three provider calls maximum and zero SDK retries remain enforced. Authentication, Active-profile checks, material ownership/class authorization, private PDF loading, server-side persistence, action recovery, history scope and answer-key hiding were not altered. No materials, CEFR, sessions or history were changed.

Branch remains `development`; HEAD `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. The workspace already contained extensive uncommitted earlier-phase work; it was preserved.

Current-task application changes: `backend/app/services/answer_grounding.py` (new bounded validator), `backend/app/services/grounding.py` (delegation; productive validation preserved), `backend/app/services/exercise_design.py` (pass source context in both grounding calls), `backend/app/core/generation_diagnostics.py` (fixed reasons/numeric counters). `openai_service.py` was inspected but not changed by this calibration.

Current-task test additions: `backend/tests/test_reading_calibration.py`, `backend/tests/fixtures/reading_calibration_corpus.py`, `backend/tests/fixtures/reading_grounding_before_calibration.py`. Documentation/helpers: this report, `docs/reading-calibration-baseline.py`, `docs/reading-calibration-matrix.py`, `docs/reading-grounding-calibration-checks.py`, its generated backend/SQL/redirect runners, and new calibration evidence/logs. Earlier report evidence was preserved under separate filenames.

## 16. Full regression results

| Check | Result |
|---|---|
| New calibration suite | **11 tests PASS**, including the matrices/property cases above |
| Calibration plus prior Reading contract tests | **23 tests PASS** before the final fixture assertion; the full suite includes that assertion |
| Full backend, after final safeguard/fixture assertion | **220 PASS**, no failures |
| Full frontend | **256 PASS**, 20 files, no failures |
| Isolated SQL | **49 PASS, 0 FAIL, 1 SKIPPED** |
| TypeScript noEmit | PASS |
| Python compileall app/tests, after final edits | PASS |
| Production Vite build | PASS |
| git diff --check | PASS |

Full discovery includes Reading/Listening generation, Writing/Speaking, diagnostics, evaluation, authorization/security, persistence and the existing critical/remaining R-01–R-13 reliability regressions. External provider/service boundaries are mocked; SQL uses isolated in-memory PostgreSQL/PGlite. The single SQL skip is true simultaneous multi-connection lock contention, which PGlite cannot reproduce. The existing large-bundle warning is non-blocking.

Evidence: `docs/reading-grounding-calibration-checks.json`, backend/frontend/build/compile/typescript/diff logs with the same prefix, `docs/reading-grounding-calibration-sql-evidence.json`, `docs/reading-grounding-calibration-suite-phase16f2b-audit-evidence.json`, and both calibration matrices. The backend log was refreshed after the final backend-only changes; unaffected frontend/SQL/TypeScript/build checks were not unnecessarily repeated.

## 17. Semantic limitations

This remains a bounded deterministic support checker, not a complete English entailment engine. Unknown aliases, complex nominalizations, ellipsis, unusual name casing, ambiguous references, complex passive roles, nested clauses, quantifiers, tense/time implications and indirect inference can be rejected or not fully distinguished. Yes/no answers are not broadly inferred. Names use capitalization/common-word heuristics; possession/quantity/action recognition is deliberately limited. Unknown content is never licensed through embeddings or another model. Passing the toy corpus cannot prove that all actual model output will be usable or semantically correct.

## 18. One final manual retest decision

**Exactly one additional real paid Reading retest is justified** by the measured calibration and intact adversarial regressions. It must use the same Student, material, Reading/B1 and unchanged history. The new fixed metadata counters can distinguish any remaining entity/number/polarity/anchor/lexical failure. Do not reset history or loop automatic retries. The retest was **NOT RUN** here; real acceptance remains unverified until its result is captured. Stop after this report; no Phase 16F.3, deployment or Git publication.
