"""Conservative lexical checks, not a proof of linguistic correctness.

Reject unsupported content/negation/numbers. Novel paraphrases outside this
small equivalence set may be rejected and repaired within the existing budget.
"""
import re
from difflib import SequenceMatcher
from app.core import generation_diagnostics as diagnostics

IGNORED = set('a an the it they them he she i we you this that is are was were be to of in on at and or for from with what which why how does do can about passage script sentence main subject mean inferred choosing best describes describes'.split())
ALIASES = {'quiet':'calm', 'peaceful':'calm', 'enjoy':'like', 'enjoys':'like', 'likes':'like', 'visits':'visit', 'flowers':'flower', 'mornings':'morning', 'carries':'carry', 'carried':'carry', 'benefit':'help', 'helps':'help', 'choosing':'choice', 'went':'go', 'goes':'go', 'studies':'study', 'studied':'study'}


def terms(text):
    return {ALIASES.get(word, word) for word in re.findall(r'\w+', text.casefold()) if word not in IGNORED}


from app.services.answer_grounding import supported_answer


# Correction-only equivalences: never apply these to shared terms()/grounding.
# Explicit forms avoid suffix stemming (and accidental entity/noun conflation).
_CORRECTION_VERB_FORMS = {
    form: base
    for base, forms in (
        ('play', ('play', 'plays', 'played', 'playing')),
        ('study', ('study', 'studies', 'studied', 'studying')),
        ('watch', ('watch', 'watches', 'watched', 'watching')),
        ('wake', ('wake', 'wakes', 'waking')),
    )
    for form in forms
}


def _minimal_verb_edit(fragment, correction):
    """Allow one known inflection edit, preserving every other word token.

    Lowercase edits only: do not normalize capitalized names or arbitrary
    inflections. This establishes lexical continuity, not grammatical truth.
    """
    original = re.findall(r'\w+', fragment)
    corrected = re.findall(r'\w+', correction)
    if len(original) != len(corrected):
        return False
    edits = [(a, b) for a, b in zip(original, corrected) if a.casefold() != b.casefold()]
    if len(edits) != 1:
        return False
    before, after = edits[0]
    return (before.islower() and after.islower()
            and before in _CORRECTION_VERB_FORMS
            and after in _CORRECTION_VERB_FORMS
            and _CORRECTION_VERB_FORMS[before] == _CORRECTION_VERB_FORMS[after])


CORRECTION_RELATION_CATEGORIES = frozenset({
    'WRITING_CORRECTION_UNCHANGED',
    'WRITING_EVIDENCE_TERMS_EMPTY',
    'WRITING_CORRECTION_CONTENT_MISMATCH',
    'WRITING_EXAMPLE_MISSING_CORRECTED_CONTENT',
})


def _minimal_auxiliary_edit(fragment, correction):
    """One directional base-form repair after an unchanged auxiliary.

    Explicit forms only; not stemming, synonym matching or tense substitution.
    Every other word token, including subject, negation and time, stays fixed.
    """
    original = re.findall(r'\w+', fragment)
    corrected = re.findall(r'\w+', correction)
    if len(original) != len(corrected):
        return False
    edits = [(i, a, b) for i, (a, b) in enumerate(zip(original, corrected))
             if a.casefold() != b.casefold()]
    if len(edits) != 1:
        return False
    index, before, after = edits[0]
    forms = {'works': 'work', 'worked': 'work', 'working': 'work',
             'cooks': 'cook', 'cooked': 'cook', 'cooking': 'cook',
             'speaks': 'speak', 'speaking': 'speak'}
    if not before.islower() or not after.islower() or forms.get(before) != after:
        return False
    spans = list(re.finditer(r'\w+', fragment))
    start, end = spans[index].span()
    if fragment[:start] + after + fragment[end:] != correction:
        return False
    previous = index - 1
    if previous >= 0 and original[previous].lower() == 'not':
        previous -= 1
    return (previous >= 0 and original[previous].lower() in {
        'do', 'does', 'did', 'can', 'could', 'will', 'would', 'should', 'must', 'may', 'might'}
        and re.fullmatch(r'\s+(?:not\s+)?', fragment[spans[previous].end():start]) is not None)


class CorrectionRelationInvalid(ValueError):
    """Fixed diagnostic label only; preserve the existing public/retry message."""
    def __init__(self, category):
        if type(category) is not str or category not in CORRECTION_RELATION_CATEGORIES:
            raise ValueError('Invalid correction relation diagnostic category.')
        super().__init__('Correction changes meaning or invents an issue')
        self.category = category


def related_correction(fragment, correction, example, explanation, *, writing_auxiliary=False):
    before, after = terms(fragment), terms(correction)
    if fragment.strip().casefold() == correction.strip().casefold():
        raise CorrectionRelationInvalid('WRITING_CORRECTION_UNCHANGED')
    if not before:
        raise CorrectionRelationInvalid('WRITING_EVIDENCE_TERMS_EMPTY')
    if before != after and not (_minimal_verb_edit(fragment, correction)
                                or writing_auxiliary and _minimal_auxiliary_edit(fragment, correction)):
        raise CorrectionRelationInvalid('WRITING_CORRECTION_CONTENT_MISMATCH')
    if not after <= terms(example):
        raise CorrectionRelationInvalid('WRITING_EXAMPLE_MISSING_CORRECTED_CONTENT')
    for pattern in (r'\b\d+\b', r'\b(?:not|never|no)\b'):
        if re.findall(pattern, fragment.lower()) != re.findall(pattern, correction.lower()):
            raise ValueError('Correction changes factual meaning')
    # Explanation must refer to an actual edit, rather than decorative praise.
    a, b = re.findall(r'\w+', fragment.lower()), re.findall(r'\w+', correction.lower())
    changes = set()
    for tag, i, j, k, l in SequenceMatcher(None, a, b).get_opcodes():
        if tag != 'equal':
            changes.update(a[i:j] + b[k:l])
    if not changes & set(re.findall(r'\w+', explanation.lower())):
        raise ValueError('Explanation does not describe the edit')

