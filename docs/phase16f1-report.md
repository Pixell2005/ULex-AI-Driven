# ULex Phase 16F.1 — Personalized multi-question exercises

Completed 2026-10-06 (Asia/Jakarta) on **development**, starting clean at `f1d71eef9c0fa08bedaaac4bb91d0b692be4d0cb`. Main remains `43f380eeec8c6fededc83222d1a32a6ec1649c18`. Changes are uncommitted for review. No deployment, push, merge, live generation/evaluation write, rotation, invitation, schema/policy change or Phase 16F.2/17 work.

## Audit before implementation

The prior OpenAI service returned one flat ExerciseData with one question/options/correct_index. The AI route wrote question_count=1 and one question_index=0 row. The evaluator fetched index 0 and parsed a single option from answer. Exercise hardcoded totalQuestions=1, rendered flat fields and submitted answers[0]; its answers map and currentQ state already existed. Listening returned script, sent it to text TTS and rendered it below the player. GeneratePractice's guarded Start and identity/action-keyed promise registry already handled StrictMode/remounts/retry. Result consumes aggregate evaluation fields; History and PracticeDetail consume the session score/feedback, not browser question rows.

The existing schema has a one-to-many session/question FK with cascade rollback, unique (session_id,question_index), options JSON, integer correct_index, reading_passage text, and session answers JSON/question_count. **No migration 006 is required or added.** Migrations 001–005, RLS, Storage, JWT/role guards, recommendation/registration architecture and Edge Functions remain unchanged.

## Reading and Listening

Each new Reading practice has one passage and exactly five MCQs, four distinct options each, indexes **0..4**. Each Listening practice has one private script, exactly five MCQs and one audio source playable repeatedly. The backend creates **one practice_session**, then inserts all five exercise_questions in **one PostgREST batch transaction**, confirming returned positions/session identities. question_count=5. Batch failure triggers the existing session-delete/cascade rollback; session creation and batch are two REST transactions, not a newly invented cross-request atomic transaction. A rollback/network failure can still leave an unfinished session; no failed write returns successful generation.

Writing/Speaking keep one task and one stored prompt row. Their existing text/Whisper transcript evaluation, feedback, strengths, improvements and breakdown remain intact. Speaking assessment is still transcript-only; pronunciation/accent scoring was not added.

Reading keeps its passage card. Both objective skills reuse the question/options card with **Question N of 5**, Next/Previous, retained selections and one final Submit Practice. Next requires a selected option; final submission requires every question. An immediate ref prevents double-click evaluation submissions. Failed evaluation can retry against the same existing session. Option choices are frozen while submitting.

### Listening transcript protection

**PASS:** the script is not returned by exercise generation and is not rendered in DOM, attributes, accessible question labels or debug UI. Listening receives neutral instructions, passage=null, script=null, five safe questions and session_id. The script is stored only in private exercise_questions.reading_passage, using the existing text column. Internal evidence is separate transient validation metadata and is not sent to the browser.

Exercise calls authenticated **POST /api/ai/tts/session/{session_id}**, which verifies Active profile, session ownership (existing Admin inspection exception), Listening skill and stored source before TTS. It returns MP3 bytes only. Frontend playback uses a Blob URL and supports replay without one-play limits. The existing generic text TTS endpoint remains compatible for other callers; Exercise no longer uses it. Legacy Listening rows lacking a stored script fail safely with 422 on this new audio endpoint; no historical data was invented/backfilled. Existing one-question objective sessions remain evaluable.

## Personalization, adaptation and variation

Authenticated JWT identity determines the profile, history scope and new session owner. Browser Student IDs are ignored. For Students, **profiles.cefr_level is authoritative**, regardless of requested level; an absent/unrecognized assigned level returns 409 before AI/persistence. Existing authorized Teacher/Admin previews may use the requested level when their profile has no CEFR. No profile CEFR is promoted/demoted automatically.

History is server-only and scoped to **user + material + skill**. It loads the newest **eight sessions**, including unfinished sessions to avoid repeating an already generated question; it retrieves at most **40 question texts** from those session IDs. Separately it loads up to eight completed scores using **score not.is.null**, preserving real zero. Ordered queries use created_at descending with a stable ID tie-breaker. No global cross-Student exclusion list, embeddings or vector database.

