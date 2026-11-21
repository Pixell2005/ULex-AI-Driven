"""L1 offline source/provenance tests; provider and database boundaries mocked."""
import ast
import asyncio
import hashlib
import json
import subprocess
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

from app.services.listening_source import (
    select_listening_script, validate_script, bind_script, MAX_SCRIPT_CHARS,
)
from app.services.evidence_units import evidence_units
from app.services.openai_service import generate_exercise, generation_messages
from test_phase16f1_generation import SOURCE, output, completion

DIALOGUE = 'Maya: Where is the meeting today?\nTom: The meeting is in room 6 at nine.\nMaya: I will bring the blue folder with our notes.\nTom: We can review the plan together before the meeting.'


class ListeningSourceTests(unittest.TestCase):
    def test_prose_exact_source_interval(self):
        source = 'Listening script\n' + SOURCE + '\nPage 6'
        selection = select_listening_script(source)
        self.assertEqual(selection.text, SOURCE)
        self.assertEqual(source[selection.start:selection.end], selection.text)

    def test_complete_coherent_dialogue(self):
        selection = select_listening_script(DIALOGUE)
        self.assertEqual(selection.text, DIALOGUE)
        self.assertTrue(selection.text.startswith('Maya:'))

    def test_non_adjacent_reordered_duplicate_unknown_subset_ids_rejected(self):
        selection = select_listening_script(SOURCE)
        for ids in [['S1', 'S3'], ['S2', 'S1'], ['S1', 'S1'], ['S999'], ['S1'], 'S1']:
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                bind_script({'passage_source_ids': ids}, selection)

    def test_complete_ids_cannot_change_spacing(self):
        selection = select_listening_script(SOURCE)
        data = bind_script({'passage_source_ids': [u['id'] for u in evidence_units(SOURCE)]}, selection)
        self.assertEqual(data['script'], SOURCE)
        self.assertNotEqual(data['script'], '\n'.join(u['text'] for u in evidence_units(SOURCE)))

    def test_provider_replacement_paraphrase_missing_selector_fail_closed(self):
        selection = select_listening_script(SOURCE)
        for data in [{'script': 'Maya went to a garden.'}, {'script': SOURCE.upper()},
                     {'script': SOURCE.replace('Monday', 'Tuesday')}, {'passage': SOURCE}]:
            with self.subTest(data=data), self.assertRaises(ValueError): bind_script(data, selection)
        self.assertEqual(bind_script({'questions': []}, selection)['script'], SOURCE)
        self.assertEqual(bind_script({'script': SOURCE}, selection)['script'], SOURCE)

    def test_instruction_metadata_artifacts_excluded_without_bridging(self):
        for artifact in ['Write the answers to the following questions.', 'Listen to the recording and answer the questions.',
                         'Answer key', 'Page 6', 'https://example.test', '1. Choose the correct answer.',
                         'Learning objectives', 'Copyright 2026', '6', 'Listen carefully.',
                         'Repeat after me.', 'Listening practice.', 'Write your response.']:
            source = SOURCE + '\n' + artifact + '\n' + DIALOGUE
            selected = select_listening_script(source)
            self.assertIn(selected.text, [SOURCE, DIALOGUE])
            self.assertEqual(source[selected.start:selected.end], selected.text)

    def test_paragraphs_not_stitched(self):
        selection = select_listening_script(SOURCE + '\n\n' + DIALOGUE)
        self.assertIn(selection.text, [SOURCE, DIALOGUE])

    def test_valid_numbers_retained(self):
        script = 'We have 12 books for the class in room 6. The first lesson starts at 9:30 on Monday. Each student pays 2.50 dollars for a notebook. We can share the books with our friends after the lesson.'
        self.assertEqual(select_listening_script(script).text, script)

    def test_english_levels_and_action_stable(self):
        for level in ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']:
            self.assertEqual(select_listening_script(SOURCE, level, action_id='same'), select_listening_script(SOURCE, level, action_id='same'))

    def test_clearly_non_english_rejected(self):
        for source in ['Saya pergi ke sekolah pada pagi hari. Kami belajar bahasa bersama teman dan guru di dalam kelas.',
                       'La niña está en el jardín con una bolsa. Las flores son bonitas porque el agua es buena para ellas.',
                       '我们每天在学校学习英语。老师帮助学生回答问题。',
                       'Les enfants sont dans le jardin avec leur professeur. Nous sommes ici pour apprendre avec vous.']:
            with self.subTest(source=source), self.assertRaises(ValueError): select_listening_script(source)

    def test_foreign_unit_is_boundary_not_join_point(self):
        source = SOURCE + '\nSaya pergi ke sekolah dan kami belajar dengan guru.\n' + DIALOGUE
        self.assertIn(select_listening_script(source).text, [SOURCE, DIALOGUE])

    def test_empty_instructions_and_ambiguous_content_rejected(self):
        for source in ['', '   ', 'Page 5\nAnswer the questions below.\nWrite a paragraph.',
                       'Xylophone zirconium nebula quasar. Trigonometry feldspar argon neon.']:
            with self.subTest(source=source), self.assertRaises(ValueError): select_listening_script(source)

    def test_bounded_output_not_mid_sentence(self):
        source = ' '.join([SOURCE] * 1000)
        choice = select_listening_script(source)
        self.assertLessEqual(len(choice.text), MAX_SCRIPT_CHARS)
        self.assertEqual(source[choice.start:choice.end], choice.text)
        self.assertTrue(choice.text.endswith('.'))
        self.assertLessEqual(choice.end, 50000)

    def test_saved_script_validation_does_not_rewrite(self):
        validate_script(SOURCE)
        with self.assertRaises(ValueError): validate_script(SOURCE + '\nAnswer the questions below.')

    def test_unsuitable_fails_before_provider_setup(self):
        with patch('app.services.openai_service._get_client', side_effect=AssertionError('No provider')) as client:
            with self.assertRaises(ValueError): asyncio.run(generate_exercise('Saya belajar dengan teman dan guru.', 'B1', 'listening'))
        client.assert_not_called()

    def test_questions_only_generation_fixed_script_and_five_questions(self):
        data = output('listening'); data.pop('script')
        create = AsyncMock(return_value=completion(data))
        from generation_test_support import listening_transport
        create = listening_transport(create)
        with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))):
            result = asyncio.run(generate_exercise('Transcript\n' + SOURCE + '\nPage 4', 'B1', 'listening'))
        self.assertEqual(result.script, SOURCE)
        self.assertEqual(len(result.questions), 5)
        self.assertEqual(create.await_count, 2)
        payload = json.loads(create.call_args_list[0].kwargs['messages'][1]['content'])
        self.assertEqual(payload['authoritative_script'], SOURCE)
        self.assertFalse(payload['evidence_contract']['provider_selects_script'])

    def test_malicious_script_never_accepted_across_attempts(self):
        data = output('listening'); data['script'] += ' Maya bought a car.'
        create = AsyncMock(return_value=completion(data))
        with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))):
            with self.assertRaises(ValueError): asyncio.run(generate_exercise(SOURCE, 'B1', 'listening'))
        self.assertEqual(create.await_count, 2)

    def test_top_up_uses_same_script_catalog_without_reading_selector_or_verifier(self):
        first = output('listening'); first.pop('script')
        first['questions'] = first['questions'][:3]
        top = output('listening'); top.pop('script')
        top['questions'] = top['questions'][3:]
        for i, row in enumerate(top['questions']): row['question_index'] = i
        create = AsyncMock(side_effect=[completion(first), completion(top)])
        from generation_test_support import listening_transport
        create = listening_transport(create)
        with patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=create)))), patch('app.services.reading_passage.select_reading_passage', side_effect=AssertionError('Reading selector forbidden')), patch('app.services.reading_semantics.verify', side_effect=AssertionError('Reading verifier forbidden')):
            result = asyncio.run(generate_exercise(SOURCE, 'B1', 'listening'))
        self.assertEqual(result.script, SOURCE)
        self.assertEqual(len(result.questions), 5)
        self.assertEqual(create.await_count, 3)
        for call in create.call_args_list:
            self.assertEqual(json.loads(call.kwargs['messages'][1]['content'])['authoritative_script'], SOURCE)
        self.assertEqual(json.loads(create.call_args_list[1].kwargs['messages'][1]['content'])['requested_types'], ['cause_effect', 'inference'])

    def test_cefr_difficulty_history_prompt_preserved(self):
        messages = generation_messages(SOURCE, 'A2', 'listening', ['Previous question'], [0], 1)
        self.assertIn('CEFR A2', messages[0]['content'])
        payload = json.loads(messages[1]['content'])
        self.assertEqual(payload['difficulty'], 'supported')
        self.assertEqual(payload['DO NOT REPEAT / DO NOT CLOSELY PARAPHRASE'], ['Previous question'])
        self.assertEqual(len(payload['requested_types']), 5)

    def test_reading_files_functions_and_dispatch_unchanged(self):
        root = Path(__file__).resolve().parents[2]
        baseline = json.loads((root / 'docs/listening-l1-baseline.json').read_text(encoding='utf-8-sig'))
        for name, digest in baseline['files'].items():
            if name.startswith('backend/app/services/reading') or name in ('backend/app/services/exercise_design.py', 'backend/app/services/evidence_units.py') or name.startswith(('frontend/src/', 'supabase/')):
                data = (root / name).read_bytes()
                from speaking_test_support import before_speaking_s1
                data = before_speaking_s1(name,data)
                if name == 'frontend/src/pages/student/Exercise.tsx':
                    from generation_test_support import before_listening_l3_frontend
                    data = before_listening_l3_frontend(data)
                self.assertEqual(hashlib.sha256(data).hexdigest().upper(), digest, name)
        name = 'backend/app/services/openai_service.py'
        old = ast.parse(subprocess.check_output(['git', 'cat-file', 'blob', baseline['head'] + ':' + name], cwd=root).decode())
        new = ast.parse((root / name).read_text(encoding='utf-8'))
        old_functions = {n.name: n for n in old.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        new_functions = {n.name: n for n in new.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for key in old_functions:
            if key not in ('generation_messages', 'generate_exercise'):
                from speaking_test_support import without_speaking_score
                self.assertEqual(ast.dump(old_functions[key]), ast.dump(without_speaking_score(new_functions[key])), key)
        self.assertEqual(ast.dump(old_functions['generation_messages'].body[0]), ast.dump(new_functions['generation_messages'].body[0]))
        from generation_test_support import without_listening_dispatch
        self.assertEqual(ast.dump(old_functions['generation_messages']), ast.dump(without_listening_dispatch(new_functions['generation_messages'])))


class ListeningRouteTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY, ACTIVE
        self.app = app
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(app.dependency_overrides.clear)
        self.auth = patch('app.core.authorization.supabase_get_one', return_value=ACTIVE)
        self.auth.start(); self.addCleanup(self.auth.stop)

    def request_generation(self, source, *, corrupt=False, denied=False):
        from fastapi import HTTPException
        from test_phase16_security import MATERIAL, SESSION, ACTIVE
        from generation_test_support import safe_rpc
        from app.services.exercise_design import parse_exercise
        exercise = parse_exercise(output('listening'), 'listening', 'B1', SOURCE, 'standard')
        if corrupt: exercise.script += ' Altered source.'
        with ExitStack() as stack:
            access = stack.enter_context(patch('app.routes.ai.require_material_access', side_effect=HTTPException(403, 'Denied') if denied else None))
            stack.enter_context(patch('app.routes.ai.supabase_get_one', side_effect=[{'id': MATERIAL, 'file_url': 'private.pdf'}, {**ACTIVE, 'cefr_level': 'B1'}]))
            stack.enter_context(patch('app.routes.ai.load_recent_context', return_value=([], [])))
            rpc = stack.enter_context(patch('app.routes.ai.generation_rpc', side_effect=safe_rpc))
            extract = stack.enter_context(patch('app.routes.ai.extract_from_private_storage', return_value=NS(text=source)))
            ai = stack.enter_context(patch('app.routes.ai.generate_exercise', new_callable=AsyncMock, return_value=exercise))
            choose = stack.enter_context(patch('app.services.listening_source.select_listening_script', wraps=select_listening_script))
            response = self.client.post('/api/ai/exercise', json={'material_id': MATERIAL, 'action_id': SESSION, 'level': 'C2', 'skill': 'listening'})
        return response, rpc, extract, ai, choose

    def test_authorized_pdf_script_private_persistence_and_profile_cefr(self):
        response, rpc, _, ai, choose = self.request_generation('Instructions\n' + SOURCE + '\nPage 7')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(ai.call_args.kwargs['material_text'], SOURCE)
        self.assertEqual(choose.call_args.args[1], 'B1')
        self.assertEqual(rpc.call_args.args[1]['p_passage'], SOURCE)
        self.assertIsNone(response.json()['script'])
        self.assertNotIn('correct_index', response.text)

    def test_unsuitable_pdf_rejected_before_generation_or_persistence(self):
        response, rpc, _, ai, _ = self.request_generation('Answer the questions below.\nPage 7')
        self.assertEqual(response.status_code, 422)
        ai.assert_not_called()
        self.assertEqual(rpc.call_count, 1)  # action recovery only

    def test_unenrolled_access_rejected_before_pdf_and_provider(self):
        response, rpc, extract, ai, _ = self.request_generation(SOURCE, denied=True)
        self.assertEqual(response.status_code, 403)
        extract.assert_not_called(); ai.assert_not_called(); rpc.assert_not_called()

    def test_generation_contract_mismatch_not_persisted(self):
        response, rpc, _, _, _ = self.request_generation(SOURCE, corrupt=True)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(rpc.call_count, 1)

    def test_unsuitable_saved_script_rejected_before_tts(self):
        from test_phase16_security import USER, SESSION
        for text in ['Saya belajar dengan teman di dalam kelas. Kami pergi bersama guru ke sekolah.',
                     SOURCE + '\nWrite the answers below.']:
            with patch('app.routes.tts.supabase_get_one', side_effect=[{'id': SESSION, 'student_id': USER, 'skill': 'listening', 'cefr_level_at_session': 'B1'}, {'reading_passage': text}]), patch('app.routes.tts.generate_tts', new_callable=AsyncMock) as tts:
                response = self.client.post(f'/api/ai/tts/session/{SESSION}')
                self.assertEqual(response.status_code, 422)
                tts.assert_not_called()


if __name__ == '__main__': unittest.main()
