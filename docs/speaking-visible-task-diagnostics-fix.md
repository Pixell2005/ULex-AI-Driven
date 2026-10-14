# Speaking visible-context task diagnostics and provider contract alignment

## 1. Baseline

Branch `backup/reading-phase16f-stable`, checkpoint `501cc803850ec9f28e61b7d41e6bbd84332b12c3` (`501cc80`: add material-first Speaking context). Tracked tree was clean before this task; historical untracked artifacts were retained. No commit, push or deployment.

## 2. Real 422 facts and limits

Request `19c449a6-f201-4b1e-a76a-6e9aee9bf5b6` returned observed HTTP 422 `generation_invalid`. Both successful generation responses passed envelope/JSON and older evidence preparation, then failed locally before semantic verification. Two generation calls, zero verifier calls, two local rejections, no persistence. The prior forensic report shows several gates can produce that trace. **The exact historical gate remains unknown; this task does not claim to have fixed either real candidate.** No private historical candidate body was read.

## 3. Evidence flag versus task flag

`local_prepare_reached` and `local_prepare_valid` retain their original meaning. The latter is set by evidence/source preparation, before material-first context checks. New `task_prepare_reached` is set only after that preparation returns; `task_prepare_valid` is set only after all task/context and snapshot checks pass. `snapshot_v2_reached` and `snapshot_v2_valid` make the final local boundary explicit.

## 4. Stages

Successful flow: generation → envelope → JSON → existing local/evidence preparation → `SPEAKING_EVIDENCE_VALID` → `SPEAKING_TASK_PREPARATION` → `SPEAKING_TASK_VALID` → existing semantic verifier. Fixed task substages are CONTRACT_ENUMS, MODE_CONTEXT, SELF_DEPENDENCY, CONTEXT_IDS, CONTEXT_BUILD, SNAPSHOT_V2, TASK_VALID.

Enum checks remain before evidence preparation, as at the checkpoint. Their safe substage is CONTRACT_ENUMS; invalid enums therefore leave both evidence-valid and task-reached false. This preserves ordering rather than relocating existing gates. An accepted candidate's final task substage is TASK_VALID. Failed candidates retain the last reached substage.

## 5–6. Categories and exact gates

| Fixed category | Existing condition now identified |
|---|---|
| TASK_MODE_INVALID | Wrong type or unknown task mode |
| CONTEXT_REQUIREMENT_INVALID | Wrong type or unknown context form |
| MODE_CONTEXT_MISMATCH | Required-context mode supplied as SELF_CONTAINED |
| CONTEXT_ID_SET_INVALID | Self IDs not []; grounded wrong type/count/member type, duplicate or unknown ID |
| CONTEXT_PRIMARY_EVIDENCE_MISSING | Valid grounded set omits primary evidence |
| CONTEXT_IDS_NON_ADJACENT | Grounded IDs reversed/not in order or not consecutive |
| CONTEXT_TOO_LONG | Final exact span, including expansion, exceeds 1200 |
| CONTEXT_SOURCE_ARTIFACT | Final span contains an existing artifact/teacher-only/model-answer match |
| CONTEXT_CONSTRUCTION_FAILED | Existing final sentence-punctuation guard fails |
| SELF_CONTAINED_DEPENDENCY_INVALID | Existing material-name/reference-phrase heuristic fires |
| SNAPSHOT_V2_INVALID | Existing v2 snapshot validator raises ValueError |
| OTHER_TASK_VALIDATION_FAILURE | Otherwise unannotated task-layer validation failure |

Grounded set details use one additional fixed **reason**, not another acceptance gate: WRONG_TYPE, COUNT_INVALID, MEMBER_TYPE_INVALID, UNKNOWN_ID, DUPLICATE or SELF_NOT_EMPTY. Order and adjacency share a category; booleans distinguish their shapes. The terminal-punctuation guard is tested using an injected exact internal catalog: genuine catalog endpoints normally already satisfy it. This is defensive guard coverage, not proof that a normal provider can create that internal condition.

## 7. Safe metadata

