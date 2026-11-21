# Real Reading 422: generation contract and grounding fix

Date: 2026-10-09. Branch `development`; HEAD remains `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`.

## FIXED — READY FOR ONE MANUAL READING RETEST

The confirmed internal failure mechanism has been addressed with a consistent evidence contract, clause-scoped support checks and precise missing-type top-ups. Offline regression and adversarial tests pass. **Real provider acceptance remains to be verified by exactly one user-controlled retest.** No paid OpenAI/TTS/Whisper request, live application write, history reset, CEFR/material change, deployment, commit, push or Phase 16F.3 work occurred in this turn.

## Real trace and confirmed failure

The user supplied the captured diagnostic summary for Daily Testing, Reading, B1: HTTP 422, `generation_invalid`. Extraction/window: 9,455 characters, `[0,9455)`. Context: four scoped sessions, eight question texts, three completed scores, standard difficulty. Three provider calls all returned successfully. Action recovery was checked, no durable result was found, and persistence was never reached.

| Attempt | Returned | Individually valid | Retained | Candidate rejections | Selection |
| --- | ---: | ---: | ---: | --- | --- |
| 1 | 10 | 2 | 2 | answer support 3; passage membership 3; negation 1; source membership 1 | missing blueprint |
| 2 | 4 | 0 | 2 | answer support 4 | missing blueprint |
| 3 | 5 | 1 | 3 | passage membership 2; answer support 1; relevance 1 | missing blueprint |

Total: **19 returned, 3 hard-valid, 16 rejected**. Categories: `ANSWER_NOT_SUPPORTED=8`, `EVIDENCE_NOT_IN_PASSAGE=5`, `NEGATION_MISMATCH=1`, `EVIDENCE_NOT_IN_SOURCE=1`, `QUESTION_NOT_RELEVANT=1`. Three valid candidates could not complete all five B1 types.

This confirms candidate-pool starvation before persistence, rather than provider transport outage, unreadable source or database failure. **History is not the blocker:** no hard-valid five-question set reached the history-preference decision; similarity counters were zero. Zero alone does not prove that hypothetical unselected candidates differ from history. The decisive evidence is hard validation and blueprint completion failing before the history fallback can run. No history rule was changed.

The trace does not retain candidate wording. It therefore cannot prove that every rejection was a false positive or identify the exact synonym/proposition behind each rejected candidate. This fix does not pretend to recover those private responses.

## Code-proven contract problems

The earlier prompt already demanded verbatim quotes and support in both quotes; it did **not** authorize missing passage evidence. The mismatch was in how the contract was operationalized:

1. The base system prompt always requested **ten candidates across every blueprint type**, while the appended top-up asked for missing types. After retaining detail/main_idea, the authoritative system request still asked for those completed types again. Missing-type redundancy was not consistently scoped.
2. The model could generate a replacement passage during top-up. The service evaluated different passages separately, so valid new candidates could not join the retained pool. New questions could also cite source wording absent from the actual displayed passage. The five observed passage-membership failures are genuine contract violations; the trace does not identify whether each was source-copying, paraphrasing or another cause.
3. Answer support required token-set containment with a very small alias vocabulary. For example, `walked` versus `walks`, or `gardens` versus `garden`, failed despite ordinary grammatical equivalence. This is a demonstrable validator limitation, not evidence that those exact words appeared in the incident.
4. Polarity compared negation anywhere in the complete support quote. A blue-bag answer could fail because a different clause said that a red umbrella was not carried. Conversely, only passage polarity was checked; source-side contradictions needed explicit protection too.

The confirmed internal reliability issue is this generation/evidence/validation/top-up interaction. We strengthen the model contract first and repair only bounded grammatical/polarity handling; invalid source or passage evidence is still rejected.

## Exact implementation changes

Existing files edited in this turn:

- `backend/app/services/openai_service.py`: objective schema/prompt, requested-type scope, retained passage/instruction authority, empty-pool anchor handling.
- `backend/app/services/exercise_design.py`: requested-type validation, optional internal answer-support validation/preservation, explicit vocabulary target checking.
- `backend/app/services/grounding.py`: closed grammatical normalization, atomic clause support, source and passage polarity, topic/entity safeguards.

New test: `backend/tests/test_reading_contract_fix.py`.

