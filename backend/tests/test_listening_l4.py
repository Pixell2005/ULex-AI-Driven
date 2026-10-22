from tts_reuse_test_support import ColdAudioCache
"""Invented sources, real local codecs and SDK MockTransport; no paid calls."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch

from app.core.config import settings
from app.core import listening_tts_diagnostics as diag
from app.services import listening_audio as audio
from app.services.listening_delivery import configuration, speech_arguments
from app.services.listening_narration import narration_chunks, MAX_CHUNKS
from app.services.listening_quality import reference_ranges, assess, observe
from app.services.listening_source import select_listening_script, validate_script
from test_phase16f1_generation import SOURCE
from test_listening_source import DIALOGUE
from test_listening_audio import SCRIPT, fixture

GLOSSARY = ('zindle\nverb\nto carry something across a bridge.\n'
            'tarnet\nnoun\na person who looks after a garden.\n'
            'plimble\nadjective\nused to describe a quiet place.\n')
EXPLANATORY = ('A garden is a place where plants grow. The garden is often near a house. '
               'Its flowers are useful because they provide food for insects. '
               'The insects are important because they help plants produce seeds. '
               'These seeds are the beginning of new plants.')
PARAGRAPHS = (SOURCE + '\n\nMaya returns to the garden after lunch. '
              'She waters the flowers with her friend. The garden looks bright in the afternoon. '
              'Her friend carries a small watering can. They enjoy the peaceful garden together.')


class QualityTests(unittest.TestCase):
    def rejected(self, source):
        with self.assertRaises(ValueError): select_listening_script(source)

    def test_unknown_headwords_repeated_pos_structure(self):
        self.assertTrue(reference_ranges(GLOSSARY))
        self.rejected(GLOSSARY)

    def test_glossary_without_definition_punctuation(self):
        self.rejected(GLOSSARY.replace('.', ''))

    def test_wrapped_dictionary_definitions_never_bridge(self):
        self.rejected(GLOSSARY.replace('across a bridge.', 'across\na bridge.'))

    def test_prose_preface_cannot_make_glossary_natural(self):
        self.rejected('Students attend lectures from Monday to Friday.\n' + GLOSSARY)

    def test_repeated_short_reference_entries(self):
        source = 'zindle: to carry something across a bridge.\ntarnet: a person who visits a garden.\nplimble: used to describe a quiet place.'
        self.assertTrue(reference_ranges(source)); self.rejected(source)

    def test_vertical_definitions_without_pos(self):
        source = 'zindle\nto carry something across a bridge.\ntarnet\na person who visits a garden.\nplimble\nused to describe a quiet place.'
        self.assertTrue(reference_ranges(source)); self.rejected(source)

    def test_label_value_table_options_and_bare_term_structures(self):
        for text in ['Word: zindle\nMeaning: a useful place\nExample: They visit the place.',
                     'A. She carries a bag.\nB. He waters flowers.\nC. They enjoy mornings.',
                     'term|meaning|example\nzindle|a place|the place\ntarnet|a person|the person',
                     'zindle\ntarnet\nplimble\nmarnot']:
            with self.subTest(structure=text[:10]): self.assertTrue(reference_ranges(text))

    def test_pos_word_alone_does_not_reject_natural_prose(self):
        text = SOURCE.replace('blue bag', 'blue bag with a noun written on it')
        self.assertFalse(reference_ranges(text))
        self.assertEqual(select_listening_script(text).text, text)

    def test_natural_five_sentence_prose(self):
        self.assertEqual(select_listening_script(SOURCE).text, SOURCE)
        self.assertEqual(assess(SOURCE, False).kind, 'NATURAL_PROSE')

    def test_connected_explanation(self):
        self.assertEqual(select_listening_script(EXPLANATORY).text, EXPLANATORY)
        self.assertEqual(assess(EXPLANATORY, False).kind, 'EXPLANATORY_PROSE')

    def test_dialogue_outweighs_prose_and_novelty_seed(self):
        source = EXPLANATORY + '\nPage 2\n' + SOURCE + '\nPage 3\n' + DIALOGUE + '\n\n' + GLOSSARY
        for action in range(20):
            choice = select_listening_script(source, owner_id='synthetic', action_id=str(action))
            self.assertEqual(choice.text, DIALOGUE)
            self.assertEqual(source[choice.start:choice.end], DIALOGUE)

    def test_repeated_dialogue_names_with_definition_like_openings(self):
        text=('Maya: A bus arrives before nine because the station opens early.\n'
              'Tom: A train stops near the garden every morning.\n'
              'Maya: A bus carries students to the campus.\n'
              'Tom: A ticket costs five dollars for the short journey.')
        self.assertFalse(reference_ranges(text))
        self.assertEqual(select_listening_script(text).text,text)

    def test_prose_outweighs_explanation(self):
        source = EXPLANATORY + '\nPage 2\n' + SOURCE
        self.assertEqual(select_listening_script(source).text, SOURCE)

    def test_instruction_and_glossary_boundaries_preserve_exact_slice(self):
        source = GLOSSARY + '\nAnswer the questions below.\n' + SOURCE + '\n' + GLOSSARY
        choice = select_listening_script(source)
        self.assertEqual(choice.text, SOURCE)
        self.assertEqual(source[choice.start:choice.end], SOURCE)

    def test_glossary_only_fails_before_client(self):
        import asyncio
        from app.services.openai_service import generate_exercise
        with patch('app.services.openai_service._get_client') as client:
            with self.assertRaises(ValueError): asyncio.run(generate_exercise(GLOSSARY, 'B1', 'listening'))
        client.assert_not_called()

    def test_numbers_not_reference_entries(self):
        text = SOURCE.replace('Monday', 'Monday at 12:30').replace('blue bag', 'blue bag costing 12.50 dollars')
        self.assertEqual(select_listening_script(text).text, text)

    def test_unconnected_examples_fail_quality(self):
        text = ('Rita cooks breakfast before sunrise. The airport serves several cities. '
                'Ocean waves damage wooden boats. Electric lamps illuminate distant streets. '
                'Children collect colorful stones.')
        self.assertIsNone(assess(text, False)); self.rejected(text)

    def test_related_paragraphs_exact_and_unrelated_separate(self):
        self.assertEqual(select_listening_script(PARAGRAPHS).text, PARAGRAPHS)
        from test_listening_context import STORY
        source = SOURCE + '\n\n' + STORY
        self.assertIn(select_listening_script(source).text, [SOURCE,STORY])

    def test_instructions_cannot_bridge_short_prose(self):
        source = SOURCE[:SOURCE.index('Rain')] + '\nAnswer the questions below.\n' + SOURCE[SOURCE.index('Rain'):]
        self.rejected(source)

    def test_quality_diagnostics_aggregate_only(self):
        from app.core import generation_diagnostics as generation
        trace = NS(data={}); token = generation._current.set(trace)
        try:
            observe(assess(SOURCE, False), rejections={'GLOSSARY_PATTERN':9999, 'PRIVATE_SOURCE':2})
            encoded = json.dumps(trace.data)
            self.assertNotIn('Maya', encoded); self.assertNotIn('PRIVATE_SOURCE', encoded)
            self.assertEqual(trace.data['listening_source_quality']['rejections']['GLOSSARY_PATTERN'],600)
        finally: generation._current.reset(token)


class PacingTests(unittest.TestCase):
    def test_complete_sentence_groups_exact_word_order(self):
        chunks = narration_chunks(SOURCE)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(' '.join(c.text for c in chunks).split(), SOURCE.split())
        for c in chunks:
            self.assertEqual(c.text, SOURCE[c.start:c.end]); self.assertTrue(c.text.endswith('.'))
        self.assertEqual([c.pause_ms for c in chunks], [0,250])

    def test_pdf_wrap_does_not_create_pause(self):
        wrapped = SOURCE.replace('blue bag', 'blue\nbag')
        self.assertEqual(len(narration_chunks(wrapped)),len(narration_chunks(SOURCE)))
        self.assertIn('blue\nbag', narration_chunks(wrapped)[0].text)

    def test_paragraph_pause_longer_than_chunk_sentence_pause(self):
        chunks = narration_chunks(PARAGRAPHS)
        self.assertIn(550,[c.pause_ms for c in chunks]); self.assertIn(250,[c.pause_ms for c in chunks])
        self.assertEqual(' '.join(c.text for c in chunks).split(),PARAGRAPHS.split())
        paragraph_start = PARAGRAPHS.index('Maya returns')
        self.assertEqual(next(c.pause_ms for c in chunks if c.start==paragraph_start),550)

    def test_long_passage_bounded_without_truncation(self):
        source = ' '.join([SOURCE]*8)
        chunks = narration_chunks(source)
        self.assertLessEqual(len(chunks),MAX_CHUNKS)
        self.assertEqual(' '.join(c.text for c in chunks).split(),source.split())

    def test_excess_paragraphs_fail_before_provider(self):
        with self.assertRaises(ValueError): narration_chunks('\n\n'.join([SOURCE]*7))

    def test_discontinuity_cannot_be_silently_omitted(self):
        with self.assertRaises(ValueError): narration_chunks(SOURCE+'\nPage 2\n'+SOURCE)

    def test_safe_delivery_counts_and_unknown_types(self):
        token = diag.begin()
        try:
            diag.delivery({'private':'source'},999,999,-1)
            self.assertEqual(diag.current.get().narration_chunk_count,6)
            self.assertEqual(diag.current.get().paragraph_pause_count,0)
            diag.delivery('NARRATOR',2,1,0)
            with patch.object(diag.logger,'info') as log: diag.result('SUCCESS')
            self.assertIn('NARRATOR',str(log.call_args_list)); self.assertNotIn('private',str(log.call_args_list))
        finally: diag.current.reset(token)


class SpeechContractTests(ColdAudioCache,unittest.IsolatedAsyncioTestCase):
    async def test_real_installed_sdk_wire_body_offline(self):
        import httpx
        from openai import AsyncOpenAI
        body=fixture(); wire=[]
        def transport(request):
            self.assertEqual(request.url.path,'/v1/audio/speech')
            wire.append(json.loads(request.content))
            return httpx.Response(200,headers={'content-type':'audio/mpeg'},content=body)
        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as http:
            client=AsyncOpenAI(api_key='synthetic-offline-only',http_client=http,max_retries=0)
            # This assertion tests the documented defaults, independently of
            # local narrator preferences. Restore every setting on context exit.
            defaults={name:type(settings).model_fields[name].default for name in (
                'OPENAI_TTS_VOICE','LISTENING_NARRATOR_VOICE','LISTENING_TTS_SPEED',
                'LISTENING_TTS_MODEL','LISTENING_TTS_EXPRESSIVE',
                'LISTENING_DIALOGUE_VOICES','LISTENING_TTS_DELIVERY_INSTRUCTIONS')}
            with patch.multiple(settings,**defaults), patch('app.services.listening_audio.provider._get_client',return_value=client):
                result=await audio.generate_listening_audio(PARAGRAPHS,'B1',AsyncMock())
        chunks=narration_chunks(PARAGRAPHS)
        self.assertEqual([w['input'] for w in wire],[c.text for c in chunks])
        for w in wire:
            self.assertEqual(w['model'],'gpt-4o-mini-tts'); self.assertEqual(w['voice'],'alloy')
            self.assertEqual(w['speed'],1.0); self.assertEqual(w['response_format'],'mp3')
            self.assertIn('B1 learner',w['instructions']); self.assertNotIn('instructions',w['input'])
        expected=len(audio.decode_mp3(body))*len(chunks)+sum(c.pause_ms for c in chunks)*audio.RATE*2//1000
        self.assertEqual(len(audio.decode_mp3(result)),expected)

    async def test_dialogue_expressive_stable_voices_labels_removed(self):
        speech=AsyncMock(return_value=NS(read=lambda:fixture(),headers={}))
        with patch('app.services.listening_audio.provider._get_client',return_value=NS(audio=NS(speech=NS(create=speech)))):
            await audio.generate_listening_audio(SCRIPT,'B1',AsyncMock())
        self.assertEqual([c.kwargs['voice'] for c in speech.await_args_list],['nova','onyx','nova'])
        for call in speech.await_args_list:
            self.assertNotIn('Sarah:',call.kwargs['input']); self.assertNotIn('Kevin:',call.kwargs['input'])
            self.assertIn('natural conversation',call.kwargs['extra_body']['instructions'])

    async def test_unsupported_expressive_configuration_fails_before_client(self):
        with patch.object(settings,'LISTENING_TTS_MODEL','tts-1'), patch('app.services.listening_audio.provider._get_client') as client:
            with self.assertRaises(audio.AudioFailure) as failure:
                await audio.generate_listening_audio(SOURCE,'B1',AsyncMock())
        self.assertEqual(failure.exception.category,'CONFIG'); client.assert_not_called()

    async def test_middle_prose_failure_no_partial_no_later_calls(self):
        body=fixture()
        speech=AsyncMock(side_effect=[NS(read=lambda:body,headers={}),RuntimeError('synthetic-private-detail')])
        with patch('app.services.listening_audio.provider._get_client',return_value=NS(audio=NS(speech=NS(create=speech)))), patch.object(audio,'encode_mp3') as encode:
            with self.assertRaises(audio.AudioFailure): await audio.generate_listening_audio(PARAGRAPHS,'B1',AsyncMock())
        self.assertEqual(speech.await_count,2); encode.assert_not_called()

    async def test_legacy_optout_explicit_no_unsupported_instructions(self):
        with patch.object(settings,'LISTENING_TTS_MODEL','tts-1'), patch.object(settings,'LISTENING_TTS_EXPRESSIVE',False):
            args=speech_arguments(configuration(),'B1','NARRATOR')
        self.assertNotIn('extra_body',args)

    async def test_server_owned_settings_and_supported_bounds(self):
        with patch.object(settings,'LISTENING_NARRATOR_VOICE','fable'), patch.object(settings,'LISTENING_TTS_SPEED',1.05), patch.object(settings,'LISTENING_TTS_DELIVERY_INSTRUCTIONS','Use clear phrasing.'):
            config=configuration(); args=speech_arguments(config,'B1','NARRATOR')
        self.assertEqual(config.narrator_voice,'fable'); self.assertEqual(args['speed'],1.05)
        self.assertIn('Use clear phrasing.',args['extra_body']['instructions'])
        for speed in [.1,4.1,float('nan')]:
            with patch.object(settings,'LISTENING_TTS_SPEED',speed):
                with self.assertRaises(ValueError): configuration()


class PreservationTests(unittest.TestCase):
    def test_l4_freezes_reading_l2_security_frontend_and_migrations(self):
        root=Path(__file__).resolve().parents[2]
        before=json.loads((root/'docs/listening-l4-baseline.json').read_text(encoding='utf-8-sig'))
        allowed={'backend/app/core/config.py','backend/app/core/listening_tts_diagnostics.py',
                 'backend/app/services/listening_source.py','backend/app/services/listening_audio.py','backend/.env.example'}
        for name,digest in before['files'].items():
            if name not in allowed:
                from speaking_test_support import before_speaking_s1
                self.assertEqual(hashlib.sha256(before_speaking_s1(name,(root/name).read_bytes())).hexdigest().upper(),digest,name)

    def test_non_listening_config_unchanged_exactly(self):
        root=Path(__file__).resolve().parents[2]
        before=json.loads((root/'docs/listening-l4-baseline.json').read_text(encoding='utf-8-sig'))
        data=(root/'backend/app/core/config.py').read_bytes()
        from speaking_s2_test_support import before_s2
        data=before_s2('backend/app/core/config.py',data)
        lines=data.splitlines(keepends=True)
        # Remove the new, contiguous Listening-only configuration block.
        start=next(i for i,line in enumerate(lines) if b'# Listening-only expressive speech.' in line)
        stop=next(i for i in range(start+1,len(lines)) if b'LISTENING_TTS_DELIVERY_INSTRUCTIONS:' in lines[i])+1
        original=b''.join(lines[:start]+lines[stop:])
        self.assertEqual(hashlib.sha256(original).hexdigest().upper(),before['files']['backend/app/core/config.py'])


if __name__=='__main__': unittest.main()
