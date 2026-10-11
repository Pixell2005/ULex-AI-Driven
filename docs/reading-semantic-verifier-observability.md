# ULex Reading semantic-verifier failure observability

**Verdict: SEMANTIC VERIFIER OBSERVABILITY COMPLETE — READY FOR ONE CONTROLLED CAPTURE.**

Implemented on `development`, with no provider/API calls, live writes, semantic-policy change, deployment, commit, push, or Phase 16F.3 work. The original real request remains inconclusive: these changes cannot reconstruct a response/error that was not saved.

## Old gap and scope

Baseline: `reading-semantic-verifier-real-failure-analysis.md`, request `b36467f9-9fb5-4512-b65f-b9d3b64f04f4`. The previous verifier mapped SDK failures, refusal, truncation, malformed JSON and local parser errors to one `malformed_response` classification. It reused the last generation attempt's transport state, saved output only after successful parsing, and left history counters at default zero until verification succeeded.

This task adds observation around the existing request/validation/decision paths. It does not fix or guess that historical failure. Existing fail-closed public behavior and the three-call ceiling remain.

## Substage model

The separate `semantic_verifier` record now tracks a bounded fixed-enum path and its final `verifier_substage`:

1. `VERIFIER_REQUEST_START`
2. `VERIFIER_TRANSPORT_RETURN`
3. `VERIFIER_ENVELOPE`
4. `VERIFIER_FINISH_REASON`
5. `VERIFIER_JSON_PARSE`
6. `VERIFIER_SCHEMA_PARSE`
7. `VERIFIER_RESULT_COUNT`
8. `VERIFIER_RESULT_INDEX`
9. `VERIFIER_RESULT_FIELDS`
10. `VERIFIER_RESULT_RELATIONSHIPS`
11. `VERIFIER_COMPLETE`

Result index/field/relationship stages repeat per row; the normal path list is capped at 128 entries. Failures preserve the stage that detected them. A missing candidate-index field is detected during required-field inspection; duplicate/out-of-range indexes are detected in the index stage.

The verifier increments the existing total logical provider-call counter independently. Generation calls keep their own transport status; verification does not overwrite generation call 2 with a parsing status. The legacy aggregate `PROVIDER_CONTRACT_FAILURE` marker remains for compatibility, alongside the precise verifier reason.

## Fixed failure reasons

Only allowlisted literals enter `verifier_failure_reason`:

- Transport: `VERIFIER_HTTP_ERROR`, `VERIFIER_TIMEOUT`, `VERIFIER_CONNECTION_ERROR`.
- Envelope/termination: `VERIFIER_REFUSAL`, `VERIFIER_INCOMPLETE`, `VERIFIER_CONTENT_FILTERED`, `VERIFIER_EMPTY_CONTENT`, `VERIFIER_RESPONSE_TOO_LARGE`.
- JSON/root: `VERIFIER_INVALID_JSON`, `VERIFIER_DUPLICATE_JSON_FIELD`, `VERIFIER_SCHEMA_INVALID`.
- Results: `VERIFIER_RESULT_COUNT_MISMATCH`, `VERIFIER_DUPLICATE_INDEX`, `VERIFIER_MISSING_INDEX`, `VERIFIER_UNKNOWN_INDEX`.
- Field types/enums: `VERIFIER_INVALID_VERDICT`, `VERIFIER_INVALID_UNIQUE_ANSWER`, `VERIFIER_INVALID_SUPPORTED_OPTION`, `VERIFIER_INVALID_REASON_CODE`.
- Relationships: `VERIFIER_REASON_VERDICT_MISMATCH`, `VERIFIER_REASON_TYPE_MISMATCH`, `VERIFIER_NEGATIVE_RESULT_RELATIONSHIP`.
- Fallback classification: `VERIFIER_LOCAL_PARSER_ERROR`, `VERIFIER_UNKNOWN_INTERNAL_ERROR`.

`VERIFIER_MISSING_INDEX` identifies a result object lacking its required index. A shorter result array remains a count mismatch, with expected/returned counts recorded. The negative-result relationship reason preserves the existing requirement that CONTRADICTED/UNCERTAIN carry a negative reason, false uniqueness and null supported option; it does not add a new rule.

Exceptions are tagged/classified without logging their text, JSON snippets, HTTP bodies or dynamic class names. Students receive the same safe generation failure, not these internal details.

## Own transport metadata

Immediately after the awaited SDK call returns, before any envelope/JSON/semantic parsing, the record sets `verifier_transport_returned=true` and enters the transport-return stage. The returned SDK completion implies a successful 2xx transport class; SDK HTTP errors record their available bounded status class instead. This is not a raw-response status/header capture.

Safe fields:

