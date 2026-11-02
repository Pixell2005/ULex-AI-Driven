"""Metadata-only synthetic transports. Never private response fixtures."""
import asyncio,copy,json,unittest
import random
from unittest.mock import patch
import httpx
from app.core import generation_diagnostics as diag
from app.core.config import settings
from test_listening_native_pdf import Harness

class MetadataTests(unittest.TestCase):
    def run_case(self,mode='valid',usage='absent'):
        traces=[]
        with Harness('C2') as h:
            if mode=='script':h.data['script']+=' The result depends on'
            if mode=='mapped':
                for q in h.data['questions']:q['evidence']=q['evidence'].replace(' ','\u00a0')
            if mode in ('verifier','mixed'):h.decision.update(verdict='UNSUPPORTED',cefr_suitable=False,distractors_distinct=False)
            original=h.respond
            def respond(request):
                response=original(request);body=response.json()
                if usage!='absent':body['usage']=usage
                if mode=='incomplete':body.update(status='incomplete',incomplete_details={'reason':'max_output_tokens'})
                if mode=='mixed' and len(h.calls)==2:h.data['questions'][0]['evidence']='ABSENT_SYNTHETIC_EVIDENCE'
                return httpx.Response(200,json=body)
            with patch.object(h,'respond',side_effect=respond),patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):response=h.generate()
            return response,traces[-1] if traces else None,copy.deepcopy(h.calls),copy.deepcopy(h.row)

    def test_provider_usage_presence_and_role_correlation(self):
        for usage,expected in [('absent','ABSENT'),(None,'NULL'),({},'ABSENT'),({'output_tokens':0},'ZERO'),({'output_tokens':True},'INVALID'),({'output_tokens':-1},'INVALID'),({'output_tokens':1000001},'INVALID'),({'output_tokens':83},'VALID')]:
            with self.subTest(usage=usage):
                response,trace,calls,row=self.run_case(usage=usage);self.assertEqual(response.status_code,200)
                record=trace['listening_native'];self.assertEqual(record['version'],2);self.assertEqual(len(record['calls']),2)
                for ordinal,call in enumerate(record['calls'],1):
                    self.assertEqual(call['request_id'],trace['request_id']);self.assertEqual(call['ordinal'],ordinal);self.assertEqual(call['attempt'],1)
                    self.assertEqual(call['usage']['output_tokens']['state'],expected)
                    self.assertEqual(call['configured_max_output_tokens'],7000 if call['role']=='generation' else 3000)

    def test_two_call_script_failure_is_not_provider_failure(self):
        response,trace,calls,row=self.run_case('script')
        self.assertEqual(response.status_code,422);self.assertIsNone(row);self.assertEqual(len(calls),2);self.assertEqual(trace['final_stage'],'SCRIPT_FORMAT')
        for a in trace['listening_native']['attempts']:
            self.assertEqual(a['first_failed_stage'],'SCRIPT_FORMAT');self.assertEqual(a['terminal_outcome'],'REJECTED')
            self.assertEqual(a['top_level_fields_status'],'PASS');self.assertEqual(a['local_validation_status'],'FAIL')
            self.assertEqual(a['script_parser_reason'],'TRAILING_UNTERMINATED_TEXT')

    def test_three_call_pattern_and_evidence_failure(self):
        response,trace,calls,row=self.run_case('mixed')
        self.assertEqual(response.status_code,422);self.assertEqual(len(calls),3);self.assertIsNone(row)
        a,b=trace['listening_native']['attempts'];self.assertEqual(a['first_failed_stage'],'VERIFIER_VERDICT');self.assertEqual(a['verifier_failed_questions'],[])
        self.assertEqual(b['first_failed_stage'],'EVIDENCE');self.assertEqual(b['evidence'][0]['failure_stage'],'EVIDENCE')

    def test_incomplete_envelope_is_not_completed_json_with_incomplete_script(self):
        response,trace,calls,row=self.run_case('incomplete',{'output_tokens':7000,'output_tokens_details':{'reasoning_tokens':50}})
        self.assertEqual(response.status_code,502);self.assertEqual(len(calls),1);self.assertIsNone(row)
        c=trace['listening_native']['calls'][0];self.assertEqual(c['incomplete_reason']['category'],'MAX_OUTPUT_TOKENS')
        self.assertEqual(c['usage']['reasoning_tokens'],{'state':'VALID','value':50})
        self.assertEqual(trace['listening_native']['attempts'][0]['first_failed_stage'],'RESPONSE_ENVELOPE')

    def test_evidence_mapping_and_verifier_contract(self):
        response,trace,_,_=self.run_case('mapped');self.assertEqual(response.status_code,200)
        a=trace['listening_native']['attempts'][0];self.assertTrue(a['script_preserved']);self.assertEqual(a['verifier_contract_status'],'PASS')
        for e in a['evidence']:
            self.assertFalse(e['raw_exact']);self.assertTrue(e['canonical_exact']);self.assertEqual(e['mapping'],'WHITESPACE_ONLY_MAPPED')
        response,trace,_,_=self.run_case('verifier');self.assertEqual(response.status_code,422)
        self.assertEqual(trace['listening_native']['attempts'][0]['verifier_failed_questions'],[])

    def test_final_projection_drops_content_and_enforces_bound(self):
        from app.core import listening_metadata as meta
        _,trace,_,_=self.run_case();record=trace['listening_native'];record['private']='SYNTHETIC_JWT_COOKIE_PDF_SCRIPT';record['attempts'][0]['secret']='SYNTHETIC_QUESTION'
        record['calls'][0]['usage']['output_tokens']={'state':'VALID','value':'SYNTHETIC_PASSWORD'}
        safe=meta.project(record);self.assertNotIn('SYNTHETIC_',json.dumps(safe));self.assertLessEqual(len(json.dumps(safe).encode()),16384)
        with patch.object(meta,'MAX_BYTES',256):
            small=meta.project(record);self.assertTrue(small['overflow']);self.assertLessEqual(len(json.dumps(small).encode()),256)

    def test_disabled_and_sink_failure_preserve_result(self):
        # Hold option randomness constant so only the diagnostic setting differs.
        with patch('app.services.listening_native.random.SystemRandom',side_effect=lambda:random.Random(12345)):
            with patch.object(settings,'GENERATION_DIAGNOSTICS',False):off=self.run_case()
            on=self.run_case();self.assertIsNone(off[1]);self.assertEqual(off[0].json(),on[0].json());self.assertEqual(off[2:],on[2:])
        with Harness() as h,patch.object(diag,'_emit',side_effect=OSError('SYNTHETIC_SECRET')):
            self.assertEqual(h.generate().status_code,200);self.assertEqual(len(h.calls),2)

