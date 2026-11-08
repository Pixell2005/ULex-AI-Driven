# ULex four-skill offline integration checkpoint

Parent 176ab965bdc114a2d9b4a814ab08dc7fc1f64047. Branch feature/exercise-feedback-improvement. Ready for the final offline Security & Reliability stage. Staging, live provider verification, and deployment remain gated.

## Evidence

| Layer | Result |
| --- | --- |
| Disposable PostgreSQL 17.6 Windows, UTF-8, libc en_US.UTF-8 | 38 checks in the four-skill matrix and 19 concurrency/recovery checks. Separate fresh clusters were used for the matrix and concurrency. |
| Four-skill × CEFR | 24/24. The actual ASGI routes verified synthetic bearer sessions, used server-derived CEFR and canonical Teacher PDF bytes, wrote questions and sessions, evaluated, replayed, and reloaded results under Student ownership. Supabase Auth/Storage transports and provider responses were mocked. |
| Frontend contract replay | 25 tests, including 24 Login → Dashboard → Chapter → Material → Generate → Exercise → Submit → Result → History → Progress journeys in jsdom. The actual React pages and backend client asserted request payloads and consumed the corresponding synthetic ASGI/DB responses. The replay did not send frontend HTTP to a live backend. PDF navigation and audio playback calls were exercised without using a real browser media device. |
| Focused regressions | 64 backend, 113 additional frontend, TypeScript noEmit and Vite build PASS. The frontend set includes progress/year boundaries, Teacher Analytics and Admin class/account read paths. |
| Candidate without unrelated WIP | 34 backend and 43 frontend checks PASS in an isolated copy of the exact candidate paths. |
| Legacy | NULL and non-NULL Reading metadata passed disposable checks and remained readable after a no-op question update. Listening V1/plain, Writing legacy and Speaking pre-sidecar History controls passed. |

The Student exercise path uses native private PDF input for all four skills. Reading and Listening use deterministic evaluation with zero model calls. Listening also generated valid mock MP3 through the actual TTS path and required the saved audio receipt before grading. Speaking used a mock STT call, then read the same persisted transcript and receipt before Evaluation. The route persisted Writing and Speaking results through Migration 014. Saved scores and metadata were reread under the owning Student. Role-scoped database tests gave the enrolled Teacher and Admin their permitted rows. An unrelated Student could not read the results, and a non-enrolled Student could not sign the PDF or reserve generation.

A successful Generation used two GPT calls per skill. Verified ceilings are Reading 2, Listening 2, Writing 3, Speaking 4. Evaluation ceilings are Writing 2 and Speaking 4. SDK retries remain zero. Tests separated STT and TTS calls from Generation/Evaluation counts. The Listening gate was verified closed by default and opened only in the isolated test scope.

## SQL and concurrency

Disposable order was 012 → 014 → 015 → 016, with each candidate opt-in. Apply 015 before 016 in this review configuration because 015 pins the original 012 public routine bodies and 016 wraps those routines. The test proved 012 generation and 014 evaluation coexist with both proposals. Migration 012 and Migration 014 source, the proposal SQL and the active Listening gate are unchanged. Target schema, permissions, worker attestation and PostgREST behavior remain to be verified separately.

Same-action Generation, distinct Reading actions, cross-Student Material scope, duplicate objective submission and concurrent productive Evaluation exercised the real claims and persistence contracts. Uncertain and completed acknowledgements, pre/post-reservation crashes, retired or pending Speaking sessions and stale fences were checked with the combined SQL installed. The two-process Speaking regression saved one pending session with two mock GPT calls. Contenders on the same or a different action received 409 without provider calls. Concurrent Start New converged on one replacement and preserved the existing receipt. Lost completion acknowledgement recovered the durable action without new calls. Provider charges cannot be guaranteed exactly once after an ambiguous upstream request.

## Changes

- Reading had a two-attempt native loop. An uncertain verdict reproduced HTTP 422 after four mock GPT calls. The route now runs one Generator and at most one Verifier. Uncertain, malformed and unsupported outcomes still fail closed. The HTTP 422 reproduction now uses two calls and still leaves no partial save. Existing diagnostic readers can still interpret historical multi-attempt traces.
- The historical Speaking S3 Evaluation fixture omitted the required material_id and did not supply the RPC introduced by 014. The production schema requires material_id and the combined test exercised real 014. The fixture now supplies a synthetic material and checks the exact claim → touch → touch → complete sequence. The prior HTTP 500 test passes. Five older preservation failures from the previous checkpoint remain recorded and their pins were left untouched.
- Dashboard and Progress include the year in weekly grouping. Distinct years with the same month/day produce distinct points, while a real week spanning December and January stays together. No stored score changes.
- The Listening player exposes a Play/Pause accessible label. The frontend integration replay uses it to exercise playback control.

Synthetic artifacts are in the local ignored four-skill-integration-20261109 audit folder. The frontend test runs with ULEX_INTEGRATION_FIXTURE pointing to that folder's ui-fixture.json export. Without that export, the integration replay is skipped. Credentials, local diagnostics, test output and the fixture export are outside the commits.
