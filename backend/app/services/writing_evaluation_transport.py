"""Versioned internal transport only. Durable v3/v4 academic validators are unchanged.

IDs establish provenance, never a score, relevance, coverage or weakness. No
legacy-wire fallback, score adjustment, invented edit or observation repair.
"""
import copy
import json
import re
import secrets
from app.services import writing_evaluation_contract as wire, writing_coverage_evidence as ev
from app.services import writing_v3 as base

VERSION = 1


def build(answer):
    catalog = ev.build(answer)
    spans = list(catalog.spans)
    bounds = {(s.start, s.end) for s in spans}
    # Retain the original coverage windows. Add exact sentence units so a
    # supported local operation need not target a multi-sentence packed span.
    for match in re.finditer(r'[^.!?]+[.!?](?=\s|$)', answer):
        start, end = match.span()
        while start < end and answer[start].isspace(): start += 1
        if (start, end) in bounds or not 0 < end-start <= ev.MAX_QUOTE: continue
        if len(spans) == ev.MAX_SPANS: break
        spans.append(ev.Span('we_'+secrets.token_hex(16), start, end, answer[start:end]))
        bounds.add((start, end))
    if len({s.id for s in spans}) != len(spans):
        raise ev.EvidenceFailure('COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE', 'Writing evidence catalog is unavailable.')
    return ev.Catalog(answer, tuple(spans))


def schema(public_task=None, catalog=None):
    old = wire.schema(public_task, catalog)
    definitions = copy.deepcopy(old['$defs'])
    operation = definitions['operation']['properties']
    for key in ('original', 'occurrence'): del operation[key]
    definitions['operation']['required'] = list(operation)
    selected = {'$ref':'#/$defs/evidence_id'}
    branches = {name: [] for name in base.CRITERIA}
    for key, row in definitions.items():
        if key in ('operation', 'evidence_id'): continue
        names = row['properties']['criterion']['enum']
        row['properties'].pop('criterion'); row['properties'].pop('observation')
        row['properties']['evidence_id'] = selected
        row['required'] = list(row['properties'])
        for name in names: branches[name].append({'$ref':'#/$defs/'+key})
    relevance = {'anyOf':[
        wire.object_schema({'status':wire.enum(base.RELEVANCE[:-1]),'evidence_id':selected}),
        wire.object_schema({'status':wire.enum(['UNCERTAIN']),'evidence_id':{'anyOf':[selected,{'type':'null'}]}})]}
    result = wire.object_schema({'transport_version':{'type':'integer','enum':[VERSION]},
        'relevance':relevance, 'coverage':old['properties']['coverage'],
        'criteria':wire.object_schema({name:{'anyOf':items} for name,items in branches.items()})})
    result['$defs'] = definitions
    return result


def response_format(public_task, catalog):
    return {'type':'json_schema','json_schema':{'name':'ulex_writing_internal_v1','strict':True,'schema':schema(public_task,catalog)}}


class InvalidTransport(ValueError):
    def __init__(self, reason, field='assessment'):
        self.reason, self.field = reason, field
        super().__init__('Invalid Writing internal transport.')


def require(ok, reason='V4_SCHEMA_INVALID', field='assessment'):
    if not ok: raise InvalidTransport(reason, field)


def resolve(data, catalog, answer, public_task, total):
    """Reconstruct the old wire exactly; the caller MUST run v4.resolve next."""
    require(type(data) is dict and set(data)=={'transport_version','relevance','coverage','criteria'})
    require(type(data['transport_version']) is int and data['transport_version']==VERSION)
    require(type(data['criteria']) is dict and set(data['criteria'])==set(base.CRITERIA),'CRITERIA_COUNT_INVALID','criteria')
    require(type(data['relevance']) is dict and set(data['relevance'])=={'status','evidence_id'},'RELEVANCE_SCHEMA_INVALID','relevance')
    # Production provenance checker validates the binding, ID, offsets, exact
    # text and <=250 limit. Duplicate/ambiguous IDs never select an arbitrary span.
    require(isinstance(catalog,ev.Catalog) and len({s.id for s in catalog.spans})==len(catalog.spans))
    def span(key):
        resolved = ev.resolve({'coverage':[{'id':'R1','status':'FULFILLED','evidence_id':key}]},catalog,answer)
        require(key is not None,'CRITERION_EVIDENCE_INVALID','criteria')
        found = next(s for s in catalog.spans if s.id==key)
        assert found.text == resolved['coverage'][0]['evidence']
        return found
    rows=[];selections=[]
    for name in base.CRITERIA:
        item=data['criteria'][name];field='criteria.'+name
        require(type(item) is dict and set(item)=={'score','mode','confidence','evidence_id','operation','development_kind','example_kind'},'CRITERION_SCHEMA_INVALID',field)
        # Scores remain model judgments; only derived redundant fields are server-owned.
        base.score(item['score'])
        chosen=span(item['evidence_id']);op=copy.deepcopy(item['operation'])
        if op is not None:
            require(type(op) is dict and set(op)=={'start','end','replacement','kind'},'OPERATION_SCHEMA_INVALID',field+'.operation')
            occurrence=0;position=answer.find(chosen.text)
            while position != chosen.start:
                require(position>=0,'CRITERION_EVIDENCE_INVALID',field)
                occurrence+=1;position=answer.find(chosen.text,position+1)
            op.update(original=chosen.text,occurrence=occurrence)
        rows.append({**{k:copy.deepcopy(v) for k,v in item.items() if k!='evidence_id'},
                     'criterion':name,'observation':chosen.text,'operation':op})
        selections.append({'criterion':name,'evidence_id':chosen.id})
    breakdown={r['criterion']:r['score'] for r in rows}
    relevance=data['relevance'];key=relevance['evidence_id']
    quote=None if key is None else span(key).text
    return {'version':3,'task_id':public_task['action_id'],'score':total(breakdown),'score_breakdown':breakdown,
        'relevance':{'status':relevance['status'],'evidence':quote},'coverage':copy.deepcopy(data['coverage']),
        'criteria':rows,'score_explanations':selections}


