"""Authored response controls against real SDK/parser; semantic limits explicit."""
import asyncio
import copy
import json
import unittest
from unittest.mock import patch
import httpx
import openai
from app.services import writing_ai_first as ai, writing_coverage_evidence as evidence, writing_evaluation_transport as catalog_builder
from app.services import writing_task, openai_service as provider
from app.services.learning_review import stored_review
from writing_feedback_generalization_support import CASES, case, response


class MatrixTests(unittest.TestCase):
    def test_preservation_only_recognizes_the_exact_approved_delta(self):
        from pathlib import Path
        import hashlib
        import writing_feedback_generalization_preservation_support as support
        root=Path(__file__).resolve().parents[2];support.verify(root)
        for name,row in support.DELTA['changes'].items():
            data=(root/name).read_bytes()
            self.assertEqual(hashlib.sha256(support.before_general(name,data)).hexdigest(),row['old'])
            self.assertEqual(support.before_general(name,data+b' UNAPPROVED'),data+b' UNAPPROVED')
            self.assertEqual(support.before_general('unrelated.py',data),data)

    def test_complete_level_material_answer_matrix_with_sdk_transport(self):
        async def run():
            current={};calls=[]
            def respond(request):
                sent=json.loads(request.content);control=current['case'];payload=json.loads(sent['messages'][1]['content'])
                self.assertEqual(payload['student_answer'],control['answer'])
                self.assertEqual(payload['task'],writing_task.public(control['envelope']))
                self.assertEqual(payload['source_evidence'],None)
                self.assertIn('CEFR '+control['level'],sent['messages'][0]['content'])
                self.assertTrue(sent['response_format']['json_schema']['strict'])
                cat=evidence.Catalog(control['answer'],tuple(evidence.Span(**s) for s in payload['answer_evidence']))
                wire=response(control,cat);current['scores']={n:r['score'] for n,r in wire['criteria'].items()};calls.append(control['id'])
                from writing_structured_test_support import packet
                wire=packet(wire,cat)
                return httpx.Response(200,json={'id':'offline','object':'chat.completion','created':1,'model':'gpt-4o-mini',
                    'choices':[dict(index=0,finish_reason='stop',message=dict(role='assistant',content=json.dumps(wire)))]})
            client=openai.AsyncOpenAI(api_key='offline-only',max_retries=0,http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
            def factory(**kw):
                self.assertEqual(kw,dict(max_retries=0,timeout=60.0));return client
            try:
                with patch.object(provider,'_get_client',side_effect=factory),patch.object(provider.settings,'OPENAI_MODEL','gpt-4o-mini'):
                    for control in CASES:
                        with self.subTest(case=control['id']):
                            current['case']=control;env=control['envelope'];before=len(calls)
                            result=await ai.evaluate(env['question'],control['answer'],control['level'],env)
                            self.assertEqual(len(calls)-before,1)
                            self.assertEqual(result.review['ai_assessment']['score_breakdown'],current['scores'])
                            self.assertEqual(result.score,(sum(current['scores'].values())+2)//4)
                            self.assertEqual(stored_review(result.review),result.review)
                            self.assertEqual(result.review['answer_text'],control['answer'])
                            self.assertNotIn('evidence_id',json.dumps(result.review))
            finally:await client.close()
            self.assertEqual(len(calls),240)
        asyncio.run(run())

    def test_semantic_negative_controls_are_not_misreported_as_validator_protection(self):
        # These intentionally expose, not repair or bless, the free-prose boundary.
        control=case('B2','workplace','many_errors');cat=catalog_builder.build(control['answer']);wire=response(control,cat)
        mutations={
          'wrong_grammar_rule':lambda w:w['criteria']['grammar']['corrections'][0].update(explanation='After a modal verb, always add s to the next verb.'),
          'irrelevant_observation':lambda w:w['criteria']['content']['performance_basis'].update(observation='You explain a lunar landing with clear measurements.'),
          'invented_quoted_phrase':lambda w:w['criteria']['vocabulary']['performance_basis'].update(observation="You use the phrase 'interstellar physiology' correctly in your answer."),
          'invented_strength':lambda w:w['criteria']['organization'].update(strength='You compare ocean currents in a clear table.'),
        }
        for name,mutate in mutations.items():
            with self.subTest(known_semantic_gap=name):
                bad=copy.deepcopy(wire);mutate(bad)
                accepted=ai.resolve(bad,cat,control['answer'],writing_task.public(control['envelope']))
                self.assertTrue(ai.valid_saved(accepted))

    def test_structural_negative_controls_rejected_without_rescoring_or_fallback(self):
        control=case('C1','science','many_errors');cat=catalog_builder.build(control['answer']);wire=response(control,cat)
        mutations=[lambda w:w['criteria']['grammar']['corrections'][0].update(evidence_id='unknown'),
          lambda w:w['criteria']['grammar'].update(score=101),lambda w:w['coverage'][0].update(status='UNCERTAIN'),
          lambda w:w['criteria']['content']['performance_basis'].update(code='UNKNOWN'),lambda w:w.update(score=100),
          lambda w:w['criteria']['vocabulary'].update(strength=42),lambda w:w.update(transport_version=True)]
        for mutate in mutations:
            bad=copy.deepcopy(wire);mutate(bad);before=copy.deepcopy(bad)
            with self.assertRaises(ValueError):ai.resolve(bad,cat,control['answer'],writing_task.public(control['envelope']))
            self.assertEqual(bad,before)
        good=ai.resolve(wire,cat,control['answer'],writing_task.public(control['envelope']))
        good['ai_assessment']['score']+=1
        self.assertFalse(ai.valid_saved(good));self.assertIsNone(stored_review(good))

    def test_binding_mismatch_never_constructs_a_provider(self):
        control=case('A2','procedure','good');env=control['envelope']
        with patch.object(provider,'_get_client') as factory:
            for level,question in [('C2',env['question']),('A2','An unrelated task')]:
                with self.assertRaises(ValueError):asyncio.run(ai.evaluate(question,control['answer'],level,env))
            factory.assert_not_called()
