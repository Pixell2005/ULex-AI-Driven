# Speaking S5: server-authoritative evidence

## Baseline and scope

Branch: `backup/reading-phase16f-stable`. Starting checkpoint: `7ccfed9de7851e8f4e313371040b84d095d3ee02` (`checkpoint: add safe Speaking generation diagnostics`). Tracked working tree was clean before this task; existing untracked historical evidence was retained.

All verification was offline with synthetic material and mocked provider/database boundaries. No real generation, transcription, TTS, live Supabase access, failed-action retry, migration, deployment, commit or push was performed. No frontend production code or real `.env` changed.

1. **Confirmed root cause.** Request `5ca09c4b-1330-4536-bf0a-04fbe15ee47f` selected a usable 1,449-character block from 9,455 extracted characters, with 31 eligible blocks. Both generation responses had valid envelopes/JSON but failed exact quote membership (`QUOTE_NOT_FOUND`, `source_quote`, `ZERO`). There were two generation calls, zero verifier calls and a safe HTTP 422 `generation_invalid`. The supplied diagnostics establish the failed handoff; they do not establish the precise punctuation/paraphrase difference in either private candidate.

2. **Previous architecture.** The provider authored `source_quote` and the server required exactly one literal occurrence. This forced the model to copy source wording and formatting before any task could reach semantic verification. The validator correctly rejected ungrounded text; its exactness was retained for the legacy/internal helper.

3. **New architecture.** The server selects the same authorized Speaking block, constructs an evidence catalog before provider setup, and gives the provider local IDs plus their verbatim spans. The provider selects an ID. Only the server's catalog entry supplies the persisted quote. The production generation module exclusively calls `prepare_evidence`; it cannot fall back to legacy provider quote matching.

4. **Catalog algorithm.** Scan the already selected block in source order. Exclude known metadata, URL/copyright, instruction, glossary/reference and assignment lines. Excluded or labelled lines break contiguous prose runs. Within a prose run, select complete punctuation-terminated sentence spans, preserving interior PDF line wraps, spaces and decimal punctuation. Labelled dialogue turns require at least two distinct labels and a conversational first/second-person, greeting/politeness or question cue; this prevents ordinary multiple glossary definitions from being treated as dialogue. Select complete turns as exact spans. Units require at least five alphabetic words, an English function-word cue and terminal punctuation. No omitted line is bridged, no text is rewritten, and no unrelated units are stitched together. IDs are deterministic local `E1` through `E24`, assigned in accepted source order; every entry carries exact start/end offsets into the selected block.

5. **Exact limits.** Selected source: at most **4,000 characters**. Catalog: at most **24 items**, **800 characters per item**, **4,000 total evidence characters**. Generation sends that selected source plus the bounded catalog, so source/evidence text contributes at most 8,000 characters before JSON encoding; existing bounded history and instructions remain. It never sends the entire PDF. No catalog means a local `SOURCE_UNUSABLE` failure before client setup and zero provider calls.

6. **Provider contract.** Exactly `question` (1,000-character limit), `instruction` (500), `evidence_id` (exact catalog key), and `expected_response_context` (400). Strict JSON parsing, duplicate-key/non-finite rejection, response-envelope checks and exact field-set validation remain. Extra `source_quote` or other fields are rejected.

7. **ID validation.** Lookup is exact and case-sensitive, with no trimming, normalization, fuzzy matching, nearest sentence, paraphrase repair or unknown-ID mapping. Non-string and unknown values reject the candidate. After lookup, the server mechanically checks the original source slice against the catalog quote. Repeated identical source sentences are disambiguated by their server-owned offsets, rather than by model text or a first-occurrence search.

8. **Semantic preservation.** `speaking_semantics.py` is unchanged. All nine task checks remain mandatory: `task_grounded`, `evidence_supports_task`, `english_suitable`, `cefr_suitable`, `speaking_suitable`, `answerable_from_material`, `not_trivia_only`, `not_yes_no_only`, and `no_unsupported_source_claim`. The verifier receives the resolved exact quote, surrounding context, task/instruction, expected context and server CEFR. Local English/productive/yes-no checks are shared unchanged between the new and legacy preparation paths. CEFR expectations, server-assigned session level and feedback semantics are unchanged.

9. **Provenance preservation.** S3 version 1 keeps the same fields: version, level, task, instruction, quote, context, quote_start, quote_end and expected_response_context. Context is the exact quote plus up to 350 surrounding characters on either side; offsets are translated from block coordinates to context coordinates and validated mechanically. The existing private action instruction envelope persists atomically. IDs/catalog are not persisted or returned to the browser. Encoding/decoding, owner/session/task/level checks, legacy loading and public response stripping are unchanged; no backfill or S4 UI change.

10. **Diagnostics.** Added allowlisted `EVIDENCE_ID_INVALID`, the known field `evidence_id`, top-level `catalog_item_count` (0–24), and per-attempt `evidence_id_valid`, `selected_evidence_length` (0–800), and `selected_evidence_index` (0–24). Only numeric/boolean facts are retained; unknown raw IDs, source/evidence text, provider output, transcripts and credentials are never copied to diagnostics. Existing fixed categories, stages, call kinds and failure-safe logging remain. Legacy quote categories remain available but are not used by new generation.

