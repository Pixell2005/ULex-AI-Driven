"""Ephemeral coverage-only transport. IDs prove provenance, never fulfillment."""
import copy
from dataclasses import dataclass, field
import re
import secrets

MAX_QUOTE = 250
TARGET = 200
MAX_SPANS = 128
ID = re.compile(r'we_[0-9a-f]{32}\Z')
FAILURE_CODES = frozenset(('COVERAGE_EVIDENCE_ID_MISSING', 'COVERAGE_EVIDENCE_ID_MALFORMED',
    'COVERAGE_EVIDENCE_ID_UNKNOWN', 'COVERAGE_EVIDENCE_PROVENANCE_INVALID',
    'COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE'))


class EvidenceFailure(ValueError):
    """Typed boundary metadata; the fixed public ValueError text is unchanged."""
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason

CONTRACT = (
    ' COVERAGE TRANSPORT: Assess the FULL student_answer against every requirement. '
    'coverage.evidence_id selects one offered representative, truthful excerpt, not complete proof '
    'of a distributed/global requirement. Count sentences, frequency adverbs and time-of-day coverage '
    'across the FULL answer, never just the selected excerpt. An ID proves exact provenance only; '
    'it does not establish relevance or fulfillment. Never mark FULFILLED because an ID exists, '
    'or change a status to fit an excerpt. Preserve material uncertainty. '
    'Each coverage row has exactly id, status, evidence_id. For fulfilled/partial select an offered ID '
    'whose text truthfully illustrates the whole-answer assessment. NOT_FULFILLED/UNCERTAIN may use null '
    'under the existing rules. Do not author evidence quotations, invent IDs, return offsets, join spans '
    'or reuse IDs from another request. All other sections retain their exact-quotation contracts. '
)


@dataclass(frozen=True)
class Span:
    id: str
    start: int
    end: int
    text: str = field(repr=False)


@dataclass(frozen=True)
class Catalog:
    answer: str = field(repr=False)
    spans: tuple[Span, ...] = field(repr=False)

    def offered(self):
        return [dict(id=s.id, start=s.start, end=s.end, text=s.text) for s in self.spans]


def build(answer):
    if not isinstance(answer, str) or not answer.strip() or len(answer) > 10000:
        raise EvidenceFailure('COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE', 'Invalid Writing evidence catalog input.')
    bounds = []
    start = end = None

    def flush():
        nonlocal start, end
        if start is not None:
            bounds.append((start, end))
        start = end = None

    for match in re.finditer(r'\S+', answer):
        # Do not shorten an oversized token to manufacture an acceptable quote.
        if match.end() - match.start() > MAX_QUOTE:
            flush()
            continue
        if start is not None and match.end() - start > TARGET:
            flush()
        if start is None:
            start = match.start()
        end = match.end()
        if end - start >= 100 and re.search(r'[.!?][\"\x27)\]]*$', match.group()):
            flush()
    flush()
    if not bounds or len(bounds) > MAX_SPANS:
        raise EvidenceFailure('COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE', 'Writing evidence catalog is unavailable.')
    spans = tuple(Span('we_' + secrets.token_hex(16), a, b, answer[a:b]) for a, b in bounds)
    if len({s.id for s in spans}) != len(spans):
        raise EvidenceFailure('COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE', 'Writing evidence catalog is unavailable.')
    return Catalog(answer, spans)


def provider_schema(stored_schema):
    schema = copy.deepcopy(stored_schema)
    schema['coverage'] = [dict(id='each task requirement ID exactly once',
        status='FULFILLED/PARTIALLY_FULFILLED/NOT_FULFILLED/UNCERTAIN',
        evidence_id='one offered coverage_evidence ID; null only as permitted for NOT_FULFILLED/UNCERTAIN')]
    return schema


def provider_contract(stored_contract):
    return stored_contract.replace('FULFILLED/PARTIALLY_FULFILLED need exact answer quotes.',
        'FULFILLED/PARTIALLY_FULFILLED need an offered representative evidence_id.').replace(
        'NOT_FULFILLED may have null evidence:', 'NOT_FULFILLED may have null evidence_id:')


def resolve(data, catalog, answer):
    """Return the durable quote schema without changing a single model judgment."""
    if not isinstance(catalog, Catalog) or answer != catalog.answer:
        raise EvidenceFailure('COVERAGE_EVIDENCE_PROVENANCE_INVALID', 'Invalid Writing coverage evidence binding.')
    if not isinstance(data, dict) or not isinstance(data.get('coverage'), list):
        raise EvidenceFailure('COVERAGE_EVIDENCE_ID_MALFORMED', 'Invalid Writing coverage evidence selection.')
    lookup = {s.id: s for s in catalog.spans}
    rows = []
    for row in data['coverage']:
        if not isinstance(row, dict):
            raise EvidenceFailure('COVERAGE_EVIDENCE_ID_MALFORMED', 'Invalid Writing coverage evidence selection.')
        if 'evidence_id' not in row:
            raise EvidenceFailure('COVERAGE_EVIDENCE_ID_MISSING', 'Invalid Writing coverage evidence selection.')
        if set(row) != {'id', 'status', 'evidence_id'}:
            raise EvidenceFailure('COVERAGE_EVIDENCE_ID_MALFORMED', 'Invalid Writing coverage evidence selection.')
        key = row['evidence_id']
        quote = None
        if key is not None:
            if not isinstance(key, str) or ID.fullmatch(key) is None:
                raise EvidenceFailure('COVERAGE_EVIDENCE_ID_MALFORMED', 'Invalid Writing coverage evidence selection.')
            if key not in lookup:
                raise EvidenceFailure('COVERAGE_EVIDENCE_ID_UNKNOWN', 'Invalid Writing coverage evidence selection.')
            span = lookup[key]
            if (not 0 <= span.start < span.end <= len(answer) or len(span.text) > MAX_QUOTE
                    or not span.text.strip() or span.text != answer[span.start:span.end]):
                raise EvidenceFailure('COVERAGE_EVIDENCE_PROVENANCE_INVALID', 'Invalid Writing coverage evidence provenance.')
            quote = span.text
        rows.append(dict(id=row['id'], status=row['status'], evidence=quote))
    result = copy.deepcopy(data)
    result['coverage'] = rows
    return result
