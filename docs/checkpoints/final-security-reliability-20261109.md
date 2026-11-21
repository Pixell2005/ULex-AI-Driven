# ULex final offline security and reliability checkpoint

Parent `6b819886af9654c1cbbdc7490cf2185e28779ae0`. This checkpoint supports a read-only staging preflight. Staging activation and production deployment remain NO-GO.

## Security findings and dispositions

| Boundary | Evidence and disposition |
| --- | --- |
| Auth | Verified bearer identity and active profile drive authorization. A mocked Auth 503 previously fell into the credential rejection branch. Upstream failures and invalid user response shapes now return 502 without upstream text. Invalid credentials still return 401. |
| Student | P1A protects Evaluation, saved Review and session TTS under active Student ownership. Grade and CEFR come from server-side data. Non-enrolled Students cannot sign the PDF. The old SQL allowed an inactive Student with an authenticated role to read their own summary directly. The reviewed SQL candidate adds the active Student predicate. |
| Teacher | Material reads now require current Class assignment, including when the Teacher was the uploader. Old SQL let a Teacher see a shared Student's practice from another Class. The candidate limits Teacher summaries to completed practice on Material in a currently assigned Class with current Student enrollment. Reassignments therefore affect subsequent Teacher analytics visibility. |
| Admin | Active Admin account, class and proof routes retain their existing authorization. The SQL candidate retains Admin summary visibility and restricts browser access to raw answers, writing text and audio locators across all roles. Private detailed Review remains on the authenticated Student owner route. |
| Provider access | Singleflight OFF rejects fresh Generation for every skill before claim, Storage fetch or provider dispatch. Listening's own disabled gate runs first. Session TTS retains its existing authorization. Unbound TTS requires an active development Admin and uses application CORS. Model policies, scoring and provider limits are unchanged. |
| Browser database privileges | The candidate changes only the two SELECT policies and browser grants on `practice_sessions`. It retains the frontend's explicit projections. It rejects unexpected policies and unsafe inherited effective grants, and keeps the backend service role's reads and writes. It stays in `docs/proposals`, outside automatic migration discovery. |
| Public registration and proof bucket | The historical RLS grants browser roles direct registration INSERT and proof upload, independently of the Edge intake flag. The operator previously reported additional unsafe grants and an anonymous proof DELETE policy. This is a deployment blocker. Use the separate account-registration security review to verify effective privileges and prepare containment with public intake closed. |

An already issued signed PDF URL can remain usable until expiration. Source checks give URLs a 300-second lifetime. Browser Auth/Storage mocks and local PostgreSQL role tests do not establish target Supabase transport, schema-cache or bucket policy behavior. A valid user can still create new actions or repeat authorized STT/TTS requests. Set and verify ingress quotas, file/body limits and request deadlines before exposing paid routes. A reservation and a fenced durable result cannot guarantee exactly-once billing after an ambiguous upstream request.

## Integration and failure evidence

- PostgreSQL 17.6, UTF-8 and libc `en_US.UTF-8`. The disposable run applied 012 → 014 → 015 → 016 and the practice-read candidate. Run 015 before 016 in the reviewed configuration because 015 checks the original 012 routines and 016 wraps them.
- Red controls showed the cross-Class read, raw column read and inactive Student history read before the candidate. The candidate refused execution without opt-in and rolled back on an inherited private-column grant. Student-owned summaries, both Teacher scopes, Admin summaries, service role access and denial of browser key/score manipulation passed. Hashes of all fixture practice rows matched before and after the SQL change.
- Two independent workers verified 012 claim/replay and Reading duplicate submission, plus Speaking scope, concurrent Start New, stale fences, ambiguous reservation, lost acknowledgement and recovery. A post-reservation crash requires reconciliation before new provider permission. Prior combined-stack evidence covers 014 productive Evaluation recovery, legacy Reading NULL/non-NULL metadata, Listening V1/V2, and all 24 skill/CEFR combinations. The final audit did not repeat all 24 provider mock runs.
- The default UI replay now uses a versioned-in-Git deterministic fixture. The test can still consume a synthetic PostgreSQL export through `ULEX_INTEGRATION_FIXTURE`. It exercises Login through saved Progress for the four skills at six levels. UI media playback is mocked. The database suite and backend audio tests cover persistence and MP3 validation separately.
- A 64-request in-process ASGI burst with Singleflight OFF returned 64 HTTP 503 responses with zero claims and zero dispatches. This measures the local rejection path with mocked dependencies. It does not set an ingress or provider capacity target.
- The final run passed 37 PostgreSQL and two-worker checks, 261 backend methods and 148 frontend checks, including both fixture modes. Twelve backend methods failed with the same 19 failure IDs as the parent, counting subtests separately. Four tests skipped optional PostgreSQL configurations. The separately provisioned PostgreSQL 17.6 run supplied the real SQL evidence. The candidate isolated from Saved-Only WIP passed 65 backend methods and the 25 fixture-backed UI checks. TypeScript and Vite build passed.

