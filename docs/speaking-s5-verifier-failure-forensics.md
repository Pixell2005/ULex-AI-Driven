# Speaking S5 semantic-verifier failure: offline forensics

## Checkpoint and constraints

Branch `backup/reading-phase16f-stable`; HEAD `6d26ec764d4ae2e584bf5b3f06f758b4e3efe2f0` (`checkpoint: make Speaking evidence server authoritative`). Tracked working tree was clean at entry. Production code, frontend, migrations and configuration remain unchanged. No real provider call, live Supabase access, failed-action retry, commit, push or deployment was performed.

## Real request and evidence-authority result

Retained safe metadata for request `cfa14fb1-a9b0-4e37-b978-74464f1f3a86` was found in `backend/.diagnostics/generation.jsonl`. Only an allowlisted structural projection was exported to `docs/speaking-s5-verifier-safe-metadata.json`; no source/evidence text, prompt, provider body, credentials or raw exception messages were printed or exported. The active log required a shared read handle; it was neither modified nor unlocked.

- Speaking, server CEFR B1; public HTTP 502 / `generation_unavailable` as supplied by the user and consistent with the retained error code.
- Source outer length 9,455; selected block 1,449; 31 eligible blocks; catalog 16 items.
- One generation call returned successfully; local preparation and evidence-ID validation passed; selected evidence index 4, length 85.
- One TASK_VERIFIER call returned successfully; semantic validation was reached, then `INVALID` / `SEMANTIC_RESPONSE_INVALID`.
- `semantic_reason_code=null`, `failed_checks=[]`, two total provider calls; persistence was neither reached nor successful.

This confirms the server-owned evidence handoff succeeded through exact local provenance validation. It does **not** prove pedagogical/semantic acceptance of the task. `QUOTE_NOT_FOUND` is no longer the blocker in this request.

## Verifier lifecycle and exact contract

All line references below refer to the current `backend/app/services/speaking_semantics.py` unless another file is named.

1. `speaking_generation.generate` resolves server evidence before calling `verify(client, 'task', payload)`. Its payload includes candidate index 0, server level/CEFR expectations and the version-1 private provenance snapshot.
2. `verify` selects the nine task checks, constructs the conservative semantic prompt and marks semantic validation reached (lines 77–99).
3. `request` calls the configured model with `response_format={'type':'json_object'}`, `max_tokens=600`, temperature 0 for verification (lines 37–46). The same configured model is used for generation and verification. Client setup retains zero SDK retries and a 45-second timeout.
4. A successful SDK return is recorded **before** envelope/content validation. Therefore `semantic_returned=true` establishes a returned SDK response, not a valid verdict, parsed JSON, absence of refusal or a particular provider HTTP status.
5. Envelope processing reads the first choice/message. Truthy refusal or finish reason `length`/`content_filter` rejects; missing/malformed envelope access also rejects (lines 47–55). Other finish reasons are not explicitly rejected, and no exact choice-count check is made.
6. `strict_json` requires a nonempty string of at most 20,000 characters, parses JSON with duplicate-key rejection at every object depth, and rejects JSON `NaN`/`Infinity` constants (lines 25–34, 56–64). No markdown stripping or JSON repair occurs. Root shape is checked later.
7. `verdict` requires a dictionary with exactly 11 keys: `candidate_index`, `reason_code`, and all nine checks. No missing or extra field is allowed. Candidate index must have exact Python `int` type and equal 0; JSON `false`, `0.0`, `"0"` and `null` are invalid (lines 67–69).
8. Each check must have exact `bool` type; strings, numbers, arrays/objects and null are invalid. Reason must equal one of the fixed enum strings (lines 70–71).
9. `all(checks)` must be equivalent to `reason_code == 'ACCEPTED'` (lines 72–73). All true + a negative reason is invalid. Any false + ACCEPTED is invalid. Otherwise all true returns true, or a well-formed negative verdict returns false.
10. `verify` emits ACCEPTED/REJECTED metadata only after successful contract validation. Invalid envelopes/JSON become RuntimeError; invalid verdicts already raise RuntimeError (lines 100–110). RuntimeError aborts `speaking_generation.generate`; it is not a candidate-level semantic rejection and does not trigger a second generation call. `backend/app/routes/ai.py:240` maps it to safe HTTP 502 / `generation_unavailable` before persistence. A valid negative verdict instead permits the existing bounded alternative, ultimately producing HTTP 422 if no valid task is found.

