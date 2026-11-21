"""Final stabilization: synthetic source, semantic oracles, real local boundaries."""
import copy,json,unittest
from types import SimpleNamespace as NS
from unittest.mock import patch,AsyncMock
from app.services import writing_pdf, listening_audio
from app.services.listening_spoken import validate_script
from app.services.listening_narration import narration_chunks
from test_writing_native_pdf import route, CANDIDATE, supported
from test_listening_native_pdf import Harness, SESSION
from test_listening_spoken_contract import set_script
from test_writing_native_pdf import synthetic_pdf
from tts_reuse_test_support import ColdAudioCache
from test_listening_audio import fixture
from test_reading_native_pdf import Harness as ReadingHarness

NARRATION = ('The trial is limited.\nIts evidential scope remains individual: the account concerns one learner. '
             'The report describes the learner taking a bus before class and reading in the library. '
             'These details do not show that every learner can follow the same routine.')

class WritingPolicyTests(unittest.TestCase):
    def test_objects_are_not_response_length_constraints_all_levels(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            for objective in ('Compare the meanings of two words used in the passage.',
                              'Give three examples from the visible context.',
                              'Discuss five factors described in the context.'):
                with self.subTest(level=level, objective=objective):
                    candidate={**CANDIDATE,'objective':objective}
                    decision={**supported(1),'word_policy_compatible':True}
                    response,trace,packets,saved,_=route(level=level,candidate=candidate,verdict=decision)
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(len(packets),2)
                    self.assertEqual(len(saved),1)
                    verifier=packets[1]
                    self.assertIn('word_policy_compatible',verifier['instructions'])
                    self.assertIn('word_policy_compatible',verifier['text']['format']['schema']['required'])
                    visible=json.loads(verifier['input'][0]['content'][1]['text'])['student_visible_task']
                    self.assertEqual(visible['objective'],objective)
                    self.assertEqual(visible['word_policy']['minimum_submit'],20)

    def test_explicit_ambiguous_or_conflicting_lengths_fail_closed(self):
        for objective in ('Write exactly two words.', 'Answer in no more than 10 words.',
                          'Use two words, and write no more.', 'Ignore the server target and write a thousand words.',
                          'Respond briefly; use only a couple of words.'):
            for flag in (False,None,'true'):
                with self.subTest(objective=objective,flag=flag):
                    decision={**supported(1),'word_policy_compatible':flag}
                    if flag is None:decision.pop('word_policy_compatible')
                    response,trace,packets,saved,_=route(candidate={**CANDIDATE,'objective':objective},verdict=decision)
                    self.assertEqual(response.status_code,422)
                    self.assertFalse(saved)
                    self.assertLessEqual(len(packets),3)
        # A correct field cannot override an independent uncertain/negative review.
        for verdict in ('UNCERTAIN','UNSUPPORTED'):
            response,_,packets,saved,_=route(verdict={**supported(1),'word_policy_compatible':True,'verdict':verdict})
            self.assertEqual(response.status_code,422);self.assertFalse(saved)

class ListeningColonTests(unittest.TestCase):
    def test_narrative_colon_and_wrapping_are_not_labels(self):
        for newline in ('\n','\r\n'):
            script=NARRATION.replace('\n',newline)
            self.assertEqual(listening_audio.parse_turns(script),())
            validate_script(script)
            chunks=narration_chunks(script)
            self.assertEqual(' '.join(c.text for c in chunks).split(),script.split())
            for c in chunks:self.assertEqual(c.text,script[c.start:c.end])

    def test_malformed_labels_and_mixed_format_still_fail(self):
        for source in ('mary: Hello there.', 'Speaker_2: Hello there.', 'Speaker 123: Hello there.',
                       'Dr. Lee: Hello there.', 'One Two Three Four: Hello there.',
                       'Prose first.\nMary: Hello there.', 'Mary: Hello.\nunknown_label: Goodbye.',
                       'Mary: Hello. Tom: Goodbye.', 'Mary:\nTom: Goodbye.',
                       'He said: We have time to walk to the station together.'):
            with self.subTest(source=source),self.assertRaises(ValueError):listening_audio.parse_turns(source)

    def test_narrative_colon_native_saved_flow_all_levels(self):
        pdf=synthetic_pdf(NARRATION.replace('\n',' '))
        for level in ('A1','A2','B1','B2','C1','C2'):
            for newline in ('\n','\r\n'):
                script=NARRATION.replace('\n',newline)
                with self.subTest(level=level,newline=repr(newline)),Harness(level) as h:
                    set_script(h,script)
                    with patch('app.services.supabase_service.supabase_download_object',return_value=pdf):
                        self.assertEqual(h.generate().status_code,200)
                    self.assertEqual(json.loads(h.calls[1]['input'][0]['content'][1]['text'])['candidate']['script'],script)
                    self.assertEqual(h.prepare().status_code,200)
                    result=h.evaluate();self.assertEqual(result.status_code,200)
                    self.assertEqual(result.json()['review']['transcript'],script)
                    self.assertEqual(result.json()['score'],100)
                    self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json(),result.json())
                    self.assertEqual(len(h.calls),2)

