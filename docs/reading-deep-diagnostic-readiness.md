# Local deep Reading diagnostic readiness

**READY FOR ONE DEEP-DIAGNOSTIC READING CAPTURE**

Diagnostic instrumentation only. The unresolved real Reading failure is not fixed or accepted by this work. No paid provider request, live database mutation, history reset, deployment, commit or push was performed. Phase 16F.3 was not started.

The latest user-supplied real run returned 5/4/8 candidates, parsed 1/0/0 and retained 1/1/1, with three successful provider calls, zero history similarity and no persistence. Its 16 primary rejections were QUESTION_NOT_RELEVANT 4, ANSWER_NOT_SUPPORTED 7, NEGATION_MISMATCH 3, EVIDENCE_NOT_IN_SOURCE 1 and EVIDENCE_NOT_IN_PASSAGE 1. Secondary counters were entity mismatch 5, lexical support low 5, polarity mismatch 3 and anchor missing 1. Aggregate counts cannot identify the exact real false-rejection mechanism. No such mechanism is inferred in this readiness report.

## 1. Architecture

`backend/app/core/deep_generation_diagnostics.py` is independent of the normal metadata logger. Existing exercise middleware supplies its server-generated request_id and request lifetime. A ContextVar isolates each capture; an exclusive non-blocking `.capture.lock` prevents simultaneous captures across processes sharing the directory. Another request still runs normally and skips deep capture.

Candidate parsing starts a bounded diagnostic record before validation. Normal rejection notifications finalize **only rejected** objective candidates. Accepted candidates are not written. Generation retains the provider-proposed passage before any existing top-up replacement, and the record also carries the authoritative displayed passage used for validation. No prompt or replacement logic was changed.

The grounding observer uses the existing normalization helpers to project answer/question/clause representations. It records actual matching clauses, selected clauses, and executed rejection branches. Preview representations are explicitly marked `visited=false`; actual validator observations are marked `visited=true`. A missing evidence quote therefore has a preview and membership failure, without falsely claiming that answer validation ran. A source-side failure leaves passage-side validation unvisited. Separate sides show when source support passed but displayed-passage support failed.

All diagnostic hooks swallow their own failures without logging exception bodies. They do not return decisions to validation or modify candidates. Authentication has one redaction-only hook using the already verified Auth response; it adds no network request and changes no authentication result.

## 2. Explicit opt-in conditions

All three conditions are required:

```dotenv
APP_ENV=development
GENERATION_DIAGNOSTICS=true
GENERATION_DEEP_DIAGNOSTICS=true
```

`test` is also allowed. `GENERATION_DEEP_DIAGNOSTICS` defaults to **false**. Production and other environments never activate private capture even with both diagnostic flags true. The middleware remains restricted to POST `/api/ai/exercise`. No actual `.env` was edited or enabled by this task; `.env.example` documents the default-off switch.

## 3. Local output

```text
D:\daniel\Semester 7\Skripsi 2\ULex\backend\.diagnostics\private\<server-request_id>.json
```

One bounded JSON file per captured request, created exclusively without overwriting an existing file. The server request_id matches the existing `X-ULex-Request-ID` response header. A request with no rejected objective candidates may produce an empty candidate list. Provider-envelope/transport errors are deliberately not dumped.

The existing Git ignore rule `backend/.diagnostics/` already covers this directory; `git check-ignore backend/.diagnostics/private/example.json` confirmed it. No ignore change was necessary. Deep files never go into `docs/`, normal logs, evidence artifacts or frontend responses. No upload/export mechanism was added.

The temporary `.capture.lock` is removed after the request, including output failure. A hard process termination may leave it behind; concurrent requests then skip capture until it is manually removed while the backend is stopped.

## 4. Captured fields

Each rejected record contains:

- Attempt number, requested CEFR blueprint and candidate question_type.
- Bounded question, up to four bounded options, valid integer correct_index and correct option.
- Bounded source_quote, passage_quote and optional answer_support.
- Provider-generated passage and authoritative displayed passage, separately.
- Primary rejection category, secondary answer-failure category when applicable, and ordered branch/side decision path.
- Normalized answer anchors, question relevance anchors/predicate, answer/question entities, answer numbers and polarity.
- Per-clause normalized anchors, unsupported answer anchors, detected entities/numbers/polarity, resolved pronoun names, quantity/noun pairs, recognized actor roles and causal-link detection.
- Actual matching/selected source and passage clauses, when validation reaches them.
- Boolean normalized source-membership and displayed-passage-membership results.

The observer never stores the original material/PDF text or source_context. Source context is used only by the existing pronoun-resolution helper to report its resolved-name result. Candidate evidence excerpts are sensitive educational content even after credential redaction.

## 5. Prohibited data and redaction

Request headers/body, cookies, provider headers/error bodies, full Auth responses and profile objects are never exported to the capture schema. Unknown provider/candidate keys such as headers or error bodies are ignored.

Already verified Auth ID, email, access token and available name/full_name/display_name/first_name/last_name metadata are used **only for in-memory redaction**, never as output fields. Configured OpenAI and Supabase keys are also excluded. Text and normalized representations redact these known values/components, emails, UUIDs, JWT-like values, key patterns, HTTP URLs (including signed Storage URLs), Bearer values and labeled password/token/cookie/authorization/key spans. Candidate data is re-cleaned after normalization so token fragments do not bypass redaction.

No Student identity, password, JWT, refresh token, cookie, API/service key, Authorization header or signed URL is intentionally captured, printed, sent to the frontend or added to normal structured diagnostics. The only identifier in the private file envelope is the opaque server request_id. Redaction is defense in depth; do not place credentials in educational content or share these sensitive files externally.

## 6. Size and privacy limits

| Limit | Bound |
|---|---:|
| Active captures per shared backend directory | 1 |
| Rejected candidate records per request | 30 |
| Final JSON file bytes | 262,144 (256 KiB) |
| Question | 1,000 characters |
| Each option / correct option / answer_support | 500 characters |
| Each quote / generated or displayed passage / selected clause | 3,000 characters |
| Representation list/set items | 40 |
| Attempts | Existing 3-call maximum |

Records are dropped before the file budget is exceeded; a `truncated` flag marks clipping or omitted records. There is no whole-PDF dump, no history dump and no transport dump. Files remain local until manually deleted; no automatic upload or long-term evidence copying occurs. Capture adds bounded local processing/I/O overhead but no provider call or validation decision.

All tests used toy content under temporary private directories, removed by test cleanup. No private candidate JSON was copied to report/test evidence.

## 7. Behavior-parity evidence

The new tests compare deep disabled/enabled for both successful generation and failure: identical HTTP status/body, complete provider request argument lists (including prompts and call count), source-window offsets and persistence RPC calls. Random variation UUIDs are fixed only in these tests to permit exact prompt comparison. All 51 handwritten calibration cases retain the same acceptance or exception type/message/category with capture on/off.

A synthetic 5/4/8 run reproduces 1/0/0 parsed and 1/1/1 retained with three mocked calls, and captures all 16 rejections with the same primary totals as the latest supplied trace. It uses **toy representative content**, not the private real candidates. Additional tests prove separate source/passsage observations, production/default/parent gating, normal metadata privacy, identity/key/header-shaped-value redaction, size caps, cross-request exclusion and response parity after output/observer failure.

Grounding rules, answer validation, generation prompt strings, blueprint/CEFR rules, history behavior, source selection, persistence and HTTP response handling were not changed. The normal opaque request-ID header remains as before; no deep content is attached to it.

## 8. Full test results and scope

| Check | Result |
|---|---|
| New deep diagnostic tests | **16 PASS** |
| Calibration + Reading contract tests | **23 PASS** |
| Full backend after final tests | **236 PASS**, no failures |
| Full frontend | **256 PASS**, 20 files, no failures |
| Isolated SQL/PostgreSQL | **49 PASS, 0 FAIL, 1 SKIPPED** |
| TypeScript noEmit | PASS |
| Python compileall app/tests after final tests | PASS |
| Production build | PASS |
| git diff --check | PASS |