def contract(level, policy):
    return (' INTERNAL WRITING TRANSPORT VERSION 1: Return only the strict schema fields. '
        'Assess the COMPLETE student_answer against the displayed task and persisted CEFR '+level+'. '
        'ULex provisional rubric requires Teacher validation; numerical bands are NOT official CEFR percentages. '
        'Level descriptors: '+json.dumps(policy['levels'][level])+'. Bands: '+json.dumps(policy['bands'])+'. '
        'Return one integer score per criterion in criteria.content/grammar/vocabulary/organization; '
        'the server computes equal 25% half-up total and breakdown without changing any criterion score. '
        'Do not return total, score_breakdown, task_id, criterion names inside rows, score explanations, band or reason. '
        'Choose one evidence_id per criterion for a truthful representative observation and score explanation; '
        'relevance and coverage also select request-local evidence IDs. Never author quotation strings or source IDs from another request. '
        'Exact provenance is NOT proof of a weakness, requirement fulfillment or semantic relevance. '
        'Judge every requirement on the full answer, including global/distributed facts. '
        'Every requirement appears exactly once in task order. FULFILLED/PARTIALLY_FULFILLED need non-null IDs; '
        'NOT_FULFILLED/UNCERTAIN may use null. Relevance uses null only for UNCERTAIN. '
        'OFF_TOPIC/PARTIALLY_ON_TOPIC are valid outcomes, not automatic zero or fixed penalties. '
        'Content must use DEVELOPMENTAL_FEEDBACK/TASK_COVERAGE when relevance is off/partial or any requirement is not fulfilled. '
        'Never hide omissions behind NO_ISSUE; OFF_TOPIC cannot have all requirements FULFILLED. '
        'Use UNCERTAIN/MATERIAL_UNCERTAINTY for material uncertainty; never invent certainty. '
        'NO_ISSUE means no supported issue, even for a non-perfect score; operation/development_kind/example_kind are null. '
        'Some low-band NO_ISSUE states have no approved reason policy and remain fail-closed. '
        'Never change a score, invent a weakness or hide a real issue to fit the policy. '
        'Content focuses: MISSING_DETAIL, TASK_COVERAGE, IDEA_DEVELOPMENT; Organization: ORGANIZATION; '
        'Vocabulary: VOCABULARY_REPETITION only with an actually repeated quoted content word >=4 letters. '
        'Grammar has no developmental mode. LOCAL_CORRECTION is grammar only. '
        'For LOCAL_CORRECTION select an exact complete simple sentence ending in a period as evidence_id; '
        'operation contains only start,end,replacement,kind. The server resolves original/occurrence unchanged. '
        'Offsets are Unicode code points relative to the selected sentence; end exclusive. One supported edit only. '
        'Do not output corrected text. No authored observation or operation.original. '
        'PRESENT_AGREEMENT, AUXILIARY_BASE, DESTINATION_TO and SINGULAR_ARTICLE retain all existing rules: '
        + 'PRESENT_AGREEMENT:'+base.OPERATION_CONTRACT.split('PRESENT_AGREEMENT:',1)[1]+
        ' Preserve exact allowed operation kinds and null fields from the strict schema. '
        'If a real grammar issue cannot be expressed safely, use MATERIAL_UNCERTAINTY, not NO_ISSUE. '
        'No invented Student facts, errors or unsupported guidance. No fixed word-target deduction. ')


def retry(error, observation):
    from app.core.writing_evaluation_diagnostics import FEEDBACK_CHECKPOINTS, FEEDBACK_FIELDS
    code = getattr(error, 'reason', observation.code)
    allowed = set(FEEDBACK_CHECKPOINTS) | {'V4_REASON_CONTRADICTION','V4_SCHEMA_INVALID','V4_EVIDENCE_ID_REQUIRED'}
    code = code if code in allowed else 'UNEXPECTED_VALIDATION_FAILURE'
    field = getattr(error, 'field', observation.field)
    field = field if field in FEEDBACK_FIELDS else 'assessment'
    return (' '+code+' at '+field+'. Use ONLY internal transport version 1. '
        'Preserve supported scores, modes and full-answer judgments. Do not change an assessment to fit an explanation. '
        'Select valid request-local IDs with relevant exact spans. Grammar operation has only start/end/replacement/kind; '
        'never return authored observations, original, occurrence, total or breakdown. '
        'Retain material uncertainty if a truthful assessment cannot be represented. ')