11. **Call budget and history.** Normal success is GENERATION → TASK_VERIFIER. Maximum is two such pairs, four logical calls. A local rejection skips that verifier and allows only the existing second candidate. Malformed verifier/provider failure remains safe HTTP 502 without additional generation. SDK retries remain zero and timeout remains 45 seconds. Grounding, CEFR and productive suitability precede history variation/novelty; a previously valid candidate can remain the history fallback. No new calls or retry loop were added.

12. **Security/privacy.** Authorization, Active Student ownership, private PDF extraction, server CEFR and transcript authority are untouched. Browser responses contain the existing task/instruction only, with no catalog, ID or private evidence. Tests cover public HTTP 422/502 errors, no failed-candidate persistence, atomic private snapshot/public recovery, privacy sentinels, disabled diagnostics and broken diagnostic sinks. S1 CAS/receipt/deterministic score, S2 media/STT, S3 feedback, and S4 saved review paths remain protected by existing regression suites and production-file preservation checks.

13. **Exact production files changed.**
    - `backend/app/services/speaking_source.py`: bounded catalog, exact ID resolution, shared local productive checks; legacy quote helper retained for internal compatibility.
    - `backend/app/services/speaking_generation.py`: catalog creation, evidence-ID prompt and new preparation boundary.
    - `backend/app/core/generation_diagnostics.py`: fixed evidence-reference category and bounded structural facts.

    No changes to `speaking_semantics.py`, `openai_service.py`, routes, evaluation/STT, frontend, Reading, Listening, Writing, Auth or migrations 001–009. The new preservation test compares all other tracked backend application/frontend source/Supabase files against the starting checkpoint, including verification of Git LFS object hashes.

14. **Tests added/changed.** Added `backend/tests/test_speaking_evidence_authority.py` with 22 tests covering prose/dialogue, exact offsets and whitespace, line wraps/decimals, artifacts/glossary/fragments, bounds, unknown IDs, extra fields, repeated spans, tampered offsets, private snapshot/public response, real-failure architecture regression, all nine semantic rejection gates, bounded repairs, malformed JSON/verifier, zero-call material rejection, diagnostics privacy and preservation. Updated only Speaking generation fixtures in `test_speaking_s3.py`, `test_speaking_s5_diagnostics.py`, `test_phase16f1_generation.py`, `test_critical_reliability.py`, and `test_reliability_audit.py`. Legacy quote validation and feedback fixtures remain. The old generation prompt-equality assertion was replaced because the provider contract intentionally changed; unchanged legacy behavior, verifier contract, call budget, privacy and unrelated production code remain independently checked.

15. **Regression results.** Final results and evidence links are recorded below. Test runners redirect generated evidence to task-specific files, preserving historical reports. Process-only Listening defaults were `LISTENING_NARRATOR_VOICE=alloy` and `LISTENING_TTS_SPEED=1.0`; no `.env` edit.

    | Check | Result |
    |---|---|
    | Focused evidence-authority + Speaking S1–S5 | **151 passed**, including 22 new targeted tests |
    | Full backend | **743 passed**, 0 failures/errors |
    | Full frontend | **393 passed**, 29 test files |
    | TypeScript `tsc --noEmit` | PASS, exit 0 |
    | Python `compileall app tests` | PASS, exit 0 |
    | Production Vite build | PASS, exit 0 |
    | `git diff --check` | PASS, exit 0 |

    Evidence: `speaking-s5-evidence-focused-run.txt`, `speaking-s5-evidence-backend-run.txt`, `speaking-s5-evidence-frontend-run.txt`, `speaking-s5-evidence-typescript-run.txt`, `speaking-s5-evidence-compile-run.txt`, `speaking-s5-evidence-build-run.txt`, and `speaking-s5-evidence-diff-run.txt`. Added local helpers: `speaking-s5-evidence-backend-check.py` and `speaking-s5-evidence-evidence-redirect.cjs`; generated suite/fixture evidence also uses the `speaking-s5-evidence-*` prefix. These and this report remain uncommitted.

16. **Migration conclusion.** No migration is necessary. Existing private action storage can hold the unchanged version-1 provenance snapshot. Migrations 001–009 and existing saved sessions are unchanged.

17. **Remaining limitations.** This fixes the confirmed provider-quote ownership defect offline; real-provider end-to-end success is not yet established. Catalog suitability is a bounded structural heuristic, not a grammar parser: unusual abbreviations, punctuation, labels, very short turns or dialogue without conversational cues can be conservatively excluded. Surrounding context can have clipped edges; the unchanged semantic verifier must reject tasks requiring missing facts or unsupported concepts. Selecting the first 24 eligible spans limits choice in unusually dense blocks. The build retains the existing non-blocking warning for a minified chunk larger than 500 kB. No live fixture or paid flow was used to validate this task.

18. **Exactly one later controlled generation.** Authorized after these offline checks: restart/reload the local backend on this branch, keep development/test diagnostics enabled using existing configuration, then perform exactly one new owned Speaking generation for the authorized material using the server-assigned B1 level and a new action. Capture only the opaque request ID, safe public outcome and structural diagnostic counters/categories. Expected ordinary path: valid catalog → valid ID → exact server quote → semantic verifier → private persistence/public task. An existing action may recover its prior persisted result, so it does not exercise the new contract. If the new action fails, stop and inspect safe diagnostics rather than retrying. Do not transcribe/evaluate or issue additional paid calls as part of this single generation check. This report does not claim the controlled generation was executed.

SPEAKING S5 EVIDENCE FIX COMPLETE — ONE CONTROLLED GENERATION AUTHORIZED
