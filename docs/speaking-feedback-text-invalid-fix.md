# Speaking feedback field-specific text contract

## Baseline and confirmed failure

Branch `backup/reading-phase16f-stable`; HEAD `258e73b`. The working tree already contained uncommitted stabilization, quote repair, Speaking lifecycle, Listening concurrency and frontend work. All was preserved. No reset, real provider call, real evaluation, live database mutation, migration, commit, push or deployment was performed.

The supplied real evidence shows successful generation, recording, STT, transcript authority and owner/session validation. Both evaluator responses returned, then both failed at FEEDBACK_PARSE with aggregate `FEEDBACK_TEXT_INVALID`; neither semantic verification nor persistence began. The actual offending field/value is **unknown**. Nothing in that aggregate category proves strengths, improvements or any other particular field caused it.

The confirmed schema gap was ambiguity between an empty list of strengths and an empty string item: the parser accepts `[]`, rejects `[""]`, but the previous descriptor said “empty if none.” Other descriptors also did not consistently state required non-empty strings, nullable JSON nulls and every Speaking length bound. The previous second attempt had no field-specific text repair. This task corrects that complete contract and makes future text failures identifiable without capturing content.

## Parser call-site matrix

All eleven locations in `learning_review.parse_corrective_feedback()` use fixed categories defined by local parser keys. No provider-supplied criterion name or item index is carried in the exception.

| Location | Null/empty rule | Speaking limit | Fixed category |
| --- | --- | --- | --- |
| `feedback` | Required non-empty string | 500 raw characters | FEEDBACK_MAIN_TEXT_INVALID |
| Each `strengths` item | Non-empty string; zero items allowed | 1500 raw characters/item; 0–4 items | FEEDBACK_STRENGTH_INVALID |
| Each `improvements` item | Non-empty string; zero items allowed | 1500 raw characters/item; 0–4 items | FEEDBACK_IMPROVEMENT_INVALID |
| Criterion `what_was_good` | Required non-empty string | 500 trimmed characters | FEEDBACK_WHAT_WAS_GOOD_INVALID |
| Criterion `issue` | Non-empty string or JSON null | 500 trimmed characters | FEEDBACK_ISSUE_TEXT_INVALID |
| Criterion `evidence_from_student_answer` | Non-empty exact transcript substring or JSON null when allowed | 250 trimmed characters | FEEDBACK_EVIDENCE_TEXT_INVALID |
| Criterion `correction` | Non-empty string or JSON null | 500 trimmed characters | FEEDBACK_CORRECTION_TEXT_INVALID |
| Criterion `explanation` | Required non-empty string | 500 trimmed characters | FEEDBACK_EXPLANATION_INVALID |
| Criterion `improved_example` | Non-empty string or JSON null | 500 trimmed characters | FEEDBACK_IMPROVED_EXAMPLE_TEXT_INVALID |
| Criterion `practice_tip` | Required non-empty string | 500 trimmed characters | FEEDBACK_PRACTICE_TIP_INVALID |
| `improved_version` | Required non-empty string, including when missing/null | 900 trimmed characters | FEEDBACK_IMPROVED_VERSION_TEXT_INVALID |

The generic **1500 raw-character ceiling** still applies before trimming at every text helper call. Empty/whitespace-only strings, invalid types and this generic overflow are field-specific failures for Speaking semantic evaluation. Speaking-specific feedback/criterion/model-answer overflows now also produce the matching fixed text exception rather than a generic length/example reason, without accepting any previously invalid value.

Evidence retains its existing separate grounding rule: a nonempty string of 251–1500 raw characters, or a nonmatching fragment, still fails as `FEEDBACK_QUOTE_INVALID` after text validation. Null evidence on a genuine issue still fails the existing grounded-correction relationship check. Invalid list containers or too many items retain their existing list/length failure reasons; the strength/improvement text categories identify malformed **items**, not list shape. No item is silently dropped.

## Exception and diagnostic design

