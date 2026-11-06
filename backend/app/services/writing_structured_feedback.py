"""Writing-only correction transport and bound sidecar; never a semantic oracle.

v5 remains exact-key and readable by old clients. The sidecar carries every
returned finding, including findings absent from its eight-example legacy view.
Self-check assertions are model judgments, NOT independent verification.
"""
import copy
import hashlib
import json
from dataclasses import dataclass
from app.services import writing_ai_first as ai
from app.services import writing_evaluation_contract as wire
from app.services import writing_coverage_evidence as evidence
from app.services.openai_service import EvaluationResult

KEY = '_ulex_writing_corrections_v1'
VERSION = 1
MAX_ITEMS = 20
LIMITS = {'original': 120, 'suggestion': 160, 'explanation': 240}
CATEGORIES = {'GRAMMAR': 'grammar', 'PUNCTUATION': 'grammar', 'SPELLING': 'vocabulary',
              'VOCABULARY': 'vocabulary', 'MIXED_LANGUAGE': 'vocabulary'}
CHECKS = ('praise_supported', 'mixed_language_reviewed', 'facts_preserved',
          'no_invented_errors', 'suggestions_supported', 'rubric_consistent')
STATUS = 'MODEL_SELF_CHECK_ONLY'


@dataclass
class WritingResult(EvaluationResult):
    writing_corrections: dict | None = None


def digest(value):
    raw = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def check(ok):
    ai.require(ok, 'AI_CORRECTION_INVALID')


def shape(value, keys):
    check(type(value) is dict and set(value) == set(keys))


def legacy_examples(items):
    examples, bounds = [], set()
    for r in items:
        if r['criterion'] != 'grammar' or r['kind'] != 'ERROR':continue
        if len(examples) == 8:break
        if (r['start'], r['end']) in bounds:continue
        bounds.add((r['start'], r['end']))
        examples.append(dict(evidence=dict(start=r['start'], end=r['end'], text=r['original']),
                             corrected_text=r['suggestion'], explanation=r['explanation']))
    return examples


def provider_schema(task, catalog):
    result = ai.schema(task, catalog)
    result['$defs'].pop('correction')  # v3 has one global finding schema, no obsolete corrected_text wire.
    result['properties']['transport_version']['enum'] = [3]
    for criterion in result['properties']['criteria']['properties'].values():
        for branch in criterion['anyOf']:
            for key in ('corrections', 'correction_unavailable_reason'):
                branch['properties'].pop(key)
                branch['required'].remove(key)
    nullable_id = {'anyOf': [{'$ref': '#/$defs/evidence_id'}, {'type': 'null'}]}
    item = wire.object_schema({
        'category': wire.enum(CATEGORIES), 'kind': wire.enum(('ERROR', 'IMPROVEMENT')),
        'evidence_id': {'$ref': '#/$defs/evidence_id'},
        'occurrence': {'type': 'integer', 'minimum': 0, 'maximum': 249},
        **{name: {'type': 'string', 'minLength': 1, 'maxLength': limit} for name, limit in LIMITS.items()},
        'priority': wire.enum(('HIGH', 'MEDIUM', 'LOW')),
    })
    result['properties']['correction_report'] = wire.object_schema({
        'status': wire.enum(('REVIEWED', 'PARTIAL')),
        'limitation': {'anyOf': [wire.enum(('OUTPUT_LIMIT', 'INSUFFICIENT_CONTEXT')), {'type': 'null'}]},
        'checks': wire.object_schema({name: {'type': 'boolean'} for name in CHECKS}),
        'strength_evidence': wire.object_schema({name: nullable_id for name in ai.legacy.CRITERIA}),
        'items': {'type': 'array', 'minItems': 0, 'maxItems': MAX_ITEMS, 'items': item},
    })
    result['required'].append('correction_report')
    return result


