# Speaking Phase 1 — Generation stabilization

This phase changes only Speaking source selection, task preparation and task-generation/verifier instructions. No new Speaking rubric, review version, database schema or frontend flow is introduced.

## Existing flow retained

- Generation loads the authorized material and server CEFR, extracts its PDF using the shared extraction path, ranks Speaking regions, resolves catalog IDs and verifies the actual public task before the existing atomic persistence path.
- The frontend already records bounded audio through `speaking-recorder.ts` and displays optional exact Speaking context.
- STT checks ownership and media, saves an authoritative transcript with a receipt, and supports recovery and duplicate-request protection. Evaluation uses that saved transcript rather than trusting arbitrary client text.
- Speaking Evaluation already has its own transcript-based rubric and independently checked feedback. It does not assess acoustic qualities from text alone.
- Result and History already share the saved Speaking presentation and trusted review paths. These were retained, not replaced with Writing components or policies.

## Reproduced failures

1. A substantive PDF line longer than 4,000 characters produced no source candidate even when composed of ordinary complete sentences.
2. Short wrapped prose lines without punctuation were mistaken for headings, removing the body text before evidence extraction.
3. A question could be self-contained while its instruction requested unseen lesson facts. The local hidden-reference check inspected the question alone. Both reflection and roleplay could retain a null public context.
4. The generator/verifier policies described personal tasks and general answerability, but did not give roleplay an equally explicit public-role/situation/goal and single-recorded-response contract. This is an instruction-design gap; it is not proof of the cause of any particular historical real-provider output.

## Changes

- Oversized ordinary PDF lines are divided at complete sentence boundaries, preserving original text and offsets. Existing source/region/catalog limits remain. An individual oversized indivisible sentence may still be rejected; it is never silently rewritten.
- English function-word-bearing wrapped prose is no longer classified as a generic short heading merely because punctuation comes on the next line. This is a bounded source-selection heuristic, not semantic proof. Known metadata, teacher-only content and answer keys still break source regions; oversized artifact lines are not split into apparently public evidence.
- Hidden references in both question and instruction can trigger the existing context promotion. The task text itself is unchanged; the independent verifier still decides whether the exact visible context actually supports every requested clause.
- Generation instructions distinguish naming a term/stage from explaining its details, methods or causes. Personal reflection must not assume a specialized personal history. Where imagined experience is allowed, it must be explicitly identified.
- Roleplay instructions must give the learner role, addressee, situation and one communicative goal. A single recorded response cannot require an actual partner reply or unseen personal/source facts. Clearly hypothetical details are distinguished from PDF facts.
- The existing task verifier receives corresponding instructions, using the same checks and fixed reasons. Feedback-verifier behavior, score rules, durable source v1/v2 formats and legacy readers remain unchanged.

## Budget and authority

The existing Speaking budget remains **at most two generator/verifier pairs: four provider calls total**, SDK retries zero. A successful first candidate normally takes two calls. Local rejection can avoid a verifier call; a verified but repetitive candidate may still trigger the existing bounded variety alternative. This phase does not adopt Writing's different Generation budget.

No candidate bypasses the existing independent verifier before success persistence. Exact source IDs and offsets prove provenance, not semantic entailment. No deterministic grammar validator, keyword-based grading or extra academic gate was added.

## Offline evidence and limitations

Tests cover oversized lines, Unicode/CRLF offsets, duplicate occurrences, wrapped PDF prose, metadata/teacher-only exclusion, bounds, dialogue and grammar examples, public question/instruction dependencies, exact snapshot roundtrip, 36 authored source/mode/CEFR combinations with actual SDK mock transport, negative verdicts, uncertainty, malformed verdicts, call limits and mocked success/failure persistence.

Authored verdicts show that production control flow obeys rejection and acceptance, not that a model will always judge a real task correctly. An explicit all-true mock with an unsupported certification requirement remains accepted: this records the existing semantic limitation rather than falsely claiming that a clearer prompt proves reliable grounding. Teacher/provider review is still required for factual support, level suitability, natural instructions and the educational usefulness of reflection and roleplay.

Preservation tests use a separate exact-hash Speaking delta; historical snapshots remain unchanged. A historical tracked-scope helper now pins its original commit instead of following a new HEAD. Complete current production inventories remain independently checked.

No provider call, real Generation/STT/Evaluation, database mutation or campaign is authorized by this document.
