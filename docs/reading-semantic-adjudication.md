# Local Reading semantic adjudication

**MIXED SEMANTIC FAILURE CONFIRMED**

**Is the validator too lexical? YES — CONFIRMED.** The same run contains genuine
unsupported provider claims. Allowing paraphrases must not remove factual safety
checks or automatically accept every rejected candidate.

Analysis only on `development`, using existing request
`377355fe-c377-4e43-99e6-9fcb258966ff`. The user explicitly authorized reading the
private capture into the tool/model context for this review, with an aggregate-only
report. Private content was not copied into this document. No provider/API call,
production edit, history/material/CEFR change, commit, push or deployment occurred.

## 1–4. Review scope and decisions

All 29 rejected rows were reviewed against the actual authoritative passage,
question, all four options, selected answer and cited evidence. Non-adjacent
selected units and intervening text were reconstructed locally. This review
assesses English meaning and contextual support; it does not treat the existing
validator's pass/fail result as the semantic answer.

| Adjudication | Count |
| --- | ---: |
| A: should be accepted on semantic grounds | 22 |
| B: correctly rejected on semantic grounds | 3 |
| C: inconclusive or not safely acceptable as a complete MCQ | 4 |
| Total | 29 |

“A” means the answer meaning is supported under the question's intended scope.
It does **not** authorize persisting a row with a violated mechanical citation
contract. One A vocabulary row still has a correctly enforced reference-count
violation. Two C rows have supported selected answers but also another defensible
option, so their complete MCQ cannot safely be accepted.

| Type | Rejected rows reviewed | A | B | C |
| --- | ---: | ---: | ---: | ---: |
| detail | 3 | 3 | 0 | 0 |
| main_idea | 7 | 6 | 0 | 1 |
| vocabulary | 7 | 6 | 0 | 1 |
| cause_effect | 6 | 5 | 1 | 0 |
| inference | 6 | 2 | 2 | 2 |

The one already retained candidate is outside this 29-row adjudication. The
actual application still retained only `detail`; no retrospective persistence,
generation or acceptance run was performed.

## 5. Vocabulary findings

Six of seven definitions are semantically supported in context. One is
inconclusive because its wording can denote a different kind of task and is
not a sufficiently precise definition for unconditional acceptance.

Five supported vocabulary meanings were rejected by grounding/relevance:
four answer-support failures and one relevance failure. The sixth supported
meaning was rejected because it supplied two references for a type requiring
one. That contract rejection is correct; the definition itself is not wrong.

The supported definitions use ordinary different lexical roots or a broader
correct semantic category. Several initial-capital common words were treated
as named entities. Current code attempts to find the definition's content
anchors and apparent entities in the cited text, rather than deciding whether
the definition expresses the target's contextual meaning.

**Vocabulary is partly failing because the validator expects definition content
to appear lexically in the passage. This is confirmed by semantic review.** It
is not merely a hypothesis based on zero anchor overlap.

Six explicit targets have exact surface matches in the display. The seventh
uses a plural form of an actually present singular word: semantic review finds
a valid inflectional target relationship. The earlier report's “absent target”
was correct as an exact-string observation, but should not be interpreted as
an invented lexical concept or wrong contextual sense. Target lemma recognition
must remain separate from factual quantity changes in an answer.

No clearly wrong contextual sense is confirmed among the seven. The imprecise
definition remains C; do not count it as either a confirmed false rejection or
a confirmed provider semantic error.

## 6. Main-idea findings

Six summaries are supported at the scope of the conversation named by their
questions. Their wording need not occur in the passage. Five were stopped by
non-adjacency; one was stopped by lexical answer grounding.

The non-adjacent cases combine content from the same coherent discourse, rather
than inventing relationships between unrelated subjects. Four require a wider
conversation scope; one is a nearer summary case. Their semantic validity does
not justify allowing arbitrary distant unions for other question types.

One further selected answer identifies a real subtopic, but the question also
permits another offered option that is a real topic. That complete MCQ is C,
despite the selected answer being supported. Fixing lexical rejection alone
would not solve its answer uniqueness.

Selected endpoint units do not always independently justify a summary. A
main-idea validator needs the full bounded passage/identified discourse scope,
not a fabricated union of endpoint facts. Scope must follow the question and
server-owned text; it cannot be supplied as an unrestricted provider assertion.

## 7. Cause/effect findings

Five answers preserve the actual causal or conditional relationship. Rejections
stem from dialogue speaker attribution, pronoun/role resolution, paraphrase,
and one safe local non-adjacent span. Two repeated conditional-plan candidates
are valid under their question's stated condition and the speakers' expressed
agreement; this is not a claim that the planned event is guaranteed in reality.

One answer invents a comparative consequence that the text does not establish.
It is correctly rejected. Having related activities in neighboring units does
not prove that one creates the claimed benefit.

## 8. Inference findings

Two answers are conservative restatements of an explicitly described recurring
behavior. Frequency weakening to occasional occurrence is supported, and an
ordinary behavioral paraphrase does not add an explicit motive.

Two others add unsupported mental states: one introduces deliberate motivation,
and one turns a habitual action into evidence of enjoyment. Both are correctly
rejected. Behavior alone does not entail preference or intention.