The nine required booleans are:

`task_grounded`, `evidence_supports_task`, `english_suitable`, `cefr_suitable`, `speaking_suitable`, `answerable_from_material`, `not_trivia_only`, `not_yes_no_only`, `no_unsupported_source_claim`.

The exact reason enum is:

`ACCEPTED`, `UNGROUNDED`, `NON_ENGLISH`, `CEFR_MISMATCH`, `NOT_PRODUCTIVE`, `UNANSWERABLE`, `UNSUPPORTED_FACT`, `INVENTED_ERROR`, `INVALID_CORRECTION`, `ACOUSTIC_CLAIM`, `IRRELEVANT_EXAMPLE`, `SCORE_MISMATCH`, `UNSUPPORTED_PRAISE`, `UNCERTAIN`.

There is no additional mapping requiring a particular negative reason to correspond to a specific failed check. For example a false CEFR check with either CEFR_MISMATCH or UNGROUNDED is structurally accepted as a **rejection**, never as acceptance. No separate generic `accepted` field is allowed.

## All invalid exits and their recoverability

Each post-return failure below reaches `verify`'s INVALID handling and safe HTTP 502 with no practice persistence. Conditions are exhaustive at the explicit contract gates; individual malformed values can overlap and the first gate wins.

| Category | File/function/line | Condition | SDK transport returned? | JSON parsed? |
|---|---|---|---|---|
| OTHER / TRANSPORT | `speaking_semantics.py`, `request`, 39–46 | SDK raises any Exception: timeout, rate/auth/API/network error or another provider-call exception; safe type/status-only provider logging | No successful return | No |
| ENVELOPE | Same, `request`, 48–55 | Missing/malformed choices, first choice, message or content access; caught ValueError/TypeError/KeyError/IndexError/AttributeError | Yes | No |
| ENVELOPE | Same, `request`, 50–55 | Truthy message refusal, or finish reason length/content_filter | Yes | No |
| JSON | Same, `strict_json`, 25–26; `request`, 58–62 | Content not a string, empty string or length >20,000 | Yes | No |
| JSON | Same, `strict_json`, 27–34 | JSON syntax error, markdown fences, trailing non-JSON data; duplicate keys, including nested keys; non-finite named JSON constants | Yes | No complete successful parse |
| KEY_SET | Same, `verdict`, 67–69 | Non-object root or exact key set mismatch: missing checks/index/reason, reason alias, extra explanation/accepted/other fields | Yes | Yes |
| INDEX | Same, `verdict`, 68–69 | Index not exact int 0, including boolean/float/string/null or another integer | Yes | Yes |
| TYPE | Same, `verdict`, 70–71 | Any check not an exact boolean | Yes | Yes |
| REASON | Same, `verdict`, 70–71 | Unknown, lowercase, explanatory or non-string reason not equal to a fixed enum member | Yes | Yes |
| BOOLEAN_CONSISTENCY | Same, `verdict`, 72–73 | All checks true but reason is a fixed negative enum | Yes | Yes |
| ACCEPTED_CONSISTENCY | Same, `verdict`, 72–73 | One or more false checks but reason ACCEPTED | Yes | Yes |
| OTHER / JSON resource boundary | Same, `strict_json`/`verify`, 34 and 103–105 | Extremely nested JSON can raise RecursionError, a RuntimeError subclass; it passes through the JSON ValueError handler and is caught by `verify`'s RuntimeError handler | Yes | No successful parse |

`verify` lines 100–108 are the common conversion/reporting exits rather than additional acceptance gates. `speaking_generation.generate` lets their RuntimeError propagate; `ai.generate_exercise_endpoint` converts it to public 502. Unexpected non-RuntimeError faults outside these catches are not proven to produce this pattern: the generation/route handlers map common TypeError/KeyError/IndexError/AttributeError to 422, and other unhandled faults may become 500. They must not be conflated with this observed 502.

## Prompt, parser and provider schema comparison

