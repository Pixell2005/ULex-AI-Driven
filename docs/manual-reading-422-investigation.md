# Real Reading HTTP 422 investigation

Date: 2026-10-08. Branch: `development`. Baseline HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`.

## Verdict: STILL BLOCKED

The real request returned HTTP 422, but its request/response bodies and provider candidates were not retained. The available Uvicorn access lines contain status only. Current code discards candidate exceptions and does not record per-action attempts/rejection counts. Consequently, the **exact application code, original internal exception, actual model-call count and failing guard cannot be established from retained evidence**. Do not attribute this incident to history, semantic validation or an external outage without that evidence.

No paid provider request, generation retry, application mutation, history reset, session deletion, CEFR/material change, production-code edit, deployment, commit or push was performed. All 287 previously captured baseline source/migration/evidence files remain unchanged; branch and HEAD are preserved: [preservation evidence](manual-reading-422-preservation.json). Phase 16F.3 remains blocked by the unresolved manual acceptance failure.

## 1. Observed incident and available evidence

User observed “Could not generate exercise / Please check the information and try again” for the existing heavy-history Student, Daily Testing, Reading. Access log: OPTIONS 200; POST `/api/ai/exercise` 422. User confirmed the failed request is no longer in DevTools Network and instructed that Retry must not be used for diagnosis.

Browser automation failed to initialize because its runtime ran out of memory. The thread has no attached app terminal. No retained request/candidate trace was available in the inspected repository evidence. A read-only GET of the running backend OpenAPI schema confirmed that `action_id` UUID, `material_id`, CEFR `level`, and lowercase `skill` are required. This agrees with current local code. It does not prove which values the failed request sent.

## 2. Exact code/stage: what can and cannot be established

| Current 422 path | Response / internal condition | Provider reached? |
| --- | --- | --- |
| FastAPI/Pydantic request validation | Generic detail; missing/invalid action UUID, invalid level/skill, missing fields, malformed body | No generation call |
| Locator/PDF `ValueError` | `material_unreadable`; underlying exception discarded by route | No generation call |
| Empty extracted text | `material_insufficient` | No generation call |
| Source selection/generation/parser catches ValueError, TypeError, KeyError, IndexError or AttributeError | `generation_invalid`; original exception discarded | Depends on failure position |

`frontend/src/lib/errors.ts` maps all ordinary HTTP 422 responses to the same VALIDATION message. Therefore the observed UI does **not** distinguish these paths. A missing `action_id` is a possible scenario, not a confirmed diagnosis; current Exercise code does supply it.

The usual generation-exhaustion exception is `ValueError: No valid grounded exercise could be constructed from this material.` It maps to `generation_invalid`, but **this message is confirmed only in the offline counterexample**, not the real request. Known provider authentication/rate-limit/API errors map through RuntimeError to 502, rather than this 422. This makes a standard provider-outage error an insufficient explanation, but does not exclude malformed provider output.

Material ID validation is 400; unauthorized enrollment/profile is 403; missing Student CEFR is 409; missing material is 404. Context/recovery failure and persistence/RPC failure are 502. Final objective-set length/key/options failure is 502. These are not direct producers of the reported 422 under current code.

## 3. Read-only current material/source evidence

Inspection uses the configured test Student from the existing local test-account file, without printing credentials or signing in. **Its identity cannot be matched to the failed browser action without that action's retained request/session evidence.**

- Profile: Student, Active, B1.
- Exactly one material titled Daily Testing; deletion state `active`.
- Service-role private PDF extraction succeeds: five pages, **9,455 extracted characters**.
- One source window: **start 0, exclusive end 9,455, length 9,455**; 141 punctuation/sentence-boundary markers.
- Because length is below 12,000, `source_windows` returns the complete extracted text unchanged. No sentence/paragraph slicing occurs, regardless of action UUID.
- Text is nonempty and extraction is below the PDF text cap. It is not an empty-source or window-truncation case in the current state. Length/boundary counts alone do not prove five linguistically sound B1 question types can be produced; real candidate evidence is missing.

No PDF content, object URL or answer key is included in the report. Sanitized metadata, source hash and running request schema: [read evidence](manual-reading-422-read-evidence.json). Reader: [read-only diagnostic](manual-reading-422-read.py).

## 4. History and R-02/R-07 interaction

Current scoped Reading context for that configured Student/material:

| Measure | Actual current value |
| --- | ---: |
| Prior Reading sessions considered (limit 8) | 4 |
| Recent question texts considered (limit 40) | 8 |
| Completed scores considered (limit 8) | 3 |
| Computed within-CEFR difficulty | standard |

These are scoped context counts, not the Student's total history across every material/skill. Current history may differ from the incident if any intervening activity occurred.

History preference is the maximum similarity penalty: first five texts weight 3, next fifteen weight 1, older texts weight 0.5. Within-practice equivalent questions remain hard conflicts at similarity ≥0.82. Candidate selection minimizes history penalty without a history rejection threshold. A fully hard-valid set that repeats history is saved as a fallback and returned after at most three attempts. Thus **history alone cannot reject an already constructed hard-valid five-question set in this implementation**. It cannot compensate for missing blueprint types or hard grounding failures.

The R-07 interaction hypothesis remains **unproven for the real candidates**. The guards are separate:

| Guard | Current behavior | Real incident rejection count |
| --- | --- | --- |
| Evidence membership | Normalized source_quote in material and passage_quote in passage | UNKNOWN |
| Answer support/lexical overlap | Nonempty correct-answer content terms must occur in both quotes, using a small alias set | UNKNOWN |
| Negation | Answer/support negation presence must match | UNKNOWN |
| Numbers | Numeric tokens are content terms subject to quote support; no separate numeric diagnostic counter | UNKNOWN |
| Question relevance | Question terms must intersect support anchors; limited named-subject resolution | UNKNOWN |
| Blueprint | Valid B1 types: detail, main_idea, vocabulary, cause_effect, inference; matching difficulty; final ordered set | UNKNOWN |
| Duplicate/equivalent | Exact pool duplicates removed; selected/final questions must be distinct below similarity threshold | UNKNOWN |
| History similarity | Preference and bounded fallback; not hard invalidity | UNKNOWN for actual candidates |

Conservative lexical support can reject legitimate paraphrases outside its alias vocabulary. Broad quotes containing an unrelated negation can also interact with the polarity rule. These are reasons to inspect actual rejected candidates, **not proof that either caused this failure**. No grounding, CEFR, five-question requirement, authorization, answer-key protection, duplicate guard or call budget was weakened.

## 5. OpenAI and candidate accounting

For the **real failed browser action**:

- Whether OpenAI ran: **UNKNOWN**.
- Model calls: **UNKNOWN**. Current generator has at most three explicit calls with SDK retries disabled; request validation can fail before any call.
- Returned/retained candidates per attempt and rejection reasons: **UNKNOWN**; no retained output/counters.
- Whether any real candidate was rejected solely because of history: **UNKNOWN**; code has no such hard rejection rule, but actual candidates cannot be examined.

Do not substitute the three-call synthetic reproducer below for real provider telemetry.

## 6. action_id and persistence

The failed `action_id` is **UNKNOWN**. Its existence in the request and the exact `recover_generated_practice` result cannot be checked without manufacturing an identity; no invented failed action was queried.

Current service-role read finds **zero durable generation ledger rows** for the configured Student + Daily Testing + Reading. Four existing Reading sessions are considered; latest scoped session creation is `2026-10-05T23:37:09.829843+00:00`. These facts do not identify an exact incident session or prove the failed browser identity.

Current route reaches persistence only after generation succeeds. Migration 006 atomically writes session, questions and action in one transaction; previously verified live catalog remains the baseline. A current-code pre-persistence 422 makes no persistence call. Existing historical session/question rows must not be labeled incident orphans without correlation. **No action-specific partial/orphan finding is possible from the missing identifier**, and no old rows were deleted or repaired.

## 7. Offline reproduction and tests

[Offline discriminator](manual-reading-422-offline.py), [evidence](manual-reading-422-offline-evidence.json): **3 PASS, 0 FAIL**. It demonstrates:

1. Missing action_id produces request-validation 422, with zero database/generation calls.
2. A synthetic generator ValueError produces `generation_invalid` 422 and never invokes persistence.
3. Synthetic malformed candidate output exhausts exactly three mocked transport calls and raises the quoted generation-exhaustion exception.

An additional deterministic counterexample uses the **actual private PDF text and current scoped history**, with mocked `{}` responses. All three attempts return zero candidates and retain zero: absent questions array → `Invalid candidate count` → final generation-exhaustion ValueError. It makes zero paid calls. This verifies a possible pipeline failure using real metadata, **not reproduction of the actual provider response**. Details are explicitly marked synthetic in the read evidence.

Current offline full backend suite: **184 PASS, 0 FAIL, 0 SKIPPED**, including heavy-history, four generation skills, semantic guards and R-01–R-13 regressions. [Log](manual-reading-422-backend-run.txt). These passes do not invalidate the user's real failed acceptance.

No production fix was made, so no post-fix full-system pass is claimed. The immediately preceding Migration 007 verification recorded frontend **256 PASS / 20 files**, backend **184 PASS**, SQL **49 PASS / 0 FAIL / 1 SKIPPED** (true multi-connection contention), with TypeScript, Python compile, production build and diff checks passing. Those frontend/SQL/type/build results are **previous verification evidence**, not reruns in this investigation. Starting source/migration/evidence preservation is checked separately; current `git diff --check` is rerun.

## 8. Fix, classification and next step

**Exact fix: none.** Root cause remains unconfirmed, so changing generation rules would violate the evidence-first requirement. Neither INTERNAL FAILURE nor EXTERNAL FAILURE can be assigned to this incident yet.

An exact captured-candidate regression fixture cannot be created from unavailable candidates. The synthetic fixtures are diagnostic counterexamples only. The confirmed observability gap is that the current pipeline discards stage/rejection evidence; a future diagnostic implementation should capture sanitized action correlation, stage, model-call counts, candidate counts and fixed rejection categories without private text, answers, tokens or arbitrary exception bodies. No such production instrumentation was added in this turn.

**One manual paid Retry is not yet justified as a verified-fix acceptance test.** Another uninstrumented call could spend money and discard the same evidence. Before a separately authorized controlled retry, prepare/test bounded, privacy-safe diagnostics so one failed or successful action can be attributed. The user's instruction not to Retry remains in force.

Final decision: **STILL BLOCKED — real 422 root cause not attributable from retained evidence.** Stop; do not begin Phase 16F.3, deploy, commit or push.
