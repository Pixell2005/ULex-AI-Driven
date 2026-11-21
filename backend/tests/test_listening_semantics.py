"""Invented semantic verdict fixtures test enforcement, not real model accuracy."""
import asyncio
import copy
import json
from pathlib import Path
from contextlib import ExitStack
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

from app.core import generation_diagnostics as diag
from app.core import listening_diagnostics as observe
from app.services import listening_semantics as semantic
from app.services.listening_source import select_listening_script
from app.services.openai_service import generate_exercise
from app.services.answer_grounding import supported_answer

SCRIPT = 'Kevin plans to catch up on his assignment. He missed a lesson because he was ill. The teacher gives him notes so he can finish his work. Kevin will study at home at seven tonight. He puts the notes beside his desk.'
QUESTIONS = [
    ('detail', 'What does Kevin intend to do?', ['He intends to work on his assignment.', 'He plans a holiday.', 'He buys lunch.', 'He leaves school.'], 'S1'),
    ('main_idea', 'Which topic best summarizes the entire script?', ['Kevin prepares to recover missed schoolwork.', 'The cost of school meals.', 'Rules for taking an exam.', 'A trip to a library.'], 'S1'),
    ('vocabulary', "What does 'catch up on' mean in this context?", ['Complete work that is behind schedule.', 'Run faster than a friend.', 'Stop doing schoolwork.', 'Catch a falling object.'], 'S1'),
    ('cause_effect', 'Why did Kevin miss a lesson?', ['He was sick.', 'He went shopping.', 'The school closed.', 'His bus was late.'], 'S2'),
    ('inference', 'What can be concluded about the notes Kevin receives?', ['They can support his independent study.', 'They contain an exam answer key.', 'They are unrelated to his studies.', 'They guarantee a perfect score.'], 'S3'),
]


def candidates():
    return {'questions': [{'question_index': i, 'question_type': kind, 'difficulty': 'standard',
        'question': question, 'options': options[:], 'correct_index': 0,
        'evidence': {'source_id': sid}} for i, (kind, question, options, sid) in enumerate(QUESTIONS)]}


def positive(index, key=0):
    return {'candidate_index': index, 'semantic_verdict': 'SUPPORTED', 'unique_answer': True,
            'supported_option_index': key, 'type_compatible': True, 'reason_code': 'SUPPORTED'}


def negative(index, reason, verdict='CONTRADICTED'):
    return {**positive(index), 'semantic_verdict': verdict, 'unique_answer': False,
            'supported_option_index': None, 'reason_code': reason}


def completion(data, **fields):
    return NS(choices=[NS(message=NS(content=json.dumps(data), **fields))])


