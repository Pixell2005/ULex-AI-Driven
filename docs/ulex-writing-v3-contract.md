# ULex Writing v3 implementation and offline verification

## Scope and authority

This implements the approved task/review contract for newly generated Writing
practice. No migration, provider-model change, extra verifier, deployment or live
provider request was made. Reading/Listening/Speaking retain their existing
production implementations. D/E/F's source and word-policy modules are unchanged.

The 124 pre-change contract-audit tests reproduced A/B/C against actual production
functions before edits. They remain legacy observations, not evidence of semantic
acceptance. New v3 tests exercise the new production functions and HTTP routes.

## Task envelope

`writing_task.py` creates a version-1 Writing-only envelope. The authenticated
route supplies owner, authorized material ID and action ID; the profile supplies
CEFR. The model cannot supply identity or level. Candidate generation supplies
only objective, one to four explicit requirements, and an exact source excerpt.
The server constructs the actual displayed/stored question from the objective
and numbered requirements. Every requirement therefore appears in the task.
The current task type is OPEN_RESPONSE; no new task-specific word bands exist.

The envelope records the authoritative word policy, exact source quotation and
span, and SHA-256 of the bounded source window. Membership is checked against
actual source bytes/text before persistence; recognized metadata-only evidence
is rejected. Quote membership is structural provenance, not proof that a model
task is pedagogically appropriate or semantically entailed by that excerpt.

The existing `p_instruction` text argument carries a bounded
`_ulex_writing_task_v1:` JSON envelope. Migration 008's existing RPC already stores
that text atomically in `practice_generation_actions.safe_response`. No extra
question keys or Reading-only `review_metadata` storage are repurposed.

`ExerciseResponse` decodes Writing envelopes on both creation and action replay.
It returns ordinary instruction text plus a public `writing_task` snapshot.
Private source quotation, source spans and owner ID are not included in that
snapshot. Unknown versions, duplicate JSON keys, malformed envelopes and
question/level/material mismatches fail closed rather than rendering raw JSON.

For evaluation, a service-role query binds action, owner, session, material,
skill, level and displayed question. Read failures never fall back to legacy.
Missing pre-envelope actions or valid historical plain instructions select the
explicit legacy path. Existing pending practice is not rewritten or assigned
invented historical provenance. These legacy evaluations retain v1/v2 behavior;
the old semantic limitations are not claimed fixed for that compatibility path.

## Provider and saved review contracts

The v3 evaluator accepts only these top-level response fields:

- `version=3`, `task_id`, overall `score`, four-key `score_breakdown`;
- `relevance={status,evidence}`;
- `coverage=[{id,status,evidence}]`, one per displayed requirement in order;
- `criteria`, exactly content/grammar/vocabulary/organization, each containing
  score, mode, confidence, observation, operation, development kind and example
  kind. No arbitrary factual prose fields are accepted.

Relevance: ON_TOPIC, PARTIALLY_ON_TOPIC, OFF_TOPIC, UNCERTAIN.
Coverage: FULFILLED, PARTIALLY_FULFILLED, NOT_FULFILLED, UNCERTAIN.
Criterion confidence: SUFFICIENT, MINOR_UNCERTAINTY, MATERIAL_UNCERTAINTY.

Quotes must be exact short substrings of the authoritative submitted answer.
Fulfilled/partial coverage and determinate relevance require answer evidence.
An absence need not have a quote of missing information. Evidence IDs, authentic
quotes and labels are not treated as independent proof of semantic correctness.

The saved version-3 review contains the public task snapshot, exact submitted
answer, measured word count, structured assessment, canonical criterion rows and
no full-answer rewrite. Saved validation reconstructs the canonical review and
requires exact equality. V1/v2 dispatch and stored data remain unchanged.
The additional answer snapshot is returned only through the existing owned
review/evaluation boundaries; no private Teacher excerpt is added to the review.
It uses the existing reserved review key inside `practice_sessions.answers`;
the JSON version dispatch changes, not the database schema.

## Academic outcomes and consistency

OFF_TOPIC/PARTIALLY_ON_TOPIC may complete successfully. No total/content zero,
fixed penalty, score cap or new weighting is imposed. Other criteria assess the
actual response. All existing score types and row/breakdown consistency remain.

Missing/partial coverage or negative relevance requires Content developmental
TASK_COVERAGE feedback. Such an assessment cannot coexist with Content NO_ISSUE.
OFF_TOPIC plus every semantic requirement FULFILLED is rejected as inconsistent.
Other criteria are not forced into weaknesses because Content needs work.

Material uncertainty in relevance, an explicit required element, or a criterion
that prevents safe scoring enters the existing repair process. Two unsuccessful
attempts yield a controlled HTTP 422 with the fixed, allow-listed message:
"Writing assessment could not be completed reliably. Please retry."
There is no completed write, no fabricated score, and no conversion to OFF_TOPIC.
Minor criterion uncertainty can complete without an unnecessary second call.

The real HTTP sanitizer initially hid that message; an offline route test
reproduced the mismatch before a one-message Writing-only allow-list addition.
The real UI catch branch was also tested, not just a fabricated error string.
Student text remains on the page; retry is available and Result is not opened.

## Feedback safety and display

V3 rejects arbitrary feedback/strengths/improvements/issue/explanation strings
from provider output. Canonical root summaries are generated from assessment
enums and server word counts. Quoted observations say what the Student wrote,
not that the described real-world event actually happened.

