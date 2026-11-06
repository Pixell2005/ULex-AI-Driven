"""Strict wire/academic boundaries, installed SDK mocks, no live services."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import httpx
import openai
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.core import evaluation_diagnostics as diag
from app.services import writing_v3 as base, writing_v4 as v4, writing_evaluation_contract as contract
from app.services import writing_coverage_evidence as ev, writing_development as dev, openai_service as provider
import test_writing_v4 as h


def matches(schema, value, root=None):
    """Test-only oracle for the small standard JSON Schema subset we emit.

    Unknown keywords fail loudly. This is not a provider compatibility claim or
    a new production validator. Production remains authoritative for semantics.
    """
    root = root or schema
    assert set(schema) <= {'$defs', '$ref', 'type', 'properties', 'required', 'additionalProperties',
                           'enum', 'anyOf', 'items', 'description', 'maxItems', 'minItems', 'minimum', 'maximum', 'minLength', 'maxLength'}
    if '$ref' in schema:
        assert set(schema) == {'$ref'}
        return matches(root['$defs'][schema['$ref'].split('/')[-1]], value, root)
    if 'anyOf' in schema and not any(matches(s, value, root) for s in schema['anyOf']): return False
    kinds = schema.get('type', [])
    if isinstance(kinds, str): kinds = [kinds]
    types = {'object': lambda: type(value) is dict, 'array': lambda: type(value) is list,
             'string': lambda: type(value) is str, 'integer': lambda: type(value) is int,
             'null': lambda: value is None, 'boolean': lambda: type(value) is bool}
    if kinds and not any(types[k]() for k in kinds): return False
    if 'enum' in schema and value not in schema['enum']: return False
    if 'minimum' in schema:
        assert type(schema['minimum']) is int
        if value < schema['minimum']:return False
    if 'maximum' in schema:
        assert type(schema['maximum']) is int
        if value > schema['maximum']:return False
    for key, valid in (('minLength', lambda n: len(value) >= n), ('maxLength', lambda n: len(value) <= n),
                       ('minItems', lambda n: len(value) >= n)):
        if key in schema and not valid(schema[key]):return False
    if type(value) is dict and 'properties' in schema:
        if not set(schema['required']) <= set(value): return False
        if schema.get('additionalProperties') is False and set(value) - set(schema['properties']): return False
        return all(matches(schema['properties'][k], v, root) for k, v in value.items())
    if type(value) is list and 'maxItems' in schema:
        assert type(schema['maxItems']) is int and schema['maxItems'] >= 0
        if len(value) > schema['maxItems']: return False
    if type(value) is list and 'items' in schema:
        return all(matches(schema['items'], item, root) for item in value)
    return True


class SchemaTests(unittest.TestCase):
    def test_required_observation_cannot_be_null_for_local_or_repetition(self):
        env,data,_=h.candidate(h.h.ANSWER,case='grammar');cat=ev.build(h.h.ANSWER)
        data['criteria'][1]['observation']=None;wire=h.wire(data,[],cat)
        self.assertFalse(matches(contract.schema(base.task.public(env),cat),wire))
        with self.assertRaises(ValueError):v4.resolve(wire,cat,h.h.ANSWER,base.task.public(env))
        answer='I study English in the morning. I study English at college. I study English with friends because practice helps me learn.'
        env,data,_=h.candidate(answer,case='vocabulary');cat=ev.build(answer)
        data['criteria'][2]['observation']=None;wire=h.wire(data,[],cat)
        self.assertFalse(matches(contract.schema(base.task.public(env),cat),wire))
        with self.assertRaises(ValueError):v4.resolve(wire,cat,answer,base.task.public(env))

    def test_252_mode_focus_example_combinations_match_production_parser(self):
        answer='I go campus every morning. I study English every day. I study English with friends because practice helps me learn new ideas.'
        passed = rejected = 0
        for name in base.CRITERIA:
            for mode in dev.MODES:
                for focus in (None, *dev.DEVELOPMENT, 'INVALID_FOCUS'):
                    for example in (None, 'PLACEHOLDER', 'INVALID_EXAMPLE'):
                        env,data,_=h.candidate(answer); index=base.CRITERIA.index(name)
                        data['criteria'][index].update(mode=mode,development_kind=focus,example_kind=example,
                            operation=dict(original=answer.split('. ')[0]+'.',occurrence=0,start=5,end=5,replacement='to ',kind='DESTINATION_TO') if mode=='LOCAL_CORRECTION' else None)
                        if name=='vocabulary':data['criteria'][index]['observation']='I study English every day.'
                        if name=='content' and focus=='TASK_COVERAGE' and mode=='DEVELOPMENTAL_FEEDBACK':
                            data['coverage'][0].update(status='NOT_FULFILLED',evidence=None)
                        expected=(mode=='NO_ISSUE' and focus is None and example is None or
                            mode=='LOCAL_CORRECTION' and name=='grammar' and focus is None and example is None or
                            mode=='DEVELOPMENTAL_FEEDBACK' and focus in dev.DEVELOPMENT and dev.DEVELOPMENT[focus][0]==name
                            and example in (None,'PLACEHOLDER') and (example is None or dev.DEVELOPMENT[focus][4] is not None))
                        cat=ev.build(answer);wire=h.wire(data,[],cat)
                        with self.subTest(name=name,mode=mode,focus=focus,example=example):
                            self.assertEqual(matches(contract.schema(base.task.public(env),cat),wire),expected)
                            if expected:
                                self.assertTrue(v4.valid_saved(v4.resolve(wire,cat,answer,base.task.public(env))));passed+=1
                            else:
                                with self.assertRaises(ValueError):v4.resolve(wire,cat,answer,base.task.public(env))
                                rejected+=1
        self.assertEqual((passed,rejected),(13,239))

    def test_closed_objects_required_nulls_and_request_local_binding(self):
        env,data,_=h.candidate();cat=ev.build(h.STRONG);wire=h.wire(data,[],cat)
        schema=contract.schema(base.task.public(env),cat)
        self.assertTrue(matches(schema,wire))
        for mutation in (lambda w:w.update(extra=True),lambda w:w['criteria'][1].pop('operation'),
                         lambda w:w['criteria'][1].update(correction_operation=None),
                         lambda w:w.update(task_id='foreign'),lambda w:w['coverage'][0].update(id='foreign'),
                         lambda w:w['score_explanations'][0].update(evidence_id=ev.build(h.STRONG).spans[0].id)):
            bad=copy.deepcopy(wire);mutation(bad);self.assertFalse(matches(schema,bad))
        self.assertNotIn('correction_operation',v4.contract('B1'))
        self.assertIn('grammar operation',v4.contract('B1'))

    def test_structural_schema_never_replaces_academic_validation(self):
        env,data,_=h.candidate(h.h.ANSWER,case='grammar');cat=ev.build(h.h.ANSWER)
        for mutate in (lambda w:w.update(score=0),lambda w:w['criteria'][1]['operation'].update(start=4,end=4),
                       lambda w:w['criteria'][0].update(observation='Invented student fact.'),
                       lambda w:w['coverage'][0].update(status='UNCERTAIN')):
            wire=h.wire(data,[],cat);mutate(wire)
            self.assertTrue(matches(contract.schema(base.task.public(env),cat),wire))
            with self.assertRaises(ValueError):v4.resolve(wire,cat,h.h.ANSWER,base.task.public(env))

    def test_four_kinds_and_half_up_remain_production_authoritative(self):
        self.assertEqual(contract.schema()['$defs']['operation']['properties']['kind']['enum'],
                         ['PRESENT_AGREEMENT','AUXILIARY_BASE','DESTINATION_TO','SINGULAR_ARTICLE'])
        self.assertEqual(v4.total(dict(zip(base.CRITERIA,[80,80,81,81]))),81)
        for name in base.CRITERIA:
            for score in (70,50,20):
                with self.assertRaises(v4.InvalidExplanation):v4.derived_reason(dict(criterion=name,score=score,mode='NO_ISSUE',development_kind=None))


class TransportTests(unittest.TestCase):
    def run_case(self, cases, route=False):
        env,data,_=h.candidate(h.h.ANSWER,case='grammar');answer=h.h.ANSWER
        sent=[];clients=[];setups=[];trace={};old=dict(app.dependency_overrides)
        def transport(request):
            body=json.loads(request.content);sent.append(body)
            self.assertEqual(body['model'],provider.settings.WRITING_EVALUATION_MODEL)
            offered=json.loads(body['messages'][1]['content']);self.assertEqual(offered['student_answer'],answer)
            cat=ev.Catalog(answer,tuple(ev.Span(**s) for s in offered['coverage_evidence']))
            from app.services import writing_evaluation_transport as internal
            from writing_internal_test_support import internal_wire
            self.assertEqual(body['response_format'],internal.response_format(base.task.public(env),cat))
            self.assertTrue(body['response_format']['json_schema']['strict'])
            case=cases[len(sent)-1]
            if case=='timeout':raise httpx.ReadTimeout('PRIVATE_SENTINEL',request=request)
            if case=='http400':return httpx.Response(400,json={'error':{'message':'PRIVATE_SENTINEL','type':'invalid_request_error','code':'invalid_json_schema'}})
            wire=internal_wire(data,[],cat);finish='stop';refusal=None
            if case=='operation':wire['criteria']['grammar']['operation'].pop('start')
            elif case=='non_grammar':wire['criteria']['content'].update(mode='LOCAL_CORRECTION',operation=copy.deepcopy(wire['criteria']['grammar']['operation']))
            elif case=='focus':wire['criteria']['organization'].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='MISSING_DETAIL')
            elif case=='total':wire['score']=0
            elif case=='schema':wire['extra']='PRIVATE_SENTINEL'
            elif case=='refusal':refusal='PRIVATE_SENTINEL'
            elif case in ('length','content_filter'):finish=case
            elif case=='finish':finish='PRIVATE_SENTINEL'
            content='{' if case=='json' else json.dumps(wire)
            return httpx.Response(200,json={'id':'offline','object':'chat.completion','created':1,'model':'offline',
                'choices':[{'index':0,'finish_reason':finish,'message':{'role':'assistant','content':content,'refusal':refusal}}]})
        def setup(**kwargs):
            setups.append(kwargs);c=openai.AsyncOpenAI(api_key='offline-only',base_url='https://offline.invalid/v1/',
                max_retries=kwargs['max_retries'],timeout=kwargs['timeout'],http_client=httpx.AsyncClient(transport=httpx.MockTransport(transport)))
            clients.append(c);return c
        token=diag._current.set(trace)
        try:
            with patch.object(provider,'_get_client',side_effect=setup):
                if route:
                    app.dependency_overrides[get_current_user]=lambda:h.h.IDENTITY
                    row=dict(id=h.h.SESSION,student_id=h.h.USER,material_id=h.h.MATERIAL,skill='writing',score=None,answers={},cefr_level_at_session='B1')
                    with patch('app.services.writing_ai_first.evaluate',side_effect=v4.evaluate),TestClient(app,raise_server_exceptions=False) as browser,patch('app.core.authorization.supabase_get_one',return_value=h.h.ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**kw:row if table=='practice_sessions' else {'question_text':env['question']}),patch.object(base.task,'load',return_value=env),patch('app.routes.evaluate.supabase_update_one') as update:
                        result=browser.post('/api/ai/evaluate',json={'session_id':h.h.SESSION,'answer':answer})
                    update.assert_not_called();self.assertIsNone(row['score'])
                else:
                    try:result=asyncio.run(v4.evaluate(env['question'],answer,'B1',env))
                    except (ValueError,RuntimeError) as error:result=error
        finally:
            diag._current.reset(token);app.dependency_overrides.clear();app.dependency_overrides.update(old)
            for c in clients:asyncio.run(c.close())
        self.assertEqual(setups,[{'max_retries':0,'timeout':60.0}]);self.assertLessEqual(len(sent),2)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(trace));self.assertNotIn(answer,json.dumps(trace))
        return result,sent,trace

    def test_success_and_observed_reason_field_retry_without_changing_judgment(self):
        for first,code,field in [('operation','OPERATION_SCHEMA_INVALID','criteria.grammar.operation'),
                                 ('non_grammar','OPERATION_SCHEMA_INVALID','criteria.content.operation'),
                                 ('focus','DEVELOPMENT_FOCUS_INVALID','criteria.organization'),
                                 ('json','JSON_DECODE_INVALID','response'),
                                 ('schema','V4_SCHEMA_INVALID','assessment')]:
            with self.subTest(case=first):
                result,sent,trace=self.run_case([first,'valid'])
                self.assertTrue(v4.valid_saved(result.review));self.assertEqual(len(sent),2)
                hint=sent[1]['messages'][-1]['content'];self.assertIn(code,hint);self.assertIn(field,hint)
                self.assertEqual(trace['writing_feedback_attempts'][0]['field'],field)
        result,sent,trace=self.run_case(['valid']);self.assertEqual(len(sent),1);self.assertTrue(v4.valid_saved(result.review))

    def test_refusal_content_filter_terminal_without_completion(self):
        for case,reason in [('refusal','PROVIDER_REFUSAL'),('content_filter','PROVIDER_CONTENT_FILTER')]:
            with self.subTest(case=case):
                result,sent,trace=self.run_case([case])
                self.assertIsInstance(result,base.AssessmentUncertain);self.assertEqual(len(sent),1)
                self.assertEqual(trace['writing_feedback_attempts'][0]['reason_code'],reason)
                self.assertEqual(trace.get('writing_provider_failures',[]),[])
                self.assertEqual(self.run_case([case],route=True)[0].status_code,422)

    def test_incomplete_and_invalid_finish_never_accept_partial_valid_json(self):
        for case,reason in [('length','PROVIDER_LENGTH'),('finish','PROVIDER_FINISH_INVALID')]:
            result,sent,trace=self.run_case([case,'valid'])
            self.assertEqual(len(sent),2);self.assertTrue(v4.valid_saved(result.review))
            self.assertEqual(trace['writing_feedback_attempts'][0]['reason_code'],reason)
            self.assertIsInstance(self.run_case([case,case])[0],base.AssessmentUncertain)

    def test_transport_and_provider_schema_rejection_are_not_retried_or_downgraded(self):
        for case,category in [('http400','WRITING_PROVIDER_HTTP_REJECTION'),('timeout','WRITING_PROVIDER_TIMEOUT')]:
            result,sent,trace=self.run_case([case])
            self.assertIsInstance(result,RuntimeError);self.assertEqual(len(sent),1)
            self.assertEqual(trace['writing_provider_failures'][0]['category'],category)
            self.assertEqual(self.run_case([case],route=True)[0].status_code,502)

    def test_two_invalid_assessments_cannot_persist(self):
        for case in ('operation','focus','schema','total','length'):
            with self.subTest(case=case):
                result,sent,trace=self.run_case([case,case],route=True)
                self.assertEqual(result.status_code,422);self.assertEqual(len(sent),2)
