from tts_reuse_test_support import ColdAudioCache
"""Invented audio/source fixtures only; no provider or live database calls."""
import asyncio
from fractions import Fraction
from io import BytesIO
import json
from pathlib import Path
import struct
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

from app.core.config import settings
from app.services import listening_audio as audio
from app.services.listening_source import validate_script

SCRIPT = "Sarah: I wake up at five and prepare breakfast for my family.\nKevin: That is early. I usually get up at seven.\nSarah: We have time to walk to the station together."


def fixture(seconds=.1, value=1000):
    return audio.encode_mp3(struct.pack('<h', value) * int(audio.RATE * seconds))


class ParserTests(unittest.TestCase):
    def test_stable_sarah_kevin(self):
        turns = audio.parse_turns(SCRIPT)
        self.assertEqual([t.voice for t in turns], ['nova', 'onyx', 'nova'])
        self.assertEqual(turns, audio.parse_turns(SCRIPT))

    def test_numbered_speakers(self):
        source = SCRIPT.replace('Sarah', 'Speaker 1').replace('Kevin', 'Speaker 2')
        validate_script(source)
        turns = audio.parse_turns(source)
        self.assertEqual([t.speaker for t in turns], ['Speaker 1', 'Speaker 2', 'Speaker 1'])
        self.assertEqual([t.voice for t in turns], ['nova', 'onyx', 'nova'])

    def test_numbered_labels_do_not_inflate_english_suitability(self):
        with self.assertRaises(ValueError):
            validate_script('\n'.join(f'Speaker {i}: Hi.' for i in range(12)))

    def test_exact_source_order_and_multiline(self):
        source = "Teacher:\nI paid 12.50 for the book.\nIt arrived today.\nStudent: That's good!"
        turns = audio.parse_turns(source)
        self.assertEqual([t.text for t in turns], ['I paid 12.50 for the book.\nIt arrived today.', "That's good!"])
        self.assertEqual([t.speaker for t in turns], ['Teacher', 'Student'])
        self.assertTrue(all(t.text in source for t in turns))
        self.assertTrue(all(t.speaker + ':' not in t.text for t in turns))

    def test_prose_punctuation_does_not_infer_dialogue(self):
        self.assertEqual(audio.parse_turns('I arrived at 12:30. "Hello!" she said.'), ())
        self.assertEqual(audio.parse_turns('He said: We have time to walk to the station together.'), ())

    def test_ambiguous_and_empty_fail_closed(self):
        for source in ['Prose first.\nSarah: Hello.', 'Sarah:\nKevin: Hello.',
                       'Sarah: Hello. Kevin: Goodbye.', 'Sarah: Hello.\nkevin: Goodbye.',
                       'Sarah: Hello.\nSpeaker_2: Goodbye.',
                       'sarah: Hello.\nkevin: Goodbye.']:
            with self.subTest(source=source), self.assertRaises(ValueError):
                audio.parse_turns(source)

    def test_bounded_turns_and_text(self):
        for source in ['S: Hello.\n' * 25, 'a' * 3001]:
            with self.assertRaises(ValueError): audio.parse_turns(source)

    def test_deterministic_reuse_after_voice_limit(self):
        turns = audio.parse_turns('\n'.join(f'Speaker {i}: Hello there.' for i in range(8)))
        self.assertEqual(turns[0].voice, turns[6].voice)
        self.assertEqual(len(set(t.voice for t in turns)), 6)


class SynthesisTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    def client(self, segments):
        speech = AsyncMock(side_effect=[NS(read=lambda b=b: b, headers={'content-type': 'audio/mpeg'}) for b in segments])
        return NS(audio=NS(speech=NS(create=speech))), speech

    async def test_dialogue_real_codec_single_mp3_duration_and_order(self):
        parts = [fixture(value=v) for v in [1000, 2000, 3000]]
        client, speech = self.client(parts)
        narrator = AsyncMock()
        with patch('app.services.listening_audio.provider._get_client', return_value=client):
            result = await audio.generate_listening_audio(SCRIPT, 'B1', narrator)
        narrator.assert_not_called()
        self.assertEqual([c.kwargs['input'] for c in speech.await_args_list], [t.text for t in audio.parse_turns(SCRIPT)])
        self.assertEqual([c.kwargs['voice'] for c in speech.await_args_list], ['nova', 'onyx', 'nova'])
        self.assertEqual([c.kwargs['response_format'] for c in speech.await_args_list], ['mp3'] * 3)
        pcm = audio.decode_mp3(result)
        # 3 x 100ms + 2 x 200ms pauses, independently decoded container.
        self.assertAlmostEqual(len(pcm) / (2 * audio.RATE), .7, delta=.03)
        samples = struct.unpack('<' + 'h' * (len(pcm) // 2), pcm)
        for second, expected in [(.05, 1000), (.35, 2000), (.65, 3000)]:
            # Two lossy MP3 encodings attenuate this invented DC signal slightly.
            self.assertAlmostEqual(samples[int(second * audio.RATE)], expected * .90, delta=150)
        self.assertLess(abs(samples[int(.20 * audio.RATE)]), 100)
        import av
        with av.open(BytesIO(result), format='mp3') as container:
            self.assertEqual(len(container.streams.audio), 1)
            self.assertIsNotNone(container.duration)
        self.assertTrue(result.startswith(b'ID3') or result[0] == 255)

    async def test_prose_listening_narrator_contract(self):
        narrator = AsyncMock(return_value=b'narrator boundary fixture')
        source = 'The family arrives home after their morning school lessons. They prepare their evening dinner together in the kitchen.'
        client,speech=self.client([fixture()])
        with patch.object(settings,'LISTENING_NARRATOR_VOICE','alloy'), patch('app.services.listening_audio.provider._get_client',return_value=client):
            result = await audio.generate_listening_audio(source, 'A2', narrator)
        narrator.assert_not_called()
        self.assertEqual(speech.await_args.kwargs['input'],source)
        self.assertEqual(speech.await_args.kwargs['voice'],'alloy')
        self.assertIsInstance(result,bytes)

    async def test_middle_failure_never_returns_partial_audio_or_calls_later_turn(self):
        good = NS(read=lambda: fixture(), headers={})
        speech = AsyncMock(side_effect=[good, RuntimeError('private provider detail'), good])
        client = NS(audio=NS(speech=NS(create=speech)))
        with patch('app.services.listening_audio.provider._get_client', return_value=client):
            with self.assertRaisesRegex(RuntimeError, '^Listening audio could not be generated.$'):
                await audio.generate_listening_audio(SCRIPT, 'B1', AsyncMock())
        self.assertEqual(speech.await_count, 2)

    async def test_fake_mp3_header_rejected_without_retry_or_partial_audio(self):
        client, speech = self.client([b'ID3\x04\0\0\0\0\0\0broken', fixture(), fixture()])
        with patch('app.services.listening_audio.provider._get_client', return_value=client):
            with self.assertRaises(RuntimeError): await audio.generate_listening_audio(SCRIPT, 'B1', AsyncMock())
        self.assertGreaterEqual(speech.await_count, 1)
        self.assertLessEqual(speech.await_count, 3)  # Immediate validation can cancel remaining bounded work.

    async def test_wrong_media_type_rejected(self):
        speech = AsyncMock(return_value=NS(headers={'content-type': 'text/html'}, read=lambda: fixture()))
        with patch('app.services.listening_audio.provider._get_client', return_value=NS(audio=NS(speech=NS(create=speech)))):
            with self.assertRaises(RuntimeError): await audio.generate_listening_audio(SCRIPT, 'B1', AsyncMock())

    async def test_truncated_container_rejected_during_acquisition_without_retry(self):
        complete = fixture(1)
        client, speech = self.client([complete[:len(complete) // 2], fixture(), fixture()])
        with patch('app.services.listening_audio.provider._get_client', return_value=client):
            with self.assertRaises(RuntimeError): await audio.generate_listening_audio(SCRIPT, 'B1', AsyncMock())
        self.assertGreaterEqual(speech.await_count, 1)
        self.assertLessEqual(speech.await_count, 3)  # Immediate validation can cancel remaining bounded work.

    async def test_ambiguity_rejected_before_provider(self):
        with patch('app.services.listening_audio.provider._get_client') as client:
            with self.assertRaises(ValueError): await audio.generate_listening_audio('Sarah:\nKevin: Hello.', 'B1', AsyncMock())
        client.assert_not_called()


class PreservationTests(unittest.TestCase):
    def test_l3_scope_preserves_reading_generation_scoring_storage_and_migrations(self):
        # Rebase obsolete task-scope snapshots onto the approved checkpoint.
        # Full production inventory, exact deltas and mutation controls remain.
        from validator_hardening_preservation_support import assert_checkpoint_preserved
        assert_checkpoint_preserved(self)


class SessionSecurityTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY
        self.app = app; app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app)
        self.addCleanup(self.client.close); self.addCleanup(app.dependency_overrides.clear)

    def request(self, *, owner=None, active=True, error=None):
        from test_phase16_security import ACTIVE, USER, SESSION
        identity = {'id': SESSION, 'student_id': owner or USER}

        def read_row(table, filters, columns):
            if table == 'practice_sessions':
                if columns == 'id,student_id':
                    self.assertEqual(filters, {'id': SESSION})
                    return identity
                self.assertEqual(filters, {'id': SESSION, 'student_id': USER})
                return {**identity, 'skill': 'listening', 'cefr_level_at_session': 'B1'}
            self.assertEqual(table, 'exercise_questions')
            return {'reading_passage': SCRIPT}

        with patch('app.core.authorization.supabase_get_one', return_value={**ACTIVE, 'status': 'Active' if active else 'Inactive'}), \
             patch('app.routes.tts.supabase_get_one', side_effect=read_row) as read, \
             patch('app.routes.tts.generate_listening_audio', new_callable=AsyncMock, return_value=fixture(), side_effect=error) as synth:
            response = self.client.post(f'/api/ai/tts/session/{SESSION}', json={'script': 'Client forgery', 'voice': 'fable'})
        return response, read, synth

    def test_owned_saved_script_cefr_private_mp3_contract(self):
        response, _, synth = self.request()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['content-type'], 'audio/mpeg')
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(synth.await_args.args[:2], (SCRIPT, 'B1'))
        self.assertNotIn(SCRIPT.encode(), response.content)
        self.assertNotIn(b'correct_index', response.content)

    def test_wrong_owner_before_script_or_synthesis(self):
        from test_phase16_security import OTHER
        response, read, synth = self.request(owner=OTHER)
        self.assertEqual(response.status_code, 403); self.assertEqual(read.call_count, 1); synth.assert_not_called()

    def test_inactive_before_synthesis(self):
        response, read, synth = self.request(active=False)
        self.assertEqual(response.status_code, 403); read.assert_not_called(); synth.assert_not_called()

    def test_partial_failure_is_controlled_502(self):
        response, _, _ = self.request(error=RuntimeError('private transcript'))
        self.assertEqual(response.status_code, 502)
        self.assertNotIn('private transcript', response.text)


if __name__ == '__main__': unittest.main()
