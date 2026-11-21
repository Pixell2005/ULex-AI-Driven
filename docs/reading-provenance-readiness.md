# Reading provenance-completion readiness

**PROVENANCE COMPLETE — READY FOR ONE CONTROLLED DEEP READING CAPTURE**

Instrumentation only. This means the specified provenance is now available for
a future opt-in capture; it does not establish semantic root cause or Reading
acceptance. No real provider call was made or scheduled.

Branch: `development`. Existing working tree changes were preserved. No prompts,
strict response schema, passage-selection algorithm, grounding/entity/lexical/
relevance/reference rules, blueprint/top-up logic, persistence, history, material,
or CEFR were changed. No commit, push, deployment or Phase 16F.3 work occurred.

## 1. Missing provenance

The previous real capture contained reference count and an adjacency boolean,
but no selected positions or resolved excerpts for the ten references rejected
before resolution. Consequently a one-unit gap and a distant pair were
indistinguishable. Accepted blueprint coverage also had to be inferred from
rejected rows, and normalized grounding counts were not explicit private fields.
The previous capture remains untouched; this instrumentation cannot retroactively
recover missing positions in it.

## 2. Implementation

The Reading resolver invokes the harmless private `reading_references` hook
after existing catalog validation and sorting, immediately before its unchanged
multi-unit type/adjacency checks. Known, unique one/two-unit references therefore
have private provenance even when REFERENCE_NON_ADJACENT rejects the candidate
before `deep.resolved_evidence` runs. Unknown, malformed, duplicate and overbound
arrays do not fabricate positions.

The hook observes already-computed positions; it does not select, resolve,
repair, accept or reject evidence. All new private hooks catch diagnostic
exceptions. Grounding metadata is derived when an existing rejected-candidate
record is finalized. Retained-type observation follows existing retained-list
updates and initializes each attempt with its carried-forward coverage.

## 3. Private versus normal boundary

Selected positions, span/gap facts and grounding provenance are private only.
Normal traces receive only `retained_blueprint_types_after_attempt`, filtered
to allowed CEFR blueprint enum names and deduplicated/bounded to five types.
Existing normal fixed reference-reason/fact metadata remains unchanged. No new
normal IDs, text, answers, options, excerpts, identity, headers or tokens exist.
Optional normal gap aggregates were not added.

Private capture still requires both diagnostic flags and development/test
environment. Production cannot create a private capture. The output is local
and Git ignored, verified with `git check-ignore`. Existing caps remain unchanged:
30 rejected candidates, 256 KiB, 3,000 characters per string, 40 items per
collection. No extra full-passage copy or original PDF was added. Bounds and
the truncated indicator must still be checked on a future real capture.

## 4. Private gap/distance fields

Each observable known reference set contains `reference_provenance`:

| Field | Meaning |
| --- | --- |
| selected_catalog_positions | Sorted zero-based passage-local indexes, one or two integers |
| reference_count | One or two |
| minimum_position / maximum_position | Bounds of the selected positions |
| index_distance | Maximum minus minimum |
| intervening_unit_count | max(0, index_distance − 1) |
| contiguous_span_character_count | Exact outer offset span, bounded to 3,000 characters |
| paragraph_provenance_available | False with the present catalog |
| same_paragraph | null: unavailable |
| same_or_adjacent_paragraph | null: unavailable |
| paragraph_distance | null: unavailable |

For one reference, min=max, distance=0, intervening=0, and span count is that
unit's exact length. For adjacent pairs, distance=1 and intervening=0.
One intervening unit gives distance=2; two give distance=3. Wide-gap fixtures
verify these fields before rejection. The stored passage and catalog algorithm
allow exact local reconstruction of selected units from these positions without
logging actual IDs.

## 5. Paragraph availability

The current catalog preserves exact character offsets but no paragraph identity.
Line breaks can be formatting, list or sentence boundaries; the instrumentation
does not guess their semantic paragraph meaning. Paragraph fields explicitly
remain unavailable, even for fixtures with blank lines. Same/cross-paragraph
semantic assertions are not claimed. This documented limitation is allowed by
the requested scope and does not prevent exact selected-unit/gap reconstruction.
No catalog or generation redesign was performed to introduce paragraph IDs.

## 6. Retained blueprint trace

Normal attempt records now report exact distinct retained-type coverage.
Private top-level `attempt_progress` records the same enum list per attempt,
bounded to three attempts. Repeated alternatives of one type do not count as
multiple blueprint types. Successful offline progress was verified as:

`[] → [detail] → [detail, main_idea, vocabulary, cause_effect, inference]`.

Failed completion was verified as:

`[] → [detail] → [detail]`.

This removes the need to infer accepted types from rejected rows. It does not
change which candidates are retained or what missing types the provider receives.

## 7. Private answer-grounding metadata

Rejected ANSWER_NOT_SUPPORTED records gain `grounding_provenance` containing:

- normalized_answer_anchor_count;
- supported_anchor_count;
- missing_anchor_count;
- all_missing_anchors_elsewhere_in_display;
- all_missing_anchors_known_morphology_in_cited_span;
- known_normalization_variant_count;
- missing_anchor_scope (`best_single_cited_clause`);
- question type and fixed primary/secondary rejection reasons.

Supported/missing counts use the best single captured normalized cited clause,
including its already-resolved referent names. They do not union arbitrary
clauses, change thresholds or perform semantic entailment. “Elsewhere” means
membership in the full displayed passage under existing normalization; it is
not permission to use those facts as evidence.

Known morphology observation is restricted to aliases already recognized by
the current normalizer with simple inflection surfaces. Distinct lexical-root
synonym aliases are excluded from the morphology count. A boolean about missing
anchors is false when there are no missing anchors, avoiding a vacuous claim of
morphological explanation. The separate variant count can show an already
normalized surface variation that is not the actual cause of failure. These
fields are diagnostic clues, not acceptance decisions or semantic adjudication.
Existing redaction and capture truncation can limit later interpretation.

