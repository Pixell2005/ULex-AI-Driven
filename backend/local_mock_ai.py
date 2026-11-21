"""Deterministic provider transport for one synthetic lesson. No network fallback."""

import base64
from functools import lru_cache
from io import BytesIO
import json
import math
import struct

import httpx
from openai import AsyncOpenAI
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from tests.fixtures.cefr_native_materials import CHALLENGE, LEVELS, SOURCES, TEXTS, questions


TOPIC = "routine"
WRITING_ANSWER = (
    "Lina takes the bus to university and arrives early. She reads in the library before class because she has time. "
    "After class she takes the bus home. This routine describes Lina and does not tell us how every student travels."
)
TRANSCRIPT = WRITING_ANSWER
MOCK_URL = "https://ulex-mock-ai.invalid/v1"


@lru_cache(maxsize=1)
def fixture_pdf() -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=792, height=400)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)}),
    })
    stream = DecodedStreamObject()
    lines = SOURCES[TOPIC].split(". ")
    text = " Tj T* ".join(f"({line.rstrip('.')}.)" for line in lines)
    stream.set_data(f"BT /F1 12 Tf 16 TL 30 360 Td {text} Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(stream)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def objective_payload(name, level, supplied):
    from app.services import listening_generation_v3, listening_native, reading_native

    reading = name.startswith("ulex_reading_")
    service = reading_native if reading else listening_native
    rows = questions(TOPIC, level, service.LEVELS[level][1])
    if "_generation_" in name:
        fields = ("type", "question", "options", "correct_index")
        if reading:
            fields = ("id", *fields, "evidence")
        elif level == "B2":
            fields = ("evidence_segment", "evidence", *fields)
            rows = [dict(row, evidence_segment=0) for row in rows]
        return {
            "objective": CHALLENGE[level][0],
            "passage" if reading else "script": TEXTS[TOPIC][level],
            "questions": [{key: row[key] for key in fields} for row in rows],
        }
    if reading:
        return {"verdict": "SUPPORTED", **dict.fromkeys(service.CHECKS, True), "questions": [
            {"id": row["id"], "supported": True, "visible_answerable": True,
             "correct_answer_explanation": row["explanation"],
             "option_assessments": [
                 {"option_index": index, "assessment": "SUPPORTED" if index == row["correct_index"] else "NOT_SUPPORTED",
                  "explanation": explanation}
                 for index, explanation in enumerate(row["option_explanations"])
             ]}
            for row in rows
        ]}
    reviewed = []
    for draft, row in zip(supplied["questions"], rows, strict=True):
        options = row["options"]
        shown = draft["options"]
        evidence = row["evidence"]
        segment = next((index for index, unit in enumerate(supplied["audible_segments"]) if evidence in unit["text"]), None)
        if segment is None:
            raise ValueError("Synthetic evidence is not audible.")
        reviewed.append({
            "id": row["id"], "supported": True, "audible_answer": True,
            "correct_index": shown.index(options[row["correct_index"]]),
            "evidence_segment": segment, "evidence": evidence, "explanation": row["explanation"],
            "option_explanations": [row["option_explanations"][options.index(option)] for option in shown],
        })
    return {"verdict": "SUPPORTED", **dict.fromkeys(listening_generation_v3.CHECKS, True), "questions": reviewed}


def productive_task(name, level):
    from app.services import speaking_pdf, writing_pdf

    requirements = [CHALLENGE[level][1], "Use only the visible context for source facts."]
    shared = {"objective": CHALLENGE[level][0], "requirements": requirements}
    if name == "ulex_writing_pdf_task_v1":
        return {**shared, "category": "SOURCE_DEPENDENT", "context": TEXTS[TOPIC][level],
                "source_summary": SOURCES[TOPIC]}
    if name == "ulex_speaking_pdf_generation_v1":
        return {**shared, "task_mode": "CONTEXT_EXPLANATION", "context_requirement": "CONTEXT_GROUNDED",
                "instruction": "Give one connected spoken response.", "public_context": TEXTS[TOPIC][level]}
    ids = [f"R{index + 1}" for index in range(len(requirements))]
    if name == "ulex_writing_pdf_support_v1":
        return {"verdict": "SUPPORTED", "reason": "SUPPORTED", **dict.fromkeys(writing_pdf.VERIFIER_FLAGS, True),
                "requirements": [{"id": item, "verdict": "SUPPORTED", "student_answerable": True} for item in ids]}
    return {"verdict": "SUPPORTED", "reason": "SUPPORTED", **dict.fromkeys(speaking_pdf.CHECKS, True),
            "requirements": [{"id": item, "supported": True, "student_answerable": True} for item in ids]}


def writing_feedback(supplied):
    from app.services import writing_ai_first, writing_structured_feedback

    if supplied["student_answer"].strip() != WRITING_ANSWER:
        raise ValueError("Use the published synthetic Writing answer for this test.")
    task = supplied["task"]
    evidence = supplied["answer_evidence"][0]["id"]
    observations = {
        "content": "The answer presents Lina's travel and reading activities.",
        "grammar": "The answer uses subject and verb clauses to describe the routine.",
        "vocabulary": "The response chooses concrete words for travel and study.",
        "organization": "The time expressions place activities in a readable sequence.",
    }
    criteria = {}
    for name, observation in observations.items():
        code = next(code for code, rule in writing_ai_first.PERFORMANCE_POLICY["codes"].items()
                    if rule["criterion"] == name and rule["kind"] == "DEMONSTRATED_ACHIEVEMENT")
        criteria[name] = {
            "score": 85, "finding": "NO_ISSUE", "confidence": "SUFFICIENT", "focus": None, "evidence_id": evidence,
            "performance_basis": {"code": code, "task_anchor": "OBJECTIVE", "observation": observation,
                                  "task_relation": f"For the {task['level']} task \"{task['objective']}\", the reader needs a clear account of the routine."},
            "strength": "The response communicates a clear sequence.", "guidance": None,
        }
    return {
        "transport_version": 3, "relevance": {"status": "ON_TOPIC", "evidence_id": evidence},
        "coverage": [{"id": row["id"], "status": "FULFILLED", "evidence_id": evidence} for row in task["requirements"]],
        "criteria": criteria,
        "correction_report": {"status": "REVIEWED", "limitation": None,
                              "checks": dict.fromkeys(writing_structured_feedback.CHECKS, True),
                              "strength_evidence": dict.fromkeys(criteria, evidence), "items": []},
    }


def speaking_feedback(supplied):
    from app.services.learning_review import CRITERIA

    if supplied["transcript"] != TRANSCRIPT:
        raise ValueError("Use the synthetic transcription for this test.")
    evidence = supplied["transcript_evidence"][0]["id"]
    scores = dict(zip(CRITERIA, (90, 85, 85, 80), strict=True))
    return {
        "assessment_version": 2, "score": 85,
        "feedback": "Your response explains Lina's routine. Link the before and after details more explicitly.",
        "strengths": ["You identify Lina's trip and arrival."], "improvements": ["Link the events with time phrases."],
        "score_breakdown": scores, "improved_version": TRANSCRIPT,
        "criteria_reviews": [
            {"criterion": name, "score": score, "what_was_good": "You describe a clear activity.",
             "explanation": "The response describes the sequence of familiar events.",
             "practice_tip": "Use a time phrase to connect the events.", "positive_evidence_id": evidence}
            for name, score in scores.items()
        ],
        "correction_report": {"status": "REVIEWED", "limitation": None, "strength_evidence": [evidence], "items": []},
    }


@lru_cache(maxsize=1)
def fixture_audio():
    from app.services.listening_audio import RATE, encode_mp3

    tone = b"".join(struct.pack("<h", int(1500 * math.sin(2 * math.pi * 440 * i / RATE))) for i in range(RATE))
    return encode_mp3(tone)


@lru_cache(maxsize=1)
def fixture_narration_chunks():
    from app.services.listening_narration import narration_chunks

    return frozenset(chunk.text for script in TEXTS[TOPIC].values()
                     for chunk in narration_chunks(script, legacy_language=False))


def generation_payload(packet):
    name = packet["text"]["format"]["name"]
    parts = packet["input"][0]["content"]
    if parts[0]["file_data"] != "data:application/pdf;base64," + base64.b64encode(fixture_pdf()).decode("ascii"):
        raise ValueError("Only the generated synthetic PDF is supported.")
    supplied = json.loads(parts[-1]["text"])
    level = supplied.get("cefr", supplied.get("level"))
    if level not in LEVELS:
        raise ValueError("Unknown synthetic lesson level.")
    if name in {
        "ulex_reading_pdf_generation_v1", "ulex_reading_pdf_verifier_v1",
        "ulex_listening_pdf_generation_v3", "ulex_listening_pdf_verifier_v3",
    }:
        return objective_payload(name, level, supplied)
    if name in {
        "ulex_writing_pdf_task_v1", "ulex_writing_pdf_support_v1",
        "ulex_speaking_pdf_generation_v1", "ulex_speaking_pdf_verifier_v1",
    }:
        return productive_task(name, level)
    raise ValueError("Unknown generation contract.")


def respond(request: httpx.Request) -> httpx.Response:
    if request.url.host != "ulex-mock-ai.invalid" or request.method != "POST":
        return httpx.Response(400, json={"error": {"message": "Unsupported offline request."}})
    try:
        path = request.url.path
        if path == "/v1/audio/transcriptions":
            return httpx.Response(200, json={"text": TRANSCRIPT, "languages": [{"code": "en"}]})
        packet = json.loads(request.content)
        if path == "/v1/audio/speech" and packet.get("input") in fixture_narration_chunks():
            return httpx.Response(200, content=fixture_audio(), headers={"Content-Type": "audio/mpeg"})
        if path == "/v1/responses":
            value = generation_payload(packet)
            return httpx.Response(200, json={"status": "completed", "output": [
                {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": json.dumps(value)}]},
            ]})
        if path == "/v1/chat/completions":
            name = packet["response_format"]["json_schema"]["name"]
            supplied = json.loads(packet["messages"][1]["content"])
            if name == "ulex_writing_structured_v3":
                value = writing_feedback(supplied)
            elif name == "ulex_speaking_assessment_v2":
                value = speaking_feedback(supplied)
            elif name == "ulex_speaking_feedback_verdict" and supplied["transcript"] == TRANSCRIPT:
                from app.services.speaking_semantics import FEEDBACK_CHECKS

                value = {"candidate_index": 0, "reason_code": "ACCEPTED", **dict.fromkeys(FEEDBACK_CHECKS, True)}
            else:
                raise ValueError("Unknown evaluation contract.")
            return httpx.Response(200, json={"id": "synthetic", "object": "chat.completion", "created": 0,
                "model": "gpt-5.5", "choices": [{"index": 0, "finish_reason": "stop",
                    "message": {"role": "assistant", "content": json.dumps(value)}}]})
    except (ValueError, TypeError, KeyError, IndexError, StopIteration):
        pass
    return httpx.Response(400, json={"error": {"message": "Unsupported offline fixture."}})


def mock_client(*, max_retries=None, timeout=None) -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key="offline-placeholder", base_url=MOCK_URL, max_retries=0, timeout=timeout or 60,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond), trust_env=False),
    )
