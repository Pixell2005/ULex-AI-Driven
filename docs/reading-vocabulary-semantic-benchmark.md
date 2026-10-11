# Phase 1B — Reading vocabulary semantic model/task benchmark

**BLOCKED — NO SAFE LOCAL MODEL SELECTED**

All four local approaches run on CPU, but none meets the frozen held-out
definition/MCQ safety and recall gate. Production integration is not justified.
This rejects the evaluated model/task/threshold combinations; it does not prove
that every possible local model would fail.

Analysis only on `development`, HEAD
`4be1b920ec6b6b1f7782d01c86759a007aa7cc15`. Baseline:
`docs/reading-vocabulary-semantic-remediation.md`. No application code,
requirements, prompts/schema, passage/reference architecture, history, materials,
CEFR, database or deployment changed. The inherited dirty tree was preserved.
No provider inference/API call, custom model training, commit, push or deployment
occurred. Phase 16F.3 was not begun.

## 1–3. Approaches, licenses and local runtime

All three pretrained models publish Apache-2.0 licensing and English capability.
Only pinned quantized AVX2 ONNX artifacts and local tokenizers/configs were used:

| Family | Model/task | Revision | Artifact + tokenizer/config |
| --- | --- | --- | ---: |
| A | `cross-encoder/nli-deberta-v3-small`: stronger English NLI | `fa2804872c3b4bd748f38c0185cc85775361e735` | 181.16 MB |
| B | `sentence-transformers/all-MiniLM-L6-v2`: sentence embedding/cosine similarity | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | 23.51 MB |
| C | `cross-encoder/stsb-distilroberta-base`: pairwise semantic similarity | `6b71347df6e2b34246b53e06d6bce70ef67de368` | 86.38 MB |
| D | Fixed equal-weight combination of A, B and C, plus bounded definition constraints | Same three revisions | 291.06 MB total |

