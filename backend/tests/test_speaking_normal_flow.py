"""Normal new-start and public personal alternatives; invented data, mocked SDK only."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
import openai
from app.services import speaking_generation as generation, speaking_source as source, speaking_semantics as semantics
from test_speaking_s3 import client, decision
from test_speaking_phase1_generation import SOURCES, candidate
import test_speaking_lifecycle as lifecycle


class PersonalTaskTests(unittest.IsolatedAsyncioTestCase):
    async def test_personal_modes_all_levels_keep_exact_source_and_offer_alternative(self):
        for level in semantics.CEFR:
            for topic, material in SOURCES.items():
                for mode in ('PERSONAL_DESCRIPTION','PERSONAL_REFLECTION','OPINION'):
                    with self.subTest(level=level,topic=topic,mode=mode):
                        data=candidate(topic)|{'task_mode':mode}
                        fake,call=client([data,decision()])
                        with patch.object(generation.provider,'_get_client',return_value=fake):
                            result=await generation.generate(material,level,[],[])
                        self.assertEqual(call.await_count,2)
                        self.assertEqual(result.question,data['question'])
                        self.assertTrue(result.instruction.endswith(generation.PERSONAL_OPTION))
                        saved=result.speaking_provenance
                        self.assertEqual(saved['level'],level)
                        self.assertEqual(source.decode(source.encode(saved),result.question,level),saved)
                        payload=json.loads(call.await_args.kwargs['messages'][1]['content'])
                        self.assertEqual(payload['student_view']['instruction'],result.instruction)
                        self.assertIn('PERSONAL_ASSUMPTION_CHECK',call.await_args.kwargs['messages'][0]['content'])

    async def test_real_boundary_type_mixed_comparison_has_public_alternative_before_verifier(self):
        material="They do not eat breakfast before school. They drink water and prepare their books before leaving home."
        data={'question':'Describe a friend who misses breakfast and give a possible reason.',
              'instruction':'Compare their morning with your own habits.', 'evidence_id':'E1',
              'expected_response_context':'A personal or imagined comparison related to morning habits.',
              'task_mode':'CONTEXT_PERSONAL_COMPARISON','context_requirement':'CONTEXT_GROUNDED',
              'context_evidence_ids':['E1','E2']}
        packets=[]
        def respond(request):
            packet=json.loads(request.content);packets.append(packet)
            if len(packets)==1:value=data
            else:
                payload=json.loads(packet['messages'][1]['content'])
                self.assertIn(generation.PERSONAL_OPTION,payload['student_view']['instruction'])
                value=decision()
            return httpx.Response(200,json={'id':'offline','object':'chat.completion','created':1,'model':'gpt-4o-mini',
                'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(value)}}]})
        sdk=openai.AsyncOpenAI(api_key='offline-only',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
        def factory(**kwargs):
            self.assertEqual(kwargs,{'max_retries':0,'timeout':45.0});return sdk
        try:
            with patch.object(generation.provider,'_get_client',side_effect=factory):
                result=await generation.generate(material,'B1',[],[])
            self.assertEqual(len(packets),2)
            self.assertEqual(result.speaking_provenance['public_context'],material)
        finally:await sdk.close()

    async def test_option_is_idempotent_and_never_overrides_malformed_instruction(self):
        data=candidate();data['instruction']+=' '+generation.PERSONAL_OPTION
        fake,call=client([data,decision()])
        with patch.object(generation.provider,'_get_client',return_value=fake):
            result=await generation.generate(SOURCES['garden'],'B1',[],[])
        self.assertEqual(result.instruction.count(generation.PERSONAL_OPTION),1)
        for invalid in (None,False,[],{},'   ','x'*501):
            bad=candidate()|{'instruction':invalid};fake,call=client([bad,bad])
            with self.subTest(invalid=type(invalid).__name__),patch.object(generation.provider,'_get_client',return_value=fake),self.assertRaises(ValueError):
                await generation.generate(SOURCES['garden'],'B1',[],[])
            self.assertEqual(call.await_count,2)

    async def test_added_option_never_truncates_instruction_to_force_acceptance(self):
        data=candidate()|{'instruction':'Explain a choice. '+('x'*430)}
        fake,call=client([data,data])
        with patch.object(generation.provider,'_get_client',return_value=fake),self.assertRaises(ValueError):
            await generation.generate(SOURCES['garden'],'B1',[],[])
        self.assertEqual(call.await_count,2)  # No verifier or persistence on local rejection.

    async def test_personal_option_cannot_bypass_negative_or_uncertain_verdict(self):
        for check,reason in (('answerable_from_material','UNANSWERABLE'),('evidence_supports_task','UNSUPPORTED_FACT'),
                             ('visible_context_sufficient','UNANSWERABLE'),('cefr_suitable','UNCERTAIN')):
            data=candidate()|{'instruction':'Explain the causes and results reported in the text.'}
            fake,call=client([data,decision(failed=check,reason=reason)]*2)
            with self.subTest(reason=reason),patch.object(generation.provider,'_get_client',return_value=fake),self.assertRaises(ValueError):
                await generation.generate(SOURCES['garden'],'B1',[],[])
            self.assertLessEqual(call.await_count,4)

    async def test_no_new_policy_leaks_into_feedback_verification(self):
        fake,call=client([decision('feedback')])
        await semantics.verify(fake,'feedback',{'transcript':'Synthetic transcript.'})
        self.assertNotIn('PERSONAL_ASSUMPTION_CHECK',call.await_args.kwargs['messages'][0]['content'])

    def test_exact_normal_flow_delta_rejects_unknown_edits(self):
        import speaking_normal_flow_test_support as support
        support.verify()
        for name,item in support.DELTA['changes'].items():
            raw=(support.ROOT/name).read_bytes()
            self.assertEqual(support.before_normal_flow(name,raw+b'UNAPPROVED'),raw+b'UNAPPROVED')
            self.assertEqual(support.sha(support.before_normal_flow(name,raw)),item['old'])


class NormalLifecycleTests(unittest.TestCase):
    def test_fresh_normal_start_handles_generated_pending_without_resume_or_provider(self):
        fixture=lifecycle.LifecycleTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        fixture.rows[0].update(answers={},writing_text=None)
        response=fixture.fixture.client.post('/api/ai/speaking/start-new/'+lifecycle.MATERIAL,
            json={'action_id':lifecycle.ACTION,'fresh':True})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['action_id'],lifecycle.ACTION)
        self.assertTrue(lifecycle.life.abandoned(fixture.rows[0]))
        self.assertIsNone(fixture.rows[0]['score'])
        fixture.fixture.provider.assert_not_called()

    def test_fresh_normal_start_preserves_completed_and_authoritative_old_data(self):
        fixture=lifecycle.LifecycleTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        original=copy.deepcopy(fixture.rows[0])
        completed=copy.deepcopy(original)|{'id':lifecycle.SECOND,'score':85,'created_at':'2026-10-01'}
        fixture.rows.append(completed)
        response=fixture.fixture.client.post('/api/ai/speaking/start-new/'+lifecycle.MATERIAL,
            json={'action_id':lifecycle.ACTION,'fresh':True})
        self.assertEqual(response.status_code,200)
        self.assertEqual(fixture.rows[0]['writing_text'],original['writing_text'])
        self.assertEqual(fixture.rows[0]['answers'][lifecycle.stt.KEY],original['answers'][lifecycle.stt.KEY])
        self.assertEqual(fixture.rows[1],completed)