`answer_grounding.py` was not edited. No new synonyms, stemmer, entity rule,
relevance rule or semantic interpretation was added.

## 8. Behavior parity

Identical mocked responses with diagnostics on/off produce equal:

- provider messages and strict response-format arguments;
- provider call counts;
- authoritative passage and final exercise data;
- candidate rejection decisions and retained progression;
- final HTTP status/body;
- action-recovery/persistence RPC calls and arguments.

Tests cover successful and failed generation, three attempts, private file-write
failure, production gating, one/adjacent/one-gap/two-gap/wide-gap references,
missing paragraph provenance, bounded invalid references, private versus normal
separation, and grounding count/decision parity. The private write-failure path
resets capture context and preserves the application result.

## 9. Checks and totals

| Check | Final result |
| --- | --- |
| New focused provenance suite | 10 passed |
| Full backend, including focused/provider-contract/server-passage/reference/calibration/diagnostics/R-01–R-13 | 308 passed |
| Full frontend | 256 passed across 20 files |
| Isolated SQL/PGlite | 49 passed, 0 failed, 1 skipped |
| TypeScript | PASS |
| Python compile | PASS |
| Production build | PASS |
| git diff --check | PASS |
| Real provider/deep Reading action | NOT RUN |

The first backend run found an overly broad legacy privacy assertion: substring
`blue` also matched the approved new `blueprint` field name. The assertion now
checks the private word as a whole word and retains its other content checks.
The full backend rerun passed; `reading-provenance-checks.json` records initial
failure and final successful rerun, not an unexplained overwritten result.

The SQL skip is actual simultaneous multi-connection contention: PGlite is
single-connection. Existing competing-finalization and locking checks pass.
Production build retains the existing non-blocking >500 kB chunk warning.

Evidence logs and isolated runners are prefixed `docs/reading-provenance-` to
preserve prior reports. Important files are `reading-provenance-focused-run.txt`,
`reading-provenance-backend-run.txt`, `reading-provenance-frontend-run.txt`,
`reading-provenance-sql-evidence.json`, and `reading-provenance-checks.json`.

### Exact source/test changes

- `backend/app/core/deep_generation_diagnostics.py`: private reference positions,
  gap/span facts, enum progression and grounding count hooks.
- `backend/app/core/generation_diagnostics.py`: bounded enum-only retained-type
  field and harmless observation hook.
- `backend/app/services/reading_passage.py`: private observation call before
  unchanged admissibility checks.
- `backend/app/services/openai_service.py`: retained-type observation calls only.
- `backend/tests/test_reading_provenance.py`: ten new focused test methods.
- `backend/tests/test_generation_diagnostics.py`: whole-word private-text check
  accommodating the explicitly requested metadata field name.

No frontend production files, migrations, persistence, prompt/schema builders,
grounding or validation rules were edited. New docs/evidence comprise this
report; `reading-provenance-checks.py`, `reading-provenance-backend-check.py`,
`reading-provenance-evidence-redirect.cjs`, `reading-provenance-sql-check.mjs`;
`reading-provenance-checks.json`, `reading-provenance-expected-catalog.json`,
`reading-provenance-sql-evidence.json`, `reading-provenance-frontend-evidence.json`,
`reading-provenance-suite-phase16f2b-audit-evidence.json`; and run logs with
prefix `reading-provenance-` and suffixes `focused-run.txt`, `backend-run.txt`,
`frontend-run.txt`, `sql-run.txt`, `typescript-run.txt`, `compile-run.txt`,
`build-run.txt`, `diff-run.txt`.

## 10. ONE future controlled action — instructions only

The current local deep flag was confirmed false and was not enabled by this
task. The following is for a separately authorized future action; do not run
it as part of this instrumentation task.

1. Keep the existing test Student, material, CEFR and history. Stop the local
   backend before changing its process environment. Do not deploy these flags.
2. In the local backend terminal, start the development backend with both flags
   explicitly enabled. For this Windows checkout:

   ```powershell
   Set-Location 'D:\daniel\Semester 7\Skripsi 2\ULex\backend'
   $env:APP_ENV = 'development'
   $env:GENERATION_DIAGNOSTICS = 'true'
   $env:GENERATION_DEEP_DIAGNOSTICS = 'true'
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

3. Keep DevTools Network open. In the existing local Student Reading flow,
   perform exactly one normal Generate action. One logical action may make up
   to three provider calls. Do not click Retry or Generate again, refresh the
   flow to create another action, or reset sessions/history.
4. Retain only the response request ID, HTTP status and safe application code.
   Do not share headers, tokens, private payloads or the capture. Locally match
   `X-ULex-Request-ID` with the normal trace and the private JSON filename.
5. Verify the capture exists, request ID matches, and `truncated=false`. Check
   retained enum progression, four-option contract, fixed rejection categories,
   private selected positions/gaps/span counts and grounding provenance. For
   non-adjacent cases reconstruct selected units locally from zero-based
   positions; do not print their IDs or content. Paragraph fields remain null.
   A missing/truncated capture is an observability limitation, not evidence of
   semantic correctness.
6. Stop the backend immediately after the single action completes. Disable the
   deep flag in that terminal, then restart using the normal local startup:

   ```powershell
   $env:GENERATION_DEEP_DIAGNOSTICS = 'false'
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

   Restore any pre-existing environment preferences as appropriate. Confirm the
   deep flag is false before further manual generation.
7. Report aggregate evidence only. If the action fails, stop; do not perform
   another paid attempt or relax a validation rule. Analyze the new provenance
   before deciding any remediation.
