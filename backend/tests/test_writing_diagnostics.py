from final_stabilization_test_support import historical_inventory
"""Writing observation only: real parser/routes, mocked provider and storage."""
import ast
import asyncio
import copy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS, ModuleType
import sys
import unittest
from writing_contract_test_support import without_writing_contract
from unittest.mock import AsyncMock, patch
import httpx
import openai
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.core import evaluation_diagnostics as diag, writing_evaluation_diagnostics as writing
from app.services import openai_service as service
from test_phase16f2_review import feedback, ANSWER
from test_phase16_security import SESSION, USER, IDENTITY, ACTIVE

ROOT=Path(__file__).resolve().parents[2]


def reply(value):
    return NS(choices=[NS(message=NS(content=value if isinstance(value,str) else json.dumps(value)))])


def cases():
    items=[]
    def add(category,edit,answer=ANSWER):
        data=feedback();edit(data);items.append((category,data,answer))
    add('WRITING_SCORE_INVALID',lambda d:d.update(score='70'))
    add('WRITING_TEXT_INVALID',lambda d:d.update(feedback=''))
    add('WRITING_LIST_INVALID',lambda d:d.update(strengths=None))
    add('WRITING_RUBRIC_INVALID',lambda d:d.update(score_breakdown={}))
    add('WRITING_CRITERIA_MISSING',lambda d:d.update(criteria_reviews=[]))
    add('WRITING_CRITERION_INVALID',lambda d:d['criteria_reviews'][0].update(criterion='invalid'))
    add('WRITING_SCORE_MISMATCH',lambda d:d['criteria_reviews'][0].update(score=1))
    add('WRITING_QUOTE_INVALID',lambda d:d['criteria_reviews'][1].update(evidence_from_student_answer='Invented quote.'))
    add('WRITING_CORRECTION_UNGROUNDED',lambda d:d['criteria_reviews'][1].update(correction=None))
    add('WRITING_CORRECTION_WITHOUT_ISSUE',lambda d:d['criteria_reviews'][0].update(correction='Invented correction.'))
    add('WRITING_CORRECTION_RELATION_INVALID',lambda d:d['criteria_reviews'][1].update(correction='I travel to another country.'))
    numeric='I go campus 2 times and study 3 hours.'
    add('WRITING_CORRECTION_FACT_INVALID',lambda d:d['criteria_reviews'][1].update(evidence_from_student_answer=numeric,correction='I go to campus 3 times and study 2 hours.',improved_example='I go to campus 3 times and study 2 hours.'),numeric)
    add('WRITING_CORRECTION_EXPLANATION_INVALID',lambda d:d['criteria_reviews'][1].update(explanation='Keep learning every day.'))
    add('WRITING_IMPROVED_VERSION_CONTENT_CHANGED',lambda d:d.update(improved_version='I visit a mountain.'))
    return items


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    async def run_evaluation(self, outputs, *, answer=ANSWER, enabled=True, speaking=False, function=None):
        snapshots=[];values=iter(outputs)
        async def create(**kwargs):
            snapshots.append(copy.deepcopy(kwargs));value=next(values)
            if isinstance(value,Exception):raise value
            return value if isinstance(value,NS) else reply(value)
        client=NS(chat=NS(completions=NS(create=AsyncMock(side_effect=create))));trace={'stages':[]}
        token=diag._current.set(trace if enabled else None)
        try:
            target=function or service._evaluate_productive
            with patch.dict(target.__globals__,{'_get_client':lambda **_:client}):
                try:result=await target('Describe your morning.',answer,'B1',speaking)
                except Exception as error:result=error
        finally:diag._current.reset(token)
        return result,trace,snapshots

    async def test_success_metadata_and_result(self):
        result,trace,calls=await self.run_evaluation([feedback()])
        self.assertIsInstance(result,service.EvaluationResult);self.assertEqual(result.score,70)
        self.assertEqual(len(calls),1);self.assertEqual(trace['stage'],'WRITING_SUCCESS')
        self.assertEqual(trace['attempts'],[{'number':1,'provider_started':True,'provider_returned':True,'feedback_parsed':True,'category':'WRITING_SUCCESS'}])
        self.assertIn('WRITING_EVALUATION_PROVIDER_RETURNED',trace['stages']);self.assertIn('WRITING_FEEDBACK_PARSE',trace['stages'])

    async def test_all_real_fixed_parser_and_relationship_branches(self):
        for category,data,answer in cases():
            with self.subTest(category=category):
                result,trace,calls=await self.run_evaluation([data,data],answer=answer)
                self.assertIsInstance(result,ValueError);self.assertEqual(str(result),'Could not validate grounded corrective feedback. Please try again.')
                self.assertEqual(len(calls),2)
                for attempt in trace['attempts']:
                    operation_reasons={'WRITING_CORRECTION_RELATION_INVALID':'RECONSTRUCTION','WRITING_CORRECTION_FACT_INVALID':'QUOTE','WRITING_CORRECTION_EXPLANATION_INVALID':'EXPLANATION'}
                    self.assertEqual(attempt['category'],'WRITING_OPERATION_INVALID' if category in operation_reasons else category)
                    if category in operation_reasons:self.assertEqual(attempt['operation_reason'],operation_reasons[category])
                    self.assertTrue(attempt['provider_returned']);self.assertFalse(attempt['feedback_parsed'])

    async def test_bad_quote_then_valid_preserves_original_retry(self):
        bad=feedback();bad['criteria_reviews'][1]['evidence_from_student_answer']='An invented fragment.'
        result,trace,calls=await self.run_evaluation([bad,feedback()])
        self.assertIsInstance(result,service.EvaluationResult);self.assertEqual(len(calls),2)
        self.assertEqual(trace['attempts'][0]['category'],'WRITING_QUOTE_INVALID');self.assertTrue(trace['attempts'][1]['feedback_parsed'])
        from app.services.writing_corrections import CONTRACT
        self.assertIn(CONTRACT,calls[1]['messages'][-1]['content'])
        self.assertTrue(calls[1]['messages'][-1]['content'].endswith('Do not invent issues.'))

    async def test_json_and_structure_failures(self):
        for value,category in [('{','WRITING_PROVIDER_JSON_INVALID'),('[]','WRITING_PROVIDER_STRUCTURE_INVALID'),(NS(choices=[]),'WRITING_PROVIDER_STRUCTURE_INVALID'),(NS(choices=[NS()]),'WRITING_PROVIDER_STRUCTURE_INVALID'),(NS(choices=[NS(message=NS(content={'not':'text'}))]),'WRITING_PROVIDER_STRUCTURE_INVALID')]:
            with self.subTest(category=category):
                result,trace,calls=await self.run_evaluation([value,value])
                self.assertIsInstance(result,ValueError);self.assertEqual(len(calls),2)
                self.assertEqual(trace['attempts'][0]['category'],category)

    async def test_provider_transport_auth_rate_and_other_api_failure(self):
        request=httpx.Request('POST','https://offline.invalid')
        for error,category in [(openai.APIConnectionError(request=request),'WRITING_PROVIDER_TRANSPORT_FAILURE'),(openai.APITimeoutError(request),'WRITING_PROVIDER_TRANSPORT_FAILURE'),(openai.AuthenticationError('private',response=httpx.Response(401,request=request),body=None),'WRITING_PROVIDER_AUTHENTICATION'),(openai.RateLimitError('private',response=httpx.Response(429,request=request),body=None),'WRITING_PROVIDER_RATE_LIMIT'),(openai.APIError('private',request,body=None),'WRITING_PROVIDER_UNAVAILABLE')]:
            result,trace,calls=await self.run_evaluation([error])
            self.assertIsInstance(result,RuntimeError);self.assertEqual(len(calls),1)
            self.assertEqual(trace['attempts'][0]['category'],category);self.assertFalse(trace['attempts'][0]['provider_returned'])

    async def test_privacy_unknown_categories_flags_and_bounded_attempts(self):
        bad=feedback();bad['feedback']='';bad['strengths']=['PRIVATE_PROVIDER_SENTINEL']
        result,trace,_=await self.run_evaluation([bad,bad],answer='PRIVATE_STUDENT_SENTINEL')
        self.assertIsInstance(result,ValueError)
        text=json.dumps(trace)
        for private in ['PRIVATE','Describe your morning.',ANSWER,'exact short student fragment']:
            self.assertNotIn(private,text)
        token=diag._current.set({'stages':[]})
        try:
            for i in [True,99,'PRIVATE',1,2,1,2]:writing.observe(attempt=i,stage='PRIVATE',category='PRIVATE',student_answer='PRIVATE')
            writing.failure(ValueError('PRIVATE_PROVIDER_SENTINEL'))
            self.assertEqual(len(diag._current.get()['attempts']),2);self.assertNotIn('PRIVATE',json.dumps(diag._current.get()))
        finally:diag._current.reset(token)

    async def test_disabled_diagnostics_and_broken_trace_do_not_change_functional_result(self):
        result,trace,calls=await self.run_evaluation([feedback()],enabled=False)
        self.assertEqual(result.score,70);self.assertEqual(trace,{'stages':[]});self.assertEqual(len(calls),1)
        token=diag._current.set(object())
        try:
            # Safe helper calls must also tolerate an unavailable/malformed trace.
            writing.observe(attempt=1,stage='WRITING_EVALUATION_PROVIDER');writing.failure(ValueError('private'))
        finally:diag._current.reset(token)

    async def test_legacy_speaking_mode_emits_no_writing_diagnostics(self):
        result,trace,calls=await self.run_evaluation([feedback()],speaking=True)
        self.assertEqual(result.score,70);self.assertEqual(trace,{'stages':[]});self.assertEqual(len(calls),1)

    async def test_before_after_results_and_provider_settings_match_with_authorized_contract(self):
        module=ModuleType('writing_diag_original');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/writing-diag-before-openai_service.py.txt').read_text(encoding='utf-8'),'before-provider','exec'),module.__dict__)
            bad=feedback();bad['criteria_reviews'][0]['score']=1
            for outputs in [[feedback()],[bad,feedback()],[bad,bad]]:
                old,_,old_calls=await self.run_evaluation(outputs,function=module._evaluate_productive)
                new,_,new_calls=await self.run_evaluation(outputs)
                self.assertEqual(len(old_calls),len(new_calls))
                for old_call,new_call in zip(old_calls,new_calls):
                    self.assertEqual({k:v for k,v in old_call.items() if k!='messages'},
                        dict(model=service.settings.OPENAI_MODEL,response_format={'type':'json_object'},max_tokens=2500,temperature=.3))
                    self.assertEqual({k:v for k,v in new_call.items() if k!='messages'},
                        dict(model='gpt-5.5',response_format={'type':'json_object'},max_completion_tokens=8000,
                             extra_body={'reasoning_effort':'low'},store=False))
                    self.assertEqual(old_call['messages'][1],new_call['messages'][1])
                    if len(new_call['messages'])>2:
                        from app.services.writing_corrections import CONTRACT
                        self.assertIn(CONTRACT,new_call['messages'][-1]['content'])
                    self.assertIn(service.WRITING_TEXT_CONTRACT,new_call['messages'][0]['content'])
                self.assertEqual(asdict(old) if not isinstance(old,Exception) else (type(old).__name__,str(old)),asdict(new) if not isinstance(new,Exception) else (type(new).__name__,str(new)))
        finally:sys.modules.pop(module.__name__,None)