One broad lifestyle evaluation remains C: the described actions suggest
healthful features, but the unqualified overall assessment is not safely entailed.
Another C row has a supported selected fact but an additional defensible option.
Those uncertainties must not be repaired by simply lowering an entailment threshold.

## 9. Reference findings

The nine NON_ADJACENT cases separate as follows:

| Semantic support category | Count |
| --- | ---: |
| Safe directly connected local span | 1 |
| Safe passage/discourse-scoped summary | 5 |
| Genuinely unsafe claimed composition | 2 |
| Inconclusive broader evaluation | 1 |
| Total | 9 |

Thus six have supported meanings that the universal adjacency policy prevents
the system from considering. Only **one** is evidence for a narrowly bounded
local-gap exception. Five require a distinct summary scope, not a larger
universal gap limit. The two unsafe cases add a causal result or a preference;
their selected units do not license those claims.

Of the one-gap cases, one is valid: a short conversational acknowledgement lies
between an observation and its explicit explanation. Another adds an unsupported
effect; the third is the inconclusive lifestyle evaluation. The two-gap summary
is supported at discourse scope. Mere gap size therefore cannot decide acceptance.

The single TYPE_NOT_ALLOWED vocabulary case has a supported meaning but an
unnecessary distant second citation. Keep its one-reference contract. It can be
regenerated with appropriate evidence; do not silently drop the extra reference.

Reference-policy totals: six semantic false exclusions; two semantically unsafe
rejections; one correctly enforced vocabulary contract rejection; one inconclusive.
The three true policy/contract rejections are not all provider answer-meaning errors.

## 10–12. Counts and actual mechanisms

**Confirmed lexical/contextual grounding or relevance false rejections: 15.**
These are ten ANSWER_NOT_SUPPORTED and all five QUESTION_NOT_RELEVANT rows.
Type distribution is detail 3, vocabulary 5, main_idea 1, cause_effect 4,
inference 2. Confirmed false reference exclusions add six separate rows.

| Primary false-rejection mechanism (one assignment per affected A row) | Count |
| --- | ---: |
| Conventional grammatical/time expression equivalence | 1 |
| Dialogue speaker/coreference and causal/conditional binding | 6 |
| Contextual vocabulary definition and common-noun/entity heuristics | 5 |
| Passage-scoped main-idea abstraction at grounding gate | 1 |
| Conservative frequency/behavioral paraphrase | 2 |
| Passage-scoped summary stopped by reference policy | 5 |
| Explicit local relation separated by a short dialogue unit | 1 |
| Supported vocabulary meaning with a correct reference-contract rejection | 1 |
| Total A rows | 22 |

The first fifteen mechanisms occur at grounding/relevance gates; the next six
at reference policy. Mechanisms can overlap linguistically, but this table assigns
one primary mechanism to avoid double-counting. Inflection is additionally relevant
to one supported vocabulary target, not a separate row added to the total.

**Confirmed genuine provider semantic errors: 3.** Abstract reasons are an
unsupported causal consequence, unsupported deliberate motive, and unsupported
preference. Two are also unsafe reference compositions, so those counts overlap.

**Inconclusive: 4.** One imprecise definition, one overly broad evaluative inference,
and two MCQs with another defensible option. These are not examples that a
semantic adapter should automatically accept.

For a non-overlapping reconciliation of all 29 rows:

| Outcome/mechanism | Count |
| --- | ---: |
| False grounding/relevance exclusion | 15 |
| False reference exclusion under semantic product requirement | 6 |
| Supported meaning, correctly rejected reference contract | 1 |
| Genuine unsupported provider answer | 3 |
| Inconclusive/MCQ ambiguity | 4 |
| Total | 29 |

The earlier INCONCLUSIVE reports established structural facts without semantic
access to the private language. This review supersedes their semantic uncertainty,
not their trace accounting. In particular, unchanged-validator replay failing
on a full span does not establish that the English meaning is unsupported.

## 13. Recommended bounded validation model

Use a layered validator, preserving the server-owned passage, strict schema,
exact four options, maximum three provider calls, independent rejection,
idempotency, transactional persistence, privacy and history preference behavior.

1. **Mechanical guards and verified factual contradictions.** Keep shape,
   uniqueness, key and catalog guards. Normalize explicit number/time expressions.
   Bind actors and pronouns using dialogue speaker labels and bounded context.
   Reject proven entity-role, quantity, temporal order, negation, direction or
   causal contradictions. A capitalized ordinary word or an unresolved pronoun
   is uncertainty, not proof of a wrong entity.
2. **Bounded semantic support.** Preserve the current directly supported fast path.
   For unresolved lexical failures, evaluate contextual meaning on a permitted
   evidence scope. Vocabulary uses the target-bearing context and its lexical
   sense; detail/cause/inference use a bounded contiguous context; main idea uses
   the bounded question-referenced discourse/authoritative passage. Distinguish
   entailment, contradiction and uncertainty. Definitions and summaries must
   preserve meaning rather than repeat source anchors.
