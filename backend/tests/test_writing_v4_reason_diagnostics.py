"""Synthetic explanation-consistency controls; no provider or database traffic."""
import asyncio
import copy
import json
import unittest
from unittest.mock import patch
import httpx
import openai
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services import writing_v4 as v4, writing_v3 as v3, openai_service as provider
from app.services import writing_coverage_evidence as evidence
from app.core import evaluation_diagnostics as diagnostic
import test_writing_v4 as h


def packet(case):
    env, data, codes = h.candidate()
    if case == 'criterion': codes[0] = 'G_CONTROL_SECURE'
    elif case == 'band': data['criteria'][0]['score'] = 70
    elif case == 'mode': data['criteria'][3].update(mode='DEVELOPMENTAL_FEEDBACK', development_kind='ORGANIZATION')
    elif case == 'focus':
        data['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK', development_kind='MISSING_DETAIL')
        codes[0] = 'C_IDEA'
    elif case == 'gap':
        data['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK', development_kind='TASK_COVERAGE')
        codes[0] = 'C_TASK_GAP'
    data['score_breakdown'] = {r['criterion']:r['score'] for r in data['criteria']}
    data['score'] = v4.total(data['score_breakdown'])
    return env, data, codes


CASES = {
    'criterion': ('content','G_CONTROL_SECURE','REASON_CRITERION_MATCH'),
    'band': ('content','C_TASK_ADDRESSED','REASON_BAND_ALLOWED'),
    'mode': ('organization','O_CLEAR','REASON_MODE_ALLOWED'),
    'focus': ('content','C_IDEA','DEVELOPMENT_FOCUS_MATCH'),
    'gap': ('content','C_TASK_GAP','CONTENT_GAP_REQUIRED'),
}


class PredicateTests(unittest.TestCase):
    def test_reachable_contradictions_preserve_base_parse_and_have_exact_context(self):
        for case, expected in CASES.items():
            with self.subTest(case=case):
                env,data,codes = packet(case)
                v3.parse(data,h.STRONG,v3.task.public(env))
                cat=evidence.build(h.STRONG)
                with self.assertRaises(v4.InvalidExplanation) as caught:
                    h.historical_resolve(h.legacy_wire(data,codes,cat),cat,h.STRONG,v3.task.public(env))
                error=caught.exception
                self.assertEqual(error.reason,'V4_REASON_CONTRADICTION')
                self.assertEqual((error.criterion,error.selected_reason,error.predicate),expected)

    def test_direct_defense_guards_not_reachable_from_a_valid_current_base(self):
        # Direct render intentionally receives inconsistent synthetic base data.
        for case,predicate in [('addressed','CONTENT_ADDRESSED_COVERAGE'),('operation','GRAMMAR_EDIT_OPERATION_PRESENT')]:
            saved=h.saved(h.STRONG) if case=='addressed' else h.saved(h.h.ANSWER,case='grammar')
            base={k:copy.deepcopy(v) for k,v in saved.items() if k not in v4.EXTRA};base['version']=3
            selections=[{k:copy.deepcopy(r[k]) for k in ('criterion','band','basis')} for r in saved['score_explanations']]
            if case=='addressed':base['assessment']['coverage'][0]['status']='NOT_FULFILLED'
            else:base['assessment']['criteria'][1]['operation']=None
            self.assertFalse(v3.valid_saved(base))
            with self.assertRaises(v4.InvalidExplanation) as caught:v4.render(base,selections)
            self.assertEqual(caught.exception.predicate,predicate)

    def test_required_reason_guards_with_synthetic_future_policy_controls(self):
        saved=h.saved(h.h.ANSWER,case='grammar')
        base={k:copy.deepcopy(v) for k,v in saved.items() if k not in v4.EXTRA};base['version']=3
        selections=[{k:copy.deepcopy(r[k]) for k in ('criterion','band','basis')} for r in saved['score_explanations']]
        selections[1]['basis'][0]['code']='G_CONTROL_SECURE'
        rule={**v4.POLICY['reasons']['G_CONTROL_SECURE'],'modes':['LOCAL_CORRECTION']}
        with patch.dict(v4.POLICY['reasons'],{'G_CONTROL_SECURE':rule}),self.assertRaises(v4.InvalidExplanation) as caught:v4.render(base,selections)
        self.assertEqual(caught.exception.predicate,'LOCAL_EDIT_REASON_REQUIRED')
        self.assertIsNone(caught.exception.selected_reason)
        env,data,codes=packet('focus');codes[0]='C_DETAIL';cat=evidence.build(h.STRONG)
        rule={k:v for k,v in v4.POLICY['reasons']['C_DETAIL'].items() if k!='focus'}
        with patch.dict(v4.POLICY['reasons'],{'C_DETAIL':rule}),self.assertRaises(v4.InvalidExplanation) as caught:
            h.historical_resolve(h.legacy_wire(data,codes,cat),cat,h.STRONG,v3.task.public(env))
        self.assertEqual(caught.exception.predicate,'DEVELOPMENT_REASON_REQUIRED')

    def test_observer_and_predicate_failure_cannot_change_original_rejection(self):
        env,data,codes=packet('band');cat=evidence.build(h.STRONG)
        with patch.object(v4,'_rule_failure',side_effect=RuntimeError('PRIVATE_SENTINEL')),self.assertRaises(v4.InvalidExplanation) as caught:
            h.historical_resolve(h.legacy_wire(data,codes,cat),cat,h.STRONG,v3.task.public(env))
        self.assertEqual(str(caught.exception),'V4_REASON_CONTRADICTION');self.assertIsNone(caught.exception.predicate)
        self.assertNotIn('PRIVATE_SENTINEL',str(caught.exception))
        trace={};token=diagnostic._current.set(trace)
        try:
            error=v4.InvalidExplanation('V4_REASON_CONTRADICTION',criterion='PRIVATE_SENTINEL',selected_reason='PRIVATE_SENTINEL',predicate='PRIVATE_SENTINEL')
            error.criterion=error.selected_reason=error.predicate='PRIVATE_SENTINEL'
            v4.observe_failure(error,1);v4.observe_failure(error,1);v4.observe_failure(error,3)
            self.assertEqual(len(trace['writing_v4_failures']),1)
            self.assertNotIn('PRIVATE_SENTINEL',json.dumps(trace))
            self.assertIsNone(trace['writing_v4_failures'][0]['predicate'])
        finally:diagnostic._current.reset(token)


