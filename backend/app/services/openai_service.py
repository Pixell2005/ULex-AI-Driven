"""
ULex Backend — OpenAI service.

Wraps the OpenAI client so the rest of the app never touches the SDK directly.
The API key is loaded from settings (env var) and is never logged or returned
in any response.
"""

import json
from dataclasses import dataclass
from typing import Optional

from openai import AsyncOpenAI, APIError, AuthenticationError, RateLimitError

from app.core.config import settings


def _get_client() -> AsyncOpenAI:
    """Return an AsyncOpenAI client configured from settings."""
    if not settings.OPENAI_API_KEY:
        raise ValueError(
            "OPENAI_API_KEY is not set. Add it to backend/.env."
        )
    return AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


async def generate_test_question(topic: str, level: str) -> str:
    """
    Ask the configured model to produce ONE practice question for the given
    CEFR level and topic.

    Returns the raw question text.
    Raises RuntimeError on OpenAI API failures (API key details are NOT exposed).
    """
    client = _get_client()

    system_prompt = (
        "You are an English language teacher creating practice questions "
        "for language learners. "
        "Respond with ONLY the question text — no numbering, no explanation, "
        "no extra commentary."
    )

    user_prompt = (
        f"Generate exactly ONE simple English practice question suitable for a "
        f"CEFR {level} level student. "
        f"The question should be related to the topic: \"{topic}\". "
        f"The question must be appropriate for {level} level difficulty."
    )

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            max_tokens=150,
            temperature=0.7,
        )
        question = response.choices[0].message.content or ""
        return question.strip()

    except AuthenticationError:
        raise RuntimeError("OpenAI authentication failed. Check your OPENAI_API_KEY.")
    except RateLimitError:
        raise RuntimeError("OpenAI rate limit reached. Please try again later.")
    except APIError as exc:
        raise RuntimeError(f"OpenAI API error: {exc.message}")


# ── Structured exercise generation ──────────────────────────────────────────────────────

@dataclass
class ExerciseData:
    """Parsed exercise returned from OpenAI."""
    question:      str
    instruction:   str
    options:       Optional[list[str]]
    correct_index: Optional[int]
    passage:       Optional[str]
    script:        Optional[str]   # listening only (audio not yet implemented)


# Per-skill JSON schema descriptions sent to the model.
_SKILL_SCHEMA: dict[str, str] = {
    "reading": """{
  "instruction": "<short instruction for the student, e.g. 'Read the passage and answer the question.'>",
  "passage": "<a short passage of 60-120 words based on the material>",
  "question": "<one comprehension question about the passage>",
  "options": ["<option A>", "<option B>", "<option C>", "<option D>"],
  "correct_index": <0-based integer of the correct option>,
  "script": null
}""",
    "writing": """{
  "instruction": "<short instruction for the student>",
  "passage": null,
  "question": "<writing prompt asking the student to write a short paragraph or sentences>",
  "options": null,
  "correct_index": null,
  "script": null
}""",
    "speaking": """{
  "instruction": "<short instruction for the student>",
  "passage": null,
  "question": "<speaking prompt asking the student to speak about something related to the material>",
  "options": null,
  "correct_index": null,
  "script": null
}""",
    "listening": """{
  "instruction": "<short instruction for the student>",
  "passage": null,
  "question": "<one listening comprehension question>",
  "options": ["<option A>", "<option B>", "<option C>", "<option D>"],
  "correct_index": <0-based integer of the correct option>,
  "script": "<short script 60-100 words that would be read aloud for this listening exercise>"
}""",
}


