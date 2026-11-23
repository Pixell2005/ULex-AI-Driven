"""Whole spoken-script format, distinct from selecting an excerpt out of a PDF.

Validation visits every supplied piece. Generation can recover an exact complete
prefix before checking it again. Semantic coherence, source facts and answer
support still require the native PDF Verifier.
"""
import re
import unicodedata
from app.services.listening_source import MAX_SCRIPT_CHARS, MIN_WORDS, ENGLISH, FOREIGN, META, _words, _language_ok

REASONS = frozenset(('SCRIPT_TYPE', 'SCRIPT_LENGTH', 'SCRIPT_CONTROL_CHARACTER',
    'SCRIPT_WORD_COUNT', 'SCRIPT_NON_ENGLISH', 'SCRIPT_ENGLISH_SIGNAL_LOW',
    'SCRIPT_METADATA_OR_LIST', 'SCRIPT_DIALOGUE_FORMAT', 'SCRIPT_INCOMPLETE_SENTENCE',
    'SCRIPT_SENTENCE_COUNT', 'SCRIPT_PARAGRAPH_LIMIT', 'SCRIPT_REPETITIVE'))
PARSER_REASONS = frozenset(('PENDING_AT_PARAGRAPH', 'PUNCTUATION_ONLY_UNIT', 'TRAILING_UNTERMINATED_TEXT'))
_END = re.compile(r'(?:\.(?:[ \t]+\.){2,}|[.!?]+|\u2026+)')
LENGTH_BUCKETS = frozenset(('NOT_TEXT','BELOW_1000','FROM_1000_TO_1999','FROM_2000_TO_2799',
                          'NEAR_LIMIT_2800_2999','AT_LIMIT_3000','OVER_LIMIT'))
ENDING_CATEGORIES = frozenset(('NOT_TEXT','EMPTY','ASCII_TERMINATOR','TERMINATOR_WITH_CLOSERS',
                              'OTHER_PUNCTUATION','WORD_OR_NUMBER','OTHER'))
# These are boundary hints, never required content or semantic acceptance gates.
_TITLES = frozenset(('dr', 'mr', 'mrs', 'ms', 'prof', 'rev', 'sr', 'jr'))
_NUMBER_ABBREVIATIONS = frozenset(('no', 'nos', 'fig', 'figs', 'eq', 'eqs', 'sec', 'ch', 'vol', 'pp', 'p'))
_MARKUP = re.compile(r'^\s*(?:#{1,6}\s|```|[-*\u2022]\s|\d+[.)]\s|[A-Da-d][.)]\s|\[[^\]]+\]\s*$)')


class ScriptInvalid(ValueError):
    def __init__(self, reason, *, parser_reason=None, tail_start=None):
        self.tail_start = tail_start
        self.script_reason = reason if reason in REASONS else 'SCRIPT_INCOMPLETE_SENTENCE'
        self.script_parser_reason = parser_reason if parser_reason in PARSER_REASONS else None
        # Preserve the existing parent diagnostic classification.
        super().__init__('Listening material has no suitable English excerpt.')


def _closing_punctuation(char):
    # General closing punctuation families, not a dictionary of example quotes.
    # A closer never supplies a missing sentence terminator.
    return char in '\"\'' or unicodedata.category(char) in ('Pe','Pf')


def script_shape(script):
    """Bounded diagnostic enums only; no grammar verdict, text or exact offsets."""
    if type(script) is not str: return 'NOT_TEXT','NOT_TEXT'
    size=len(script)
    bucket=('BELOW_1000' if size<1000 else 'FROM_1000_TO_1999' if size<2000 else
            'FROM_2000_TO_2799' if size<2800 else 'NEAR_LIMIT_2800_2999' if size<3000 else
            'AT_LIMIT_3000' if size==3000 else 'OVER_LIMIT')
    tail=script.rstrip(); closers=False
    while tail and _closing_punctuation(tail[-1]):
        tail=tail[:-1];closers=True
    if not tail: category='EMPTY'
    elif tail[-1] in '.!?': category='TERMINATOR_WITH_CLOSERS' if closers else 'ASCII_TERMINATOR'
    elif unicodedata.category(tail[-1]).startswith('P'): category='OTHER_PUNCTUATION'
    elif tail[-1].isalnum(): category='WORD_OR_NUMBER'
    else: category='OTHER'
    return bucket,category


