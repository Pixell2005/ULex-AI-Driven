# Speaking native PDF and transcript assessment

The active Speaking exercise route obtains the authorized material's private PDF
bytes and sends the same bytes to the native PDF generator and verifier. It does
not extract lesson text locally. Existing text-based generators remain available
for historical tests/readers; they are not the active HTTP Speaking generator.

`SPEAKING_GENERATION_MODEL`, `SPEAKING_VERIFIER_MODEL` and
`SPEAKING_EVALUATION_MODEL` default to `gpt-5.5`. An incompatible override fails
closed. `OPENAI_MODEL` does not select these roles. No fallback model is enabled.
The installed SDK serializes Responses file input through its generic POST API
and Chat strict schemas through its existing client. Offline SDK tests verify
payloads; actual account/model/API acceptance still requires a separately
authorized pilot. Environment overrides have not been read or live-verified.

## Task and source

Private source snapshot v3 binds owner, material, canonical action, CEFR, objective,
one to four requirements, displayed task/instruction and optional public context.
It records the PDF's SHA-256 and byte length. Context is an instructional
paraphrase, labelled as such. No quotation, page number or exact text offset is
invented. A byte hash proves file identity, not semantic accuracy.

The verifier separately checks substantive source support and student
answerability, including every requirement, visible context completeness, CEFR,
single-recording feasibility and transcript-assessable objectives. Unsupported,
uncertain or malformed verdicts cannot persist a task. Personal tasks allow an
imagined example. Solo roleplay is permitted only when it needs no partner reply.
Model verification can still be wrong; synthetic verdicts do not prove entailment
or Teacher approval.

## Recording and assessment

The existing recorder, playback, MIME/container checks, 2–120 second and 20 MiB
audio limits, server STT receipts, lifecycle and conditional completion are reused.
Dedicated STT remains `gpt-transcribe` (the existing explicit historical
`whisper-1` option remains compatible). The gpt-transcribe request uses English
`languages`, not the historical singular `language` parameter. Audio is not saved
after transcription. The Student can inspect the transcript before submitting it;
a real pilot should verify it against the audio before Evaluation.

GPT-5.5 evaluates the complete authoritative transcript, actual task, displayed
instruction/context and CEFR. The unchanged four criteria are Content, Grammar,
Vocabulary and Organization. Each AI-owned score is an integer 0–100. The server
calculates the equally weighted half-up total. Strict schema, academic parser,
exact transcript quotations and semantic feedback verifier remain mandatory.

Pronunciation and acoustic fluency are **not assessed**. GPT-5.5 receives no audio
on this path. An STT transcript cannot establish accent, prosody, pauses or speech
rate. Result and History explicitly disclose this limitation.

## Saved result and compatibility

Native records add a private binding object alongside the existing review in the
existing answers JSON. It binds the session, owner, material, action/task snapshot,
CEFR, STT receipt, audio/text digests and review digest. No database migration is
required. Fresh POST, lost-ack recovery, completed POST and authenticated GET use
the same public projection. Private binding metadata is never returned.
Inconsistent native records show the existing basic score without untrusted
criterion details. Historical source v1/v2 and reviews remain readable; hidden
legacy source facts are not obligations for a new evaluation. Nothing rewrites an
old review. No new Resume UI is introduced.

## Separate operation budgets

| Operation | Maximum provider calls | Stop condition |
|---|---:|---|
| Generation and task verification | 4 | First verified task, or terminal failure |
| STT | 1 | First outcome |
| Evaluation and feedback verification | 4 | First verified assessment, or terminal failure |

SDK retries are zero. The full sequence has a maximum of nine calls, split across
separately authorized operations; Recording → STT → Evaluation uses at most five.
No TTS is required. Refresh/recovery of an already saved action/result does not
regrade it. These are production per-operation bounds, not a claim of distributed
exactly-once provider dispatch: simultaneous generation on multiple workers still
requires a controlled admission guard. Historical STOPPED ledgers are not reused.

## Offline and live verification

Synthetic PDF/audio, SDK MockTransport, mock authentication/storage/database and
connected React/ASGI tests establish contract and flow behavior. Synthetic silence
with a scripted transcript does not prove microphone, transcription accuracy,
Supabase RPC deployment or real GPT-5.5 quality. A live pilot must separately
verify effective model overrides, runtime pins, material access, task quality,
audio/transcript agreement, persistence and identical Result/History.