async def generate_exercise(
    material_text: str,
    level: str,
    skill: str,
) -> ExerciseData:
    """
    Generate ONE structured practice exercise from *material_text*.

    Uses OpenAI JSON mode to guarantee parseable output.
    Raises RuntimeError on API failures; raises ValueError on unexpected JSON structure.
    The API key is never included in any exception message.
    """
    client = _get_client()

    # Truncate material to keep within a safe token budget
    # (roughly 6 000 chars ≈ 1 500 tokens, leaving room for system prompt + response)
    truncated_text = material_text[:6_000]

    schema = _SKILL_SCHEMA[skill]

    system_prompt = (
        "You are an expert English language teacher creating CEFR-aligned practice exercises. "
        "You MUST respond with ONLY valid JSON — no prose, no markdown, no code fences. "
        f"Follow this exact JSON structure:\n{schema}"
    )

    user_prompt = (
        f"CEFR level: {level}\n"
        f"Skill: {skill}\n"
        f"Create exactly ONE {skill} exercise at {level} level based on the material below. "
        f"The exercise MUST use content from this specific material, not a generic topic.\n\n"
        f"--- MATERIAL ---\n{truncated_text}\n--- END MATERIAL ---"
    )

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            response_format={"type": "json_object"},  # JSON mode — guaranteed parseable
            max_tokens=600,
            temperature=0.5,  # lower = more consistent structure
        )
    except AuthenticationError:
        raise RuntimeError("OpenAI authentication failed. Check your OPENAI_API_KEY.")
    except RateLimitError:
        raise RuntimeError("OpenAI rate limit reached. Please try again later.")
    except APIError as exc:
        raise RuntimeError(f"OpenAI API error: {exc.message}")

    raw = response.choices[0].message.content or "{}"

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"OpenAI returned invalid JSON: {exc}")

    # Extract fields — be lenient with missing optional fields
    try:
        return ExerciseData(
            question=str(data.get("question", "")).strip(),
            instruction=str(data.get("instruction", "")).strip(),
            options=data.get("options") or None,
            correct_index=data.get("correct_index"),
            passage=data.get("passage") or None,
            script=data.get("script") or None,
        )
    except Exception as exc:
        raise ValueError(f"Unexpected exercise structure from OpenAI: {exc}")


# ── Writing evaluation ─────────────────────────────────────────────────────────

@dataclass
class EvaluationResult:
    """Structured evaluation returned from OpenAI for a writing submission."""
    score:          int
    feedback:       str
    strengths:      list[str]
    improvements:   list[str]
    score_breakdown: dict[str, int]


async def evaluate_writing(
    question: str,
    student_answer: str,
    level: str,
) -> EvaluationResult:
    """
    Evaluate a student's writing answer against the exercise question using OpenAI.

    Uses JSON mode to guarantee parseable output.
    Score is server-computed by OpenAI — never trusted from the client.
    The API key is never exposed in any error or response.
    """
    client = _get_client()

    schema = """{
  "score": <integer 0-100>,
  "feedback": "<2-3 sentence overall assessment>",
  "strengths": ["<strength 1>", "<strength 2>"],
  "improvements": ["<improvement 1>", "<improvement 2>"],
  "score_breakdown": {
    "content": <integer 0-100>,
    "grammar": <integer 0-100>,
    "vocabulary": <integer 0-100>,
    "organization": <integer 0-100>
  }
}"""

    system_prompt = (
        "You are an expert English language teacher evaluating a student's written response. "
        f"The student is at CEFR level {level}. "
        "Evaluate their answer fairly for their level — do not penalise A1 students with C1 expectations. "
        "You MUST respond with ONLY valid JSON. No prose, no markdown, no code fences. "
        f"Follow this exact JSON structure:\n{schema}"
    )

    user_prompt = (
        f"CEFR Level: {level}\n\n"
        f"Exercise question / writing prompt:\n{question}\n\n"
        f"Student's answer:\n{student_answer}\n\n"
        "Evaluate the student's response and return structured JSON feedback."
    )

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            max_tokens=500,
            temperature=0.3,   # low = more consistent scoring
        )
    except AuthenticationError:
        raise RuntimeError("OpenAI authentication failed. Check your OPENAI_API_KEY.")
    except RateLimitError:
        raise RuntimeError("OpenAI rate limit reached. Please try again later.")
    except APIError as exc:
        raise RuntimeError(f"OpenAI API error: {exc.message}")

    raw = response.choices[0].message.content or "{}"

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"OpenAI returned invalid JSON during evaluation: {exc}")

    try:
        score = int(data.get("score", 0))
        score = max(0, min(100, score))   # clamp 0–100 regardless of model output
        breakdown_raw = dict(data.get("score_breakdown") or {})
        # Clamp each breakdown value to 0–100 as well
        breakdown = {k: max(0, min(100, int(v))) for k, v in breakdown_raw.items()}
        return EvaluationResult(
            score=score,
            feedback=str(data.get("feedback", "")).strip(),
            strengths=list(data.get("strengths") or []),
            improvements=list(data.get("improvements") or []),
            score_breakdown=breakdown,
        )
    except Exception as exc:
        raise ValueError(f"Unexpected evaluation structure from OpenAI: {exc}")


# ── Speaking evaluation ────────────────────────────────────────────────────────

