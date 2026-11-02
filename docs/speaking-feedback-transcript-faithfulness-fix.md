# Speaking feedback: transcript-faithfulness field roles

## Baseline and latest real comparison

Branch: `backup/reading-phase16f-stable`. HEAD: `258e73b`. The task starts from the existing uncommitted working tree after the score-calibration repair; all prior stabilization work is retained. No reset was performed. Task evidence starts with `feedback-faithful-baseline.json` and the two `feedback-faithful-before-*.txt` source snapshots.

Operator evidence reports successful fresh Speaking generation, recording, STT and transcript authority. The latest evaluation progressed as follows:

| Observation | Attempt 1 | Attempt 2 |
| --- | --- | --- |
| Feedback provider returned | Yes | Yes |
| Feedback parsed | Yes | Yes |
| Valid negative semantic reason | `SCORE_MISMATCH` | `SCORE_MISMATCH` |
| False checks | `transcript_faithful`, `scores_calibrated` | `transcript_faithful` only |
| Final outcome | Retry | HTTP 422; persistence not reached |

Compared with the preceding real run, attempt two no longer failed `FEEDBACK_CRITERIA_MISSING`, and `scores_calibrated` was no longer false. This is concrete evidence of structural/calibration progress in that sample, not proof of universally correct scores. The remaining reported rejection concerns transcript faithfulness. Score calibration was deliberately left unchanged.

No real transcript, source text, proposed feedback or verifier body was inspected or reconstructed. The exact private claim that caused the remaining failure is unknown. No real provider call, evaluation, live database mutation, migration, reset, commit, push or deployment was performed.

## Policy and parser audit

The existing feedback policy broadly asked the verifier to check **all** feedback, strengths, issues, corrections, tips, scores and examples against the transcript/task/source. It separately distinguished the improved answer as a model example rather than something the Student said, accepting paraphrases and harmless elaboration.

That model-answer exception was useful but incomplete: the policy had no explicit attribution-based definition of `transcript_faithful` and did not clearly apply the distinction to corrected forms, explanations, criterion examples or practice tips. This supports a genuine contract ambiguity between actual-performance claims and prospective guidance. It does **not** prove that the real verifier falsely rejected an otherwise faithful response; an actual unsupported Student claim remains possible.

The existing parser already reflects the intended distinction. With `semantic_speaking=True`, it requires exact Student evidence and grounded issue/correction fields but bypasses the older lexical correction/full-answer equality checks. It accepts generated model wording under the semantic verifier's responsibility. It still enforces no-issue nulls, text/score structure and acoustic prohibitions. Therefore no parser or persistence change was needed.

The repair resolves this documented ambiguity rather than guessing a private rejected sentence or weakening the verifier.

## Precise definition of transcript_faithful

**Every statement claiming something about the Student's actual response must be supported by the authoritative server transcript.** This includes claims anywhere in the feedback object, not merely in selected field names:

- Current-performance descriptions, strengths and positive criterion observations.
- Claimed errors and claims that the Student used a word, structure or idea.
- Exact original evidence and the original side of corrections.
- Characterizations of what the Student answered or failed to answer.
- Any such attribution embedded inside an explanation, model example or practice tip.

Evidence quotations remain exact original substrings under the unchanged local quote contract. Other faithful characterizations may be semantically supported without being verbatim quotes; this clarification does not introduce lexical matching for all feedback.

Positive statements remain Student-response claims. Varied vocabulary, sequencing, completeness or other strengths must be observable rather than invented to fill required fields. Modest accurate observations are appropriate when little strength is demonstrated; supported positive-only criteria remain valid.

An omission may be claimed **only if the actual public task explicitly requires that component and the transcript genuinely lacks it**. A richer model answer alone does not establish a Student omission.

## Student claims versus generated guidance

| Role | Transcript-faithfulness responsibility | Other responsibilities remain |
| --- | --- | --- |
| Feedback/strengths/what_was_good/issues about current performance | Supported by actual response; no invented achievements, errors or omissions | Praise, calibration, context and other existing checks |
| Original evidence/original side of correction | Exact original evidence and faithful attribution | Existing quote/issue rules |
| Corrected form and explanation | Need not have been spoken; any embedded Student attribution must still be faithful | Real grounded issue; correct edit and explanation |
| Criterion improved_example | Newly worded guidance is allowed, not an original Student quote | Same real correction; existing no-issue rule |
| improved_version/model answer | May demonstrate corrected grammar, clearer organization, CEFR-appropriate elaboration or another relevant reason/example | Relevant/consistent with task and trusted context; no invented source facts |
| practice_tip | Prospective advice need not appear in transcript | Follows a real observed weakness or explicit productive task goal; no unrelated coaching |