def _abbreviation(text, start, end, following, unit_start):
    """Keep common dotted tokens attached; unknown tokens are not rejected."""
    if text[start:end] != '.' or not following: return False
    token = re.search(r'([A-Za-z]+(?:\.[A-Za-z]+)*)\.$', text[:end])
    if not token: return False
    word = token[1].lower()
    if word in _TITLES and following[0].isalpha(): return True
    if word in _NUMBER_ABBREVIATIONS and following[0].isdigit(): return True
    if word in ('e.g', 'i.e', 'cf', 'vs'): return True
    if '.' in word and (following[0].islower() or following[0].isdigit()): return True
    if len(token[1]) == 1 and token[1].isupper() and following[0].isupper():
        earlier = text[unit_start:token.start()].rstrip()
        previous = re.search(r'([A-Za-z]+)\.$', earlier)
        return bool(re.match(r'[A-Z]\.', following) or previous and
                    (previous[1].lower() in _TITLES or len(previous[1]) == 1))
    return False


def _units(text, *, legacy_language=True):
    """Exact spoken spans: newlines wrap; blank lines require a completed unit.

    Unlike the PDF selector this never ends a piece at a physical line or stops
    after a source-unit cap. The complete script is already bounded to 3000 chars.
    Numeric/time replies are spoken content; punctuation alone is not.
    """
    units = []; paragraph_start = 0
    for boundary in re.finditer(r'\n[ \t\r]*\n|\Z', text):
        left, right = paragraph_start, boundary.start()
        paragraph_start = boundary.end()
        while left < right and text[left].isspace(): left += 1
        while right > left and text[right - 1].isspace(): right -= 1
        if left == right: continue
        cursor = left
        for match in _END.finditer(text, left, right):
            end = match.end()
            while end < right and _closing_punctuation(text[end]): end += 1
            terminal = text[match.start():end]
            if end < right and not text[end].isspace(): continue  # decimals/inside a token
            following = text[end:right].lstrip()
            if _abbreviation(text, match.start(), end, following, cursor): continue
            fragment = text[cursor:end]
            if following and fragment.count('(') > fragment.count(')'): continue
            if following and following[0].islower() and (
                    any(c in '\"\'' or unicodedata.category(c)=='Pf' for c in terminal) or match[0].count('.') >= 3 or '\u2026' in match[0]):
                continue  # quoted attribution or an ellipsis inside an utterance
            has_content = (_words(fragment) or re.search(r'[0-9]', fragment)) if legacy_language else any(
                c.isalnum() for c in fragment)
            if not has_content:
                raise ScriptInvalid('SCRIPT_INCOMPLETE_SENTENCE', parser_reason='PUNCTUATION_ONLY_UNIT')
            units.append((cursor, end)); cursor = end
            while cursor < right and text[cursor].isspace(): cursor += 1
        if cursor < right:
            detail = 'PENDING_AT_PARAGRAPH' if boundary.start() < len(text) else 'TRAILING_UNTERMINATED_TEXT'
            raise ScriptInvalid('SCRIPT_INCOMPLETE_SENTENCE', parser_reason=detail,
                                tail_start=cursor if detail == 'TRAILING_UNTERMINATED_TEXT' else None)
    return units


def without_incomplete_tail(script, turns):
    """Keep the exact prefix ending at a complete sentence in the last spoken piece."""
    last_piece = turns[-1].text if turns else script
    try:
        _units(last_piece, legacy_language=False)
    except ScriptInvalid as error:
        if error.tail_start:
            start = len(script.rstrip()) - len(last_piece) if turns else 0
            return script[:start + error.tail_start].rstrip()
    return None


