# Four-skill reliability hardening and repeated regression

Date: 2026-10-17. This report distinguishes deterministic enforcement from real model reliability. Synthetic verdicts prove contract handling, not semantic accuracy.

## Baseline and preservation

- Branch: `backup/reading-phase16f-stable`.
- HEAD: `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a`.
- Approved index: 247 staged paths; binary staged-diff SHA-256 `8a3820051c12b46ec10535ecf24f593222f7403ccca10472d992d2cadc545c48`.
- Task start: 175 production files, 508 untracked files, 12 tracked paths with existing unstaged edits. The approved previous Writing repair is part of this baseline.
- Task-local baseline: ignored `backend/.diagnostics/four-skill-baseline-20261016-155604.json`. No historical baseline was overwritten.
- New production scope: `reading_suitability.py`, `reading_variety.py`, `listening_generation.py`, `listening_source.py`, `speaking_semantics.py`, all under `backend/app/services/`.
- `backend/tests/four_skill_preservation.json` records all 175 baseline production hashes and exact reversible deltas. Its raw-inventory test checks the entire current scope, independently of historical snapshot adapters.
- No staging, commits, resets, restores, checkout, cleanup, pushes, migrations, deployments, dependency changes or model changes.
- Known staged whitespace findings remain out of scope.

## Existing real evidence and causal limits

For historical diagnostics, only canonical safe metadata was examined; no private capture directories or provider bodies were opened. During the authorized live phase, test exercise content and responses were read through browser tools with explicit user permission. This report contains aggregates only. Evaluation records have no timestamp or explicit skill field. Writing stages and Speaking verifier stages identify the paths; ordering supports the reported sequence, but does not establish private-session correlation.

| Path | Existing evidence | Conclusion |
|---|---|---|
| Reading | Two successful generations, server-selected dialogue, persistence reached | No frontend truncation evidence. Deterministic selector offered mid-dialogue suffixes even with an opening question available. |
| Listening | A success followed by 422; two generation calls; 15 mechanically valid candidates, 12 semantically accepted; no accepted Main Idea; final `BLUEPRINT_MISMATCH` | Candidate count is not blueprint coverage. The semantic rejection must not be overridden. |
| Speaking | 502 at `FEEDBACK_VERIFY`; feedback parsed, verifier returned JSON, verdict invalid; no persistence | Inconsistent reason/check relation. Safe metadata does not identify which of the two inconsistency directions occurred. Both reproduce offline. |
| Earlier Writing | Two 422 responses, each exhausting two parser attempts with `WRITING_CORRECTION_CONTENT_MISMATCH` | Previous auxiliary repair addressed a narrow supported class, not every content mismatch. |
| Latest Writing success | HTTP 200, first attempt parsed, `WRITING_SUCCESS` | One success is not repeated reliability. Writing persistence flags are not instrumented like Speaking's; their false defaults must not be interpreted as a failed save. |
| Latest Writing failure | HTTP 422, both provider responses returned, both failed `WRITING_CORRECTION_CONTENT_MISMATCH` at `WRITING_FEEDBACK_PARSE` | Exact failing boundary is proven. The actual rejected edit and linguistic correctness cannot be established from safe metadata. No further lexical exception is justified. |

Failures after prior successes do not by themselves prove stale shared state. The observed failures are request-local validation outcomes.

## Pipeline and budget audit

All skills start with authenticated material authorization, profile-owned CEFR and private backend PDF extraction. Generation action recovery precedes new generation. Server-side RPC persistence creates the pending session and private questions atomically. Objective keys are never returned in the generation payload.

| Skill | Generation | Evaluation and completion |
|---|---|---|
| Reading | Exact contiguous server passage; passage-local evidence; up to two candidate calls plus one semantic batch | Five answers scored from private stored keys; conditional completion; owner-only completed review |
| Listening | Exact server script from authorized PDF; mechanical provenance, semantic candidate batch and five-type CEFR blueprint; at most two generation calls plus one verifier | Authorized session TTS; objective scoring; script available in completed review, not initial payload |
| Writing | Grounded productive prompt; up to three generation attempts | At most two evaluator calls; exact quote, four criteria, integer/matching scores, strict correction relation and optional full-version checks before completion |
| Speaking | Server evidence/context and task verifier; at most two generator/verifier pairs | Owned STT receipt and server transcript; at most two evaluator/verifier pairs; strict parser and independent semantic checks; server-computed criterion average |

