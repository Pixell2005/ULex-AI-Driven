# Speaking S5 verifier observability and contract hardening

1. **Baseline.** Branch `backup/reading-phase16f-stable`; starting HEAD `6d26ec764d4ae2e584bf5b3f06f758b4e3efe2f0` (`checkpoint: make Speaking evidence server authoritative`). Tracked working tree was clean. Existing untracked historical evidence was preserved. This task remains uncommitted.

2. **Failure addressed.** Controlled request `cfa14fb1-a9b0-4e37-b978-74464f1f3a86` passed source/catalog/ID/exact local preparation at B1, but its returned TASK_VERIFIER response became semantic INVALID / public 502 generation_unavailable before persistence. The historical reason remains unrecoverable; this change does not claim to identify that private response. It makes the next failure diagnosable and strengthens the output contract. The evidence-authority path is frozen.

3. **Fixed categories.** The task verifier now reports exactly one of these allowlisted contract-invalid categories at its failing gate:

   | Category | Gate |
   |---|---|
   | VERIFIER_ENVELOPE_INVALID | Missing/malformed envelope/message access, refusal, length or content_filter finish |
   | VERIFIER_JSON_INVALID | Wrong/empty/oversize content, malformed/fenced JSON, duplicate keys, named NaN/Infinity constants |
   | VERIFIER_KEY_SET_INVALID | Non-object root or missing/extra keys |
   | VERIFIER_INDEX_INVALID | Index not exact integer 0 |
   | VERIFIER_BOOLEAN_TYPE_INVALID | A required check is not exact boolean |
   | VERIFIER_REASON_INVALID | Reason not a single exact fixed enum string |
   | VERIFIER_BOOLEAN_CONSISTENCY_INVALID | All checks true with a negative reason |
   | VERIFIER_ACCEPTED_CONSISTENCY_INVALID | At least one false check with ACCEPTED |
   | VERIFIER_OTHER_INVALID | Unexpected local verdict error or parser RuntimeError/resource boundary |

   Provider-call infrastructure failure is separate: `verifier_transport_failed=true`, call status error, no successful semantic return and no fabricated contract-invalid category. No raw exception is attached.

4. **Safe fields.** Each Speaking attempt has separate `verifier_envelope_valid`, `verifier_json_valid`, `verifier_verdict_reached`, `verifier_verdict_valid`, `verifier_invalid_category`, `verifier_invalid_field` and `verifier_transport_failed`. Existing semantic reached/returned/result remain. Generation envelope/JSON flags retain their own meaning. The failing-field enum allows only candidate_index, reason_code and the nine application-owned task-check names. Unknown names become null; unknown categories become VERIFIER_OTHER_INVALID. Key-set/envelope/JSON/other failures generally have null field; index, reason, boolean and consistency gates report a fixed known field. A valid negative verdict has verdict_valid=true: this means valid **contract**, not semantic acceptance.

5. **Gate instrumentation.** `request` instruments task-verifier envelope and JSON events without reusing generation flags, classifies failures before raising, and marks provider-call failure separately. `verdict` checks exact key set → index → each fixed boolean → reason → both acceptance-consistency directions, preserving gate order. `verify` marks verdict reached/valid, provides a safe OTHER fallback without overwriting a known category or misclassifying transport, and records semantic INVALID before the existing safe exception. Reason and failed-check names are emitted only after a valid verdict; INVALID clears them. Unexpected local verdict exceptions are converted to the fixed unavailable RuntimeError without their text/traceback entering diagnostics.

6. **Prompt hardening.** Task verification explicitly requires only the listed object/keys, no additional fields or explanation, JSON integer 0, JSON true/false for every check, one fixed reason_code string, no markdown/fences, all nine true iff ACCEPTED, and a negative enum whenever any check is false. The original conservative task-quality policy and CEFR expectations are unchanged. Speaking feedback's prompt remains byte-for-byte equivalent at the outgoing request boundary.