def inspect_script(script, *, legacy_language=True):
    if type(script) is not str: raise ScriptInvalid('SCRIPT_TYPE')
    if not 60 <= len(script) <= MAX_SCRIPT_CHARS: raise ScriptInvalid('SCRIPT_LENGTH')
    if any((ord(c) < 32 and c not in '\n\t\r') or
           (not legacy_language and unicodedata.category(c) in ('Cc', 'Cf', 'Cs') and c not in '\n\t\r')
           for c in script):
        raise ScriptInvalid('SCRIPT_CONTROL_CHARACTER')
    from app.services.listening_audio import parse_turns
    try: turns = parse_turns(script)
    except ValueError: raise ScriptInvalid('SCRIPT_DIALOGUE_FORMAT') from None
    # Labels are not spoken and must not inflate the language evidence.
    language = '\n'.join(t.text for t in turns) if turns else script
    words = (_words(language) if legacy_language else
             re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", language))
    if len(words) < MIN_WORDS: raise ScriptInvalid('SCRIPT_WORD_COUNT')
    if legacy_language and not _language_ok(language, whole=True):
        letters = [c for c in language if c.isalpha()]
        foreign = sum(w in FOREIGN and w not in ENGLISH for w in words)
        if not letters or sum(c.isascii() for c in letters) / len(letters) < .90 or foreign / len(words) >= .08:
            raise ScriptInvalid('SCRIPT_NON_ENGLISH')
        raise ScriptInvalid('SCRIPT_ENGLISH_SIGNAL_LOW')
    if not legacy_language and not any(unicodedata.name(c, '').startswith('LATIN ') for c in language if c.isalpha()):
        raise ScriptInvalid('SCRIPT_NON_ENGLISH')
    pieces = [t.text for t in turns] if turns else [script]
    for text in pieces:
        for line in text.splitlines():
            if META.search(line.strip()) or _MARKUP.search(line):
                raise ScriptInvalid('SCRIPT_METADATA_OR_LIST')
    if not turns:
        paragraphs = [p for p in re.split(r'\n\s*\n', script) if p.strip()]
        if len(paragraphs) > 6: raise ScriptInvalid('SCRIPT_PARAGRAPH_LIMIT')
    units = [_units(piece, legacy_language=legacy_language) for piece in pieces]
    if sum(map(len, units)) < 2: raise ScriptInvalid('SCRIPT_SENTENCE_COUNT')
    if not legacy_language:
        distinct = {''.join(c for c in piece[start:end].casefold() if c.isalnum())
                    for piece, spans in zip(pieces, units) for start, end in spans}
        if len(distinct) < 2: raise ScriptInvalid('SCRIPT_REPETITIVE')
    return ((), True) if turns else (tuple(units[0]), False)


def validate_script(script):
    inspect_script(script)


def validate_generated_script(script, *, legacy_language=True):
    """New output must resolve pauses; V1 reads retain their old rules.

    An ellipsis is a pause, not evidence that a paragraph/turn is complete.
    ASCII and Unicode forms have identical rules without rewriting either.
    Grammar and meaning still require the mandatory PDF Semantic Verifier.
    """
    inspect_script(script, legacy_language=legacy_language)
    from app.services.listening_audio import parse_turns
    turns = parse_turns(script)
    pieces = [t.text for t in turns] if turns else re.split(r'\n\s*\n', script)
    for piece in pieces:
        tail = piece.rstrip()
        while tail and _closing_punctuation(tail[-1]): tail = tail[:-1].rstrip()
        if re.search(r'(?:\.{3,}|\.(?:[ \t]+\.){2,}|\u2026+)$', tail):
            raise ScriptInvalid('SCRIPT_INCOMPLETE_SENTENCE', parser_reason='TRAILING_UNTERMINATED_TEXT')


def narration_units(script, *, legacy_language=True):
    units, dialogue = inspect_script(script, legacy_language=legacy_language)
    if dialogue: raise ScriptInvalid('SCRIPT_DIALOGUE_FORMAT')
    return units