SDK retries remain zero on these explicit paths. Generation clients use a 45-second timeout; productive evaluation clients use 60 seconds; Listening's semantic batch has a 45-second outer bound. `_get_client` constructs a configured SDK client rather than sharing a mutable global conversation. Request messages and candidate pools are local.

Completion uses owner/session/`score IS NULL` compare-and-set filters. Speaking additionally binds the receipt. A recovered completion must match the submitted answer; a different submission receives 409. Pending review receives 409. History filters `score IS NOT NULL`, including legitimate zero scores. No completion is synthesized after a validation failure.

Diagnostics use ContextVars reset in finally blocks. Reading's bounded process-local action snapshot can be recomputed after restart/eviction/another worker before persistence: an existing accepted limitation. Listening cache policy and TTS worker isolation are unchanged. No evidence-supported cross-skill shared-state defect was found.

## Repairs and deliberate non-changes

### Reading

The previous selector emitted six candidate windows for a synthetic six-turn dialogue; five began after its opening. Candidate suitability now treats a contiguous multi-speaker run as one context. It rejects suffix starts, truncated ends and explicit orphan-response openings. Speaker matching tolerates case differences. Full-source dialogue bounds also prevent a 12k extraction region from disguising a long dialogue tail as complete context.

All retained text remains an exact contiguous source slice. No preceding question is fabricated, no AI rewrite is used, and no unrelated fragments are joined. A dialogue larger than the passage cap can now fail closed rather than silently crop; usable alternative prose can still be selected. This is a conservative structural boundary, not a proof that arbitrary dialogue is conversationally self-contained. Reading question semantics and frontend rendering are unchanged.

### Listening

The existing optional second generation now targets missing types first, otherwise least-represented types, and supplies explicit mechanical coverage counts. Its instructions request independent alternatives and distinguish a global Main Idea from an incidental plan/detail. A synthetic history top-up with underrepresented Main Idea now supplies a verified alternative after the original Main Idea is rejected.

One semantic batch still occurs after candidate generation. Consequently the second generation cannot target *post-semantic* gaps within the unchanged budget. All alternatives may still fail and correctly yield 422. No invalid Main Idea is accepted to fill a quota. The early-success path and maximum call count remain unchanged.

TTS implementation, successful-segment cache, voices, order, pauses, concurrency, per-call/outer timeouts, read-timeout retry allowance and audio-integrity checks are byte-identical to the task baseline.

### Speaking

The feedback verifier prompt now explicitly requires independently deciding all checks, then deriving a consistent reason, and checks both inconsistent directions. It forbids flipping a false check, inventing a failure or returning an inconsistent object. No new verification or evaluator call is added.

Both inconsistent shapes still fail with `FEEDBACK_VERIFIER_VERDICT_INVALID` and cannot persist. The fix is provider-contract alignment, not a guarantee of provider compliance. Transcript authority, semantic verdict code, score computation, four criteria, media/STT, saved review and abandon/start-new behavior are unchanged.

### Writing

No additional Writing production rule or prompt was changed. The latest failure has the same content-mismatch category but the exact edit is unavailable; it cannot be assumed to be another auxiliary form. The previous narrowly scoped repair and accurate unsaved-answer failure message remain intact.

The first and repair prompts both include the current minimal-correction contract. The parser intentionally rejects arbitrary lexical substitutions and unsupported inflections. This can reject linguistically legitimate edits outside its bounded vocabulary. Conversely lexical continuity is not a general semantic proof of a real error. A safe metadata-only log cannot resolve those linguistic questions. Broadening acceptance or adding a model verifier without an approved design/budget is not justified by this evidence.

## Offline regression matrix

Seed: `16162026`. New backend matrix has 100 generation cases (25 per skill), 100 evaluation cases (25 per skill), and six focused boundary/preservation tests. Separate unittest cases expose failures individually. Fixture order is seeded; no real provider is contacted.

