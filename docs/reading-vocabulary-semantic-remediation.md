# Reading vocabulary semantic remediation — Phase 1 feasibility

**BLOCKED — no production fallback integrated.**

The compact pretrained model runs locally, but it does not safely establish
contextual definition equivalence and unique answers on the bounded offline
fixtures. This is a capability/calibration blocker, not a claim that local NLP
cannot run on Windows. The user's instruction to stop rather than substitute
lexical synonym hacks applies here. Existing lexical false rejections remain.

## Baseline and scope

Branch: `development`. HEAD: `4be1b920ec6b6b1f7782d01c86759a007aa7cc15`.
The inherited dirty working tree was preserved. Evidence baseline:
`docs/reading-semantic-adjudication.md`, with six supported vocabulary meanings
and one inconclusive meaning; one supported candidate has a legitimate citation
contract failure. Those human judgments were not used to force model outputs.

Only documentation, an offline feasibility probe and regression evidence were
added. No backend/frontend application code, requirements, schema, configuration
or model runtime used by the application was changed. Public package/model
artifacts were downloaded to a temporary directory for evaluation. No remote
inference, paid provider request, live database access, commit, push or deployment
occurred. Phase 16F.3 was not begun.

## 1. Model evaluated

Candidate: `cross-encoder/nli-deberta-v3-xsmall`, Apache-2.0 English NLI model.
Pinned revision: `a150876415327c80daeff35ca6f68f5ed8cf5c24`.
Artifact: `onnx/model_quint8_avx2.onnx`, using CPUExecutionProvider.
This is an evaluation candidate, **not a selected production backend**.

