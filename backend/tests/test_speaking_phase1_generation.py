"""Invented source/task controls; mocks test contracts, not AI semantic accuracy."""
import ast
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import httpx
import openai
from app.services import speaking_source as source, speaking_task as task
from app.services import speaking_generation as generation, speaking_semantics as semantics
from test_speaking_s3 import client, decision

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    'garden': 'The group plans a small garden near the school. They choose a sunny place and share the work each week.',
    'travel': 'Travelers use a map to find the museum near the station. They discuss the route before leaving the hotel.',
    'work': 'Teams use a model to share ideas about a product. They compare possible changes before choosing a plan.',
}


def candidate(topic='garden', mode='PERSONAL_REFLECTION'):
    return dict(question=(f'Choose one change you would make to a {topic} plan and explain why.' if mode == 'PERSONAL_REFLECTION'
                         else f'Imagine you are a group leader speaking to your team about a {topic} plan. Suggest a choice and explain why.'),
        instruction='Give one reason and an example. You may use an imagined situation.',
        evidence_id='E1', expected_response_context='A topic-related choice with one reason and an example.',
        task_mode=mode, context_requirement='SELF_CONTAINED', context_evidence_ids=[])


class SourceTests(unittest.TestCase):
    def test_oversized_line_is_segmented_exactly_and_deterministically(self):
        sentence = 'The team shares ideas about a garden and chooses a sunny place. '
        material = sentence * 85
        rows = source.source_candidates(material)
        self.assertGreater(len(rows), 1)
        self.assertEqual(rows, source.source_candidates(material))
        for row in rows:
            self.assertLessEqual(len(row['text']), 4000)
            self.assertEqual(material[row['start']:row['start'] + len(row['text'])], row['text'])
            for span in source.evidence_catalog(row['text'], observe=False).values():
                self.assertEqual(row['text'][span['start']:span['end']], span['quote'])
        self.assertEqual(source.select_speaking_source(material, []), source.select_speaking_source(material, []))

    def test_wrapped_unicode_body_preserves_offsets_crlf_and_duplicate_occurrences(self):
        body = 'The team chooses a sunny\r\nplace for a café garden and shares\r\nthe work with everyone in the group.'
        material = 'Page 2\r\n' + body + '\r\n\r\n' + body
        rows = source.source_candidates(material)
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0]['start'], rows[1]['start'])
        for row in rows:
            self.assertEqual(row['text'], body)
            self.assertEqual(material[row['start']:row['start'] + len(body)], body)
            catalog = source.evidence_catalog(body, observe=False)
            self.assertEqual(catalog['E1']['quote'], body)
            self.assertEqual(body[catalog['E1']['start']:catalog['E1']['end']], body)

    def test_oversized_teacher_only_or_metadata_line_does_not_leak_through_segmentation(self):
        for prefix in ('Teacher note: ', 'Answer key: ', 'Copyright ', 'https://example.invalid/ '):
            material = prefix + (SOURCES['garden'] + ' ') * 60
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                source.select_speaking_source(material, [])

    def test_bounds_and_short_dialogue_and_grammar_examples_remain_available(self):
        samples = ['Lina: I need a map to find the museum.\nOwen: You can use the map near the door.',
            'Speaking Practice\nReflect on your daily habits and explain one possible improvement.',
            'Grammar\nI usually review my notes after class and prepare for the next lesson. We sometimes study together and share our ideas.']
        for material in samples:
            self.assertTrue(source.source_candidates(material))
        rows = source.source_candidates((SOURCES['garden'] + '\n\n') * 1000)
        self.assertLessEqual(len(rows), 64)
        self.assertTrue(all(row['start'] < source.MAX_MATERIAL_CHARS for row in rows))
        with self.assertRaises(ValueError):
            source.select_speaking_source('x' * 5000, [])


