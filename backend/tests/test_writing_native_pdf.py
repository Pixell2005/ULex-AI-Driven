"""Native PDF contracts through production route + real SDK with denied/mock HTTP.

Synthetic model verdicts test transport/control flow, not PDF comprehension.
"""
import asyncio
import base64
import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
import unittest
from unittest.mock import patch
import httpx
from openai import AsyncOpenAI
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
from app.main import app
from app.core.config import settings
from app.core.auth import get_current_user
from app.core import generation_diagnostics as diag
from app.services import writing_pdf as native, writing_task as task, openai_service as provider
from generation_test_support import safe_rpc, synthetic_claim
from test_phase16_security import IDENTITY, MATERIAL, SESSION


def synthetic_pdf(text='Plants need water and light to grow.'):
    writer = PdfWriter(); page = writer.add_blank_page(width=400, height=400)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    safe=text.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
    stream = DecodedStreamObject(); stream.set_data(('BT /F1 12 Tf 20 200 Td ('+safe+') Tj ET').encode('ascii'))
    page[NameObject('/Contents')] = writer._add_object(stream)
    output = io.BytesIO(); writer.write(output); return output.getvalue()


PDF = synthetic_pdf()
CANDIDATE = {'category': 'SOURCE_DEPENDENT', 'context': 'Plants need water and light to grow.', 'objective': 'Explain what plants need.', 'requirements': ['Describe two things from the material.'],
             'source_summary': 'Plants need water and light to grow.'}
IDENT = dict(owner_id=IDENTITY.user_id, material_id=MATERIAL, action_id=SESSION)


def supported(count=1):
    return dict(verdict='SUPPORTED', reason='SUPPORTED', source_substantive=True, objective_supported=True, summary_supported=True,
        answerable=True, cefr_suitable=True, english_suitable=True, context_supported=True, context_complete=True, student_answerable=True, category_correct=True, word_policy_compatible=True, requirements=[dict(id=f'R{i+1}', verdict='SUPPORTED', student_answerable=True) for i in range(count)])


