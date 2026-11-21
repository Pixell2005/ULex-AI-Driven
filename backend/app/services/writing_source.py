"""Writing-only exact spans. Artifact filtering is not semantic verification."""
import re
import hashlib
import secrets
import uuid
from dataclasses import dataclass


_METADATA = re.compile(
    r'^(?:title|document title|author|authors|publisher|published(?: by| on)?|'
    r'publication(?: date| information)?|edition|isbn(?:-1[03])?|doi|'
    r'file(?: name| size| type| information)?|filename|created(?: by| on)?|'
    r'modified(?: by| on)?|copyright)\s*:', re.I)
_PAGE = re.compile(r'^(?:page\s*)?\d+(?:\s*(?:of|/)\s*\d+)?[.\s]*$', re.I)
_HEADINGS = {'contents', 'table of contents', 'title page', 'publication information',
             'file information', 'grammar', 'dialogue', 'conversation', 'exercises'}

MAX_SOURCE = 12000
MAX_EXCERPTS = 24
MAX_EXCERPT = 1500
_ID = re.compile(r'w_[0-9a-f]{32}\Z')
_LABEL = re.compile(r"^[^\W\d_][\w .'-]{0,39}:\s*\S", re.UNICODE)
_PUBLICATION = re.compile(r'^\(?\s*(?:19|20)\d{2}\s*\)?\s*\d+\s*:\s*\d+')
_FOLIO = re.compile(r'^(?:\d+\s+)?page\s+\d+\s+of\s+\d+(?:\s+\d+)?$', re.I)
_DATE = re.compile(r'^(?:accepted|received|revised|published(?: online)?)\s*:\s*.*\b(?:19|20)\d{2}\b', re.I)
_END = re.compile(r'[.!?][\"\u201d\u2019\')\]]*$')
_ABBREVIATIONS = {'mr.', 'mrs.', 'ms.', 'dr.', 'prof.', 'e.g.', 'i.e.', 'al.', 'fig.', 'sect.', 'vs.'}


def _teaching_line(line):
    text = line.strip().strip('\ufeff').strip()
    if not text or _METADATA.match(text) or _PAGE.fullmatch(text):
        return False
    if text.lower().rstrip(':') in _HEADINGS:
        return False
    if _PUBLICATION.match(text) or _FOLIO.fullmatch(text) or _DATE.match(text) or re.match(r'^vol[.:]', text, re.I):
        return False
    if re.match(r'^(?:https?://|www\.|©|all rights reserved\b|\[\.\.\. text truncated)', text, re.I):
        return False
    return bool(re.search(r'[^\W\d_]', text, re.UNICODE))


def require_writing_content(source: str) -> None:
    """Reject blank/explicit-metadata-only input before provider construction.

    Inspect only the same bounded source prefix sent to Writing generation.
    Do not alter the source, rewrite it or manufacture substitute evidence.
    """
    for line in source[:MAX_SOURCE].splitlines():
        if _teaching_line(line):
            return
    raise ValueError('Writing material contains no readable teaching content beyond metadata.')


class SourceCatalogError(ValueError):
    """Fixed safe reason only; never include evidence, identifiers or input."""
    def __init__(self, code):
        self.code = code
        super().__init__('Writing source catalog could not be validated.')


@dataclass(frozen=True, repr=False)
class SourceExcerpt:
    source_id: str
    quote: str
    start: int
    end: int


@dataclass(frozen=True, repr=False)
class SourceCatalog:
    binding: tuple
    digest: str
    invocation: object
    excerpts: tuple[SourceExcerpt, ...]

    def offered(self):
        return [{'source_id': row.source_id, 'text': row.quote} for row in self.excerpts]


def _binding(identity, level):
    from app.services.writing_policy import POLICY
    try:
        values = tuple(identity[key] for key in ('owner_id', 'material_id', 'action_id'))
        if level not in POLICY['recommended'] or any(type(v) is not str or str(uuid.UUID(v)) != v for v in values):
            raise ValueError
        return (*values, level)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise SourceCatalogError('SOURCE_PROVENANCE_INVALID') from None


def _artifact_indices(lines):
    """Recognize publication blocks by layout/date signals, not topic words.

    Repeated learner sentences/dialogue are not artifacts merely for repeating.
    Unrecognised ambiguous content is left for the semantic verifier.
    """
    excluded = set()
    for index, (_, _, raw) in enumerate(lines):
        if not _DATE.match(raw.strip()):
            continue
        excluded.add(index)
        for previous in range(index - 1, max(-1, index - 12), -1):
            value = lines[previous][2].strip()
            if not value or _END.search(value) or (_LABEL.match(value) and _teaching_line(value)):
                break
            excluded.add(previous)
    return excluded


def _split_span(source, start, end, *, complete_tail=False):
    """Pack complete adjacent sentences/turns; never rewrite or splice text.

    PDF-wrapped paragraphs may be large. A single unsplittable oversized sentence
    is rejected; its neighbouring complete sentences are still available.
    """
    text = source[start:end]
    boundaries = []
    for match in re.finditer(r'[.!?][\"\u201d\u2019\')\]]*(?=\s|$)', text):
        prefix = text[:match.end()]
        word = prefix.split()[-1].lower().rstrip("\"”’')]")
        if word in _ABBREVIATIONS or re.search(r'\b[A-Z]\.$', prefix):
            continue
        boundaries.append(start + match.end())
    if not complete_tail and (not boundaries or boundaries[-1] != end):
        boundaries.append(end)
    if not boundaries:
        return
    a = start
    group_start = group_end = None
    for b in boundaries:
        while a < b and source[a].isspace():
            a += 1
        if b - a > MAX_EXCERPT:
            if group_start is not None:
                yield group_start, group_end
            group_start = group_end = None
        elif a < b:
            if group_start is not None and b - group_start > MAX_EXCERPT:
                yield group_start, group_end
                group_start = None
            if group_start is None:
                group_start = a
            group_end = b
        a = b
    if group_start is not None:
        yield group_start, group_end