async def evaluate_speaking(
    question: str,
    transcript: str,
    level: str,
) -> EvaluationResult:
    """
    Evaluate a student's spoken response (via Whisper transcript) against
    the speaking prompt using OpenAI.

    IMPORTANT SCOPE LIMITS:
    - Evaluation is based ONLY on the Whisper transcript text.
    - Pronunciation, intonation, accent, and audio quality are NOT evaluated
      because only the transcribed text is available at this stage.
    - The model is explicitly told to restrict itself to text-observable criteria.

    Criteria:
        content      — relevance and depth relative to the prompt
        grammar      — grammatical accuracy as observable in the transcript
        vocabulary   — range and appropriateness for the given CEFR level
        organization — clarity and logical structure of the spoken ideas

    Uses JSON mode to guarantee parseable output.
    Score is server-computed by OpenAI — never trusted from the client.
    The API key is never exposed in any error or response.
    """
    client = _get_client()

    schema = """{
  "score": <integer 0-100>,
  "feedback": "<2-3 sentence overall assessment based on the transcript text>",
  "strengths": ["<strength 1>", "<strength 2>"],
  "improvements": ["<improvement 1>", "<improvement 2>"],
  "score_breakdown": {
    "content": <integer 0-100>,
    "grammar": <integer 0-100>,
    "vocabulary": <integer 0-100>,
    "organization": <integer 0-100>
  }
}"""

    system_prompt = (
        "You are an expert English language teacher evaluating a student's spoken response "
        "from an automated Whisper transcript. "
        f"The student is at CEFR level {level}. "
        "Evaluate their response fairly for their level — do not penalise an A1 student with C1 expectations. "
        "\n\nCRITICAL RESTRICTIONS:\n"
        "- You are evaluating ONLY the TRANSCRIPT TEXT. You have no access to the audio.\n"
        "- Do NOT make any claims about pronunciation, intonation, accent, speech rate, or audio quality.\n"
        "- Do NOT use words like 'fluency of delivery', 'spoken accent', or 'intonation' in your evaluation.\n"
        "- Evaluate ONLY: content relevance, grammatical accuracy in the text, vocabulary range, "
        "and organisation/clarity of ideas as visible in the transcript.\n"
        "\nYou MUST respond with ONLY valid JSON. No prose, no markdown, no code fences. "
        f"Follow this exact JSON structure:\n{schema}"
    )

    user_prompt = (
        f"CEFR Level: {level}\n\n"
        f"Speaking prompt (what the student was asked to speak about):\n{question}\n\n"
        f"Student's spoken response (Whisper transcript):\n{transcript}\n\n"
        "Evaluate the student's spoken response based only on the transcript text above. "
        "Return structured JSON feedback."
    )

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            max_tokens=500,
            temperature=0.3,
        )
    except AuthenticationError:
        raise RuntimeError("OpenAI authentication failed. Check your OPENAI_API_KEY.")
    except RateLimitError:
        raise RuntimeError("OpenAI rate limit reached. Please try again later.")
    except APIError as exc:
        raise RuntimeError(f"OpenAI API error: {exc.message}")

    raw = response.choices[0].message.content or "{}"

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"OpenAI returned invalid JSON during speaking evaluation: {exc}")

    try:
        score = int(data.get("score", 0))
        score = max(0, min(100, score))
        breakdown_raw = dict(data.get("score_breakdown") or {})
        breakdown = {k: max(0, min(100, int(v))) for k, v in breakdown_raw.items()}
        return EvaluationResult(
            score=score,
            feedback=str(data.get("feedback", "")).strip(),
            strengths=list(data.get("strengths") or []),
            improvements=list(data.get("improvements") or []),
            score_breakdown=breakdown,
        )
    except Exception as exc:
        raise ValueError(f"Unexpected speaking evaluation structure from OpenAI: {exc}")


# ── Speech-to-text transcription ──────────────────────────────────────────────

# Maximum audio upload size accepted (25 MB — Whisper's own hard limit).
WHISPER_MAX_BYTES = 25 * 1024 * 1024  # 25 MB

