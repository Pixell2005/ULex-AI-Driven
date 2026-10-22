# ULex Writing unified contract: architecture findings and review decision

Status: DESIGN REVIEW REQUIRED. No production implementation in this task.
The implementation stop follows section 10 of the supplied Unified Writing Task,
Evidence & Semantic Evaluation Contract instruction: public schema changes and
unapproved product decisions must be reviewed before implementation.

## Verified starting point

- Branch: `backup/reading-phase16f-stable`.
- HEAD: `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a`.
- Index: 247 paths, SHA-256
  `8a3820051c12b46ec10535ecf24f593222f7403ccca10472d992d2cadc545c48`.
- Prior complete results: 2,440 backend executions / 2,427 unique IDs;
  591 frontend tests / 44 files; TypeScript/build passed; 221 Python files.
- D/E/F repairs remain active. No live service requests are authorized here.

## Current authoritative data and missing links

1. `routes/ai.py` authorizes material access before private PDF extraction and
   takes Student CEFR from the authenticated active profile. Browser level is
   not authoritative for Student generation.
2. Writing generation receives a selected source prefix and asks the model for
   `question`, `instruction`, `source_quote`. `writing_source.py` rejects explicit
   metadata-only source before client construction. `writing_policy.py` supplies
   the server-owned length instruction and rejects bounded task-embedded counts.
3. `exercise_design.parse_exercise` checks normalized quotation membership. It
   does not prove prompt/source entailment. `ExerciseData` discards Writing's
   source quote; it has no Writing requirement or provenance envelope.
4. Generation persists one Writing question, the instruction in the action's
   `safe_response`, material/owner associations and CEFR snapshots. There is no
   structured objective, task type, or required-element assessment contract.
5. The evaluation route loads the owned session and `id,question_text` for its
   productive question. It does not retrieve the generation instruction, source
   quote, source window, or generation action envelope for Writing evaluation.
6. The evaluator receives `question`, `student_answer` and session CEFR. Its
   user message contains only the first two; CEFR and current length policy are
   in the system instructions. It uses at most two calls, SDK retries zero.
7. The parser validates four criteria, score types/matching row breakdown,
   exact answer quotes and closed local operations. Those checks do not entail
   the truth of arbitrary feedback prose. Overall Writing score has no newly
   imposed arithmetic formula or off-topic penalty.
8. Writing v2 developmental prose is server-owned, selected by a model focus;
   choosing the focus remains a semantic judgment. Its five focuses and six
   levels are preserved. Its hypothetical placeholders are explicitly labelled
   by the current UI, not represented as actual Student experiences.
9. Top-level feedback/strengths/improvements survive evaluation and persistence
   as model prose. Several criterion fields also survive. `stored_review` checks
   saved shape; it is not a semantic/factual verifier.
10. Result/History reuse the saved review. V2 non-developmental `issue=null` is
    rendered as "Handled well". V2 has no requirement/relevance assessment or
    uncertainty representation. `UNCERTAIN` is not a valid feedback mode.

For a valid productive criterion review, `resultExperience.ts` builds highlights
from criterion `what_was_good` and `practice_tip`, rather than displaying every
top-level string. Its fallback path uses saved feedback/strengths/improvements
when detailed review is unavailable. Thus persistence of an unsafe root claim
is proven, but it is not claimed that every root claim appears in every normal
v2 Result. Unsafe criterion prose can still reach the normal detailed UI.

Authority distinctions: authenticated identity, authorized material association,
stored level, exact source/answer bytes, reconstructed operation and word count
can be server-established. Task relevance, requirement fulfillment, pedagogical
focus and score appropriateness remain model judgments. Exact evidence IDs or
quotes alone do not establish those judgments.

## Reproduced A/B/C behavior

The new `test_writing_unified_contract_audit.py` executes current production
generation/evaluation/parser/readers using synthetic data and mocked transports.
There is no proposed production validator in the test harness.

| Group | Unique tests | What execution establishes |
|---|---:|---|
| Relevance | 42 | Seven controls at all six levels; even supplied OFF_TOPIC/UNCERTAIN labels are ignored, and NO_ISSUE can survive |
| Factual claims | 42 | Six fabricated fact categories across seven public prose locations survive current evaluation |
| Requirements | 30 | Five coverage cases at all six levels; extra assessment IDs/statuses are not an enforced contract |
| Existing boundaries | 10 | Current provenance loss, local quote/operation rejection, false explanation gap, v1/v2 compatibility, safe developmental output, minimum, retry and no-write controls |

Relevant and paraphrased answers are positive controls; partial/unrelated,
same-vocabulary/different-topic, other-material and ambiguous answers expose
the limits of structural acceptance. A passing observation test documents an
OPEN acceptance gap; it does not endorse the returned score or model label.
There is no claim that the synthetic semantic labels constitute a general
English oracle. Known literal omissions/unsupported synthetic facts are review
controls, not a keyword-based production detector.

