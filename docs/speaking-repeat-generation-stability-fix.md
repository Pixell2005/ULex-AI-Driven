# Speaking repeat-generation contract repair

## Baseline and real evidence

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73b`. All existing uncommitted stabilization work is retained. The task baseline is the working tree, not HEAD; see `speaking-repeat-baseline.json` and the two `speaking-repeat-before-*.txt` source snapshots.

Operator evidence: start-new returned HTTP 200. Both generation attempts returned provider output and passed envelope, JSON, local evidence preparation and `TASK_VALID`. Both then failed semantic verification with `UNANSWERABLE`, including `evidence_supports_task`, `speaking_suitable`, `answerable_from_material` and `visible_context_sufficient`. Both selected evidence index 1 and used `PERSONAL_REFLECTION / SELF_CONTAINED`. The final generation response was HTTP 422 without exercise persistence.

The reported source was a 127-character Speaking-practice block selected from usable outer material, with 15 eligible blocks and two catalog entries. Those are operator-provided structural facts; no actual source, task, provider body or private capture was read or reconstructed here.

A previous real generation in the same general source class rejected its first candidate but accepted the second and persisted successfully. Together, these observations locate the failure at task/source/semantic compatibility. They do not establish a lifecycle, network or persistence defect. They also do not prove that a particular private task was actually answerable: the exact failed candidate remains unavailable to this audit.

## Contract audit and chosen interpretation

| Module | Existing responsibility and finding |
| --- | --- |
| `speaking_source.py` | Selects exact bounded Teacher-material regions, excluding artifacts/rule-recall sources; builds exact bounded evidence IDs. Source ranking considers bounded history and source-kind preference. No changes needed. |
| `speaking_viability.py` | Allows personal description/reflection/opinion on locally usable sources. Rich context, defined by at least two factual statements or dialogue turns, permits additional contextual modes. Context-grounded forms require rich context. This already supports Option A for short communicative instructions. No changes needed. |
| `speaking_task.py` | Enforces schema, exact catalog references, task/context enums, conditional exact public context and visible-anchor rules. Obvious hidden source dependencies can promote a self-contained form to a context-grounded form; semantic verification must still judge the actual Student view. `TASK_VALID` certifies these local structural checks, not semantic answerability. No changes needed. |
| `speaking_generation.py` | Generates at most two candidates and verifies each prepared candidate. Previously, semantic rejection switched sources only if a richer alternative existed, then restricted the retry to personal modes. If none existed, it resent the same source/catalog with the same three personal modes. Nothing excluded the previously failed evidence/mode. |
| `speaking_semantics.py` | Strictly validates fixed verdict keys/booleans/reasons and requires every task check to pass. Existing task policy explicitly allowed self-contained personal experience, interpreting material answerability as thematic/communicative grounding, but earlier generic wording also required an answer “using material.” This mixed instruction was inconsistent with the existing mode-specific design. |

**The existing design is Option A.** `SELF_CONTAINED` means the public prompt/instruction must be sufficient without unseen material facts; no context card is required for genuinely personal tasks. The material still determines the topic or communicative target. The learner supplies personal details, reasons, choices or experience rather than reproducing hidden Teacher facts.

`PERSONAL_REFLECTION` asks the learner to reflect on or improve a source-grounded personal activity, with an appropriate reason/example. Relabeling a description as reflection is not enough; actual activity/mode fit remains a semantic check. An unrelated personal question remains ungrounded even if easy to answer.

This explains why local `TASK_VALID` can coexist with semantic failure: local checks cannot establish that an implied dependency, communicative objective, CEFR demand or full public task is genuinely supported. The semantic verifier remains mandatory. Existing personal-task tests and thin-source compatibility tests confirm that hidden source-fact reproduction was never a universal requirement for these modes.

## Confirmed implementation gaps and scoped repair

The confirmed code-level gaps were conflicting task-verifier language and a retry planner that could mechanically resend the same failed relationship. The exact private reason for either real rejection is not claimed to be known.

Only two production files changed:

1. `backend/app/services/speaking_semantics.py`.
2. `backend/app/services/speaking_generation.py`.

### Task-only semantic policy

The generic task-policy sentence now requires grounding in the material topic or communicative target and directs the verifier to the mode-specific answerability rules. Additional task-only instructions explicitly define:

- For self-contained personal description/reflection/opinion, material must establish the specific topic/function; it need not contain the learner's personal answer.
- A meaningful short Speaking-practice instruction can establish that objective without a factual story.
- Public prompt/instruction must be independently sufficient. Absence of a context card alone is not failure when no source facts are requested.
- Unrelated topic drift, hidden references, unseen examples and unsupported “according to the material” requirements still fail.
- Reflection must match the actual communicative activity, not merely its enum label.

No verdict boolean is forced true. All ten task checks, fixed reasons, strict schema, verdict consistency, Student-view restrictions, complete source-specific requirements, comparison coverage, English/CEFR/productivity checks and conservative rejection remain intact.

Added a task-only `verify_task` entry point and optional internal rejection collector. Only a strictly parsed negative task verdict can populate its fixed reason and failed-check names. Feedback continues through the original `verify` entry point. Its request, policy, response schema, budgets and outcomes are unchanged.

### Deterministic bounded retry

The new plan activates when attempt one is semantically rejected as `UNANSWERABLE` and at least one of `evidence_supports_task`, `answerable_from_material` or `visible_context_sufficient` failed. Other semantic/local failure recovery remains as before.

The planner chooses in this order:

1. A different locally compatible source region. Prefer rich-context alternatives so factual tasks become possible; break ties using the existing deterministic source ranking. Another thin communicative region is also eligible when no rich alternative exists.
2. If no different region exists, another known primary evidence ID in the same exact source/catalog, excluding the failed primary.
3. If only one evidence anchor exists, another mode from that source's existing compatible modes, in deterministic order.
4. If only one compatible pair exists, retain it rather than fabricate invalid variation. A bounded repaired candidate is still subject to semantic verification.

The next packet includes fixed `retry_constraints`. A required alternate mode narrows `allowed_modes`; required alternate primary anchors are checked locally. A provider that ignores either constraint is rejected before another verifier call. There is no third attempt to rescue noncompliance.

Richer-source retries retain their full compatible mode set instead of being forced back into personal-only tasks. Any context-dependent task must still build exact sufficient visible context under the unchanged task/context rules. No source text or task is rewritten by the planner, and evidence catalogs retain their original exact IDs/offsets.

Validity and semantic acceptance remain above history variety. An already verifier-accepted fallback remains available when later novelty attempts fail; history does not discard the only accepted task. No hard rule was added requiring novelty when only one valid relationship exists.

## Bounds, diagnostics and frozen workflows

The loop still has exactly two possible generation attempts and at most two task-verifier calls. SDK retries remain zero. Client timeout remains 45 seconds; generation token budget remains 2,000 at temperature 0.7, verifier budget 600 at temperature 0. No timeout/token workaround or third provider call was added beyond the existing generation/verifier pairs.

Existing safe generation diagnostics remain unchanged: attempt counts, source kind/count, catalog size, selected evidence index/length, task mode/form, semantic fixed reason/failed checks, accepted/fallback/exhausted status and safe route outcome. Existing fixed retry hints are retained. The retry strategy is fixed server control data in the provider packet, not a new diagnostic dump. No source/question/prompt/provider body, identifiers, credentials or headers are logged by this change. No new diagnostic sink or production core file was added.

Start-new, retirement, abandon, leave confirmation and no-Resume semantics are untouched. Recording, media validation, STT, server transcript authority, feedback quote/text fixes, scores, feedback verifier, Result/History/Progress, Writing generation/evaluation/morphology/diagnostics, Reading, Listening/TTS/concurrency/diagnostics, frontend, Auth, PDF, Supabase and migrations are untouched.

Hash comparison covers 177 production files; only the intended two differ, and the other 175 are byte-identical. Because `speaking_semantics.py` is shared, tests additionally compare the complete feedback-verifier request before/after and confirm its result is identical. Existing feedback-verifier preservation tests also cover negative outcomes. All semantic module functions other than `_verify` remain AST-identical, excluding the newly added task-only wrapper; feedback-specific policy execution is unchanged.

Evidence: `speaking-repeat-preservation.json`, `speaking-repeat-production.patch`, approved hashes and source snapshots. No earlier approved manifest was overwritten.

## Offline tests

The new synthetic fixture represents usable outer material, a thin Speaking-practice region with two evidence entries, multiple eligible regions, and a first personal self-contained candidate rejected on the reported four checks. The second candidate changes relationship deterministically and can succeed against another compatible source/context.

New tests cover:

- Thin source with a verifier-accepted self-contained personal reflection and no context card.
- Task-policy interpretation and retained conditional grounding requirements.
- Targeted rejection followed by richer source selection, with contextual modes still available.
- Alternate thin source when no richer one exists.
- Same-region alternate evidence and rejection of a provider that repeats the banned primary.
- Single-anchor alternate compatible mode and retention of the only compatible pair.
- Hidden material dependency, unrelated personal topic and insufficient visible context remaining rejected.
- Two genuine negative verdicts returning safe HTTP 422 without exercise persistence.
- No extra generation/verifier calls.
- Accepted fallback retained despite heavy history.
- Feedback-verifier request/result preservation and exact production scope.

These are mocked semantic verdicts plus policy/strict-gate assertions, not proof that a live model will make every judgment correctly. All external provider and database operations are mocked; the runner also blocks actual synchronous/asynchronous httpx transport.

Some previous negative fixtures deliberately sent the identical evidence after `UNANSWERABLE`. They now use another compatible anchor/mode while retaining two negative semantic verdicts, the same safe 422 and two-pair limit. Their grounding/visibility rejection assertions were not relaxed. The stable generation-level verifier mock seam is retained for existing multi-skill tests.

Initial regression runs exposed that removed mock seam and obsolete repeated-anchor fixtures, plus an unused second-attempt retry-message construction error. These were resolved before final validation. Initial logs are preserved; final results below are authoritative.

| Check | Final result |
| --- | --- |
| New repeated-generation tests | 13 passed |
| Full Speaking focused | 526 passed |
| Viability/source/task/semantic/generation/lifecycle | Included in full Speaking focused suite |
| Writing focused | 91 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,279 passed |
| Python compile | Passed |
| git diff --check | Passed; existing line-ending warnings only |
| Production preservation | Passed: two generation-contract files only |
| Frontend / TypeScript / production build | Not rerun: frozen and not requested |
| Real providers / live mutations | Not performed |

Focused totals overlap the full suite and must not be summed. Test evidence uses `speaking-repeat-new-final-run.txt`, `speaking-repeat-speaking-final-run.txt`, `speaking-repeat-writing-run.txt`, `speaking-repeat-reading-run.txt`, `speaking-repeat-listening-run.txt`, `speaking-repeat-backend-final-run.txt`, compile/diff logs and the offline runner.

Test/support changes: added `test_speaking_repeat.py` and `speaking_repeat_test_support.py`; updated the negative retry fixtures in `test_practice_leave.py`, `test_speaking_anchor_compaction.py`, `test_speaking_material_variety.py`, `test_speaking_task_recovery.py` and `test_speaking_visible_context.py`; updated the historical adapter chain in `writing_branch_test_support.py` and the scope-only comparison in `test_writing_branch_diagnostics.py`. The latter changes do not alter Writing behavior assertions. Historical normalization accepts only exact approved current/baseline hashes.

## Remaining limits

No real generation was performed, so live acceptance remains unverified. Source viability is a bounded local capability screen, not a semantic proof. The policy clarification does not turn previously false verdicts into true booleans. Genuinely unsupported or ambiguous tasks still fail closed, and a provider that ignores the retry plan can exhaust the existing budget. Two attempts cannot guarantee success for arbitrary material or model output.

Without inspecting the private failed task, this audit cannot establish whether the prior rejection was a false interpretation, an actually unsupported activity, or both. It repairs the demonstrated architectural weaknesses and tests the reported failure shape without inventing private details.

Other existing local/context limits remain, including exact anchors, complete sufficient visible ranges and the 1,200-character public-context bound. History remains a preference. No data migration, content rewrite or runtime configuration change is required. Listening TTS remains a separate unresolved issue outside this task.

## One controlled manual fresh-generation test

All final offline suites passed with no failures or skips. Exactly **ONE** controlled real **fresh Speaking generation** is authorized for the operator. None was performed here. The acceptance target is **start-new HTTP 200 → generation HTTP 200 → valid Speaking task visibly rendered**. Recording, transcription and evaluation are not part of this acceptance.

1. Load the updated backend and keep the existing safe generation diagnostic option in development/test if trace evidence is needed. Sign in as the existing authorized test Student and select the intended Teacher material and Speaking. Do not create accounts, material or mutation fixtures.
2. Use the existing **Start New Practice** flow once. Confirm its normal start-new request returns HTTP 200. If it fails, stop; do not diagnose it as generation failure or force lifecycle/database state.
3. Trigger generation once using the existing UI. If Start New already triggers generation automatically, do not click Generate again. Confirm exactly one POST `/api/ai/exercise`; that request may contain up to the existing two generation/verifier pairs.
4. On success, confirm HTTP 200 and a visible, English, CEFR-appropriate productive Speaking task. A self-contained personal task must be understandable without unseen facts and legitimately related to the selected material. A context-dependent task must display sufficient authorized source context. Do not record audio, transcribe or submit evaluation.
5. On failure, retain only safe stage, fixed rejection reason/check names, attempt counts, source kind/count, evidence index/length, task mode/form, persistence flag and HTTP outcome. Do not share task/source text, prompt, provider body, answer/transcript, identifiers, credentials or headers.
6. Stop after this one controlled fresh-generation action regardless of outcome. Do not press Retry, start another practice, alter live data, run provider probes, deploy, commit or push as part of this procedure.

SPEAKING REPEAT GENERATION STABILITY FIX COMPLETE — ONE REAL GENERATION AUTHORIZED