# MIME types that Whisper accepts.  We validate against this set so the
# backend returns a clean 400 instead of a confusing OpenAI error.
WHISPER_SUPPORTED_TYPES: frozenset[str] = frozenset({
    "audio/flac",
    "audio/m4a",
    "audio/mp3",
    "audio/mp4",
    "audio/mpeg",
    "audio/mpga",
    "audio/ogg",
    "audio/opus",
    "audio/wav",
    "audio/webm",
    "video/mp4",   # some browsers send this for recorded webm/mp4 blobs
    "video/webm",
})


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str,
    content_type: str,
) -> str:
    """
    Transcribe an audio clip using OpenAI Whisper.

    Args:
        audio_bytes:  Raw audio bytes (already read from the upload).
        filename:     Original filename (used to hint the file extension to Whisper).
        content_type: MIME type reported by the client.

    Returns:
        The transcript string (may be empty if the audio contains no speech).

    Raises:
        ValueError:   Validation failure (too large, unsupported type, etc.)
        RuntimeError: OpenAI API error (API key is never included in the message).
    """
    # ── Validation ──────────────────────────────────────────────────────────
    if not audio_bytes:
        raise ValueError("Audio file is empty.")

    if len(audio_bytes) > WHISPER_MAX_BYTES:
        raise ValueError(
            f"Audio file is too large ({len(audio_bytes) / 1_048_576:.1f} MB). "
            f"Maximum allowed size is {WHISPER_MAX_BYTES // 1_048_576} MB."
        )

    # Normalise type: strip encoding params (e.g. "audio/webm; codecs=opus")
    base_type = content_type.split(";")[0].strip().lower()
    if base_type not in WHISPER_SUPPORTED_TYPES:
        raise ValueError(
            f"Unsupported audio type: '{content_type}'. "
            f"Supported: {', '.join(sorted(WHISPER_SUPPORTED_TYPES))}."
        )

    # ── Call Whisper ─────────────────────────────────────────────────────────
    client = _get_client()

    # Whisper requires a file-like object with a name attribute so it can
    # infer the codec from the extension.  We wrap bytes in a tuple that the
    # openai SDK accepts as (filename, bytes_or_fileobj, content_type).
    audio_file_tuple = (filename, audio_bytes, content_type)

    try:
        response = await client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file_tuple,   # type: ignore[arg-type]
            response_format="text",
        )
    except AuthenticationError:
        raise RuntimeError("OpenAI authentication failed. Check your OPENAI_API_KEY.")
    except RateLimitError:
        raise RuntimeError("OpenAI rate limit reached. Please try again later.")
    except APIError as exc:
        raise RuntimeError(f"OpenAI Whisper API error: {exc.message}")

    # response_format="text" returns a plain string (not a Transcription object)
    transcript: str = response if isinstance(response, str) else getattr(response, "text", "")
    return transcript.strip()


# ── Text-to-Speech (TTS) ──────────────────────────────────────────────────────

# Hard maximum text length we'll send to OpenAI TTS.
# OpenAI's own limit is 4096 characters; we stay well under it.
TTS_MAX_CHARS = 3000

# Supported voices (OpenAI TTS as of openai SDK ≥ 1.x)
TTS_VOICES: frozenset[str] = frozenset({
    "alloy", "echo", "fable", "onyx", "nova", "shimmer",
})


async def generate_tts(text: str, level: str) -> bytes:
    """
    Convert text to speech using the OpenAI TTS API.

    Args:
        text:  The script to synthesise. Must be non-empty and ≤ TTS_MAX_CHARS.
        level: CEFR level of the student (A1–C2). Accepted for logging and future
               level-aware speed/voice configuration; does not currently map to an
               OpenAI API parameter because TTS has no per-level pronunciation knob.

    Returns:
        Raw MP3 bytes suitable for streaming directly to the browser.
        The audio is never written to disk or stored in Supabase.

    Raises:
        ValueError:   Validation failure (empty text, too long, etc.)
        RuntimeError: OpenAI API error — API key details are never included.
    """
    # ── Validation ──────────────────────────────────────────────────────────
    text = text.strip()
    if not text:
        raise ValueError("TTS text cannot be empty.")

    if len(text) > TTS_MAX_CHARS:
        raise ValueError(
            f"Text is too long ({len(text):,} characters). "
            f"Maximum allowed is {TTS_MAX_CHARS:,} characters."
        )

    # ── Resolve model + voice from settings ──────────────────────────────────
    model = settings.OPENAI_TTS_MODEL or "tts-1"
    voice = settings.OPENAI_TTS_VOICE or "alloy"
    if voice not in TTS_VOICES:
        # Fall back gracefully rather than crashing on a bad config value.
        voice = "alloy"

    # ── Call OpenAI TTS ────────────────────────────────────────────────────────
    client = _get_client()

    try:
        # `with_streaming_response` keeps the connection open until we call .read()
        # We use the non-streaming form (.create()) which returns a HttpxBinaryResponseContent.
        response = await client.audio.speech.create(
            model=model,
            voice=voice,       # type: ignore[arg-type]
            input=text,
            response_format="mp3",
        )
    except AuthenticationError:
        raise RuntimeError("OpenAI authentication failed. Check your OPENAI_API_KEY.")
    except RateLimitError:
        raise RuntimeError("OpenAI rate limit reached. Please try again later.")
    except APIError as exc:
        raise RuntimeError(f"OpenAI TTS API error: {exc.message}")

    # Read all audio bytes into memory — audio is never saved to disk.
    audio_bytes: bytes = response.read()

    if not audio_bytes:
        raise RuntimeError("OpenAI TTS returned an empty audio response.")

    return audio_bytes
