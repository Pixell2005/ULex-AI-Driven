"""Complete context/source-boundary tests; invented text and offline transports."""
import asyncio
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

from app.services.listening_source import select_listening_script, validate_script, _complete_runs, _context_anchor
from app.services.listening_audio import parse_turns
from app.services.openai_service import generate_exercise
from test_phase16f1_generation import SOURCE, output, completion
from test_listening_source import DIALOGUE

STORY = ('Nora eats breakfast before her class because she needs energy. '
         'it gives her energy for the whole morning. '
         'Nora lives near the campus and usually walks with her friends. '
         'She carries a blue notebook with her lesson notes. '
         'The walk helps her prepare for the first class. '
         'Nora enjoys quiet conversations during the journey.')


class BoundaryTests(unittest.TestCase):
    def test_backward_context_includes_antecedent_for_lowercase_reference(self):
        choice = select_listening_script(STORY)
        self.assertEqual(choice.start, 0)
        self.assertEqual(choice.text, STORY)
        self.assertIn('it gives her energy', choice.text)

    def test_pdf_wrap_continuation_is_part_of_its_complete_sentence(self):
        wrapped = STORY.replace('because she needs energy. it gives', 'because\nit gives')
        choice = select_listening_script(wrapped)
        self.assertEqual(choice.text, wrapped)
        self.assertTrue(choice.text.startswith('Nora eats'))
        self.assertEqual(wrapped[choice.start:choice.end], choice.text)
        validate_script(choice.text)
        self.assertEqual(len(_complete_runs(wrapped)[0][0]), 5)

    def test_independent_sentence_can_begin_safe_paragraph(self):
        source = 'Page 2\n\n' + SOURCE
        choice = select_listening_script(source)
        self.assertEqual(choice.text, SOURCE)
        self.assertEqual(choice.start, len('Page 2\n\n'))

    def test_reference_inside_selected_context_is_accepted(self):
        self.assertEqual(select_listening_script(STORY).text, STORY)

    def test_context_expansion_does_not_guess_nearest_sentence_is_antecedent(self):
        source = ('Nora carries a blue notebook with her lesson notes. '
                  'The school opens its main gate at nine. '
                  'She often walks to class with her friends. '
                  'The walk helps her prepare for the first class. '
                  'Nora enjoys quiet conversations during the journey.')
        run, dialogue = _complete_runs(source)[0]
        self.assertEqual(_context_anchor(source, run, 2, dialogue), 0)
        self.assertEqual(select_listening_script(source).text, source)

    def test_reference_outside_safe_run_cannot_supply_antecedent(self):
        source = ('Nora eats breakfast because she needs energy.\nAnswer the questions below.\n'
                  'it gives her energy for the whole morning. She walks to class with her friends. '
                  'The class starts at nine in the main building.')
        with self.assertRaises(ValueError): select_listening_script(source)

    def test_complete_end_expands_forward_across_pdf_wrap(self):
        source = STORY.replace('quiet conversations during the journey.', 'quiet conversations\nduring the journey.')
        self.assertEqual(select_listening_script(source).text, source)
        self.assertTrue(select_listening_script(source).text.endswith('during the journey.'))

    def test_incomplete_tail_not_used_as_complete_end(self):
        source = STORY + ' Nora also carries'
        self.assertEqual(select_listening_script(source).text, STORY)

    def test_incomplete_sentence_cannot_bridge_instruction(self):
        source = ('Nora eats breakfast because\nListen to the recording and answer the questions.\n'
                  'it gives her energy for the whole morning. She lives near the campus. '
                  'The walk is pleasant because her friends join her.')
        with self.assertRaises(ValueError): select_listening_script(source)

    def test_two_short_sentences_rejected_before_provider(self):
        source = 'it gives her energy for the whole morning. Nora lives near the campus, so she walks to class with her friends.'
        with patch('app.services.openai_service._get_client') as client:
            with self.assertRaises(ValueError): asyncio.run(generate_exercise(source, 'B1', 'listening'))
        client.assert_not_called()

    def test_independent_two_sentences_still_insufficient(self):
        source = 'Nora eats breakfast because she needs energy. The meal gives her energy for the whole morning.'
        with self.assertRaises(ValueError): select_listening_script(source)

    def test_adequate_propositions_vocabulary_and_relationship(self):
        for level in ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']:
            self.assertEqual(select_listening_script(SOURCE, level).text, SOURCE)

    def test_repeated_statements_not_independent_fact_opportunities(self):
        source = 'Nora eats breakfast because she needs energy. ' * 4
        with self.assertRaises(ValueError): select_listening_script(source)

    def test_b1_requires_relationship_or_inference_cue(self):
        source = ('Nora carries a blue bag to school. The bag contains a red notebook. '
                  'The school opens its wooden gate at nine. Nora studies English in the classroom.')
        self.assertEqual(select_listening_script(source, 'A1').text, source)
        with self.assertRaises(ValueError): select_listening_script(source, 'B1')

    def test_excluded_units_sections_foreign_and_paragraphs_never_bridged(self):
        for boundary in ['\nAnswer the questions below.\n', '\nPage 9\n',
                         '\nSaya belajar dengan teman dan guru.\n', '\n\n', '\nA Different Section\n']:
            source = SOURCE + boundary + STORY
            for action in ['a', 'b', 'c']:
                choice = select_listening_script(source, action_id=action)
                self.assertIn(choice.text, [SOURCE, STORY])
                self.assertEqual(source[choice.start:choice.end], choice.text)

    def test_complete_alternating_dialogue_and_voices_retained(self):
        source = DIALOGUE.replace('Maya: Where', 'Maya:\nWhere').replace('in room 6 at nine.', 'in room 6\nat nine.')
        choice = select_listening_script(source)
        self.assertEqual(choice.text, source)
        turns = parse_turns(choice.text)
        self.assertEqual([t.voice for t in turns], ['nova', 'onyx', 'nova', 'onyx'])
        self.assertEqual([t.speaker for t in turns], ['Maya', 'Tom', 'Maya', 'Tom'])
        self.assertIn('in room 6\nat nine.', turns[1].text)
        validate_script(choice.text)

    def test_short_dialogue_lacks_five_task_depth(self):
        source = 'Maya: Hello, how are you today?\nTom: I am fine, thank you.\nMaya: That is good.\nTom: Yes, it is.'
        with self.assertRaises(ValueError): select_listening_script(source)

    def test_long_run_bounded_and_never_starts_on_dangling_reference(self):
        source = ' '.join([STORY] * 80)
        for action in ['first', 'second', 'third']:
            choice = select_listening_script(source, action_id=action)
            self.assertLessEqual(len(choice.text), 3000)
            self.assertEqual(source[choice.start:choice.end], choice.text)
            self.assertTrue(choice.text.startswith(('Nora', 'The')))
            self.assertTrue(choice.text.endswith('.'))

    def test_route_and_service_reselection_cannot_shorten_final_excerpt(self):
        for source in [STORY.replace('quiet conversations', 'quiet\nconversations'),
                       DIALOGUE.replace('Maya: Where', 'Maya:\nWhere'), ' '.join([STORY] * 20)]:
            choice = select_listening_script(source, action_id='same')
            repeated = select_listening_script(choice.text, action_id='same')
            self.assertEqual(repeated.text, choice.text)
            self.assertEqual((repeated.start, repeated.end), (0, len(choice.text)))

    def test_new_scope_preserves_l2_l3_reading_frontend_and_migrations(self):
        root = Path(__file__).resolve().parents[2]
        before = json.loads((root / 'docs/listening-context-baseline.json').read_text(encoding='utf-8-sig'))
        for name, digest in before['files'].items():
            # Later authorized TTS-only remediation; the new TTS baseline test
            # freezes complete-context/L1/L2 and all remaining production files.
            if name not in {'backend/app/services/listening_source.py', 'backend/app/services/listening_audio.py', 'backend/app/routes/tts.py','backend/app/core/config.py','backend/app/core/listening_tts_diagnostics.py'}:
                from speaking_test_support import before_speaking_s1
                self.assertEqual(hashlib.sha256(before_speaking_s1(name,(root / name).read_bytes())).hexdigest().upper(), digest, name)


class ScriptIdentityTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY, ACTIVE
        self.app = app; app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.addCleanup(self.client.close); self.addCleanup(app.dependency_overrides.clear)
        self.stack = ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('app.core.authorization.supabase_get_one', return_value=ACTIVE))

    def test_generation_verifier_persistence_and_l3_use_identical_authoritative_script(self):
        from test_phase16_security import MATERIAL, SESSION, USER, ACTIVE
        from generation_test_support import safe_rpc, listening_transport
        data = output('listening'); data.pop('script')
        calls = listening_transport(AsyncMock(return_value=completion(data)))
        source = 'Teacher notes\n' + SOURCE + '\nAnswer the questions below.\nUnrelated notes'
        with ExitStack() as stack:
            stack.enter_context(patch('app.routes.ai.require_material_access'))
            stack.enter_context(patch('app.routes.ai.supabase_get_one', side_effect=[{'id': MATERIAL, 'file_url':'private.pdf'}, {**ACTIVE, 'cefr_level':'B1'}]))
            stack.enter_context(patch('app.routes.ai.load_recent_context', return_value=([], [])))
            stack.enter_context(patch('app.routes.ai.extract_from_private_storage', return_value=NS(text=source)))
            stack.enter_context(patch('app.services.openai_service._get_client', return_value=NS(chat=NS(completions=NS(create=calls)))))
            rpc = stack.enter_context(patch('app.routes.ai.generation_rpc', side_effect=safe_rpc))
            response = self.client.post('/api/ai/exercise', json={'material_id': MATERIAL, 'action_id': SESSION, 'level':'B1', 'skill':'listening'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIsNone(response.json()['script']); self.assertNotIn('correct_index', response.text)
        saved = rpc.call_args.args[1]['p_passage']
        self.assertEqual(saved, SOURCE)
        self.assertEqual(calls.await_count, 2)  # One generation, one semantic batch.
        for call in calls.await_args_list:
            payload = json.loads(call.kwargs['messages'][1]['content'])
            self.assertEqual(payload['authoritative_script'], saved)
            if 'source_material' in payload: self.assertEqual(payload['source_material'], saved)
        from test_listening_audio import fixture
        speech=AsyncMock(return_value=NS(read=lambda:fixture(),headers={'content-type':'audio/mpeg'}))
        with patch('app.routes.tts.supabase_get_one', side_effect=[{'id': SESSION, 'student_id': USER, 'skill':'listening', 'cefr_level_at_session':'B1'}, {'reading_passage':saved}]), patch('app.services.listening_audio.provider._get_client',return_value=NS(audio=NS(speech=NS(create=speech)))):
            played = self.client.post(f'/api/ai/tts/session/{SESSION}')
        self.assertEqual(played.status_code, 200)
        self.assertEqual(played.headers['content-type'], 'audio/mpeg')
        from app.services.listening_narration import narration_chunks
        self.assertEqual([c.kwargs['input'] for c in speech.await_args_list],[c.text for c in narration_chunks(saved)])
        # Completed owner review returns exactly the persisted excerpt; audio
        # control metadata never becomes public transcript/question context.
        questions=[{'question_index':i,'question_text':q['question'],
                    'options':q['options'],'correct_index':q['correct_index'],
                    'reading_passage':saved} for i,q in enumerate(data['questions'])]
        with patch('app.routes.evaluate._get_profile',return_value=ACTIVE), patch('app.routes.evaluate.supabase_get_one',return_value={
                'id':SESSION,'student_id':USER,'skill':'listening','score':100,'answers':{str(i):0 for i in range(5)}}), patch('app.routes.evaluate.supabase_select',return_value=questions):
            reviewed=self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(reviewed.status_code,200,reviewed.text)
        self.assertEqual(reviewed.json()['review']['transcript'],saved)
        self.assertNotIn('instructions',reviewed.json()['review'])

    def test_inadequate_authorized_pdf_returns_422_before_any_provider(self):
        from test_phase16_security import MATERIAL, SESSION, ACTIVE
        from generation_test_support import safe_rpc
        with ExitStack() as stack:
            stack.enter_context(patch('app.routes.ai.require_material_access'))
            stack.enter_context(patch('app.routes.ai.supabase_get_one', side_effect=[{'id':MATERIAL,'file_url':'private.pdf'},{**ACTIVE,'cefr_level':'B1'}]))
            stack.enter_context(patch('app.routes.ai.load_recent_context', return_value=([], [])))
            stack.enter_context(patch('app.routes.ai.extract_from_private_storage', return_value=NS(text='Nora eats breakfast because she needs energy. Her friends meet near the campus.')))
            rpc = stack.enter_context(patch('app.routes.ai.generation_rpc', side_effect=safe_rpc))
            client = stack.enter_context(patch('app.services.openai_service._get_client'))
            response = self.client.post('/api/ai/exercise',json={'material_id':MATERIAL,'action_id':SESSION,'skill':'listening','level':'B1'})
        self.assertEqual(response.status_code, 422)
        client.assert_not_called(); self.assertEqual(rpc.call_count, 1)  # Read-only recovery, no persistence.


if __name__ == '__main__': unittest.main()
