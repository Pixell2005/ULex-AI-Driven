# Writing server-owned source ID implementation

## Outcome

Implemented the approved internal Writing generation contract change, verified offline against the actual current working tree. Real provider reliability remains unverified. No real generation, evaluation, STT/TTS, Supabase test mutation, migration, deployment or Git staging operation was performed. Historical campaign ledgers were not opened, unlocked or reused.

## Catalog algorithm and limits

The existing route still authorizes the Teacher material, downloads/extracts its private PDF server-side, and selects the existing contiguous source window. The new Writing-only builder receives that window and examines at most its first 12,000 characters.

It scans original lines with character offsets. Blank lines delimit paragraphs; adjacent explicitly labelled dialogue turns may remain together across blank lines. Recognized metadata/heading/page/artifact lines separate units and are excluded. Units never bridge an excluded line. Each offered excerpt is a direct original string slice, retaining internal Unicode, punctuation and whitespace. There is no paraphrase, fuzzy matching or normalization-based acceptance.

Limits are 24 excerpts, 1,500 characters per excerpt and 12,000 offered excerpt characters in total. Whole units exceeding the excerpt limit are skipped. An apparently cut final unit at a full window boundary is skipped. Units are never shortened solely to fit these limits. If no usable unit remains, generation fails before provider client construction. Short grammar examples, dialogue, narrative, procedures and academic passages are covered by positive controls.

This is a bounded structural/readability gate, not semantic assessment. A long unsegmented paragraph/dialogue may be rejected conservatively even if a human could select a useful smaller passage. Explicit speaker-label detection is a formatting heuristic, not a guarantee of conversational completeness. These limitations should be checked in later material/pedagogical review.

## Opaque IDs, isolation and resolution

Each offered occurrence receives `w_` followed by 32 lowercase hexadecimal characters from `secrets.token_hex(16)` (128 random bits). Collision handling is bounded and fails closed. IDs contain no owner/material/account information.

A frozen invocation-local catalog retains an immutable tuple of exact excerpt records, the bounded source SHA-256, the owner/material/action/CEFR binding and an invocation token. There is no global lookup, cross-request catalog cache or database ID storage. The same catalog is reused through the existing three internal attempts. A subsequent invocation creates new IDs. Successful persisted-action recovery retains its existing behavior and does not depend on ephemeral IDs.

Resolution validates the returned ID's type/format and membership in the current offered set, invocation identity, canonical request binding, source digest, unique occurrence, integer span bounds and exact `source[start:end] == quote`. The selected quote must still pass Writing's content gate. Duplicate identical text at different positions has separate IDs and offsets; selecting the later occurrence retains that exact occurrence rather than searching for the first matching quote.

Unknown IDs are rejected; no arbitrary default excerpt is substituted. Model-generated quote text is never accepted as a fallback. Internal provenance failure stops successful persistence; a failure during post-provider resolution is reported as a controlled infrastructure failure without further provider attempts.

## Provider contract and budgets

The Writing task candidate now contains exactly:

```json
{"objective":"...","requirements":["..."],"source_id":"<one offered ID>"}
```

The generator receives only the offered IDs and exact excerpt context under `source_catalog`, alongside the existing bounded recent-question/score context. It does not receive a duplicate full source window. Explicit JSON-mode instructions, English-only task instructions, material relevance, Student-visible requirements, server word policy and CEFR adaptation are retained.

The model setting and Chat Completions endpoint are unchanged. Maximum generation attempts remain three; SDK retries remain zero; timeout remains 45 seconds; output budget remains 6,000 tokens and temperature 0.8. No verifier or additional provider call was introduced. Writing evaluation code and its existing call budget are unchanged. Real application/provider/evaluation/STT/TTS requests in this task: zero.

## Persisted/public envelope and historical compatibility

Only the internal provider candidate schema changes. Server-resolved evidence populates the existing source object: `sha256`, `quote`, `start`, `end`. Task identity, owner/material association, CEFR snapshot, objective, requirement IDs/kinds/text, rendered question, instruction and word policy retain their existing format.

The durable task envelope continues using its existing version 1 and `_ulex_writing_task_v1:` prefix within the Writing v3 architecture. This is separate from Writing review/assessment versions. Ephemeral IDs are absent from the saved envelope and public response. Public source/owner stripping is unchanged.

The existing validate/encode/decode/public/load functions and evaluation/review consumers remain unchanged. Old plain-instruction pending exercises retain their explicit legacy path. Already saved envelopes decode without constructing a catalog. Writing v1/v2/v3 review, Result and History compatibility regressions pass. The production HTTP generation route supplies server-owned Writing identity and uses the new candidate path; pre-existing legacy parser test paths were not converted into quote fallbacks for that route.

## Diagnostics and retry

New fixed reasons cover `SOURCE_ID_MISSING`, `SOURCE_ID_INVALID`, `SOURCE_ID_UNKNOWN`, `SOURCE_CATALOG_EMPTY` and `SOURCE_PROVENANCE_INVALID`. Pre-provider catalog failures have safe aggregate metadata without an invented provider attempt. Per-attempt diagnostics retain the existing JSON/schema/envelope flags and no-persistence flag.

