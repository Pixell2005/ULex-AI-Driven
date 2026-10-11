# ULex Reading passage suitability fix

**READING PASSAGE SUITABILITY FIXED — READY FOR CONTROLLED REAL ACCEPTANCE**

This is an implementation/offline verification result. The earlier successful
exercise about Writing directions is **not final Reading acceptance**. No real
provider request, live mutation, history reset, practice deletion, deployment,
commit, push or new major phase was performed.

Branch: `development`. Inherited working-tree changes are preserved.

## 1. Root cause

The original pipeline made two deterministic positional choices without a
pedagogical suitability check:

1. `select_source` chose an overlapping source region of at most 12,000
   characters using owner/material/skill and immutable action identity.
2. `select_reading_passage` accepted the whole region when it was at most 3,000
   characters. For longer regions it built length-qualified sentence/paragraph
   windows, preferred paragraph starts where several existed, then used a hash
   of action/material/Reading/CEFR/source to choose a window.

Length and structural boundaries qualified windows, but there was no distinction
between narrative/dialogue, a Writing task, a self-check or Unit Summary.
History did not directly select the passage: history variety happens later,
after mechanically prepared question candidates exist.

The Writing question was technically grounded because the source really
instructed the learner what to include. Grounding verifies support; it does not
make that learner task appropriate as the primary content of a Reading exercise.

## 2. Suitability policy

Prefer coherent factual, narrative, descriptive, explanatory or dialogue
content communicating meaning. Exclude labeled task sections, learner task
directions, self-checks and metadata when safely separable at existing source
unit boundaries. Do not rewrite, summarize or concatenate distant source text.

An imperative alone is not a rejection. Command shape must intersect task
objects or a labeled task context. Speaker-labeled dialogue and ordinary
imperatives in informational prose remain eligible. Heading shape, punctuation,
sentence/word counts, second-person task scope, list/check-box structure and
section state provide additional signals; there is no giant keyword blacklist.

## 3. Scoring and selection

The new `reading_suitability.py` implements deterministic bounded evaluation:

- Reuse existing exact source units/offsets. Classify excluded units and build
  contiguous runs separated by those units.
- Build windows starting at run units, ending at the furthest permitted source
  unit within 3,000 characters. Evaluate up to 256 starts, sampling across the
  entire region when necessary. Prefix statistics and binary-search endpoints
  avoid repeatedly parsing every sentence for each window.
- Score each window from prose density (up to 40), complete sentence count
  (up to 24), bounded length (up to 10), multiple content propositions (10),
  structural blueprint opportunity (8) and dialogue continuity (8), with an
  instruction-density penalty (up to 50). Clamp scores to 0–100.
- Structural blueprint support is `STRONG` for at least five prose units,
  at least 250 characters and a causal-language cue, otherwise `LIMITED`.
  Cues such as because/helps/causes are **selection hints**, not proof of
  factual support or semantic acceptance. The semantic verifier still decides.
- Reject windows with no prose or score below 40. In a predominantly excluded
  labeled task source, isolated `LIMITED` remnants cannot salvage the material;
  a substantive coherent example can survive.
- Choose among windows within two points of the best score. Prefer windows
  at least 1,500 characters where equally qualified ones exist. For a short
  region, prefer the longest equally qualified contiguous slice rather than
  arbitrarily discarding its opening sentences.

Reading now evaluates suitability across the existing overlapping PDF source
regions before applying deterministic action variation. The extracted-source
inspection is capped at 50,000 characters, matching the existing extraction
budget; regions remain at most 12,000 and final passages at most 3,000.
Other skills retain their existing `select_source` path.

No model call, provider passage selection or passage invention is introduced.
Source catalogs and evidence resolution use the same server-owned `_spans`
function and exact slices. Provider candidates still cite the server's R IDs.
CEFR levels and their blueprints are unchanged.

## 4. Section boundaries

Writing/Speaking/Listening Practice, Self-Check, Unit Summary, exercise
instructions and rubrics establish task or metadata context. Short headings,
lists, learner directions and checkboxes split candidate runs. Unit Summary
does not become a fallback simply because its directions end with periods.

Actual prose inside a task can be retained when safely separable. A new Reading,
story/article/dialogue/example heading, speaker dialogue, or a paragraph break
followed by several non-task complete propositions can identify a transition
out of metadata. No excluded line is removed from inside a chosen passage:
the algorithm selects a different exact contiguous slice instead.

