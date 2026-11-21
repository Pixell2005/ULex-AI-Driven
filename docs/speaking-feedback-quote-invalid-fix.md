# Speaking feedback quote contract repair

## Baseline and real evidence

Branch: `backup/reading-phase16f-stable`; HEAD: `258e73b`. All existing uncommitted stabilization, Speaking lifecycle, Listening concurrency, diagnostic and frontend work was preserved. No reset, real provider/evaluation call, live database operation, migration, commit, push or deployment was performed.

The operator's captured request reached successful generation, recording, STT and transcript authority. Evaluation returned HTTP 422 after two successful provider responses, each rejected locally as `FEEDBACK_QUOTE_INVALID`. Owner match, transcript and receipt were present; CEFR was B1 and visible context was absent. The feedback semantic verifier and persistence never started. This identifies a **local evidence quote contract failure**, not transport, STT, ownership, verifier or persistence failure. Material context absence does not waive the transcript quote requirement.

## Exact branch audit

There is **one production parser raise site** for this category:

`backend/app/services/learning_review.py`, `parse_corrective_feedback`, lines 153–155:

```python
fragment = row['evidence_from_student_answer']
if fragment and (len(fragment) > 250 or fragment not in answer):
    raise ValueError('Feedback quote is not an exact short student fragment.')
```

`backend/app/core/evaluation_diagnostics.py`, `PARSE_REASONS`, line 25 maps that fixed local message to `FEEDBACK_QUOTE_INVALID`; `failure()` applies this mapping only at FEEDBACK_PARSE. This mapping does not inspect or record the rejected evidence. The new comparison in `speaking_feedback.evaluate()` selects a repair; it is not another raise site.

| Field / condition | Existing exact rule | Category |
| --- | --- | --- |
| Non-null `evidence_from_student_answer` | Nonempty string, raw length <=1500; outer whitespace stripped by `text()` | Invalid type, empty/whitespace-only or >1500: FEEDBACK_TEXT_INVALID |
| Trimmed evidence length | Must be <=250 Python characters | Longer: FEEDBACK_QUOTE_INVALID |
| Trimmed evidence membership | Literal, case-sensitive contiguous substring of authoritative `answer` | Not present: FEEDBACK_QUOTE_INVALID |
| Evidence null/missing while issue exists | A real issue also requires evidence, correction and improved_example | FEEDBACK_CORRECTION_UNGROUNDED |
| No-issue row | Evidence may be null or exact positive fragment; correction and improved_example must be null | Invented correction/example: FEEDBACK_CORRECTION_WITHOUT_ISSUE |

No case folding, punctuation changes, apostrophe substitution, internal whitespace collapse, line-break normalization, token matching or fuzzy matching occurs in the substring rule. The transcript itself is not normalized here. JSON escape sequences are decoded before comparison; valid JSON escaping of the same characters is harmless. Outer `.strip()` already removes only representation whitespace outside the quoted fragment.

The reported category implies a nonempty evidence string reached the length/membership check. Both **length >250** and **not in transcript** are possible. The supplied diagnostics contain neither rejected quote nor its length; they do not establish which disjunct fired or whether grammar correction, punctuation, capitalization or another transformation caused it. The presence of contractions/dates in the real transcript alone does not prove a parser defect. No private transcript/provider output was inspected or reconstructed, and no specific rejected phrase is guessed.

## Confirmed cause and smallest repair

Confirmed: both evaluator outputs violated the existing short/exact evidence contract. The existing provider instruction used “exact transcript fragment” but did not explicitly enumerate representation preservation or prevent corrected wording in that field. Attempt two had no quote-specific repair; it received only the generic validation retry instruction. That missing targeted repair is the concrete contract gap fixed here. The precise provider transformation in the real rejected output remains unknown.

Only `backend/app/services/speaking_feedback.py` changed in production:

1. `QUOTE_CONTRACT` explicitly requires one contiguous VERBATIM original transcript substring, <=250 characters after outer trimming. Preserve original grammar, spelling, case, punctuation, apostrophe characters, internal spaces and line breaks. Do not paraphrase, correct grammar, expand contractions, join fragments, add ellipses/labels/wrapping quotation marks or normalize representation. Use JSON escaping that decodes to the same text.
2. The evaluator's descriptive JSON schema entry for `evidence_from_student_answer` repeats the original/verbatim/null/length requirements. The evaluator still uses its existing `json_object` response contract; this does not introduce a new structured-output format or change score fields.
3. The system instruction includes that contract. Corrected wording goes only in `correction` and its matching `improved_example`, separate from evidence. The top-level `improved_version` remains a model answer, not transcript evidence.
4. If attempt one fails at FEEDBACK_PARSE with the exact fixed quote error, attempt two receives `QUOTE_MUST_BE_EXACT_TRANSCRIPT_SUBSTRING` plus the fixed quote contract. No rejected quote, exception message, provider response, hidden reasoning or additional transcript copy is appended. The original authoritative transcript remains in the normal original input. The two-attempt ceiling is unchanged.

The parser remains strict and unchanged. There is no evidence that canonicalization is necessary, so none was added. Exact ASCII and Unicode apostrophes are each accepted when actually present; substituting one for the other is still rejected. Exact repeated spaces/line breaks are accepted; collapsing/changing them is rejected. A shorter contiguous excerpt may omit a sentence's final punctuation if the resulting substring itself is present—whole sentences are not required.

Synthetic examples in tests distinguish original grammar from a corrected form. A correction can be valid English while still being invalid as evidence if the Student did not say it. No genuine issue means null issue/correction/example, with optional exact positive evidence; no fabricated errors are required.

## Scores, verifier, authority and diagnostics

Unchanged: Content/Grammar/Vocabulary/Organization score rules, integer ranges, matching breakdown/criterion values, deterministic overall score, parser, acoustic-claim restrictions, independent strict feedback verifier, transcript receipt/ownership, generation, source selection, visible context, recording/STT, no-Resume/abandonment, persistence, Result/History/Progress and other skills.

The same strict semantic verifier starts only after parsing succeeds; a corrected quote does not bypass semantic checks. Two invalid outputs still yield the existing safe HTTP 422 with no verifier/persistence. The fixed repair operates independently of diagnostic enablement; a broken diagnostic sink cannot change it.

No production diagnostic changes or speculative quote subcategories were needed. Existing `FEEDBACK_QUOTE_INVALID` remains the safe aggregate reason. The implementation does not log evidence, transcript, provider body, prompt, identifiers, credentials or exception text. Diagnostic privacy is tested using synthetic sentinels.

The temporary runtime identity diagnostic itself is unchanged. Its executable signature correctly changes when the evaluator prompt/schema/repair code changes. A task-local expected identity snapshot was added; the earlier snapshot was preserved. Its test still requires every score identity/category flag to equal the earlier expected values, then checks the full current task signature.

## Tests and preservation

All execution was offline, with real HTTP transports blocked and providers/database mocked. Test-only TTS defaults are applied in runner memory to run the existing cross-skill suites without changing local configuration. Counts overlap.

| Check | Result |
| --- | --- |
| New quote-contract/parser/route tests | 19 passed |
| Speaking focused, including feedback parser/contract/schema/verifier, score contract and S1/S2/S3/S4 | 499 passed |
| Reading focused | 179 passed |
| Listening focused, including bounded concurrency and retry | 205 passed |
| Full backend | 1,168 passed |
| Python compile | Passed |
| git diff --check | Passed |
| Production preservation | 176 files checked; only speaking_feedback.py changed |
| Frontend / TypeScript / build | Not rerun: no frontend changes; not requested for this backend contract task |
| Real evaluation retry | Not executed |

New tests cover exact original evidence, corrected/paraphrased/joined evidence rejection, contractions, commas, periods, case, ASCII/Unicode apostrophes, repeated spaces/line breaks, existing outer trimming, 250/251-character boundaries, distinct missing/null/type/empty rules, honest no-issue rows, fixed attempt-two repair, unchanged authoritative input, verifier start/rejection, safe repeated 422, no persistence on rejection, unchanged score constants/parser, disabled diagnostics and sink/privacy behavior.

