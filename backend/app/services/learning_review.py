"""Post-completion review. Objective evidence is quoted, never generated."""
from app.services.grounding import related_correction
import re

REVIEW_KEY = '_ulex_review_v1'
CRITERIA = ('content', 'grammar', 'vocabulary', 'organization')


def stored_review(value):
    """Malformed historical details are omitted; aggregate results stay intact."""
    if isinstance(value,dict) and type(value.get('version')) is int and value['version']==5:
        from app.services.writing_ai_first import valid_saved
        return value if valid_saved(value) else None
    if isinstance(value,dict) and type(value.get('version')) is int and value['version']==4:
        from app.services.writing_v4 import valid_saved
        return value if valid_saved(value) else None
    if isinstance(value,dict) and type(value.get('version')) is int and value['version']==3:
        from app.services.writing_v3 import valid_saved
        return value if valid_saved(value) else None
    if isinstance(value, dict) and type(value.get('version')) is int and value['version'] == 2:
        from app.services.writing_development import valid_saved
        return value if valid_saved(value) else None
    def text(v): return isinstance(v, str) and bool(v.strip()) and len(v) <= 10000
    def nullable(v): return v is None or text(v)
    def integer(v, maximum): return type(v) is int and 0 <= v <= maximum
    if not isinstance(value, dict) or type(value.get('version')) is not int or value['version'] != 1:
        return None
    if ('question_reviews' in value) == ('criteria_reviews' in value):
        return None
    if 'question_reviews' in value:
        rows = value['question_reviews']
        if not isinstance(rows, list) or not 1 <= len(rows) <= 50:
            return None
        for i, row in enumerate(rows):
            if (not isinstance(row, dict) or type(row.get('question_index')) is not int or row['question_index'] != i
                    or not integer(row.get('selected_option'), 3) or type(row.get('is_correct')) is not bool
                    or not all(text(row.get(k)) for k in ('question', 'selected_answer', 'correct_answer', 'explanation'))
                    or not all(k in row and nullable(row[k]) for k in ('evidence', 'tip'))):
                return None
        if (value.get('total_questions') != len(rows) or type(value.get('total_questions')) is not int
                or not integer(value.get('correct_count'), len(rows))
                or value['correct_count'] != sum(row['is_correct'] for row in rows)
                or not nullable(value.get('transcript'))):
            return None
    else:
        rows = value['criteria_reviews']
        if not isinstance(rows, list) or len(rows) != 4:
            return None
        names = []
        for row in rows:
            if (not isinstance(row, dict) or row.get('criterion') not in CRITERIA
                    or not integer(row.get('score'), 100)
                    or not all(text(row.get(k)) for k in ('what_was_good', 'explanation', 'practice_tip'))
                    or not all(k in row and nullable(row[k]) for k in ('issue', 'evidence_from_student_answer', 'correction', 'improved_example'))):
                return None
            if row.get('issue') and not all(text(row.get(k)) for k in ('evidence_from_student_answer', 'correction', 'improved_example')):
                return None
            if not row.get('issue') and (row.get('correction') or row.get('improved_example')):
                return None
            names.append(row['criterion'])
        if len(set(names)) != 4 or not text(value.get('basis')) or not nullable(value.get('improved_version')):
            return None
    return value