Root causes:

- A: no structured task alignment assessment; quotation membership is checked
  independently of relevance. Generation-to-source alignment has the same limit.
- B: unbounded semantic claims are mixed with evidence, corrections and advice
  in plain strings. A valid local edit does not validate every explanation clause.
- C: task requirements are free text and disappear as a separate assessment
  concept. There is no enforced relationship between missing/uncertain coverage
  and a content NO_ISSUE row. The existing measurable 20-word minimum is enforced
  before evaluation/persistence; it does not establish semantic completeness.

## Storage feasibility without migration

The database does not currently provide a generic Writing JSON exercise field:

- `exercise_questions.review_metadata` is constrained to Reading in migration
  008. The current persistence RPC writes it only for Reading. Reusing it for
  Writing would require a prohibited schema/RPC migration.
- Passing extra keys in `p_questions` does not persist them: the RPC projects
  known fields. Productive `options` and `reading_passage` are set to NULL.
- `practice_sessions.answers` can hold versioned review JSON at completion, but
  it does not currently carry an atomic generated-task snapshot for pending
  Writing practice.
- `practice_generation_actions.safe_response` is JSONB and service-role-only.
  Its instruction field is populated from the existing `p_instruction` argument.

A no-migration option is a bounded Writing-specific versioned envelope encoded
in `p_instruction`, stored atomically in `safe_response`. Speaking demonstrates
the physical pattern, but its implementation must remain untouched. Writing
would need its own encoder/decoder, recovery/public serializer and owned-session
lookup. The public response must decode to ordinary instruction text before
returning it; raw source/provenance must never leak in the instruction string.
Every retry/recovery must use the same stored task snapshot. Unknown/malformed
versions must fail closed. Legacy plain instructions must remain legacy; no
requirements or provenance should be invented retrospectively.

This option is feasible at the inspected schema level, not implemented or
validated against a live database. Whether it is the accepted long-term storage
representation requires review. Do not silently reinterpret Reading metadata,
use an in-process cache as durable task storage, or retrofit historical rows.

## Proposed integrated contract (design, not active schema)

### Server task envelope v1

Server establishes task/action/session identity bindings, authorized owner and
material identity, level snapshot, exact task text, word-policy snapshot and
source fingerprint. Model-produced candidate requirements are untrusted.

An open Writing task may have a bounded explicit list (proposed maximum four)
of required elements. Each requirement has an ID, exact wording visible to the
Student, and `OBJECTIVE` or `SEMANTIC` assessment kind. The displayed task should
be composed from the validated fields, so hidden requirements cannot be added
only at evaluation time. A requirement is not valid merely because it quotes a
Teacher sentence; its task/source relationship still needs semantic judgment.

Start with the current open-response task type; do not invent message/form
requirements or per-level scoring rubrics. Word policy stays minimum 20,
recommended ranges A1 20–40, A2 40–70, B1 80–120, B2 140–190, C1 220–260,
C2 260–320; no hard maximum or automatic score penalty. Preserve the existing
10,000-character request boundary and other security limits.

Source evidence must be resolved against actual authorized server source bytes,
with exact excerpt/spans and source fingerprint. Only opaque identity/digest and
Student-visible requirements belong in public task metadata; private PDF text
must not become public merely to support the contract.

### One existing evaluator response, with bounded assessments

Use the same call to assess all four criteria plus relevance and requirement
coverage. Candidate relevance values are ON_TOPIC, PARTIALLY_ON_TOPIC, OFF_TOPIC,
UNCERTAIN. Candidate coverage values are FULFILLED, MISSING, UNCERTAIN.

Validate exact requirement identity sets, no duplicate/unknown IDs, quote
membership/occurrence where supplied, evidence type, score shapes and bounded
mode consistency. A model-supplied FULFILLED status and an authentic quote still
do not prove semantic fulfillment. MISSING generally has no quote of the absent
information; never fabricate one. Model judgments must be labelled accordingly.

Definite objective failures are server measurements. Do not implement universal
keyword matching for semantic relevance/omission, sentence-count rubrics absent
from actual task requirements, or new CEFR score formulas.

### Evidence-bound observations and recommendations

| Evidence type | Permitted server-rendered observation | What it cannot establish |
|---|---|---|
| Exact answer quote | "You wrote: [exact quote]" | Whether the described real-world experience occurred, or a free explanation is true |
| Validated local operation | Exact original/reconstruction and operation-specific issue/explanation template | Every other English edit or a broader claim about Student ability |
| Exact task requirement | The requirement's literal wording and ID | Whether a paraphrase satisfies it |
| Server measurement | Recomputed word count/minimum outcome | Quality, relevance or automatic CEFR score |
| Closed developmental focus | Existing server-owned level guidance and labelled hypothetical template | That the selected weakness is semantically correct |
| Model relevance/coverage assessment | Explicitly attributed evaluator judgment, with uncertainty | Independently verified semantic truth |

