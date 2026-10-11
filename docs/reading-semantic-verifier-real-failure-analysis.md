# First real Reading semantic-verifier failure — structural analysis

**Final verdict: INCONCLUSIVE.**

The exact runtime reason behind `PROVIDER_CONTRACT_FAILURE` cannot be recovered from the saved evidence. The capture contains verifier input only; failure output and transport metadata were discarded. This is a confirmed observability limitation, not evidence that the provider returned malformed JSON or that a particular schema/parser/transport defect occurred.

Analysis only, on `development`. No production code, prompts, schema, semantic/reference rules, history, material or CEFR was changed. No provider/API/network call, deployment, commit, push or Phase 16F.3 work was performed. Only this sanitized report was created.

## Evidence and exact failure boundary

Request: `b36467f9-9fb5-4512-b65f-b9d3b64f04f4`.

Inspected the private capture locally through aggregate-only processing, the matching rotating normal diagnostic trace, the integration report, current generation/verifier/diagnostics code, configured model name only, and installed SDK types. No passage, question, option, answer, evidence or provider body is reproduced here.

Confirmed:

- HTTP 422, `generation_invalid`.
- Final stage `SEMANTIC_VERIFIER`; three logical provider-call starts recorded.
- Two successful generation responses: 10 mechanically parsed candidates each; 10 then 19 retained; all five blueprint types; no mechanical/reference failures.
- Private capture: 14,813 bytes, `truncated=false`, zero rejected candidate records, two generation progress records, verifier input present, verifier output absent.
- Verifier metadata: called, but no successfully completed batch-accounting update; all verdict/result counters remain zero.
- Final set validation and persistence were not reached.

The verifier wraps the SDK request, envelope inspection, JSON decoding, local parser and subsequent processing in one `except Exception`. Every exception becomes `malformed_response` plus `PROVIDER_CONTRACT_FAILURE`. The private output hook runs **after** `parse_results` succeeds. Consequently, the absence of output is compatible with several distinct failure points.

`provider_returned=true` in generation attempt 2 is inherited from generation call 2. Verification does not start a separate attempt record and only marks its return after successful parsing. That existing flag does **not** prove the third call returned an HTTP response.

## Exact contract failure reason and attribution

**Fixed structural reason recoverable for this run: UNKNOWN_VERIFIER_FAILURE_SUBSTAGE.** This is an analysis label, not a new production enum. The evidence establishes failure somewhere inside the verifier's guarded request/envelope/parser block, but contains no discriminating subreason.

| Possible mechanism | Evidence for this actual run |
|---|---|
| API HTTP error, including schema rejection | Unknown: no third-call HTTP status or SDK exception class retained. |
| Timeout/connection failure | Unknown: deadline and SDK errors share the same catch. |
| Refusal | Unknown: refusal presence not retained. |
| Incomplete/truncated/content-filtered output | Unknown: finish reason, usage and response length not retained. |
| Invalid JSON or duplicate JSON fields | Unknown: no failed response retained. |
| Missing/extra top-level field | Unknown. |
| Missing/duplicate result, count mismatch or invalid candidate index | Unknown. |
| Invalid verdict, boolean, option index or reason enum | Unknown. |
| Reason/verdict/type or negative-result field incompatibility | Unknown. |
| Provider-side strict-schema incompatibility | Unknown: current SDK accepts the request format, but that cannot establish server acceptance for this call. |
| Another exception within local parsing/diagnostic processing | Not excluded by the broad catch; no exception class/substage retained. |

Therefore attribution **A, B, C and D cannot be selected**. Category E is a confirmed loss of diagnostic discrimination, not a recovered cause of the real failure. Neither a provider structured-response defect nor a parser defect is proven. Changing the semantic contract based on this capture would be speculative.

## Strict schema and SDK/capability comparison

Current configuration: `gpt-4o-mini`. Installed OpenAI Python SDK: **1.57.4**. The inspected source files predate the recorded request and were not changed during this analysis.

`verify` unconditionally constructs:

- `response_format.type = json_schema`;
- `json_schema.name = ulex_reading_semantic_verdicts`;
- `strict = true`;
- root required field `results`, `additionalProperties=false`;
- result required fields `candidate_index`, `semantic_verdict`, `unique_answer`, `supported_option_index`, `reason_code`, `additionalProperties=false`;
- candidate index integer 0–19;
- verdict enum SUPPORTED / CONTRADICTED / UNCERTAIN;
- strict boolean uniqueness;
- supported-option integer 0–3 or null;
- five positive and eleven negative fixed reason codes;
- results array `minItems=1`, `maxItems=20`.

All schema-defined object properties are required. No verifier JSON-mode fallback exists. The configured model belongs to the existing Structured Outputs model family identified in the integration work. SDK types explicitly expose JSON Schema format, `strict`, refusal and finish reason. Offline SDK `ResponseFormatJSONSchema.model_validate` succeeds, and its alias round trip preserves the complete schema.

**Conclusion:** strict output is explicitly requested by the inspected code; no format/index mix-up is visible. The private capture does not save wire request options, response model/snapshot or response envelope, so it cannot independently prove the exact wire request or provider's schema acceptance. SDK model validation checks its request container, not the provider's supported JSON Schema subset. No capability probe, documentation network request or provider call was made.

## Nineteen-candidate and index analysis

The captured verifier batch contains **19** candidates, exactly indexed **0–18**, unique and consecutive. Every candidate has four options. Type counts: Detail 4, Main idea 2, Vocabulary 4, Cause/effect 4, Inference 5.

The verifier permits 20 results and indexes 0–19. The local parser checks indexes against the actual pool length, so 0–18 are valid for this batch and 19 would correctly be rejected. There is no old 0–9 generation-index restriction in the verifier schema. Generation and verifier schemas have separate names and construction paths.

A purely offline nineteen-row invented contract fixture passes `parse_results`. No actual semantic verdicts or private outcomes were fabricated for that test. This excludes an unconditional nineteen-row/off-by-one parser limitation.

The wire schema does not enforce exact batch result count, candidate uniqueness or relationships between verdict, question type, reason, uniqueness and option index. Those are additional local checks. Offline invented fixtures demonstrate that field-wise schema-valid output can still fail these local relationships. That is a possible mechanism for this run, **not evidence that it happened**, and is not grounds to remove the checks.

## Response size and truncation

Structural sizes from the captured input and current request construction:

| Measure | Value |
|---|---:|
| Candidates | 19 |
| Authoritative context characters, total | 7,926 |
| Context characters, minimum / maximum | 19 / 2,958 |
| Verifier user JSON characters | 14,651 |
| Verifier system instruction characters | 2,453 |
| Reconstructed request JSON UTF-8 bytes, including format/options | 19,253 |
| Configured output limit | 4,000 tokens |
| Local response character limit | 24,000 |
| Explicit verifier await deadline | 45 seconds |

The reconstruction is local, not a saved wire body. No redaction marker was found in the captured verifier input. The capture itself is not truncated and is far below the 256 KiB private-file cap.

A nineteen-result invented enum contract requires 3,005 compact ASCII characters or 3,963 characters with two-space indentation. This shows that nineteen ordinary structured rows are not inherently too large for the local response-character cap. Character count is not token usage; no local tokenizer is installed, and none was downloaded. The bounded request provides no affirmative evidence of context-window overflow.

**Actual provider truncation, output-token exhaustion, response-size rejection or timeout remains UNKNOWN.** The saved evidence contains neither actual response length, completion/prompt usage, finish reason nor per-call elapsed time. Do not confuse `capture.truncated=false` with an untruncated provider response. Increasing limits is not justified by this evidence.

## Exact three-call mapping and retries

| Logical call | Mapping | Confirmed outcome |
|---|---|---|
| 1 | Initial Reading generation | Returned ten mechanically valid candidates and complete blueprint coverage. |
| 2 | Same-passage history-variety generation, not a missing-type top-up | Returned ten more candidates; normalized-question deduplication retained nine new candidates, total nineteen. |
| 3 | One nineteen-candidate semantic-verifier batch | Started, then failed within the guarded verifier block; transport/response/parser outcome unavailable. |

