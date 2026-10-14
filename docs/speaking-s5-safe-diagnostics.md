# Speaking S5: safe diagnostic observability

## Baseline and purpose

Branch: `backup/reading-phase16f-stable`. HEAD remains `18a9e04cce89dd7807f6f2bfd31a451bc5aa8b0f` (complete Speaking saved review). Tracked working tree was clean at the start; prior docs/evidence were retained. Changes remain uncommitted.

The failed request `156b50f2-cb2d-4051-adbd-b1c73644d020` made two generation calls and failed before semantic verification/persistence. Existing metadata could not distinguish response/JSON/schema/quote/language/task rejection. The original cause remains unrecoverable; this phase makes a future attempt diagnosable. It does not repair generation quality or reinterpret the old request.

No real provider call, failed-action retry, live Supabase access, database write/migration, `.env` edit, commit, push or deployment occurred. All tests use synthetic inputs and mocked provider/database boundaries.

## Categories and validation preservation

The Speaking-specific category allowlist is:

1. GENERATION_ENVELOPE_INVALID
2. GENERATION_JSON_INVALID
3. SCHEMA_FIELD_SET_INVALID
4. TEXT_TYPE_INVALID
5. TEXT_EMPTY
6. TEXT_LENGTH_INVALID
7. TEXT_CONTROL_INVALID
8. QUOTE_NOT_FOUND
9. QUOTE_NOT_UNIQUE
10. LOCAL_NON_ENGLISH
11. LOCAL_NOT_PRODUCTIVE
12. LOCAL_YES_NO_ONLY
13. SEMANTIC_REJECTED
14. SEMANTIC_RESPONSE_INVALID
15. SOURCE_UNUSABLE
16. OTHER_VALIDATION_FAILURE
17. NO_VALID_SPEAKING_CANDIDATE

Known field enum: question, instruction, source_quote, expected_response_context. Invalid/unknown category becomes OTHER_VALIDATION_FAILURE; invalid field becomes null. Arbitrary provider keys are not retained.

The same validation condition still throws the same ValueError/message as before. Exact field set, text limits/control checks, exact case/punctuation-sensitive unique quote matching, English/productive/yes-no rules, source selection and context offsets are unchanged. No quote normalization, fuzzy repair, permissive schema, prompt revision, CEFR rule change or semantic bypass was introduced. Missing and repeated quotes are now distinguished observationally without changing either rejection.

## Scope, storage and safe source facts

Observation uses the existing generation trace and `_emit` mechanism. The additional `speaking` object and per-attempt `speaking` object are added only when the active trace's skill is Speaking. Existing middleware still creates traces only for exercise POST requests with GENERATION_DIAGNOSTICS enabled in development/test. Disabled telemetry has no output. No Reading/Listening diagnostic schema or acceptance mechanism is reused for Speaking semantics.

Source facts are source_outer_length (integer bounded to 50,000), speaking_block_length (<=4,000), eligible_block_count (<=12,000 when selection succeeds), usable_source boolean and source_failure_category for failed selection. These describe the outer window and actual inner block without retaining source content. Source rejection occurs before provider setup/calls as before.

The existing generation JSONL is server-private. Normal logging rotation remains unchanged. No new public error field or diagnostic body is sent to the browser; the existing opaque request-ID header remains the correlation mechanism when diagnostics are enabled.

## Attempt-level schema

Each existing attempt record may contain one `speaking` record, for attempts 1 or 2:

| Field | Allowed value |
| --- | --- |
| number | 1 or 2 |
| provider_call_kind | GENERATION |
| provider_started / provider_returned | boolean for the generation call |
| provider_status_class | success / error / null |
| envelope_valid / json_valid | boolean; false also covers not yet validated |
| local_prepare_reached / local_prepare_valid | boolean |
| rejection_category | fixed category or null |
| field | one of four known fields or null |
| quote_occurrence | ZERO / ONE / MULTIPLE / UNKNOWN |
| semantic_reached / semantic_returned | boolean |
| semantic_result | ACCEPTED / REJECTED / INVALID / NOT_REACHED |
| semantic_reason_code | existing fixed contract reason or null |
| failed_checks | subset of the nine known task-check names |
| accepted_candidate | boolean; semantic acceptance, not persistence success |

Successful provider return is still distinct from a valid envelope/JSON/local candidate. These explicit flags and rejection categories resolve the ambiguity that affected the real S5 request. Unknown local ValueError uses OTHER_VALIDATION_FAILURE. Unexpected TypeError/KeyError/IndexError/AttributeError is observed categorically and re-raised without new retry or changed public behavior. No exception message/repr/traceback is inspected for diagnostics.