class SDKTests(unittest.TestCase):
    def test_contradictory_reason_never_reaches_route_persistence(self):
        env,data,codes=packet('band');calls=[];previous=dict(app.dependency_overrides)
        row=dict(id=h.h.SESSION,student_id=h.h.USER,material_id=h.h.MATERIAL,skill='writing',score=None,answers={},cefr_level_at_session='B1')
        async def create(**kwargs):
            from types import SimpleNamespace as NS
            calls.append(kwargs);packet=json.loads(kwargs['messages'][1]['content'])
            cat=evidence.Catalog(h.STRONG,tuple(evidence.Span(**x) for x in packet['coverage_evidence']))
            from writing_internal_test_support import internal_wire
            return NS(choices=[NS(message=NS(content=json.dumps(internal_wire(data,codes,cat))),finish_reason='stop')])
        from types import SimpleNamespace as NS
        client=NS(chat=NS(completions=NS(create=create)))
        try:
            app.dependency_overrides[get_current_user]=lambda:h.h.IDENTITY
            with patch('app.services.writing_ai_first.evaluate',side_effect=v4.evaluate),TestClient(app,raise_server_exceptions=False) as browser,patch('app.core.authorization.supabase_get_one',return_value=h.h.ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**kw:row if table=='practice_sessions' else {'question_text':env['question']}),patch.object(v3.task,'load',return_value=env),patch.object(provider,'_get_client',return_value=client) as setup,patch('app.routes.evaluate.supabase_update_one') as update:
                response=browser.post('/api/ai/evaluate',json={'session_id':h.h.SESSION,'answer':h.STRONG})
            self.assertEqual(response.status_code,422);self.assertEqual(len(calls),2);update.assert_not_called()
            self.assertEqual(setup.call_args.kwargs,{'max_retries':0,'timeout':60.0});self.assertIsNone(row['score'])
        finally:app.dependency_overrides.clear();app.dependency_overrides.update(previous)

    def test_all_reachable_failure_categories_two_attempts_and_no_raw_capture(self):
        for case,expected in [('band',('content',None,None))]:
            with self.subTest(case=case):
                env,data,codes=packet(case);calls=[];clients=[];options=[];trace={}
                def transport(request):
                    body=json.loads(request.content);calls.append(body)
                    packet=json.loads(body['messages'][1]['content'])
                    cat=evidence.Catalog(h.STRONG,tuple(evidence.Span(**x) for x in packet['coverage_evidence']))
                    from writing_internal_test_support import internal_wire
                    wire=internal_wire(data,codes,cat)
                    return httpx.Response(200,json={'id':'offline','object':'chat.completion','created':1,'model':'offline','choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(wire)}}]})
                def client(**kwargs):
                    options.append(kwargs)
                    result=openai.AsyncOpenAI(api_key='offline-only',base_url='https://offline.invalid/v1/',max_retries=kwargs['max_retries'],timeout=kwargs['timeout'],http_client=httpx.AsyncClient(transport=httpx.MockTransport(transport)));clients.append(result);return result
                token=diagnostic._current.set(trace)
                try:
                    with patch.object(provider,'_get_client',side_effect=client),self.assertRaises(v3.AssessmentUncertain):asyncio.run(v4.evaluate(env['question'],h.STRONG,'B1',env))
                finally:
                    diagnostic._current.reset(token)
                    for client in clients:asyncio.run(client.close())
                self.assertEqual(len(calls),2);self.assertEqual(options,[{'max_retries':0,'timeout':60.0}])
                self.assertEqual(len(trace['writing_v4_failures']),2)
                for number,row in enumerate(trace['writing_v4_failures'],1):
                    self.assertEqual((row['criterion'],row['selected_reason'],row['predicate']),expected)
                    self.assertEqual(row['attempt'],number);self.assertFalse(row['persistence_reached'])
                self.assertNotIn(h.STRONG,json.dumps(trace));self.assertNotIn('we_',json.dumps(trace))

    def test_valid_no_issue_and_valid_local_edit_remain_identical(self):
        for case,answer in [('secure',h.STRONG),('grammar',h.h.ANSWER),('organization',h.STRONG)]:
            review=h.saved(answer,case=case)
            self.assertTrue(v4.valid_saved(review));self.assertEqual(review['assessment']['score'],v4.total(review['assessment']['score_breakdown']))


class PolicyFeasibilityTests(unittest.TestCase):
    def test_twelve_no_issue_low_band_states_have_no_compatible_reason(self):
        for name in v3.CRITERIA:
            for score in (70,50,20):
                with self.subTest(criterion=name,score=score):
                    env,data,codes=h.candidate();data['criteria'][v3.CRITERIA.index(name)]['score']=score
                    data['score_breakdown']={r['criterion']:r['score'] for r in data['criteria']};data['score']=v4.total(data['score_breakdown'])
                    v3.parse(data,h.STRONG,v3.task.public(env))
                    band=v4.band(score)['code']
                    allowed=[c for c,r in v4.POLICY['reasons'].items() if r['criterion']==name and band in r['bands'] and 'NO_ISSUE' in r['modes']]
                    self.assertEqual(allowed,[])

    def test_no_state_can_select_two_distinct_compatible_reasons(self):
        count=0;empty=0
        for name in v3.CRITERIA:
            focuses=[('NO_ISSUE',None)]+([('LOCAL_CORRECTION',None)] if name=='grammar' else [('DEVELOPMENTAL_FEEDBACK',f) for f in {'content':['TASK_COVERAGE','MISSING_DETAIL','IDEA_DEVELOPMENT'],'vocabulary':['VOCABULARY_REPETITION'],'organization':['ORGANIZATION']}[name]])
            for band in v4.POLICY['bands']:
                for mode,focus in focuses:
                    codes=[c for c,r in v4.POLICY['reasons'].items() if r['criterion']==name and band['code'] in r['bands'] and mode in r['modes'] and (not r.get('focus') or r['focus']==focus)]
                    self.assertLessEqual(len(codes),1);count+=1;empty+=not codes
        self.assertEqual((count,empty),(50,12))