`SpeakingFeedbackTextInvalid(ValueError)` stores only one allowlisted category plus the fixed existing message `Invalid corrective feedback text.` Unknown category inputs become the safe aggregate `FEEDBACK_TEXT_INVALID`; no rejected value is retained in custom fields. The shared helper raises this type only when both `speaking` and `semantic_speaking` are true. Writing and the legacy parser mode retain their former generic errors, optional model-answer behavior and validation logic.

For the current Speaking evaluator, a missing/null model answer now receives the typed failure in the shared parser. It was already forbidden by the Speaking wrapper, so this changes failure location/category, not successful input acceptance. There is no empty-string-to-null conversion, fuzzy quote matching, malformed-item filtering, type coercion or weaker bound.

`evaluation_diagnostics.failure()` recognizes the eleven fixed text categories at FEEDBACK_PARSE, alongside the existing score categories. The existing allowlisted category field is reused; no free-form metadata fields were added. No text, quote, transcript, prompt, provider response, criterion content, user/session/material identifiers, credentials or exception bodies are emitted. The public evaluation error remains the same safe aggregate 422; internal category names are not added to the Student response.

## Provider schema and attempt-two repair

The evaluator's descriptive JSON schema and system contract now require:

- `feedback`: non-empty string <=500 characters.
- `strengths` and `improvements`: JSON arrays of 0–4 non-empty strings <=1500 characters each. No supported items means `[]`, **never `[""]`**, null or a string. Honest empty arrays do not require fabricated praise/issues.
- `what_was_good`, `explanation`, `practice_tip`: useful required non-empty strings <=500 characters, even on no-issue rows.
- Nullable criterion fields: non-empty strings or JSON null, **never `""`**. Evidence additionally follows the exact original transcript/250-character contract.
- `improved_version`: required non-empty model answer <=900 characters, never missing/null/empty.

No issue still means `issue=null`, `correction=null`, `improved_example=null`, with optional null/exact positive evidence. The provider must honestly explain acceptable language and useful practice without inventing mistakes.

On a typed FEEDBACK_PARSE text error, attempt two receives only a fixed location-specific instruction plus `TEXT_FIELDS_MUST_BE_NON_EMPTY_AND_TYPED` and the common text contract. The field-specific hints distinguish required main/criterion text, empty arrays for list items, JSON null for nullable fields and a required model answer. They are selected from a fixed local mapping by the safe exception category, not diagnostic state.

No rejected output, exception text or additional transcript copy is appended. The authoritative transcript remains in its original normal input. There are still at most two evaluator attempts; no extra provider retry loop was added. Parsing success still requires the same independent strict semantic verifier before any persistence.

## Quote, score, verifier and other-skill preservation

The exact `QUOTE_CONTRACT` and `QUOTE_REPAIR` constants remain unchanged, including `QUOTE_MUST_BE_EXACT_TRANSCRIPT_SUBSTRING`. Quote matching remains literal/case-sensitive with only the existing outer trim; corrected/paraphrased evidence is rejected. Existing quote tests pass.

The four criterion score rules, integer 0–100 validation, breakdown matching, deterministic overall computation, score repairs, rubric and no-issue/correction contract remain unchanged. The nested score parser and score/quote/no-issue constants are independently checked against the task-start ASTs. The strict verifier source is byte-identical. Existing score, verifier and Speaking S1/S2/S3/S4 tests pass.

Only these production files changed:

1. `backend/app/services/learning_review.py`: fixed text-field map/type, call-site categories and required model-answer handling gated to semantic Speaking.
2. `backend/app/services/speaking_feedback.py`: explicit text/schema contract, field-specific Speaking length failures and fixed attempt-two repair selection.
3. `backend/app/core/evaluation_diagnostics.py`: allowlisted text categories and typed-category recognition.

All **176 production files** were hashed before editing. Exactly those three changed, with zero unexpected production changes/additions/removals. Speaking generation/source/recorder/STT/authority/lifecycle/no-Resume/abandonment, Result/History/Progress, Reading, Listening generation/TTS/concurrency, frontend, Supabase, PDF access and migrations are unchanged. The shared Writing parser behavior is additionally compared with the exact pre-task implementation using representative valid/invalid cases across every text location, for both Writing and legacy Speaking modes. No Migration010 was created.

