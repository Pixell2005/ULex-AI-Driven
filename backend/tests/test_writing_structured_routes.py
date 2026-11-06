"""Real evaluate/review routes with in-memory persistence and SDK MockTransport."""
import copy
import json
from unittest.mock import patch
import httpx
import openai
import test_writing_saved_review as saved_fixture
from test_writing_ai_first import candidate, basis, GOOD
from writing_structured_test_support import packet
from app.services import writing_structured_feedback as sf, writing_coverage_evidence as ev
from app.services import openai_service as provider


class StructuredRouteTests(saved_fixture.SavedReviewTests):
    async def test_twenty_findings_atomic_save_get_and_completed_recovery(self):
        answer=' \r\n😀 Cafe\u0301 '+('He go to school. '*20)+GOOD+'\t'
        sid,env=self.make('twenty',answer,complete=False)
        calls=[]
        def respond(request):
            data=json.loads(request.content);calls.append(data)
            self.assertEqual(data['max_completion_tokens'],8000)
            ctx=json.loads(data['messages'][1]['content'])
            cat=ev.Catalog(answer,tuple(ev.Span(**s) for s in ctx['answer_evidence']))
            _,_,old=candidate(answer,catalog=cat,envelope=env,issue=True)
            wire=packet(old,cat)
            contexts=[s for s in cat.spans if 'He go to school.' in s.text and s.text.count('He go')==1]
            self.assertEqual(len(contexts),20)
            wire['correction_report']['items']=[dict(category='GRAMMAR',kind='ERROR',evidence_id=s.id,
                original='He go',occurrence=0,suggestion='He goes',explanation='Use the third-person singular verb form.',priority='HIGH') for s in contexts]
            return httpx.Response(200,json=dict(id='offline',object='chat.completion',created=0,model='gpt-5.5',
                choices=[dict(index=0,finish_reason='stop',message=dict(role='assistant',content=json.dumps(wire)))]))
        async with openai.AsyncOpenAI(api_key='offline-only',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond))) as sdk:
            with patch.object(provider,'_get_client',return_value=sdk):
                response=await self.client.post('/api/ai/evaluate',json=dict(session_id=sid,answer=answer,
                    answers={sf.KEY:{'forged':True}}))
                self.assertEqual(response.status_code,200,response.text)
                initial=response.json();side=initial['writing_corrections']
                self.assertEqual(len(side['items']),20);self.assertTrue(side['legacy_projection']['partial'])
                self.assertEqual(self.rows[sid]['answers'][sf.KEY],side)
                self.assertNotIn('forged',side);self.assertEqual(self.writes,1)
                get=(await self.get(sid)).json();retry=(await self.post(sid,answer.strip())).json()
                self.assertEqual(get['writing_corrections'],side);self.assertEqual(retry['writing_corrections'],side)
                self.assertEqual(get['review'],initial['review']);self.assertEqual(retry['score'],initial['score'])
                self.assertEqual(len(calls),1);self.assertEqual(self.writes,1)
                self.assertEqual(initial['review']['answer_text'],answer)
                for item in side['items']:self.assertEqual(answer[item['start']:item['end']],item['original'])

    async def test_client_cannot_create_sidecar_on_legacy_or_completed_history(self):
        sid,_=self.make('legacy')
        original=copy.deepcopy(self.rows[sid]);p=await self.client.post('/api/ai/evaluate',json=dict(session_id=sid,
            answer=GOOD,answers={sf.KEY:{'forged':True}}))
        self.assertEqual(p.status_code,200,p.text)
        self.assertNotIn('writing_corrections',p.json());self.assertEqual(self.rows[sid],original)
        self.assertEqual(self.provider_calls,0);self.assertEqual(self.writes,0)

    async def test_invalid_saved_sidecar_hides_only_corrections(self):
        sid,_=self.make('old-with-invalid-sidecar');original=copy.deepcopy(self.rows[sid])
        self.rows[sid]['answers'][sf.KEY]={'version':1,'binding':{'owner_id':'foreign'}}
        response=await self.get(sid);self.assertEqual(response.status_code,200,response.text)
        data=response.json();self.assertIsNone(data['writing_corrections'])
        self.assertIn('could not be confirmed',data['writing_corrections_notice'])
        self.assertEqual(data['review'],original['answers']['_ulex_review_v1'])
        self.assertEqual(data['score'],original['score']);self.assertEqual(self.writes,0)

    async def test_disclosed_semantic_failures_no_persistence_and_two_call_ceiling(self):
        for failure in sf.CHECKS:
            answer=('I attend classes karena saya belajar and review notes sebab saya ingin lulus. '+GOOD)
            sid,env=self.make('semantic-'+failure,answer,complete=False)
            calls=[]
            def respond(request):
                sent=json.loads(request.content);calls.append(sent)
                ctx=json.loads(sent['messages'][1]['content'])
                cat=ev.Catalog(answer,tuple(ev.Span(**s) for s in ctx['answer_evidence']))
                _,_,old=candidate(answer,catalog=cat,envelope=env,issue=True)
                wire=packet(old,cat);wire['correction_report']['checks'][failure]=False
                if failure=='praise_supported':
                    wire['criteria']['grammar']['strength']='Your grammar is excellent and completely accurate.'
                    wire['correction_report']['strength_evidence']['grammar']=cat.spans[0].id
                if failure=='facts_preserved':
                    context=next(s for s in cat.spans if 'classes' in s.text)
                    wire['correction_report']['items']=[dict(category='VOCABULARY',kind='ERROR',evidence_id=context.id,
                        occurrence=0,original='classes',suggestion='hospitals',explanation='Unsupported change of activity.',priority='HIGH')]
                if failure=='no_invented_errors':
                    context=next(s for s in cat.spans if 'I attend' in s.text)
                    wire['correction_report']['items']=[dict(category='GRAMMAR',kind='ERROR',evidence_id=context.id,
                        occurrence=0,original='I attend',suggestion='I attends',explanation='An invalid rule asserted by this fixture.',priority='HIGH')]
                return httpx.Response(200,json=dict(id='offline',object='chat.completion',created=0,model='gpt-5.5',
                    choices=[dict(index=0,finish_reason='stop',message=dict(role='assistant',content=json.dumps(wire)))]))
            async with openai.AsyncOpenAI(api_key='offline-only',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond))) as sdk:
                with patch.object(provider,'_get_client',return_value=sdk):
                    response=await self.post(sid,answer)
            self.assertEqual(response.status_code,422,response.text)
            self.assertEqual(len(calls),2);self.assertEqual(self.writes,0);self.assertIsNone(self.rows[sid]['score'])
            self.assertNotIn(sf.KEY,self.rows[sid]['answers'])