def objective_review(rows: list[dict], selections: dict, skill: str, *, for_binding=False) -> dict | None:
    if not rows or set(selections) != {str(i) for i in range(len(rows))}:
        if skill == 'reading' and any(row.get('review_metadata') is not None for row in rows):
            raise RuntimeError('Saved semantic review is unavailable.')
        return None  # Historical sessions without recoverable submissions.
    reviews = []
    for i, row in enumerate(rows):
        options, key, selected = row.get('options'), row.get('correct_index'), selections[str(i)]
        if (row.get('question_index') != i or not isinstance(options, list)
                or not all(isinstance(option, str) for option in options)
                or type(key) is not int or type(selected) is not int
                or not 0 <= key < len(options) or not 0 <= selected < len(options)):
            if skill == 'reading' and row.get('review_metadata') is not None:
                raise RuntimeError('Saved semantic review is unavailable.')
            return None
        answer = options[key]
        passage = row.get('reading_passage') or ''
        if not isinstance(passage, str):
            passage = ''
        # Only claim direct support when the complete answer occurs in a sentence.
        sentences = re.split(r'(?<=[.!?])\s+|\n+', passage)
        evidence = next((s.strip() for s in sentences if isinstance(answer, str)
                         and answer.strip() and re.search(r'(?<!\w)' + re.escape(answer.strip()) + r'(?!\w)', s, re.I)), None)
        correct = selected == key
        explanation = ('Your answer matches the stored correct answer. ' if correct else
                       'Your answer differs from the stored correct answer. ')
        explanation += (f'The quoted sentence includes “{answer}”. Compare this detail with the question.' if evidence else
                        'No exact supporting sentence was identified automatically. Read the full passage and compare the options; the answer may require interpretation.')
        if skill == 'listening':
            explanation = explanation.replace('passage', 'transcript')
        reviews.append({
            'question_index': i, 'question': row.get('question_text', ''),
            'selected_option': selected, 'selected_answer': options[selected],
            'correct_answer': answer, 'is_correct': correct,
            'explanation': explanation, 'evidence': evidence,
            'tip': ('Replay the relevant audio and listen for details before comparing the options.'
                    if skill == 'listening' else 'Find the relevant sentence, then compare all options.') if not correct else None,
        })
        if skill == 'reading':
            from app.services.semantic_review_contract import student_review, ReviewContractError
            metadata = row.get('review_metadata')
            if metadata is not None:
                try:
                    reviews[-1].update(student_review(metadata, passage, key, selected, for_binding=for_binding))
                except ReviewContractError:
                    raise RuntimeError('Saved semantic review is unavailable.') from None
            else:
                reviews[-1]['legacy_review'] = True
    return {'version': 1, 'question_reviews': reviews,
            'correct_count': sum(r['is_correct'] for r in reviews), 'total_questions': len(rows),
            'transcript': (rows[0].get('reading_passage') or None) if skill == 'listening' else None}


class SpeakingScoreInvalid(ValueError):
    """Fixed score location only. Never carry the rejected value or text."""
    def __init__(self,category):
        self.category=category
        super().__init__('Invalid evaluation score.')


SPEAKING_TEXT_FIELDS = {
    'feedback': 'FEEDBACK_MAIN_TEXT_INVALID',
    'strengths': 'FEEDBACK_STRENGTH_INVALID',
    'improvements': 'FEEDBACK_IMPROVEMENT_INVALID',
    'what_was_good': 'FEEDBACK_WHAT_WAS_GOOD_INVALID',
    'issue': 'FEEDBACK_ISSUE_TEXT_INVALID',
    'evidence_from_student_answer': 'FEEDBACK_EVIDENCE_TEXT_INVALID',
    'correction': 'FEEDBACK_CORRECTION_TEXT_INVALID',
    'explanation': 'FEEDBACK_EXPLANATION_INVALID',
    'improved_example': 'FEEDBACK_IMPROVED_EXAMPLE_TEXT_INVALID',
    'practice_tip': 'FEEDBACK_PRACTICE_TIP_INVALID',
    'improved_version': 'FEEDBACK_IMPROVED_VERSION_TEXT_INVALID',
}


class SpeakingFeedbackTextInvalid(ValueError):
    """Only a fixed parser location; never retain the rejected value."""
    def __init__(self, category):
        self.category = category if type(category) is str and category in SPEAKING_TEXT_FIELDS.values() else 'FEEDBACK_TEXT_INVALID'
        super().__init__('Invalid corrective feedback text.')


