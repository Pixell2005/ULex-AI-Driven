"""Final acceptance with synthetic data: mocks prove contracts, not GPT quality."""
import asyncio
import copy
import json
import unittest
from unittest.mock import patch, AsyncMock

import httpx
from app.core.config import settings
from app.core import generation_diagnostics as diag
from app.services import listening_native as native
from app.services.listening_hybrid import FrozenScript
from test_listening_hybrid import HybridHarness
from test_listening_native_pdf import OWNER,MATERIAL,ACTION,SESSION,PDF,SCRIPT,candidate


def snapshot(data=None):
    return {'version':1,'owner':OWNER,'material':MATERIAL,'action':ACTION,'level':'B1',
            'source':{'kind':'NATIVE_PDF','sha256':native.digest(PDF),'byte_count':len(PDF)},
            **copy.deepcopy(data or candidate())}


def oversized_data():
    # Escaping boundary fixture, deliberately not a claim of academic quality.
    data=candidate()
    def field(prefix,size):return (prefix+' '+('"x"\n'*size))[:size]
    data['objective']=field('Objective',400)
    for i,q in enumerate(data['questions']):
        q['question']=field(f'Question {i}',500)
        q['options']=[field(f'Option {j}',250) for j in range(4)]
        q['explanation']=field('Explanation',800)
        q['option_explanations']=[field(f'Option {j} explanation',400) for j in range(4)]
    return data


class CodecAcceptanceTests(unittest.TestCase):
    def test_joint_path_also_cannot_persist_unreadable_snapshot(self):
        with HybridHarness(hybrid=False) as h:
            h.data=oversized_data()
            self.assertEqual(h.generate().status_code,422)
            self.assertIsNone(h.row)
            self.assertEqual(len(h.calls),4)

    def test_valid_fields_can_exceed_saved_reader_limit_and_must_not_encode(self):
        value=snapshot(oversized_data())
        native.validate(value)
        raw=native.PREFIX+json.dumps(value,ensure_ascii=False,separators=(',',':'))
        self.assertGreater(len(raw),30000)
        with self.assertRaisesRegex(ValueError,'snapshot size'):native.encode(value)
        with self.assertRaisesRegex(ValueError,'snapshot size'):native.decode(raw)

    def test_oversized_candidate_never_reaches_verifier_or_persistence(self):
        traces=[]
        with HybridHarness() as h,patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
            h.data=oversized_data()
            result=h.generate()
            self.assertEqual(result.status_code,422)
            self.assertIsNone(h.row)
            self.assertEqual(len(h.calls),3)
            self.assertFalse(any('verifier' in p['text']['format']['name'] for p in h.calls))
        last=traces[-1]['listening_native']['attempts'][-1]
        self.assertEqual(last['local_validation_rejection_code'],'SNAPSHOT_SIZE_INVALID')
        self.assertEqual(last['first_failed_stage'],'SNAPSHOT_ENCODE')
        self.assertEqual(last['local_validation_status'],'FAIL')

    def test_reader_writer_same_exact_size_boundary(self):
        value=snapshot();encoded=native.encode(value)
        with patch.object(native,'MAX_SNAPSHOT_CHARS',len(encoded)):
            self.assertEqual(native.encode(value),encoded)
            self.assertEqual(native.decode(encoded),value)
        with patch.object(native,'MAX_SNAPSHOT_CHARS',len(encoded)-1):
            with self.assertRaises(ValueError):native.encode(value)
            with self.assertRaises(ValueError):native.decode(encoded)


class SemanticBoundaryTests(unittest.TestCase):
    def test_exact_membership_is_not_answer_support_and_every_level_obeys_veto(self):
        for level in native.LEVELS:
            for mode in ('irrelevant_span','wrong_key','ambiguous','insufficient_script'):
                with self.subTest(level=level,mode=mode),HybridHarness(level) as h:
                    if mode=='irrelevant_span':
                        def changed(value):
                            # A valid scoped reference to one word in the script
                            # is an exact substring, but cannot justify the key.
                            ref=value['questions'][0]['evidence_ref'];ref['end']=ref['start']
                        h.payload_change=changed
                        h.decision['questions'][0]['supported']=False
                    if mode=='wrong_key':
                        h.data['questions'][0]['correct_index']=1
                        h.decision['keys_supported']=False
                    if mode=='ambiguous':
                        h.data['questions'][0]['options'][:2]=['Leaves make food from sunlight.','Sunlight is used by leaves to produce food.']
                        h.decision['distractors_distinct']=False
                    if mode=='insufficient_script':
                        h.data['script']='Plants need water to grow well in the soil. Their roots take the water from the soil.'
                        for q in h.data['questions']:q['evidence']='Plants need water to grow well in the soil.'
                        h.decision.update(audio_answerable=False,no_hidden_obligations=False)
                        if level in ('C1','C2'):h.decision['cefr_suitable']=False
                    result=h.generate()
                    self.assertEqual(result.status_code,422)
                    self.assertIsNone(h.row)
                    self.assertEqual(len(h.calls),3)
                    self.assertIn('verifier',h.calls[-1]['text']['format']['name'])
                    final=json.loads(h.calls[-1]['input'][0]['content'][-1]['text'])['candidate']
                    self.assertIn(final['questions'][0]['evidence'],final['script'])

    def test_ambiguous_evidence_cannot_rewrite_or_join_unheard_words(self):
        frozen=FrozenScript.create('Understand the plants.',SCRIPT)
        tokens=frozen.catalog()
        # A range always includes intermediate text; no arbitrary list of IDs.
        self.assertEqual(frozen.quote({'start':tokens[0]['id'],'end':tokens[5]['id']}),SCRIPT[:tokens[5]['end']])
        for ref in ({'start':tokens[0]['id'],'end':tokens[5]['id'],'skip':[tokens[2]['id']]},
                    {'start':tokens[0]['id'],'end':tokens[5]['id'],'text':'Changed facts.'}):
            with self.assertRaises(ValueError):frozen.quote(ref)


