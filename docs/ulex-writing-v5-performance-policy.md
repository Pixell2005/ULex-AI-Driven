# Writing Review v5 — approved performance policy revision 2

This policy implements the operator-approved removal of the NO_ISSUE score floor. It does not certify Teacher validation of the rubric or real provider reliability.

## Academic meaning

`finding` and rubric achievement answer different questions. NO_ISSUE means no supported local error requiring correction was identified. It does not certify high proficiency or complete achievement of the criterion on this task. A correct but limited response can receive the AI's supported score without a fictional grammar correction.

Each current criterion has a structured `performance_basis`:

- `code`: criterion-specific code for demonstrated achievement, limited demonstrated performance, or an observed issue.
- `task_anchor`: OBJECTIVE or an exact displayed requirement ID.
- `observation`: the AI's criterion-specific observation about the full answer, illustrated by the criterion's exact evidence.
- `task_relation`: the AI's explanation of why that observed performance matters for the actual task and CEFR descriptor.
- `task_expectation` and `level_descriptor`: server-resolved text, not provider-authored facts.

The policy JSON maps codes to three kinds using the already approved rubric band meanings. Demonstrated achievement corresponds to STRONG/SECURE; limited demonstration corresponds to DEVELOPING/LIMITED/MINIMAL; observed issues can occur in any band. No new numerical boundary, deduction or score cap is introduced. The model chooses its score and basis; Python rejects an inconsistent pair rather than changing either.

NO_ISSUE plus LIMITED_DEMONSTRATION has no correction, no local-error focus and no correction-unavailable excuse. It requires development guidance explicitly presented as a development target, not a correction. NO_ISSUE plus demonstrated achievement retains null guidance. ISSUE_IDENTIFIED requires an observed-issue code, its supported criterion focus and actionable guidance; existing Grammar correction/unavailable rules remain.

The twelve previously blocked low-band NO_ISSUE combinations are individually representable with a valid limited-performance basis. They are not blanket-approved: wrong criterion codes, unsupported task anchors, copied or known generic reasons, missing/contradictory fields, invented exact evidence, uncertainty and Content/coverage contradictions still fail.

Insufficient evidence for a reliable score remains material uncertainty. It is not a reason to invent a low score. Correct simple language must not be criticized merely for lacking unnecessary complexity: the claimed limitation must matter to the displayed task and its actual level requirements. Assessment describes the submitted artifact, not the Student's overall CEFR certification.

## Contract, persistence and presentation

The provider transport is version 2. It returns performance basis fields instead of a redundant explanation. Python resolves the task/level references and joins the two AI-authored reason parts into the durable explanation without inventing prose or changing a score.

Current durable Review v5 carries `policy_revision: 2`. Newly evaluated assessments require the basis on all four criteria. Untagged historical v5 reviews retain their original reader/rules; no basis or new conclusion is fabricated for them. Historical Review v1–v4 implementations and stored data remain unchanged. Dropping a revision marker from a current review does not make it valid under the legacy shape.

The frontend validates the same policy JSON, exact task reference, level descriptor, evidence, basis/explanation consistency and score aggregation. Actual Result and History tests load the trusted endpoint and display the basis, task expectation and CEFR descriptor. They distinguish developmental guidance from correction suggestions. Unvalidated review data cannot become raw fallback feedback.

Scores remain four model-authored integers from 0 to 100. Python calculates the equal-weight half-up total `(sum(scores) + 2) // 4`; it does not select or adjust criterion scores. Provider budget remains two calls, SDK retries zero. No Writing Generation, grounding, other-skill, schema, timeout or model change is involved.

## Twenty-word minimum

Minimum submission remains 20 words at every supported level, with the same word-count implementation and CEFR advisory ranges. It is an input threshold, not proof that the task is fully answered. Nineteen words are rejected before a provider request. Twenty and twenty-one words remain assessable, without automatic word-count deductions or caps.

The AI may identify genuinely undeveloped ideas or missing requirements in a short response. It must describe the substantive gap rather than deduct a fixed number of points for length. A concise response sufficient for the actual task must not be penalized merely for being below the advisory target. No stored practice or historical instructions are rewritten.

## Offline controls and limitations

Tests exercise all twelve states individually, all A1–C2 levels and existing band endpoints, simple and complex tasks, valid and wrong responses, 19/20/21-word boundaries, bad/missing codes and links, generic/copied/repeated reasons, Content/coverage contradictions, uncertainty, provenance, unchanged scores, mocked persistence and trusted Result/History compatibility. Historical preservation uses a new exact delta; earlier manifests remain unchanged and are never executed.

Known boilerplate and copied/repeated text are mechanically rejected. Structured bindings prove which task/descriptor/evidence is referenced; they do not prove that a sophisticated natural-language explanation is true or relevant. A plausible but semantically wrong observation or correction can still pass structural checks. Mocked judgments and exact quotations are not independent academic evidence. Teacher review must evaluate score appropriateness, full-answer support, distinction between limited performance and an actual error, and usefulness of development guidance across levels/tasks.

Real testing requires a separate guarded preflight and explicit authorization. The current runtime/source pins and safe extraction of AI_FIRST_VALIDATE / AI_PERFORMANCE_BASIS_INVALID should be verified then. No provider request, campaign, database access/mutation, commit, push or staging was performed in this offline implementation.