The [NLI model](https://huggingface.co/cross-encoder/nli-deberta-v3-small)
was trained for sentence-pair inference, not certified dictionary-sense matching.
The [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/raw/main/README.md)
specifies attention-mask mean pooling, normalized 384-dimensional embeddings
and sentence/paragraph similarity uses. The
[cross-encoder model card](https://huggingface.co/cross-encoder/stsb-distilroberta-base/raw/main/README.md)
describes English STS training and a similarity score in [0,1]. Neither similarity
score is a probability of a valid contextual definition.

Model sizes were reported before downloading. Public artifact downloads totaled
291,055,087 bytes and stayed in the temporary probe folder, outside the repository.
Revisions, exact sizes and SHA-256 hashes are in
`reading-vocabulary-benchmark-artifacts.json`. No large generative model was
downloaded; no hosted inference was used.

The isolated Phase 1 runtime was reused: ONNX Runtime 1.22.1, tokenizers 0.21.4,
numpy 2.2.6 and its temporary dependencies, approximately 192.82 MB on disk.
No additional package installation or backend dependency change was needed.
Combined new model assets plus shared packages occupy approximately 483.88 MB;
this excludes the earlier xsmall model retained from Phase 1.

Actual runtime: Windows x64, **Python 3.13.2**, two CPU inference threads,
CPUExecutionProvider, local tokenizer files, maximum 256 tokens. Python 3.13.14
is not installed/verified in this environment. Successful actual inference
demonstrates compatibility here; it does not establish every Windows deployment.

| Approach | Load time | Median / p95 per four-option MCQ | Process peak working set |
| --- | ---: | ---: | ---: |
| A NLI | 1.69 s | 66.89 / 91.18 ms | 419.00 MB |
| B embedding | 0.16 s | 65.56 / 75.41 ms | 110.05 MB |
| C cross-encoder | 0.49 s | 42.26 / 50.06 ms | 234.73 MB |
| D hybrid, all models loaded together | 1.89 s | 176.01 / 207.86 ms | 594.99 MB |

Measurements use separate processes per single-model candidate, one warmup and
48 sequential short invented MCQs. Hybrid runtime was measured in its own process
after the metric comparison; no thresholds changed. Peak figures include Python,
runtime, tokenizer and loading allocations; they are not model-only memory.
These timings support local feasibility for short inputs, not backend throughput,
concurrency or maximum-length latency guarantees. Shared OS caches may affect
loading time; no cold-start repetitions or confidence intervals were measured.

Before inference, socket creation/connect operations were disabled and ONNX
Runtime telemetry was disabled. Every artifact was opened locally; no automatic
download or remote inference path exists in the benchmark. Public model/document
retrieval was separate from inference and sent no private language.

## 4–5. Dataset and frozen evaluation method

**48 invented four-option MCQs**, split before scoring into 24 calibration and
24 held-out cases. Each split has 18 safe unique selected answers, three MCQs
with two defensible definitions, and three MCQs whose selected answer is wrong
or vague. Each contains **27 valid definitions and 69 invalid options**.

Positive categories cover direct synonyms, different lexical roots, descriptive
and multi-word definitions, inflected target forms, capitalized common nouns,
contextual senses and paraphrased category definitions. Negative categories
cover opposites, related wrong words, wrong senses, true but vague statements,
overly broad categories, unsupported properties, changed entities/facts,
quantities, partial overlap, time, negation, direction and causal claims.

Target sets are disjoint between splits. Contexts and options are invented, and
the private capture was not opened by scoring/calibration modes. Human labels
are evaluation-only and never supplied to the models or constraint function.
Some held-out cases mirror calibration category templates; this is a small
diagnostic benchmark, not a broad independent corpus. Labels were authored here,
not independently adjudicated by several reviewers. Models score options
individually and do not see option positions or answer keys.

The complete frozen dataset is `reading-vocabulary-benchmark-dataset.json`;
canonical UTF-8/LF SHA-256:
`d5d1fac7be7e89f035b4fc762714c36ff08b28383b0ea31c94be62f0444ca4e3`.
All three score files record the same hash. Windows CRLF disk serialization is
normalized for this hash. No fixture changed after scoring began.

Tasks were fixed before observing scores:

- A: cited context as premise; hypothesis asks whether the target means the
  candidate definition. Correct NLI label mapping is contradiction/entailment/neutral.
- B: cosine between an embedding of target + bounded context and the proposed
  definition, using documented mean pooling and normalization.
- C: cross-encode target + bounded context against the definition, with the
  documented sigmoid similarity output.
- D: mean of NLI entailment, cross similarity and cosine mapped to [0,1], with
  additional bounded vague-form checks. No synonyms or private-specific rules.

Calibration searches a fixed support/ceiling/margin grid. Eligible settings must
have **zero invalid-definition accepts and zero unsafe-MCQ accepts on calibration**.
Among them, maximize safe-MCQ recall, then definition recall, then stricter margin
and support threshold. Reject-all remains a possible result and is reported
honestly, rather than labeling its zero false accepts as successful discrimination.

Frozen thresholds selected exclusively from calibration:

| Approach | Support threshold | Distractor ceiling | Minimum score margin |
| --- | ---: | ---: | ---: |
| A | 1.000 | 0.200 | 0.250 |
| B | 0.575 | 0.450 | 0.150 |
| C | 0.650 | 0.650 | 0.050 |
| D | 0.750 | 0.600 | 0.150 |

The decision gate was also fixed before held-out evaluation: no false accepts,
definition recall >=80%, safe-MCQ recall >=80%, and rejection of every ambiguous
MCQ. These are exploratory minimums, not a statistically validated production
standard. A candidate passing them would still need a larger independent safety
evaluation before claims about deployment accuracy.

## 6. Held-out metrics

Definition precision is TP/(TP+FP), recall is TP/27, false acceptance rate is
FP/69 and false rejection rate is FN/27. A zero-denominator precision is N/A.
All-option metrics include valid alternatives in ambiguous/wrong-key MCQs.

| Approach | TP / FP / FN / TN | Precision | Recall | False acceptance | False rejection |
| --- | --- | ---: | ---: | ---: | ---: |
| A NLI | 0 / 0 / 27 / 69 | N/A | 0% | 0% | 100% |
| B embedding | 3 / 3 / 24 / 66 | 50.0% | 11.1% | 4.35% | 88.9% |
| C cross-encoder | 2 / 0 / 25 / 69 | 100% (2 accepts) | 7.4% | 0% | 92.6% |
| D hybrid | 7 / 1 / 20 / 68 | 87.5% | 25.9% | 1.45% | 74.1% |

The 100% precision for C rests on **two** accepts, not strong evidence of robust
safety. Zero observed errors on 69 negatives does not imply zero population risk.
No family meets the recall gate. B and D also violate the false-acceptance gate.

## 7–9. Vague definitions, context and complete MCQs

NLI's raw calibration scores assign >=0.90 entailment to **15 invalid vague/broad
definitions**, with a false definition reaching approximately 0.994. At 0.90 on
held-out data it would accept 20 invalid definitions, including 16 vague/broad
ones. These are descriptive score observations, **not alternative tuned operating
points**. The calibrated zero-error threshold therefore degenerates to rejecting
everything. Stronger NLI did not solve the task mismatch.

At frozen held-out thresholds, B falsely accepts two opposite meanings and one
wrong-time option. D falsely accepts one overly broad category definition despite
its additional vague-form constraints. C has no such false accepts at its frozen
threshold but rejects almost every correct definition. Surface vague filters do
not substitute for contextual definition adequacy.

The four held-out contextual-sense positives include different senses of `bat`
and `spring`. Accepted definitions: A **0/4**, B **1/4**, C **0/4**, D **1/4**.
All reject the six wrong-sense options at their frozen thresholds, but this largely
reflects low acceptance overall; it is not reliable two-way sense discrimination.
No approach accepts the held-out different-root positive. Only B accepts the
direct-synonym positive. D accepts one of three inflected-target positives;
the others accept none. This probes semantic behavior, not an implemented lemma
facility or a factual singular/plural conversion.

A complete MCQ is accepted only if the selected definition clears support and
every non-vetoed distractor is below the calibrated ceiling and separated by the
minimum margin. Another supported option or a score in the unresolved region
rejects the entire MCQ. For B/C, a low similarity score is operational lack of
support, **not a factual contradiction or a proof the sense is wrong**.

“Unique-answer accuracy” below means the proportion of all 24 MCQs correctly
accepted/rejected for whole-candidate admissibility; safe-MCQ recall separately
prevents a reject-everything system from appearing useful.

| Approach | Whole-MCQ accuracy | Safe unique MCQs accepted / 18 | Unsafe accepted / 6 | Ambiguous rejected / 3 |
| --- | ---: | ---: | ---: | ---: |
| A | 25.0% | 0 | 0 | 3 |
| B | 29.2% | 1 | 0 | 3 |
| C | 33.3% | 2 | 0 | 3 |
| D | 33.3% | 2 | 0 | 3 |

All reject the three ambiguous MCQs, but three examples cannot establish robust
ambiguity detection. All retain zero unsafe complete-MCQ accepts in this set,
while B/D still falsely support invalid individual definitions. None combines
useful recall with reliable semantic discrimination.

### Separate factual vetoes

Each approach has an independent benchmark-only veto for explicit conflicting
numeral/count expressions and a narrowly identifiable changed subject name.
The hybrid also rejects bounded vague patterns such as unspecified “something”
or an unspecified condition/trait. These rules do not consume fixture labels.
They are deliberately incomplete and **not production factual validation**:
they do not certify temporal, polarity, directional, causal or actor binding in
arbitrary English, nor do they solve capitalization/NER generally.

The remaining wrong-time/opposite signal failures are evidence that similarity
cannot replace factual guards. Confirmed contradictions must always veto a
future semantic result. All existing production safeguards remain untouched;
this benchmark adds no path that can override them, persist candidates, bypass
the reference contract or exceed three provider calls.

## 10. Private aggregate replay

C was selected as the **exploratory benchmark leader**, using only held-out
safety/MCQ/recall results. No model was selected for production. The seven private
vocabulary candidates were replayed only afterward using C's frozen 0.65 support,
0.65 ceiling and 0.05 margin. No threshold, task formulation or dataset changed.

| Outcome | Count |
| --- | ---: |
| Supported | 0 |
| Contradicted | 0 |
| Uncertain | 6 |
| Mechanical reference-contract reject | 1 |
| Supported but ambiguous/unique-answer failure | 0 |
| Complete MCQ probe accept | 0 |

The seventh row retains its two-reference rejection; no reference was discarded.
C is a similarity model and cannot label low similarity as CONTRADICTED; those
six definitions remain UNCERTAIN. Zero uniqueness failures here means no selected
definition reached support, not that distractor safety was proven.

Human baseline remains six supported meanings and one inconclusive meaning,
with one supported meaning correctly stopped mechanically. The replay fails to
recover the five human-supported meanings eligible under the reference contract.
It was not forced to match that baseline. Only aggregate counts are exported in
`reading-vocabulary-benchmark-private-aggregate.json`; no private language,
evidence ID, option, question or per-row score appears in benchmark artifacts.

## 11–13. Recommendation and rejection reasons

**No production model/task recommended.** C is the safest exploratory leader
under the observed individual-definition errors, but its 7.4% definition recall
and 11.1% safe-MCQ recall make it unusable as this remediation.

- A: generic NLI treats vague/broad truths as definitions; zero calibration
  false acceptance requires reject-all. Stronger model size does not fix task fit.
- B: cosine similarity lacks polarity/time/sense adequacy; held-out precision
  is 50% and definition recall 11.1%.
- C: safe operating point rejects 25/27 valid definitions, all four contextual
  sense positives and every eligible private selected definition.
- D: constraints improve recall but retain a broad-definition false acceptance;
  definition recall 25.9% and safe-MCQ recall 11.1% remain far below the gate.

The next analysis should assess a task specifically capable of contextual
word-sense/gloss adequacy and exclusion of broad truths, rather than retuning
these thresholds or enlarging synonym lists. It needs an independent, larger
held-out set and multi-reviewer labels. A different pretrained model or task
formulation may be worth evaluating, but this run does not justify one. No more
model downloads, private tuning, production integration or paid retry follows
automatically from this report.

## Verification and reproducibility

`reading-vocabulary-semantic-benchmark.py` supports `nli`, `sts`, `cross`,
`evaluate`, `hybrid-runtime` and final `private` modes. It expects the isolated
artifact root via `ULEX_SEMANTIC_PROBE_ROOT`; it contains no downloader.
All modes completed successfully. Scoring programs succeeding is distinct from
models failing the semantic acceptance gate.

**40 offline integrity/accounting checks PASS**: fixed split, four-option keys,
dataset hashes, finite scores, local-runtime measurements, calibration zero-error
selection, metric denominators, frozen replay parameters and exact-string checks
against exporting long private questions/options/passages/evidence. The first
integrity attempt exposed a Windows CRLF-versus-LF hash comparison in the checker;
canonical text hashing corrected it. No dataset, score, threshold or held-out
outcome changed. This text-export check is a safeguard, not a complete privacy
proof for every possible substring.

Python benchmark files compile, and `git diff --check` passes. Application suites
were not rerun for this analysis-only benchmark; Phase 1's results remain the
latest application baseline: 308 backend, 256 frontend, 49 SQL PASS with one SQL
contention skip, TypeScript/compile/build PASS. They are not presented as new runs.

Added files are confined to `docs/`: this report, the benchmark/fixture/integrity
scripts, frozen invented dataset, pinned artifact manifest, three invented-only
score files, calibration/held-out metrics, runtime logs/measurements, aggregate
private replay and integrity-check evidence. Temporary downloaded weights and
runtime packages remain outside the application and Git.

**Final verdict: BLOCKED — NO SAFE LOCAL MODEL SELECTED.**
