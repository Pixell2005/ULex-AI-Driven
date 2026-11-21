"""Offline hybrid pilot: synthetic source, shared old/new provider fixtures only."""
import copy
import asyncio
import json
import unittest
from unittest.mock import patch, AsyncMock

import httpx
from app.core.config import settings
from app.core import generation_diagnostics as diag
from app.services import listening_native as native
from test_listening_native_pdf import Harness, SCRIPT, SESSION, OTHER


def semantic_snapshot(value):
    """Compare old/Hybrid meaning while permitting legacy option permutation."""
    value=copy.deepcopy(value)
    for q in value['questions']:
        key=q['options'][q['correct_index']]
        pairs=sorted(zip(q['options'],q['option_explanations']))
        q['options']=[p[0] for p in pairs]
        q['option_explanations']=[p[1] for p in pairs]
        q['correct_index']=q['options'].index(key)
    return value


class HybridHarness(Harness):
    def __init__(self, level='B1', hybrid=True):
        super().__init__(level)
        self.hybrid=hybrid
        self.script_failures=0
        self.question_failures=0
        self.reference_failure=None
        self.payload_change=None

    def __enter__(self):
        gate=patch.object(settings,'LISTENING_HYBRID_PILOT',self.hybrid,create=True)
        gate.start()
        try:
            super().__enter__()
        except BaseException:
            gate.stop()
            raise
        self.stack.callback(gate.stop)
        return self

    def respond(self, request):
        packet=json.loads(request.content)
        name=packet.get('text',{}).get('format',{}).get('name','')
        if 'hybrid' not in name:
            return super().respond(request)
        self.calls.append(packet)
        if self.fail:
            return httpx.Response(400,json={'error':{'message':'PRIVATE_ERROR'}})
        if name.endswith('script_v1'):
            value={k:self.data[k] for k in ('objective','script')}
            if self.script_failures:
                self.script_failures-=1
                value['script']+=' The result depends on'
        else:
            payload=json.loads(packet['input'][0]['content'][-1]['text'])
            catalog=payload['evidence_catalog']
            value={'questions':copy.deepcopy(self.data['questions'])}
            for q in value['questions']:
                quote=q.pop('evidence')
                start=self.data['script'].index(quote)
                end=start+len(quote)
                # Find references through the public catalog; no provider creates offsets.
                tokens=[x for x in catalog if start<=x['start'] and x['end']<=end]
                q['evidence_ref']={'start':tokens[0]['id'],'end':tokens[-1]['id']}
            if self.question_failures:
                self.question_failures-=1
                value['questions'][0]['options'][1]=value['questions'][0]['options'][0]
            if self.reference_failure:
                value['questions'][0]['evidence_ref']['start']=self.reference_failure
            if self.payload_change:
                self.payload_change(value)
        return httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant',
            'content':[{'type':'output_text','text':json.dumps(value)}]}]})