Only allowlisted mode/form, task substage, category/field/reason and context length bucket are copied. Counts clamp to 0–4; booleans report known/unique/primary/order/adjacency, antecedent expansion, artifact detection and snapshot flags. Length buckets are EMPTY, WITHIN_LIMIT, OVER_LIMIT. A >4 count is clamped; COUNT_INVALID retains the range failure meaning. Raw IDs, names, task/instruction/source/context/expected-answer strings, offsets, arbitrary exceptions, tracebacks, credentials and provider/verifier bodies are never copied by the new observation path.

The diagnostic field allowlist adds task_mode, context_requirement and context_evidence_ids as **field labels only**. Validated enum values use separate normalization; ID arrays are never recorded.

## 8. Provider alignment

The generation prompt retains the seven exact fields and existing mode/form enumerations. It now explicitly states:

- CONTEXT_EXPLANATION, CONTEXT_PERSONAL_COMPARISON, ORAL_SUMMARY and DIALOGUE_RESPONSE require CONTEXT_GROUNDED.
- SELF_CONTAINED requires exactly [].
- Grounded sets require 1–4 exact unique IDs including primary, in source/catalog order and consecutive catalog positions.
- Select the smallest sufficient set; final server-built context must be ≤1200 characters including up to two preceding complete sentences for antecedent expansion.
- No fuzzy/paraphrased IDs or provider-authored context/quote; context must exclude the existing artifacts and teacher/model-answer content.
- Self-contained questions must avoid the existing hidden-reference/name triggers.

These instructions describe current local rules. The server continues to author exact context from Teacher material. Material determines what is practiced; the provider may still vary how the Student speaks. Context remains conditional.

## 9. Acceptance preservation

Validation predicates, their priority, exception types/messages, evidence authority, exact context spans, antecedent expansion, 1200 limit, artifact and dependency heuristics, v2 snapshot and local retry behavior are retained. The snapshot wrapper rethrows the original ValueError after observing its fixed category. No known heuristic false positive is fixed in this phase.

A checkpoint comparison crosses all nine modes, both forms and seven valid/invalid ID shapes (126 cases), comparing complete returned snapshots or exception type/message against the original `501cc80` implementation. It passes. Existing English/productivity/CEFR/evidence/media/security regressions also pass. Invalid enum diagnostics differ intentionally; acceptance and error text remain unchanged.

## 10–11. Variety and verifier

Variety inference/ranking, history penalties, valid fallback behavior and their order after semantic acceptance are unchanged. No variety failure category was added. `speaking_semantics.py` is unchanged: all ten task checks, including visible_context_sufficient and mode compatibility, retain their original semantics. Two generation attempts and at most two task-verifier calls remain the maximum. No new calls were introduced.

## 12. Preservation harness repair

The historical visible-context check attempted to fetch speaking_task.py from `a63c538`, before its introduction. The broader transcription check exposed the same problem at `9e4d020`. Both now recognize the explicit three-file current-phase production scope. A baseline-aware introduced-path map pins speaking_task.py to `501cc80`; arbitrary paths retain the old baseline and are not silently ignored.

A new regression proves the historical absence, the explicit later baseline, and default treatment of an unknown path. A separate preservation test compares **every tracked backend/app, frontend/src and supabase path outside the three permitted production files** against `501cc80`, including Git LFS content hashes. Historical assertions for other files and the transcription function AST remain intact. Current-phase scope is therefore independently enforced rather than broadly skipped.

## 13. Production files changed

1. `backend/app/core/generation_diagnostics.py`: fixed category/stage/field/metadata normalization, separate evidence/task flags.
2. `backend/app/services/speaking_task.py`: observe existing gates, context construction and snapshot boundaries without relaxing predicates.
3. `backend/app/services/speaking_generation.py`: provider instructions only.

No changes to speaking_source.py, speaking_semantics.py, frontend production, Reading, Listening, Writing, auth, transcription/evaluation implementation or SQL.

## 14. Tests changed/added