| Concern | Prompt/request | Local requirement and assessment |
|---|---|---|
| Object/keys | “Return exactly one JSON object”; schematic contract lists index, all checks, reason_code; forbids explanations | Exactly the listed 11 keys. Intended fields agree, but “exactly one object” is weaker than an explicit “only these keys, no extra properties.” |
| Index | candidate_index=0, schematic numeric 0 | Exact int 0; prompt does not independently enforce integer typing against float/string/null. |
| Checks | All nine exact names; “strict booleans” | Exact JSON true/false values; missing/string/numeric/null values reject. |
| Reason | reason_code naming, enum shown as a list of permitted reasons; ACCEPTED condition described | A **single string enum value**, not the list itself, explanation, reason alias or arbitrary text. The schematic list is not a provider-side enum schema. |
| Acceptance | All true iff ACCEPTED; otherwise at least one false and fixed negative reason | Same invariant, enforced mechanically. No mismatch in intended acceptance logic found. |
| JSON format | json_object mode and natural-language instructions | Local parser additionally rejects duplicates, non-finite constants, oversize content, incorrect roots/types/key sets and inconsistent verdicts. It does not repair fences or malformed JSON. |
| Extra explanation | Explicitly forbidden | Extra explanation field fails exact key set, even if the booleans themselves are valid. |
| Refusal/truncation | Request can return an SDK response | Local refusal/finish checks fail closed before JSON parsing. A returned response is not necessarily usable. |

The variable named `schema` at line 93 is a schematic object embedded as text in the system prompt (`'boolean'` placeholders and a reason list). It is **not** passed as a strict provider-side JSON Schema. The actual API argument is only json_object mode; no properties/required/additionalProperties/enum/strict schema is sent. Thus local application validation is stricter than the provider request's machine-specified contract. This is a confirmed robustness gap, not proof of the real invalid field or an incorrect local acceptance rule. Model-specific support for a future strict schema has not been assessed through a paid call.

## Why the exact real cause cannot be recovered

The diagnostics observer stores envelope/json booleans only when `kind == 'GENERATION'` (`generation_diagnostics.py:96`). Those fields describe the successful generation response, **not** the verifier response. For TASK_VERIFIER it records call started/returned/status and a collapsed semantic INVALID result. `verify` supplies no invalid subcategory or failing field at any of its invalid exits.

Reason code and failed check names are populated only after a **valid** verdict. Therefore null reason and an empty failed-check list do not mean that the provider omitted its reason or returned all checks true. They merely mean that valid-verdict reporting never ran. A corresponding request-ID private-capture file is absent, and the Speaking verifier does not capture its raw response through this path. No private capture bodies were read.

**The exact real failure is not recoverable from the retained safe metadata.** It is narrowed to post-SDK-return envelope/JSON/verdict processing. A transport exception is inconsistent with the retained successful TASK_VERIFIER return. There is no evidence supporting a particular key, index, type, reason, consistency, refusal or truncation defect in this real response. The response must not be reconstructed from synthetic examples.

## Offline reproductions and results

Added a diagnosis-only runner, `docs/speaking-s5-verifier-offline-forensics.py`. It reuses the existing fully mocked HTTP harness with synthetic source/evidence and substitutes synthetic SDK response objects. No provider or database connection occurs. It exercises the real request → local evidence preparation → verifier → route error pipeline and asserts recovery-only RPC activity, no persistence, and the existing provider-call ceiling.

**33 synthetic failure cases passed. 32 reproduce the exact observed structural pattern:** local generation valid; one generation and one verifier call; verifier SDK response returned successfully; semantic INVALID; HTTP 502 generation_unavailable; null stored reason; empty stored failed-check list; no persistence. The 33rd is a transport-error negative control: still safe 502/INVALID and two attempted calls, but verifier_returned=false/status error, so it correctly does **not** match the real trace.

| Family | Cases |
|---|---:|
| Envelope: missing choices/content, refusal, length/content_filter | 5 |
| JSON: null/empty/oversize content, malformed/fenced JSON, duplicate keys, NaN | 7 |
| Excessively nested JSON / RuntimeError boundary | 1 |
| Key set/root shape: array/null, missing boolean, explanation, reason alias | 5 |
| Index: one, boolean, float, string, null | 5 |
| Boolean type: string, integer, null | 3 |
| Reason: unknown, lowercase, null, array | 4 |
| Both acceptance-consistency directions | 2 |
| Provider transport-error negative control | 1 |