def _excerpt_spans(source):
    """Contiguous exact offsets, including useful sentences in long PDF units."""
    lines = []
    offset = 0
    for raw in source.splitlines(keepends=True):
        lines.append((offset, offset + len(raw), raw))
        offset += len(raw)
    excluded = _artifact_indices(lines)
    following_lines = [''] * len(lines)
    following = ''
    for index in range(len(lines) - 1, -1, -1):
        following_lines[index] = following
        if lines[index][2].strip():
            following = lines[index][2]
    start = end = None
    dialogue = False
    for index, (a, b, raw) in enumerate(lines):
        if not raw.strip():
            following = following_lines[index]
            if start is not None and dialogue and _teaching_line(following) and _LABEL.match(following.strip()):
                continue
        elif index not in excluded and _teaching_line(raw):
            if start is None:
                start = a + len(raw) - len(raw.lstrip())
                dialogue = bool(_LABEL.match(raw.strip()))
            end = b - (len(raw) - len(raw.rstrip()))
            continue
        if start is not None:
            truncated = '[... text truncated ...]' in raw or '[... text truncated ...]' in following_lines[index]
            yield from _split_span(source, start, end, complete_tail=truncated)
        start = end = None
        dialogue = False
    if start is not None:
        yield from _split_span(source, start, end, complete_tail=len(source) >= MAX_SOURCE)


def select_writing_source(text, owner, material, action):
    """Stable action selection among non-artifact Writing catalogs only.

    Semantic teaching quality is decided later, before any persistence.
    The shared selector and other skills are unchanged.
    """
    from app.services.source_windows import source_windows
    from app.core import generation_diagnostics as diagnostics
    ranges = []
    windows = source_windows(text, _ranges=ranges)
    eligible = [i for i, window in enumerate(windows) if any(_excerpt_spans(window[:MAX_SOURCE]))]
    if not eligible:
        from app.core.writing_generation_diagnostics import source_failure
        source_failure('SOURCE_CATALOG_EMPTY')
        raise SourceCatalogError('SOURCE_CATALOG_EMPTY')
    scope = int.from_bytes(hashlib.sha256(f'{owner}:{material}:writing'.encode()).digest()[:8], 'big')
    index = eligible[(scope + uuid.UUID(action).int) % len(eligible)]
    start, end = ranges[index]
    diagnostics.note(window_start=start, window_end=end, window_length=len(windows[index]))
    return windows[index]


def build_catalog(source, level, identity, *, invocation):
    binding = _binding(identity, level)
    bounded = source[:MAX_SOURCE]
    entries = []
    identifiers = set()
    total = 0
    for start, end in _excerpt_spans(bounded):
        length = end - start
        if not 0 < length <= MAX_EXCERPT:
            continue
        # A full window may end inside a source unit. Do not offer that tail.
        if end == len(bounded) == MAX_SOURCE and bounded[-1] not in '.!?\"\'”’)]':
            continue
        if total + length > MAX_SOURCE or len(entries) >= MAX_EXCERPTS:
            break
        for _ in range(4):
            identifier = 'w_' + secrets.token_hex(16)
            if identifier not in identifiers:
                break
        else:
            raise SourceCatalogError('SOURCE_PROVENANCE_INVALID')
        identifiers.add(identifier)
        entries.append(SourceExcerpt(identifier, bounded[start:end], start, end))
        total += length
    if not entries:
        raise SourceCatalogError('SOURCE_CATALOG_EMPTY')
    return SourceCatalog(binding, hashlib.sha256(bounded.encode()).hexdigest(), invocation, tuple(entries))


def resolve(catalog, source_id, source, level, identity, *, invocation):
    if type(source_id) is not str or not _ID.fullmatch(source_id):
        raise SourceCatalogError('SOURCE_ID_INVALID')
    bounded = source[:MAX_SOURCE]
    if (type(catalog) is not SourceCatalog or catalog.invocation is not invocation
            or catalog.binding != _binding(identity, level)
            or catalog.digest != hashlib.sha256(bounded.encode()).hexdigest()
            or not 1 <= len(catalog.excerpts) <= MAX_EXCERPTS):
        raise SourceCatalogError('SOURCE_PROVENANCE_INVALID')
    rows = [row for row in catalog.excerpts if row.source_id == source_id]
    if not rows:
        raise SourceCatalogError('SOURCE_ID_UNKNOWN')
    if len(rows) != 1:
        raise SourceCatalogError('SOURCE_PROVENANCE_INVALID')
    row = rows[0]
    if (type(row.start) is not int or type(row.end) is not int
            or not 0 <= row.start < row.end <= len(bounded)
            or not 0 < len(row.quote) <= MAX_EXCERPT or bounded[row.start:row.end] != row.quote):
        raise SourceCatalogError('SOURCE_PROVENANCE_INVALID')
    try:
        require_writing_content(row.quote)
    except ValueError:
        raise SourceCatalogError('SOURCE_PROVENANCE_INVALID') from None
    return {'sha256': catalog.digest, 'quote': row.quote, 'start': row.start, 'end': row.end}
