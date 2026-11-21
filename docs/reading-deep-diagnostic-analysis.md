# Sanitized real Reading diagnostic analysis

**ROOT CAUSE CONFIRMED — MIXED**

Request ID: `07b617e4-bcf8-4599-82c3-bbe44a81c0cd`.

This report contains counts and abstract mechanisms only. The private file was processed locally through read-only scripts; no candidate/PDF text, questions, options, answer keys, evidence excerpts, identity or credentials were emitted or copied into this report. The private capture remains unchanged in its Git-ignored directory. No remediation was implemented, and no provider call, deployment, commit or push was made.

## Capture integrity and actual run

The corresponding private capture is 126,138 bytes, **not truncated**, and contains **25 rejected objective candidates**. Matching normal metadata confirms that these are all returned candidates in this request, not a sample of them.

| Attempt | Returned | Parsed | Retained | Provider |
|---|---:|---:|---:|---|
| 1 | 10 | 0 | 0 | Success |
| 2 | 5 | 0 | 0 | Success |
| 3 | 10 | 0 | 0 | Success |

HTTP 422 / generation_invalid; three calls; zero history similarity; persistence not reached. The source window remained [0,9455), with four scoped sessions, eight questions and three completed scores. These results belong to this captured request and differ from the preceding 5/4/8 run that retained one candidate.

| Primary category | Count |
|---|---:|
| ANSWER_NOT_SUPPORTED | 10 |
| EVIDENCE_NOT_IN_PASSAGE | 6 |
| QUESTION_NOT_RELEVANT | 4 |
| NEGATION_MISMATCH | 4 |
| EVIDENCE_NOT_IN_SOURCE | 1 |
| **Total** | **25** |

Secondary categories: ANSWER_ENTITY_MISMATCH 7, ANSWER_LEXICAL_SUPPORT_LOW 7, ANSWER_POLARITY_MISMATCH 4. Seven membership failures did not reach answer validation. There were no ANSWER_ANCHOR_MISSING or numeric-mismatch secondary failures in this request.

## Classification totals

Each candidate receives one classification. Counts are candidate occurrences, including repeated mechanisms across attempts; they are not counts of unique source facts.

| Classification | Count | Share |
|---|---:|---:|
| Genuine model/candidate contract error | **7** | 28% |
| Confirmed false validator rejection | **9** | 36% |
| Inconclusive semantic support | **9** | 36% |
| **Inspected** | **25** | **100%** |

The genuine errors comprise six absent displayed-passage quotations and one absent source quotation. No additional wrong-entity, wrong-number, unsupported-answer or genuine-polarity error is asserted without sufficient semantic evidence.

The false rejections comprise four contextual-reference/relevance failures, four polarity-scope failures, and one combined plural-normalization/entity-detection failure. These subcategories are mutually exclusive here. Pronoun-resolution and relevance labels describe the same four cases and must not be added together again.

The nine inconclusive cases comprise seven lexical-support failures and two answer-entity failures. A missing normalized word, capitalized token or plausible inference is not enough to prove either factual error or entailment. They are not counted as model errors or validator successes/failures by assumption.

## Entity mismatch and reference handling

Of the **seven** entity secondary failures:

- **Four confirmed false rejections** arose from question relevance. The named referent is established in the displayed context, the answer's factual anchors are present in both evidence quotations, and the source excerpt uses a pronoun after an introductory modifier. The resolver recognizes only a clause beginning directly with a subject pronoun. It returns no contextual name here; the relevance gate then requires the question's name inside that narrow evidence clause. This is a failure to bind an established reference, not a demonstrated wrong entity or an actor chosen incorrectly.
- **One confirmed false rejection** treats a capitalized, sentence-initial common plural noun as an entity. Its singular counterpart is present in the evidence, all other answer anchors are supported, and no explicit numerical quantity is involved. The missing closed plural equivalence and capitalization heuristic combine to report an entity mismatch. This is not an invented proper name.
- **Two remain inconclusive**. An answer detail and a vocabulary definition introduce entity-tagged content absent from the captured supporting excerpts and displayed passages. Capitalization alone cannot establish whether it is a real identity error, ordinary descriptive wording or a valid semantic definition. Neither is automatically licensed through pronoun resolution.