Full backend discovery includes metadata diagnostics, calibration/adversarial grounding, Reading/Listening generation, Writing/Speaking, security, persistence and the existing R-01–R-13 reliability regressions. External calls are mocked. SQL runs isolated migrations/fixtures in PGlite, without live writes. The sole SQL skip is true simultaneous multi-connection lock contention. The existing production bundle-size warning remains non-blocking.

Evidence uses `docs/reading-deep-diagnostic-checks.json` and corresponding backend/frontend/SQL/TypeScript/compile/build/diff logs, plus isolated SQL and fault-injection metadata artifacts with that prefix. Earlier evidence was preserved. The backend log was refreshed after the final two tests; frontend/SQL/build were unaffected and not unnecessarily repeated. These are test results, **not private candidate capture artifacts**.

Git remains `development`, HEAD `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`; inherited uncommitted work was preserved.

This task changed `backend/.env.example`, `backend/app/core/config.py`, `backend/app/core/generation_diagnostics.py`, `backend/app/core/auth.py`, `backend/app/services/answer_grounding.py`, `backend/app/services/exercise_design.py`, and `backend/app/services/openai_service.py` with diagnostic-only hooks/settings. It added `backend/app/core/deep_generation_diagnostics.py`, `backend/tests/test_deep_generation_diagnostics.py`, this report, a hash-only baseline and offline check runners/logs. No frontend, SQL policy, database schema or persistence implementation was changed.

## 9. Exact instructions for ONE user-controlled real capture

1. Stop the current backend process with Ctrl+C in its terminal. Keep the frontend running. Do not clear history or change account, material or CEFR.
2. In PowerShell, start the backend from its directory with explicit process-local flags:

```powershell
Set-Location -LiteralPath 'D:\daniel\Semester 7\Skripsi 2\ULex\backend'
$env:APP_ENV = 'development'
$env:GENERATION_DIAGNOSTICS = 'true'
$env:GENERATION_DEEP_DIAGNOSTICS = 'true'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

3. Use the same authenticated heavy-history Student, **Daily Testing**, **Reading**, **B1**, and unchanged history. Press **Retry exactly once**. Do not click again while waiting or start another practice. One browser action can still make up to the existing three paid provider calls.
4. Wait for the response. If convenient, note only `X-ULex-Request-ID` from the exercise response; do not copy headers, credentials, questions, options, answer keys or file contents. The matching file is created when that request finishes.
5. Stop the backend and disable the deep flag before further use:

```powershell
$env:GENERATION_DEEP_DIAGNOSTICS = 'false'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

6. Tell Codex **“Deep capture complete”** and optionally provide only the opaque request ID. **Do not paste, attach or upload the private JSON into ChatGPT.** Codex can inspect it directly in the local workspace. If no file was written, do not retry again; inspect settings, permissions or a stale lock without making another paid call.

These instructions are prepared only. No real retry was executed by Codex in this task.

## 10. Local inspection and sanitized diagnosis procedure

On the next authorized diagnostic turn, select the file by server request_id or latest local capture, verify byte/candidate bounds and truncation, and inspect it **locally**. Use a local script to process private fields without emitting them in tool output. Return only derived counts and fixed decision mechanisms: false entity detection, unresolved/incorrect pronoun actor, unsupported lexical anchor, actor-role comparison, wrong-clause polarity, relevance predicate/topic, or genuine source/passsage membership failure. Distinguish confirmed false rejection from genuinely unsupported candidate content and inconclusive/truncated evidence.

If an abstract example is needed, replace source entities/content with invented neutral labels. Never reproduce PDF sentences, real questions/options, correct_index/answer key, evidence quotes, private passage text, signed URLs or identity/credentials in tool output, normal logs or the sanitized report. No automatic validator tuning or new paid call follows from inspection; first produce the sanitized diagnosis.

After diagnosis, delete the specific local file manually from the backend directory:

```powershell
# Replace the placeholder with the server-generated request ID; no wildcard.
Remove-Item -LiteralPath '.\.diagnostics\private\<request_id>.json'
```

If `.capture.lock` remains after a hard interruption, stop the backend before removing that specific lock file. Leave the deep flag false after debugging. Stop here; no Phase 16F.3 or publication.
