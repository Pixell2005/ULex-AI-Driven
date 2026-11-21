# Real server-passage deep capture analysis

Verdict: **ROOT CAUSE CONFIRMED — PROVIDER CONTRACT DOMINANT**.

This verdict identifies the largest confirmed portion of this request's rejections. It does not classify all residual semantic failures as model errors. Exact reference subreasons remain limited by missing diagnostic provenance. This turn is analysis only; no implementation or paid request was performed.

## 1. Capture integrity

The requested local capture exists, matches the supplied request ID, is 91,380 bytes and reports `truncated=false`. All **21 rejected candidates** are represented: nine `INVALID_OPTIONS`, seven `ANSWER_NOT_SUPPORTED`, four `EVIDENCE_NOT_IN_PASSAGE` and one `INVALID_STRUCTURE`. No candidate or size-cap omissions were found. There is also one matching normal metadata trace.

Important distinction: all rejection records are present, but not all original provider fields are retained. The deep schema omits evidence-ID arrays, raw row indexes, original row envelopes and fixed reference-rejection subreasons. It also clips options to at most four. Consequently, capture completeness does not guarantee complete reference-failure adjudication. The nine three-option records are not affected by that clipping: a captured three-item list demonstrates an original three-item list.

Private content was read only locally. No passage, source text, questions, option strings, answer keys, evidence excerpts, identities or secrets were printed/exported. The file was not changed; a before/after digest comparison during inspection passed.

## 2. Server-authoritative passage success

Normal metadata records server selection true, provider selection false and shared passage failure false on all three attempts. All capture records have an identical displayed passage, and the captured passage snapshot agrees with that server-owned text. Its size is 1,537 characters; regenerating its catalog yields 39 units. The normal source-side count is 337.

Code fixes Reading passage/instruction before candidate validation and does not invoke shared provider-selector resolution for Reading. Provider replacements cannot determine the passage. All 32 observed R-reference occurrences were validated against that local catalog; unknown references were zero. Legacy quote-only paths were not used in this run.

The former provider-selected-passage consistency defect can be considered **closed for the new Reading architecture**. This request failed for later candidate constraints and grounding, not shared passage selection.

## 3. Candidate accounting

| Attempt | Returned | Newly parsed | Cumulative retained | Rejections |
|---|---:|---:|---:|---|
| 1 | 10 | 1 | 1 | 1 structure, 3 references, 5 grounding |
| 2 | 8 | 0 | 1 | 6 options, 2 grounding |
| 3 | 4 | 0 | 1 | 3 options, 1 reference |
| Total | 22 | 1 | 1 | 21 |

Provider calls all succeeded. No set achieved five-type coverage, and persistence was not reached. History-similarity counters were zero; history evaluation follows successful final-set construction, so those zeros are not evidence that all rejected candidates were tested for novelty.

## 4. All nine INVALID_OPTIONS cases

Fixed mechanism: **three options instead of exactly four — 9**. Six occurred in attempt 2 and three in attempt 3. Every affected record contains three nonempty strings, all distinct under the actual normalization rule, with no option redaction. The failures are not duplicate-normalization artifacts, semantic duplicate screening or a key-index validator category.

Classification: **genuine provider contract violation — 9; parser/schema incompatibility — 0 confirmed; false validator positive — 0 confirmed**. The parser rejects the three-item list before checking its answer locator. It does not manufacture or discard an option to create this failure.

One additional reference-rejected candidate also contains only three options. Reference handling runs first, so that extra violation is hidden behind its primary reference error. Thus **ten distinct rejected candidates demonstrably violate the four-option requirement**, while only nine have that primary category. This overlap must not be counted twice in the 21-primary-rejection totals.

The current Reading response example contains four quoted option strings; the system requires four distinct plausible options and one integer answer locator in range. Top-up requests do not override this with a three-option rule. No contradictory option schema was found. The prompt could state exact array length/string type more formally, but it already requires four and its example agrees with the parser.

## 5. Five candidate-reference failures

Reference-failure counts are four in attempt 1, zero in attempt 2 and one in attempt 3. They account for the four passage-category rejections plus the one structure-category rejection. All 32 individual reference occurrences were catalog-valid; reference validity is separate from selection admissibility.

The capture omits the original reference arrays and per-row failure reasons. Therefore **the exact five-way mechanism breakdown cannot be recovered conclusively**. It is not acceptable to label all four passage-category failures as unknown IDs or literal membership failures.

