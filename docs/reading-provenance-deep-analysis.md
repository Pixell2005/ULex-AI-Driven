# Reading deep analysis with completed provenance

**Final verdict: INCONCLUSIVE**

The provenance implementation worked. The nine non-adjacent pairs can now be
reconstructed locally and their gaps measured. This run does **not** justify
relaxing adjacency: none of their reconstructed contiguous spans passes the
unchanged answer-grounding checks. Semantic correctness must not be inferred
from rejection frequency, lexical overlap, or a counterfactual validator pass.

Analysis only on `development`; no application edits, provider/database calls,
history/material/CEFR changes, commit, push, deployment or Phase 16F.3 work.
Private content and actual IDs/positions are omitted throughout. Offline local
replay uses existing deterministic checks, not an additional semantic verifier.

## 1. Integrity

Request `377355fe-c377-4e43-99e6-9fcb258966ff` matches the local capture and one
normal trace. The private file is 242,333 bytes, below the 256 KiB cap, with
`truncated=false`. It contains all 29 rejected candidates. All ten reference
failures have position provenance; all fourteen answer-support failures have
grounding provenance with matching type and fixed primary/secondary reasons.
All ten position/gap/span calculations match local catalog reconstruction.

All 29 rejected records have four distinct nonempty options and valid integer
key positions; the remaining candidate passed the mechanical parser. The
historical provider-contract defect remains closed. Three provider calls were
successful, HTTP was 422, and persistence was not reached. The same
2,979-character server passage and 102-unit local catalog were used throughout.
No shared passage failure occurred.

## 2. Accounting and exact blueprint progression

| Attempt | Returned | Parsed | Retained | Retained types | Answer support | Reference | Relevance |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 10 | 0 | 0 | [] | 4 | 5 | 1 |
| 2 | 10 | 1 | 1 | detail | 3 | 4 | 2 |
| 3 | 10 | 0 | 1 carried forward | detail | 7 | 1 | 2 |
| Total | 30 | 1 | 1 final | one of five types | 14 | 10 | 5 |

Normal and private enum progression agree exactly: `[] → [detail] → [detail]`.
Every attempt ended with selection-level BLUEPRINT_MISMATCH. Missing final
types are main_idea, vocabulary, cause_effect and inference.

## 3. Type-specific failure matrix

| Type | Candidates seen | Retained | Answer support | Reference | Relevance | Dominant observed gate |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| detail | 4 | 1 | 1 | 0 | 2 | Relevance |
| main_idea | 7 | 0 | 2 | 5 | 0 | Non-adjacent references |
| vocabulary | 7 | 0 | 5 | 1 | 1 | Answer support, principally entity-labelled |
| cause_effect | 6 | 0 | 2 | 2 | 2 | Mixed: reference, answer support, relevance |
| inference | 6 | 0 | 4 | 2 | 0 | Lexical answer support |

Rejected-type totals are read from the private records. The one accepted row's
type is directly confirmed by the new enum progression, so candidates-seen
counts no longer depend on inference about accepted content.

## 4. Non-adjacent gap distribution

| Intervening catalog units | main_idea | cause_effect | inference | Total |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 |
| Exactly 1 | 0 | 2 | 1 | 3 |
| Exactly 2 | 1 | 0 | 0 | 1 |
| 3–5 | 0 | 0 | 1 | 1 |
| More than 5 | 4 | 0 | 0 | 4 |
| Total | 5 | 2 | 2 | 9 |

All nine selected two valid catalog units and used a multi-unit-permitted type.
Outer contiguous span sizes: five at most 200 characters, three 501–1,000,
and one over 1,000. No span was 201–500 characters. Small character spans can
still contain several short catalog units; size and unit count are different.

No intervening range consisted solely of bare punctuation/number/letter markers
under the local formatting-marker check. This is a narrow syntactic observation,
not proof that no list/formatting artifact exists. Paragraph fields are explicitly
unavailable because the catalog has no paragraph identity. No positions, IDs,
unit text or excerpts are exported.

## 5. Reference semantic adjudication and gap bound

| Requested semantic classification of nine pairs | Established count |
| --- | ---: |
| A: genuine unsafe composition | 0 confirmed |
| B: safe local-span false rejection | 0 confirmed |
| C: inconclusive | 9 |

Each pair was reconstructed locally from its saved positions. Offline checks
tested the first unit, the second unit, and the exact full contiguous outer span
against the same question/answer and full displayed context. Neither single unit
passes in any of the nine cases; no full contiguous span passes either. Only two
answers have all normalized anchors anywhere in that span; that does not establish
the correct actor, relation, causal link or proposition.

