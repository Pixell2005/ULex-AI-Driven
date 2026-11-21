"""Synthetic hardening contracts. No live provider, database or private content."""
import asyncio, copy, json, re, unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch, AsyncMock
from app.services import listening_audio as audio, listening_spoken as spoken
from app.services import listening_native as native, speaking_semantics as semantics
from app.services import semantic_review_contract as review
from app.services.listening_narration import narration_chunks
from app.core import speaking_evaluation_provider_diagnostics as metadata
from test_listening_native_pdf import Harness, SESSION
import test_speaking_feedback_verifier as feedback_boundary
import test_speaking_s3 as speaking_fixture

ROOT=Path(__file__).resolve().parents[2]
envelope=feedback_boundary.envelope
reply=feedback_boundary.reply
BASE=('The class studies how plants use sunlight to make food. '
      'The roots take water from the soil. The water reaches the leaves and helps the plant grow.')

class HardeningTests(unittest.TestCase):
    def test_v1_narrow_patch_requires_paired_sql_review(self):
        for text in ('The healthcare provider checks the patient before changing the treatment.',
                     'The provider of water is the soil surrounding the roots.'):
            with self.subTest(text=text):
                self.assertEqual(review.explanation(text,240,'MISSING'),text)
        for migration in ('008_reading_semantic_review.sql','009_semantic_review_meaning_validation.sql'):
            sql=(ROOT/'supabase/migrations'/migration).read_text(encoding='utf-8')
            self.assertIn('|provider|verifier|',sql)
            self.assertIn('valid_semantic_review',sql)
        for text in ('The internal reason_code contains provider metadata.',
                     'A private object is available at https://example.invalid/private.',
                     'The JWT token reveals hidden reasoning and the answer.',
                     'The correct_index and evidence_id expose the stored answer.'):
            with self.subTest(text=text),self.assertRaises(review.ReviewContractError):
                review.explanation(text,240,'MISSING')

    def test_v2_narrative_colons_at_all_levels_preserve_audio_review_and_keys(self):
        for level in native.LEVELS:
            for prefix in ('For example','In summary','He said'):
                script=prefix+': the leaves use sunlight to make food. '+BASE
                with self.subTest(level=level,prefix=prefix),Harness(level) as h:
                    self.assertEqual(audio.parse_turns(script),())
                    h.data['script']=script
                    for q in h.data['questions']:q['evidence']='The roots take water from the soil.'
                    self.assertEqual(h.generate().status_code,200)
                    candidate=json.loads(h.calls[1]['input'][0]['content'][1]['text'])['candidate']
                    self.assertEqual(candidate['script'],script)
                    self.assertEqual(h.prepare().status_code,200)
                    result=h.evaluate();self.assertEqual(result.status_code,200)
                    self.assertEqual(result.json()['score'],100)
                    self.assertEqual(result.json()['review']['transcript'],script)
                    self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json(),result.json())
                    self.assertEqual(len(h.calls),2)
                    chunks=narration_chunks(script)
                    self.assertEqual(''.join(''.join(c.text for c in chunks).split()),''.join(script.split()))

    def test_v2_malformed_dialogue_still_fails_closed(self):
        for script in ('mary: '+BASE, 'Speaker_2: '+BASE,
                       'Mary: '+BASE+'\nkevin: Yes, the leaves need sunlight.',
                       'Mary: '+BASE+'\nMary jane: Yes, the leaves need sunlight.',
                       'Mary:\nTom: '+BASE, 'Mary: Hello. Tom: Goodbye.',
                       BASE+'\nMary: Yes.', '\n'.join('Mary: Hello.' for _ in range(25))):
            with self.subTest(script=script),self.assertRaises(ValueError):audio.parse_turns(script)
        script='Mary: '+BASE+'\nTom: Yes, the roots need water from the soil.'
        turns=audio.parse_turns(script)
        self.assertEqual([t.speaker for t in turns],['Mary','Tom'])
        self.assertTrue(all(t.text in script for t in turns))

    def test_v3_heuristic_unchanged_until_language_policy_review(self):
        dense=('Photosynthetic organisms transform radiant energy into chemical reserves. '
               'Roots absorb dissolved minerals through specialized membranes. '
               'Seasonal drought reduces growth, whereas sustained moisture supports development. '
               'Careful irrigation therefore improves crop resilience without eliminating environmental uncertainty.')
        with self.assertRaises(spoken.ScriptInvalid) as caught:spoken.validate_script(dense)
        self.assertEqual(caught.exception.script_reason,'SCRIPT_ENGLISH_SIGNAL_LOW')
        for invalid in ('Saya dan mereka pergi ke sekolah dengan teman kami untuk belajar. Mereka akan membaca sebuah buku dan belajar bersama setelah makan.',
                        'Blorf zarg quux fizz blorf zarg quux fizz. Blorf zarg quux fizz blorf zarg quux fizz.'):
            with self.subTest(invalid=invalid),self.assertRaises(spoken.ScriptInvalid):spoken.validate_script(invalid)

    def test_v4_feedback_nonfinal_is_terminal_with_safe_subreason(self):
        decision=speaking_fixture.decision('feedback')
        for finish,subreason in ((None,'FINISH_REASON_NULL'),('tool_calls','FINISH_NONFINAL'),
                                 ('PRIVATE_STATUS','FINISH_NONFINAL'),('length','FINISH_LENGTH'),
                                 ('content_filter','FINISH_CONTENT_FILTER')):
            with self.subTest(finish=finish):
                boundary=feedback_boundary.BoundaryTests();boundary.setUp();self.addCleanup(boundary.doCleanups)
                response,call=boundary.run_case(envelope(json.dumps(decision),finish=finish))
                self.assertEqual(response.status_code,502);self.assertEqual(call.await_count,2)
                boundary.persist.assert_not_called()
                trace=boundary.fixture.traces[-1]
                self.assertEqual(trace['speaking_provider_calls'][-1]['envelope_subreason'],subreason)
                self.assertEqual(trace['speaking_provider_calls'][-1]['configured_max_output_tokens'],1600)
                self.assertNotIn('PRIVATE_STATUS',json.dumps(trace))

    def test_v4_missing_finish_is_rejected_but_other_call_kinds_unchanged(self):
        response=NS(choices=[NS(message=NS(content='{}',refusal=None))])
        self.assertEqual(metadata.observation(response,strict_finish=True)['envelope_subreason'],'FINISH_REASON_ABSENT')
        with patch('app.services.speaking_models.complete',new=AsyncMock(return_value=response)):
            with self.assertRaises(semantics.FeedbackVerifierUnavailable):
                asyncio.run(semantics.request(None,[],tokens=1600,call_kind='FEEDBACK_VERIFIER'))
            self.assertEqual(asyncio.run(semantics.request(None,[],tokens=4000,call_kind='EVALUATION')),{})
            self.assertEqual(asyncio.run(semantics.request(None,[],tokens=600,call_kind='TASK_VERIFIER')),{})

    def test_v4_completed_recovery_has_no_extra_calls(self):
        boundary=feedback_boundary.BoundaryTests();boundary.setUp();self.addCleanup(boundary.doCleanups)
        result,call=boundary.run_case(reply(speaking_fixture.decision('feedback')))
        self.assertEqual(result.status_code,200);self.assertEqual(call.await_count,2)
        self.assertEqual(boundary.fixture.run_evaluation().status_code,200)
        self.assertEqual(call.await_count,2);self.assertEqual(boundary.persist.call_count,1)

    def test_v5_internal_pauses_equal_and_exact_but_terminal_pauses_rejected(self):
        for ellipsis in ('...','\u2026','. . .'):
            for dialogue in (False,True):
                middle='The students waited '+ellipsis+' before they reviewed the report. '+BASE
                script='Mary: '+middle+'\r\nTom: Yes, the roots need water.' if dialogue else middle
                with self.subTest(ellipsis=ellipsis,dialogue=dialogue):
                    spoken.validate_generated_script(script)
                    if not dialogue:
                        for c in narration_chunks(script):self.assertEqual(c.text,script[c.start:c.end])
                    for suffix in (' The students waited',' The roots need',' The report suggests'):
                        pending=script+suffix+ellipsis
                        with self.assertRaises(spoken.ScriptInvalid):spoken.validate_generated_script(pending)
                        # Saved readers keep their old ASCII ellipsis contract;
                        # Unicode is equivalent, without manufacturing a full stop.
                        spoken.validate_script(pending)
        for script in (BASE+' The roots need', 'An unfinished paragraph\n\n'+BASE):
            with self.assertRaises(spoken.ScriptInvalid):spoken.validate_generated_script(script)

    def test_v5_new_joint_terminal_ellipsis_never_calls_verifier(self):
        for level in native.LEVELS:
            for ellipsis in ('...','\u2026'):
                with self.subTest(level=level,ellipsis=ellipsis),Harness(level) as h:
                    h.data['script']=BASE+' The students waited'+ellipsis
                    for q in h.data['questions']:q['evidence']='The roots take water from the soil.'
                    self.assertEqual(h.generate().status_code,422)
                    self.assertEqual(len(h.calls),2);self.assertIsNone(h.row)
                    retry=json.loads(h.calls[1]['input'][0]['content'][1]['text'])['previous_rejection']
                    self.assertEqual(retry['script_parser_reason'],'TRAILING_UNTERMINATED_TEXT')

    def test_v5_saved_ascii_ellipsis_still_roundtrips_and_audio_is_exact(self):
        with Harness() as h:
            self.assertEqual(h.generate().status_code,200)
            snapshot=native.decode(h.rows[0]['reading_passage'])
            snapshot['script']+=' The students waited...'
            restored=native.decode(native.encode(snapshot))
            self.assertEqual(restored['script'],snapshot['script'])
            for c in narration_chunks(restored['script']):self.assertEqual(c.text,restored['script'][c.start:c.end])