class PublicTaskTests(unittest.TestCase):
    def test_hidden_instruction_dependencies_are_exposed_for_reflection_and_roleplay(self):
        material = SOURCES['garden']; catalog = source.evidence_catalog(material, observe=False)
        for mode in ('PERSONAL_REFLECTION', 'SCENARIO_ROLEPLAY'):
            for reference in ('the results mentioned in this lesson', 'the methods in the material', 'the advice in this excerpt'):
                data = candidate(mode=mode) | {'instruction': 'Explain ' + reference + '.'}
                saved = task.prepare(data, material, 'B1', catalog)
                self.assertEqual(saved['context_requirement'], 'CONTEXT_GROUNDED')
                self.assertIsNotNone(saved['public_context'])
                self.assertEqual(saved['task'], data['question'])
                self.assertEqual(saved['instruction'], data['instruction'])
                # Exposing evidence does not establish support for missing facts.
                self.assertNotIn('methods', saved['public_context'])

    def test_true_personal_or_imagined_task_needs_no_factual_personal_answer_in_pdf(self):
        for mode in ('PERSONAL_REFLECTION', 'SCENARIO_ROLEPLAY'):
            saved = task.prepare(candidate(mode=mode), SOURCES['garden'], 'B1', source.evidence_catalog(SOURCES['garden'], observe=False))
            self.assertIsNone(saved['public_context'])
            self.assertEqual(source.decode(source.encode(saved), saved['task'], 'B1'), saved)
            public = source.public_response(dict(skill='speaking', level='B1', question=saved['task'], instruction=source.encode(saved)))
            self.assertNotIn('speaking_context', public)
            self.assertNotIn('expected_response_context', json.dumps(public))

    def test_named_person_in_instruction_is_not_hidden(self):
        material = 'Amira studies in the library each weekday. She reviews her work before going home.'
        data = candidate() | {'instruction': 'Explain how Amira could improve her study plan.'}
        saved = task.prepare(data, material, 'B1', source.evidence_catalog(material, observe=False))
        self.assertIn('Amira', saved['public_context'])


class ContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_sdk_mock_matrix_full_level_task_source_binding(self):
        for level in semantics.CEFR:
            for topic, material in SOURCES.items():
                for mode in ('PERSONAL_REFLECTION', 'SCENARIO_ROLEPLAY'):
                    with self.subTest(level=level, topic=topic, mode=mode):
                        calls = []
                        def respond(request):
                            sent = json.loads(request.content); calls.append(sent)
                            payload = json.loads(sent['messages'][1]['content'])
                            if len(calls) == 1:
                                self.assertEqual(payload['level'], level)
                                self.assertEqual(payload['cefr_expectations'], semantics.CEFR[level])
                                self.assertIn(mode, payload['allowed_modes'])
                                self.assertIn('SPOKEN_TASK_CLARITY', sent['messages'][0]['content'])
                                self.assertEqual(payload['source'], material)
                                value = candidate(topic, mode)
                            else:
                                self.assertTrue(sent['response_format']['json_schema']['strict'])
                                self.assertEqual(payload['student_view']['prompt'], candidate(topic, mode)['question'])
                                expected=candidate(topic,mode)['instruction']
                                if mode in generation.PERSONAL_MODES:expected+=' '+generation.PERSONAL_OPTION
                                self.assertEqual(payload['student_view']['instruction'],expected)
                                self.assertIsNone(payload['student_view']['context'])
                                self.assertIn('TASK_ANSWERABILITY_CONTRACT', sent['messages'][0]['content'])
                                value = decision()
                            return httpx.Response(200, json={'id':'offline','object':'chat.completion','created':1,'model':'gpt-4o-mini',
                                'choices':[dict(index=0,finish_reason='stop',message=dict(role='assistant',content=json.dumps(value)))]})
                        sdk = openai.AsyncOpenAI(api_key='offline-only', max_retries=0, http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
                        def factory(**kwargs):
                            self.assertEqual(kwargs, dict(max_retries=0, timeout=45.0))
                            return sdk
                        try:
                            with patch.object(generation.provider, '_get_client', side_effect=factory):
                                result = await generation.generate(material, level, [], [])
                            self.assertEqual(len(calls), 2)
                            self.assertEqual(result.speaking_provenance['level'], level)
                        finally:
                            await sdk.close()

    async def test_negative_verdicts_remain_fail_closed_without_more_than_two_pairs(self):
        defects = [
            (candidate() | {'question':'Describe the results of your completed garden experiment and explain the lesson data.'}, 'answerable_from_material', 'UNANSWERABLE'),
            (candidate() | {'question':'Describe a garden.'}, 'speaking_suitable', 'NOT_PRODUCTIVE'),
            (candidate(mode='SCENARIO_ROLEPLAY') | {'question':'Discuss the plan.', 'instruction':'Reply to the person and explain what they said.'}, 'visible_context_sufficient', 'UNANSWERABLE'),
            (candidate(mode='SCENARIO_ROLEPLAY') | {'instruction':'Get a real partner to reply and report their decision.'}, 'answerable_from_material', 'UNANSWERABLE'),
            (candidate(mode='SCENARIO_ROLEPLAY') | {'instruction':'Explain the garden certification methods in the material.'}, 'evidence_supports_task', 'UNSUPPORTED_FACT'),
        ]
        for data, failed, reason in defects:
            with self.subTest(failed=failed, reason=reason):
                second = data | {'evidence_id':'E2'} if reason == 'UNANSWERABLE' else data
                fake, call = client([data, decision(failed=failed, reason=reason), second, decision(failed=failed, reason=reason)])
                with patch.object(generation.provider, '_get_client', return_value=fake), self.assertRaises(ValueError):
                    await generation.generate(SOURCES['garden'], 'B1', [], [])
                self.assertLessEqual(call.await_count, 4)

    async def test_uncertain_and_malformed_verdict_never_produce_an_exercise(self):
        for verdict, error in ((decision(failed='cefr_suitable', reason='UNCERTAIN'), ValueError), ({'candidate_index':0}, RuntimeError)):
            data = candidate(); fake, call = client([data, verdict, data, verdict])
            with patch.object(generation.provider, '_get_client', return_value=fake), self.assertRaises(error):
                await generation.generate(SOURCES['garden'], 'B1', [], [])
            self.assertLessEqual(call.await_count, 4)

    async def test_feedback_verifier_request_remains_identical_to_checkpoint(self):
        fake, call = client([decision('feedback')])
        await semantics.verify(fake, 'feedback', {'transcript':'Synthetic transcript only.'})
        # Task-only instructions must never enter the Evaluation verifier policy.
        self.assertNotIn('TASK_ANSWERABILITY_CONTRACT', call.await_args.kwargs['messages'][0]['content'])

    async def test_all_true_mock_is_not_proof_of_semantic_fact_support(self):
        # Exact evidence and clearer policy cannot prove arbitrary entailment.
        # Deliberately record the remaining limitation rather than invent a gate.
        data = candidate(mode='SCENARIO_ROLEPLAY') | {'instruction':'Explain garden certification standards and offer a guarantee.'}
        fake, call = client([data, decision()])
        with patch.object(generation.provider, '_get_client', return_value=fake):
            result = await generation.generate(SOURCES['garden'], 'B1', [], [])
        self.assertEqual(result.instruction, data['instruction'])
        self.assertEqual(call.await_count, 2)


class PersistenceTests(unittest.TestCase):
    def test_valid_task_retains_existing_atomic_save_and_public_contract(self):
        from test_speaking_s5_diagnostics import HttpDiagnosticTests, TASK
        response, snapshots, call, persist_count = HttpDiagnosticTests().run_http([TASK, decision()])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(call.await_count, 2)
        self.assertEqual(persist_count, 2)
        public = response.json()
        self.assertEqual(public['question'], TASK['question'])
        self.assertEqual(public['instruction'], TASK['instruction'])
        for private in ('expected_response_context', 'quote_start', source.PREFIX):
            self.assertNotIn(private, json.dumps(public))

    def test_rejected_semantic_task_never_reaches_success_persistence(self):
        from test_speaking_s5_diagnostics import HttpDiagnosticTests, TASK
        response, snapshots, call, persist_count = HttpDiagnosticTests().run_http([TASK, decision(failed='evidence_supports_task', reason='UNSUPPORTED_FACT')] * 2)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(call.await_count, 4)
        # Only the action reservation RPC is invoked, never the completion save.
        self.assertEqual(persist_count, 1)

    def test_exact_delta_protects_all_unchanged_functions_and_unknown_edits(self):
        import speaking_phase1_test_support as support
        support.verify()
        allowed = {'speaking_source.py': {'_source_units','source_candidates'}, 'speaking_task.py': {'_prepare_context'},
                   'speaking_generation.py': {'generate'}, 'speaking_semantics.py': {'_verify'}}
        for name, row in support.DELTA['changes'].items():
            raw = (ROOT/name).read_bytes(); old = support.before_phase1(name, raw)
            self.assertEqual(hashlib.sha256(old).hexdigest(), row['old'])
            self.assertEqual(support.before_phase1(name, raw + b'UNAPPROVED'), raw + b'UNAPPROVED')
            functions = lambda data: {n.name: ast.dump(n) for n in ast.parse(data).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name not in allowed[Path(name).name]}
            self.assertEqual(functions(__import__('speaking_native_preservation_support').before_native(name,raw)), functions(old))