def contract(level):
    # Replace only the old local-correction instructions; keep academic/scoring policy.
    old = ai.contract(level)
    old = old.replace('Grammar corrections are natural-language suggestions, up to 8 useful supported examples, not a quota or an exhaustive list of errors.',
                      'Local findings are returned in correction_report.items, not criterion corrections.')
    old = old.replace('This self-check must use the same response; do not add fields or request another model call.',
                      'Return transport_version=3 and the supplied schema. This self-check uses the same response, never another call.')
    old = old.replace('focus=null, corrections=[], and correction_unavailable_reason=null', 'focus=null')
    old = old.replace('null focus and correction_unavailable_reason, and empty corrections', 'null focus')
    start = old.index('For each, corrected_text must')
    end = old.index('Name the actual grammar rule', start)
    old = old[:start] + old[end:]
    start = old.index('If a genuine grammar weakness has no safe local correction')
    end = old.index('Only use MATERIAL_UNCERTAINTY', start)
    old = old[:start] + old[end:]
    return old + (
        ' STRUCTURED FINDINGS: Review the FULL English response for Grammar, Vocabulary, Spelling, Mixed Language and Punctuation. '
        'Consider foreign-language clauses contextually, including EACH occurrence; names, quotations, loanwords and task terms are not automatically errors. '
        'No language blacklist and no forced errors for correct English. Distinguish ERROR from optional IMPROVEMENT; never penalize an acceptable simple expression just for sophistication. '
        'Do not treat a missing task requirement as a local language error; use the existing coverage/content assessment. '
        'Return up to 20 distinct supported findings across ALL categories; no minimum quota. Include repeated occurrences and multiple issues on one phrase separately. '
        'Select evidence_id for an offered context, copy a VERBATIM original substring (<=120 Unicode code points), and give its zero-based occurrence within THAT context. '
        'Never return offsets or rewrite original. suggestion <=160 code points is the complete corrected version of ONLY that original phrase; explanation <=240 names the actual issue and why the change helps. '
        'Keep facts, names, quantities, negation, modality and intended meaning unchanged. Do not guess missing facts. '
        'Overlapping findings must remain mutually compatible; do not combine conflicting rewrites or automatically apply suggestions. Prioritize HIGH/MEDIUM/LOW without changing rubric scores. '
        'Set status PARTIAL and limitation OUTPUT_LIMIT if further known findings cannot fit the 20-item/token budget; use INSUFFICIENT_CONTEXT for unresolved local review. '
        'REVIEWED means the full response was reviewed with no known omitted findings, NOT a guarantee of error-free writing. Never silently omit known errors or request more calls. '
        'strength_evidence must select an actual supporting excerpt for every non-null strength, null otherwise. Specific supported achievements are allowed at low scores; '
        'do not praise a criterion as flawless when it has an observed issue. Check all praise against actual words, criterion finding and band. '
        'Self-check praise_supported, mixed_language_reviewed, facts_preserved, no_invented_errors, suggestions_supported and rubric_consistent. '
        'Remove unsupported claims before returning. If any check cannot be satisfied return false, never claim certainty just to fit the schema. '
        'These checks are your judgments, not independent semantic verification. Keep the existing model, scoring and output budget.')


