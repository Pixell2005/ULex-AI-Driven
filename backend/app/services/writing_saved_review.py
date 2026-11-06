"""Writing saved-detail projection. Academic readers stay unchanged; records never repaired."""
from app.services.learning_review import REVIEW_KEY, stored_review
from app.services import writing_task as task

UNAVAILABLE = 'Detailed Writing assessment could not be confirmed. Your saved score is shown.'
TEMPORARY = 'Detailed Writing assessment is temporarily unavailable. Your saved score is shown; please try loading the result again.'
RECORD_ERROR = 'Could not confirm your saved Writing result.'
REQUIRED_ROW = frozenset(('id', 'student_id', 'material_id', 'skill', 'cefr_level_at_session',
                          'writing_text', 'score', 'score_breakdown', 'answers'))


class RecordUnavailable(ValueError):
    pass


def project(row, *, session_id, owner_id, read, canonical=None):
    """Caller authorizes owner first. IDs here are trusted lookup context, never review IDs.

    canonical is request-local context already loaded by the pending evaluator.
    Missing/mismatched detail returns basic-only; transient reads get a distinct notice.
    """
    if (not isinstance(row, dict) or str(row.get('id')) != session_id
            or str(row.get('student_id')) != owner_id or row.get('skill') != 'writing'
            or type(row.get('score')) is not int or not 0 <= row['score'] <= 100):
        raise RecordUnavailable(RECORD_ERROR)
    basic = dict(score=row['score'], feedback=UNAVAILABLE, strengths=[], improvements=[],
                 score_breakdown=None, review=None)
    raw = (row.get('answers') or {}).get(REVIEW_KEY) if isinstance(row.get('answers'), dict) else None
    review = stored_review(raw)
    if review is None:
        return basic
    if review.get('version') not in (3, 4, 5):
        # Old readers still validate their own contracts. They lack full answer/action
        # identity: optional comparisons cannot turn them into fully bound modern detail.
        return basic
    answer = row.get('writing_text')
    if (not isinstance(answer, str) or not isinstance(review.get('answer_text'), str)
            or answer != review['answer_text'].strip()):
        return basic
    assessment = review.get('ai_assessment') if review['version'] == 5 else review.get('assessment')
    if not isinstance(assessment, dict):
        return basic
    breakdown = row.get('score_breakdown')
    if (not isinstance(breakdown, dict) or set(breakdown) != {'content', 'grammar', 'vocabulary', 'organization'}
            or any(type(x) is not int or not 0 <= x <= 100 for x in breakdown.values())
            or row['score'] != assessment.get('score') or breakdown != assessment.get('score_breakdown')):
        return basic
    try:
        if canonical is None:
            try:
                question = read('exercise_questions', {'session_id': session_id, 'question_index': '0'}, 'id,question_text')
            except (ValueError, RuntimeError):
                return {**basic, 'feedback': TEMPORARY}
            if not question or not isinstance(question.get('question_text'), str):
                return basic
            envelope = task.load(row, question['question_text'], row.get('cefr_level_at_session'))
        else:
            # Context originates from this route's canonical loader, not a browser.
            if (canonical['session_id'] != session_id or canonical['owner_id'] != owner_id
                    or canonical['material_id'] != str(row.get('material_id'))
                    or canonical['level'] != row.get('cefr_level_at_session')):
                return basic
            envelope = canonical['envelope']
            if envelope is not None and envelope['question'] != canonical['question']:
                return basic
        if envelope is None:
            return basic  # A modern review cannot use the legacy missing-action path.
        task.validate(envelope)
        if (envelope['owner_id'] != owner_id or envelope['material_id'] != str(row.get('material_id'))
                or envelope['level'] != row.get('cefr_level_at_session')
                or review.get('task') != task.public(envelope)):
            return basic
    except RuntimeError:
        return {**basic, 'feedback': TEMPORARY}
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        return basic
    from app.services.writing_ai_first import saved_fields
    fields = saved_fields(raw, review)
    # Derived prose is safe only after binding; scores always remain the saved row's.
    from app.services.writing_structured_feedback import projection
    return dict(score=row['score'], feedback=fields['feedback'], strengths=fields.get('strengths') or [],
                improvements=fields.get('improvements') or [], score_breakdown=dict(breakdown), review=review,
                **(projection(row, review) if review.get('version') == 5 else {}))