def parse_corrective_feedback(data: dict, answer: str, speaking: bool, *, semantic_speaking=False, structured_writing=False, writing_question=None, writing_level=None) -> dict:
    # Legacy callers remain available for historical format checks. The live
    # Writing evaluator always opts into the operation contract; stored_review
    # continues reading completed version-1 reviews without re-evaluation.
    """Fail closed on malformed scores, invented quotes and audio assessment."""
    writing_v2 = not speaking and structured_writing and data.get('review_version') == 2
    candidate_rows = data.get('criteria_reviews')
    if not speaking and structured_writing and ('review_version' in data or
            isinstance(candidate_rows, list) and any(isinstance(row, dict) and 'feedback_mode' in row for row in candidate_rows)):
        if not writing_v2 or type(data.get('review_version')) is not int:
            raise ValueError('Invalid Writing feedback version.')
    if writing_v2 and (not isinstance(writing_question, str) or not writing_question.strip() or len(writing_question) > 1500 or not answer.strip()):
        raise ValueError('Writing task and answer are required for developmental feedback.')
    def score(value,category):
        if type(value) is not int or not 0 <= value <= 100:
            if speaking and semantic_speaking:raise SpeakingScoreInvalid(category)
            raise ValueError('Invalid evaluation score.')
        return value

    def text(value, nullable=False, category=None):
        if nullable and value is None:
            return None
        if not isinstance(value, str) or not value.strip() or len(value) > 1500:
            if speaking and semantic_speaking:raise SpeakingFeedbackTextInvalid(category)
            raise ValueError('Invalid corrective feedback text.')
        return value.strip()

    score(data.get('score'),'FEEDBACK_OVERALL_SCORE_INVALID')
    text(data.get('feedback'), category=SPEAKING_TEXT_FIELDS['feedback'])
    for field in ('strengths', 'improvements'):
        if not isinstance(data.get(field), list) or len(data[field]) > 8:
            raise ValueError('Invalid feedback list.')
        for value in data[field]:
            text(value, category=SPEAKING_TEXT_FIELDS[field])
    breakdown = data.get('score_breakdown')
    details = data.get('criteria_reviews')
    if not isinstance(breakdown, dict) or set(breakdown) != set(CRITERIA):
        raise ValueError('Invalid rubric.')
    if not isinstance(details, list) or len(details) != len(CRITERIA):
        raise ValueError('Missing corrective criteria.')
    seen = set()
    cleaned = []
    for item in details:
        if not isinstance(item, dict) or item.get('criterion') not in CRITERIA or item['criterion'] in seen:
            raise ValueError('Invalid criterion.')
        name = item['criterion']; seen.add(name)
        if score(item.get('score'),'FEEDBACK_CRITERION_SCORE_INVALID') != score(breakdown[name],'FEEDBACK_BREAKDOWN_SCORE_INVALID'):
            raise ValueError('Criterion score mismatch.')
        row = {'criterion': name, 'score': item['score']}
        if writing_v2:
            from app.services.writing_development import row_mode
            developmental = row_mode(item, answer, writing_level)
            if developmental is not None:
                cleaned.append(developmental)
                continue
            row.update(feedback_mode=item['feedback_mode'], development_kind=None,
                       guidance=None, hypothetical_example=None)
        for field in ('what_was_good', 'issue', 'evidence_from_student_answer', 'correction', 'explanation', 'improved_example', 'practice_tip'):
            row[field] = text(item.get(field), nullable=field in ('issue', 'evidence_from_student_answer', 'correction', 'improved_example'), category=SPEAKING_TEXT_FIELDS[field])
        fragment = row['evidence_from_student_answer']
        if fragment and (len(fragment) > 250 or fragment not in answer):
            raise ValueError('Feedback quote is not an exact short student fragment.')
        if row['issue'] and (not fragment or not row['correction'] or not row['improved_example']):
            raise ValueError('A correction must be grounded in the submitted answer.')
        if not row['issue'] and (row['correction'] or row['improved_example']):
            raise ValueError('Do not invent corrections for a criterion without an issue.')
        if not speaking and structured_writing:
            from app.services.writing_corrections import reconstruct, InvalidOperation
            if 'correction_operation' not in item or not row['issue'] and item['correction_operation'] is not None:
                raise InvalidOperation('SCHEMA', name)
            if row['issue']:
                # Every v1 issue is rendered as a correction. Nonlocal coaching
                # needs an explicit saved/public contract; fail closed rather
                # than invent facts or relabel a real weakness as handled well.
                row['correction'] = reconstruct({**row, 'correction_operation': item['correction_operation']}, answer)
        elif row['issue'] and not (speaking and semantic_speaking):
            related_correction(fragment, row['correction'], row['improved_example'], row['explanation'], writing_auxiliary=not speaking)
        cleaned.append(row)
    improved = text(data.get('improved_version'), nullable=not (speaking and semantic_speaking), category=SPEAKING_TEXT_FIELDS['improved_version'])
    if writing_v2 and improved is not None:
        raise ValueError('Writing v2 uses validated local examples, not a full-answer rewrite.')
    if improved and not (speaking and semantic_speaking):
        from app.services.grounding import terms
        if terms(improved) != terms(answer):
            raise ValueError('Improved version changes intended content')
    if speaking:
        # Inspect generated claims only; student quotations may mention these topics.
        claims = [data['feedback'], *data['strengths'], *data['improvements'], improved or '']
        claims += [str(v) for row in cleaned for k, v in row.items() if k != 'evidence_from_student_answer']
        forbidden = (r'pronunci\w*|\baccent\w*|intonation|(?:speech|speaking)\s*rate|fluency|'
                     r'(?:audio|voice|vocal)\s*(?:quality|confidence|tone|pitch)|microphone|'
                     r'\b(?:word|syllable|sentence)\s*stress|\bstress\s*(?:pattern|placement)|'
                     r'\bsound(?:s|ed|ing)?\b.{0,25}\bconfiden\w*|\b(?:audible|vocal)\s*confiden\w*|'
                     r'(?:sp(?:eak|oke|oken|eech)|talk)\w*.{0,25}(?:quick|slow|fast|pace)|'
                     r'\b(?:prosody|diction|enunciation|articulation|stutter\w*)\b')
        # Topic words alone are not observations of a Student's voice. In
        # particular, delivery/pace/pitch/volume may describe material content.
        # This is a conservative claim filter, not a semantic audio assessor;
        # the independent feedback verifier still checks no_acoustic_claims.
        acoustic = r'(?:paus\w*|timing|delivery|speed|pace|pacing|pitch|volume|waveform|breathiness|loudness|hesitat\w*)'
        attributed = (r'\b(?:your|student\x27s|learner\x27s|speaker\x27s)\s+(?:(?:overall|vocal|voice|speaking|speech|natural)\s+){0,2}' + acoustic + r'\b|'
                      r'\b(?:improve|adjust|reduce|increase|control)\s+(?:your\s+)?' + acoustic + r'\b')
        if any(re.search(forbidden, claim, re.I) or re.search(attributed, claim, re.I)
               or re.fullmatch(r'\s*(?:natural\s+)?' + acoustic + r'[.!]?\s*', claim, re.I)
               for claim in claims):
            raise ValueError('Unsupported audio assessment in transcript feedback.')
    result = {'version': 2 if writing_v2 else 1, 'criteria_reviews': cleaned, 'improved_version': improved,
            'basis': 'Server-generated speech transcript text only; no audio assessment.' if speaking else 'Submitted writing text'}
    if writing_v2:
        from app.services.writing_policy import word_count
        result.update(skill='writing', task_reference=writing_question, answer_word_count=word_count(answer))
        from app.services.writing_development import valid_saved
        if not valid_saved(result):
            raise ValueError('Invalid Writing v2 saved review.')
    return result