New report/check artifacts: this report, `docs/manual-reading-422-fix-checks.py`, generated backend/SQL/evidence-redirection helpers and `manual-reading-422-fix-*-run.txt`, `*-evidence.json`, `*-checks.json`, `*-expected-catalog.json`. Prior diagnostic/investigation evidence files were preserved.

No endpoint authorization, frontend production code, database migration or diagnostic implementation was edited by this fix.

### ANSWER_NOT_SUPPORTED remediation

The objective prompt now asks for short focused quotes supporting the **same atomic proposition**, aligned key factual wording, the same entity/number, and concise `evidence.answer_support`. It instructs the model to prefer checkable wording over unnecessary synonym transformation.

The validator normalizes casing/punctuation/articles as before, adds a finite list of ordinary inflections, normalizes possessives and contracted negation, and retains the existing bounded synonym aliases. It does not stem arbitrary names, guess new synonyms, use embeddings or make another model call. Productive feedback's existing `terms()` semantics remain unchanged.

Answer facts must be present in one relevant clause of **both** quotes. A number, entity or negation cannot be borrowed from an unrelated clause. Named entities in the question must match the supported topic or the existing bounded pronoun antecedent logic. Unsupported factual answers, new entities and numeric contradictions remain invalid.

`answer_support` is a required **model prompt field**, not a substitute for evidence. When present, it is checked as bounded nonempty text and retained internally. Legacy candidate fixtures without it remain parse-compatible; no unsupported answer is accepted based on its explanation. It is neither persisted as an answer key nor returned to the browser nor logged in diagnostics.

### EVIDENCE_NOT_IN_PASSAGE remediation

The prompt now explicitly distinguishes selected-source quote membership from displayed passage/script membership. It tells the model to build the passage first, include every tested fact, and quote that actual passage rather than unused PDF wording.

During a missing-type top-up, the **server's retained validated passage and instruction are authoritative**. Any provider replacement is ignored for validation; new evidence must belong to the retained displayed passage. Thus a response cannot pass because its newly invented passage contains an answer omitted from the Student's actual passage. Source membership is independently enforced. If the initial retained passage cannot support enough types, the bounded generation may still fail safely.

Explicitly named vocabulary targets are checked for literal occurrence in the passage/script. Legacy implicit vocabulary prompts remain supported. The model is instructed to use evidence connecting cause/effect and to infer only direct implications, without outside knowledge.

### Negation scope

Polarity is checked on the relevant atomic clause in **both source and passage quotes**, rather than on an entire multi-fact quote. Sentence/conjunction boundaries separate unrelated clauses. An explicitly different named subject can be excluded when the question's subject is identifiable; unnamed/pronoun clauses are retained conservatively because they might refer to the same subject.

Unrelated negative facts no longer automatically invalidate a supported positive fact. Actual negation, contracted negation and ambiguous opposing statements about the same fact still reject. Numeric tokens remain literal; no arbitrary number/synonym conversion was added.

### Blueprint completion

Missing types are computed from retained validated candidates before every attempt. A partial pool triggers an objective request for **only those missing types**, with exactly two candidate alternatives per requested type (maximum ten overall). The validator also rejects responses supplying other types during such a top-up.

Example: retained detail/main_idea → only vocabulary/cause_effect/inference requested, six candidates. If only inference is missing, the final call requests two inference candidates. Incoming candidates are checked against the retained passage and joined to the existing pool. Retained hard-valid candidates are not regenerated or discarded.

When all types exist but history preference or within-set equivalence requires alternatives, the existing bounded variety/fallback path remains available. The total call budget remains **≤3**, SDK retries stay disabled, and final selection still requires five mutually distinct questions in CEFR blueprint order. An empty prior pool no longer leaves a stale passage anchor that prevents accumulation from a later usable pool.

## Safety rules preserved

- Both source and passage evidence membership, with supported factual answers.
- Four distinct options; integer correct_index in 0–3.
- Exactly five required objective questions with the assigned CEFR blueprint/difficulty.
- Within-practice exact/equivalent question rejection.
- JWT/profile/material authorization and backend-owned CEFR.
- Answer-key privacy and private PDF extraction.
- Durable action recovery and atomic persistence; no separate REST inserts.
- Immutable completed history, bounded history preference/fallback, three-call limit.
- Privacy-safe development/test diagnostics and sanitized normal UI.

## Exact offline reproducer