- New `backend/tests/test_speaking_task_diagnostics.py`: 18 tests covering gate categories, accepted paths/stage ordering, two different rejected candidates, HTTP 422/no persistence, privacy/bounds, disabled/throwing diagnostics parity, checkpoint behavioral parity and scope/baseline preservation.
- `backend/tests/speaking_visible_test_support.py`: explicit phase scope and introduced-file baseline.
- `backend/tests/test_speaking_visible_context.py`: historical preservation scope handling.
- `backend/tests/test_speaking_transcription_fix.py`: same explicit phase allowance for its older preservation check.

Docs-only runner files isolate outputs and documented Listening defaults in the test process. They do not alter `.env`, live server settings, production code or test assertions.

## 15. Regression results

| Check | Final result |
|---|---|
| Complete focused Speaking suite | PASS — 275 tests |
| Full backend | PASS — 867 tests under isolated documented Listening delivery defaults |
| Full frontend | PASS — 397 tests, 30 files |
| TypeScript | PASS |
| Python compile | PASS |
| Vite production build | PASS |
| git diff --check | PASS |

The focused suite includes the new tests, visible-context, S1–S5, S3 evidence, verifier hardening, transcription/media and saved-review regressions. Full-suite totals do not double count imported fixture TestCase classes in the new test module.

Initial runs identified two incorrect invented fixtures, subsequently corrected, and the additional historical transcription preservation problem, subsequently repaired. A frontend route test timed out during concurrent execution; the complete suite passed with one worker without changing its timeout or assertions. Backend attempts using developer-local Listening narration settings failed assertions that expect documented defaults (voice and speed); the docs-only runner isolates those defaults for the final run. Production Listening configuration and tests were not changed. Intermediate logs retain those failures. Build has the existing non-blocking chunk-size warning.

## 16. Migration conclusion

No migration, database change, live Supabase operation or frontend production change is necessary. Migrations 001–009 are untouched.

## 17. Privacy and harmlessness evidence

Sentinel tests inject private text into question, instruction, source, expected context and evidence identifiers, inject arbitrary context/offset/exception facts, and force a private-text snapshot exception. None appears in safe diagnostic output. Enum/bucket normalization rejects arbitrary values; counts remain bounded. IDs and raw snapshot content are not serialized.

Accepted/rejected outputs and exact mock request arguments are identical with diagnostics enabled, disabled or normalization/sink failure. Mocked HTTP checks additionally preserve status, response body, provider calls and recovery/persistence RPC counts when the emitter throws. In the mixed two-candidate incident, the trace records MODE_CONTEXT_MISMATCH followed by CONTEXT_IDS_NON_ADJACENT, two generation calls, zero verifier calls and no final persistence, retaining existing HTTP 422 behavior. The sole mocked RPC is action recovery, not practice persistence.

No real generation/verifier/TTS/STT/evaluation provider call, recording, private provider-body inspection or live DB mutation occurred. Installed-SDK regression tests use synthetic keys and mock HTTP transports.

## 18–19. Controlled generation and manual test

Exactly one fresh controlled manual Speaking generation is now authorized by the requested readiness criterion: the final offline checks pass. This authorizes the next manual generation test only; no real generation was executed by this implementation task. It does not claim the historical failure is repaired or authorize STT/evaluation or repeated retries.

Manual procedure once ready:

1. Ensure the local backend loaded the new modules and metadata-only generation diagnostics are enabled in development. No private/deep body capture is needed.
2. Sign in as the same authorized test Student. Select the same authorized Teacher material and B1 Speaking. Start **one fresh generation action**, clicking Generate once. One user action may use the existing bounded two generation attempts and their verifier calls.
3. Do not press Retry, record audio, transcribe or evaluate as part of this controlled generation test.
4. If successful, confirm task/context flags and snapshot flags are valid before semantic entry and normal persistence. Check context is present only when required.
5. If it fails, retain only request ID, HTTP code and safe category/stage/count/boolean/bucket metadata. Each rejected attempt should identify its task gate; do not paste task/source/context/provider text, headers, tokens or credentials. Stop after that attempt and diagnose the fixed gate before changing acceptance rules.

SPEAKING VISIBLE TASK DIAGNOSTICS COMPLETE — ONE CONTROLLED GENERATION AUTHORIZED