7. **Provider schema decision: implemented for TASK_VERIFIER only.** Response format is json_schema with name `ulex_speaking_task_verdict`, strict=true, object root, exactly 11 required properties and additionalProperties=false. Candidate index is integer with enum [0]; all nine check properties are boolean; reason_code is string with the unchanged fixed enum. Local parsing and consistency checks still run after the provider response. There is no fallback/repair call if schema/provider validation fails. Generation and Speaking feedback retain json_object mode; Reading/Listening/Writing calls are unchanged.

8. **Installed compatibility finding.** Offline inspection found OpenAI SDK **1.57.4** and configured model **gpt-4o-mini**. Installed `openai.types.shared_params.response_format_json_schema` exposes json_schema response type, schema object and strict flag; the installed Chat Completions parameter/interface documentation identifies GPT-4o mini and describes this response format. Existing project Reading and Listening verifier code already builds strict json_schema requests. A new test uses the actual installed AsyncOpenAI SDK through an `httpx.MockTransport` to confirm the exact serialized request and successful synthetic verdict with one mocked request and zero SDK retries. This establishes installed interface/serialization and project compatibility without a network call. Live account/model acceptance is not claimed; future model changes require rechecking compatibility, and unsupported/refusal/provider failures continue to fail closed. No SDK upgrade, model change, external documentation fetch, live provider call or `.env` edit was made.

9. **Acceptance preserved.** TASK_CHECKS, CEFR, feedback checks and all 14 REASONS are unchanged. Only all nine exact booleans true plus ACCEPTED passes. At least one false plus an allowed negative enum is a valid rejection. There is still no negative-reason-to-specific-check mapping. Wrong JSON/key/index/type/reason/consistency is never repaired or converted into acceptance or a valid negative verdict. Duplicate-key/non-finite JSON parsing is unchanged. A schema cannot replace semantic judgment or the local consistency invariant.

10. **Budget preserved.** Normal success: GENERATION → TASK_VERIFIER. Maximum: two such pairs, four logical calls. A malformed verifier or infrastructure failure stops immediately; there is no second candidate, verifier repair or hidden schema fallback. SDK retries remain zero, existing timeout remains 45 seconds, verifier token ceiling remains 600 and temperature remains 0. Task generation, history fallback and evidence resolution code are unchanged.

11. **HTTP/persistence preserved.** Valid semantic rejection can use the existing bounded second candidate; exhaustion remains HTTP 422 generation_invalid. Contract-invalid verifier and provider failure remain safe HTTP 502 generation_unavailable. Accepted candidates use the unchanged private persistence/public recovery path. Mocked route tests assert no persistence on invalid verifier (only the pre-generation recovery RPC), unchanged saved response/recovery behavior, valid negative repair and acceptance/exhaustion results. No verifier category or private field enters public errors.

12. **Privacy.** New telemetry copies only application-owned fixed enums and booleans. Arbitrary keys/reasons, raw provider JSON/content, source/evidence, task/instruction, transcript, prompt, URLs, tokens, credentials, exception messages and tracebacks are not copied. Existing bounded counters and opaque request/action identifiers are unchanged. Tests include private sentinels in malformed fields/refusals/exceptions, unknown category/field injection, INVALID reason/check suppression, existing generation/source privacy coverage and public response stripping. Provider infrastructure logs retain the existing type/status-only behavior. No private capture body was needed or read.

13. **Failure-safe diagnostics.** All added observation goes through the existing guarded `speaking_observe` boundary. Tests compare public HTTP/body, exact outgoing SDK request arguments, provider-call counts and RPC counts with diagnostics normal, disabled, observer sink throwing and log emission throwing, for success, invalid verifier and provider failure. Outcomes and requests remain identical. Logger failure cannot cause another provider call or change persistence/acceptance.

