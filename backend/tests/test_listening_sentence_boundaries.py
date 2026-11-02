"""Synthetic sentence-boundary regression, not historical GPT reconstruction."""
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch, AsyncMock
from app.services import listening_spoken as spoken, listening_audio as audio
from app.services.listening_narration import narration_chunks
from app.services.generation_format import canonical_candidate
from app.core import generation_diagnostics as diag, listening_generation_diagnostics as observe
from test_listening_native_pdf import Harness, SESSION
from test_listening_spoken_contract import set_script
from test_writing_native_pdf import synthetic_pdf
from test_listening_audio import fixture
from tts_reuse_test_support import ColdAudioCache

SCRIPTS = {
    'numbered_trial': 'The researchers repeated trial No. 2.\n\nLeaves use sunlight to make food. Roots take water from soil. The report keeps its claims provisional because the trial was small.',
    'numeric_time_reply': 'Mary: Leaves use sunlight to make food. When does our class review the report?\nTom: 9:30.\nMary: We will explain how roots take water from the soil before the class ends.',
    'numeric_reply': 'Mary: Leaves use sunlight to make food. Which trial is being reviewed in class?\nTom: 2.\nMary: We will explain how roots take water from the soil before the class ends.',
    'quoted_short_reply': 'Mary: Leaves use sunlight to make food. Should we discuss the report in class?\nTom: "Yes."\nMary: We will explain how roots take water from the soil before the class ends.',
    'spaced_ellipsis': 'The authors pause . . . before describing how leaves use sunlight to make food. Roots take water from the soil. The report remains provisional because the trial was small.',
    'initials_quotes': '“Leaves use sunlight to make food,” Dr. A. Lee explained.\n\nJ. R. Smith noted that roots take water from soil. “The report is provisional,” she added.',
    'nested_parentheses': 'Leaves use sunlight to make food (as noted in trial No. 2).\n\nRoots take water from soil. The report presents the result as provisional (not as a final decision).',
    'wrapped_rhetorical': 'How do plants obtain the food they need? Their leaves use\nsunlight to make food.\n\nRoots take water from soil. The water reaches the leaves and helps the plant grow.',
}