def resolve(data, catalog, answer, task):
    shape(data, ('transport_version', 'relevance', 'coverage', 'criteria', 'correction_report'))
    check(type(data['transport_version']) is int and data['transport_version'] == 3)
    report = data['correction_report']
    shape(report, ('status', 'limitation', 'checks', 'strength_evidence', 'items'))
    check(report['status'] in ('REVIEWED', 'PARTIAL'))
    check(report['limitation'] is None if report['status'] == 'REVIEWED' else
          report['limitation'] in ('OUTPUT_LIMIT', 'INSUFFICIENT_CONTEXT'))
    shape(report['checks'], CHECKS)
    check(all(type(report['checks'][key]) is bool and report['checks'][key] for key in CHECKS))
    shape(report['strength_evidence'], ai.legacy.CRITERIA)
    check(type(report['items']) is list and len(report['items']) <= MAX_ITEMS)
    if not isinstance(catalog, evidence.Catalog):raise ai.evidence_error('catalog', 'CATALOG_TYPE')
    if catalog.answer != answer:raise ai.evidence_error('catalog', 'CATALOG_ANSWER_BINDING')
    if len({s.id for s in catalog.spans}) != len(catalog.spans):
        raise ai.evidence_error('catalog', 'CATALOG_ID_UNIQUENESS')
    lookup = {s.id: s for s in catalog.spans}

    def selected(key):
        check(type(key) is str and key in lookup)
        span = lookup[key]
        if not (type(span.start) is int and type(span.end) is int and 0 <= span.start < span.end <= len(answer)
                and ai.text(span.text, 250) and span.end-span.start <= 250 and answer[span.start:span.end] == span.text):
            raise evidence.EvidenceFailure('COVERAGE_EVIDENCE_PROVENANCE_INVALID', 'Invalid Writing evidence binding.')
        return span

    items, seen = [], set()
    for row in report['items']:
        shape(row, ('category', 'kind', 'evidence_id', 'occurrence', *LIMITS, 'priority'))
        check(type(row['category']) is str and row['category'] in CATEGORIES)
        check(row['kind'] in ('ERROR', 'IMPROVEMENT') and row['priority'] in ('HIGH', 'MEDIUM', 'LOW'))
        check(all(ai.text(row[k], limit) for k, limit in LIMITS.items()))
        check(row['suggestion'] != row['original'])
        context = selected(row['evidence_id'])
        check(type(row['occurrence']) is int and 0 <= row['occurrence'] <= 249)
        position = -1
        for _ in range(row['occurrence']+1):
            position = context.text.find(row['original'], position+1)
            check(position >= 0)
        a, b = context.start+position, context.start+position+len(row['original'])
        key = (a, b, row['category'], row['kind'], row['suggestion'], row['explanation'])
        check(key not in seen)
        seen.add(key)
        items.append(dict(id=f'wc{len(items)+1}', category=row['category'], criterion=CATEGORIES[row['category']],
            kind=row['kind'], start=a, end=b, original=answer[a:b], suggestion=row['suggestion'],
            explanation=row['explanation'], priority=row['priority']))

    legacy = {k: copy.deepcopy(v) for k, v in data.items() if k != 'correction_report'}
    legacy['transport_version'] = 2
    grammar = [r for r in items if r['criterion'] == 'grammar' and r['kind'] == 'ERROR']
    # v5 does not represent multiple errors on the same span. The full sidecar does.
    examples = legacy_examples(items)
    for name, criterion in legacy['criteria'].items():
        for r in items:
            if r['criterion'] == name and r['kind'] == 'ERROR':
                check(criterion['finding'] == 'ISSUE_IDENTIFIED')
        key = report['strength_evidence'][name]
        check(key is None if criterion['strength'] is None else key is not None)
        if key is not None: selected(key)
        criterion['corrections'] = []
        criterion['correction_unavailable_reason'] = 'NO_SAFE_LOCAL_CORRECTION' if name == 'grammar' and criterion['finding'] == 'ISSUE_IDENTIFIED' else None
    # Resolve the academic v5 envelope unchanged, then fill validated legacy examples.
    review = ai.resolve(legacy, catalog, answer, task)
    if examples:
        review['ai_assessment']['criteria']['grammar'].update(corrections=examples, correction_unavailable_reason=None)
        ai.validate(review)
    praise = {n: None if key is None else dict(start=selected(key).start, end=selected(key).end, original=selected(key).text)
              for n, key in report['strength_evidence'].items()}
    sidecar = dict(version=VERSION, offset_unit='UNICODE_CODE_POINT', semantic_status=STATUS,
        coverage=dict(status=report['status'], limitation=report['limitation'], returned_count=len(items)),
        model_checks=copy.deepcopy(report['checks']), strength_evidence=praise, items=items,
        legacy_projection=dict(grammar_examples=len(examples), grammar_findings=len(grammar),
                               partial=len(examples) != len(grammar)))
    return review, sidecar


def bind(metadata, review, session):
    result = copy.deepcopy(metadata)
    result['binding'] = dict(session_id=str(session['id']), owner_id=str(session['student_id']),
        material_id=str(session['material_id']), action_id=review['task']['action_id'], level=review['task']['level'],
        answer_sha256=digest(review['answer_text']), review_sha256=digest(review))
    validate(result, review, session)
    return result


