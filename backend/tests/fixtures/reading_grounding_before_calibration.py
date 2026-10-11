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


INFLECTIONS = {
    'arrives':'arrive', 'arrived':'arrive', 'works':'work', 'worked':'work',
    'walks':'walk', 'walked':'walk', 'uses':'use', 'used':'use', 'opens':'open',
    'opened':'open', 'grows':'grow', 'grew':'grow', 'visiting':'visit',
    'carrying':'carry', 'students':'student', 'teachers':'teacher',
    'books':'book', 'bags':'bag', 'gardens':'garden',
}
NEGATION = {'not', 'never', 'no', 'without', 'dislike', 'dislikes', 'disliked', 'avoid', 'avoids', 'avoided', 'neither', 'nor'}
QUESTION_INTRO = {'who','where','when','did','according','based','read','listen'} | IGNORED


def _answer_terms(text):
    # Closed grammatical equivalences only; no generic stemming of names or
    # new semantic synonyms. Productive correction validation keeps terms().
    text = re.sub(r"\bwon['’]t\b", 'will not', text, flags=re.I)
    text = re.sub(r"\bcan['’]t\b|\bcannot\b", 'can not', text, flags=re.I)
    text = re.sub(r"\b(\w+)n['’]t\b", r'\1 not', text, flags=re.I)
    text = re.sub(r"(\w)['’]s\b", r'\1', text)
    return {INFLECTIONS.get(word, word) for word in terms(text) if word not in {'did','been','being'}}


def _proposition(answer, quote, question):
    facts = _answer_terms(answer) - NEGATION
    if not facts:
        raise diagnostics.invalid('Answer not supported by quoted evidence', 'ANSWER_NOT_SUPPORTED')
    # Require support in one atomic clause. Do not combine a number/entity or
    # negation from an unrelated neighboring proposition to manufacture support.
    clauses = re.split(r'(?<=[.!?;])\s+|\n+|\s+(?:but|and|whereas|while)\s+', quote, flags=re.I)
    relevant = [clause.strip() for clause in clauses if facts <= _answer_terms(clause)]
    entities = lambda value: {word.lower() for word in re.findall(r'\b[A-Z][A-Za-z]*\b',value) if word.lower() not in QUESTION_INTRO}
    named_question = entities(question)
    if any(named_question & entities(clause) for clause in relevant):
        # Exclude an explicitly different named subject; keep pronoun/unnamed
        # clauses because their reference may be ambiguous or contradictory.
        relevant = [clause for clause in relevant if not entities(clause) or named_question & entities(clause)]
    if not relevant:
        raise diagnostics.invalid('Answer not supported by quoted evidence', 'ANSWER_NOT_SUPPORTED')
    polarity = bool(_answer_terms(answer) & NEGATION)
    # Ambiguous opposing occurrences of the same fact are not accepted.
    if any(bool(_answer_terms(clause) & NEGATION) != polarity for clause in relevant):
        raise diagnostics.invalid('Answer contradicts evidence', 'NEGATION_MISMATCH')
    return relevant[0]


def supported_answer(question, answer, source, support, passage=""):
    _proposition(answer, source, question)
    proposition = _proposition(answer, support, question)
    anchors = _answer_terms(proposition) - NEGATION
    if re.match(r'^(?:he|she|they|it)\b', proposition, re.I):
        position = passage.find(proposition)
        if position >= 0:
            previous = passage[max(0, position - 250):position]
            # Resolve named subjects only; unrelated neighboring facts are not evidence.
            names = set(re.findall(r'\b[A-Z][a-z]+\b', previous)) & set(re.findall(r'\b[A-Z][a-z]+\b', question))
            anchors |= {name.lower() for name in names if name.lower() not in IGNORED}
    if not (_answer_terms(question) - NEGATION) & anchors:
        raise diagnostics.invalid('Evidence unrelated to question', 'QUESTION_NOT_RELEVANT')
    question_entities = re.findall(r'\b[A-Z][A-Za-z]*\b', question)
    if any(word.lower() not in QUESTION_INTRO and not _answer_terms(word) <= anchors for word in question_entities):
        raise diagnostics.invalid('Evidence unrelated to question', 'QUESTION_NOT_RELEVANT')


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
