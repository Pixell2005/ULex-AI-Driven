"""Post-completion review. Objective evidence is quoted, never generated."""
from app.services.grounding import related_correction
import re

REVIEW_KEY = '_ulex_review_v1'
CRITERIA = ('content', 'grammar', 'vocabulary', 'organization')


def stored_review(value):
    """Malformed historical details are omitted; aggregate results stay intact."""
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


def objective_review(rows: list[dict], selections: dict, skill: str) -> dict | None:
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
                    reviews[-1].update(student_review(metadata, passage, key, selected))
                except ReviewContractError:
                    raise RuntimeError('Saved semantic review is unavailable.') from None
            else:
                reviews[-1]['legacy_review'] = True
    return {'version': 1, 'question_reviews': reviews,
            'correct_count': sum(r['is_correct'] for r in reviews), 'total_questions': len(rows),
            'transcript': (rows[0].get('reading_passage') or None) if skill == 'listening' else None}


def parse_corrective_feedback(data: dict, answer: str, speaking: bool, *, semantic_speaking=False) -> dict:
    """Fail closed on malformed scores, invented quotes and audio assessment."""
    def score(value):
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError('Invalid evaluation score.')
        return value

    def text(value, nullable=False):
        if nullable and value is None:
            return None
        if not isinstance(value, str) or not value.strip() or len(value) > 1500:
            raise ValueError('Invalid corrective feedback text.')
        return value.strip()

    score(data.get('score'))
    text(data.get('feedback'))
    for field in ('strengths', 'improvements'):
        if not isinstance(data.get(field), list) or len(data[field]) > 8:
            raise ValueError('Invalid feedback list.')
        for value in data[field]:
            text(value)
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
        if score(item.get('score')) != score(breakdown[name]):
            raise ValueError('Criterion score mismatch.')
        row = {'criterion': name, 'score': item['score']}
        for field in ('what_was_good', 'issue', 'evidence_from_student_answer', 'correction', 'explanation', 'improved_example', 'practice_tip'):
            row[field] = text(item.get(field), nullable=field in ('issue', 'evidence_from_student_answer', 'correction', 'improved_example'))
        fragment = row['evidence_from_student_answer']
        if fragment and (len(fragment) > 250 or fragment not in answer):
            raise ValueError('Feedback quote is not an exact short student fragment.')
        if row['issue'] and (not fragment or not row['correction'] or not row['improved_example']):
            raise ValueError('A correction must be grounded in the submitted answer.')
        if not row['issue'] and (row['correction'] or row['improved_example']):
            raise ValueError('Do not invent corrections for a criterion without an issue.')
        if row['issue'] and not (speaking and semantic_speaking):
            related_correction(fragment, row['correction'], row['improved_example'], row['explanation'])
        cleaned.append(row)
    improved = text(data.get('improved_version'), nullable=True)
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
                     r'\b(?:paus\w*|timing|delivery|speed|pace|prosody|diction|enunciation|articulation|hesitat\w*|stutter\w*)\b')
        if re.search(forbidden, ' '.join(claims), re.I):
            raise ValueError('Unsupported audio assessment in transcript feedback.')
    return {'version': 1, 'criteria_reviews': cleaned, 'improved_version': improved,
            'basis': 'Server-generated speech transcript text only; no audio assessment.' if speaking else 'Submitted writing text'}