Within the same CEFR, completed-score average **<50 = supported**, **50–<80 = standard**, **>=80 = stretch**; no completed scores = standard. Prompts explicitly define scaffolding versus harder reasoning/distractors inside the existing level. History text passed to the model is capped at 1,000 characters per item; source is capped at 12,000 characters and output at 3,000 tokens. The generated passage/script is limited to 3,000 characters. Only recent own content/performance is included; identity, credentials and private answer keys are not sent as personalization context.

| CEFR | Difficulty instructions | Ordered five-question blueprint |
|---|---|---|
| A1/A2 | Concrete/common vocabulary, simple sentences, explicit facts, sequence/purpose; no advanced inference | detail, main_idea, vocabulary, sequence, purpose |
| B1 | Connected text, contextual vocabulary, simple cause/effect, moderate inference | detail, main_idea, vocabulary, cause_effect, inference |
| B2 | Complex text, plausible distractors, implied meaning, stronger inference | detail, main_idea, vocabulary, purpose, inference |
| C1/C2 | Nuanced/dense language, subtle distinctions, author purpose and higher-order implications | interpretation, main_idea, vocabulary, purpose, implication |

Prompts require different source aspects, varied wording/type/reasoning, and explicit **DO NOT REPEAT / DO NOT CLOSELY PARAPHRASE** exclusions. Each request/attempt gets a variation seed. Writing/Speaking use these same CEFR/history/performance instructions to produce one fresh material-based task. Creative variation is constrained to source-supported facts.

### Duplicate guard and bounded retry

Normalization case-folds/lowercases words, removes punctuation and collapses whitespace. Similarity is the maximum of character SequenceMatcher ratio and content-token Jaccard overlap; common question/function words are excluded and a small inflection normalization recognizes examples such as carried/carries → carry. Threshold **0.82** rejects obvious close duplicates. Questions are compared both within the proposed set and against recent history. This is a lightweight lexical guard, not a claim of exhaustive semantic paraphrase detection.

At most **three model calls** occur before any persistence. Invalid structure/evidence/blueprint, within-set duplicates and exact recent repeats are retried. Exact normalized recent repeats are never accepted. If all attempts are valid, grounded and internally distinct but too similar to history, the least-similar **non-identical** candidate may be accepted for a limited source, as requested. If none qualifies, generation returns an honest error without creating a session. No infinite retry, invented source facts or new persistent level system.

## Grounding and API security

Model data includes internal question_type, difficulty, correct_index and evidence source_quote/passage_quote. Validation requires exactly five indexed MCQs, four distinct options, a valid integer key, correct ordered CEFR blueprint and the selected difficulty band. Each question must quote support that exists in the provided PDF excerpt and passage/script. Productive tasks require a source quote. Missing/non-object response, punctuation-only evidence, unsupported quotations and duplicate options/questions are rejected.

Evidence and type/difficulty metadata are used internally, then discarded rather than adding decorative schema fields. Keys are persisted only server-side. Safe response questions expose **question_index/question/options**; no keys, evidence or Listening transcript. Reading exposes its passage; productive tasks preserve the flat prompt contract. Quote presence and instructions improve grounding, but cannot prove every model semantic inference or correct-option rationale; live pedagogical quality review is explicitly not manufactured from mocked output. The 12,000-character source window also limits how far repeated practice can explore a long PDF.

**Correct-index regression PASS:** fresh isolated PostgreSQL fixtures contain five keys. Anon, Student, Teacher and Admin browser roles all see zero question/key rows; trusted owner/backend still sees five. No frontend exercise_questions query was added. Existing real JWT/cross-class/private Storage/proof/gating/privileged regressions pass. Edge and migration sources are untouched; their Phase 16E.3 deployed-source verification remains prior evidence, not a new deployment test.

## Multi-question evaluation

Reading/Listening load every stored question ordered by question_index, after ownership verification. The client sends selections keyed by canonical index strings, e.g. {"0":0,"1":1,"2":2,"3":0,"4":3}. Required keys must match stored positions exactly; missing, extra, noncanonical, duplicate JSON keys, noninteger/bool/negative/out-of-range selections are rejected before update. Inconsistent stored count/index/key/options fail safely. Client answer keys/scores are never used.

Score = rounded **correct_count / total * 100**; all new five-question scores are exact multiples of 20. **4/5=80**, all wrong=0. Validated answers, aggregate score/feedback, comprehension breakdown and duration are saved on the **same owned practice_session**, with confirmed returned identity. Writing text and Speaking transcript requests retain their formats and rubric evaluations. Result/History/Progress/PracticeDetail compatibility uses these existing aggregate fields, with zero completed and NULL unfinished semantics preserved.

## Tests and current evidence

