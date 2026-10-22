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


def related_correction(fragment, correction, example, explanation):
    before, after = terms(fragment), terms(correction)
    if (fragment.strip().casefold() == correction.strip().casefold()
            or not before or before != after
            or not after <= terms(example)):
        raise ValueError('Correction changes meaning or invents an issue')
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

