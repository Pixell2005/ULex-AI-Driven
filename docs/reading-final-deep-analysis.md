# Final real Reading deep-capture analysis

**Final verdict: INCONCLUSIVE**

The former three-option/provider-contract blocker is **CLOSED for this real
run**. Reading acceptance remains blocked: no complete five-type exercise was
constructed. The failure gates are confirmed; their semantic correctness and
dominant underlying cause are not sufficiently established to justify relaxing
reference or grounding rules.

Analysis only on `development`. Matching request:
`11487272-a7f6-47dc-ad0c-de8f18f748fc`. Private capture: 220,109 bytes,
28 rejected records, not truncated. One matching normal trace was found.
Only aggregate counts, fixed labels and booleans were exported. No private
passage, question, option, key, evidence, identity or credential was reproduced.
No provider/database request, remediation, history/session/material/CEFR change,
commit, push, deployment or Phase 16F.3 work occurred.

## 1. Provider-contract closure

All 28 rejected records contain exactly four distinct, nonempty normalized
option strings and a valid integer answer-key position. No option redaction was
observed. The other two candidates passed the mechanical candidate parser.
There were no INVALID_OPTIONS, INVALID_STRUCTURE or provider-format failures.
All three provider calls returned successfully. This is consistent with the
configured strict schema and closes the historical three-option regression;
schema correctness alone does not establish semantic correctness.

The same 2,979-character server-owned passage and 102-unit local catalog were
used throughout. Server selection is true, provider selection false, and shared
passage failure false on all attempts. These successful architectural elements
should remain unchanged.

## 2. Candidate accounting and correction to the supplied summary

The matching trace shows **0 → 2 → 2 retained candidates**, not 1 → 2 → 2.
Attempt 1 returned ten rows and rejected all ten; parsed count and retained
count are both zero. The private capture independently accounts for those ten
rejections. There is no supported basis to claim one retained row in attempt 1.

| Attempt | Returned | Parsed this attempt | Retained after attempt | Reference | Answer support | Relevance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 0 | 0 | 3 | 5 | 2 |
| 2 | 10 | 2 | 2 | 3 | 4 | 1 |
| 3 | 10 | 0 | 2 | 4 | 6 | 0 |
| Total | 30 | 2 | 2 final | 10 | 15 | 3 |

Each attempt ended with a selection-level BLUEPRINT_MISMATCH, not a
candidate-level wrong-type rejection. HTTP was 422; persistence was not reached.
Retained candidate count must not be interpreted as distinct blueprint coverage.

## 3. Retained blueprint progression

| After attempt | Retained type coverage | Missing types |
| --- | --- | --- |
| 1 | none | detail, main_idea, vocabulary, cause_effect, inference |
| 2 | detail | main_idea, vocabulary, cause_effect, inference |
| 3 | detail | main_idea, vocabulary, cause_effect, inference |

The two retained rows are inferred to be two `detail` alternatives, covering
one type. The private capture stores rejected rows, not accepted rows or request
messages. This inference uses the current implementation's missing-type guard:
attempt 3 contains rejections in every other B1 type, with no candidate-level
BLUEPRINT_MISMATCH. Those four types therefore remained requested. Since only
two retained rows existed, neither could have satisfied any of those types.
This is a code/trace inference, not direct inspection of accepted content.

## 4. Top-up effectiveness and type-specific blockers

Attempt 2 correctly remained an initial/full-blueprint attempt because attempt 1
retained nothing. Attempt 3 concentrated on the four missing types and had no
`detail` rejection. Its type counts match the ten-candidate allocation:
main_idea 3, vocabulary 3, cause_effect 2, inference 2. No incorrect top-up routing
or candidate-type implementation defect is evidenced. Exact outbound messages
are not saved, so rendered request contents cannot be independently replayed
from this capture.

| Type | Reference rejections | Answer-support rejections | Relevance rejections | Outcome |
| --- | ---: | ---: | ---: | --- |
| detail | 0 | 0 | 2 | Two alternatives retained in attempt 2 |
| main_idea | 4 | 2 | 1 | Missing |
| vocabulary | 0 | 7 | 0 | Missing |
| cause_effect | 2 | 4 | 0 | Missing |
| inference | 4 | 2 | 0 | Missing |

Semantic/reference validation prevented coverage. BLUEPRINT_MISMATCH is the
consequence of missing coverage, not evidence that the blueprint itself is wrong.

## 5. All ten non-adjacent reference cases

All ten selected two valid local catalog references, used a multi-unit-allowed
type, and had adjacent_reference_flag=false with REFERENCE_NON_ADJACENT.
They split into main_idea 4, cause_effect 2 and inference 4. Normal trace reference
counts are 15/15 valid, 16/16 valid and 16/16 valid: all 47 observed references
were catalog-valid. No unknown, malformed, duplicate, type-disallowed,
cardinality-invalid or explicit-quote-conflict reason was recorded.

Adjudication against the requested A/B/C categories:

| Classification | Confirmed count |
| --- | ---: |
| A: genuine unsafe non-adjacent composition | 0 established |
| B: safe multi-proposition evidence falsely rejected | 0 established |
| C: inconclusive | 10 |

Zero established is not a claim that unsafe combinations or false rejections
did not occur. It means this capture cannot decide which occurred.

## 6. Evidence-distance analysis and missing provenance

| Structural fact | Result |
| --- | --- |
| Selected evidence count | 2 in all ten cases |
| Immediate adjacency | False in all ten |
| Minimum index distance | At least 2, implied by the resolver |
| At least one intervening catalog unit | All ten |
| Exactly one intervening unit | Unknown in all ten |
| Multiple intervening units | Unknown in all ten |
| Exact gap/index-distance distribution | Unavailable |
| Paragraph crossing | Unavailable |
| Same subject/topic | Unavailable |
| Stored selected IDs | None of the ten records |
| Stored positions/offsets/resolved units | None of the ten records |
| Resolved source/displayed excerpt | None of the ten records |

The capture records reference count and an adjacency boolean but deliberately
does not save selected IDs. Resolution raises before returning an excerpt;
`deep.resolved_evidence` runs only after successful resolution. Consequently the
selected pair cannot be reconstructed from the saved passage/catalog. A pair
with one intervening unit and a widely separated pair produce the same saved
facts. Inferring the pair from question or answer_support text would invent
provenance and is not used here.

**Keep immediate adjacency for now.** It is a conservative locality guard,
not a complete pedagogical or semantic definition of support: some valid main
ideas span multiple propositions, and some adjacent propositions are unrelated.
But this run does not justify a specific safe gap limit. A future local-span
rule would need a small explicit gap/span bound, permitted question types,
same-topic/subject support and preserved entity/quantity/polarity/relationship
checks, resolving the entire contiguous span rather than unioning distant units.
None of those requirements is proven by catalog validity alone.

## 7. All fifteen answer-support cases

| Requested adjudication | Confirmed count |
| --- | ---: |
| Genuine unsupported model answer | 0 established |
| False grounding-validator rejection | 0 established |
| Inconclusive | 15 |

All fifteen resolved excerpts are exact substrings of the displayed passage;
source and displayed excerpts are identical. Every failure occurred during the
source-side check; none reached the displayed-side check. Excerpt corruption or
literal passage membership is not the cause of these fifteen failures.

No answer has all normalized fact anchors in its full cited excerpt. Ten have
zero anchor overlap with that excerpt. Across fifteen cases there are 32 missing
anchors under the existing normalization, none classified as existing GRAMMAR
tokens and none numeric. Four answers have all anchors somewhere in the full
displayed passage, which does not establish that those facts belong together
or support the cited proposition. Case-only and whitespace-only replay make
none of these fifteen pass.

These observations locate the rejection mechanisms, but lexical nonmembership
alone does not distinguish an invented fact from a valid definition, abstraction
or paraphrase. No case is called a model semantic error merely because the
validator rejected it. No case is called a false rejection merely because its
anchors appear elsewhere in the passage.

## 8. Six entity signals

The six secondary ENTITY_MISMATCH signals belong to **three answer-support rows
and three relevance rows**. The twelve lexical signals belong to the other
twelve answer-support rows. Thus the apparent 18-versus-15 count is explained by
three relevance failures; these 18 signals are attached to 18 separate captured
rows. They are not six additional answer-support failures.

| Entity interpretation | Established result |
| --- | --- |
| Genuinely wrong entity | 0 confirmed; unresolved |
| Common noun mistaken for proper entity | 0 confirmed; unresolved |
| Pronoun/reference failure | 0 confirmed; unresolved |
| Subject/object role failure | 0 confirmed; no actor_mismatch step in these six |
| Capitalization sensitivity | 2 relevance rows pass question-case-only replay |
| Legitimate semantic paraphrase | 0 confirmed; unresolved |
| Overlap with another primary rejection | 3 signals occur under relevance, 3 under answer support |
| Semantic adjudication still inconclusive | All 6 signals |

Five records contain question entities; all five question-entity sets occur in
the case-folded full passage, but none is wholly present in the cited excerpt.
Four records contain answer entities; two such sets occur in the case-folded
excerpt and three in the full passage. Three answer-entity cases are
sentence-initial. These are mechanism clues, not proof of proper-name/common-noun
identity or a valid antecedent.

Lowercasing removes the capitalization-based entity requirement. Its two passing
replays establish sensitivity, not two confirmed false rejections: suppressing a
named-subject check can also allow a genuinely mismatched subject to pass.
Blind lowercasing or dropping entity checks is not recommended.

## 9. Twelve lexical signals

Type distribution: vocabulary 6, cause_effect 3, main_idea 2, inference 1.
Nine have no normalized answer-anchor overlap with the cited excerpt. Three
have every answer anchor somewhere in the full display. None has all anchors
in the cited excerpt, so a union-of-existing-cited-clauses explanation is not
established. One has all missing anchors match simple suffix variants in its
excerpt; that identifies a possible morphology mechanism, not proven entailment
or justification for a generic stemmer.