The initial Speaking/full runs found only the intentionally changed runtime signature against an old fixture. After the test-only task-local expectation adjustment, final reruns are recorded separately. No earlier baseline or fixture was overwritten.

All final executed suites passed, with no failures or skipped tests. The real provider acceptance remains separate and unexecuted.

Production preservation compares all task-start hashes, including untracked stabilization production files. Exactly one existing production file changed, with zero unexpected additions/removals/changes. `learning_review.py`, `speaking_semantics.py`, `evaluation_diagnostics.py`, Listening TTS, Reading, Writing, Auth, PDF access, frontend, Supabase and migrations are byte-identical to this task's baseline. Score/rubric/no-issue constants and the entire `speaking_feedback.parse` AST are independently frozen by the new tests. No Migration010 was created.

Test/support changes: new `backend/tests/test_speaking_quote.py` and `backend/tests/speaking_quote_test_support.py`; updates to `outbound_test_support.py`, `test_outbound_transport.py`, `test_listening_concurrency.py`, `test_listening_retry.py`, and `test_listening_provider_diagnostics.py` only to recognize the exact approved quote delta in historical hash checks; and `test_speaking_feedback_schema.py` for the task-local runtime identity expectation. Historical adapters require the exact approved current hash and verified original bytes; other changes still fail. Functional Listening tests were not changed in this task.

Evidence: `speaking-quote-focused-run.txt`, `speaking-quote-speaking-final-run.txt`, `speaking-quote-reading-run.txt`, `speaking-quote-listening-run.txt`, `speaking-quote-backend-final-run.txt`, `speaking-quote-compile-run.txt`, `speaking-quote-diff-run.txt`, `speaking-quote-preservation.json`, `speaking-quote-baseline.json`, `speaking-quote-approved-hashes.json`, the before-source snapshot and `speaking-quote-identity-expected.json`.

## Remaining limits and one manual retry

Stronger instructions and a specific bounded repair do not guarantee future provider compliance. Grounding remains fail-closed, so invalid evidence can still produce 422; valid evidence must still pass the independent semantic verifier. The raw rejected output was unavailable, so this report cannot identify its exact textual defect. Real acceptance remains pending.

After offline checks pass, **exactly one real Retry Evaluation on the existing owned transcribed session is authorized for the operator**; this task performs none. One endpoint request retains the existing maximum of two evaluator attempts, with a verifier call after each parsable candidate (up to four model calls in total). No extra retry loop was added.

1. Ensure the updated local backend is loaded. Keep the test Student's existing transcribed/failed-evaluation Speaking page open. Do not refresh/leave it, start new practice, regenerate a task, re-record, retranscribe or fabricate a replacement session/receipt. If the existing transcript/receipt/session is no longer available, stop and report that instead of creating a fixture.
2. Prefer the existing development command from `backend/` to avoid test-file reloads; no startup configuration was changed:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. If opt-in evaluation diagnostics are already enabled, retain only their fixed categories/flags. Do not expose transcript, quote, request payload, receipt, headers, credentials, provider body or recovery/session identifiers.
4. Click the existing **Retry Evaluation** button once. Confirm one POST `/api/ai/evaluate`, no exercise generation or transcription POSTs, and use of the already saved transcript through the existing server receipt path. Do not repeat the click.
5. On success, confirm Result loads with the four criterion scores and grounded feedback, preserving original evidence separately from correction. Only report the HTTP outcome and aggregate feedback assessment; do not paste private quotes or transcript. The existing authoritative transcript must not be replaced by an improved answer.
6. On failure, retain only safe stage/category/attempt flags. If the same quote category occurs twice, the verifier and persistence should remain unstarted and the response should stay the safe 422. Stop regardless of outcome; no additional retry, provider call, database change, deployment or commit is authorized by this procedure.

SPEAKING FEEDBACK QUOTE FIX COMPLETE — ONE REAL EVALUATION RETRY AUTHORIZED
