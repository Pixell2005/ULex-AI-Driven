"""Writing-only strict wire schema. Provenance and academic rules remain server checks.

Use the installed SDK's create/json_schema transport, not its parse wrapper:
refusal, incomplete output and actual transport failures have distinct boundaries.
No grade, feedback mode or correction is inferred or repaired here.
"""
import copy
from app.services import writing_v3 as base, writing_corrections as operations
from app.services import writing_development as development


def object_schema(properties):
    return {'type': 'object', 'properties': properties, 'required': list(properties),
            'additionalProperties': False}


def enum(values):
    return {'type': 'string', 'enum': list(values)}


def schema(public_task=None, catalog=None):
    """Only basic strict-schema keywords; counts/order/ranges stay parser-owned."""
    integer = {'type': 'integer', 'description': 'Integer score 0-100; preserve the academic judgment.'}
    null = {'type': 'null'}
    quote = {'type': ['string', 'null'], 'description': 'Exact answer substring, at most 250 characters, or null where permitted.'}
    evidence_id = ({'type': 'string', 'enum': [s.id for s in catalog.spans]} if catalog is not None else
                   {'type': 'string', 'description': 'One offered request-local coverage_evidence ID.'})
    requirement_id = (enum(r['id'] for r in public_task['requirements']) if public_task is not None else {'type': 'string'})
    task_id = ({'type': 'string', 'enum': [public_task['action_id']]} if public_task is not None else {'type': 'string'})
    definitions = {'evidence_id': evidence_id,
        'operation': object_schema({
            'original': {'type': 'string', 'description': 'Exact complete simple answer sentence, <=250 characters; equals observation.'},
            'occurrence': {'type': 'integer', 'description': 'Zero-based exact occurrence in the complete answer.'},
            'start': {'type': 'integer', 'description': 'Unicode code-point start offset in original.'},
            'end': {'type': 'integer', 'description': 'Exclusive Unicode code-point end offset in original.'},
            'replacement': {'type': 'string', 'description': 'Exactly one supported edit, not a rewrite.'},
            'kind': enum(operations.KINDS)})}
    variants = []

    def row(name, mode, operation, focus, example):
        return object_schema({'criterion': enum([name]), 'score': copy.deepcopy(integer),
            'mode': enum([mode]), 'confidence': enum(base.CONFIDENCE), 'observation': copy.deepcopy(quote),
            'operation': operation, 'development_kind': focus, 'example_kind': example})

    # All four criteria have identical NO_ISSUE shape. Share that branch rather
    # than repeating its properties; issue branches remain criterion-specific.
    definitions['no_issue'] = row('content', 'NO_ISSUE', null, null, null)
    definitions['no_issue']['properties']['criterion'] = enum(base.CRITERIA)
    variants.append({'$ref': '#/$defs/no_issue'})
    definitions['grammar_local'] = row('grammar', 'LOCAL_CORRECTION', {'$ref': '#/$defs/operation'}, null, null)
    definitions['grammar_local']['properties']['observation'] = {
        'type': 'string', 'description': 'Exact complete simple answer sentence; must equal operation.original.'}
    variants.append({'$ref': '#/$defs/grammar_local'})
    for focus, rule in development.DEVELOPMENT.items():
        key = rule[0] + '_' + focus.lower()
        example = {'type': ['string', 'null'], 'enum': ['PLACEHOLDER', None]} if rule[4] is not None else null
        definitions[key] = row(rule[0], 'DEVELOPMENTAL_FEEDBACK', null, enum([focus]), example)
        if focus == 'VOCABULARY_REPETITION':
            definitions[key]['properties']['observation'] = {
                'type': 'string', 'description': 'Exact <=250-character answer quote containing an actually repeated content word.'}
        variants.append({'$ref': '#/$defs/' + key})
    selected_id = {'$ref': '#/$defs/evidence_id'}
    result = object_schema({
        'version': {'type': 'integer', 'enum': [3]}, 'task_id': task_id,
        'score': {**integer, 'description': 'Equal 25% half-up total: (sum of the four integer criterion scores + 2) // 4.'},
        'score_breakdown': object_schema({name: copy.deepcopy(integer) for name in base.CRITERIA}),
        'relevance': {'anyOf': [
            object_schema({'status': enum(base.RELEVANCE[:-1]), 'evidence': {'type': 'string'}}),
            object_schema({'status': enum(['UNCERTAIN']), 'evidence': quote})]},
        'coverage': {'type': 'array', 'items': {'anyOf': [
            object_schema({'id': requirement_id, 'status': enum(['FULFILLED', 'PARTIALLY_FULFILLED']), 'evidence_id': selected_id}),
            object_schema({'id': requirement_id, 'status': enum(['NOT_FULFILLED', 'UNCERTAIN']),
                           'evidence_id': {'anyOf': [selected_id, null]}})]}},
        'criteria': {'type': 'array', 'items': {'anyOf': variants}},
        'score_explanations': {'type': 'array', 'items': object_schema({
            'criterion': enum(base.CRITERIA), 'evidence_id': selected_id})}})
    result['$defs'] = definitions
    return result


def response_format(public_task, catalog):
    return {'type': 'json_schema', 'json_schema': {
        'name': 'ulex_writing_v4_assessment', 'strict': True, 'schema': schema(public_task, catalog)}}


class ResponseRejected(ValueError):
    """Fixed output-envelope reason, never include refusal/content in errors."""
    def __init__(self, reason, terminal=False):
        self.reason = reason
        self.terminal = terminal
        super().__init__(reason)


def content(response):
    choice = response.choices[0]
    message = choice.message
    # Refusal text must not enter diagnostics, retry guidance or presentation.
    if getattr(message, 'refusal', None) is not None:
        raise ResponseRejected('PROVIDER_REFUSAL', terminal=True)
    finish = getattr(choice, 'finish_reason', None)
    if finish == 'content_filter':
        raise ResponseRejected('PROVIDER_CONTENT_FILTER', terminal=True)
    if finish == 'length':
        raise ResponseRejected('PROVIDER_LENGTH')
    if finish != 'stop':
        raise ResponseRejected('PROVIDER_FINISH_INVALID')
    return message.content