class ListeningSemanticTests(unittest.TestCase):
    def pool(self, data=None): return semantic.prepare(data or candidates(), SCRIPT, 'B1', 'standard')
    def parse(self, rows, data=None): return semantic.parse_results({'results': rows}, self.pool(data))
    def generate(self, outputs, verdicts=None, recent=None):
        generation = AsyncMock(side_effect=[completion(d) for d in outputs])
        async def dispatch(**kwargs):
            if kwargs['response_format'].get('json_schema', {}).get('name') == 'ulex_listening_semantic_verdicts':
                count = len(json.loads(kwargs['messages'][1]['content'])['candidates'])
                return completion({'results': verdicts if verdicts is not None else [positive(i) for i in range(count)]})
            return await generation(**kwargs)
        create = AsyncMock(side_effect=dispatch)
        with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))) as factory:
            result = asyncio.run(generate_exercise(SCRIPT, 'B1', 'listening', recent))
        return result, create, generation, factory

    def test_supported_low_overlap_paraphrase_bypasses_legacy_hard_gate(self):
        row = self.pool()[0].question
        with self.assertRaises(ValueError): supported_answer(row.question, row.options[0], row.evidence['source_quote'], row.evidence['passage_quote'], SCRIPT, SCRIPT)
        accepted = self.parse([positive(i) for i in range(5)])
        self.assertEqual(len(accepted), 5)
        self.assertEqual(accepted[0].options[0], 'He intends to work on his assignment.')

    def test_true_entity_mismatch_rejected(self):
        data = candidates(); data['questions'][0]['options'][0] = 'Maya intends to work on her assignment.'
        rows = [positive(i) for i in range(5)]; rows[0] = negative(0, 'WRONG_ENTITY')
        self.assertEqual(len(self.parse(rows, data)), 4)

    def test_wrong_number_and_time_rejected(self):
        for answer, reason in [('He will study at eight tonight.', 'WRONG_TIME'), ('He has 2 assignments.', 'WRONG_NUMBER')]:
            data = candidates(); data['questions'][0]['options'][0] = answer
            rows = [positive(i) for i in range(5)]; rows[0] = negative(0, reason)
            script = SCRIPT.replace('his assignment.', 'his 3 assignments.', 1) if reason == 'WRONG_NUMBER' else SCRIPT
            pool = semantic.prepare(data, script, 'B1', 'standard')
            with self.subTest(reason=reason): self.assertEqual(len(semantic.parse_results({'results': rows}, pool)), 4)

    def test_negation_change_rejected(self):
        data = candidates(); data['questions'][0]['options'][0] = 'Kevin does not intend to work on his assignment.'
        rows = [positive(i) for i in range(5)]; rows[0] = negative(0, 'NEGATION_CHANGED')
        self.assertEqual(len(self.parse(rows, data)), 4)

    def test_unique_answer_accepted(self): self.assertEqual(len(self.parse([positive(i) for i in range(5)])), 5)

    def test_two_supported_answers_rejected(self):
        data = candidates(); data['questions'][0]['options'][1] = 'He plans to complete his outstanding schoolwork.'
        rows = [positive(i) for i in range(5)]; rows[0] = negative(0, 'MULTIPLE_SUPPORTED_OPTIONS', 'UNCERTAIN')
        self.assertEqual(len(self.parse(rows, data)), 4)

    def test_detail_mislabeled_main_idea_rejected(self):
        data = candidates(); data['questions'][1]['question'] = 'What does Kevin plan to do tonight?'
        rows = [positive(i) for i in range(5)]; rows[1]['type_compatible'] = False
        self.assertEqual(len(self.parse(rows, data)), 4)

    def test_genuine_main_idea_full_script_context(self):
        self.assertEqual(self.pool()[1].context, SCRIPT)
        self.assertIn('main_idea', [q.question_type for q in self.parse([positive(i) for i in range(5)])])

    def test_contextual_vocabulary_accepts_definition_words_absent_from_script(self):
        self.assertNotIn('schedule', SCRIPT)
        accepted = self.parse([positive(i) for i in range(5)])
        self.assertEqual(accepted[2].question_type, 'vocabulary')

    def test_wrong_causal_direction_rejected(self):
        data = candidates(); data['questions'][3]['options'][0] = 'Missing the lesson made him ill.'
        rows = [positive(i) for i in range(5)]; rows[3] = negative(3, 'WRONG_CAUSE')
        self.assertEqual(len(self.parse(rows, data)), 4)

    def test_conservative_inference_accepted(self):
        self.assertEqual(self.parse([positive(i) for i in range(5)])[-1].question_type, 'inference')

    def test_unsupported_inference_rejected(self):
        data = candidates(); data['questions'][4]['options'][0] = 'Kevin prefers his teacher to all his friends.'
        rows = [positive(i) for i in range(5)]; rows[4] = negative(4, 'UNSUPPORTED_INFERENCE', 'UNSUPPORTED')
        self.assertEqual(len(self.parse(rows, data)), 4)

    def test_key_mismatch_never_repaired(self):
        rows = [positive(i) for i in range(5)]; rows[0]['supported_option_index'] = 1
        accepted = self.parse(rows)
        self.assertEqual(len(accepted), 4)
        self.assertTrue(all(q.correct_index == 0 for q in accepted))

    def test_inconsistent_known_relationship_is_candidate_local(self):
        for modification in [{'reason_code': 'WRONG_ENTITY'}, {'unique_answer': False},
                             {'semantic_verdict': 'CONTRADICTED'}, {'type_compatible': False}]:
            rows = [positive(i) for i in range(5)]; rows[0].update(modification)
            with self.subTest(modification=modification): self.assertEqual(len(self.parse(rows)), 4)

    def test_candidate_local_failure_with_valid_replacement_succeeds(self):
        data = candidates()
        replacement = copy.deepcopy(data['questions'][0]); replacement.update(question_index=5, question='Which school task is Kevin preparing to complete?')
        data['questions'].append(replacement)
        rows = [positive(i) for i in range(6)]; rows[0] = negative(0, 'WRONG_ENTITY')
        result, create, generation, _ = self.generate([data], rows)
        self.assertEqual(len(result.questions), 5)
        self.assertEqual(result.questions[0].question, replacement['question'])
        self.assertEqual(create.await_count, 2); self.assertEqual(generation.await_count, 1)

    def test_missing_required_type_after_rejection_fails_closed(self):
        approved = self.parse([negative(0, 'INSUFFICIENT_SUPPORT', 'UNSUPPORTED'), *[positive(i) for i in range(1, 5)]])
        with self.assertRaises(ValueError): semantic.finalize(approved, SCRIPT, 'B1', 'standard', [])

    def test_malformed_mapping_is_batch_fatal(self):
        rows = [positive(i) for i in range(5)]
        invalid = [rows[:-1], rows + [positive(5)], [rows[0], rows[0], *rows[2:]],
                   [{**rows[0], 'candidate_index': True}, *rows[1:]],
                   [{**rows[0], 'candidate_index': 99}, *rows[1:]]]
        for wire in invalid:
            with self.subTest(wire=wire), self.assertRaises(ValueError): self.parse(wire)

    def test_unknown_core_field_enum_or_boolean_is_batch_fatal(self):
        for modification in [{'reason_code': 'PRIVATE_REASON_TEXT'}, {'unique_answer': 'true'},
                             {'supported_option_index': True}, {'type_compatible': 1},
                             {'semantic_verdict': 'MAYBE'}, {'reasoning': 'private chain of thought'}]:
            rows = [positive(i) for i in range(5)]; rows[0].update(modification)
            with self.subTest(modification=modification), self.assertRaises(ValueError): self.parse(rows)

    def test_reordered_results_preserve_index_mapping(self):
        self.assertEqual(len(self.parse([positive(i) for i in reversed(range(5))])), 5)

    def test_duplicate_json_and_nonfinite_constants_rejected(self):
        for content in ['{"results":[],"results":[]}', '{"results":[NaN]}', '{"results":[Infinity]}']:
            with self.subTest(content=content), self.assertRaises(ValueError): semantic.strict_json(content)

    def test_generation_plus_verification_two_calls_no_sdk_retries(self):
        result, create, generation, factory = self.generate([candidates()])
        self.assertEqual(create.await_count, 2); self.assertEqual(generation.await_count, 1)
        factory.assert_called_once_with(max_retries=0, timeout=45.0)
        self.assertEqual([q.question_type for q in result.questions], ['detail', 'main_idea', 'vocabulary', 'cause_effect', 'inference'])
        self.assertEqual(result.script, SCRIPT)
        self.assertTrue(all(q.review_metadata is None for q in result.questions))

    def test_optional_top_up_reserves_one_verification_call(self):
        first = candidates(); first['questions'] = first['questions'][:3]
        second = candidates(); second['questions'] = second['questions'][3:]
        for i, row in enumerate(second['questions']): row['question_index'] = i
        result, create, generation, _ = self.generate([first, second])
        self.assertEqual(create.await_count, 3); self.assertEqual(generation.await_count, 2)
        self.assertEqual(len(result.questions), 5)
        self.assertEqual(json.loads(generation.call_args_list[1].kwargs['messages'][1]['content'])['requested_types'], ['cause_effect', 'inference'])

    def test_history_variety_second_generation_justified_then_safe_fallback(self):
        result, create, generation, _ = self.generate([candidates(), candidates()], recent=[QUESTIONS[0][1]])
        self.assertEqual(create.await_count, 3); self.assertEqual(generation.await_count, 2)
        self.assertEqual(len(result.questions), 5)

    def test_no_verifier_when_generation_cannot_cover_blueprint(self):
        data = candidates(); data['questions'] = data['questions'][:2]
        create = AsyncMock(return_value=completion(data))
        with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))):
            with self.assertRaises(ValueError): asyncio.run(generate_exercise(SCRIPT, 'B1', 'listening'))
        self.assertEqual(create.await_count, 2)

    def test_verifier_refusal_invalid_json_and_envelope_no_retry(self):
        pool = self.pool()
        for response in [completion({'results': []}, refusal='No'), NS(choices=[]), NS(choices=[NS(message=NS(content='bad JSON'))])]:
            create = AsyncMock(return_value=response)
            with self.subTest(response=response), self.assertRaises(ValueError): asyncio.run(semantic.verify(NS(chat=NS(completions=NS(create=create))), 'mock-model', pool, SCRIPT))
            self.assertEqual(create.await_count, 1)

    def test_verifier_transport_failure_is_batch_fatal_no_retry(self):
        create = AsyncMock(side_effect=TimeoutError())
        with self.assertRaises(RuntimeError): asyncio.run(semantic.verify(NS(chat=NS(completions=NS(create=create))), 'mock-model', self.pool(), SCRIPT))
        self.assertEqual(create.await_count, 1)

    def test_mechanical_invalid_candidate_does_not_erase_neighbors(self):
        for modification in [{'correct_index': True}, {'options': ['A', 'B']}, {'evidence': {'source_id': 'S999'}}]:
            data = candidates(); data['questions'][0].update(modification)
            with self.subTest(modification=modification): self.assertEqual(len(self.pool(data)), 4)

    def test_context_is_bounded_selected_script_not_full_pdf(self):
        request = semantic.payload(self.pool(), SCRIPT)
        self.assertEqual(request['authoritative_script'], SCRIPT)
        self.assertTrue(all(c['authoritative_context'] in SCRIPT and len(c['authoritative_context']) <= 3000 for c in request['candidates']))
        self.assertEqual(request['candidates'][1]['authoritative_context'], SCRIPT)
        self.assertEqual(request['candidates'][0]['question_type'], 'detail')

    def test_repeated_literal_evidence_uses_exact_source_id_location(self):
        script = 'Maya: We can meet at nine.\nTom: Yes.\nMaya: I will bring my folder.\nKevin: We can study at seven.\nAnna: Yes.\nKevin: I will bring the notes.'
        # Repeated literal prose is located by its server catalogue ordinal.
        plain = 'Maya arrived at nine. She brought the notes. Kevin arrived at seven. She brought the notes. We waited for the teacher.'
        context = semantic.context_for('She brought the notes.', 'detail', plain, {'source_id': 'S4'})
        self.assertIn('Kevin arrived at seven.', context)
        self.assertNotIn('Maya arrived at nine.', context)

    def test_no_legacy_lexical_gate_reentered_at_final_selection(self):
        with patch('app.services.exercise_design.supported_answer', side_effect=AssertionError('Legacy gate forbidden')), patch('app.services.exercise_design._vocabulary_target', side_effect=AssertionError('Legacy target gate forbidden')):
            self.generate([candidates()])

    def test_aggregate_diagnostics_are_safe_and_count_calls(self):
        trace = diag.Trace(); token = diag._current.set(trace)
        try:
            self.generate([candidates()])
            observe.note(script='PRIVATE_SCRIPT', reason='PRIVATE_REASON', candidate_count_verified=True)
        finally: diag._current.reset(token)
        wire = json.dumps(trace.data)
        for private in ['PRIVATE_SCRIPT', 'PRIVATE_REASON', SCRIPT, QUESTIONS[0][1], QUESTIONS[0][2][0]]: self.assertNotIn(private, wire)
        self.assertEqual(trace.data['provider_call_count'], 2)
        record = trace.data['listening_semantics']
        self.assertTrue(record['semantic_verifier_called'])
        self.assertEqual(record['candidate_count_verified'], 5)
        self.assertEqual(record['candidate_count_accepted'], 5)
        self.assertEqual(record['candidate_count_rejected'], 0)

    def test_rejection_diagnostics_candidate_counts_and_types(self):
        trace = diag.Trace(); token = diag._current.set(trace)
        rows = [positive(i) for i in range(5)]; rows[0] = negative(0, 'WRONG_ENTITY')
        rows[1]['type_compatible'] = False
        try: self.parse(rows)
        finally: diag._current.reset(token)
        record = trace.data['listening_semantics']
        self.assertEqual(record['candidate_count_rejected'], 2)
        self.assertEqual(record['rejections']['LISTENING_SEMANTIC_CONTRADICTED'], 1)
        self.assertEqual(record['rejections']['LISTENING_TYPE_INCOMPATIBLE'], 1)
        self.assertEqual(record['retained_blueprint_types_after_verification'], ['vocabulary', 'cause_effect', 'inference'])

    def test_l1_reading_and_migrations_unchanged(self):
        import hashlib
        root = Path(__file__).resolve().parents[2]
        before = json.loads((root / 'docs/listening-l2-baseline.json').read_text(encoding='utf-8-sig'))
        for name, digest in before['files'].items():
            # L3 authorizes only speaker-label support, session TTS and audio lifecycle.
            # test_listening_audio independently freezes the complete post-L2 baseline.
            if name not in {'backend/app/services/openai_service.py',
                            'backend/app/routes/tts.py', 'backend/app/services/listening_source.py',
                            'backend/app/core/config.py'}:  # L4 Listening-only settings; independently frozen by L4.
                data = (root / name).read_bytes()
                from speaking_test_support import before_speaking_s1
                data = before_speaking_s1(name,data)
                if name == 'frontend/src/pages/student/Exercise.tsx':
                    from generation_test_support import before_listening_l3_frontend
                    data = before_listening_l3_frontend(data)
                self.assertEqual(hashlib.sha256(data).hexdigest().upper(), digest, name)


class ListeningSemanticRouteTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY, ACTIVE
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.addCleanup(self.client.close); self.addCleanup(app.dependency_overrides.clear)
        self.stack = ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('app.core.authorization.supabase_get_one', return_value=ACTIVE))
        self.stack.enter_context(patch('app.routes.ai.require_material_access'))
        self.stack.enter_context(patch('app.routes.ai.load_recent_context', return_value=([], [0])))
        self.stack.enter_context(patch('app.routes.ai.extract_from_private_storage', return_value=NS(text=SCRIPT)))
        self.stack.enter_context(patch('app.routes.ai.supabase_get_one', side_effect=lambda table, *a, **k:
            {'file_url': 'private.pdf'} if table == 'materials' else {**ACTIVE, 'cefr_level': 'B1'}))

    def request(self, verdicts=None, *, recover=False):
        from generation_test_support import safe_rpc
        from test_phase16_security import MATERIAL, SESSION
        saved = {}
        def transport(name, params):
            if name == 'recover_generated_practice': return saved.get('result') if recover else None
            result = safe_rpc(name, params); saved['result'] = result; return result
        data = candidates()
        for row in data['questions']: row['difficulty'] = 'supported'
        async def dispatch(**kwargs):
            if kwargs['response_format'].get('json_schema', {}).get('name') == 'ulex_listening_semantic_verdicts':
                return completion({'results': verdicts if verdicts is not None else [positive(i) for i in range(5)]})
            return completion(data)
        create = AsyncMock(side_effect=dispatch)
        with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))), patch('app.routes.ai.generation_rpc', side_effect=transport) as rpc, patch('app.routes.tts.generate_tts', new_callable=AsyncMock) as tts:
            body = {'material_id': MATERIAL, 'action_id': SESSION, 'skill': 'listening', 'level': 'C2'}
            response = self.client.post('/api/ai/exercise', json=body)
            second = self.client.post('/api/ai/exercise', json=body) if recover else None
        return response, rpc, create, tts, second

    def test_pre_submit_no_script_key_or_verifier_metadata_and_no_rich_persistence(self):
        response, rpc, create, tts, _ = self.request()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['level'], 'B1')
        self.assertIsNone(response.json()['script'])
        for private in [SCRIPT, 'correct_index', 'semantic_verdict', 'supported_option_index', 'reason_code', 'review_metadata']:
            self.assertNotIn(private, response.text)
        stored = rpc.call_args.args[1]
        self.assertEqual(stored['p_passage'], SCRIPT)
        self.assertEqual(len(stored['p_questions']), 5)
        self.assertTrue(all(set(q) == {'question', 'options', 'correct_index'} for q in stored['p_questions']))
        self.assertEqual(create.await_count, 2); tts.assert_not_called()

    def test_semantic_rejection_missing_type_returns_controlled_422_without_persistence(self):
        rows = [positive(i) for i in range(5)]; rows[1]['type_compatible'] = False
        response, rpc, create, tts, _ = self.request(rows)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['detail']['code'], 'generation_invalid')
        self.assertEqual(rpc.call_count, 1)
        self.assertEqual(create.await_count, 2); tts.assert_not_called()

    def test_malformed_verifier_mapping_never_persists(self):
        rows = [positive(i) for i in range(5)]; rows[-1]['candidate_index'] = 99
        response, rpc, create, _, _ = self.request(rows)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(rpc.call_count, 1); self.assertEqual(create.await_count, 2)

    def test_action_recovery_avoids_new_generation_and_verification(self):
        response, rpc, create, _, second = self.request(recover=True)
        self.assertEqual(response.status_code, 200); self.assertEqual(second.status_code, 200)
        self.assertEqual(response.json(), second.json())
        self.assertEqual(create.await_count, 2)
        self.assertEqual([call.args[0] for call in rpc.call_args_list], ['recover_generated_practice', 'persist_generated_practice', 'recover_generated_practice'])


if __name__ == '__main__': unittest.main()