LOCAL_CORRECTION reuses the existing strict supported operation validator.
The server reconstructs the edit and supplies an operation-specific explanation;
an otherwise valid operation cannot carry an appended invented factual claim.
DEVELOPMENTAL_FEEDBACK reuses the five closed focuses and all 30 level guides.
Optional hypothetical examples remain explicitly labelled as not the Student's
statement. NO_ISSUE is presented as a model finding, not independent certainty.

Normal Result, History retrieval, completion replay and the fallback path use
the same safe v3 fields. Server saved retrieval regenerates root feedback from
validated v3 data instead of trusting stale free-text summary fields. Corrupted
v3 details suppress unchecked factual fallback text. The frontend checks the
structured contract and backend-owned presentation templates before display.
V3 has its own view using the existing cards/details/style; v1/v2 views are intact.

## Budgets and preservation

Generation: at most three model calls, SDK retries zero, same model and timeout.
Evaluation: at most two model calls, SDK retries zero, same model, timeout and
2,500 output-token setting. No independent semantic call is introduced.
Generation retains recent-task history preference and within-level difficulty.

Historical test manifests are not rewritten. A separate exact-delta v3 manifest
records pre-change bytes and reviewed current hashes. Source adapters are used
only for historical source comparisons; functional tests import current modules.
Legacy fixture updates explicitly mock the absent envelope or supply a valid
new task at the generation boundary. No unsafe outcome is declared safe by
changing an assertion. All original 240 combinations and 420 Writing v2 cases
remain included; they are not relabelled as v3 coverage.

Modified existing production files:

- backend/app/core/safe_errors.py
- backend/app/routes/ai.py
- backend/app/routes/evaluate.py
- backend/app/services/learning_review.py
- backend/app/services/openai_service.py
- frontend/src/components/LearningReview.tsx
- frontend/src/lib/backend.ts
- frontend/src/lib/errors.ts
- frontend/src/lib/resultExperience.ts
- frontend/src/lib/review.ts
- frontend/src/pages/student/Exercise.tsx

New production files:

- backend/app/services/writing_task.py
- backend/app/services/writing_v3.py
- backend/app/services/writing_v3_presentation.json
- frontend/src/components/WritingReviewV3.tsx
- frontend/src/lib/writing-v3.ts

## Limits and interpretation of A/B/C

- A: the new task/relevance contract and consistency rules are implemented.
  A model can still confidently misjudge an unrelated answer. Offline mocks do
  not establish semantic accuracy, and there is no lexical-overlap validator.
- B: new v3 observations/presentation prohibit unbounded invented Student-fact
  prose. Semantic judgments can still be wrong and are visibly attributed to AI.
  Historical v1/v2 reviews and pre-envelope evaluations retain legacy limits.
- C: declared missing coverage cannot hide behind Content NO_ISSUE. Objective
  minimum checks are server-enforced. A model can still falsely report FULFILLED
  with an authentic but semantically insufficient quote; that is not proven
  correct by the schema. Required elements are not inferred from missing keywords.

No claim of universal factual/semantic/pedagogical correctness is made. Source
appropriateness, requirement quality and confidence calibration need human review
of real output. The separate real Speaking SELF_CONTAINED/UNANSWERABLE failure
is not part of this change. The earlier 315 NOT_TESTED edge combinations remain
coverage gaps. Storage compatibility is verified offline against the inspected
RPC and mocked actual routes, not by live database mutation.

## Controlled real review: plan only

After reviewing this implementation, use fresh v3 tasks in dedicated authorized
accounts and suitable materials. Start with relevant/paraphrased, partial and
off-topic controls plus a grammar error in otherwise off-topic writing. Inspect
actual coverage evidence, Content consistency, other criterion scoring, retry
behavior and Result/History. Do not resume an old pending v2 task and call it v3.

Use the previously proposed durable external ledger and stop on first failure.
A larger six-level/two-material campaign remains capped at 30 generations and
24 evaluations, maximum 90 generation + 48 evaluator calls under current budgets.
These are ceilings, not targets. No real campaign has run or restarted here.

## Final execution evidence

- Complete backend: 2,582 executions / 2,569 unique test IDs, 97 modules,
  zero failures/errors/skips. The 13 pre-existing duplicate executions remain
  in unfiltered discovery.
- Complete frontend: 615 passed across 46 files, zero failures/skips.
- New v3 backend module: 18 unique tests, including six-level/three-material
  subcase controls and actual HTTP generation/evaluation/History/replay tests.
- New frontend modules: 24 tests, including 18 level/relevance fixtures, negative
  schema/prose controls, Unicode quote boundaries and the real text-retention UI.
- TypeScript: PASS. Production build: PASS (existing large-chunk warning).
- Python in-memory compilation: 227 files; no bytecode written. Diff check PASS.
- Existing 240 main combinations and 420 v2 cases retained, not counted as v3
  cases. The earlier 315 NOT_TESTED edge combinations remain unexecuted.

The new `ulex-writing-v3-regression.json` and `ulex-writing-v3-frontend.json`
contain final unfiltered evidence. Focused runs use a separate backend report.
All existing reports and 1,308 diagnostic files are preserved. No old file was
deleted. Branch and HEAD remain the approved values. Index remains 247 paths
with SHA-256 `8a3820051c12b46ec10535ecf24f593222f7403ccca10472d992d2cadc545c48`.
All new changes remain unstaged; no commit/push, live request or deployment.

The implementation is complete within its new-v3 scope. A/C semantic accuracy
is not declared solved: their structured enforcement is implemented, but a
confidently wrong model judgment remains possible. B's unconstrained Student-fact
prose is excluded from the new v3 provider/presentation path. Legacy v1/v2 limits
remain explicit. A bounded real review of fresh v3 tasks is justified after
implementation review; it has not been executed here.