14. **Exact production files changed.**
    - `backend/app/services/speaking_semantics.py`: task-only strict response schema, task prompt clarification, gate-specific safe observations and equivalent strict verdict checks.
    - `backend/app/core/generation_diagnostics.py`: verifier-specific typed/allowlisted fields and category handling.

    `speaking_source.py` and `speaking_generation.py` are unchanged. New preservation tests compare every other tracked backend application/frontend source/Supabase file with checkpoint 6d26ec7, including LFS object hashes, and compare strict_json AST and feedback outgoing request behavior with the checkpoint. Thus S1 transcript/receipt/CAS/scoring, S2 recording/media/STT, S3 evidence/CEFR/feedback semantics, S4 saved review/legacy support, Auth, unrelated skills and migrations remain frozen.

15. **Tests added/changed.** Added `backend/tests/test_speaking_verifier_hardening.py` with **68 tests**: 58 dynamically enumerated invalid-gate scenarios (including all nine boolean fields), plus transport separation, unexpected local errors, deterministic parser recursion failure, diagnostic failure/disable equivalence, valid accept/reject/repair/exhaustion, privacy allowlists, exact task schema/prompt/request, actual SDK mocked serialization, feedback preservation and two-file production preservation. The excessive-nesting scenario was made deterministic by mocking a parser RecursionError: parser depth limits vary by runtime, while the tested exception gate and safe HTTP behavior are fixed. Updated one preservation assertion in `test_speaking_evidence_authority.py` to acknowledge the explicitly authorized semantics hardening file; the new checkpoint-specific two-file test independently freezes the evidence-authority implementation. No acceptance tests were waived. Existing S1–S5 suites and all evidence-authority tests still run.

16. **Final regression totals.** All tests were synthetic/offline with provider/database mocks. Process-only Listening defaults were alloy / speed 1.0, with no real environment-file changes.

    | Check | Result |
    |---|---|
    | New verifier hardening tests | **68 passed** |
    | Focused Speaking S1–S5 + evidence authority + new tests | **219 passed**, 0 failures/errors |
    | Full backend | **811 passed**, 0 failures/errors |
    | Full frontend | **393 passed**, 29 files |
    | TypeScript `tsc --noEmit` | PASS, exit 0 |
    | Python `compileall app tests` | PASS, exit 0 |
    | Production Vite build | PASS, exit 0 |
    | `git diff --check` | PASS, exit 0 |

    Evidence logs are `docs/speaking-s5-verifier-hardening-{focused,backend,frontend,typescript,compile,build,diff}-run.txt`. Added local runners are `speaking-s5-verifier-hardening-backend-check.py` and `speaking-s5-verifier-hardening-evidence-redirect.cjs`; suite-generated evidence uses the same task prefix to preserve prior reports. These artifacts, the new test file and this report remain uncommitted. The existing >500 kB minified build-chunk warning remains non-blocking. The first focused run exposed a nondeterministic test depth assumption; after correcting that fixture, the final focused and full suites passed.

17. **Migration conclusion.** No database/schema/storage-policy change, migration or backfill is needed or made. Existing S3 private version-1 provenance and migrations 001–009 remain unchanged. No frontend production change, real provider call, live Supabase operation, failed-action retry, transcription/evaluation, commit, push or deployment occurred.

18. **One later controlled generation is justified and authorized, not executed.** Restart/reload the local backend at this branch with the existing development/test diagnostics enabled. Use one new owned Speaking generation action for the authorized material at server-assigned B1; do not retry failed request cfa14fb1-a9b0-4e37-b978-74464f1f3a86. Capture only the opaque request ID, public status/code and safe structural facts. Expected success: evidence valid → verifier envelope/JSON/verdict valid → semantic ACCEPTED → unchanged persistence. If invalid, capture its fixed verifier category/field and transport flag, then stop. A valid negative can use only the existing bounded alternative within that one generation request. Do not issue a manual repeat, transcription, evaluation or further paid action as part of this authorization. Historical invalid cause is still unknown, and real-provider end-to-end success remains unverified until that controlled test.

SPEAKING S5 VERIFIER HARDENING COMPLETE — ONE CONTROLLED GENERATION AUTHORIZED