## 5. Fail-closed behavior

No suitable region/window raises a fixed
`READING_PASSAGE_NOT_SUITABLE` diagnostic category. The existing route catches
it and returns the generic safe `422 generation_invalid` response. Selection
happens before Reading provider client setup, so no generation or verifier
request is made. Nothing reaches persistence. There is no invented-passage or
task-instruction fallback.

The local old Writing-heavy capture now has **zero suitable windows**. Isolated
factual-looking remnants do not make its assignment/self-check block eligible.

## 6. Generation guard

The existing generation message now explicitly requests comprehension of
communicated content, rather than assignment/self-check/submission compliance.
`validate_candidate` adds an intersecting intent guard: obligation language,
learner scope, educational action and task context together reject task-compliance
questions with `READING_TASK_INSTRUCTION_QUESTION` before verification.

The observed question pattern is rejected. Narrative mentions of writing,
packing advice and ordinary visitor instructions without educational task scope
are not banned by isolated words. This deterministic guard is bounded and
conservative; it is not a general semantic classifier or a guarantee against
every possible paraphrase. Controlled real review remains necessary.

The semantic verifier/reason rules, uniqueness checks, factual vetoes, four
options and the canonical one-reference Vocabulary/Detail rule are untouched.

## 7. History and novelty priority

The effective ordering is authorization/source validity, suitable source region,
passage suitability and structural blueprint opportunity, then deterministic
action variation within the best score group. Existing question-history variety
runs afterward, using the unchanged candidate/top-up/verifier schedule.

Mutable history remains absent from passage selection, preserving stable retries
for the same action. A novel poor task region cannot displace available suitable
content. Existing durable action recovery remains before extraction/generation;
past practices and their stored passages are not rewritten or deleted.

## 8. Safe diagnostics

Normal metadata contains a bounded `passage_selection` record:

- `candidate_window_count`, `suitable_window_count`;
- score bucket `LOW/MEDIUM/HIGH`;
- instruction density `NONE/LOW/HIGH`, prose density `LOW/MEDIUM/HIGH`;
- `selected_passage_suitable` boolean;
- reason `SCORED_SUITABLE_CONTENT/NO_SUITABLE_CONTENT`;
- content `PROSE/DIALOGUE`, blueprint support `LIMITED/STRONG`;
- fixed window rejection counts and separately scoped excluded-source-unit counts.

Counts are clamped, arbitrary strings/fields are ignored and diagnostic failures
are harmless. Success counts describe the selected source region; an all-region
failure aggregates examined regions, with counts capped at 4,096. Individual
region evaluation still has the 256-window bound. Rejection counts describe
scored windows; exclusion counts describe source units, not additional windows.
No passage, question, answer, student data or source IDs enter this record.
Existing private deep capture remains development/test gated and bounded.

## 9. Local Daily Testing inspection

Located the existing local PDF
`C:\Users\ASUS\Downloads\Materi_Dummy_Unit3_Daily_Routine.pdf`.
The existing backend extractor ran on local bytes only. Its normalized text
contains the old captured Writing passage from
`ac4a9d11-1442-41b2-977d-c053917c2011`, confirming the source match without a
live database lookup or exporting its text.

| Offline measure | Result |
| --- | ---: |
| PDF pages | 5 |
| Extracted characters | 9,455 |
| Source units | 337 |
| Candidate windows | 180 |
| Suitable windows | 116 |
| Preferred content | Dialogue |
| Selected characters | 765 |
| Selected source units | 18 |
| Score bucket | HIGH |
| Instruction density | NONE |
| Prose density | MEDIUM |
| Structural B1 support | STRONG |
| Exact unchanged source slice | Yes |
| Writing/Self-Check/Unit Summary labels retained | No |
| Old Writing-only capture suitable windows | 0 of 7 |
| Provider calls / persistence | 0 / 0 |

The selected dialogue has substantive content and a causal-language cue, making
it a reasonable structural candidate for the unchanged B1 blueprint. This is
**not verification that five semantically valid questions will be generated**.
Semantic approval and all-four-option review remain required in the future
controlled acceptance. The PDF has suitable Reading content; the no-content
blocked verdict is therefore not warranted.

## 10. Preservation and regression

| Check | Result |
| --- | --- |
| Full backend | **369 passed** |
| New suitability tests | **10 methods passed** |
| Full frontend | **256 passed, 20 files** |
| Isolated SQL/PGlite | **49 passed, 0 failed, 1 skipped** |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| git diff --check | PASS |