- Generation uses 25 synthetic names/source variations, five fixture-material labels, successful outputs, malformed provenance/empty candidate pools, bounded repair, history repetition and exhausted failures. Writing exercises vary A2/B1/B2; objective fixtures retain the actual B1 five-type contract rather than relabeling it as another CEFR blueprint.
- Reading and Listening evaluation vary objective selections and incomplete submissions through the actual HTTP route; expected incomplete-input status is 400, with no persistence.
- Writing evaluation spans prepositions, auxiliary/base form, subject agreement, exact quotes, missing criteria, first-invalid/second-valid and repeated unrelated corrections. Existing focused tests additionally cover numbers, negation, entities, time, explanations, no-issue rows and parser limits.
- Speaking evaluation varies criterion scores, transcript lengths, valid/negative/inconsistent semantic results, invalid score types, bounded repair and exhaustion. Existing suites cover every verifier check, malformed JSON/schema, STT receipts and media boundaries.
- New frontend matrix covers 20 repeated sequences across all four skills plus eight pending-request cases. Each sequence uses partial progress, Stay, Leave, fresh generation, completion and a subsequent same/different skill. Some include a second abandon/fresh sequence. It checks no Resume, no stale Writing text and distinct completion session identifiers. Browser-side backend calls are mocked; this is component integration coverage, not live browser E2E.
- Existing Result/History, auth, persistence, STT, TTS cache/read-timeout/order and leave tests remain part of the full regression. No History persistence claim is inferred solely from navigating to a mocked Result destination.

| Pattern | Coverage |
|---|---|
| A–E: complete, leave/fresh, Stay, repeated leave, another completion | New component lifecycle sequences plus existing backend completion/lifecycle suites |
| F–H: switch skills, same material, varied material fixtures | Alternating component sequences, seeded source/material variants, existing history scoping tests |
| I–L: valid, invalid, bounded repair, exhaustion | New per-skill transport/validator matrix and existing adversarial semantic tests |
| M: navigation during pending requests | New generation-late-result and evaluation-Stay cases |
| N–O: no Resume or stale answer | New repeated component sequences and existing fresh-action tests |
| P: completed-only History | Existing History query/component tests and backend pending-review/completion checks |

## Checks and real testing

Pre-live offline checks: PASS, with no failing tests or reported skips. Final post-live checks are reported below.

| Check | Result |
|---|---|
| New backend matrix | 206 passed |
| Reading focused | 179 passed |
| Listening focused | 228 passed |
| Writing focused, including new matrix cases | 154 passed |
| Speaking focused | 564 passed |
| Practice lifecycle/recovery focused | 36 passed |
| Security focused | 34 passed |
| Full backend | 1,590 passed |
| Full frontend | 502 passed, 40 files |
| TypeScript | PASS |
| Production build | PASS; existing large-bundle warning |
| Python in-memory compile | 197 files passed; no bytecode written |
| Unstaged diff whitespace | PASS |

The earlier full-backend failures were historical preservation expectations for the authorized changes, not functional regressions. Exact hash-gated reversible adapters preserve those historical assertions; a new independent raw inventory test covers every current production file. A new objective-input expectation was corrected from 422 to the existing 400 contract. A lifecycle fixture was corrected to return fresh Speaking action IDs instead of a constant ID. No production behavior was changed for these fixture corrections.

All prior untracked paths remain present. Branch, HEAD, all 247 staged paths and staged content hash were reconfirmed unchanged after offline testing.

Real testing requires the final candidate process, dedicated authorized Student session and authorized test material. Preferred material: Chapter 2 — Daily Testing, subject to access verification. No Admin/Teacher accounts or existing history will be altered. Speaking requires permitted task-relevant test audio or manual recording assistance.

Per-skill limits: four fresh generations, three submissions, one deliberate abandonment; Listening at most four TTS session requests, Speaking at most four STT requests. Internal bounded provider calls must be counted separately from HTTP requests. A failed real request stops that skill; no paid restart after a code change.

## Final live results — 17 October 2026

Existing local frontend/backend and the authorized dedicated Student account were used with Chapter 2 — Daily Testing. The user signed in and manually recorded relevant Speaking responses. All exercise, submission, Result and History actions used the real browser UI. No API-only substitute, fake completion or semantic bypass was used. A browser crash interrupted navigation after Reading B; the user restored the browser. The failed Writing answer was retained in its original tab while other skills continued in another tab.