def route(*, level='B1', candidate=CANDIDATE, verdict=None, invalid=0, wire=None, error=None,
          pdf=PDF, authorized=True, recovery=None, storage_error=False, provider_status=None, production=False):
    calls=[]; traces=[]; clients=[]; prior=dict(app.dependency_overrides)
    def respond(request):
        payload=json.loads(request.content); calls.append(payload)
        assert request.url.path == '/v1/responses'
        if provider_status:
            return httpx.Response(provider_status,json={'error':{'message':'PRIVATE','type':'synthetic','code':'synthetic'}})
        is_verifier=payload['text']['format']['name']=='ulex_writing_pdf_support_v1'
        if error:raise error(request)
        value=(verdict or supported(len(candidate['requirements']))) if is_verifier else candidate
        number=sum(p['text']['format']['name']=='ulex_writing_pdf_task_v1' for p in calls)
        text='bad JSON' if not is_verifier and number<=invalid else json.dumps(value)
        body=wire if wire is not None else {'id':'synthetic', 'status':'completed', 'output':[{'type':'message',
            'role':'assistant','content':[{'type':'output_text','text':text}]}]}
        return httpx.Response(200,json=body)
    def construct(**kwargs):
        c=AsyncOpenAI(**kwargs,base_url='https://synthetic.invalid/v1',http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
        clients.append(c); return c
    def read(table,*args,**kwargs):
        return {'id':MATERIAL,'class_id':'synthetic','file_url':'materials/private/material.pdf'} if table=='materials' else {
            'id':IDENTITY.user_id,'status':'Active','role':'student','cefr_level':level}
    def rpc(name,params):
        return recovery if name=='recover_generated_practice' else safe_rpc(name,params)
    from fastapi import HTTPException
    app.dependency_overrides[get_current_user]=lambda:IDENTITY
    try:
        with patch.object(settings,'APP_ENV','production' if production else 'test'),\
             patch.object(settings,'GENERATION_DIAGNOSTICS',not production),\
             patch.object(settings,'GENERATION_PRODUCTION_DIAGNOSTICS',production),\
             patch.object(settings,'OPENAI_API_KEY','synthetic'),patch.object(settings,'WRITING_GENERATION_MODEL','gpt-5.5'),patch.object(settings,'WRITING_VERIFIER_MODEL','gpt-5.5'),\
             patch.object(diag,'_emit',side_effect=lambda v:traces.append(copy.deepcopy(v))),\
             patch.object(provider,'AsyncOpenAI',side_effect=construct),\
             patch('app.routes.ai.supabase_get_one',side_effect=read),\
             patch('app.routes.ai.require_material_access',side_effect=None if authorized else HTTPException(403,'Denied')),\
             patch('app.routes.ai.load_recent_context',return_value=([],[])),\
             patch('app.routes.ai.generation_rpc',side_effect=rpc) as persisted,\
             synthetic_claim(persisted),\
             patch('app.services.supabase_service.supabase_download_object',side_effect=RuntimeError('PRIVATE') if storage_error else None,return_value=pdf) as download,\
             patch('app.routes.ai.extract_from_private_storage',side_effect=AssertionError('LOCAL_EXTRACTION_FORBIDDEN')),\
             patch('app.services.writing_source.select_writing_source',side_effect=AssertionError('LOCAL_WINDOWS_FORBIDDEN')),TestClient(app) as browser:
            result=browser.post('/api/ai/exercise',json={'material_id':MATERIAL,'action_id':SESSION,'skill':'writing','level':'C2'})
        assert all(c.max_retries==0 and c.timeout==90.0 for c in clients)
        return result,traces[-1] if traces else None,calls,[c for c in persisted.call_args_list if c.args[0]=='persist_generated_practice'],download.call_count
    finally:
        app.dependency_overrides.clear();app.dependency_overrides.update(prior)


class NativePDFTests(unittest.TestCase):
    def test_canonical_route_native_file_strict_schema_and_persistence(self):
        response,trace,calls,saved,downloads=route()
        self.assertEqual((response.status_code,len(calls),len(saved),downloads),(200,2,1,1))
        for packet in calls:
            self.assertEqual(packet['model'],'gpt-5.5');self.assertFalse(packet['store'])
            self.assertEqual(packet['truncation'],'disabled')
            self.assertTrue(packet['text']['format']['strict'])
            file=packet['input'][0]['content'][0]
            self.assertEqual(file['type'],'input_file')
            self.assertEqual(base64.b64decode(file['file_data'].split(',',1)[1]),PDF)
            self.assertEqual(file['filename'],'material.pdf')
            self.assertNotIn('file_url',json.dumps(packet))
        self.assertEqual([c['max_output_tokens'] for c in calls],[4000,3000])
        env=task.decode(saved[0].args[1]['p_instruction'])
        self.assertEqual(env['version'],3);self.assertEqual(env['level'],'B1')
        self.assertEqual(env['source']['sha256'],hashlib.sha256(PDF).hexdigest())
        self.assertNotIn('quote',env['source']);self.assertNotIn('start',env['source'])
        self.assertEqual(response.json()['writing_task'],task.public(env))
        self.assertEqual(task.public(env)['version'],2)
        self.assertEqual(native.evaluation_context(env),
            CANDIDATE['context'])
        safe=json.dumps(trace)
        for private in (base64.b64encode(PDF).decode(),CANDIDATE['source_summary'],CANDIDATE['objective']):self.assertNotIn(private,safe)

    def test_cefr_all_levels_and_one_to_four_requirements(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            for count in (1,2,3,4):
                value={**CANDIDATE,'requirements':[f'Describe supported point {i+1}.' for i in range(count)]}
                response,_,calls,saved,_=route(level=level,candidate=value)
                self.assertEqual((response.status_code,len(calls),len(saved)),(200,2,1))
                self.assertEqual(response.json()['level'],level)
                expected_effort = 'medium' if level == 'C1' else 'low'
                self.assertEqual([c['reasoning']['effort'] for c in calls], [expected_effort] * 2)

    def test_invalid_generator_json_stops_before_verifier(self):
        response, trace, calls, saved, _ = route(invalid=1)
        self.assertEqual((response.status_code, len(calls), len(saved)), (422, 1, 0))
        self.assertEqual(trace['writing_native_pdf']['reason'], 'JSON_INVALID')

    def test_requirement_at_limit_requires_a_sentence_ending_before_verifier(self):
        ending = 'customer-s\u034f'
        unfinished = CANDIDATE['requirements'][0].ljust(native.REQUIREMENT_MAX_CHARS - len(ending)) + ending
        output = io.StringIO()
        with redirect_stdout(output):
            response, _, calls, saved, _ = route(
                level='C1', candidate={**CANDIDATE, 'requirements': [unfinished]}, production=True)
        self.assertEqual((response.status_code, len(calls), len(saved)), (422, 1, 0))
        self.assertIn('aim for at most 150 characters', calls[0]['instructions'])
        self.assertEqual(json.loads(output.getvalue())['reason_code'], native.REQUIREMENT_END_INCOMPLETE)

        complete = ('Explain, using an example from the passage, how water and light support plant growth and how you would '
                    'adapt a watering routine for a plant that receives less sunlight during the colder winter months.')
        self.assertEqual(len(complete), native.REQUIREMENT_MAX_CHARS)
        response, _, calls, saved, _ = route(level='C1', candidate={**CANDIDATE, 'requirements': [complete]})
        self.assertEqual((response.status_code, len(calls), len(saved)), (200, 2, 1))
        self.assertEqual(response.json()['writing_task']['requirements'][0]['text'], complete)

    def test_cefr_rejection_stays_fail_closed_for_every_level(self):
        for level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2'):
            for decision in ({**supported(), 'verdict':'UNSUPPORTED', 'reason':'CEFR_MISMATCH'},
                             {**supported(), 'cefr_suitable':False}):
                with self.subTest(level=level, decision=decision['verdict']):
                    response,_,calls,saved,_=route(level=level, verdict=decision)
                    self.assertEqual((response.status_code,len(calls),len(saved)),(422,2,0))
                    packets = [json.loads(call['input'][0]['content'][1]['text']) for call in calls]
                    for packet in packets:
                        self.assertEqual(packet['cefr'], level)
                        self.assertEqual(packet['level_rule'], packet['pedagogy']['cognitive_demand'])
                    self.assertEqual(packets[0]['level_rule'], packets[1]['level_rule'])

    def test_production_cefr_rejection_emits_only_safe_failed_checks_and_indexes(self):
        output = io.StringIO()
        decision = {**supported(), 'verdict':'UNSUPPORTED', 'reason':'CEFR_MISMATCH', 'cefr_suitable':False,
                    'requirements':[{'id':'R1', 'verdict':'UNSUPPORTED', 'student_answerable':True}]}
        with redirect_stdout(output):
            response,trace,calls,saved,_=route(level='B2', verdict=decision, production=True)
        self.assertEqual((response.status_code,trace,len(calls),len(saved)),(422,None,2,0))
        line, = output.getvalue().splitlines()
        entry = json.loads(line)
        self.assertEqual(entry['event'], 'ulex_generation_invalid')
        self.assertEqual(entry['reason_code'], 'CEFR_MISMATCH')
        self.assertEqual(entry['failed_checks'], ['cefr_suitable'])
        self.assertEqual(entry['failed_requirement_indexes'], [1])
        self.assertNotIn(CANDIDATE['objective'], line)
        self.assertNotIn(IDENTITY.user_id, line)

    def test_production_writing_projection_bounds_and_types(self):
        trace = diag.Trace()
        trace.note({'skill':'writing', 'cefr':'B2'})
        record = trace.data['writing_native_pdf'] = {
            'failed_checks':['PRIVATE_PDF', 'cefr_suitable', 'cefr_suitable', {}, *([None] * 7), 'answerable'],
            'failed_requirement_indexes':[True, 'PRIVATE_INDEX', 4, 4, 1],
        }
        summary = diag._production_summary(trace, '')
        self.assertEqual(summary['failed_checks'], ['cefr_suitable'])
        self.assertEqual(summary['failed_requirement_indexes'], [4])
        self.assertNotIn('PRIVATE_', json.dumps(summary))
        record.clear()
        summary = diag._production_summary(trace, '')
        self.assertIsNone(summary['failed_checks'])
        self.assertIsNone(summary['failed_requirement_indexes'])

    def test_unsupported_uncertain_and_contradictory_flags_never_persist(self):
        for change in ({'verdict':'UNSUPPORTED','reason':'OBJECTIVE_UNSUPPORTED'},
                       {'verdict':'UNCERTAIN','reason':'UNCERTAIN'}, {'summary_supported':False},
                       {'source_substantive':False}, {'english_suitable':False},
                       {'requirements':[{'id':'R1','verdict':'UNSUPPORTED'}]}):
            response,trace,calls,saved,_=route(verdict={**supported(),**change})
            self.assertEqual((response.status_code,len(calls),len(saved)),(422,2,0));self.assertFalse(trace['persistence_reached'])

    def test_malformed_verdict_never_persists(self):
        for change in ({'requirements':[]},{'requirements':[{'id':'R2','verdict':'SUPPORTED'}]},
                       {'summary_supported':1},{'reason':'INVENTED'}):
            response,_,calls,saved,_=route(verdict={**supported(),**change})
            self.assertEqual((response.status_code,len(calls),len(saved)),(422,2,0))

    def test_refusal_and_incomplete_are_not_retried(self):
        for wire in ({'status':'incomplete','output':[]}, {'status':'completed','output':[{'type':'message',
            'role':'assistant','content':[{'type':'refusal','refusal':'synthetic'}]}]}):
            response,_,calls,saved,_=route(wire=wire)
            self.assertEqual((response.status_code,len(calls),len(saved)),(502,1,0))

    def test_timeout_has_no_sdk_or_application_retry(self):
        response,_,calls,saved,_=route(error=lambda r:httpx.ReadTimeout('PRIVATE',request=r))
        self.assertEqual((response.status_code,len(calls),len(saved)),(502,1,0))
        self.assertNotIn('PRIVATE',response.text)

    def test_schema_http_quota_and_server_errors_do_not_switch_models_or_retry(self):
        for status in (400,401,429,500):
            response,_,calls,saved,_=route(provider_status=status)
            self.assertEqual((response.status_code,len(calls),len(saved)),(502,1,0))
            self.assertEqual(calls[0]['model'],'gpt-5.5')
            self.assertNotIn('PRIVATE',response.text)

    def test_authorization_precedes_storage_and_sdk(self):
        response,_,calls,saved,downloads=route(authorized=False)
        self.assertEqual((response.status_code,len(calls),len(saved),downloads),(403,0,0,0))

    def test_bad_pdf_and_over_twenty_mb_rejected_before_provider(self):
        for content in (b'',b'not PDF',b'%PDF-'+b'x'*native.MAX_BYTES):
            response,_,calls,saved,_=route(pdf=content)
            self.assertEqual((response.status_code,len(calls),len(saved)),(422,0,0))

    def test_storage_failure_is_safe_and_does_not_dispatch(self):
        response,_,calls,saved,_=route(storage_error=True)
        self.assertEqual((response.status_code,len(calls),len(saved)),(502,0,0));self.assertNotIn('PRIVATE',response.text)

    def test_existing_action_recovery_avoids_download_and_provider(self):
        first,_,_,saved,_=route()
        durable=safe_rpc('persist_generated_practice',saved[0].args[1])
        response,_,calls,saved,downloads=route(recovery=durable)
        self.assertEqual((response.status_code,len(calls),len(saved),downloads),(200,0,0,0))
        self.assertEqual(response.json(),first.json())

    def test_v2_fingerprint_and_prefix_are_strict(self):
        env=native.candidate(CANDIDATE,PDF,'B1',IDENT)
        self.assertEqual(task.decode(task.encode(env)),env)
        for key,value in (('byte_count',True),('sha256','x'*64),('verification','EXACT_QUOTE_VERIFIED')):
            changed=copy.deepcopy(env);changed['source'][key]=value
            with self.assertRaises(ValueError):task.validate(changed)
        with self.assertRaises(ValueError):task.decode(task.PREFIX+task.encode(env).split(':',1)[1])
        with self.assertRaises(ValueError):native.fetch('private/document.txt')

    def test_no_duplicate_fields_or_duplicate_requirements(self):
        with self.assertRaises(ValueError):native.decode('{"a":1,"a":2}')
        with self.assertRaises(ValueError):native.candidate({**CANDIDATE,'requirements':['Same','SAME']},PDF,'B1',IDENT)

    def test_twenty_mb_boundary_does_not_extract(self):
        self.assertEqual(len(native.validate_pdf(b'%PDF-'+b'x'*(native.MAX_BYTES-5))),native.MAX_BYTES)

    def test_sdk_debug_logging_does_not_capture_pdf_or_model_output(self):
        import logging
        logger=logging.getLogger('openai._base_client');level=logger.level
        captured=io.StringIO();handler=logging.StreamHandler(captured)
        logger.addHandler(handler);logger.setLevel(logging.DEBUG)
        try:
            response,_,_,_,_=route()
            self.assertEqual(response.status_code,200)
            logger.debug('UNRELATED_LOGGING_STILL_ENABLED')
            value=captured.getvalue()
            self.assertIn('UNRELATED_LOGGING_STILL_ENABLED',value)
            for private in (base64.b64encode(PDF).decode(),CANDIDATE['source_summary'],'file_data','Request options'):
                self.assertNotIn(private,value)
        finally:
            logger.removeHandler(handler);logger.setLevel(level)


class NativePreservationTests(unittest.TestCase):
    def test_approved_exact_delta_and_unknown_edits(self):
        # Rebase obsolete task-scope snapshots onto the approved checkpoint.
        # Full production inventory, exact deltas and mutation controls remain.
        from validator_hardening_preservation_support import assert_checkpoint_preserved
        assert_checkpoint_preserved(self)

    def test_native_unknown_file_digest_not_hidden(self):
        import writing_native_pdf_preservation_support as support
        name=next(iter(support.ADDED))
        self.assertNotIn(name,support.inventory_before_native(support.ADDED))
        self.assertEqual(support.inventory_before_native({name:'0'*64}),{name:'0'*64})


class NativeReviewIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_task_evaluation_commit_trusted_get_and_completed_recovery(self):
        from test_writing_saved_review import SavedReviewTests, fixtures, REVIEW_KEY
        from app.services import writing_ai_first
        h=SavedReviewTests()
        await h.asyncSetUp()
        try:
            answer='Plants need water and light to grow well. I can put a small plant near a window and water it regularly in my imagined garden.'
            sid,old=h.make('native-pdf-review',answer=answer,complete=False)
            env=native.candidate(CANDIDATE,PDF,'B1',{key:old[key] for key in ('owner_id','material_id','action_id')})
            h.envs[env['action_id']]=env
            h.questions[sid]['question_text']=env['question']
            h.actions[sid][0]['safe_response'].update(question=env['question'],instruction=task.encode(env))
            post=await h.post(sid,answer)
            self.assertEqual(post.status_code,200,post.text)
            result=post.json();self.assertTrue(writing_ai_first.valid_saved(result['review']))
            self.assertEqual(result['review']['task'],task.public(env))
            self.assertEqual((h.provider_calls,h.writes),(1,1))
            self.assertEqual(h.rows[sid]['writing_text'],answer)
            self.assertEqual(h.rows[sid]['answers'][REVIEW_KEY],result['review'])
            self.assertEqual((await h.get(sid)).json()['review'],result['review'])
            self.assertEqual((await h.post(sid,answer)).json()['review'],result['review'])
            self.assertEqual((h.provider_calls,h.writes),(1,1))
        finally:
            await h.asyncTearDown()
            # Harness is reused inside this running IsolatedAsyncioTestCase;
            # its registered cleanups are synchronous patch stoppers.
            while h._cleanups:
                function,args,kwargs=h._cleanups.pop()
                function(*args,**kwargs)