Run from `backend`:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -p test_reading_contract_fix.py
```

**12 tests pass**, included in the full backend total. These are representative synthetic candidate structures based on the real aggregate distribution, not captured private candidate text.

`test_real_rejection_distribution_still_rejects_unsupported_candidates` supplies 10 / 4 / 5 candidates with exactly the reported per-attempt rejection categories, parsed counts 2 / 0 / 1 and retained counts 2 / 2 / 3. It still fails safely: the fix does not turn genuinely unsupported candidates into valid questions.

`test_corrected_missing_type_contract_finishes_on_third_attempt` keeps the same first two attempted pools (2 / 0 valid), then models six properly grounded alternatives for the three missing types. The reusable pool grows 2 / 2 / 8 and selects **exactly five distinct B1 questions** within three mocked calls. Tests inspect both later prompts to ensure only the missing types are requested and the retained passage stays unchanged.

Additional cases cover grammatical equivalence versus unsupported synonyms/facts; unrelated versus actual/contracted negation; contradictory number/entity borrowing; both quote-membership directions; supported cause/effect and direct inference; absent vocabulary target; a single missing-type request; authoritative top-up passage rejecting newly introduced facts; and Listening using the same contract.

## Diagnostics preserved

Existing development/test tracing remains active and metadata-only. Its 13 tests still pass, including private-content exclusion, exact candidate accounting, bounded provider calls, fallback distinction, persistence and normal response parity. The new answer-support text is not logged. No diagnostics are exposed as UI internals.

Output: `backend/.diagnostics/generation.jsonl` (ignored, rotating 64 KiB with three backups). Correlate the next response's `X-ULex-Request-ID` and action_id with one trace line. Counts from mocked tests are not real provider telemetry.

## Final checks

| Check | PASS | FAIL | SKIPPED |
| --- | ---: | ---: | ---: |
| New Reading contract/grounding regressions (included below) | 12 | 0 | 0 |
| Full backend, including 13 diagnostics, four skills and R-01–R-13 | 209 | 0 | 0 |
| Full frontend, 20 files | 256 | 0 | 0 |
| Isolated SQL, migrations 001–007 | 49 | 0 | 1 |
| TypeScript | PASS | — | — |
| Python compile, app/tests | PASS | — | — |
| Production build | PASS | — | — |
| `git diff --check` | PASS | — | — |

SQL skip: true simultaneous multi-connection contention; PGlite is single-connection. Existing build chunk-size and line-ending warnings are non-blocking. No live SQL was applied. The SQL evidence inherits an older method description mentioning 001–005; the executed wrapper/results include 006 and 007.

Evidence: [check exits](manual-reading-422-fix-checks.json), [backend](manual-reading-422-fix-backend-run.txt), [frontend](manual-reading-422-fix-frontend-run.txt), [SQL](manual-reading-422-fix-sql-run.txt), [TypeScript](manual-reading-422-fix-typescript-run.txt), [compile](manual-reading-422-fix-compile-run.txt), [build](manual-reading-422-fix-build-run.txt), [diff](manual-reading-422-fix-diff-run.txt).

## Remaining limits and exactly one manual retest

These conservative lexical/clause checks are not a complete semantic entailment engine. They can reject unfamiliar legitimate paraphrases, complex coordination, implicit vocabulary prompts or difficult pronoun references. They do not prove every cause/effect or inference relationship logically; the prompt contract and directly supported wording reduce that risk. Arbitrary synonym guessing is intentionally unavailable. A passage containing too little usable evidence can still fail after three calls. Real provider wording/quality has not been tested in this turn.

**Exactly one paid manual Reading retest is justified** to verify the corrected contract against the same real stress fixture:

1. Wait for local backend reload to complete; keep development/test diagnostics enabled. Keep the same Student, Daily Testing, Reading, CEFR and history.
2. Open DevTools Network with Preserve log before the action.
3. Click the existing Retry **once**, then wait. Do not refresh, open multiple practice tabs or repeat the click. One browser action may make up to three bounded paid model calls.
4. Save HTTP status, safe response/payload and only the `X-ULex-Request-ID` response-header value; never share Authorization/cookies/tokens.
5. Match that request_id/action_id in the local diagnostic JSON line. On success, confirm five questions and saved session; on failure, provide the correlated metadata and stop rather than pay for repeated retries.

The assistant has not performed that retest. Final verdict: **FIXED — READY FOR ONE MANUAL READING RETEST**, with real acceptance pending. Stop; do not begin Phase 16F.3, commit, push or deploy.