- `verifier_request_started`, `verifier_transport_returned` booleans;
- HTTP class `2xx`/`3xx`/`4xx`/`5xx`/`unknown` when available;
- fixed SDK exception class allowlist; unknown/local classes become `OTHER`;
- elapsed milliseconds, capped at 180,000, measured across the awaited request and processing;
- finish reason `stop`, `length`, `content_filter`, `tool_calls`, `function_call`, `missing`, or `other`;
- refusal/content-present booleans and content length capped at 100,000;
- prompt/completion tokens capped at 1,000,000 each and total at 2,000,000, only when genuine integers are supplied;
- expected result count capped at 20 and returned count capped at 1,000.

Unavailable token usage is omitted rather than invented as zero. No headers, provider IDs, URLs, credentials or content enter this record. Generation count, configured model, strict schema, 4,000 output-token limit, 45-second verifier deadline and disabled SDK retries are unchanged.

## Parser and semantic-rejection distinction

Each existing parser gate now carries its precise structural failure tag. Missing/extra root fields, result count/index failures, invalid field types/enums and existing cross-field/type relationships still fail the complete batch. No JSON repair, key repair, format downgrade or unverified fallback was added.

Valid semantic decisions remain different:

- CONTRADICTED/UNCERTAIN with their existing valid negative fields are completed verifier results.
- SUPPORTED with `unique_answer=false` rejects that candidate without making the batch malformed.
- A supported option that differs from the proposed key rejects that candidate without adopting a replacement key.
- A multiple-defensible-options verdict rejects the candidate.
- Existing literal factual vetoes still reject the candidate.

These outcomes produce bounded `candidate_rejection_counts` using `SEMANTIC_CONTRADICTED`, `SEMANTIC_UNCERTAIN`, `UNIQUENESS_FAILURE`, `WRONG_PROPOSED_KEY`, and `LITERAL_FACTUAL_VETO`. They do not create `verifier_failure_reason`.

A batch can therefore reach `VERIFIER_COMPLETE`, then fail final blueprint selection because too few candidates survived. Such an HTTP 422 is not a transport/parser failure. The normal verdict counts and retained types help distinguish it.

## Normal/private boundary

Normal traces remain aggregate/fixed-enum only, with no candidate indexes, questions/options, evidence, historical text, invalid enum strings or provider exception bodies.

The existing deep capture retains its opt-in development/test gate, parent flag, secret exclusion/redaction, Git ignore, exclusive file/lock behavior and 256 KiB cap. Existing bounded verifier input capture is unchanged.

Parsed verifier output is now projected to **structural fields before validation**, so a later parser failure no longer discards all structural evidence. The projection includes root/array/object shape flags, bounded object counts, presence of fixed required fields, extra-field counts, batch-local numeric indexes, valid verdict/reason enums, boolean uniqueness and numeric supported-option indexes. Unknown strings/extra keys/values are discarded; invalid enum values become null, while the fixed failure reason identifies the failed gate. Only the first twenty result structures are retained. No raw SDK envelope or raw content string is copied into output capture.

A terminal private metadata snapshot also retains the sanitized failure substage/reason, transport/finish metadata and bounded lengths/timing/usage. For invalid JSON, there is no parsed output structure; the terminal fixed JSON failure reason still survives. No free-form chain of thought is requested or saved.

New diagnostic writers are harmless: storage/filtering errors are swallowed without changing application acceptance or error behavior. SDK usage inspection is also isolated behind a harmless observer.

## History-variety metadata

Every generation attempt starts with `history_variety_checked=false`, `history_variety_triggered=null`, and `complete_blueprint_before_history_check=null`. These distinguish not measured from measured false.

Before the existing second-generation decision, the attempt records:

- `history_variety_checked=true`;
- the measured `history_variety_triggered` boolean;
- pending candidate count, capped at twenty;
- measured complete-blueprint boolean;
- `history_comparison_count`, capped at 800, counting actual predicate evaluations, including `any` short-circuiting.

An identity observer sees only each already-computed boolean, counts it harmlessly, and returns that exact boolean. It receives no historical/candidate text. Predicate order, similarity threshold, normalization, forty-question bound, short-circuiting and the existing stop branch remain the same. Complete fresh pools still use two total calls; history-triggered replacement may use three. The old post-selection history counter remains for compatibility, but the new pre-decision fields are the authoritative explanation of call 2.

## Behavior-parity evidence

Nine new test methods include:

- Frozen previous-parser comparison across **52** invented contract/field mutations, with identical accepted-candidate identities or complete contract failure.
- AST fingerprints confirming unchanged verifier instructions, payload, strict schema, preparation, reference/context policy, literal veto and final selection functions.
- Exact unchanged file fingerprints for Reading reference resolution and mechanical validation.
- Reconstruction of the original generation source after removing only the observation calls, matching its pre-task hash, including the original history predicate/branch.
- Diagnostics enabled/disabled and normal/private write-failure cases with identical public status/body, SDK request arguments, call counts, final questions and persistence RPC calls.
- Missing/unmeasured versus measured history, including actual comparison short-circuit counts.
- Independent verifier transport state: every failure leaves generation transport success unchanged.