Coverage includes fixtures A–F, metadata/region-boundary regressions,
imperative/dialogue preservation, bounded scoring, contextual question guard,
privacy and no-provider failure; plus server passage, cardinality/provider
contracts/top-ups, semantic/reason/observability, diagnostics, idempotency,
R-01–R-13 reliability and security regressions.

The first regression runs exposed short factual sentence handling, suffix-only
selection losing fixture context, and an upstream region beginning at a task
direction. These were corrected and the full backend suite rerun successfully.
Two test-only adjustments were also needed: the private-PDF transport fixture
now contains coherent sentences rather than a noun-phrase stub; a redaction test
uses a fixed request UUID to avoid random IDs containing its `def` sentinel.
Neither change alters production security behavior.

File hashes exactly preserve `reading_semantics.py`, `reading_reason_contract.py`,
`reading_reference_contract.py` and `exercise_design.py`. Existing preservation
tests still check the unchanged resolver/reference logic and `_generate_reading`
schedule. Authentication, ownership, private Storage, answer-key isolation,
persistence transaction and the three-call ceiling remain unchanged.

The single SQL skip is true simultaneous multi-connection contention, which
single-connection PGlite cannot reproduce. Existing row-lock/competing
finalization checks pass. The existing build chunk-size warning is non-blocking.
Real provider generation/semantic quality was deliberately not tested.

## 11. Files changed

Production:

- `backend/app/services/reading_suitability.py` — new bounded scorer, section
  classification, source-region selection and task-question guard.
- `backend/app/services/reading_passage.py` — suitability-first passage selection.
- `backend/app/services/reading_contract.py` — mechanical task-question guard only;
  strict option/reference schema is unchanged.
- `backend/app/services/openai_service.py` — comprehension instruction only;
  generation scheduling is unchanged.
- `backend/app/routes/ai.py` — use suitable source regions for Reading only.
- `backend/app/core/generation_diagnostics.py` — safe selection metadata and two
  fixed rejection categories.

Tests:

- `backend/tests/test_reading_suitability.py` — new invented fixtures.
- `backend/tests/test_reading_reference_cardinality.py` and
  `backend/tests/test_reading_verifier_observability.py` — exclude only the
  intentionally changed selector from historical AST checks.
- `backend/tests/test_phase16e2a_security.py` — coherent private-PDF fixture.
- `backend/tests/test_deep_generation_diagnostics.py` — deterministic test UUID.

Evidence: this report and `docs/reading-passage-suitability-*` baseline,
preservation JSON, local inspection script/aggregate, check runner, redirected
suite evidence, isolated SQL catalog/evidence and individual regression logs.
Previous evidence is preserved. No UI, migration or live data changed.

## 12. One future controlled Reading acceptance

1. Restart the local backend on `development` to load the fix. Keep Daily
   Testing, the same Student, Reading, B1 and existing history. Do not delete
   the earlier test practice or reset any state.
2. Enable the existing local diagnostics and bounded private deep capture only
   with `APP_ENV=development`, `GENERATION_DIAGNOSTICS=true`,
   `GENERATION_DEEP_DIAGNOSTICS=true`. Do not enable deep capture in production.
3. After authorizing the paid action, start **one fresh Reading exercise**.
   Do not Retry, regenerate on refresh or initiate another skill. The maximum
   remains two candidate requests plus one semantic verifier request.
4. Record HTTP status/request ID only. Check the displayed server passage is
   primarily coherent communicated content, not Writing/Speaking/Listening
   directions, a rubric, self-check or Unit Summary. Inspect selection counts,
   buckets and fixed rejection reasons without publishing private text.
5. Confirm five questions follow the unchanged B1 blueprint. Questions must test
   the passage's meaning rather than what to include in an assignment. Confirm
   one-reference Vocabulary/Detail, four options, verifier completion, unchanged
   factual/uniqueness/proposed-key checks and no fourth call. Review all four
   options locally before claiming semantic acceptance.
6. On success, verify one durable practice with backend-only keys. On failure,
   confirm no incomplete practice persists, distinguish suitability/reference/
   semantic/provider failure, retain bounded local evidence and stop without an
   automatic second paid request or policy relaxation.
7. Disable deep capture afterward and report aggregate evidence. Do not commit,
   push, deploy or begin another phase.

This task stops before that future real acceptance action.
