# Generalizable AI-first Writing feedback — offline scope and limits

## Production audit and changes

The evaluator receives the complete submitted answer, public persisted task, selected source, word policy, request-local evidence catalog and the rubric for the practice's CEFR snapshot. The route uses the server-owned practice level; the evaluator rejects a question/level mismatch before constructing a provider client. It does not use age. No production condition refers to the earlier 101-word answer, its material, score 83 or a particular Student. Historical review readers are not changed.

The earlier prompt mentioned two grammar patterns but did not explicitly encourage checking other relevant constructions. It now calls for the actual rule for the actual error, including time/tense, articles, pronouns, prepositions, word order, clause links, conditionals, voice, negation, punctuation and sentence boundaries. It distinguishes a wrong word from a valid simple word choice. It asks for a same-response check of corrections, explanations, quotations and strengths, without another provider call or a new JSON field. Scores must reflect the answer/task/CEFR, not a sample score, word count or a desire to make feedback fit. The grammar examples are general rules, not rules keyed to a tested sentence.

Feedback uses one simple English style for A1–C2 and all ages. Observation, task relation, strength and guidance have different purposes; repetition and generic advice alone are discouraged. Guidance should name the observed need and give a concrete action. Original quotations must come from resolved evidence; any added example/paraphrase is labelled and cannot be presented as words the learner used.

## Shared Student experience

Both Result and History use the same validated v5 component:

- **What went well:** existing strengths or unchanged positive achievement observations, with explicit source labels. No generated praise or stored-review rewrite.
- **What to improve:** up to three issue/development areas, selected focus in simple words, number of corrections and a pointer to full detail. The full guidance and corrections are no longer copied wholesale into this section.
- **Next learning goal:** up to two actual saved guidance items. With a correction, the original and suggested change become a specific example to practise. With a developmental need/no safe correction, the exact task expectation is shown beside the advice. The UI does not invent a language rule or a correction.
- If no weakness is supported, optional practice names the **actual objective and requirement**, rather than claiming a missing skill.
- Criterion panels retain the complete explanation, rubric, original evidence and all corrections. Guidance already shown as a goal is linked rather than repeated in full. Scores, labels and trusted data are shared by the two page paths. Historical v1–v4 and untagged v5 readers stay compatible.

For historical generic guidance, the UI can bind it to the actual correction/task but cannot safely manufacture a more specific academic diagnosis. Historical false prose is not silently edited. New instructions affect future separately authorized evaluations only.

## Executable coverage

`ulex-writing-generalization-matrix.json` describes 240 combinations: six CEFR levels × four synthetic materials/tasks × ten answer conditions. Source content and tasks are authored separately from the production evaluator. Material themes are travel narrative, planting procedure, scientific comparison and workplace communication. Single- and multi-requirement task contracts are included.

Answer conditions: good, partial, weak, off-topic, exactly 20 words, long/repetitive, complex, multiple grammar errors, no errors and vocabulary word-form choice. Grammar controls cover past tense, articles, prepositions, word order, agreement, modal base forms and adjective/noun form. Vocabulary controls include repetition and word-form choice. These do not cover every possible English error.

The production SDK path uses `httpx.MockTransport`, real request-local catalog construction, actual strict schema, ID resolution, parser, trusted saved-review reader and arithmetic. Tests check full-answer/source/task/CEFR delivery, one call for valid controls, unchanged criterion scores, equal 25% half-up total and no evidence IDs in durable reviews. Existing regression tests cover two-attempt exhaustion, SDK retries zero, invalid persistence, auth and historical compatibility. Twenty-four representative saved synthetic reviews run through both real Result and History components (48 page tests), covering all six levels, all four domains and all ten answer conditions.

**Mock scores are transport controls, not calibrated CEFR judgments.** They are not official thresholds, approved Teacher scores, real provider predictions or proof that a particular answer deserves that score. Applying the same control to different levels tests descriptor/binding transmission, not equal academic performance across levels. No code adjusts AI scores to make these fixtures pass.

## Negative controls: known semantic gaps remain

| Control | What the current production contract actually does |
| --- | --- |
| Unknown evidence ID, altered exact evidence, invalid score/type, inconsistent total, unknown basis, material uncertainty | Rejects; no valid trusted review or fallback is fabricated. Existing exhaustion/persistence tests verify safe completion behavior. |
| Correct evidence ID plus a wrong grammar-rule explanation | Can accept the free text. Exact provenance does not establish grammatical truth. |
| Specific but irrelevant observation | Can accept it if its structure is valid. |
| A phrase falsely claimed in free prose as the learner's wording | Can accept it; the selected evidence remains exact while the additional prose is false. |
| Fabricated strength in a valid string field | Can accept it. |

The latter four controls are deliberately exposed as **semantic false acceptances**, not reported as academic passes. The corresponding tests pass only when they accurately identify this current boundary. The machine-readable matrix marks each as requiring human review. No validator was weakened, and no semantic guarantee is inferred from a green test suite.

Reliable universal rejection of these free-prose errors would require a separately reviewed semantic-verification/Teacher process or a materially different contract. This task does not add a model call, resurrect the restricted grammar engine, or invent a deterministic rule for every English construction. Work stops at that boundary; improved instructions are a bounded mitigation, not proof of reliability.

## Teacher/provider validation still needed

Blind-review contrasting answers for the same task/level; verify all four scores independently, requirement coverage against the full answer, quotation faithfulness, correction meaning and rule accuracy. Include different topic vocabularies and acceptable regional variants. Compare usefulness and consistency across A1–C2 while keeping feedback language simple. A second Teacher should adjudicate disagreements and validate numeric calibration; no Teacher approval is implied here.

Offline component previews can check wrapping, disclosure and layout with synthetic data. They are not authenticated Student browser evidence or live-provider validation. Saved scores/reviews 83 and 85, database, Generation, other skills, strict schema, minimum 20 words, rubric, persistence and the two-call/zero-SDK-retry budget remain unchanged.

## Final offline results

Full backend: 3,130 executions / 3,117 unique IDs, zero failures/errors/skips. Full frontend: 872 tests / all 52 configured files PASS, executed serially with collection counts verified. TypeScript, production build, 347-file Python compilation and diff checks PASS. Four semantic false-acceptance controls remain unresolved, as described above. Synthetic browser preview: seven cases at 390px and 1280px widths, 14 layout checks PASS; keyboard disclosure checked. No real Student/provider/device validation is implied.
