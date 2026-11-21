"""Synthetic whole-script contracts; never a reconstruction of historical GPT output."""
import copy
import json
import unittest
from unittest.mock import patch
from app.core import generation_diagnostics as diag
from app.services import listening_native as native
from app.services.generation_format import canonical_candidate
from app.services.listening_narration import narration_chunks
from app.services.listening_audio import parse_turns
from app.services.listening_spoken import validate_script, ScriptInvalid
from app.core import listening_generation_diagnostics as observe
from test_listening_native_pdf import Harness, SESSION
from test_writing_native_pdf import synthetic_pdf

SCRIPTS = {
    'paragraphs': 'Leaves use sunlight to make food. The green parts support growth.\n\nUnderground roots absorb moisture from soil. A plant receives water through them before it reaches the leaves.',
    'dialogue': "O'Neil: How do leaves make food for the plant?\nMary-Jane: They use sunlight to make food.\n\nO'Neil: Where do the roots get water?\nMary-Jane: The roots take water from soil and send it to the leaves.",
    'rhetorical': 'How do plants obtain the food they need? Their leaves use sunlight to make food. Roots take water from soil. Water reaches the leaves and helps the plant grow.',
    'self_contained_opening': 'This lesson explains how plants obtain food and water. Leaves use sunlight to make food. The roots take water from the soil. Water moves to the leaves so the plant can grow.',
    'spoken_instructions': 'Look at how leaves use sunlight to make food. Read the report about roots taking water from the soil. The water moves to the leaves. These processes help the plant grow.',
    'parenthesis': 'Leaves use sunlight to make food. Roots take water from the soil. Plants depend on these processes. The water reaches the leaves (and helps the plant grow.)',
    'quotes': 'Leaves use sunlight to make food. Roots take water from the soil. The report says, “Water reaches the leaves.” A plant grows with these resources.',
}


def set_script(h, script):
    h.data['script'] = script
    for q in h.data['questions']: q['evidence'] = script