Three direct contract controls also passed: valid acceptance, valid negative rejection, and negative reason/check combination remaining a rejection. A mocked prompt/SDK argument control confirmed all check/reason names, json_object mode, 600 verification tokens and temperature 0. File hashes confirmed all backend application, frontend source and Supabase files unchanged across execution.

Evidence: `docs/speaking-s5-verifier-offline-evidence.json`, `docs/speaking-s5-verifier-offline-run.txt` and the safe real metadata projection. Existing S5 diagnostics regressions also passed: **21 tests**, zero failures/errors, recorded in `docs/speaking-s5-verifier-diagnostics-regression-run.txt`. `git diff --check` passed and the tracked working tree remains clean. Full backend/frontend/build suites were not rerun for this diagnosis-only task; their previous task results are historical, not newly claimed results here.

## Classification and smallest safe remediation

**C — INSUFFICIENT SEMANTIC TELEMETRY** is the confirmed classification. The local validator correctly fails closed for all synthetic contract-invalid verdicts. There is no confirmed implementation defect in the intended boolean/reason acceptance contract. **A — provider returned a malformed verdict** remains possible, but cannot be distinguished from refusal/envelope/truncation/JSON failures for the real response. The JSON-object/prompt-only contract fragility is confirmed independently.

Recommend, without implementing:

1. Add safe per-verifier envelope/json status and an allowlisted invalid subcategory at the actual failing gate: ENVELOPE, JSON, KEY_SET, INDEX, TYPE, REASON, BOOLEAN_CONSISTENCY, ACCEPTED_CONSISTENCY or OTHER, plus a known failing-field enum where applicable. Keep transport failure distinct. Never retain response text, unknown keys/reasons, source/evidence/prompt content or exception messages. Keep public errors, budgets, fail-closed behavior and failure-safe diagnostics unchanged. This is the smallest change that makes the next failure diagnosable.
2. Make the prompt explicitly demand **only** the exact keys, integer index 0, JSON true/false, and one reason_code string selected from the enum. After confirming the configured model/SDK's supported contract, use a strict provider-side structured schema with exact required properties, boolean types, bounded index and string reason enum, and no additional properties. Retain local validation and the all-true iff ACCEPTED invariant even with schema enforcement; schema typing alone does not replace this semantic consistency check. Keep generic generation transport behavior separate so Reading/Listening/Writing are untouched. No new retry, automatic acceptance or extra provider call is justified.

Potential future files: `backend/app/services/speaking_semantics.py` (precise gates and task-only structured contract), `backend/app/core/generation_diagnostics.py` (bounded allowlisted verifier facts), and offline Speaking tests. Evidence catalog, `speaking_source.py`, CEFR, generation budget, S1/S2/S4, frontend, migrations and unrelated skills need no change for this recommendation.

Required future tests: every synthetic invalid category above; exact key/type/enum schema-prompt alignment; both consistency directions; refusal/truncation handling; excessive nesting/resource boundaries; valid accepted/rejected outcomes; safe HTTP 422 versus 502 distinction; no persistence on invalid verifier; zero extra calls/retries; diagnostics enabled/disabled/broken-sink equivalence; arbitrary sentinel privacy; legacy snapshot/public recovery; evidence authority, ownership/CEFR, S1–S5 and unrelated-skill regressions. Provider schema must never justify accepting malformed JSON, missing booleans, arbitrary reasons, bypassed failed checks or unknown invalid responses.

## Next attempt and task changes

**Another paid attempt is not justified now.** The current safe trace cannot reveal the failing gate, and 32 different synthetic failure cases collapse to the same pattern. Implement the approved observability/contract hardening separately before considering one explicitly authorized controlled attempt. No paid attempt is authorized or executed by this report.

Only diagnosis artifacts were created: this report, the offline runner, safe metadata JSON, offline evidence JSON, offline run log and existing-diagnostics regression log. No tracked production file changed, and there is no migration.

SPEAKING S5 VERIFIER FORENSICS — INSUFFICIENT TELEMETRY
