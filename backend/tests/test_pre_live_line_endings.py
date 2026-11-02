"""Synthetic format probes; no provider or private source data."""
import unittest
import json
from app.services import reading_native, listening_native, speaking_pdf
from app.services.writing_policy import bind_task
from app.services.listening_audio import parse_turns
from app.services.listening_spoken import validate_script
from app.services.listening_narration import narration_chunks
from test_reading_native_pdf import Harness as ReadingHarness
from test_listening_native_pdf import Harness as ListeningHarness, SESSION
from test_listening_spoken_contract import SCRIPTS, set_script

class LineEndingTests(unittest.TestCase):
    def test_crlf_is_preserved_by_native_text_contracts(self):
        text = 'The author describes a limited trial.\r\n\r\nThe findings do not establish a universal result.'
        for module in (reading_native, listening_native, speaking_pdf):
            with self.subTest(skill=module.__name__):
                self.assertEqual(module.text(text, 1200), text)

    def test_bare_carriage_return_and_controls_remain_rejected(self):
        for module in (reading_native, listening_native, speaking_pdf):
            for bad in ('First.\rSecond.', 'First.\x00Second.', 'First.\x1bSecond.', 'First.\x0bSecond.'):
                with self.subTest(skill=module.__name__, control=repr(bad)):
                    with self.assertRaises(ValueError): module.text(bad, 1200)

    def test_length_blank_type_guards_remain(self):
        for module in (reading_native, listening_native, speaking_pdf):
            for bad in ('', ' \r\n ', 'a'*21, None, 123):
                with self.subTest(skill=module.__name__, value=repr(bad)):
                    with self.assertRaises(ValueError): module.text(bad, 20)

    def test_native_writing_uses_semantic_review_instead_of_legacy_count_gate(self):
        # Legacy text-generation guard remains; native PDF no longer uses it.
        with self.assertRaisesRegex(ValueError, 'word targets'):
            bind_task({'question':'Compare the meanings of two words used in the passage.'}, 'C2')
        from test_writing_native_pdf import route, CANDIDATE
        candidate = {**CANDIDATE, 'objective': 'Compare the meanings of two words used in the passage.'}
        response, trace, packets, saved, downloads = route(level='C2', candidate=candidate)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(packets), 2)
        self.assertEqual(packets[1]['text']['format']['name'],'ulex_writing_pdf_support_v1')
        self.assertEqual(len(saved),1)

    def test_line_initial_narrative_colon_is_not_a_label(self):
        self.assertEqual(parse_turns('The trial is limited.\r\nIts evidential scope remains individual: the account concerns one learner.'),())

    def test_crlf_generation_review_history_and_audio_text_identity(self):
        for level in reading_native.LEVELS:
            for Harness in (ReadingHarness, ListeningHarness):
                for form in ('paragraphs', 'dialogue') if Harness is ListeningHarness else ('paragraphs',):
                    with self.subTest(level=level, skill=Harness.__module__, form=form), Harness(level) as h:
                        script = SCRIPTS[form].replace('\n', '\r\n')
                        if Harness is ListeningHarness:
                            set_script(h, script)
                            validate_script(script)
                            if not parse_turns(script):
                                for chunk in narration_chunks(script):
                                    self.assertEqual(chunk.text, script[chunk.start:chunk.end])
                        else:
                            h.data['passage'] = script
                            for q in h.data['questions']: q['evidence'] = script
                        self.assertEqual(h.generate().status_code, 200)
                        candidate = json.loads(h.calls[1]['input'][0]['content'][1]['text'])['candidate']
                        field = 'passage' if Harness is ReadingHarness else 'script'
                        self.assertEqual(candidate[field], script)
                        if Harness is ListeningHarness: self.assertEqual(h.prepare().status_code, 200)
                        result = h.evaluate()
                        self.assertEqual(result.status_code, 200)
                        self.assertEqual(result.json()['score'], 100)
                        self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), result.json())
                        self.assertEqual(len(h.calls), 2)
