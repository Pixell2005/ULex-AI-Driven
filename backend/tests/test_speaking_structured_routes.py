"""Native mock routes: atomic sidecar, authoritative STT and saved projections."""
import copy
import json
import unittest
import httpx
from app.services import speaking_structured_feedback as structured
from app.services import speaking_state as stt
from app.services.learning_review import REVIEW_KEY
from app.services.speaking_saved_review import BINDING_KEY
from speaking_native_test_support import Harness,SESSION,ACTION,USER,MATERIAL
from speaking_structured_test_support import candidate,repeated
from test_speaking_s3 import decision


class StructuredHarness(Harness):
    def __init__(self,level='B1',count=5):
        super().__init__(level);self.stt_text,self.findings=repeated(count)
        self.rejected=[];self.invalid=False

    def respond(self,request):
        if request.url.path.endswith('/chat/completions'):
            packet=json.loads(request.content)
            verifier=packet['response_format']['json_schema']['name']=='ulex_speaking_feedback_verdict'
            role='feedback_verifier' if verifier else 'evaluation';self.calls.append((role,packet))
            if verifier:data=self.rejected.pop(0) if self.rejected else decision('feedback')
            else:
                payload=json.loads(packet['messages'][1]['content'])
                catalog=structured.evidence.Catalog(self.stt_text,tuple(structured.evidence.Span(**r) for r in payload['transcript_evidence']))
                data,_=candidate(self.stt_text,self.findings,catalog)
                if self.invalid:data['correction_report']['items'][0]['context_id']='client-invented'
            return httpx.Response(200,json={'id':'synthetic','object':'chat.completion','created':0,'model':'gpt-5.5',
                'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(data)}}]})
        return super().respond(request)


class RouteTests(unittest.TestCase):
    def start(self,h):
        self.assertEqual(h.generate().status_code,200)
        self.assertEqual(h.stt().status_code,200)

    def test_atomic_save_get_and_recovery_share_all_twenty_findings(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            with self.subTest(level=level),StructuredHarness(level,count=20) as h:
                self.start(h);transcript=h.row['writing_text'];receipt=copy.deepcopy(stt.state(h.row))
                result=h.evaluate();self.assertEqual(result.status_code,200,result.text)
                data=result.json();meta=data['speaking_corrections']
                self.assertEqual(len(meta['items']),20)
                self.assertEqual(h.row['answers'][structured.KEY],meta)
                self.assertEqual(h.row['writing_text'],transcript);self.assertEqual(stt.state(h.row),receipt)
                self.assertEqual(h.completed,1);self.assertEqual(h.row['score'],55)
                before=len(h.calls)
                for again in (h.browser.get('/api/ai/review/'+SESSION),h.evaluate()):
                    self.assertEqual(again.status_code,200,again.text)
                    for key in ('speaking_corrections','review','score','feedback','score_breakdown'):
                        self.assertEqual(again.json()[key],data[key])
                self.assertEqual(len(h.calls),before)
                self.assertEqual(h.snapshot()['calls']['evaluation'],1)
                self.assertEqual(h.snapshot()['calls']['feedback_verifier'],1)
                self.assertTrue(all(c.is_closed() for c in h.sdk))

    def test_client_forged_metadata_and_transcript_are_not_authoritative(self):
        with StructuredHarness(count=5) as h:
            self.start(h);h.row['answers'][structured.KEY]={'forged':'stored before completion'}
            result=h.browser.post('/api/ai/evaluate',json={'session_id':SESSION,
                'transcription_receipt':stt.state(h.row)['receipt'],
                'answers':{structured.KEY:{'forged':True},REVIEW_KEY:{'forged':True}}})
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(len(result.json()['speaking_corrections']['items']),5)
            self.assertNotIn('forged',json.dumps(h.row['answers']))
        with StructuredHarness() as h:
            self.start(h);before=len(h.calls)
            result=h.browser.post('/api/ai/evaluate',json={'session_id':SESSION,'answer':'A different transcript.',
                'transcription_receipt':stt.state(h.row)['receipt']})
            self.assertEqual(result.status_code,409,result.text);self.assertEqual(len(h.calls),before)

    def test_binding_tamper_falls_back_without_changing_saved_score_or_review(self):
        variants=('session_id','owner_id','material_id','level','receipt','transcript_sha256','review_sha256',
                  'action_id','snapshot_sha256','offset','original','id','schema','coverage','strength')
        for variant in variants:
            with self.subTest(variant=variant),StructuredHarness() as h:
                self.start(h);self.assertEqual(h.evaluate().status_code,200)
                meta=h.row['answers'][structured.KEY]
                if variant in meta['binding']:meta['binding'][variant]='wrong'
                elif variant=='offset':meta['items'][0]['end']+=1
                elif variant=='original':meta['items'][0]['original']='Invented quote'
                elif variant=='id':meta['items'][0]['id']='sc_fake'
                elif variant=='schema':meta['timestamp']=1
                elif variant=='strength':meta['strength_evidence']=None
                else:meta['coverage']['returned_count']=19
                original=copy.deepcopy(h.row);before=len(h.calls)
                result=h.browser.get('/api/ai/review/'+SESSION)
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(result.json()['score'],55)
                self.assertIsNone(result.json().get('speaking_corrections'))
                self.assertIn('speaking_corrections_notice',result.json())
                self.assertIsNotNone(result.json()['review'])
                self.assertEqual(h.row,original);self.assertEqual(len(h.calls),before)

    def test_native_pre_sidecar_history_remains_compatible_without_provider(self):
        with StructuredHarness(count=0) as h:
            self.start(h);result=h.evaluate();self.assertEqual(result.status_code,200,result.text)
            h.row['answers'].pop(structured.KEY);before=len(h.calls)
            get=h.browser.get('/api/ai/review/'+SESSION)
            self.assertEqual(get.status_code,200,get.text);self.assertIsNotNone(get.json()['review'])
            self.assertNotIn('speaking_corrections',get.json());self.assertEqual(get.json()['score'],55)
            self.assertEqual(h.evaluate().status_code,200);self.assertEqual(len(h.calls),before)

    def test_invalid_or_rejected_feedback_never_partially_saves(self):
        for mode in ('parse','verifier','write'):
            with self.subTest(mode=mode),StructuredHarness() as h:
                self.start(h);original=copy.deepcopy(h.row)
                if mode=='parse':h.invalid=True
                elif mode=='verifier':h.rejected=[decision('feedback','corrections_real','INVALID_CORRECTION')]*2
                else:h.write_mode='fail'
                result=h.evaluate();self.assertEqual(result.status_code,503 if mode=='write' else 422,result.text)
                self.assertEqual(h.row,original);self.assertEqual(h.completed,0)
                if mode in ('parse', 'verifier'):
                    self.assertEqual(result.json()['detail']['code'], 'speaking_feedback_retryable')
                expected=2 if mode=='parse' else 4 if mode=='verifier' else 2
                actual=h.snapshot()['calls'];self.assertEqual(actual['evaluation']+actual['feedback_verifier'],expected)

    def test_lost_ack_recovers_exact_saved_sidecar(self):
        with StructuredHarness() as h:
            self.start(h);h.write_mode='ack_lost';result=h.evaluate()
            self.assertEqual(result.status_code,200,result.text);self.assertEqual(h.completed,1)
            self.assertEqual(result.json()['speaking_corrections'],h.row['answers'][structured.KEY])
            before=len(h.calls);self.assertEqual(h.evaluate().status_code,200);self.assertEqual(len(h.calls),before)

    def test_foreign_owner_and_stale_receipt_stop_before_provider(self):
        with StructuredHarness() as h:
            self.start(h);before=len(h.calls)
            self.assertEqual(h.evaluate(owner=ACTION).status_code,403)
            self.assertEqual(h.evaluate(receipt=ACTION).status_code,409)
            self.assertEqual(len(h.calls),before);self.assertIsNone(h.row['score'])

    def test_invalid_stt_sidecar_projection_is_safe_and_legacy_none_answers_supported(self):
        self.assertEqual(structured.projection({'answers':None},None,None),{})
        with StructuredHarness() as h:
            self.start(h);h.evaluate()
            row=copy.deepcopy(h.row);row['answers'][stt.KEY]['text_sha256']='bad'
            token={k:row['answers'][structured.KEY]['binding'][k] for k in ('action_id','snapshot_sha256')}
            result=structured.projection(row,row['answers'][REVIEW_KEY],token)
            self.assertIsNone(result['speaking_corrections']);self.assertIn('notice',' '.join(result))