| Skill | Generation HTTP requests / successful | Evaluation submissions / successful | STT / TTS | Completed rounds | Generation + evaluation provider calls |
|---|---|---|---|---|---|
| Reading | 4 / 4 | 3 / 3 | 0 / 0 | B, C, D | 12 + 0 |
| Listening | 1 / 0 | 0 / 0 | 0 / 0 | None | 3 + 0 |
| Writing | 2 / 2 | 1 / 0 | 0 / 0 | None | 2 + 2 |
| Speaking | 4 / 3 | 2 / 2 | 3 / 0 | B, C | 15 + 6 |

Totals: 11 generation requests, six evaluation submissions, three STT requests, zero TTS requests. Nine generations succeeded; two failed. Five completed sessions were verified through Result and reopened History review. Three Round A practices were deliberately left unfinished (Reading, Writing, Speaking); the Writing B evaluation failure is a separate pending practice, not another deliberate abandonment. No old sessions/history were deleted. No new completed Writing or Listening result was observed. Individual abandoned IDs were not correlated against History, so absence of each specific abandoned row is not claimed as independently verified.

Application-level provider calls: 32 generation calls, eight evaluation/verifier calls, and three STT executions = 43. Diagnostics count application calls, not any invisible SDK/HTTP retry; exact upstream transport attempts/cost are not established. Each skill stayed within the authorized HTTP limits. Reading exhausted both generation and submission budgets; Speaking exhausted generation, used three of four STT and two of three evaluation allowances. Unused allowances are not permission to retry failed skills.

### Per-round outcomes

- Reading A: HTTP 200; partial selection, Stay preserved it, Leave returned to Ready. B/C/D: generation and evaluation HTTP 200; each scored 5/5 and its distinct questions reopened from History. Full dialogue context was retained, but source passage repeated across rounds. Main Idea scope was too narrow in C; some cause/effect answers in B/D asserted a specific benefit not explicitly supplied; some inference questions in B/C restated explicit facts; a vocabulary stem repeated. These are quality failures/limitations despite successful completion and scoring. Reading is not fully quality-accepted.
- Listening A: HTTP 422, FINAL_SET_VALIDATION / BLUEPRINT_MISMATCH, three calls. Ten initial candidates parsed; all five top-up candidates rejected EVIDENCE_NOT_IN_PASSAGE. Eight initial candidates passed semantics but none supplied Main Idea. Persistence was not reached. No TTS, evaluation or retry followed.
- Writing A: HTTP 200; partial text, Stay and Leave passed. B: generation HTTP 200; fresh empty answer control. Relevant 108-word synthetic answer met the actual 100–120-word requirement. Evaluation HTTP 422 after two WRITING_CORRECTION_RELATION_INVALID / WRITING_CORRECTION_CONTENT_MISMATCH failures. Persistence was not reached; answer remained visible. No retry followed.
- Speaking A: generation HTTP 200 (four calls); manual 34-second recording, STT HTTP 200 with persistence; Stay retained transcript and Leave succeeded. B: generation HTTP 200 (four calls), 50-second recording, STT HTTP 200; evaluation HTTP 200, 89%, one evaluator and one verifier. C: generation HTTP 200 (four calls), 48-second recording, STT HTTP 200; evaluation HTTP 200, 85%, two evaluator/verifier pairs. First C verdict rejected corrections_real/explanations_match with SCORE_MISMATCH; second passed within the existing bound. Both completed reviews reopened from History with four criteria and saved feedback.
- Speaking D: generation HTTP 422 / SPEAKING_NO_VALID_CANDIDATE, three calls, no persistence. First candidate was mechanically valid but semantically UNANSWERABLE (evidence_supports_task, speaking_suitable, answerable_from_material, visible_context_sufficient failed). Second candidate selected four known ordered anchors spanning gaps and failed CONTEXT_TOO_LONG before semantic verification. No STT, evaluation or retry followed.

## Post-live diagnosis and bounded change

Paid testing ended before source changes. No automatic paid retest was performed.

