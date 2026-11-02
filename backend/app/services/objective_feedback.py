"""Deterministic feedback from validated objective outcomes, not inferred mastery.

No provider calls, no answer repair, no new score bands or rubric weights.
Question types must come from the bound task; unknown legacy types stay unknown.
"""
TYPES = {
    'detail': ('Detail', 'Find the specific fact asked about and compare it with every option.'),
    'main_idea': ('Main idea', 'Consider the whole context rather than one supporting detail.'),
    'vocabulary': ('Vocabulary', 'Use the surrounding sentence to check the meaning of the word.'),
    'cause_effect': ('Cause and effect', 'Check which event is the cause and which is the result.'),
    'inference': ('Inference', 'Link the supporting clues without adding assumptions.'),
    'sequence': ('Sequence', 'Check the order of the events before comparing the options.'),
    'purpose': ('Purpose', 'Identify the purpose supported by the context rather than guessing a motive.'),
    'interpretation': ('Interpretation', 'Check the statement against its surrounding context.'),
    'implication': ('Implication', 'Use the evidence to check what follows without going beyond its support.'),
}

OLD_STRENGTH = 'Good comprehension.'
OLD_IMPROVEMENT = 'Review the passage or replay the audio and focus on the question details.'


def saved_projection(row, review, *, audio_available=False):
    """Replace only the known obsolete template on reads, never stored data.

    Do not reinterpret other historical teacher/model feedback or change scores.
    Missing/inconsistent outcomes cannot establish question-specific achievements.
    """
    if row.get('skill') not in ('reading', 'listening'):
        return {}
    if (row.get('strengths') != [OLD_STRENGTH]
            and row.get('improvements') != [OLD_IMPROVEMENT]):
        return {}
    rows = review.get('question_reviews') if isinstance(review, dict) else None
    if (isinstance(rows, list) and rows and all(isinstance(r, dict) and type(r.get('is_correct')) is bool for r in rows)
            and review.get('total_questions') == len(rows) and review.get('correct_count') == sum(r['is_correct'] for r in rows)
            and round(100 * sum(r['is_correct'] for r in rows) / len(rows)) == row.get('score')):
        outcomes = [{'correct': r['is_correct'], 'type': r.get('question_type')
                     if r.get('legacy_review') is False or r.get('listening_native') is True else None} for r in rows]
        return feedback(row['skill'], outcomes, audio_available=audio_available,
                        transcript_available=bool(review.get('transcript')))
    return {'feedback': f"Saved {row['skill'].capitalize()} score: {row.get('score')}%. Detailed answer outcomes are unavailable.",
            'strengths': [], 'improvements': []}


def references(indices):
    return ('Question ' if len(indices) == 1 else 'Questions ') + ', '.join(str(i + 1) for i in indices)


def feedback(skill, outcomes, *, audio_available=False, transcript_available=False):
    if skill not in ('reading', 'listening'):
        raise ValueError('Objective feedback requires Reading or Listening.')
    correct = [i for i, row in enumerate(outcomes) if row['correct']]
    missed = [i for i, row in enumerate(outcomes) if not row['correct']]
    total = len(outcomes)
    if not total: raise ValueError('Objective feedback requires question outcomes.')
    summary = f'{skill.capitalize()}: {len(correct)} of {total} correct in this practice.'
    strengths = [f'You answered {references(correct)} correctly.'] if correct else []
    if not missed:
        return {'feedback': summary + ' All answers were correct on this attempt.',
                'strengths': strengths, 'improvements': []}

    if skill == 'reading':
        strategy = 'Read the relevant passage again and compare the evidence with each option.'
    elif audio_available:
        strategy = 'Replay the relevant audio and check the evidence' + (' in the transcript.' if transcript_available else ' before choosing.')
    elif transcript_available:
        strategy = 'Review the relevant transcript and compare its evidence with each option.'
    else:
        strategy = 'In your next Listening practice, listen for evidence before choosing an option.'

    groups = {}
    for i in missed:
        kind = outcomes[i].get('type')
        groups.setdefault(kind if kind in TYPES else None, []).append(i)
    improvements = []
    for kind, indices in groups.items():
        label, focus = TYPES[kind] if kind else ('', '')
        improvements.append(f'{references(indices)}' + (f' ({label})' if label else '') + ': ' + strategy + (' ' + focus if focus else ''))
    return {'feedback': summary + f' Review {references(missed)} next.',
            'strengths': strengths, 'improvements': improvements}
