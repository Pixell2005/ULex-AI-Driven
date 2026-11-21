# Writing Generation: native PDF input

The authenticated `/api/ai/exercise` Writing branch obtains the canonical private
Storage object after material authorization, authoritative profile lookup, action
recovery and history lookup. It does not run local PDF text extraction or source
window selection. Other skills retain their existing paths.

Writing uses three independent settings, each defaulting to `gpt-5.5`:
`WRITING_GENERATION_MODEL`, `WRITING_VERIFIER_MODEL`, and
`WRITING_EVALUATION_MODEL`. They do not inherit `OPENAI_MODEL`, which remains the
other skills' setting. The earlier `WRITING_PDF_MODEL` name is superseded and is
not used. Non-approved Writing model overrides fail closed before dispatch;
they cannot silently reactivate GPT-4o-mini. No quota fallback is enabled.
A generic 429, timeout, or semantic rejection never changes the model.

Native input uses `POST /v1/responses`, `input_file.file_data` containing the full
base64 PDF, and `input_text` containing the task context. The filename is always
`material.pdf`; no Storage URL, private owner/action identity, or real filename is
sent in the model packet. No Files API upload or cleanup lifecycle is introduced.
`store=false` requests no Responses application-state storage; it is not a claim
of zero provider retention or a substitute for institutional data policy.

The pinned Python SDK 1.57.4 predates the generated `responses` resource. Its
public `AsyncOpenAI.post(..., cast_to=Dict[str, Any])` method is used to serialize
the documented Responses request. Actual SDK serialization/error handling is
tested with MockTransport. No dependency change is required. Remote schema/model
acceptance, account access, latency and actual PDF comprehension require a
separately authorized live test.

Writing Evaluation retains Chat Completions and the existing canonical strict
JSON Schema/parser. GPT-5.5 requests use `max_completion_tokens=8000`,
`reasoning_effort=low`, and `store=false`; temperature, top_p and max_tokens are
omitted. SDK 1.57.4 accepts max_completion_tokens directly and serializes
reasoning_effort through its public extra_body option. This keeps Review v5
scoring, evidence and correction validation unchanged, without an SDK upgrade.
Older internal Writing compatibility evaluators use the same Writing-only model
and request adapter, retaining their original response formats/readers.

The SDK DEBUG payload filter uses a ContextVar for Writing request scope. It
does not change logger levels per request, preserves concurrent unrelated logs,
and resets on errors. It protects PDF and answer payloads, not just the normal
application diagnostics. Tests cover the real SDK's mocked error paths too.

## Contracts and limits

- Accept private `.pdf` object paths and PDF signature bytes, maximum 20 MiB
  (20,971,520 bytes, matching the existing upload policy). File bytes are not
  parsed locally for teaching content. Full PDF structural validity is ultimately
  checked by the provider; a signature check alone cannot prove a readable PDF.
- Strict object schemas require category, context, objective, 1–4 unique
  unnumbered requirements, and a bounded private source summary. SELF_CONTAINED
  has null context; SOURCE_DEPENDENT requires a nonempty visible paraphrase of
  at most 5,000 Unicode characters. The summary is not an exact quotation.
- A separate verifier receives the same immutable PDF bytes and the candidate.
  PDF grounding and student-visible answerability are independent checks.
  Substantive teaching content, objective/summary/context support, context
  completeness, correct category, CEFR, clear English and every requirement's
  support and student answerability must pass.
  Unsupported, uncertain, contradictory or malformed verification cannot persist.
- At most two generator attempts and one verifier: three provider dispatches
  total, SDK retries zero. Valid first generation uses two calls including review.
  Refusal, incomplete response, transport/API failure and semantic rejection stop;
  only invalid generator structure permits one bounded retry.
- Output ceilings: 4,000 tokens per generator dispatch and 3,000 for the verifier;
  maximum 11,000 requested output tokens, including model reasoning where billed
  as output. Full PDF text/page-image input costs can recur on all three calls.
  Byte size does not predict PDF token cost. Context-limit failures stop without
  local extraction, PDF clipping, or another model as fallback. Responses
  `truncation=disabled` is explicit.
- All three roles use low reasoning effort. Evaluation allows at most two
  provider calls, SDK retries zero, and at most 16,000 requested completion tokens
  including reasoning. A valid first Evaluation ends after one call.

New private envelope version 3 uses `_ulex_writing_task_v3:` in the existing
instruction slot. It stores category/context, PDF SHA-256, byte count, bounded model summary and the honest
verification label `MODEL_REVIEWED_PDF_NOT_EXACT_TEXT`. These do not establish
mathematical semantic entailment or exact page/text citations. Human task review
remains necessary. No local source offsets or quotes are fabricated.

Public task version 2 carries the same category/context shown before the prompt
in Exercise and in shared Result/History task details. Review v5 policy revision
2, academic scoring and original-answer evidence rules remain unchanged; its
nested task accepts the new public version. Review v1–v5, private envelopes v1/v2
and public task v1 remain readable. Evaluation receives only the visible context,
never private source summaries/quotes as hidden grading obligations. Legacy
pending tasks receive no invented/backfilled passage; material uncertainty is
preserved when needed. Existing authorized
completed action recovery, atomic persistence and trusted saved-review binding
remain in use; there is no database migration or historical rewrite.

All semantic verdicts remain AI judgments. A wrong but structurally consistent
SUPPORTED verdict, fabricated praise or a misleading correction can still pass
technical checks. Exact evidence proves provenance, not academic correctness.
Teacher/live validation is still required; offline mocks do not establish a
provider success rate. No additional semantic gate, fallback or paid retry was
introduced. Rejected verdicts with an inconsistent SUPPORTED reason are recorded
as VERIFIER_CHECKS_FAILED, with fixed reported verdict/reason, failed check names
and bounded requirement indexes. Diagnostic sink failures cannot change admission.

Official references:

- [Native file inputs](https://developers.openai.com/api/docs/guides/file-inputs)
- [GPT-5.5 capabilities](https://developers.openai.com/api/docs/models/gpt-5.5)
- [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