Listening top-up unnecessarily switched from one source catalog to a dual source/passage ID contract, although both represent the same server-authoritative script. Synthetic reproduction confirms unknown passage IDs reject otherwise structurally valid candidates, and single source IDs resolve exact equal source/passage quotations. The prompt now consistently requests source_id only; the redundant top-up P catalog was removed. Requested-type coverage remains unchanged. Existing parser rejection of supplied invalid IDs, exact provenance, semantic verifier, five-question blueprint and provider budgets remain intact. This reduces a proven avoidable contract surface; it does NOT prove why the real model returned bad IDs or guarantee future Main Idea acceptance. Controlled real retest is still required.

Writing reproduction confirms that a legitimate unlisted agreement inflection fails the bounded lexical relation validator. This is a synthetic example of its known limitation, not proof of the actual provider correction: safe metadata does not retain that correction. No speculative vocabulary exception or general stemming was added. The exact latest rejected edit remains unresolved.

Speaking D diagnostics establish two fail-closed boundaries, not a validator defect. Removing required anchors, accepting unsupported tasks or raising the context cap would weaken the existing guarantees without the actual candidate evidence. No such change was made. Existing offline task/context tests cover oversize and unsupported candidates; reproducing the exact real task is not possible from metadata alone.

Reading quality observations require controlled synthetic semantic adjudication beyond deterministic selector tests. No broad verifier rewrite or answer-key change was attempted. Source-boundary fixes remain useful but do not guarantee question quality.

New live-boundary tests cover unknown Listening IDs rejected, source-only exact provenance, initial/top-up prompt consistency, and the Writing unlisted-inflection limitation. The prompt-contract test failed before the fix and passed after it. The historical Listening prompt expectation was updated to the new contract; Reading assertions and parser safety tests were retained.

## Final files and preservation

Task production changes (relative to task-start working tree):
- backend/app/services/reading_suitability.py
- backend/app/services/reading_variety.py
- backend/app/services/listening_generation.py
- backend/app/services/listening_source.py
- backend/app/services/speaking_semantics.py

Task test/support changes:
- backend/tests/writing_targeted_test_support.py
- backend/tests/feedback_faithful_test_support.py
- backend/tests/test_speaking_transcript_faithfulness.py
- backend/tests/test_evidence_reference_investigation.py

Task additions:
- backend/tests/four_skill_offline_runner.py
- backend/tests/four_skill_preservation.json
- backend/tests/four_skill_test_support.py
- backend/tests/test_four_skill_reliability.py
- backend/tests/test_four_skill_live_reproduction.py
- frontend/tests/four-skill-reliability.test.tsx
- docs/four-skill-reliability-report.md

Ignored task-local baseline, logs and request ledger are retained under backend/.diagnostics. Existing approved Writing changes in grounding.py, learning_review.py, openai_service.py and Exercise.tsx were preserved. Only five of 175 baseline production files differ; the other 170 are byte-identical. All 508 pre-existing untracked paths remain; seven new untracked paths bring the current count to 515. Branch, HEAD, 247 staged paths and staged hash remain unchanged. All task changes are unstaged/untracked. No commit/push/deploy/migration occurred.

## Final post-live checks

| Check | Final result |
|---|---|
| Four-skill matrix plus live-boundary reproductions | 210 passed |
| Full backend | 1,594 passed; no failures/skips |
| Full frontend | 502 passed, 40 files |
| TypeScript | PASS |
| Production build | PASS; existing large-bundle warning |
| Python in-memory compile | 202 files passed |
| Unstaged diff check | PASS |
| Frozen index and prior untracked files | PASS |

The first post-live backend run had one obsolete Listening dual-ID prompt assertion; after updating that contract assertion, the full suite passed. No production change was needed for that test update. Offline HTTP transports were blocked. These results do not represent a live retest of the Listening fix.

## Final decision and next step

BLOCKED for full four-skill reliability acceptance. Reading completed three real rounds but has semantic-quality concerns; Speaking completed two then failed its last generation; Listening never reached audio; Writing failed its only evaluation. Offline test success cannot close these live gaps.

Next: review safe, bounded candidate/correction observability for the unresolved Writing and Speaking failures and reproduce the Reading quality cases with synthetic evidence. Do not open private captures or broaden validation speculatively. After targeted repairs and offline regression, seek operator review for a new explicitly bounded real-test phase; this phase's limits must not silently reset. The Listening source-only prompt change needs its own controlled real verification. Do not commit the current work as fully verified.

ULex FOUR-SKILL RELIABILITY BLOCKED — DO NOT COMMIT
