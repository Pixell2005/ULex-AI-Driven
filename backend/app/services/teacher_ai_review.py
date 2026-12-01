"""Allowlisted exercise evidence for an already authorized Teacher review."""

from app.services import listening_native, reading_native, speaking_saved_review, writing_task
from app.services.learning_review import CRITERIA
from app.services.supabase_service import supabase_get_one, supabase_select


_SESSION_FIELDS = (
    "id,student_id,material_id,skill,cefr_level_at_session,score,feedback,"
    "strengths,improvements,score_breakdown,answers,writing_text,created_at,duration_seconds"
)
_QUESTION_FIELDS = "question_index,question_text,options,correct_index,reading_passage,review_metadata"


def _text(value, limit=10_000):
    return value if isinstance(value, str) and value.strip() and len(value) <= limit else None


def _text_list(value):
    if not isinstance(value, list):
        return []
    return [item for item in value if _text(item)]


def _score_breakdown(value):
    if not isinstance(value, dict):
        return {}
    return {key: score for key, score in value.items()
            if key in CRITERIA and type(score) in (int, float) and 0 <= score <= 100}


def _option_index(value, options):
    return value if type(value) is int and 0 <= value < len(options) else None


def _objective_questions(rows, answers):
    selections = answers if isinstance(answers, dict) else {}
    questions = []
    for row in rows:
        index = row.get("question_index")
        question = _text(row.get("question_text"))
        options = row.get("options")
        if type(index) is not int or index < 0 or question is None:
            continue
        if not isinstance(options, list) or any(_text(option) is None for option in options):
            # Keep the original question visible for legacy rows without saved options.
            options = []
        questions.append({
            "question_index": index,
            "question": question,
            "options": options,
            "correct_index": _option_index(row.get("correct_index"), options),
            "student_index": _option_index(selections.get(str(index)), options),
        })
    return questions


def _objective_source(saved, rows):
    if saved["skill"] == "listening":
        task = listening_native.bound(saved, rows)
        if task is not None:
            listening_native.canonical(saved, task, supabase_get_one)
            listening_native.require_audio(saved, task)
            return task["script"]
    else:
        task = reading_native.load(saved, rows, supabase_get_one)
        if task is not None:
            return task["passage"]
    # Older completed exercises may store their source as plain text on every question.
    source = _text(rows[0].get("reading_passage")) if rows else None
    if source is not None and all(row.get("reading_passage") == source for row in rows):
        return source
    return None


def _prompt(instruction, question):
    if instruction and question and instruction != question:
        return f"{instruction}\n\n{question}"
    return question or instruction


def load_review_content(context: dict) -> dict:
    """Read saved content following the classroom authorization RPC.

    The caller supplies identity from that RPC, not from query or body parameters.
    Keep historical omissions explicit and never return private envelopes or receipts.
    """
    scope = {"id": context["session_id"], "student_id": context["student_id"],
             "material_id": context["material_id"], "skill": context["skill"]}
    saved = supabase_get_one("practice_sessions", scope, _SESSION_FIELDS)
    if (not saved or any(saved.get(key) != expected for key, expected in scope.items())
            or type(saved.get("score")) is not int or saved["score"] != context["score"]
            or saved.get("cefr_level_at_session") != context.get("level")):
        raise ValueError("Saved practice no longer matches the authorized review.")

    source_text = prompt = answer = None
    questions = []
    skill = saved["skill"]
    if skill in ("reading", "listening"):
        rows = supabase_select("exercise_questions", {
            "session_id": f"eq.{saved['id']}",
            "skill": f"eq.{skill}",
            "select": _QUESTION_FIELDS,
            "order": "question_index.asc",
            "limit": "50",
        })
        source_text = _objective_source(saved, rows)
        questions = _objective_questions(rows, saved.get("answers"))
    elif skill == "speaking":
        public = speaking_saved_review.context(saved, read=supabase_get_one)
        prompt = _prompt(public.get("instruction"), public.get("prompt"))
        source_text = public.get("text")
        answer = public.get("transcript")
    elif skill == "writing":
        row = supabase_get_one("exercise_questions", {
            "session_id": saved["id"], "question_index": "0", "skill": skill,
        }, "question_text")
        prompt = _text(row.get("question_text")) if row else None
        answer = _text(saved.get("writing_text"))
        if prompt:
            task = writing_task.load(saved, prompt, saved.get("cefr_level_at_session"))
            if task is not None:
                source_text = writing_task.public(task).get("context")
                prompt = _prompt(task.get("instruction"), prompt)
    else:
        raise ValueError("Unsupported practice skill.")

    return {
        "source_text": source_text,
        "prompt": prompt,
        "answer": answer,
        "questions": questions,
        "feedback": _text(saved.get("feedback")),
        "strengths": _text_list(saved.get("strengths")),
        "improvements": _text_list(saved.get("improvements")),
        "score_breakdown": _score_breakdown(saved.get("score_breakdown")),
    }