The applicable resolver rules are: one/two-entry shape, unique references, two-unit type permission, adjacency, and consistency of any explicit quote fields. At the `INVALID_STRUCTURE` branch, the code has two reference reasons: duplicate IDs or two-unit use for a forbidden type. The captured affected question type is detail, which is restricted to one unit. Both possible branch violations contradict the documented contract, although the omitted array prevents direct branch confirmation. This is one confirmed structural contract failure, not a proven parser mismatch.

No nonempty explicit source/displayed quote was preserved in any of the five reference-failed records. A conflicting nonempty extra quotation is not evidenced. Because absent fields and explicit null/non-string fields both become null in this capture, malformed extra quotation fields cannot be excluded. The missing arrays similarly prevent definitive duplicate/adjacency/shape counts.

## 6. Why valid IDs can produce EVIDENCE_NOT_IN_PASSAGE

The category is overloaded in `resolve_reading_row`. It is used for non-adjacent selections, invalid reference shape/cardinality/catalog lookup, and conflicting explicit quotations, before an excerpt is passed to the answer validator. Catalog membership alone does not satisfy those additional rules.

All five reference-failed records lack a resolved excerpt and have not visited grounding. The failure occurred before a server-resolved quote was captured, rather than demonstrating that an exact constructed quote was absent from the passage.

For all **16 records with resolved excerpts**, both source/displayed excerpts agree, are exact substrings of the captured passage, and pass normalized membership. All 39 regenerated catalog offsets map exactly onto that passage. **No resolved-span construction or catalog-boundary corruption was observed.** Exact membership should not be weakened. A future fixed reference-subreason would distinguish admissibility errors from actual missing-text errors.

## 7. Multi-unit analysis

Normal metadata counts ten multi-unit attempts: four, three and three across the respective attempts. Five captured resolved excerpts contain two local units; eleven contain one. All five resolved two-unit excerpts occur in option-rejected candidates; they do not reach grounding. Their exact spans and intervening whitespace remain valid passage substrings.

All seven grounding-rejected candidates cite a single unit, so their failures are not demonstrated arbitrary two-unit joining defects. The retained candidate is not captured in the rejected-only file. Without its original references and the failed reference arrays, the remaining multi-unit attempts cannot be assigned conclusively to individual reference failures or the retained row. Adjacency/type permission for the five successfully resolved multi-unit rows passed the resolver's existing checks. The other rows' exact adjacency decisions remain a provenance gap.

## 8. Seven ANSWER_NOT_SUPPORTED adjudications

Classification after conservative local structural analysis:

| Classification | Count |
|---|---:|
| Confirmed genuine unsupported model answer | 0 |
| Confirmed complete false validator rejection | 0 |
| Inconclusive semantic support | 7 |

All seven have complete resolved excerpts with valid exact membership, and all fail at source-side matching before the passage-side answer check. Six have zero normalized answer-anchor overlap with the cited excerpt; one has one overlapping anchor but several missing anchors. These facts explain the deterministic rejection but are not sufficient to adjudicate natural-language paraphrase or entailment.

No missing anchor is merely a member of the validator's grammatical-word set. No quoted excerpt contains a line break, and whitespace-only joining changes none of the seven outcomes. One case has a possible simple inflection match for one missing anchor, but other anchors remain missing; that isolated morphology observation does not establish a complete false rejection.

Some missing anchors occur elsewhere in the displayed passage. Their presence elsewhere does not establish that the cited evidence supports the answer, or that the relevant subject/object and relationship match. No arbitrary cross-clause union or automatic synonym inference was used to declare these candidates valid or invalid semantically.

These cases remain inconclusive, not silently relabeled as model errors. The capture is preserved for further local semantic adjudication if necessary; no new real request is needed to acquire these same seven candidates.

## 9. Entity failures

Three secondary entity failures were captured. In all three, the detector marks an initial capitalized answer token as an entity, and the cited excerpt does not establish that detected identity under the current rules. There is no directly matching lowercase evidence token demonstrating the earlier simple capitalization artifact.

Counts: **wrong real entity confirmed — 0; common-noun/capitalization false rejection confirmed — 0; contextual-reference false rejection confirmed — 0; unresolved entity/support adjudication — 3**. Initial capitalization alone cannot prove proper-name status, nor can it prove a false positive. The other missing answer anchors also prevent declaring the whole candidate supported after removing that entity classification.

## 10. Lexical failures

Four secondary lexical-support failures were captured. All four have zero normalized anchor overlap with their chosen excerpt. Grammatical-word removal, numeric equivalence and simple whitespace joining do not resolve them. No complete inflection-only recovery was established.

Counts: **confirmed missing-fact violations — 0; confirmed bounded paraphrase/inflection false rejections — 0; inconclusive lexical/semantic relationship — 4**. The available structural checks do not prove whether these are unsupported descriptions, main-idea abstraction, conservative inference or legitimate paraphrase. No synonym expansion or semantic loosening is justified from these counters alone.