class HybridTests(unittest.TestCase):
    def test_representative_sources_all_levels_narration_dialogue_and_semantic_negatives(self):
        from test_cefr_native_generation_matrix import objective
        from test_writing_native_pdf import synthetic_pdf
        from fixtures.cefr_native_materials import SOURCES
        for level in native.LEVELS:
            for topic in ('routine','pilot'):
                for dialogue in (False,True):
                    data,decision=objective(topic,level,False)
                    if dialogue:data['script']='Mary: '+data['script']
                    finals=[]
                    for enabled in (False,True):
                        with self.subTest(level=level,topic=topic,dialogue=dialogue,hybrid=enabled),HybridHarness(level,enabled) as h:
                            h.data=copy.deepcopy(data);h.decision=copy.deepcopy(decision)
                            with patch('app.services.supabase_service.supabase_download_object',return_value=synthetic_pdf(SOURCES[topic])):
                                result=h.generate()
                            self.assertEqual(result.status_code,200,result.text)
                            finals.append(native.decode(h.rows[0]['reading_passage']))
                            self.assertEqual(len(h.calls),3 if enabled else 2)
                    self.assertEqual(*(semantic_snapshot(v) for v in finals))
            # An explicit oracle veto checks enforcement, not whether a real
            # model would make the same decision about academic quality.
            for flag in ('cefr_suitable','pdf_support','audio_answerable','keys_supported','distractors_distinct'):
                with self.subTest(level=level,flag=flag),HybridHarness(level) as h:
                    h.decision[flag]=False
                    self.assertEqual(h.generate().status_code,422)
                    self.assertIsNone(h.row);self.assertEqual(len(h.calls),3)

    def test_default_off_and_old_vs_hybrid_same_final_contract(self):
        self.assertFalse(settings.LISTENING_HYBRID_PILOT)
        for level in native.LEVELS:
            snapshots=[]
            for enabled in (False,True):
                with self.subTest(level=level,hybrid=enabled),HybridHarness(level,enabled) as h:
                    result=h.generate();self.assertEqual(result.status_code,200,result.text)
                    self.assertEqual(len(h.calls),3 if enabled else 2)
                    snapshots.append(native.decode(h.rows[0]['reading_passage']))
                    self.assertNotIn(SCRIPT,result.text);self.assertNotIn('correct_index',result.text)
                    self.assertEqual(h.generate().status_code,200)
                    self.assertEqual(len(h.calls),3 if enabled else 2)
            self.assertEqual(*(semantic_snapshot(v) for v in snapshots))

    def test_old_hybrid_failure_comparison_uses_identical_candidates_and_vetoes(self):
        for case,old_calls,new_calls in (('script',2,2),('options',2,3),('unsupported',4,3)):
            for enabled in (False,True):
                with self.subTest(case=case,hybrid=enabled),HybridHarness('C2',enabled) as h:
                    if case=='script':h.data['script']+=' The result depends on'
                    if case=='options':h.data['questions'][0]['options'][1]=h.data['questions'][0]['options'][0]
                    if case=='unsupported':h.decision.update(verdict='UNSUPPORTED',cefr_suitable=False)
                    self.assertEqual(h.generate().status_code,422)
                    self.assertIsNone(h.row)
                    self.assertEqual(len(h.calls),new_calls if enabled else old_calls)

    def test_budgeted_local_repairs_and_no_retry_after_verifier_veto(self):
        for scripts,questions,status,count in ((0,0,200,3),(1,0,200,4),(0,1,200,4),
                                             (2,0,422,2),(1,1,422,3),(0,2,422,3)):
            with self.subTest(scripts=scripts,questions=questions),HybridHarness() as h:
                h.script_failures=scripts;h.question_failures=questions
                self.assertEqual(h.generate().status_code,status)
                self.assertEqual(len(h.calls),count)
                self.assertEqual(h.row is not None,status==200)
                self.assertLessEqual(sum(x['max_output_tokens'] for x in h.calls),15000)
        for change in ({'verdict':'UNSUPPORTED'},{'verdict':'UNCERTAIN'},{'cefr_suitable':False},
                       {'distractors_distinct':False},{'pdf_support':False},{'questions':[]}):
            with self.subTest(change=change),HybridHarness() as h:
                h.decision.update(change)
                self.assertEqual(h.generate().status_code,422)
                self.assertEqual(len(h.calls),3);self.assertIsNone(h.row)

    def test_frozen_script_text_only_questions_and_final_pdf_verifier(self):
        with HybridHarness('C2') as h:
            self.assertEqual(h.generate().status_code,200)
            script,questions,verifier=h.calls
            self.assertEqual(script['input'][0]['content'][0]['file_data'],verifier['input'][0]['content'][0]['file_data'])
            self.assertEqual([p['type'] for p in questions['input'][0]['content']],['input_text'])
            packet=json.loads(questions['input'][0]['content'][0]['text'])
            self.assertEqual(packet['script'],SCRIPT)
            final=json.loads(verifier['input'][0]['content'][-1]['text'])['candidate']
            self.assertEqual(final['script'],SCRIPT)
            self.assertEqual(final['questions'],h.data['questions'])
            for call in h.calls:
                self.assertEqual(call['model'],'gpt-5.5');self.assertFalse(call['store'])
                self.assertEqual(call['truncation'],'disabled')
            self.assertEqual([p['max_output_tokens'] for p in h.calls],[2000,5000,3000])
            self.assertEqual(h.options[0]['max_retries'],0)

    def test_adaptive_types_only_in_hybrid_and_saved_history(self):
        for hybrid in (False,True):
            with self.subTest(hybrid=hybrid),HybridHarness('C2',hybrid) as h:
                for q in h.data['questions']:q['type']='interpretation'
                result=h.generate()
                self.assertEqual(result.status_code,200 if hybrid else 422)
                if hybrid:
                    # Disabling the pilot must never make saved adaptive tasks unreadable.
                    with patch.object(settings,'LISTENING_HYBRID_PILOT',False):
                        self.assertEqual(h.prepare().status_code,200)
                        self.assertEqual(h.evaluate().status_code,200)
                        self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json()['score'],100)

    def test_reference_tampering_and_schema_mutation_fail_closed(self):
        changes=[lambda v:v['questions'][0].update(evidence_ref={'start':'foreign','end':'foreign'}),
                 lambda v:v.update(script=SCRIPT+' Hidden change.'),
                 lambda v:v['questions'][0].update(correct_index=True),
                 lambda v:v['questions'][0].update(type='unlisted'),
                 lambda v:v['questions'][0].update(evidence='Invented quote.'),
                 lambda v:v['questions'][0].update(options=['same']*4)]
        for change in changes:
            with self.subTest(change=change),HybridHarness() as h:
                h.payload_change=change
                self.assertEqual(h.generate().status_code,422)
                self.assertIsNone(h.row)
                self.assertEqual(len(h.calls),3)
                self.assertFalse(any('verifier' in p['text']['format']['name'] for p in h.calls))

    def test_audio_security_evaluation_and_saved_review_no_extra_generation(self):
        from app.services.listening_audio import generate_listening_audio,decode_mp3
        with HybridHarness('C2') as h:
            h.audio.side_effect=generate_listening_audio
            self.assertEqual(h.generate().status_code,200)
            self.assertEqual(h.evaluate().status_code,422)
            self.assertEqual(h.prepare(OTHER).status_code,403)
            audio=h.prepare();self.assertEqual(audio.status_code,200);self.assertTrue(decode_mp3(audio.content))
            self.assertEqual(' '.join(x['input'] for x in h.tts_calls).split(),SCRIPT.split())
            self.assertEqual(h.evaluate(owner=OTHER).status_code,403)
            result=h.evaluate();self.assertEqual(result.status_code,200)
            self.assertEqual(result.json()['review']['transcript'],SCRIPT)
            self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json(),result.json())
            self.assertEqual(len(h.calls),3)

    def test_safe_phase_diagnostics_and_provider_failure(self):
        traces=[]
        with HybridHarness() as h,patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
            self.assertEqual(h.generate().status_code,200)
        trace=traces[-1]['listening_native']
        self.assertEqual([c['phase'] for c in trace['calls']],['SCRIPT','QUESTIONS','FINAL_VERIFIER'])
        self.assertNotIn(SCRIPT,json.dumps(trace));self.assertNotIn('evidence_catalog',json.dumps(trace))
        for case,code in (('reference','EVIDENCE_REFERENCE_INVALID'),('verifier_schema','VERIFIER_SCHEMA_INVALID'),('veto','VERIFIER_REJECTED')):
            traces=[]
            with self.subTest(case=case),HybridHarness() as h,patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
                if case=='reference':h.reference_failure='FOREIGN_REFERENCE'
                if case=='verifier_schema':h.decision['questions']=[]
                if case=='veto':h.decision['verdict']='UNCERTAIN'
                self.assertEqual(h.generate().status_code,422)
                self.assertEqual(len(h.calls),3);self.assertIsNone(h.row)
            self.assertEqual(traces[-1]['listening_native']['attempts'][-1]['local_validation_rejection_code'],code)
        with HybridHarness() as h:
            h.fail=True;self.assertEqual(h.generate().status_code,502)
            self.assertEqual(len(h.calls),1);self.assertIsNone(h.row)

    def test_authorization_precedes_any_provider_or_pdf_access(self):
        for failure in ('inactive','enrollment','unauthorized_teacher','unknown_role'):
            with self.subTest(failure=failure),HybridHarness() as h:
                original=h.read
                def read(table,filters,columns='*'):
                    if table=='classes':return None
                    result=original(table,filters,columns)
                    if table=='profiles' and failure=='inactive':result['status']='Inactive'
                    if table=='profiles' and failure=='unauthorized_teacher':result['role']='teacher'
                    if table=='profiles' and failure=='unknown_role':result['role']='unknown'
                    if table=='class_students' and failure=='enrollment':return None
                    return result
                with patch('app.core.authorization.supabase_get_one',side_effect=read),patch('app.routes.ai.supabase_get_one',side_effect=read):
                    result=h.generate()
                self.assertEqual(result.status_code,403)
                self.assertFalse(h.calls);self.assertEqual(h.downloads,0);self.assertIsNone(h.row)

    def test_provider_incomplete_at_each_stage_stops_without_partial_persistence(self):
        for index in (1,2,3):
            with self.subTest(index=index),HybridHarness() as h:
                original=h.respond
                def respond(request):
                    response=original(request)
                    if len(h.calls)==index:
                        return httpx.Response(200,json={'status':'incomplete','incomplete_details':{'reason':'max_output_tokens'},'output':[]})
                    return response
                with patch.object(h,'respond',side_effect=respond):
                    self.assertEqual(h.generate().status_code,502)
                self.assertEqual(len(h.calls),index);self.assertIsNone(h.row)

    def test_sink_disabled_or_failed_never_changes_hybrid_result(self):
        snapshots=[]
        for diagnostics in (True,False):
            with HybridHarness() as h,patch.object(settings,'GENERATION_DIAGNOSTICS',diagnostics),patch.object(diag,'_emit',side_effect=OSError('PRIVATE_SINK_ERROR')):
                result=h.generate();self.assertEqual(result.status_code,200)
                snapshots.append(native.decode(h.rows[0]['reading_passage']))
                self.assertEqual(len(h.calls),3)
        self.assertEqual(*snapshots)

    def test_optional_shape_observer_cannot_reject_a_valid_script(self):
        with HybridHarness() as h,patch('app.services.listening_hybrid.script_shape',side_effect=RuntimeError('PRIVATE_OBSERVER_FAILURE')):
            self.assertEqual(h.generate().status_code,200)
            self.assertEqual(len(h.calls),3)