class RouteTests(unittest.TestCase):
    def setUp(self):
        # This fixture represents a pre-envelope pending Writing session.
        legacy=patch('app.services.writing_task.load',return_value=None);legacy.start();self.addCleanup(legacy.stop)
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.client=TestClient(app);self.addCleanup(self.client.close);self.addCleanup(app.dependency_overrides.clear)

    def run_case(self,outputs,*,enabled=True,broken_sink=False):
        traces=[];create=AsyncMock(side_effect=[reply(v) for v in outputs]);client=NS(chat=NS(completions=NS(create=create)))
        row={'id':SESSION,'student_id':USER,'skill':'writing','cefr_level_at_session':'B1','score':None,'answers':{}}
        from writing_saved_review_test_support import commit
        with patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**k:row if table=='practice_sessions' else {'id':'question','question_text':'Describe your morning.'}),patch('app.routes.evaluate.supabase_update_one',side_effect=commit(row)) as update,patch.object(service,'_get_client',return_value=client),patch.object(diag.settings,'GENERATION_DIAGNOSTICS',enabled),patch.object(diag.settings,'APP_ENV','test'),patch.object(diag,'_emit',side_effect=RuntimeError('private sink') if broken_sink else lambda trace:traces.append(copy.deepcopy(trace))):
            result=self.client.post('/api/ai/evaluate',json={'session_id':SESSION,'answer':ANSWER})
        return result,traces,update,create

    def test_two_invalid_keep_422_no_persistence_with_precise_attempts(self):
        bad=feedback();bad['criteria_reviews'][1]['evidence_from_student_answer']='Invented fragment.'
        result,traces,update,create=self.run_case([bad,bad])
        self.assertEqual(result.status_code,422);self.assertEqual(create.await_count,2);update.assert_not_called()
        self.assertEqual(result.json(),{'detail':'Please check the information and try again.'})
        trace=traces[0];self.assertEqual(trace['http_status'],422);self.assertEqual(trace['stage'],'WRITING_FEEDBACK_PARSE')
        for attempt in trace['attempts']:self.assertEqual(attempt['category'],'WRITING_QUOTE_INVALID')
        self.assertNotIn(ANSWER,json.dumps(trace));self.assertNotIn(SESSION,json.dumps(trace));self.assertNotIn(USER,json.dumps(trace))

    def test_route_success_output_and_persistence_unchanged(self):
        result,traces,update,create=self.run_case([feedback()])
        self.assertEqual(result.status_code,200);self.assertEqual(result.json()['score'],70);self.assertEqual(create.await_count,1)
        update.assert_called_once();self.assertEqual(update.call_args.kwargs['data']['writing_text'],ANSWER)
        self.assertEqual(traces[0]['stage'],'WRITING_SUCCESS');self.assertEqual(traces[0]['http_status'],200)

    def test_disabled_and_broken_sink_keep_http_success(self):
        for options in [{'enabled':False},{'broken_sink':True}]:
            result,_,update,create=self.run_case([feedback()],**options)
            self.assertEqual(result.status_code,200);self.assertEqual(create.await_count,1);update.assert_called_once()