| Proposed anchor interpretation | Confirmed semantic assignment |
| --- | --- |
| Genuine unsupported facts | Not established |
| Grammatical scaffolding | 0 missing anchors in the existing closed GRAMMAR set |
| Inflection | 1 suffix-shaped candidate; semantic classification unresolved |
| Bounded paraphrase | Not established |
| Main-idea abstraction | 2 main_idea cases; abstraction correctness unresolved |
| Inference wording | 1 inference case; inference correctness unresolved |
| Multi-proposition relation | Not established |
| Entity artifact | Not established as the sole lexical cause |
| Remaining classification | All 12 semantically inconclusive |

In particular, vocabulary definitions need not repeat the target word's lexical
anchors. That general possibility does not prove these six definitions select
the correct contextual sense. No synonyms or lexical thresholds were added.

## 10. Three relevance cases

Two are `detail` with question_entity_missing decision steps. One is `main_idea`
with question_overlap_missing. All three have the secondary entity label because
the final named-question guard participates in rejection selection.
Two pass case-only replay; one still fails.

Genuine irrelevance: 0 established. Contextual-referent false negative: 0
established. Main-idea/inference heuristic false negative: 0 established.
Evidence-selection mismatch: 0 established. **All three remain semantically
inconclusive**, with the concrete entity/overlap mechanisms above.

## 11–14. Non-overlapping causal adjudication totals

| Causal classification of the 28 rejected candidates | Confirmed count |
| --- | ---: |
| Genuine provider semantic errors | 0 established |
| False grounding/relevance-validator rejections | 0 established |
| False reference-policy rejections | 0 established |
| Genuine unsafe reference combinations | 0 established |
| Genuine irrelevant questions | 0 established |
| Inconclusive | 28 |

These conservative adjudication totals must not be confused with mechanically
confirmed rejection counts: 15 answer-support, 10 non-adjacency and 3 relevance.
No causal count is manufactured from those primary labels.

## 15. Dominant remaining blocker

Answer-support failures are the largest observed gate (15/28, 53.6%);
non-adjacency accounts for 10/28 (35.7%), relevance for 3/28 (10.7%).
The observed gates are mixed. However, deciding whether grounding is overly
strict, provider semantic quality is poor, or reference locality rejects safe
composition requires evidence not established here. A rejection-frequency
majority is not a confirmed root-cause majority. Therefore none of the five
“ROOT CAUSE CONFIRMED” verdicts is warranted: **INCONCLUSIVE**.

## 16. Minimal bounded next step, not implemented

Keep server passage selection, strict JSON schema, four options, local catalog,
three-call budget, independent rejection, idempotency and current hard guards.
Do not remove adjacency, add broad synonyms, lower thresholds, union distant
facts, or suppress entity checks on this evidence.

The smallest justified prerequisite is provenance completion: for a rejected
reference pair, record bounded selected catalog positions or offsets in the
existing opt-in private capture, before admissibility rejection. The already
captured authoritative passage then permits exact local reconstruction without
storing IDs in normal metadata. Derived gap/intervening-count/paragraph facts
can remain bounded structural metadata. Preserve private/normal separation and
existing capture caps. This is a recommendation only; no instrumentation was
changed in this analysis turn.

For offline investigation, use invented fixtures before proposing a rule change:
an immediately adjacent same-subject supported pair; a one-unit gap caused only
by a formatting unit; a one-unit gap that changes subject; a distant same-topic
pair without an explicit causal link; conflicting quantities/polarity; a
sentence-initial common noun versus a genuine named subject; an unambiguous
pronoun antecedent versus two competing antecedents. Current code should retain
its existing decisions until positive and adversarial cases justify one precise
bounded adjustment. No validator rule change is recommended as confirmed yet,
so there is no claimed real-derived positive fixture or calibrated new limit.

## 17. Is another paid test necessary?

**Not now.** Another generation request with the same capture fields would not
resolve the missing selected-pair provenance. First check whether an existing
locally retained provider response/request artifact can supply the missing
positions and accepted-type trace without any new call; none is available in
the inspected matching capture/normal trace. Then complete offline adjudication
and, only if separately authorized, any minimal provenance instrumentation or
validated remediation. Real-provider acceptance would eventually require a
separately authorized controlled run, but no such run was executed, scheduled,
or authorized by this analysis report.

## Analysis verification and files

The local analysis script ran successfully and produced fixed-label aggregate
metadata. Diagnostic replay had no active normal/private trace and made no
provider or database call. Production code was read only; no production tests,
build, deployment or live mutation were rerun for this documentation-only task.
`git diff --check` passed. Earlier 298-backend/256-frontend/49-SQL results remain
historical hardening evidence, not newly executed acceptance results.

New files only:

- `docs/reading-final-deep-analysis.md`
- `docs/reading-final-deep-local-analysis.py`
- `docs/reading-final-deep-analysis-metadata.json`

The private capture was read locally and left untouched.