class SpanTests(unittest.TestCase):
    def test_exact_spans_reject_cross_scope_reversed_label_and_oversized(self):
        from app.services.listening_hybrid import FrozenScript
        a=FrozenScript.create('A supported objective.',SCRIPT)
        b=FrozenScript.create('A supported objective.',SCRIPT)
        catalog=a.catalog()
        self.assertEqual(a.quote({'start':catalog[0]['id'],'end':catalog[-1]['id']}),SCRIPT)
        for ref in ({'start':b.catalog()[0]['id'],'end':catalog[-1]['id']},
                    {'start':catalog[-1]['id'],'end':catalog[0]['id']},
                    {'start':True,'end':catalog[-1]['id']}):
            with self.assertRaises(ValueError):a.quote(ref)
        dialogue='Mary: '+SCRIPT+'\nTom: The plants need water because their roots take it from the soil.'
        d=FrozenScript.create('Understand the plants.',dialogue);c=d.catalog()
        self.assertFalse(any(x['text']=='Mary:' for x in c))
        with self.assertRaises(ValueError):d.quote({'start':c[0]['id'],'end':c[-1]['id']})
        long=FrozenScript.create('Understand the plants.',(SCRIPT+' ')*8);c=long.catalog()
        with self.assertRaises(ValueError):long.quote({'start':c[0]['id'],'end':c[-1]['id']})

    def test_valid_format_variations_and_invalid_scripts(self):
        from app.services.listening_hybrid import FrozenScript
        from test_listening_sentence_boundaries import SCRIPTS
        for script in SCRIPTS.values():
            with self.subTest(script=script):
                frozen=FrozenScript.create('Understand this report.',script)
                self.assertEqual(frozen.script,script)
                for token in frozen.catalog():self.assertEqual(script[token['start']:token['end']],token['text'])
        for script in (SCRIPT+' The result depends on',SCRIPT[:-1],SCRIPT+'\n\nPending text',
                       'teacher_1: '+SCRIPT,SCRIPT+'\x00',SCRIPT*20):
            with self.subTest(script=script),self.assertRaises(ValueError):
                FrozenScript.create('Understand this report.',script)


class IsolationTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancellation_closes_client_without_returning_partial_exercise(self):
        from types import SimpleNamespace
        from test_listening_native_pdf import PDF,OWNER,MATERIAL,ACTION
        client=SimpleNamespace(close=AsyncMock())
        with patch.object(settings,'LISTENING_HYBRID_PILOT',True),patch('app.services.openai_service._get_client',return_value=client),patch.object(native,'request',side_effect=asyncio.CancelledError):
            with self.assertRaises(asyncio.CancelledError):
                await native.generate(PDF,'C2',{'owner':OWNER,'material':MATERIAL,'action':ACTION})
        client.close.assert_awaited_once()

    async def test_two_requests_have_independent_frozen_catalogs_calls_and_owners(self):
        import uuid
        from openai import AsyncOpenAI
        from test_listening_native_pdf import PDF,candidate,verdict
        from app.core import listening_metadata as metadata
        clients=[];scopes=[]
        async def respond(request):
            p=json.loads(request.content);name=p['text']['format']['name']
            packet=json.loads(p['input'][0]['content'][-1]['text']);data=candidate(packet['level'])
            await asyncio.sleep(0)
            if name.endswith('script_v1'):
                value={k:data[k] for k in ('objective','script')}
            elif name.endswith('questions_v1'):
                catalog=packet['evidence_catalog'];scopes.append({x['id'] for x in catalog})
                value={'questions':data['questions']}
                for q in value['questions']:
                    quote=q.pop('evidence');start=SCRIPT.index(quote);end=start+len(quote)
                    ids=[x['id'] for x in catalog if start<=x['start'] and x['end']<=end]
                    q['evidence_ref']={'start':ids[0],'end':ids[-1]}
            else:value=verdict()
            return httpx.Response(200,json={'status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':json.dumps(value)}]}]})
        def construct(**kwargs):
            self.assertEqual(kwargs,{'max_retries':0,'timeout':90.0})
            client=AsyncOpenAI(api_key='offline-placeholder',base_url='https://offline.invalid/v1',max_retries=0,
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
            clients.append(client);return client
        async def student(level):
            trace=diag.Trace();trace.data['skill']='listening';token=diag._current.set(trace)
            owner=str(uuid.uuid4())
            try:
                result=await native.generate(PDF,level,{'owner':owner,'material':str(uuid.uuid4()),'action':str(uuid.uuid4())})
                value=native.decode(result.script)
                self.assertEqual(value['owner'],owner);self.assertEqual(value['level'],level)
                record=metadata.project(trace.data['listening_native'])
                self.assertEqual([c['phase'] for c in record['calls']],['SCRIPT','QUESTIONS','FINAL_VERIFIER'])
                self.assertEqual(record['total_provider_calls'],3)
                return value
            finally:diag._current.reset(token)
        with patch.object(settings,'LISTENING_HYBRID_PILOT',True),patch('app.services.openai_service._get_client',side_effect=construct):
            a,b=await asyncio.gather(student('A1'),student('C2'))
        self.assertNotEqual(a['owner'],b['owner']);self.assertTrue(scopes[0].isdisjoint(scopes[1]))
        self.assertTrue(all(c.is_closed() for c in clients))