Reason-aware retry uses fixed allowlisted messages within the existing three-call limit. It never echoes arbitrary provider content or identifier values. No raw source, private ID, provider body or credential is logged. Tests check that offered text and identifiers are absent from trace/public/saved output as applicable. Historical diagnostic reasons remain available for interpreting previous evidence; historical records are not rewritten.

## Offline evidence

Before editing production, the prior synthetic control reproduced three `SOURCE_NOT_EXACT` rejections with no successful practice persistence. It did not inspect historical private text or determine the historical textual differences.

The new source-ID module contains 74 tests. Coverage includes valid/missing/null/wrong-type/malformed/unknown/foreign IDs; exact duplicate occurrences; source/request/owner/material/action/CEFR binding; tampered digest/text/offsets; catalog stability; bounded collision failure; metadata exclusion; size/window boundaries; Unicode/numbers/negation preservation; synthetic PDF extraction; zero-provider cases; invalid-then-valid repair; three invalid attempts; controlled internal failure; and actual route/SDK/persistence behavior.

The material matrix runs all six supported CEFR levels (A1–C2) across grammar, dialogue, narrative, procedure, academic and Unicode sources: 36 actual mocked-SDK generation/route/persistence cases. The authoritative profile fixture supplies each level, independently of the client request level. Existing transport tests check SDK retries and timeout.

Obsolete Writing provider fixtures were changed explicitly to select a currently offered synthetic ID. Invalid IDs are not repaired by the fixture helper. Existing structural/content/evaluation safety tests remain active. Historical preservation manifests were left intact; a separate three-file source-ID delta supplies exact current hashes and verified pre-change bytes for historical source assertions only. Functional tests execute current production code.

| Check | Result |
|---|---|
| Pre-change exact-copy rejection control | PASS: three rejected attempts, no successful persistence |
| Focused Writing/generalization/Reading/Listening/Speaking | 1,076 passed; zero failures/errors/skips |
| Full backend | 2,749 executions passed; 2,736 unique IDs; 101 modules; zero failures/errors/skips |
| Full frontend, existing unfiltered configuration/default workers | 638 passed, 47 files; zero failures/skips |
| TypeScript | PASS |
| Production build | PASS; output outside repository; existing large-chunk warning |
| Python in-memory compilation | PASS, 233 files; no pyc written by the check |
| Unstaged diff check | PASS |

The backend total increases by the 74 new source-ID tests from 2,675 executions/2,662 unique IDs. The pre-existing 13 duplicate executions remain. No existing suite was filtered to obtain a passing full result. An initial focused failure exposed an obsolete synthetic Writing response in the history-fallback audit; that fixture was updated to the offered-ID contract, and all focused/full checks subsequently passed.

The final TypeScript command was initially prevented from executing because automatic approval review hit a usage limit. After the operator asked to continue, the same authorized offline check ran and passed. No safety rejection was bypassed.

## Exact production and supporting changes

Production files changed:

1. `backend/app/services/writing_source.py` — exact-span catalog, local bindings, opaque IDs and resolution.
2. `backend/app/services/writing_task.py` — new internal candidate/prompt, server-resolved envelope evidence and bounded safe repair.
3. `backend/app/core/writing_generation_diagnostics.py` — fixed catalog/ID reasons and safe retry instructions.

Existing test-support files updated:

- `backend/tests/test_writing_generation_transport.py`
- `backend/tests/test_writing_envelope_diagnostics.py`
- `backend/tests/test_writing_v3.py`
- `backend/tests/test_phase16e2a_security.py`
- `backend/tests/test_reliability_audit.py`
- `backend/tests/writing_v3_test_support.py`

New unstaged files:

- `backend/tests/test_writing_source_ids.py`
- `backend/tests/writing_source_id_test_support.py`
- `backend/tests/writing_source_id_preservation.json`
- This report.

Reading, Listening, Speaking, evaluation/review production code, frontend, Supabase and prior independent preservation manifests retain their pre-task bytes. Final machine-readable preservation evidence is stored externally alongside baseline and regression reports in `writing-source-id-implementation/verification.json` under this chat's visualization workspace.

## Git preservation and real-test decision

Verified final baseline: branch `backup/reading-phase16f-stable`, HEAD `258e73bb57575b088ecc2f1deb1b3bf7347a6b9a`, 247 staged paths and staged binary-diff SHA-256 `8a3820051c12b46ec10535ecf24f593222f7403ccca10472d992d2cadc545c48`. Final verification confirmed these values: 1,183 unrelated existing files retain their baseline bytes; only the nine approved existing implementation/test-support files plus the four listed additions changed. No previous file was deleted. All implementation changes remain unstaged.

Offline evidence justifies review of a NEW guarded single-generation Writing pilot. It does not authorize execution. A new campaign, fresh ledger, preflight and explicit operator authorization would be required. No evaluation or additional scenario should be inferred from that future review.

Selecting a valid ID proves source membership and exact provenance. It does not prove that generated objectives/requirements are entailed, pedagogically useful, English/CEFR appropriate in every case, or reliably produced by the real model. Those remain real-provider/human-review obligations. No claim is made that the historical real failure has been retested successfully.

ULex WRITING SOURCE ID IMPLEMENTATION COMPLETE — OFFLINE VERIFIED, REAL RETEST REVIEW REQUIRED