## Calls, counters and stages

The request-level Speaking record contains at most four call entries: attempt number, call_kind (GENERATION/TASK_VERIFIER), started/returned flags and success/error/null status. Generation flags in the per-attempt Speaking record are not overwritten by a verifier return. The existing total provider counter is preserved.

Summary counters are bounded: candidate_attempt_count <=2, generation_call_count <=2, verifier_call_count <=2, local_rejection_count <=2, semantic_rejection_count <=2. Exhaustion records final_category=NO_VALID_SPEAKING_CANDIDATE. Source failure records SOURCE_UNUSABLE (or OTHER_VALIDATION_FAILURE for an unexpected source input error). A returned validated history fallback records fallback_used=true. The alternative stage is emitted only when proceeding from the first attempt to the existing bounded alternative.

Added fixed stages:

- SPEAKING_SOURCE_SELECTION
- SPEAKING_GENERATION
- SPEAKING_GENERATION_ENVELOPE
- SPEAKING_GENERATION_JSON
- SPEAKING_LOCAL_VALIDATION
- SPEAKING_SEMANTIC_VERIFIER
- SPEAKING_CANDIDATE_ACCEPTED
- SPEAKING_ALTERNATIVE
- SPEAKING_NO_VALID_CANDIDATE

Existing route stages such as PERSISTENCE/SUCCESS can follow them. Logging does not decide the route outcome.

Provider budgets remain unchanged: normal fresh generation = generation + verifier (2); maximum = two generation/verifier pairs (4); two local rejections = generation + generation (2). Client SDK retries remain zero, generation timeout 45 seconds and all model/SDK request arguments/prompts unchanged. STT/evaluation/TTS and review-page budgets are untouched.

## Semantic observability

Task verification records semantic_reached before its logical request, TASK_VERIFIER call kind, semantic_returned when the provider returns and final accepted/rejected/invalid state. A valid verdict records only its existing fixed reason and failed booleans by known name. Malformed envelope/JSON/shape/index/type/reason/consistency maps to INVALID; a provider infrastructure failure also records an invalid/unavailable result with returned=false/error call status, then propagates the existing RuntimeError.

There is no reasoning/explanation capture. The task-verdict all-true/ACCEPTED rule is unchanged. Feedback verification is not newly instrumented with task-specific results; its acceptance and provider behavior are preserved.

## Privacy exclusions and failure safety

Neither the Speaking record nor its call/attempt entries retain Teacher PDF/block/task/instruction/quote/context/expected-response text, provider response/body, transcript, prompts, API/Supabase keys, bearer/authorization values, URLs, source hashes or raw exceptions. Arguments to the observer are projected through an explicit field/category/check/reason allowlist and bounded integers; unknown input keys/values are ignored.

`speaking_observe` provides one try/except boundary around the observation sink and existing Speaking counter/attempt calls. No observer return value participates in validation. Sink failure silently leaves observation incomplete while generation continues identically; it never triggers an extra call, retry, persistence or HTTP error. Existing JSONL emission failure continues to produce only the fixed metadata-output-unavailable warning. Its exception body is not logged.

Public errors stay unchanged:

- Candidate exhaustion: HTTP 422, generation_invalid.
- Provider/verifier infrastructure or malformed verifier: existing HTTP 502, generation_unavailable.
- Accepted task: existing safe response and atomic persistence, including private provenance stripping.

Tests explicitly compare HTTP status/body, actual SDK request arguments/call count and persistence calls with tracing enabled, disabled, the new observation sink failing and JSONL emission failing. No logging success/failure changes the decision.

## Exact production/test changes

Production modifications are limited to the four expected files:

1. `backend/app/core/generation_diagnostics.py` — separate Speaking allowlists, bounded sink/record schema and failure boundary.
2. `backend/app/services/speaking_source.py` — source metrics, field/quote/local categories around unchanged validators.
3. `backend/app/services/speaking_generation.py` — attempt/stage/alternative/acceptance/exhaustion observation and rethrow-only unknown-error observation.
4. `backend/app/services/speaking_semantics.py` — call-kind/envelope/JSON/task-verdict observation around unchanged provider/semantic contract.

No new production module, route, frontend, SQL, STT, evaluation, saved-review or model/configuration file was changed.

Added tests/support:

1. `backend/tests/test_speaking_s5_diagnostics.py`
2. `backend/tests/speaking_s5_diagnostics_test_support.py`

Modified test support/preservation:

1. `backend/tests/speaking_s4_test_support.py`
2. `backend/tests/test_speaking_s4.py`

The narrow historical allowance covers only these four production files. New actual-source guards freeze all other production files and migrations. Checkpoint comparisons execute the original source validators and original generation/request/verifier implementation on deterministic fixture matrices; values, exception types/messages, generated provenance and actual SDK call arguments match the current implementation. The S1/S2/S3/S4 functional suites remain active.

## Verification and evidence

All required control flows were exercised offline: two invalid schemas, quote absent/duplicated, invalid JSON/envelope, each text category/field, English/productive/yes-no rejection, local repair, semantic repair, semantic exhaustion, malformed verifier, first-candidate acceptance, zero-call unusable source, unknown failure, telemetry disabled and logger/observer failure. Both local and semantic exhaustion were exercised through the actual HTTP route and retain generation_invalid/422; malformed verifier retains safe 502 and no persistence.

Privacy tests use synthetic sentinels for source/quote/provider/key/bearer/transcript content across local/accepted/rejected/invalid semantic branches and unknown enum input. No sentinel appears in serialized diagnostic objects. A temporary `generation.jsonl` written through `_emit` likewise contains none. Test log failures use fixed warnings; no private capture or source/provider snapshots are created.

| Check | Result |
| --- | --- |
| New S5 diagnostic tests | PASS: 21 |
| Final focused Speaking S1–S5 | PASS: 129 |
| Full backend | PASS: 721 |
| Full frontend | PASS: 393 across 29 files |
| TypeScript | PASS |
| Python compile | PASS |
| Production frontend build | PASS |
| Diff whitespace check | PASS |

The full backend run precedes the final expansion of an existing HTTP assertion to also cover semantic exhaustion; that final focused run passed all 129 Speaking tests against unchanged production code. Total test-method counts remain unchanged. Backend runs use only process-scoped frozen Listening defaults (`LISTENING_NARRATOR_VOICE=alloy`, `LISTENING_TTS_SPEED=1.0`). The real `.env` is unchanged. Existing build chunk-size warnings remain non-blocking.

Evidence: `docs/speaking-s5-diagnostics-baseline.json`, scoped backend/frontend runners, final `docs/speaking-s5-diagnostics-*-run.txt` and scoped suite evidence. The original forensic report/helper/aggregate are retained. The old failed request was not replayed against a provider or rewritten.

**No migration is required or created. Migrations 001–009 remain unchanged.** No acceptance-rule or provider-budget change was made; diagnostics do not make the old failure fixed or guarantee the next candidate will pass.

## One later controlled retry

One later manual generation attempt is now justified to identify the categorical cause. **No paid retry was performed here.** This authorization is for diagnosis with the preserved safety gates, not repeated attempts until success.

1. Reload/restart the local backend so these uncommitted diagnostics are loaded. Ensure existing APP_ENV is development/test and GENERATION_DIAGNOSTICS is enabled, using process-only settings if necessary; do not edit or share real `.env` credentials.
2. Sign in as the same Active test Student, select the same authorized Teacher material and Speaking. Keep the server-assigned CEFR; do not override it through browser data.
3. Perform exactly **one** manual Generate/Retry action. Use the application's stable practice action ID for that chosen UI action; do not script a request with the old request-ID (which is a correlation ID, not an action ID). Do not click again, automate retries, transcribe, evaluate or call TTS as part of this diagnostic attempt. Existing internal bounded candidate repair remains part of that one action and can consume up to four logical provider calls.
4. Record only HTTP status, safe application error code and the new X-ULex-Request-ID. Locate that ID in the server-private generation JSONL. Inspect the Speaking source facts, per-attempt rejection category/field/quote occurrence, call kinds and semantic verdict/check enums. Do not copy source/candidate/provider/credential contents or full headers.
5. If it fails, stop. Send only the sanitized categorical metadata for targeted analysis. If it succeeds, confirm normal persistence metadata/safe response, then stop. Do not treat successful logging as proof of semantic/audio acceptance or automatically begin a new paid flow.
6. If diagnostics did not emit, investigate logging/configuration offline before any further paid attempt. The implementation intentionally preserves application behavior when telemetry fails; absence of a trace is not permission to retry again.

SPEAKING S5 DIAGNOSTICS COMPLETE — ONE CONTROLLED RETRY AUTHORIZED