class SpokenContractTests(unittest.TestCase):
    def test_invalid_scripts_have_safe_specific_reasons_before_verifier(self):
        cases = {
            'SCRIPT_LENGTH': 'Too short.',
            'SCRIPT_NON_ENGLISH': 'Saya dan mereka pergi ke sekolah dengan teman kami untuk belajar. Mereka akan membaca sebuah buku dan belajar bersama setelah makan.',
            'SCRIPT_METADATA_OR_LIST': 'Audio script\n' + SCRIPTS['rhetorical'],
            'SCRIPT_DIALOGUE_FORMAT': 'Maya: The leaves use sunlight to make food.\nkevin: The roots take water from the soil and send it to the leaves.',
            'SCRIPT_INCOMPLETE_SENTENCE': SCRIPTS['rhetorical'] + ' The roots would',
            'SCRIPT_SENTENCE_COUNT': 'The leaves use sunlight to make food while roots take water from the soil and send it to the plant.',
            'SCRIPT_PARAGRAPH_LIMIT': '\n\n'.join([SCRIPTS['rhetorical']] * 7),
        }
        for expected, script in cases.items():
            with self.subTest(reason=expected), Harness('C2') as h:
                set_script(h, script)
                traces = []
                with patch.object(diag, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                    self.assertEqual(h.generate().status_code, 422)
                self.assertIsNone(h.row)
                self.assertEqual(len(h.calls), 2)
                native_record = traces[-1]['listening_native']
                for attempt in native_record['attempts']:
                    self.assertEqual(attempt['local_validation_rejection_code'], 'SCRIPT_INVALID')
                    self.assertEqual(attempt['script_validation_reason'], expected)
                    self.assertEqual(attempt['schema_validation_status'], 'PASS')
                    self.assertFalse(attempt['verifier_call_started'])
                self.assertNotIn(script, json.dumps(native_record))
                retry = json.loads(h.calls[1]['input'][0]['content'][1]['text'])
                self.assertEqual(retry['previous_rejection']['script_validation_reason'], expected)

    def test_no_fragments_or_words_can_disappear_during_sentence_planning(self):
        for script in (SCRIPTS['rhetorical'] + '\nAn unfinished tail',
                       'An unfinished paragraph\n\n' + SCRIPTS['rhetorical'],
                       SCRIPTS['rhetorical'] + '\x00',
                       SCRIPTS['rhetorical'] + '\nPage 2',
                       SCRIPTS['rhetorical'] + '\n1. Choose the answer.'):
            with self.subTest(script=script), self.assertRaises(ScriptInvalid): validate_script(script)
        script = SCRIPTS['rhetorical'].replace('food they', 'food\nthey')
        validate_script(script)
        chunks = narration_chunks(script)
        self.assertEqual(' '.join(c.text for c in chunks).split(), script.split())
        for c in chunks: self.assertEqual(c.text, script[c.start:c.end])

    def test_valid_format_does_not_bypass_source_key_or_cefr_rejection(self):
        for flag in ('pdf_support', 'keys_supported', 'cefr_suitable', 'audio_answerable', 'no_hidden_obligations'):
            with self.subTest(flag=flag), Harness('C2') as h:
                set_script(h, SCRIPTS['paragraphs'])
                h.decision[flag] = False
                self.assertEqual(h.generate().status_code, 422)
                self.assertIsNone(h.row)
                self.assertEqual(len(h.calls), 4)
        # A grammatical worksheet-style script is still not certified as a
        # lesson by a local format pass. The mandatory semantic verdict can veto it.
        with Harness() as h:
            set_script(h, 'Read the passage before you choose an answer. Check the details in every option. Write your choices in the spaces provided. Review the questions when you finish.')
            h.decision['verdict'] = 'UNSUPPORTED'
            self.assertEqual(h.generate().status_code, 422)
            self.assertIsNone(h.row)
            self.assertEqual(len(h.calls), 4)

    def test_script_diagnostic_rejects_arbitrary_text_and_is_non_interfering(self):
        trace = diag.Trace(); trace.data['skill'] = 'listening'; token = diag._current.set(trace)
        try:
            diag.begin_attempt(1); observe.observe('attempt')
            observe.observe('script_rejection', code='PRIVATE_SCRIPT_TEXT')
            self.assertIsNone(trace.data['listening_native']['attempts'][0]['script_validation_reason'])
        finally: diag._current.reset(token)
        with patch.object(observe, '_observe', side_effect=RuntimeError('PRIVATE_OBSERVER_FAILURE')), Harness() as h:
            set_script(h, SCRIPTS['paragraphs'])
            self.assertEqual(h.generate().status_code, 200)
            self.assertEqual(len(h.calls), 2)

    def test_valid_spoken_formats_reach_verifier_and_keep_exact_script(self):
        for name, script in SCRIPTS.items():
            with self.subTest(name=name), Harness('C2') as h:
                set_script(h, script)
                original = copy.deepcopy(h.data)
                canonical = canonical_candidate(h.data, 'script')
                self.assertEqual(canonical['script'], script)
                self.assertEqual(h.data, original)
                pdf = synthetic_pdf(script.replace('\n', ' ').replace('“', '"').replace('”', '"'))
                with patch('app.services.supabase_service.supabase_download_object', return_value=pdf):
                    response = h.generate()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(h.calls), 2)
                candidate = json.loads(h.calls[1]['input'][0]['content'][1]['text'])['candidate']
                self.assertEqual(candidate['script'], script)
                if not parse_turns(script):
                    chunks = narration_chunks(script)
                    self.assertEqual(' '.join(c.text for c in chunks).split(), script.split())
                    self.assertLessEqual(len(chunks), 6)
                self.assertEqual(h.prepare().status_code, 200)
                result = h.evaluate()
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json()['score'], 100)
                self.assertEqual(result.json()['review']['transcript'], script)
                self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), result.json())
                self.assertEqual(len(h.calls), 2)

    def test_narration_dialogue_at_all_six_levels(self):
        for level in native.LEVELS:
            for name in ('paragraphs', 'dialogue'):
                with self.subTest(level=level, name=name), Harness(level) as h:
                    set_script(h, SCRIPTS[name])
                    self.assertEqual(h.generate().status_code, 200)
                    self.assertEqual(len(h.calls), 2)


if __name__ == '__main__': unittest.main()