These results do not prove semantic unsafety: the unchanged validator may itself
be conservative. They do prove that removing just the adjacency gate would not
make any of these nine candidates valid under the remaining current checks.
Likewise, a large gap is a risk signal, not proof of unrelated subjects/events.

**No positive gap bound N is justified. Keep the existing adjacency rule**
(zero intervening units) for now. The three one-gap cases provide no confirmed
formatting-only positive example and none passes unchanged span grounding.
Do not approve distant unions or a new span-size threshold on these counts.

## 6. The type-not-allowed case

The single REFERENCE_TYPE_NOT_ALLOWED candidate is `vocabulary`, selecting two
non-adjacent valid units. This is a confirmed violation of the intended
one-reference vocabulary contract, so the current reference-policy rejection
is correct at the contract level. It should not be counted as a confirmed false
reference-policy rejection.

Offline replay shows neither single selected unit nor the full contiguous span
passes the unchanged grounding checks. Therefore one-unit sufficiency and the
semantic necessity of two units are not established. Do not silently discard a
reference or allow multi-unit vocabulary to repair this row.

## 7. Fourteen answer-support cases

| Adjudication of answer meaning | Established count |
| --- | ---: |
| Genuine unsupported answer | 0 confirmed semantically |
| False grounding rejection | 0 confirmed |
| Inconclusive | 14 |

All fourteen resolved excerpts are exact displayed-passage substrings, with
identical source/displayed quotes. They fail on the source-side check before
displayed-side validation. No redaction was detected in these replay inputs.

Private normalized grounding distributions:

| Measure | Distribution |
| --- | --- |
| Answer anchors | 1: two cases; 2: eight; 3: three; 4: one |
| Supported anchors in best cited clause | 0: five; 1: eight; 2: one |
| Missing anchors | 1: seven; 2: seven |
| All missing anchors elsewhere in display | five cases |
| All missing anchors recognized morphology in cited span | zero |
| Known normalization variants | zero in every case |

None has all answer anchors in its full cited excerpt. Five have zero overlap
with that excerpt. No missing anchor is numeric or in the existing closed GRAMMAR
set. Case-only and whitespace-only replay make none of the fourteen pass.

Thus a simple known-morphology or whitespace repair is not supported by this
capture. Presence elsewhere in the display does not prove the same proposition.
Lexically different definitions, abstractions and conservative inferences may
be valid or invalid; missing anchors alone cannot classify their meaning.

There is one further confirmed mechanical provider defect within these fourteen:
one vocabulary question's explicit target is absent from the displayed passage
under the existing exact target matcher. This violates the source-word contract.
It does not independently establish whether its answer definition is semantically
wrong, so it is separated from the answer-meaning adjudication rather than
manufacturing a “wrong contextual sense” finding.

## 8. Vocabulary-specific analysis

Seven vocabulary rows were returned and none retained:

- Five ANSWER_NOT_SUPPORTED: four secondary ENTITY_MISMATCH, one LEXICAL_SUPPORT_LOW.
- One QUESTION_NOT_RELEVANT, also secondary ENTITY_MISMATCH.
- One reference failure: TYPE_NOT_ALLOWED.
- Zero other primary categories.

All seven have explicit target words. Six targets occur in the full displayed
passage; five occur in the captured resolved excerpt. The reference-rejected row
has no resolved excerpt, so its missing excerpt is not a membership result.
The absent full-display target is one answer-support row, as noted above.

The current anchor model mechanically requires a definition's content anchors
to be supported in a cited clause; capitalized answer content can also be treated
as an entity. This can structurally reject a valid definition using different
lexical roots. However, this run does not prove the affected definitions select
the correct contextual sense. No vocabulary row passes case-only replay, so
capitalization alone is not demonstrated as a complete repair.

**No vocabulary acceptance-rule or synonym-list change is justified yet.**
An invented offline diagnostic contrast, not a proposed production rule, is:
context explicitly defines a word as “a place where books are kept”; a matching
definition should pass the existing direct-support path, whereas a definition
for a different sense or a fabricated contextual property must fail. A separate
contrast should use a correct definition with different lexical roots to expose
the guard's intended limitation without automatically accepting it. These are
invented test-design examples, not excerpts from the capture.

## 9. Five relevance cases

Type distribution: detail 2, cause_effect 2, vocabulary 1. Recorded decision
steps are question_entity_missing in three, question_overlap_missing in one,
and causal_link_missing in one. All five eventually carry the secondary entity
label because of the final rejection-selection guard.