class SentenceBoundaryTests(unittest.TestCase):
    def test_actual_cutoffs_and_punctuation_only_units_remain_rejected_with_safe_details(self):
        base = SCRIPTS['numbered_trial']
        cases = {
            'PENDING_AT_PARAGRAPH': 'The report says the leaves use sunlight and\n\n' + base,
            'PUNCTUATION_ONLY_UNIT': base + ' .',
            'TRAILING_UNTERMINATED_TEXT': base + ' The report suggests',
        }
        for detail, script in cases.items():
            with self.subTest(detail=detail), Harness('C2') as h:
                set_script(h, script)
                traces = []
                with patch.object(diag, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                    self.assertEqual(h.generate().status_code, 422)
                self.assertEqual(len(h.calls), 2)
                self.assertIsNone(h.row)
                record = traces[-1]['listening_native']
                for attempt in record['attempts']:
                    self.assertEqual(attempt['local_validation_rejection_code'], 'SCRIPT_INVALID')
                    self.assertEqual(attempt['script_validation_reason'], 'SCRIPT_INCOMPLETE_SENTENCE')
                    self.assertEqual(attempt['script_parser_reason'], detail)
                    self.assertFalse(attempt['verifier_call_started'])
                retry = json.loads(h.calls[1]['input'][0]['content'][1]['text'])
                self.assertEqual(retry['previous_rejection']['script_parser_reason'], detail)
                self.assertNotIn(script, json.dumps(record))
        with self.assertRaises(spoken.ScriptInvalid):
            spoken.validate_script(SCRIPTS['numeric_time_reply'].replace('9:30.', '9:30'))

    def test_abbreviation_hints_do_not_inflate_a_single_sentence(self):
        text = 'Dr. A. Smith explained that the leaves use sunlight to make food while the roots take water from the soil.'
        self.assertEqual(spoken._units(text), [(0, len(text))])
        with self.assertRaises(spoken.ScriptInvalid) as caught: spoken.validate_script(text)
        self.assertEqual(caught.exception.script_reason, 'SCRIPT_SENTENCE_COUNT')
        text = 'The report discusses vitamin A. The committee will read the findings before making its final decision.'
        self.assertEqual(len(spoken._units(text)), 2)

    def test_legacy_pdf_splitter_is_not_used_and_diagnostics_do_not_leak_arbitrary_text(self):
        with patch('app.services.listening_source._spans', side_effect=AssertionError('LEGACY_SPLITTER_FORBIDDEN')):
            spoken.validate_script(SCRIPTS['numbered_trial'])
            self.assertTrue(narration_chunks(SCRIPTS['numbered_trial']))
        trace = diag.Trace(); trace.data['skill'] = 'listening'; token = diag._current.set(trace)
        try:
            diag.begin_attempt(1); observe.observe('attempt')
            observe.observe('script_parser_rejection', code='PRIVATE_MODEL_TEXT')
            self.assertIsNone(trace.data['listening_native']['attempts'][0]['script_parser_reason'])
        finally: diag._current.reset(token)

    def test_complete_native_formats_and_number_replies_reach_verifier_unchanged(self):
        for name, script in SCRIPTS.items():
            with self.subTest(name=name), Harness('C2') as h:
                set_script(h, script)
                original = copy.deepcopy(h.data)
                self.assertEqual(canonical_candidate(h.data, 'script')['script'], script)
                self.assertEqual(h.data, original)
                pdf = synthetic_pdf(script.replace('\n', ' ').replace('“', '"').replace('”', '"'))
                with patch('app.services.supabase_service.supabase_download_object', return_value=pdf):
                    self.assertEqual(h.generate().status_code, 200)
                self.assertEqual(len(h.calls), 2)
                packet = json.loads(h.calls[1]['input'][0]['content'][1]['text'])
                self.assertEqual(packet['candidate']['script'], script)
                self.assertEqual(h.prepare().status_code, 200)
                result = h.evaluate()
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json()['score'], 100)
                self.assertEqual(result.json()['review']['transcript'], script)
                self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), result.json())
                self.assertEqual(len(h.calls), 2)

    def test_narration_and_dialogue_across_six_levels(self):
        for level in ('A1', 'A2', 'B1', 'B2', 'C1', 'C2'):
            for name in ('numbered_trial', 'numeric_time_reply'):
                with self.subTest(level=level, name=name), Harness(level) as h:
                    set_script(h, SCRIPTS[name])
                    self.assertEqual(h.generate().status_code, 200)
                    self.assertEqual(len(h.calls), 2)

    def test_audio_spans_cover_every_nonwhitespace_character_exactly(self):
        for script in SCRIPTS.values():
            with self.subTest(script=script):
                spoken.validate_script(script)
                turns = audio.parse_turns(script)
                if turns:
                    self.assertTrue(all(t.text in script for t in turns))
                    continue
                units = spoken._units(script)
                cursor = 0
                for start, end in units:
                    self.assertFalse(script[cursor:start].strip())
                    self.assertTrue(script[start:end].strip())
                    cursor = end
                self.assertFalse(script[cursor:].strip())
                chunks = narration_chunks(script)
                self.assertLessEqual(len(chunks), 6)
                self.assertEqual(''.join(''.join(c.text for c in chunks).split()), ''.join(script.split()))
                for c in chunks: self.assertEqual(c.text, script[c.start:c.end])


class ActualAudioTests(ColdAudioCache, unittest.IsolatedAsyncioTestCase):
    async def test_new_boundaries_work_with_real_local_codec_and_mock_speech(self):
        for name in ('numbered_trial', 'numeric_time_reply'):
            with self.subTest(name=name):
                script = SCRIPTS[name]
                turns = audio.parse_turns(script)
                planned = [t.text for t in turns] if turns else [c.text for c in narration_chunks(script)]
                speech = AsyncMock(side_effect=[NS(read=lambda: fixture(), headers={'content-type': 'audio/mpeg'}) for _ in planned])
                client = NS(audio=NS(speech=NS(create=speech)))
                with patch('app.services.listening_audio.provider._get_client', return_value=client):
                    result = await audio.generate_listening_audio(script, 'C2', AsyncMock())
                self.assertTrue(audio.decode_mp3(result))
                self.assertEqual([c.kwargs['input'] for c in speech.await_args_list], planned)


if __name__ == '__main__': unittest.main()