There is **no field-wide exemption**. A tip claiming “because you used…” or an explanation asserting what the Student said must still be supported, even when the rest is prospective guidance. Generated wording must never be presented as an original Student quote or achievement.

## Small production repair

Exactly two production files changed:

1. `backend/app/services/speaking_semantics.py`: added `FEEDBACK_FIELD_ROLE_CONTRACT` and appended it to the system instruction **only for feedback verification**.
2. `backend/app/services/speaking_feedback.py`: the existing `TRANSCRIPT_FAITHFUL_REPAIR` now uses the same shared field-role contract, retaining its fixed marker and prohibition on rewriting acceptable language/inventing praise to justify scores.

One shared string keeps verifier and retry wording aligned. No rejected feedback, transcript or private dynamic content is appended. Primary evaluator schema/prompt code, retry selection logic and other repairs remain unchanged. The same fixed score-calibration repair is still selected under the existing mechanism; this task does not change when score calibration runs or prescribe a score range.

All twelve feedback checks remain separate and mandatory. The role contract explicitly preserves real corrections, matched explanations, source-fact support, praise support, no invented errors, no acoustic claims, relevant/consistent model guidance, CEFR suitability, score calibration and English suitability. `transcript_faithful` is never set automatically true.

`FEEDBACK_CHECKS`, `REASONS`, response schema, `verdict()` and fixed accepted/rejected rules are unchanged. `SCORE_MISMATCH` with only `transcript_faithful=false` remains a valid negative verdict; no reason/check correspondence was imposed. The false-check list remains the detailed diagnostic evidence.

## Preservation

`SCORES_MUST_MATCH_OBSERVED_TRANSCRIPT_PERFORMANCE` / `SCORE_CALIBRATION_REPAIR` is AST-identical to baseline. Score bands, integer/range rules, row/breakdown matching, weighting and authoritative overall formula are unchanged. The exact-four-criterion semantic retry, quote/text/no-issue contracts and functional fixed-verdict handoff remain intact.

All feedback evaluator functions, including `parse()`, `_semantic_repair()` and `evaluate()`, are AST-identical. In the semantic module, removing only the new role constant and exact feedback-only append hook reproduces the entire baseline AST. All verdict/transport/gating code and generation policy therefore remain unchanged. A direct before/after test confirms task-verifier requests and results are identical.

Two evaluator attempts remain the maximum, with verifier calls only after parsed candidates. No third attempt, SDK retry, timeout or output-token increase was added. Two genuine semantic failures still produce safe HTTP 422 without persistence; a valid second response still needs independent verifier acceptance before persistence.

The 177-file production comparison found only the intended two-file change; the other **175 are byte-identical**. Shared parser/persistence, generation/source viability/SELF_CONTAINED policy/retry planner, start-new/no-Resume/abandonment, recording/media/STT/transcript receipt/authority, saved review/Result/History/Progress, Writing, Reading, Listening/TTS, frontend, Supabase/Auth/PDF and migrations are untouched.

The existing runtime identity snapshot remains unchanged because its tracked evaluator/parser code objects did not change. That snapshot alone does not establish that new module-level policy strings are loaded; the backend must reload the updated modules for the controlled retry.

Evidence: `feedback-faithful-preservation.json`, `feedback-faithful-production.patch`, task baseline/source snapshots and approved hashes. Earlier snapshots/manifests were not overwritten.

## Offline tests and privacy

The new synthetic tests cover:

- A real grammar issue with exact original evidence, corrected wording and explanations not present in the transcript.
- A model answer with legitimate new, relevant wording and a prospective task-related tip.
- Unsupported vocabulary praise, an unrequired omission and false Student attribution embedded in guidance remaining rejected.
- A genuinely absent required task component being compatible with faithful feedback.
- Correction/explanation/model/source checks still rejecting independently even when transcript faithfulness is true.
- The exact latest shape: `SCORE_MISMATCH` with only `transcript_faithful=false`, still negative/422 after two failures.
- A valid second candidate requiring verifier acceptance, and shared retry wording without private dynamic content.
- Supported positive-only feedback and unchanged local acoustic rejection.
- Exact score-calibration, four-row, function/constant, task-verifier, runtime-identity and production preservation.