## 11. INVALID_STRUCTURE

One case fails during candidate reference handling. Its four captured options are distinct and nonempty; its type is restricted to single-unit evidence. The exact branch is not recorded. The reference resolver can produce this category for duplicate references or forbidden two-unit type use; both violate the prompt's explicit uniqueness/type rules. An exact duplicate-versus-type count is unavailable, and no generic row/index mismatch is evidenced by the reference-failure accounting.

## 12. Top-up contract

The initial attempt includes two rows per B1 type and retains one detail candidate. All eight second-attempt rows and all four third-attempt rows are from the remaining four types: main idea, vocabulary, cause/effect and inference. No blueprint-mismatch category was recorded. The current generation code requests only those missing types and keeps the same passage/catalog for every attempt.

The original complete provider prompts are not retained, so exact historical bytes cannot be inspected. The current initial/top-up code and observed type counts agree. Top-ups do not request three options. The four-missing-type budget asks for ten alternatives; the provider returned eight then four, within the parser's accepted pool size but below the requested redundancy. Conflating type count with option count is a possible hypothesis, not an established cause. No corresponding schema contradiction was found.

## 13. Confirmed implementation findings

- No runtime passage-selection, exact-span, literal membership or options-parser incompatibility was confirmed.
- Confirmed diagnostic limitation: reference arrays/subreasons and original row indexes are absent. All 21 records exist, but five reference mechanisms cannot be fully distinguished.
- Confirmed category ambiguity: `EVIDENCE_NOT_IN_PASSAGE` also represents adjacency/extra-field admissibility errors. It does not always mean literal text membership failed.

These are observability/classification findings, not permission to bypass reference restrictions or rewrite the validator.

## 14–17. Confirmed proportions and remaining uncertainty

Primary structural violations: nine three-option failures plus one reference-structure failure. One additional distinct reference-rejected row also has three options. Thus **at least 11 of the 21 rejected candidates (52.4%) have a confirmed documented structural contract violation**. One of those overlaps a primary reference category; the primary-category sum remains 21.

This is the basis for **provider contract dominant**. It does not assert a semantic root cause for the remaining candidates. Confirmed complete validator false rejections: zero. Confirmed genuinely unsupported semantic answers: zero. Seven semantic cases remain inconclusive; four passage-category subreasons and the exact structure branch retain diagnostic uncertainty, with one of those reference rows already counted for its independent option violation.

The largest primary category is insufficient option count, concentrated entirely in top-ups. Structural/provider output is the strongest confirmed remediation target. No evidence justifies calling deterministic grounding the dominant cause or claiming the entire request was caused by one implementation bug.

## 18. Minimum remediation recommendation — not implemented

1. Enforce/document the objective response shape mechanically, particularly exactly four nonempty distinct strings and the integer answer locator. Prefer an API-supported strict schema if compatible with the configured provider; otherwise use an explicit local contract and existing safe rejection. Do not synthesize distractors or relax the four-option rule.
2. Add fixed reference subreasons and bounded shape facts to diagnostics: list length, duplicate flag, adjacency flag, allowed-type flag and explicit-quote-field consistency. Preserve privacy; normal logs need no actual IDs or excerpts. Capture original option-count/type facts before clipping. Use offline fixtures for each rejection branch before any further paid acceptance.
3. Retain server passage authority and exact membership. Separate reference-admissibility diagnostics from literal membership errors.
4. Continue local adjudication of the existing seven semantic cases before proposing any bounded grounding allowance. Require invented positive/adversarial fixtures. Do not lower thresholds, add broad synonyms or infer new relationships from low overlap.
5. Verify initial and top-up shapes and redundant budgets offline. Preserve three calls, independently retained valid candidates, transactional persistence and answer-key privacy.

No recommendation was implemented in this turn. Prompt, parser, option checks, grounding, evidence units, selection and top-up strategy remain unchanged.

## 19. Another paid call

**No additional paid call is necessary for this investigation.** The confirmed option failures are reproducible offline, and the current capture already holds all seven semantic failures. Missing provenance cannot be recovered by pretending it was captured; it should first be repaired and tested offline in a separately authorized implementation turn. Do not issue a new real request merely to fill the gap.

Only this sanitized report, a local metadata-only analysis script and its sanitized count/boolean output were added under `docs/`. No production files changed and no full test/build rerun was necessary for this analysis-only turn. No private capture was deleted or exported. No commit, push, deployment or Phase 16F.3 work occurred. Stop here.
