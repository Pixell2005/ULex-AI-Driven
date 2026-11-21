"""Presentation safeguards must not be mistaken for semantic validation."""
import asyncio
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
import openai
from app.services import writing_ai_first as ai, writing_evaluation_transport as catalogs
from app.services import writing_task, openai_service as provider
from app.services.learning_review import stored_review
from writing_feedback_generalization_support import case, response


def controls():
    sample = case('B2', 'workplace', 'many_errors')
    catalog = catalogs.build(sample['answer'])
    base = response(sample, catalog)
    changes = {
        'wrong_grammar_rule': lambda w: w['criteria']['grammar']['corrections'][0].update(explanation='After a modal verb, always add s to the next verb.'),
        'irrelevant_observation': lambda w: w['criteria']['content']['performance_basis'].update(observation='You explain a lunar landing with clear measurements.'),
        'invented_quoted_phrase': lambda w: w['criteria']['vocabulary']['performance_basis'].update(observation="You use the phrase 'interstellar physiology' correctly in your answer."),
        'invented_strength': lambda w: w['criteria']['organization'].update(strength='You compare ocean currents in a clear table.'),
    }
    for name, mutate in changes.items():
        wire = copy.deepcopy(base)
        mutate(wire)
        yield name, sample, catalog, wire


class SafeguardTests(unittest.TestCase):
    def test_exact_preservation_delta_does_not_hide_unapproved_changes(self):
        import hashlib
        import writing_feedback_safeguards_preservation_support as support
        root = Path(__file__).resolve().parents[2]
        support.verify(root)
        for name, row in support.DELTA['changes'].items():
            data = (root / name).read_bytes()
            self.assertEqual(hashlib.sha256(support.before_safeguards(name, data)).hexdigest(), row['old'])
            self.assertEqual(support.before_safeguards(name, data + b'UNAPPROVED'), data + b'UNAPPROVED')
            self.assertEqual(support.before_safeguards('unrelated.py', data), data)

    def test_four_semantic_controls_with_mock_sdk_remain_human_review_cases(self):
        async def run():
            for name, sample, catalog, wire in controls():
                with self.subTest(semantic_limit=name):
                    calls = []
                    def respond(request):
                        sent = json.loads(request.content)
                        payload = json.loads(sent['messages'][1]['content'])
                        self.assertEqual(payload['student_answer'], sample['answer'])
                        self.assertTrue(sent['response_format']['json_schema']['strict'])
                        # Rebind synthetic IDs to this actual evaluator request.
                        offered = payload['answer_evidence']
                        rebound = copy.deepcopy(wire)
                        mapping = {s.id: next(v['id'] for v in offered if (v['start'], v['end'], v['text']) == (s.start, s.end, s.text)) for s in catalog.spans}
                        def ids(value):
                            if isinstance(value, dict):
                                return {k: mapping[v] if k == 'evidence_id' and v is not None else ids(v) for k, v in value.items()}
                            return [ids(v) for v in value] if isinstance(value, list) else value
                        calls.append(1)
                        from writing_structured_test_support import packet
                        from app.services import writing_coverage_evidence as ev
                        current=ev.Catalog(sample['answer'],tuple(ev.Span(**s) for s in offered))
                        rebound=packet(ids(rebound),current)
                        return httpx.Response(200, json={'id':'offline','object':'chat.completion','created':1,'model':'gpt-4o-mini',
                            'choices':[dict(index=0,finish_reason='stop',message=dict(role='assistant',content=json.dumps(rebound)))]})
                    client = openai.AsyncOpenAI(api_key='offline-only', max_retries=0, http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
                    def factory(**kw):
                        self.assertEqual(kw, dict(max_retries=0, timeout=60.0))
                        return client
                    try:
                        with patch.object(provider, '_get_client', side_effect=factory):
                            env = sample['envelope']
                            result = await ai.evaluate(env['question'], sample['answer'], sample['level'], env)
                        self.assertEqual(len(calls), 1)
                        self.assertTrue(ai.valid_saved(result.review))
                        self.assertEqual(stored_review(result.review), result.review)
                        self.assertEqual(result.review['ai_assessment']['score_breakdown'], {n:r['score'] for n,r in wire['criteria'].items()})
                        for row in result.review['ai_assessment']['criteria'].values():
                            span = row['evidence']
                            self.assertEqual(sample['answer'][span['start']:span['end']], span['text'])
                    finally:
                        await client.close()
        asyncio.run(run())