These use **mocked semantic verdicts** plus prompt-contract assertions and real strict parser/verifier gates. They verify that the intended role policy is sent and that the backend consumes verdicts conservatively; they do not independently demonstrate live-model linguistic judgment. No real Student text was added to fixtures. The runner blocks actual synchronous/asynchronous httpx transport, with providers/database access mocked.

| Check | Final result |
| --- | --- |
| New field-role contract tests | 14 passed |
| Speaking feedback-focused | 61 passed |
| Speaking semantic-verifier-focused | 71 passed |
| Speaking score-focused | 35 passed |
| Speaking quote-focused | 19 passed |
| Speaking evaluation-focused | 11 passed |
| Speaking repeat-generation | 13 passed |
| Full Speaking focused | 569 passed |
| Writing focused | 91 passed |
| Reading focused | 179 passed |
| Listening focused | 205 passed |
| Full backend | 1,322 passed |
| Python compile | Passed |
| git diff --check | Passed; existing line-ending warnings only |
| Production preservation hashes | Passed: intended two files only |
| Frontend / TypeScript / production build | Not rerun: frozen and not requested |
| Real provider / live mutation | Not performed |

Focused totals overlap the full suite and must not be summed. Logs and artifacts use the `feedback-faithful-` prefix: focused-final, feedback, verifier, score, quote, evaluation, repeat, Speaking, Writing, Reading, Listening, backend, compile and diff logs; preservation JSON/patch; original sources and approved hashes.

Added `test_speaking_transcript_faithfulness.py` and `feedback_faithful_test_support.py`. Historical preservation/prompt comparisons were narrowly adapted in `feedback_calibration_test_support.py`, `test_speaking_score_calibration.py`, `test_speaking_feedback_verdict_diagnostics.py`, `test_speaking_repeat.py` and `test_speaking_verifier_hardening.py`. Source normalization requires exact approved current/baseline hashes. Prompt normalization removes only the exact authorized field-role suffix; all other provider fields and verdict outcomes remain compared. No functional rejection expectation was relaxed.

## Limits and one controlled manual retry

The remaining real rejected claim is still unknown, and live acceptance is unverified. The policy audit supports an ambiguity but cannot prove it caused the actual rejection. Genuine unsupported claims must continue failing; the model may also still misinterpret the clarified policy. No acceptance is forced and no private adjudication was performed. The real trace's score/structure progress is specific to that attempt, not a global guarantee. Listening TTS remains outside this task.

All final offline suites passed with no failures or skips. Exactly **ONE Retry Evaluation** on the **same existing owned/transcribed Speaking session** is authorized for the operator. None was performed here. No generation, recording or transcription is required or authorized by this procedure.

1. Ensure the backend has loaded the updated policy modules, with existing safe development/test evaluation diagnostics if metadata is needed. Preserve the existing session, server transcript and receipt. Do not generate, start new practice, record again, retranscribe or alter the transcript. If the same retry UI/session is unavailable, stop and report that rather than create a fixture.
2. If a restart is needed, use the existing command from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 0.0.0.0 `
  --port 8000 `
  --reload `
  --reload-dir app
```

3. Click **Retry Evaluation** once. Confirm one POST `/api/ai/evaluate` for the same owned/transcribed session and no generation/transcription request. Do not click again. At most the existing two evaluator/verifier pairs may run.
4. On success, confirm HTTP 200, normal Result loading, four unique criterion rows, matching integer scores and normal server-computed total. Review that actual-performance claims are supported while generated guidance is clearly presented as guidance. Share aggregate observations only.
5. On failure, retain only safe attempt/stage/category flags, fixed verifier reason/check names, parse/verifier status, persistence flag and HTTP outcome. Do not infer a specific unsupported sentence from the enum alone. Do not share transcript, feedback/source/task text, evidence, correction/example, provider body, identifiers, credentials, headers, exception messages or reasoning.
6. Stop after this one evaluation submission regardless of outcome. No additional retry, generation, recording, transcription, fixture mutation, migration, deployment, commit, push or further score changes are included.

SPEAKING FEEDBACK TRANSCRIPT FAITHFULNESS FIX COMPLETE — ONE REAL EVALUATION RETRY AUTHORIZED