Test changes: new `test_speaking_text.py` and `speaking_text_test_support.py`; `speaking_quote_test_support.py` and `test_speaking_quote.py` recognize the exact approved text delta in historical scope/AST checks. `test_speaking_feedback_schema.py` uses a new task-local runtime identity expectation, while retaining the old score flags and earlier snapshots. The signature legitimately changes because parser/evaluator/diagnostic executable code changed; runtime identity production code itself is unchanged. Existing baselines were not overwritten. Functional quote, Listening, score and verifier tests were not rewritten.

## Offline verification

All provider/database calls mocked, with real HTTP transports blocked by the runner. TTS test defaults are set only in runner memory; no local settings files changed. Counts overlap and must not be summed.

| Check | Result |
| --- | --- |
| New field-specific text/parser/route tests | 14 passed |
| Speaking focused, including feedback parser/contract/schema, quote, score, verifier and S1–S4 | 513 passed |
| Reading focused | 179 passed |
| Listening focused, including TTS concurrency/retry | 205 passed |
| Full backend | 1,182 passed |
| Python compilation | Passed |
| git diff --check | Passed |
| Production preservation | 176 files; exactly three approved changes |
| Frontend / TypeScript / build | Not rerun: no frontend changes; not requested for this backend task |
| Real evaluation | Not executed |

The new tests exercise all eleven locations with empty, whitespace-only and invalid-type inputs; missing/null required fields; nullable nulls; empty arrays; length boundaries; exact quotes; honest no-issue rows; each field's fixed attempt-two repair followed by parser/verifier/persistence success; two invalid attempts with safe 422/no persistence; semantic rejection; disabled diagnostics; broken sinks; private sentinels and unknown-category filtering. No executed suite reported failures or skipped tests.

Evidence: `speaking-text-focused-run.txt`, `speaking-text-speaking-run.txt`, `speaking-text-reading-run.txt`, `speaking-text-listening-run.txt`, `speaking-text-backend-run.txt`, `speaking-text-compile-run.txt`, `speaking-text-diff-run.txt`, `speaking-text-preservation.json`, task-start snapshots/baseline, approved hashes and `speaking-text-identity-expected.json`.

## Remaining limits and one manual retry

The historical offending field remains unknown; a future malformed response will provide only its fixed field category. Prompt/repair alignment does not guarantee provider compliance or semantic acceptance. Invalid evidence, fabricated issues, bad scores or failed verification still fail closed. Real acceptance is pending.

**Exactly one real Retry Evaluation on the SAME existing owned transcribed session is authorized for the operator. This task performs none.** One endpoint request keeps the existing maximum of two evaluator attempts and a verifier after each parsable candidate (up to four model calls total).

1. Ensure the local backend has loaded the changes. Keep the current test Student's transcribed/failed-evaluation page open with its existing receipt. Do not refresh/leave it, regenerate, start new practice, re-record or retranscribe. If that session/receipt is no longer available, stop and report it; do not manufacture a replacement fixture.
2. From `backend/`, the existing development command can keep reloads restricted to application files; no startup code was changed:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Keep existing opt-in evaluation diagnostics enabled if safe stage/category evidence is needed. Do not share transcript, feedback, quote, provider output, payload, receipt, headers, credentials or session identifiers.
4. Click **Retry Evaluation** once. Confirm one POST `/api/ai/evaluate`, zero generation/STT POSTs and use of the existing server-authoritative transcript/receipt. Do not click again.
5. On success, confirm Result loads with the four scores and grounded feedback; original evidence remains distinct from correction, and no issue means null correction/example. Report HTTP outcome and aggregate observations only.
6. On failure, retain only fixed stage/category/attempt flags. Malformed text should now identify its fixed field category; invalid attempts must not reach verifier/persistence. Stop after this single attempt regardless of outcome. No additional provider call, live data change, migration, deployment or commit is authorized by this procedure.

SPEAKING FEEDBACK TEXT FIX COMPLETE — ONE REAL EVALUATION RETRY AUTHORIZED
