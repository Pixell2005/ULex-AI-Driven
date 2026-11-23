"""Generation-boundary formatting only; saved snapshots remain byte-bound.

Never supply words, change punctuation/case/numbers, or repair semantic claims.
The canonical candidate must still pass every local and semantic check.
"""
import re

# Unicode horizontal space separators (Zs) can vary in PDF/model formatting.
# Do not fold zero-width characters, soft hyphens, punctuation or other controls.
_EVIDENCE_SPACES = ' \t\r\n\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000'
_EVIDENCE_PARTS = re.compile('[' + re.escape(_EVIDENCE_SPACES) + ']+|[^' + re.escape(_EVIDENCE_SPACES) + ']')


def exact_evidence(context, quote):
    if not isinstance(context, str) or not isinstance(quote, str) or quote in context:
        return quote
    if len(context) > 3000 or len(quote) > 3000:
        return quote

    def mapped(text):
        chars, spans = [], []
        for match in _EVIDENCE_PARTS.finditer(text):
            chars.append(' ' if match[0][0] in _EVIDENCE_SPACES else match[0])
            spans.append(match.span())
        return ''.join(chars), spans

    haystack, spans = mapped(context)
    needle, _ = mapped(quote)
    needle = needle.strip(' ')
    start = haystack.find(needle) if needle else -1
    if start < 0:
        return quote  # Existing strict validator reports absent evidence.
    return context[spans[start][0]:spans[start + len(needle) - 1][1]]


def unfinished_at_limit(text, limit):
    """Detect an abrupt ending in a new draft that fills its character field."""
    return (isinstance(text, str) and len(text) == limit
            and not text.rstrip(" \t\r\n\"'”’)]}").endswith(('.', '!', '?')))


def canonical_candidate(candidate, field):
    """Copy new Generator output; Verifier sees precisely the stored spans."""
    if not isinstance(candidate, dict) or not isinstance(candidate.get('questions'), list):
        return candidate
    return {**candidate, 'questions': [
        {**q, 'evidence': exact_evidence(candidate.get(field), q['evidence'])}
        if isinstance(q, dict) and 'evidence' in q else q
        for q in candidate['questions']]}


AUTHOR_RESERVE = (
    ' After the five primary questions, append one distinct sixth question as a reserve if the same material supports '
    'another answerable question at the requested CEFR. Select the exact supporting excerpt before drafting the reserve. '
    'Apply the same requirements to the reserve. Otherwise return five.'
)

REVIEW_RESERVE = (
    ' The first five questions are primary; Q6 is the reserve. Check the five primary questions first. '
    'Keep them if all pass. Substitute Q6 only if exactly one primary item fails and the resulting set of five '
    'passes every check, including CEFR. Set replaced_question_id to the ID of that primary item, or null if keeping '
    'the primary set. Return five question reviews in final slot order, using the assigned IDs, including Q6 in a '
    'replaced slot. Base all flags, answers, and explanations on this final set. If there is no passing set, '
    'return UNSUPPORTED or UNCERTAIN, with replaced_question_id null and the original five IDs.'
)


def split_draft_questions(rows):
    if type(rows) is list and len(rows) == 6:
        return rows[:5], rows[5]
    return rows, None


def reserve_review_fields(fields, reserve):
    if reserve is None:
        return fields
    return {**fields, 'replaced_question_id': {
        'type': ['string', 'null'],
        'enum': [None, 'Q1', 'Q2', 'Q3', 'Q4', 'Q5'],
    }}


def selected_question_rows(primary, reserve, replaced_id):
    if replaced_id is None:
        return primary
    if reserve is None or not any(row['id'] == replaced_id for row in primary):
        raise ValueError('Invalid reserve question selection.')
    return [reserve if row['id'] == replaced_id else row for row in primary]


def unnumbered_requirements(rows):
    """Strip only a complete sequential 1..N list with explicit whitespace.

    Decimal quantities such as '1.5 litres' are content, never list markup.
    Mixed/malformed numbering is not guessed or repaired.
    """
    if not isinstance(rows, list) or not rows or any(not isinstance(r, str) for r in rows):
        return rows
    matches = [re.match(r'^\s*' + str(i + 1) + r'[.)]\s+(\S[\s\S]*)$', row)
               for i, row in enumerate(rows)]
    return [m[1] for m in matches] if all(matches) else rows