Confirmed counts: true wrong entity **0 established**; contextual-reference false negatives **4**; common-noun/entity plus plural artifact **1**; ambiguous semantic/entity support **2**. No confirmed active/passive actor-role reversal was observed. No question-scaffolding-as-entity mechanism was established in the four confirmed relevance cases.

Responsible components: entity detection, contextual reference resolution and relevance validation. Do not simply ignore all named entities or permit arbitrary antecedents.

## Lexical support and anchor handling

All **seven ANSWER_LEXICAL_SUPPORT_LOW** cases were examined. None was an empty-answer-anchor failure.

| Lexical pattern requiring semantic adjudication | Count |
|---|---:|
| Answer anchors distributed across several source propositions | 3 |
| Broader inference/main-idea wording not established by literal overlap | 3 |
| Cause/effect wording with an additional descriptive/frequency anchor | 1 |

In the three multi-proposition cases, the complete source quotation contains the answer anchors, but no single extracted clause contains them all. Two also have complete anchor coverage in the passage quotation; the third does not. This identifies the clause-containment bottleneck, but **does not prove** that combining the propositions preserves subject, relation, causality or the intended inference. These remain inconclusive rather than authorizing unrestricted token union.

In the other four, missing content may represent an unsupported addition or an ordinary semantic paraphrase. The captured lexical projection does not establish the missing semantic relationship. They require explicit local semantic adjudication and a corresponding abstract positive/negative fixture before adding aliases or allowing an inference. No safe synonym, nominal/verb conversion or grammatical-scaffolding exception was confirmed for these seven merely because the option appears plausible.

Separately, the common plural case above **does** establish a bounded normalization artifact: exactly one missing plural anchor has its singular form in the evidence, and the same token is erroneously classified as an entity. It is counted once under confirmed false rejections.

Responsible components: answer grounding and clause selection for the three multi-proposition cases; candidate/schema wording and semantic support validation for the remaining unresolved cases. No general overlap threshold or blanket acceptance of missing words is justified.

## Negation and polarity

All **four** NEGATION_MISMATCH / ANSWER_POLARITY_MISMATCH cases are confirmed false rejections:

- **Three** transfer negative polarity from an effect/main proposition to the positively stated causal proposition supporting the answer. The causal portion contains the answer anchors. A negative outcome does not negate its stated cause.
- **One** contains the supported affirmative proposition before a negative subordinate proposition. The answer predicate/anchors are supported in the affirmative portion; the negative portion concerns other proposition content. The selected clause retains both, and a single polarity bit is applied to the whole clause.

Counts: genuine answer/evidence polarity contradiction **0 established**; causal-subclause scope artifacts **3**; separate negative-subordinate scope artifact **1**.

The problem is proposition scope inside a selected clause, not simply negation in another unrelated sentence. Splitting at existing sentence/contrast/conjunction boundaries does not cover these constructions.

Responsible components: clause/proposition selection and polarity handling. Opposite polarity for the **same subject and predicate** must remain invalid.

## Question relevance

All **four QUESTION_NOT_RELEVANT** cases are the contextual-reference failures described above. Three are detail questions and one is main idea. Factual answer support and a question-topic overlap are present; rejection occurs specifically at `question_entity_missing` on the source side. Passage-side answer validation is consequently not reached.

Counts: truly unrelated question **0 established**; contextual named-reference heuristic false negatives **4**. This capture does not establish a separate inference-specific relevance defect or a reason to remove the relevance gate.

Responsible components: bounded pronoun/context binding and relevance validation. Context may establish who a quotation refers to; it must not supply an otherwise missing answer fact.

## Source and displayed-passage membership

**Six genuine displayed-passage contract violations:** local normalization and contiguous-membership checks were recomputed against the captured authoritative displayed passages. All six quoted excerpts are absent. Four do not even have full token coverage in the displayed text; two use tokens that occur somewhere in it but not as the required contiguous quotation. Punctuation/case/whitespace normalization does not repair the mismatch.

All six are also absent from the provider-proposed passage. For these records, proposed and authoritative passage text agree. They therefore do **not** show a valid provider quotation invalidated only by top-up replacement. The generator cited wording it had not actually put into the displayed passage.