The SDK client is created with `max_retries=0`; verification has no retry loop or repair request. Three is the expected maximum logical call count. SDK retries are disabled by the inspected construction. The metadata counts application-level starts, not independently observed wire HTTP attempts; no wire log was retained to audit proxy/provider behavior.

## Second-generation audit

**Classification: EXPECTED under the implemented/documented history-variety policy.** Whether it was necessary to obtain a fresh final five-question set is not established by the saved evidence.

After mechanical preparation, the loop computes:

`repeated = any(similarity(candidate_question, old) >= .82 or normalize(candidate_question) == normalize(old) for candidate in pending for old in recent[:40])`

It breaks only when there are no missing types **and** either `repeated` is false or this is attempt 2. Attempt 1 had complete coverage and no recorded attempt exception; reaching attempt 2 therefore implies the `repeated` predicate evaluated **true**, assuming the inspected pre-request source matches the running process. This is a history-variety replacement, so `requested=None` and `top_up_only=false`; it is not a missing-blueprint top-up.

The normal trace records four history sessions and eight history questions. Crucially, `history_similar_questions` is initialized to zero by `begin_attempt`. In the new Reading flow it is updated **only after successful verification and final selection**. This request failed before that update. Both zeros therefore mean **not measured at that point**, not “no historical similarity.” They cannot disprove the history branch.

The capture omits history questions and the matched pair, so this analysis cannot independently recompute the trigger or determine whether a fresh complete subset was already available within the first pool. The predicate checks any pending candidate, not the eventual selected set; it may request more alternatives even if another fresh subset exists. That is a potential efficiency limitation, not a demonstrated unnecessary-call defect in this run.

Recommendation: keep the existing stop behavior for a complete pool with `repeated=false`; it already skips call 2. Add safe pre-decision history-count/trigger metadata before considering a narrower freshness policy. Do not change orchestration from the default-zero counter alone.

## Was semantic accuracy tested?

**No complete real semantic-verdict batch was successfully validated or made available for review.** There is no retained output establishing paraphrase acceptance, contextual vocabulary correctness, main-idea, cause/effect, inference or unique-answer accuracy.

Zero counters are not nineteen semantic rejections. `parse_results` updates diagnostics only after the entire batch succeeds, so some individual rows might have been examined before a later failure. The capture cannot prove that zero individual rows were syntactically inspected. It does prove that no completed batch accounting, final approved set or persistence succeeded. No semantic accuracy claim follows from this run.

## Smallest justified remediation and next acceptance

The evidence justifies **diagnostic discrimination first**, not a speculative prompt/schema/rule/limit change:

1. Preserve fail-closed behavior, strict output, all factual/uniqueness/reference rules, private gating and the three-call ceiling.
2. Recommend separate fixed failure subreasons for SDK HTTP/timeout/connection errors, refusal, finish reason, invalid envelope/JSON, count/index/field failures and local relationship failures. Retain only safe HTTP status, SDK exception class, call substage, finish-reason enum, lengths/counts and usage/elapsed metadata; never normal-log provider bodies or private content.
3. Record transport return immediately on SDK return, independently of parser success, and give the verifier its own call metadata so it does not overwrite generation attempt 2's status.
4. Record the pre-loop history trigger/count safely, distinguishing unmeasured counters from measured zero.
5. Offline-test these branches using invented fixtures. Only after an exact condition is captured should the corresponding request/schema/parser/limit be changed. Do not remove guards, repair JSON, accept unverified candidates or add a fourth call.

No remediation was implemented here. The original failed response cannot be reconstructed from this capture. Another explicitly authorized, controlled real action would be needed after improved observability to obtain decisive failure/semantic evidence, unless an independently preserved original envelope/error becomes available first. Do not spend that call before the diagnostic gap is addressed. No automatic retry or real acceptance was performed.

**Final verdict: INCONCLUSIVE.** Index/batch support is verified offline; the second call follows the history branch; the exact verifier failure remains unidentifiable because its discriminating evidence was not saved.