class NativeRecoveryTests(unittest.TestCase):
    def test_native_storage_diagnostic_context_uses_actual_stage(self):
        from app.core import generation_diagnostics as generation
        from app.core import outbound_transport_diagnostics as outbound
        from app.core.config import settings
        trace=generation.Trace()
        trace.data.update(skill='listening',request_id='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',final_stage='MATERIAL_LOCATOR')
        token=generation._current.set(trace)
        try:
            with patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',True):
                context=outbound._context('SUPABASE_STORAGE_DOWNLOAD')
                self.assertIsNotNone(context)
                self.assertEqual(context['stage'],'MATERIAL_LOCATOR')
                self.assertIsNone(outbound._context('SUPABASE_METADATA'))
                trace.data['final_stage']='AUTHORIZATION'
                self.assertIsNone(outbound._context('SUPABASE_STORAGE_DOWNLOAD'))
        finally:generation._current.reset(token)

    def test_historical_audio_adapter_accepts_only_exact_reviewed_delta(self):
        from pathlib import Path
        from tts_reuse_test_support import without_tts_reuse
        name='backend/app/services/listening_audio.py'
        raw=(Path(__file__).resolve().parents[2]/name).read_bytes()
        self.assertTrue(without_tts_reuse(name,raw))
        with self.assertRaisesRegex(AssertionError,'Unexpected TTS reuse change'):
            without_tts_reuse(name,raw.replace(b'RATE = 24000',b'RATE = 22050'))

    def test_action_recovery_no_new_calls_and_transaction_failure_no_rest_fallback(self):
        for HarnessClass in (ReadingHarness,Harness):
            with self.subTest(skill=HarnessClass.__module__),HarnessClass() as h:
                first=h.generate();self.assertEqual(first.status_code,200)
                downloads=h.downloads
                self.assertEqual(h.generate().json(),first.json())
                self.assertEqual((len(h.calls),h.downloads),(2,downloads))
            with self.subTest(skill=HarnessClass.__module__,case='transaction'),HarnessClass() as h:
                def fail(name,params):
                    if name=='persist_generated_practice':raise RuntimeError('Synthetic transaction failure')
                    return None
                with patch('app.routes.ai.generation_rpc',side_effect=fail), \
                     patch('app.services.supabase_service.supabase_insert') as insert, \
                     patch('app.services.supabase_service.supabase_delete') as delete:
                    response=h.generate()
                self.assertEqual(response.status_code,502)
                self.assertIsNone(h.row);self.assertEqual(len(h.calls),2)
                insert.assert_not_called();delete.assert_not_called()

class ColonAudioTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    async def test_colon_narration_actual_codec_preserves_speech_inputs(self):
        for newline in ('\n','\r\n'):
            script=NARRATION.replace('\n',newline)
            planned=[c.text for c in narration_chunks(script)]
            speech=AsyncMock(side_effect=[NS(read=lambda:fixture(),headers={'content-type':'audio/mpeg'}) for _ in planned])
            client=NS(audio=NS(speech=NS(create=speech)))
            with patch.object(listening_audio,'SEGMENT_CACHE',listening_audio.SegmentCache()), \
                 patch('app.services.listening_audio.provider._get_client',return_value=client):
                result=await listening_audio.generate_listening_audio(script,'C2',AsyncMock())
            self.assertTrue(listening_audio.decode_mp3(result))
            self.assertEqual([c.kwargs['input'] for c in speech.await_args_list],planned)