class PreservationTests(unittest.TestCase):
    def test_whole_service_ast_identical_after_removing_observation_only(self):
        old=ast.parse((ROOT/'docs/writing-diag-before-openai_service.py.txt').read_text(encoding='utf-8'))
        current=ast.parse(without_writing_contract('backend/app/services/openai_service.py',(ROOT/'backend/app/services/openai_service.py').read_bytes()).decode('utf-8'))
        class RemoveObservation(ast.NodeTransformer):
            def visit_ImportFrom(self,node):
                return None if ast.dump(node)==ast.dump(ast.parse('from app.core import writing_evaluation_diagnostics as writing_diag').body[0]) else node
            def visit_If(self,node):
                if ast.dump(node.test)==ast.dump(ast.parse('not speaking',mode='eval').body) and len(node.body)==1 and not node.orelse and isinstance(node.body[0],ast.Expr):
                    call=node.body[0].value
                    if isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute) and isinstance(call.func.value,ast.Name) and call.func.value.id=='writing_diag':
                        self_test.assertIn(call.func.attr,{'observe','failure','provider_failure'});return None
                return self.generic_visit(node)
            def visit_ExceptHandler(self,node):
                self.generic_visit(node)
                if node.name=='error' and ast.dump(node.type)==ast.dump(ast.parse('(ValueError, TypeError, KeyError, IndexError, AttributeError)',mode='eval').body):node.name=None
                return node
        self_test=self
        self.assertEqual(ast.dump(old),ast.dump(RemoveObservation().visit(current)))

    def test_only_service_and_tiny_new_helper_in_production(self):
        before=json.loads((ROOT/'docs/writing-diag-baseline.json').read_text())
        from writing_morphology_test_support import without_writing_morphology
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(without_writing_morphology(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},{'backend/app/services/openai_service.py','backend/app/core/writing_evaluation_diagnostics.py'})
        from speaking_runtime_identity_test_support import runtime_identity
        from speaking_phase3_test_support import identity_before_phase3
        self.assertEqual(identity_before_phase3(runtime_identity()),json.loads((ROOT/'docs/feedback-invented-identity-expected.json').read_text()))
