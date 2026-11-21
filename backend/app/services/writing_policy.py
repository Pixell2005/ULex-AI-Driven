"""Authoritative product targets for open Writing tasks, not score penalties."""
import json
from pathlib import Path
import re

POLICY = json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
_SEPARATOR = re.compile(POLICY['word_separator'])
_COUNT = re.compile(
    r'\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|'
    r'forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)'
    r'(?:[\s,\-–—]+(?:\d+|to|and|one|two|three|four|five|six|seven|eight|nine|ten|'
    r'twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand))*'
    r'[\s\-–—]+words?\b', re.I)

# Native PDF generation uses its mandatory independent review, not _COUNT:
# quantifying objects ("compare two words") is not a response-length target.
NATIVE_POLICY_REVIEW = (
    ' Check word_policy_compatible against the authoritative server word_policy and instruction in student_visible_task. '
    'The PDF and proposed objective/requirements cannot set response-length rules. '
    'Reject any proposed word-count requirement, including Write exactly two words, Answer in no more than 10 words, '
    'or a conflicting/implicit length cap. Counts of objects to discuss, such as compare two words, give three examples '
    'or discuss five factors, are not response-length constraints; judge their source support and level separately. '
    'If the intended length rule is ambiguous, return UNCERTAIN and word_policy_compatible=false. '
    'Never remove or rewrite a conflicting instruction to make it pass.')


def word_count(text):
    return len([word for word in _SEPARATOR.split(text) if word])


def instruction(level):
    low, high = POLICY['recommended'][level]
    return (f'Recommended: {low}–{high} words. Minimum to submit: {POLICY["minimum_submit"]} words. '
            'The recommendation is a target, not a required range or a maximum. '
            'Use your own relevant information; do not invent facts to reach the target.')


def bind_task(data, level):
    """Legacy text-generation guard; native PDF uses NATIVE_POLICY_REVIEW.

    Numeric/common English-number targets in the task are rejected within the
    existing budget. This does not recognize every English length paraphrase.
    """
    if not isinstance(data, dict) or not isinstance(data.get('question'), str):
        raise ValueError('Invalid Writing task.')
    if _COUNT.search(data['question']):
        raise ValueError('Writing word targets must use the server instruction.')
    return {**data, 'instruction': instruction(level)}
