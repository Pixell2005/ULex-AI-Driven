# ULex Writing Review v4 — implementation and offline acceptance

Status: implemented; final regression results are recorded below. No real provider campaign was performed. The policy is provisional and still requires Teacher validation.

## Architecture
New task-envelope Writing evaluations use `writing_v4.evaluate`. Historical/legacy pending exercises without a task envelope retain their prior evaluator. Existing completed v1/v2/v3 records are dispatched to their unchanged readers and are never re-evaluated or extended with invented reasons.

V4 is an additive wrapper around the validated v3 review: the outer review is version 4, the underlying assessment remains version 3, and the additional fields are `rubric_id` and exactly four `score_explanations`. This distinction is intentional. The existing v3 parser still enforces relevance, coverage, uncertainty, word policy, safe grammar operations and deterministic base presentation. V4 adds its own strict saved-review reconstruction and equality check.

`writing_v4_policy.json` pins rubric `ulex-writing-academic-2026-10-v1`, six level-specific four-criterion descriptors, 25% weights, bands, allowed reasons, and server-owned presentation. Future policy revisions must use a new immutable identifier/registry entry rather than rewriting an existing version.

## Scoring
Criterion scores remain integers 0–100. Server aggregation is `(content + grammar + vocabulary + organization + 2) // 4`, giving equal weights and half-up rounding. A provider total that differs is rejected; it is not silently overwritten. Strong=90–100, Secure=80–89, Developing=65–79, Limited=40–64, Minimal=0–39. Bands describe performance relative to the persisted level and displayed task, not official CEFR percentage thresholds or an overall level certification.

No fixed word-count/relevance/grammar deduction is introduced. Original submission minimum and recommended ranges are unchanged. No provider model or SDK retry setting changes. The maximum remains two evaluation calls, SDK retries zero, with the same token and timeout limits. Material uncertainty still cannot create a completed result.

## Evidence and provider contract
The complete answer remains in the evaluator packet. The same request-local coverage catalog is offered once and reused for score reasons. There is no second catalog, no copied-quote fallback and no model-authored offset transport.

Each provider explanation has exactly:

```json
{
  "criterion": "grammar",
  "band": "SECURE",
  "basis": [{"code": "G_CONTROL_SECURE", "evidence_id": "one offered request-local ID"}]
}
```

Exactly four explanations are required in criterion order, with one or two distinct allowed codes each. Each basis requires an offered ID. Existing catalog resolution checks malformed, unknown/foreign IDs and original-answer binding. Server resolution produces `{start,end,text}` using original Unicode code-point offsets, maximum 250 characters per span. Opaque IDs are not persisted or included in diagnostic output. Duplicate text is disambiguated by the selected catalog span's offsets.

The durable explanation adds server-owned `interpretation`, `observations`, `guidance` and `guidance_kind`. Saved review validation reconstructs them exactly, checks the immutable rubric, criterion/band/code/mode/focus combinations, validates exact spans and total, and rejects arbitrary prose. Vocabulary developmental feedback still requires actual repeated-word evidence under the original v3 rules. Content/coverage and grammar-operation consistency remain enforced.

An exact ID/offset proves provenance only. The model can still make an incorrect academic judgment using a valid excerpt; no semantic verifier was added. Representative excerpts do not prove global sentence counts, full-answer coverage, or the absence of grammar errors.

## Feedback selection and UI
NO_ISSUE remains valid for supported secure/strong assessments without a genuine identified issue. A non-perfect score does not force a correction. LOCAL_CORRECTION retains only the four existing operation families. DEVELOPMENTAL_FEEDBACK retains the existing criterion-specific focuses. Unsupported new correction or free-form explanation mechanisms were not added.

V4 provides criterion-specific optional practice, clearly separated from an identified weakness. A separate shared v4 renderer shows the four explanations, bands, evidence and guidance in both Result and History, then reuses the existing task/coverage/correction view. V4 suppresses that embedded view's repeated old practice tips; historical v3 rendering defaults remain unchanged.

Frontend v4 validation mirrors the backend contract, including Unicode offsets, server presentation equality and score aggregation. The API client also rejects mismatched root scores/breakdowns and clears unsafe top-level Writing prose. Invalid v4 never falls back to raw database/model explanation text. The trusted backend endpoint reconstructs safe summaries for both v3 and v4.

## Safe diagnostics
Existing per-attempt provider/v3 diagnostics remain active. Additional opt-in `writing_v4_failures` contains at most two fixed-code records: attempt, checkpoint, reason_code, fixed field, and persistence_reached=false. No answer, evidence ID, provider body or exception string is captured. These records distinguish invalid aggregation from bounded-explanation failures. Historical external campaign extractors were not changed or reused; any later preflight must review extraction of this new safe field.