**One genuine source-quotation contract violation:** the captured gate records failure of the normalized contiguous source check, while the passage check passes. The original full PDF was deliberately not captured, so source absence cannot be independently recomputed from this private file alone. The direct runtime membership result is the evidence for this classification; no source-normalization defect is demonstrated. Treat this as a recorded source citation violation, not proof that the underlying educational idea is false.

Counts: missing passage quote **6**; recorded missing source quote **1**; confirmed membership-normalization false negatives **0**. These hard checks must remain unchanged.

Responsible components: model generation contract and candidate citation/schema construction. No top-up-only defect is established by this request: normal metadata shows zero retained candidates throughout, so the partial-retention top-up path was not entered.

## Dominant mechanism and ownership

The confirmed failure is **mixed**. Both real contract violations and real validator false negatives occur in this one request. Among the 16 classified cases, nine are validator false rejections and seven are candidate citation errors. The remaining nine prevent a defensible claim that either side dominates the entire 25-candidate population.

The largest *confirmed validator* mechanism is reference/polarity handling: eight candidates combined. The largest *confirmed model contract* mechanism is citation mismatch: seven candidates. This is not a provider transport, request-shape, history-similarity, source-window or persistence failure; all candidates were rejected before a complete set or persistence existed.

| Issue | Remediation belongs in |
|---|---|
| Modifier-led contextual pronouns rejected as missing names | Reference resolution and relevance validation |
| Common plural noun treated as an unsupported entity | Closed grammatical normalization and entity detection |
| Main/effect negation applied to positive cause | Proposition selection and polarity handling |
| Other subordinate predicate's negation applied to supported fact | Proposition selection and polarity handling |
| Passage quotation not present in generated passage | Generation contract and candidate citation/schema |
| Source quotation fails runtime membership | Generation contract and source citation/schema |
| Multi-proposition or semantic wording with uncertain support | Local semantic adjudication, then targeted grounding/schema fixtures |

## Minimum remediation recommendation — not implemented

1. Preserve abstract offline positive/negative fixtures for the **nine confirmed false rejections**. Reproduce modifier-led references, common plural nouns without numeric claims, negative effects with positive stated causes, and affirmative propositions followed by negative subordinate predicates. Include ambiguous-antecedent, opposite-polarity, wrong-subject and wrong-number negatives.
2. Extend reference recognition only where the established subject is unambiguous, including safe introductory modifiers. Keep unknown/ambiguous actors rejected. Correct the demonstrated common-noun/plural case without generic stemming of names or numerical facts.
3. Apply polarity to the supporting subject/predicate proposition, independently of its causal or other subordinate proposition. Do not merely delete negation from consideration.
4. Keep exact normalized source/passage membership. Tighten citation construction so candidate quotations are selected from the actual source/displayed passage rather than paraphrased or guessed. Favor bounded, verifiable citation references/schema checks over another broad prompt-only rewrite. The current run provides no evidence that top-up retention needs changing.
5. Resolve the **nine semantic inconclusives** locally before permitting further synonyms, multi-clause combinations or broader inference. Require explicit support/contradiction fixtures for each proposed allowance. Do not relabel all missing anchors as grammatical wording or genuine fabrication by default.

No production code, prompts, validation, schema, CEFR, history, persistence or HTTP behavior was modified in this diagnostic turn. Only this sanitized report was added.

## Safeguards to preserve

Keep source and displayed-passage membership, material/class authorization and Active-profile checks, private backend PDF access, server-side answer-key protection, strict integer keys, four distinct options, exactly five final questions, B1 blueprint, duplicate rejection, source-window/history scope, existing recovery/persistence behavior and three-call maximum with zero SDK retries. Keep genuine same-proposition negation, wrong entities/numbers, invented facts and unsupported external knowledge invalid. Keep private capture local/ignored/default-off and never copy it into evidence or reports.

## Paid-call decision

**Another paid call is not necessary for diagnosis or the next offline remediation.** The existing capture confirms both citation-contract errors and bounded validator defects. Do not retry now. First resolve the semantic gaps, implement only an explicitly authorized targeted repair, and verify abstract offline regressions. Any later paid acceptance test should be a separate user-controlled decision.

No tests/builds were rerun in this report-only turn because no application code changed. Branch remains `development`. No Phase 16F.3, commit, push or deployment was performed.