class SafetyTests(unittest.TestCase):
    def test_sink_projection_filters_injected_private_fields(self):
        from types import SimpleNamespace as NS
        from app.core import listening_metadata as meta
        _,trace,_,_=MetadataTests().run_case()
        trace['listening_native']['calls'][0]['message']='SYNTHETIC_PRIVATE_PROMPT'
        trace['listening_native']['attempts'][0]['script']='SYNTHETIC_PRIVATE_SCRIPT'
        emitted=[]
        with patch.object(diag,'_logger',NS(info=lambda value:emitted.append(value))):diag._emit(trace)
        self.assertTrue(all('SYNTHETIC_PRIVATE' not in value for value in emitted),'Sink leaked a synthetic private field')
        self.assertEqual(json.loads(emitted[0])['listening_native']['version'],2)
        old={'version':1,'attempts':[{'attempt':1,'generator_parse_status':'PASS'}],'total_provider_calls':1,'persistence_reached':False}
        self.assertEqual(meta.project(old)['version'],1);self.assertEqual(meta.project(old)['attempts'][0]['generator_parse_status'],'PASS')

    def test_malformed_usage_and_unknown_reason_do_not_leak(self):
        from app.core import listening_metadata as meta
        from app.core.listening_generation_diagnostics import observe
        trace=diag.Trace();trace.data['skill']='listening';token=diag._current.set(trace)
        try:
            diag.begin_attempt(1);observe('attempt');observe('call',role='generation');meta.begin_call('generation',7000)
            meta.provider_response('generation',{'status':'completed','incomplete_details':{'reason':'SYNTHETIC_BEARER_PASSWORD'},
                'usage':{'input_tokens':1.5,'output_tokens':False,'total_tokens':None,'output_tokens_details':[]},
                'output':'SYNTHETIC_PDF_SCRIPT_RESPONSE','reasoning':'SYNTHETIC_PRIVATE_THOUGHT'})
            c=meta.project(trace.data['listening_native'])['calls'][0]
            self.assertEqual(c['incomplete_reason'],{'state':'VALID','category':'OTHER'})
            self.assertEqual([c['usage'][k]['state'] for k in ('input_tokens','output_tokens','total_tokens','reasoning_tokens')],['INVALID','INVALID','NULL','INVALID'])
            self.assertTrue('SYNTHETIC_' not in json.dumps(c),'Projection leaked private provider fields')
            # More observations do not allocate unbounded call/attempt history.
            for _ in range(9):observe('call',role='generation');meta.begin_call('generation',7000)
            for n in (2,3,4):diag.begin_attempt(n);observe('attempt')
            r=meta.project(trace.data['listening_native'])
            self.assertEqual(len(r['calls']),4);self.assertEqual(len(r['attempts']),2);self.assertTrue(r['overflow'])
            self.assertLessEqual(len(json.dumps(r).encode()),16384)
        finally:diag._current.reset(token)

    def test_per_question_flags_only_follow_actual_false_values(self):
        with Harness('C2') as h:
            h.decision['questions'][2].update(supported=False,audible_answer=False)
            traces=[]
            with patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):self.assertEqual(h.generate().status_code,422)
            a=traces[-1]['listening_native']['attempts'][0]
            self.assertEqual(a['verifier_failed_questions'],[{'ordinal':'Q3','failed':['supported','audible_answer']}])
            self.assertEqual(a['first_failed_stage'],'VERIFIER_VERDICT')
        with Harness('C2') as h:
            h.decision.pop('verdict');traces=[]
            with patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):self.assertEqual(h.generate().status_code,422)
            a=traces[-1]['listening_native']['attempts'][0]
            self.assertEqual(a['verifier_contract_status'],'FAIL');self.assertEqual(a['first_failed_stage'],'VERIFIER_CONTRACT')
            self.assertEqual(a['verifier_failed_questions'],[])

    def test_broken_observer_and_broken_projector_never_change_generation(self):
        from app.core import listening_metadata as meta
        with Harness() as h,patch.object(meta,'_state',side_effect=RuntimeError('SYNTHETIC_PRIVATE_ERROR')):
            self.assertEqual(h.generate().status_code,200);self.assertEqual(len(h.calls),2)
        with Harness() as h,patch.object(meta,'project',side_effect=RuntimeError('SYNTHETIC_PRIVATE_ERROR')):
            self.assertEqual(h.generate().status_code,200);self.assertEqual(len(h.calls),2)


class ConcurrentTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_student_contexts_interleave_without_trace_contamination(self):
        import uuid
        from openai import AsyncOpenAI
        from app.services import listening_native as native
        from test_listening_native_pdf import PDF,candidate,verdict
        clients=[];order=[]
        async def respond(request):
            payload=json.loads(request.content);packet=json.loads(payload['input'][0]['content'][1]['text']);level=packet['level']
            order.append(level);await asyncio.sleep(0)
            data=candidate(level) if payload['text']['format']['name'].endswith('generation_v1') else verdict()
            if 'script' in data:data['objective']='SYNTHETIC_PRIVATE_'+level
            return httpx.Response(200,json={'status':'completed','usage':{'output_tokens':11 if level=='A1' else 22},
                'output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':json.dumps(data)}]}]})
        def construct(**kwargs):
            self.assertEqual(kwargs,{'max_retries':0,'timeout':90.0})
            client=AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
            clients.append(client);return client
        async def student(level):
            trace=diag.Trace();trace.data['skill']='listening';token=diag._current.set(trace)
            try:
                identity={k:str(uuid.uuid4()) for k in ('owner','material','action')}
                result=await native.generate(PDF,level,identity)
                self.assertEqual(len(result.questions),5)
                return copy.deepcopy(trace.data)
            finally:diag._current.reset(token)
        with patch('app.services.openai_service._get_client',side_effect=construct):a,b=await asyncio.gather(student('A1'),student('C2'))
        self.assertNotEqual(a['request_id'],b['request_id']);self.assertEqual(order[:2],['A1','C2'])
        for trace,count in ((a,11),(b,22)):
            calls=trace['listening_native']['calls'];self.assertEqual(len(calls),2)
            self.assertEqual([c['ordinal'] for c in calls],[1,2])
            self.assertTrue(all(c['request_id']==trace['request_id'] and c['usage']['output_tokens']['value']==count for c in calls))
            self.assertTrue('SYNTHETIC_PRIVATE_' not in json.dumps(trace),'Trace contained synthetic private candidate text')
        self.assertIsNone(diag._current.get());self.assertTrue(all(c.is_closed() for c in clients))

    async def test_cancellation_preserves_exception_and_cleans_context(self):
        from openai import AsyncOpenAI
        from app.services import listening_native as native
        from test_listening_native_pdf import PDF,OWNER,MATERIAL,ACTION
        clients=[]
        async def respond(request):raise asyncio.CancelledError()
        def construct(**kwargs):
            client=AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
            clients.append(client);return client
        trace=diag.Trace();trace.data['skill']='listening';token=diag._current.set(trace)
        try:
            with patch('app.services.openai_service._get_client',side_effect=construct):
                with self.assertRaises(asyncio.CancelledError):await native.generate(PDF,'C2',{'owner':OWNER,'material':MATERIAL,'action':ACTION})
            a=trace.data['listening_native']['attempts'][0]
            self.assertEqual(a['terminal_outcome'],'CANCELLED');self.assertEqual(trace.data['listening_native']['total_provider_calls'],1)
            self.assertFalse(trace.data['listening_native']['persistence_reached']);self.assertTrue(all(c.is_closed() for c in clients))
        finally:diag._current.reset(token)
        self.assertIsNone(diag._current.get())

class MiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_middleware_resets_context_after_cancel_even_when_sink_fails(self):
        from types import SimpleNamespace as NS
        from app.core import listening_metadata as meta
        from app.core.listening_generation_diagnostics import observe
        async def cancel(request):
            diag.note(skill='listening');diag.begin_attempt(1);observe('attempt');meta.begin_call('generation',7000)
            meta.cancelled();raise asyncio.CancelledError()
        request=NS(method='POST',url=NS(path='/api/ai/exercise'))
        with patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'APP_ENV','test'), \
             patch.object(diag,'_emit',side_effect=OSError('SYNTHETIC_SECRET')):
            with self.assertRaises(asyncio.CancelledError):await diag.middleware(request,cancel)
        self.assertIsNone(diag._current.get())