The direct SDK fixture and public route failure matrix both assert precise fixed reasons. Every contract failure remains fail-closed, exposes no private canary, never calls persistence, and never spends a fourth provider call. Valid semantic rejection cases complete the verifier contract successfully. All fixtures are mocked/invented, not accuracy measurements or provider calls.

## Offline failure matrix

**26/26 failure scenarios passed at both the verifier boundary and authenticated public-route boundary.** These cover SDK timeout, connection and HTTP error, refusal, incomplete/content-filtered output, empty/oversized content, malformed/duplicate-field/non-finite JSON, missing/extra root fields, wrong count, missing/duplicate/unknown index, invalid verdict/boolean/option/reason, verdict/reason mismatch, type/reason mismatch, negative-field relationship, missing envelope and unknown internal exception.

Additional valid cases cover complete semantic success, CONTRADICTED/UNCERTAIN, wrong proposed key, false uniqueness, and multiple defensible options. The full existing semantic-verifier, provider-contract, server-passage/reference, diagnostic/deep-diagnostic, action/idempotency and reliability/security suites also pass. No original private capture outcomes were mocked or assigned.

## Final regression totals

| Check | Final result |
|---|---|
| Full backend | **348 passed**, 0 failures |
| Full frontend | **256 passed**, 20 test files |
| Isolated SQL/PGlite | **49 passed**, 0 failures, **1 skipped** |
| TypeScript | Passed |
| Python compile | Passed |
| Production build | Passed |
| Git diff whitespace check | Passed |

The single SQL skip is true simultaneous multi-connection contention, unsupported by the isolated single-connection PGlite harness. The existing production bundle-size warning remains non-blocking. No real semantic accuracy or live mutation test was performed.

Evidence prefix: `docs/reading-semantic-verifier-observability-*`. The first run found only a Windows CRLF hashing assertion issue; the assertion was corrected, the complete backend suite rerun successfully, and compile/diff checks repeated. Frontend/SQL/TypeScript/build had already passed and their product inputs were unchanged. Earlier phase evidence was preserved.

## Files changed

Production observability:

- `backend/app/core/verifier_diagnostics.py` — new harmless enum/count observers and independent verifier metadata.
- `backend/app/core/generation_diagnostics.py` — history measurement defaults and harmless aggregate hooks.
- `backend/app/core/deep_generation_diagnostics.py` — sanitized pre-validation structure and terminal metadata capture.
- `backend/app/services/reading_semantics.py` — exception tags, substages and transport/parser observations.
- `backend/app/services/openai_service.py` — observations around the unchanged history predicate/second-call decision.

Tests: new `backend/tests/test_reading_verifier_observability.py`.

Documentation/evidence: this report; baseline and preservation JSON; the phase-specific check runner, redirected suite evidence and logs. No frontend product, authentication/authorization, persistence/evaluation, migration, dependency, material, CEFR, semantic instruction/schema, or reference-policy change.

## ONE future controlled Reading capture — not executed

1. Keep `development`, the existing material/CEFR/history, provider configuration and authorized test Student. Do not reset data or introduce fixtures. Restart the local backend with this code.
2. For the local capture only, explicitly set `APP_ENV=development`, `GENERATION_DIAGNOSTICS=true`, and `GENERATION_DEEP_DIAGNOSTICS=true`. Keep diagnostics private and Git-ignored; restart after flag changes. Production must keep deep capture disabled.
3. Initiate **one fresh Reading generation action** through the app. Do not press Retry, refresh/resubmit, change skills or start another action. This is one backend action with at most two generation requests and one verifier request. Recovery of an already persisted action does not test new generation.
4. Record the HTTP result and request ID only. Inspect its matching normal trace locally: total calls at most three; pre-decision history checked/triggered/counts; independent verifier started/returned; final substage and exact failure reason or COMPLETE; finish/refusal/content-length/usage metadata.
5. If it fails, distinguish transport, termination, JSON, shape/index/field/relationship or valid-semantic-rejection/final-blueprint failure. Inspect the matching bounded private structural capture locally where necessary. Do not print, attach, copy or upload private input/output. Confirm no partial practice persistence on contract failure.
6. If successful, confirm five blueprint-ordered questions, unchanged server-owned passage, one durable practice and answer-key isolation. Semantic quality still requires local review of all four options; structured success alone is not proof of correctness.
7. Disable deep diagnostics afterward and return an aggregate-only report. Stop for review without an automatic second call, code repair, commit/push/deployment or Phase 16F.3.

**SEMANTIC VERIFIER OBSERVABILITY COMPLETE — READY FOR ONE CONTROLLED CAPTURE.**