def validate(value, review, session):
    """Revalidate saved metadata; no provider call, no content normalization."""
    shape(value, ('version', 'offset_unit', 'semantic_status', 'coverage', 'model_checks', 'strength_evidence',
                  'items', 'legacy_projection', 'binding'))
    check(type(value['version']) is int and value['version'] == VERSION)
    check(value['offset_unit'] == 'UNICODE_CODE_POINT' and value['semantic_status'] == STATUS)
    check(session.get('skill') == 'writing')  # Canonical owner/task authorization precedes projection.
    expected = dict(session_id=str(session['id']), owner_id=str(session['student_id']),
        material_id=str(session['material_id']), action_id=review['task']['action_id'], level=review['task']['level'],
        answer_sha256=digest(review['answer_text']), review_sha256=digest(review))
    check(value['binding'] == expected and session['cefr_level_at_session'] == expected['level'])
    shape(value['coverage'], ('status', 'limitation', 'returned_count'))
    check(value['coverage']['status'] in ('REVIEWED', 'PARTIAL'))
    check(value['coverage']['limitation'] is None if value['coverage']['status'] == 'REVIEWED' else
          value['coverage']['limitation'] in ('OUTPUT_LIMIT', 'INSUFFICIENT_CONTEXT'))
    shape(value['model_checks'], CHECKS)
    check(all(type(value['model_checks'][k]) is bool and value['model_checks'][k] for k in CHECKS))
    items = value['items']
    check(type(items) is list and len(items) <= MAX_ITEMS and type(value['coverage']['returned_count']) is int
          and value['coverage']['returned_count'] == len(items))
    answer, seen = review['answer_text'], set()
    def exact(a, b, original):
        check(type(a) is int and type(b) is int and 0 <= a < b <= len(answer) and answer[a:b] == original)
    for index, row in enumerate(items):
        shape(row, ('id', 'category', 'criterion', 'kind', 'start', 'end', *LIMITS, 'priority'))
        check(row['id'] == f'wc{index+1}' and type(row['category']) is str and row['category'] in CATEGORIES
              and row['criterion'] == CATEGORIES[row['category']])
        check(row['kind'] in ('ERROR', 'IMPROVEMENT') and row['priority'] in ('HIGH', 'MEDIUM', 'LOW'))
        check(all(ai.text(row[k], limit) for k, limit in LIMITS.items()) and row['suggestion'] != row['original'])
        exact(row['start'], row['end'], row['original'])
        if row['kind'] == 'ERROR':check(review['ai_assessment']['criteria'][row['criterion']]['finding'] == 'ISSUE_IDENTIFIED')
        key = tuple(row[k] for k in ('start','end','category','kind','suggestion','explanation'))
        check(key not in seen);seen.add(key)
    shape(value['strength_evidence'], ai.legacy.CRITERIA)
    for name, span in value['strength_evidence'].items():
        check(span is None if review['ai_assessment']['criteria'][name]['strength'] is None else span is not None)
        if span is not None:
            shape(span, ('start','end','original'));exact(span['start'],span['end'],span['original'])
            check(ai.text(span['original'], 250))
    grammar = sum(r['criterion'] == 'grammar' and r['kind'] == 'ERROR' for r in items)
    count = len(review['ai_assessment']['criteria']['grammar']['corrections'])
    shape(value['legacy_projection'], ('grammar_examples','grammar_findings','partial'))
    check(type(value['legacy_projection']['grammar_examples']) is int and type(value['legacy_projection']['grammar_findings']) is int
          and type(value['legacy_projection']['partial']) is bool)
    check(value['legacy_projection'] == dict(grammar_examples=count, grammar_findings=grammar, partial=count != grammar))
    check(review['ai_assessment']['criteria']['grammar']['corrections'] == legacy_examples(items))


def projection(row, review):
    raw = row.get('answers', {}).get(KEY)
    if raw is None:return {}
    try:
        validate(raw, review, row)
        return {'writing_corrections': copy.deepcopy(raw)}
    except (ValueError, TypeError, KeyError, IndexError, AttributeError):
        return {'writing_corrections': None, 'writing_corrections_notice': 'Saved corrections could not be confirmed. Your saved assessment is unchanged.'}