| Requested semantic class | Established count |
| --- | ---: |
| Genuine irrelevance | 0 confirmed |
| Contextual-reference false rejection | 0 confirmed |
| Capitalization/entity false rejection | 0 confirmed semantically |
| Main-idea abstraction false rejection | 0; no main_idea relevance cases |
| Evidence-selection mismatch | 0 confirmed |
| Inconclusive | 5 |

Three pass question-case-only replay. This establishes capitalization-dependent
entity-check sensitivity, not three proven false rejections: lowercasing can
remove a required named-subject check and admit evidence about the wrong subject.
No actor_mismatch step occurs in the twelve entity-labelled rows overall, but
absence of that step is not proof of correct subject/object binding.

## 10. Top-up routing: CORRECT

Attempt 1 retained nothing, so attempt 2 correctly requested the full blueprint.
Attempt 3 starts with retained coverage `[detail]`; the existing code computes
the four missing types and supplies them to both the prompt builder and strict
schema enum. Its ten rejected rows are main_idea 3, vocabulary 3, cause_effect 2,
inference 2, exactly the missing-type budget. There are no detail rows in that
attempt and no candidate-level BLUEPRINT_MISMATCH.

The capture does not store outbound messages, so exact sent prompt text is not
claimed to have been inspected. The code path, normal/private progression and
returned-type accounting agree. Semantic/reference rejection prevents coverage;
there is no evidenced top-up defect or budget wasted on already-filled detail.

## 11–14. Confirmed causal counts versus contract observations

For the requested semantic root-cause taxonomy:

| Classification of 29 rejected rows | Confirmed semantic count |
| --- | ---: |
| Genuine provider semantic errors | 0 established |
| False grounding-validator rejections | 0 established |
| False reference-policy rejections | 0 established |
| Genuine unsafe reference combinations | 0 established |
| Genuine irrelevant questions | 0 established |
| Semantic adjudication inconclusive | 29 |

Zero established does not mean the category did not occur. It means the local
structural/membership/replay evidence does not prove semantic entailment or
contradiction. Two separate provider contract defects **are** established:
one forbidden two-reference vocabulary row and one absent vocabulary target.
They are different rows, and neither is counted as a proven answer-meaning error.
The forbidden-reference policy rejection itself is structurally justified.

## 15. Dominant remaining blocker

The largest primary gate is answer support (14), followed by reference (10)
and relevance (5). The composition is mixed, but gate frequency is not root-cause
adjudication. Provenance removes the earlier distance ambiguity; it does not
turn lexical checks into semantic proof. No policy-dominant, grounding-dominant,
model-quality-dominant or top-up-dominant root cause is established.

**INCONCLUSIVE.** Reading remains blocked at final blueprint assembly.

## 16. Smallest justified next step

No acceptance-rule change is justified from this capture. Keep strict adjacency,
existing entity/lexical/relevance guards and all successful architectural/security
invariants. Do not rewrite passage/catalog/schema generation or weaken answer
support to make the run pass.

Use the now-complete existing capture for local semantic adjudication of the
reconstructed unit pairs and contextual definitions, with particular attention
to the five vocabulary answer failures and three case-sensitive relevance cases.
That review must distinguish correct contextual sense/subject binding from
mere token membership and must keep private content local. No additional
instrumentation is required to reconstruct the selected reference pairs.

If a later review proves a bounded false rejection, define its exact condition,
an invented positive fixture, and adversarial wrong-sense/wrong-entity/quantity/
polarity/causal negatives before changing a guard. The current capture supplies
no confirmed semantic positive sufficient to select a new N, threshold,
synonym set or entity exception, so no such production rule is proposed here.

## 17. Further real-provider testing

Another real provider request is **not needed now** and would not adjudicate the
existing rows by itself. Complete offline semantic review first. After a
separately authorized, bounded remediation passes positive/adversarial and full
regression checks, one controlled real action would be needed to demonstrate
real-provider acceptance. No request was performed or scheduled in this task.

## Analysis verification and changed files

The local aggregate-analysis script ran successfully. It reconstructs units
in memory and exports only allowed labels, counts and booleans: no positions,
IDs, text, keys or identities. Deterministic replay had no active diagnostics
trace/capture and no provider or database client. The original private file
was read only and left untouched. `git diff --check` passed. No application
tests/build/deploy were rerun for this analysis-only task; earlier passing suite
totals remain historical evidence.

New documentation/analysis artifacts only:

- `docs/reading-provenance-deep-analysis.md`
- `docs/reading-provenance-deep-local-analysis.py`
- `docs/reading-provenance-deep-analysis-metadata.json`
- `docs/reading-provenance-deep-analysis-run.txt` (sanitized aggregate output)