### Historical preservation failures

All five reproduced on the parent checkout. Exact pins and assertions are retained.

| Test | Parent failure boundary |
| --- | --- |
| `test_speaking_pending.PreservationTests.test_only_recovery_routes_and_speaking_ui_changed` | Whole production inventory differs from its historical snapshot. |
| `test_speaking_s3.PreservationTests.test_routes_and_review_only_add_speaking_source_boundaries` | Exact inverse transform rejects later Speaking text edits. |
| `test_speaking_s3.PreservationTests.test_s3_actual_unrelated_files_frozen` | Historical file digest differs. |
| `test_speaking_s3.PreservationTests.test_shared_functions_only_speaking_dispatch_changed` | Exact inverse transform rejects a later Writing relation change. |
| `test_speaking_s5_diagnostics.PreservationTests.test_only_four_expected_production_files_modified` | Historical file digest differs. |

Functional companion tests cover pending/abandoned state, private source binding, transcript and receipt stability, and fail-closed Speaking verification. Other old tests still use superseded route or provider fixtures. Baseline failures were compared by test ID with the isolated parent and remain reported separately from new regressions.

## Read-only staging gates

1. Inventory every process, build and worker. Match startup attestation, including loaded Generation dispatch/Singleflight/Listening V3 fingerprints, to the reviewed release. Verify Singleflight ON, Listening Generation disabled, Hybrid OFF, production environment, deep diagnostics OFF and no mixed workers.
2. Confirm target PostgreSQL version/locale, applied migration order and fingerprints, SECURITY DEFINER ownership/search path, effective ACLs, Storage buckets and RLS, exposed PostgREST schemas and cache. Probe missing permissions and role isolation with synthetic accounts in the approved staging environment. Review the practice-read candidate before any target SQL change.
3. Confirm HTTPS and exact browser origins, with no wildcard CORS. Check that the browser build contains only the public Supabase key, backend secrets stay server-side, and signed URLs or tokens are excluded from proxy logs and diagnostics. Validate production provider retry budgets, ingress quotas and timeout/cancellation behavior using approved controls.
4. Verify direct registration table and proof-bucket containment separately from the Edge gate. Keep registration and paid endpoints closed during maintenance until authorized smoke tests and recovery checks complete.

## Backup and rollback checklist

- Freeze new Generation, Evaluation, STT/TTS and onboarding writes. Drain workers and record active, expired and uncertain claims before the cutover. Keep owner/binding/fence context and reconciliation status in the protected audit store.
- Prepare encrypted, access-restricted schema and data backups including roles, ACLs, migration history, Generation and Evaluation ledgers, practice sessions, snapshots, transcripts and receipts. Back up Storage object bytes and metadata separately. Plan Auth and Storage restoration together so user IDs and object locators remain consistent.
- Restore a copy into an isolated environment and verify row counts, snapshot hashes, object retrieval, least-privilege grants and replay of a saved result. Include old Reading V1/NULL, Reading V2, Listening legacy/V2 and abandoned/completed Speaking. Verify History and Progress still read stored scores and CEFR.
- On a rollout failure, keep ingress closed, retain current SQL, fences and durable results, and roll forward with a compatible worker or serve saved-only reads. Do not reinstall old claim/persistence wrappers or remove ledgers. Resolve uncertain reservations through the reviewed operator procedure without automatically calling a provider again.
- The practice-read proposal changes access only. Treat restoring old grants as reopening the documented privacy defect. If a compatibility issue appears, keep the affected browser read path gated and review a narrow projection or policy adjustment.