| Execution | PASS | FAIL | SKIPPED |
|---|---:|---:|---:|
| Full frontend, 14 files | **162** | **0** | **0** |
| New actual multi-question component tests (subset) | **7** | 0 | 0 |
| Existing actual StrictMode/remount/retry/stale-response tests (subset) | **6** | 0 | 0 |
| New authenticated session-audio client tests (subset) | **3** | 0 | 0 |
| Full available backend unittest suite | **94** | **0** | **0** |
| New generation/history/evaluation/audio/batch tests (subset) | **25** | 0 | 0 |
| Isolated PostgreSQL migrations 001–005 | **29** | **0** | **1** |
| Fresh real private PDF extraction | **3** | **0** | **0** |

Student A repeat-practice test generates a five-question set, supplies all five as recent history, rejects the repeated set and accepts five new questions from the same fixture material. Obvious reordered/inflected duplicates retry; exact-repeat exhaustion and bounded limited-source fallback are tested. Student B history filters and model exclusion input are independent. A2/B1/B2 prompt inspection confirms materially different constraints. Adaptive zero/low/normal/high/no-score cases pass. Original four-skill × legacy/private-locator route/parser tests remain passing, with updated five-question persistence expectations. They mock transport/AI/DB while actually parsing PDF bytes; they are not mislabeled as live paid generation.

Fresh **real service-role private extraction** succeeds on all three current material objects: 47 pages/50,026 characters, one page/1,688 characters, five pages/9,455 characters. Separate anonymous actual GET for each returns **400**, no PDF bytes. This script performs no generation/persistence/Storage mutation and prints no object locator, content or credential. See phase16f1-private-evidence.json. SQL evidence is phase16f1-sql-evidence.json.

Actual Listening component tests confirm audio present, transcript absent even when an injected legacy response contains a transcript sentinel, five questions, retained answers and one evaluation. Reading/Listening navigation, unavailable-audio submit blocking and evaluation retry are covered. StrictMode remains enabled; the action promise registry and Start guard are unchanged. One logical action still makes one HTTP generation request; server-internal model retries do not create extra sessions/questions. Full-reload/multi-tab distributed exactly-once guarantees are outside the existing F12 scope.

Frontend TypeScript (`npm exec tsc -- --noEmit`), Python compile, production build and git diff --check: **PASS**. Final focused component/StrictMode run: 13/13 (included subsets); full frontend total remains 162. Production JS approximately **1,197.63 kB / 317.83 kB gzip**. Existing native Vite config and >500 kB chunk warnings remain. Production bundle excludes developer AI-test endpoint strings. No dependencies were added.

### SKIPPED / remaining limits

Paid OpenAI question quality, actual TTS/Whisper execution and live generated-session/evaluation mutations are **SKIPPED**. No live rows were created. Real private extraction is fresh; prior Student/Teacher/Admin browser access and Edge deployment evidence was not relabeled as newly executed. SQL true simultaneous multi-connection contention remains skipped because PGlite uses one connection. No semantic-embedding duplicate checker or proof of exhaustive non-hallucination is claimed. Exactly-one guarantees remain scoped to a logical browser action and confirmed successful persistence; existing cross-request rollback/network ambiguity is not presented as a new atomic database RPC.

## Remaining Phase 16F.2 work

Detailed per-question corrective explanations, missed-answer evidence display, transcript-after-completion/review and richer task feedback remain for the next separately authorized phase. Internal quote metadata is not persisted in this phase, so that later design must choose safe reconstruction from stored passage/script and authorized source. Pronunciation assessment remains excluded. **Stopped after Phase 16F.1.**

## Exact files changed
- backend/app/routes/ai.py
- backend/app/routes/evaluate.py
- backend/app/routes/tts.py
- backend/app/services/exercise_design.py
- backend/app/services/openai_service.py
- backend/app/services/supabase_service.py
- backend/tests/phase16f1_private_read.py
- backend/tests/phase16f1_sql.mjs
- backend/tests/test_phase16_security.py
- backend/tests/test_phase16e2a_security.py
- backend/tests/test_phase16e2b_persistence.py
- backend/tests/test_phase16f1_generation.py
- docs/phase16f1-private-evidence.json
- docs/phase16f1-report.md
- docs/phase16f1-sql-evidence.json
- frontend/src/lib/backend.ts
- frontend/src/pages/student/Exercise.tsx
- frontend/tests/backend-client.test.tsx
- frontend/tests/phase16f1-exercise.test.tsx
- docs/phase16f1-evidence.json