3. **Final safeguards.** Keep verified factual contradictions as vetoes. Reject
   uncertain support, ambiguous referents, overly broad claims, or multiple
   defensible options. Revalidate the complete five-type set before persistence.

A pretrained semantic model running locally can provide an entailment signal
without training a custom model or adding generation-provider calls. Its decision
thresholds must be calibrated against positive and adversarial fixtures; its score
alone is not factual proof. A contextual-definition/MCQ task may require more
than plain sentence-pair entailment, so assess that capability offline rather
than assuming it. Keep source text local to the backend and diagnostics private.
Do not add a giant synonym dictionary.

An extra hosted verifier would be a separate cost/privacy/budget design decision.
It must not silently exceed the existing three-provider-call maximum. No verifier
or external service was invoked for this analysis.

## 14. Proposed conditions and invented fixtures

All examples below are invented; none is copied from the private material.
These are design specifications, not implemented rules or calibrated thresholds.

| Condition to validate | Positive invented fixture | Adversarial negative fixture | Real-review justification |
| --- | --- | --- | --- |
| Dialogue actor binding: a first-person clause inherits its explicit speaker within the same turn, ending at a speaker change | `Omar: I repaired the radio.` → Omar repaired it | Attribute that repair to a different speaker | Supported details/causes were rejected because named actors were absent from isolated first-person excerpts |
| Conventional time units preserve the same normalized clock value | A train departs `at eight` in a clock-time context → `eight o'clock` | Change it to eighteen or add an unsupported AM/PM distinction | A correct time expression failed on extra grammatical content |
| Contextual definition preserves the target's sense; no requirement that definition words occur verbatim | `The parcel is fragile; handle it carefully.` → easily broken | Interpret it as unbreakable or as an unrelated word sense | Five supported definitions/category meanings failed lexical/entity checks |
| Vocabulary target inflection is lemma identity only, not a factual quantity conversion | Ask the contextual meaning of plural `shipments` when singular `shipment` occurs | Turn one delivered parcel into several delivered parcels in a factual answer | One exact-surface target mismatch was a legitimate word-form variation |
| Causal restructuring preserves participants, cause, effect and direction | `Ice caused the bridge to close.` → the bridge closed because of ice | Reverse cause/effect or replace ice with a different cause | Supported causal/conditional paraphrases failed despite preserved relationships |
| Conservative inference must not add motive/preference or stronger frequency | Recurrent failures to attend an event → the person sometimes misses it | Infer they deliberately avoid it, enjoy avoiding it, or always miss it | Two valid behavioral paraphrases coexist with two genuine mental-state inventions |
| Main idea summarizes the specified bounded discourse; alternative options must be less defensible | A passage about maintaining bicycles → bicycle maintenance | Select an incidental repair detail as the overall topic, or supply two equally supported topic options | Six valid summaries coexist with an ambiguous topic MCQ |
| Local two-reference exception: at most one intervening unit, explicit coherent relation, no factual conflicts, no invented emotion/effect | Observation; short acknowledgement; explicit explanation by the same participant | Neighboring activities with a fabricated benefit or preference | One valid one-gap causal case, one invalid and one uncertain one-gap case |
| Final unique-answer check tests all options under the same question/scope | Only one option follows from the stated facts | Two distinct options are both true for an open-ended “what can be inferred” question | Two rows cannot safely be accepted as complete MCQs despite a supported selected answer |

For the local-gap rule, **N=1 is the smallest positive bound supported by the
valid local case**, but the bound alone is insufficient. Any span-character cap
is an engineering parameter to validate offline, not a threshold established by
one observation. Do not generalize this exception to distant summaries; give
main idea its own bounded semantic scope. Keep one-reference vocabulary.

## 15. Smallest production change recommended next

Begin with a narrowly scoped semantic fallback for **vocabulary**, in the existing
candidate-validation boundary. Preserve all mechanical/reference guards and the
fast path; replace automatic rejection from missing definition anchors or
capitalized common-word entity detection with an explicit contextual-definition
decision: supported, contradicted, or uncertain. Recognize a bounded target lemma
relationship separately from factual quantities. Uncertain definitions and
ambiguous MCQs remain rejected.

This is the smallest first slice justified by five confirmed vocabulary false
exclusions. It should include offline positive/wrong-sense/changed-fact/ambiguous
option fixtures and measured behavior before deployment. It will not alone repair
all five blueprint types: dialogue attribution, summary scope and the one-gap
causal exception are later bounded slices, each requiring their own tests.
Do not promise full Reading acceptance from the vocabulary slice alone.

No production remediation was implemented in this turn. No new gap, synonym,
entity, lexical, relevance, passage or schema rule was applied.

## Verification and future real test

The existing capture and source code were read only. No private text was exported
into documentation or new fixtures. No paid or other provider/API request was
made. Application tests/builds were not rerun for this analysis-only report.
`git diff --check` passed.

Another real request is not needed to establish these semantic findings. After
a separately authorized bounded implementation passes offline/adversarial and
regression tests, one controlled real Reading action is appropriate to assess
provider integration and final persistence. It was not executed or scheduled.

Only `docs/reading-semantic-adjudication.md` was added by this task.