The [publisher's model card](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall/blob/main/README.md)
describes SNLI/MultiNLI training and contradiction/entailment/neutral outputs.
It does not establish contextual dictionary-sense or MCQ uniqueness performance.
The [artifact listing](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall/tree/main/onnx)
offers an 87.4 MB quantized CPU artifact, avoiding a PyTorch installation.

Downloaded model/tokenizer/config total: 96,034,745 bytes. Temporary installed
packages total: 192,821,006 bytes, including transitive packages and generated
files. This is roughly 289 MB combined disk use, not a memory measurement.
Artifact hashes and actual temporary package versions are recorded in
`reading-vocabulary-provision-evidence.json`. Artifacts were not added to Git.

## 2. Runtime and dependencies

Actual backend interpreter and `.venv/pyvenv.cfg` both report **Python 3.13.2**,
not the requested 3.13.14. Exact 3.13.14 execution is therefore unverified.
The environment originally contained no torch, transformers, sentence-transformers,
onnxruntime, spaCy, NLTK, tokenizers, numpy or Hugging Face model cache.

A wheel-only resolution and isolated temporary installation succeeded:
ONNX Runtime 1.22.1, tokenizers 0.21.4, numpy 2.2.6, protobuf 5.29.5 and
sympy 1.13.3, plus their transitive packages. No existing backend package was
upgraded or replaced. ONNX Runtime publishes a
[CPython 3.13 Windows x64 wheel](https://pypi.org/project/onnxruntime/1.22.1/).
Actual CPU model loading and inference succeeded on this Windows environment.

Before inference, Python socket creation/connect operations were disabled and
ONNX Runtime telemetry was disabled. The tokenizer was loaded from a local file,
not `from_pretrained`. The probe has no download or hosted inference code.
Private capture language was used only locally and was not printed or exported.

## 3. Contextual-definition feasibility flow

The offline probe limits each pair to target, target-bearing cited context and
one proposed definition. It uses a 256-token input cap and two CPU inference
threads. Three generic hypothesis formulations were compared: an explicit
meaning claim, a bare definition and an explicit contextual-definition claim.
No provider schema/passage change or synonym dictionary was introduced.

Conservative exploratory decisions used a probability >= 0.90 and a margin
>= 0.50 over the other labels for SUPPORTED or CONTRADICTED. Everything else is
UNCERTAIN. These are feasibility thresholds, **not calibrated production safety
thresholds**. Model scores are signals, not proof of semantic equivalence.

The explicit meaning formulation misses the invented basic positive
`fragile -> easy to break` (entailment approximately 0.092) despite sensible local
context. Meanwhile, it marks vague definitions such as `an object of some kind`
and `something about the vase` as supported above 0.94. Neither is an adequate
definition of the target. This demonstrates the distinction between generic
entailment/truth and contextual sense equivalence. Changing formulations does
not resolve the defect; lowering thresholds would not make vague definitions safe.

## 4–6. Target identity, entities and hard guards

**Not implemented because the model gate failed.** No guessed stemming rules,
handwritten synonym expansion or private-capture-specific cases were added.
The plural-target fixture evaluates a proposed definition but does not implement
or certify lemma matching. A future bounded lemma facility must identify forms
such as shipment/shipments, study/studies and run/running without changing
quantity facts. Tokenizer subwords alone are not such a facility.

The existing capitalized-common-word entity heuristic remains unchanged. The
invented common-noun fixture exercises model comprehension, not an application
entity fix. A future vocabulary-only entity gate must distinguish verified names,
ordinary nouns and uncertainty; capitalization alone cannot justify a mismatch.
It must retain confirmed entity/actor, number, negation, time/order, direction and
factual contradiction vetoes. No model score in this probe overrides them.

All existing production guards remain intact: strict response schema, four
distinct options, integer key, authoritative passage, passage-local evidence,
one-reference vocabulary contract, action/idempotency, transactional persistence,
privacy and maximum three provider calls. The double-reference private row was
counted as mechanically rejected; no second reference was silently discarded.

## 7. Answer uniqueness

All four options were scored against the same target/context. An exploratory
complete MCQ was considered safely decidable only when the selected option was
SUPPORTED and every distractor CONTRADICTED. Another supported option or an
uncertain distractor prevents acceptance. Neutral NLI is not treated as proof of
an incorrect definition. A correct definition alone is insufficient.

The duplicate-definition fixture has two supported options and is rejected.
However, many otherwise valid MCQs also fail because distractor discrimination is
uncertain. This safe failure behavior cannot compensate for the model's poor
definition precision/recall and does not justify production integration.

## 8. Invented fixture results

Thirteen invented MCQs, four options each, were evaluated in three formulations:
156 option comparisons. Ten have a unique expected answer; three exercise
duplicate meanings, vague definitions and unrelated definitions. Categories
include different lexical roots, descriptive definitions, inflection, common
nouns, ordinary paraphrase, wrong sense, related-but-wrong meaning, opposites,
changed entity/fact and changed quantity.

| Formulation | Clear selected support / 10 valid MCQs | Safely unique / 10 | Vague options falsely supported / 4 |
| --- | ---: | ---: | ---: |
| Explicit meaning | 8 | 3 | 2 |
| Bare definition | 7 | 1 | 1 |
| Contextual-definition claim | 8 | 1 | 2 |

These are **failed capability acceptance results**, not 13 passing production
tests. Raw scores for invented fixtures only are in
`reading-vocabulary-model-probe-evidence.json`. The model rejects some wrong
senses and changed facts, but that success does not establish hard factual safety
across all contexts. No custom training or application threshold tuning occurred.

## 9. Private capture aggregate replay

Request: `377355fe-c377-4e43-99e6-9fcb258966ff`. All seven vocabulary candidates
were accounted for. The reference-count gate precedes exploratory inference.
Only the remaining six were scored. No private text, selected answer, distractor,
evidence identifier or row-level score is exported.

| Formulation | SUPPORTED | CONTRADICTED | UNCERTAIN | Mechanical reject | Supported but uniqueness uncertain |
| --- | ---: | ---: | ---: | ---: | ---: |
| Explicit meaning | 1 | 0 | 5 | 1 | 1 |
| Bare definition | 2 | 0 | 4 | 1 | 2 |
| Contextual-definition claim | 0 | 0 | 6 | 1 | 0 |

Uniqueness is an overlapping final gate, not an additional candidate added to
the total. No evaluated private row has another clearly supported option, but
each supported selected answer has at least one uncertain distractor.
**Zero complete private MCQs qualify for safe acceptance in every formulation.**

These are probe-model outcomes, not new production validation outcomes. Full
application target-lemma, entity and contradiction layers were not bypassed or
replaced. The human baseline remains six supported meanings and one inconclusive;
the model did not reproduce it, and outputs were not forced to match.

## 10. Regression checks

Full existing offline regression checks ran separately from the temporary model
probe. Results are recorded in `reading-vocabulary-checks.json` and associated logs.

| Check | Actual result |
| --- | --- |
| Full backend unittest suite | 308 PASS, 0 failures |
| Full frontend Vitest suite | 256 PASS across 20 files, 0 failures |
| Isolated SQL/PGlite | 49 PASS; one separate contention scenario SKIPPED |
| TypeScript noEmit | PASS |
| Python compileall app/tests | PASS |
| Production Vite build | PASS; existing large-chunk warning |
| git diff --check | PASS; inherited LF/CRLF notices |

The full backend run includes provider-contract, server-passage, grounding,
reference, provenance and diagnostics regressions, including existing diagnostics
on/off checks. Existing R-01–R-13 regression coverage ran in the backend/frontend
and SQL suites. These passes do not close the semantic false-rejection issue.
The SQL contention skip reflects PGlite's single-connection limitation; it is not
a new database failure. No live SQL test was attempted.

The first sandbox attempt stalled in Windows asyncio's local socket setup.
Only this task's identified test processes were stopped. The completed offline
run used local sockets outside that restriction; all external service boundaries
remained mocked. Its final exit codes are all zero.

Other Reading types are unchanged because no production/shared validator code
was edited. No extra provider call, diagnostics dependency or model loading path
was added to the application.
No production semantic tests can be claimed because no fallback was integrated.
The invented capability probe and private replay ran successfully as programs
but failed the intended semantic acceptance criteria.

## 11–12. Limitations and next bounded work

This blocks **this evaluated backend and uncalibrated flow**, not all possible
pretrained models. A larger model is not assumed to fix sense equivalence and
would need a separately assessed footprint. The model's results are formulation
sensitive. Quantized versus full-precision equivalence was not assessed, memory
and latency were not benchmarked, and Python 3.13.14 remains untested.

The next bounded step is still vocabulary: evaluate a model/task that can
distinguish a precise contextual definition from a true but vague description,
with wrong-sense and ambiguous-option negatives. Require held-out offline
precision and recall before choosing thresholds; do not tune to seven private
rows. Only then implement bounded lemma identity, vocabulary-only verified-entity
checks, the preserved lexical fast path and final all-option discrimination.
No broader main-idea/inference/cause-effect/dialogue/reference relaxation is
recommended as a workaround. No paid Reading retry is needed now.

**Final verdict: BLOCKED.**

## Added files

All additions from this task are under `docs/`; inherited application changes
were left intact:

- `reading-vocabulary-semantic-remediation.md`
- `reading-vocabulary-model-probe.py`
- `reading-vocabulary-model-probe-evidence.json`
- `reading-vocabulary-provision-evidence.json`
- `reading-vocabulary-checks.py`
- `reading-vocabulary-checks.json`
- `reading-vocabulary-backend-check.py`
- `reading-vocabulary-backend-run.txt`
- `reading-vocabulary-suite-phase16f2b-audit-evidence.json`
- `reading-vocabulary-evidence-redirect.cjs`
- `reading-vocabulary-frontend-run.txt`
- `reading-vocabulary-frontend-evidence.json`
- `reading-vocabulary-sql-check.mjs`
- `reading-vocabulary-sql-run.txt`
- `reading-vocabulary-sql-evidence.json`
- `reading-vocabulary-expected-catalog.json`
- `reading-vocabulary-typescript-run.txt`
- `reading-vocabulary-compile-run.txt`
- `reading-vocabulary-build-run.txt`
- `reading-vocabulary-diff-run.txt`