class PersistenceAcceptanceTests(unittest.TestCase):
    def test_ambiguous_persist_ack_recovers_same_action_without_new_generation(self):
        with HybridHarness() as h:
            original=h.rpc;names=[]
            def rpc(name,params):
                names.append(name);result=original(name,params)
                if name=='persist_generated_practice':raise RuntimeError('SYNTHETIC_ACK_LOST')
                return result
            with patch('app.routes.ai.generation_rpc',side_effect=rpc):
                self.assertEqual(h.generate().status_code,502)
                self.assertIsNotNone(h.row)
                self.assertEqual(h.generate().status_code,200)
            self.assertEqual(names.count('persist_generated_practice'),1)
            self.assertEqual(len(h.calls),3)
            with patch.object(settings,'LISTENING_HYBRID_PILOT',False):
                self.assertEqual(h.prepare().status_code,200)
                self.assertEqual(h.evaluate().status_code,200)
                self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).status_code,200)

    def test_atomic_persist_failure_has_no_separate_write_fallback(self):
        with HybridHarness() as h:
            original=h.rpc
            def rpc(name,params):
                if name=='persist_generated_practice':raise RuntimeError('SYNTHETIC_TRANSACTION_ABORT')
                return original(name,params)
            with patch('app.routes.ai.generation_rpc',side_effect=rpc):
                self.assertEqual(h.generate().status_code,502)
            self.assertIsNone(h.row);self.assertFalse(h.rows);self.assertEqual(h.writes,0)
            self.assertEqual(len(h.calls),3)


class CancellationAcceptanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_action_parallel_service_invocations_are_bounded_but_not_coalesced(self):
        from types import SimpleNamespace
        from test_listening_native_pdf import verdict
        phases=[];clients=[]
        def construct(**kwargs):
            client=SimpleNamespace(close=AsyncMock());clients.append(client);return client
        async def request(client,content,role,prompt,packet,schema,*,phase=None):
            phases.append(phase);await asyncio.sleep(0)
            if phase=='SCRIPT':return {k:candidate()[k] for k in ('objective','script')}
            if phase=='FINAL_VERIFIER':return verdict()
            rows=copy.deepcopy(candidate()['questions']);catalog=packet['evidence_catalog']
            for q in rows:
                quote=q.pop('evidence');start=SCRIPT.index(quote);end=start+len(quote)
                ids=[t['id'] for t in catalog if start<=t['start'] and t['end']<=end]
                q['evidence_ref']={'start':ids[0],'end':ids[-1]}
            return {'questions':rows}
        identity={'owner':OWNER,'material':MATERIAL,'action':ACTION}
        with patch.object(settings,'LISTENING_HYBRID_PILOT',True),patch('app.services.openai_service._get_client',side_effect=construct),patch.object(native,'request',side_effect=request):
            a,b=await asyncio.gather(native.generate(PDF,'B1',identity),native.generate(PDF,'B1',identity))
        self.assertEqual(native.decode(a.script),native.decode(b.script))
        self.assertEqual(len(phases),6)
        for phase in ('SCRIPT','QUESTIONS','FINAL_VERIFIER'):self.assertEqual(phases.count(phase),2)
        for client in clients:client.close.assert_awaited_once()

    async def test_cancellation_in_questions_and_verifier_never_returns_a_draft(self):
        from types import SimpleNamespace
        for phase in ('QUESTIONS','FINAL_VERIFIER'):
            closed=AsyncMock();calls=[]
            async def request(client,content,role,prompt,packet,schema,*,phase=None):
                calls.append(phase)
                if phase==target:raise asyncio.CancelledError
                if phase=='SCRIPT':return {k:candidate()[k] for k in ('objective','script')}
                rows=copy.deepcopy(candidate()['questions']);catalog=packet['evidence_catalog']
                for q in rows:
                    quote=q.pop('evidence');start=SCRIPT.index(quote);end=start+len(quote)
                    ids=[t['id'] for t in catalog if start<=t['start'] and t['end']<=end]
                    q['evidence_ref']={'start':ids[0],'end':ids[-1]}
                return {'questions':rows}
            target=phase
            with self.subTest(phase=phase),patch.object(settings,'LISTENING_HYBRID_PILOT',True),patch('app.services.openai_service._get_client',return_value=SimpleNamespace(close=closed)),patch.object(native,'request',side_effect=request):
                with self.assertRaises(asyncio.CancelledError):
                    await native.generate(PDF,'B1',{'owner':OWNER,'material':MATERIAL,'action':ACTION})
            self.assertEqual(calls[-1],phase);closed.assert_awaited_once()