## Teacher validation package
`ulex-writing-v4-teacher-package.json` contains 36 uniquely identified synthetic responses, six per supported level: intended strong control, supported grammar issue, organization control, repetitive vocabulary, incomplete coverage and off-topic. These are review stimuli, not gold CEFR scores; some controls combine weaknesses intentionally. None has been rated by a Teacher or provider.

Two Teachers should independently assign four scores/bands, relevance, coverage, justified issue modes, and evaluate explanation truthfulness/actionability. Record each claim as supported/unsupported/unclear, preserve disagreements and adjudicate. Proposed acceptance targets for approval: at least 80% same-band and 95% within adjacent-band agreement; no fabricated quotation/factual rewrite/false grammar correction in the reviewed acceptance set. These are ULex proposals, not official CEFR thresholds. Revise ambiguous descriptors using Teacher evidence before asserting academic acceptance.

## Test and preservation methodology
Actual current production parsers, installed SDK with mocked HTTP, authenticated route handlers and mocked persistence/readback are tested. Frontend tests render actual Result and History components with synthetic trusted responses. All full backend/frontend runs use unfiltered discovery and block external HTTP.

Historical v3 provider tests explicitly select the still-current production v3 evaluator at the route seam; separate v4 tests exercise the actual new default route. This preserves meaningful historical contract testing without accepting v3 packets in the new v4 evaluator.

Historical preservation manifests are unchanged. A new exact v4 source delta records pre-change hashes and compressed bytes for static source comparisons only. Current production inventory is checked against the approved delta, and older source comparisons peel only a matching hash. No historical snapshot is imported as the active implementation and no acceptance tests are excluded. Pre-change bytes were independently checked against the task-start hashes, including existing mixed line endings.

The completed B1 score-85 practice was not queried, modified, regenerated or evaluated in this implementation task. Its historical v3 reader/presentation remains supported. No live database requests were needed; persisted-data preservation here means no mutation was issued, not a newly claimed live readback.

## Remaining limitations
- Real-provider v4 reliability and academic usefulness remain unverified.
- The finite safe grammar operations and developmental focuses do not cover all possible weaknesses.
- Exact provenance and structural consistency do not independently prove a score or reason is true.
- The same answer at different levels must be judged against the displayed task's elicited opportunities, not hidden requirements.
- No new campaign or paid evaluation follows automatically from offline success.

## Verification results
Final counts and preservation are also available in the external implementation evidence directory referenced in the final report.

Final checks: **2,890 backend executions passed (2,877 unique tests, 108 modules); 682 frontend tests passed across 48 files; zero failures, errors or skips.** Python compilation: 245 files. TypeScript, Vite production build and diff check PASS. Existing Vite configuration/chunk-size warnings remain non-blocking.

The final strengths filter excludes identified weaknesses from “What went well”; those remain in supported learning targets.

Git: branch and HEAD unchanged; 247 staged paths and SHA-256 `8a3820051c12b46ec10535ecf24f593222f7403ccca10472d992d2cadc545c48` unchanged. Of 1,211 existing files, 1,200 remain byte-identical; the 11 intentional existing-file edits and 11 new unstaged files are listed below. All 13 historical ledger hashes remain unchanged.

### Existing files intentionally changed
- `backend/app/routes/evaluate.py`
- `backend/app/services/learning_review.py`
- `backend/tests/test_writing_v3.py`
- `backend/tests/test_writing_v3_provider_contract.py`
- `backend/tests/writing_v3_test_support.py`
- `frontend/src/components/LearningReview.tsx`
- `frontend/src/components/WritingReviewV3.tsx`
- `frontend/src/lib/backend.ts`
- `frontend/src/lib/resultExperience.ts`
- `frontend/src/lib/review.ts`
- `frontend/tests/final-stabilization.test.tsx`

### New unstaged files
- `backend/app/services/writing_v4.py`
- `backend/app/services/writing_v4_policy.json`
- `backend/tests/test_writing_v4.py`
- `backend/tests/writing_v4_preservation.json`
- `backend/tests/writing_v4_test_support.py`
- `docs/ulex-writing-v4-implementation.md`
- `docs/ulex-writing-v4-teacher-package.json`
- `frontend/src/components/WritingReviewV4.tsx`
- `frontend/src/lib/writing-v4.ts`
- `frontend/tests/writing-v4-fixtures.json`
- `frontend/tests/writing-v4.test.tsx`

No real provider calls, live Evaluation/Generation, campaign, manual database mutation, migration, deployment, staging, commit or push. Teacher review and real-provider v4 assessment remain outstanding.