New visible summaries, strengths and improvements should be assembled from
these validated observations or bounded recommendations. Arbitrary provider
claims must not be passed through as verified facts. Local issue/explanation
templates should be derived from validated operation type; do not append free
factual narrative to an otherwise legitimate correction. Existing hypothetical
templates remain suggestions, never fictional original/correction pairs.

### Consistency, uncertainty and scoring decisions

Recommended behavior for review:

1. Invalid evidence/IDs/mode/schema: repair within the same maximum two attempts;
   exhausted validation means no completed persistence.
2. A missing semantic requirement conflicts with content NO_ISSUE. Reject that
   inconsistent response rather than inventing a correction or converting every
   criterion into a weakness. Preserve the valid local/developmental modes.
3. A model UNCERTAIN judgment must not be converted into proven OFF_TOPIC or a
   numeric penalty. Recommended initial policy: attempt clarification within the
   existing budget, then return an explicit unconfirmed-assessment outcome with
   no completed result. This outcome/error presentation needs product approval.
4. A confident OFF_TOPIC/PARTIALLY_ON_TOPIC assessment is not a provider failure.
   Decide whether a consistent assessment can complete with model-assigned
   criterion scores and coverage guidance. Do not invent an automatic zero,
   score cap, weighting or mandatory deduction.
5. A valid ON_TOPIC/all-FULFILLED model response remains an AI assessment, not
   deterministic semantic proof. Label it accurately and human-review real output.

## Compatibility decision required before implementation

Recommended public contract is a new additive Writing review version (v3), with
explicit task/assessment/evidence structures and server-rendered compatible
summary fields. Keep the current v1/v2 readers/renderers and historical JSON
unchanged. New criteria retain the three feedback modes, but task assessment is
separate; UNCERTAIN must not be smuggled into an existing mode. New Result/History
presentation must distinguish observations, AI judgments and recommendations.

This is a public schema change and requires approval under section 10. There is
no claim that a public schema change is the only technically possible design:
closed templates could fit existing string fields, but would hide assessment
structure and require a separate approved product compromise about uncertainty
and feedback presentation. Neither option should be selected silently.

Decisions requested:

1. Approve an additive Writing task envelope and Writing review v3, including
   the private instruction-envelope storage option, or choose another approved
   representation. No migration or retrospective rewrite is proposed.
2. Approve the uncertainty behavior and whether consistent negative relevance
   assessments may complete without an automatic score rule.
3. Approve replacing unconstrained new-path factual feedback prose with typed,
   server-rendered observations and attributed semantic judgments. Old reviews
   stay readable and must not be retroactively called independently verified.

Until these decisions are resolved, A/B/C remain OPEN. D/E/F remain preserved.
No speculative production implementation has been made.

## Verification and coverage

Focused new tests: 124 executions / 124 unique IDs, zero failures/errors/skips.
Complete current-working-tree regression: 2,564 backend executions / 2,551
unique IDs, 96 modules, zero failures/errors/skips. The pre-existing 13 duplicate
executions are retained in unfiltered discovery. Frontend: 591 passed in 44
files, zero failures/skips. TypeScript and production build passed. Python
in-memory compilation passed for 222 files. `git diff --check` passed with
pre-existing line-ending warnings. Build output was outside the checkout;
test-generated diagnostic/report writes were redirected to temporary storage.
External HTTP was blocked for backend tests and external frontend fetch/HTTP
was blocked; all application service IO used existing mocks.

The existing 240 main combinations,
420 Writing v2 cases and six original reproduction controls remain included.
The earlier 315 NOT_TESTED edge combinations are still coverage gaps.
No offline observation or mocked label proves real provider/pedagogical quality.

## Bounded real campaign: plan only, after implementation review

Use dedicated authorized accounts for all six levels; do not change real account
levels. Select two suitable, distinct materials per level, rotating categories
across the campaign. Human reviewers inspect task/source alignment, answerability,
relevance, requirements, faithful feedback, uncertainty and level suitability.

Proposed ceiling: 12 cells, two completions each (24 evaluations), plus at most
one abandoned generation per level (six): maximum 30 generation requests and
24 evaluation requests. Current upper bounds are three generation calls and
two evaluation calls, SDK retries zero: maximum 90 + 48 = 138 provider calls.
These are ceilings, not targets; no TTS/STT is needed for this Writing campaign.

Use an external durable ledger with campaign/cell/action IDs, account aliases,
material aliases, request counts, internal attempt counts, timings, safe failure
categories and completed-session references. No secrets, raw responses or private
answers in the ledger. Stop the campaign at the first failure; diagnose offline
before a separately approved restart. Verify Result/History and repeat within
the same backend process. Human pedagogical review is separate from transport
and schema success. No real campaign was executed in this task.
