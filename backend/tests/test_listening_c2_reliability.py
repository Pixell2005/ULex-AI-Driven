"""Synthetic regressions, not reconstructed private GPT responses or CEFR certification."""
import copy,json,unittest
from unittest.mock import patch
from app.core import generation_diagnostics as diag
from app.services.generation_format import canonical_candidate,exact_evidence
from app.services import listening_native as native
from test_listening_native_pdf import Harness,SESSION,SCRIPT
from test_cefr_native_generation_matrix import objective
from test_writing_native_pdf import synthetic_pdf
from fixtures.cefr_native_materials import SOURCES

SPACES=('\u00a0','\u1680','\u2000','\u2001','\u2002','\u2003','\u2004','\u2005','\u2006','\u2007','\u2008','\u2009','\u200a','\u202f','\u205f','\u3000')

class EvidenceTests(unittest.TestCase):
    def test_changed_quotes_still_stop_before_verifier(self):
        script=SCRIPT+' The trial included 12 plants. The report did not establish causation.'
        for quote in (script.replace('12','13'),script.replace('did not','did'),
                      script.replace('need water and sunlight','require moisture and light'),
                      script.replace('causation.','causation!'),script.replace('included ','included\u200b ')):
            with self.subTest(quote=quote),Harness('C2') as h:
                h.data['script']=script
                for q in h.data['questions']:q['evidence']=script
                h.data['questions'][0]['evidence']=quote
                self.assertEqual(h.generate().status_code,422)
                self.assertEqual(len(h.calls),2)
                self.assertTrue(all(p['text']['format']['name']=='ulex_listening_pdf_generation_v1' for p in h.calls))
                self.assertIsNone(h.row)

    def test_unicode_spacing_maps_to_original_span_without_rewriting(self):
        for space in SPACES+(' ','\t','\n','\r\n'):
            for context,quote in ((SCRIPT.replace(' ',space),SCRIPT),(SCRIPT,SCRIPT.replace(' ',space))):
                with self.subTest(space=repr(space),source_unicode=context!=SCRIPT):
                    original={'script':context,'questions':[{'evidence':quote}]}
                    saved=copy.deepcopy(original);result=canonical_candidate(original,'script')
                    self.assertEqual(original,saved);self.assertEqual(result['script'],context)
                    self.assertEqual(result['questions'][0]['evidence'],context)

    def test_whitespace_does_not_repair_semantics_or_unheard_fragments(self):
        script='The trial included 12 students. The report did not establish causation. The wait was 9:30.'
        for quote in ('The trial included 13 students.','The trial included twelve students.',
                      'The report established causation.','The report did not establish causation!',
                      'The trial included 12 students. The wait was 9:30.',
                      'the trial included 12 students.','The trial included\u200b 12 students.',
                      'The trial included\u00ad 12 students.','The trial included\ufeff 12 students.',
                      'The trial included12 students.','The wait was 9: 30.'):
            with self.subTest(quote=quote):
                self.assertEqual(exact_evidence(script,quote),quote)
                self.assertNotIn(exact_evidence(script,quote),script)

    def test_all_levels_unicode_quote_reaches_verifier_saved_audio_and_history(self):
        for level in native.LEVELS:
            with self.subTest(level=level),Harness(level) as h:
                for q in h.data['questions']:q['evidence']=q['evidence'].replace(' ','\u00a0')
                self.assertEqual(h.generate().status_code,200)
                reviewed=json.loads(h.calls[1]['input'][0]['content'][1]['text'])['candidate']
                self.assertEqual(reviewed['script'],SCRIPT)
                for q in reviewed['questions']:self.assertIn(q['evidence'],SCRIPT)
                self.assertEqual(h.prepare().status_code,200)
                result=h.evaluate();self.assertEqual(result.status_code,200)
                self.assertEqual(result.json()['score'],100)
                self.assertEqual(result.json()['review']['transcript'],SCRIPT)
                self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json(),result.json())
                self.assertEqual(len(h.calls),2)

class QualityTests(unittest.TestCase):
    def test_close_but_distinguishable_interpretations_have_no_new_local_veto(self):
        with Harness('C2') as h:
            h.data,h.decision=objective('pilot','C2',False)
            q=h.data['questions'][0]
            q.update(question='Which qualification governs the reported improvement?',correct_index=0,
                     options=['A reported association does not demonstrate a causal benefit.',
                              'A causal benefit is demonstrated, but its generality is untested.',
                              'A representative benefit is established, but its cause is unspecified.',
                              'A causal benefit is inferred from representative participation.'])
            q['explanation']='Voluntary participation and self-report limit the warranted conclusion.'
            q['option_explanations']=[q['explanation'],'This wrongly treats association as proof of causation.',
                                      'The report does not establish representative participation.',
                                      'Neither representativeness nor causation is established.']
            with patch('app.services.supabase_service.supabase_download_object',return_value=synthetic_pdf(SOURCES['pilot'])):
                self.assertEqual(h.generate().status_code,200)
            self.assertEqual(len(h.calls),2)
            self.assertIsNotNone(h.row)

    def test_explicit_evidence_and_option_checklist_reaches_both_roles(self):
        with Harness('C2') as h:
            self.assertEqual(h.generate().status_code,200)
            for packet in h.calls:
                self.assertIn('Compare all four options by meaning',packet['instructions'])
                self.assertIn('contiguous substring',packet['instructions'])
                self.assertIn('600',packet['instructions'])
                payload=json.loads(packet['input'][0]['content'][1]['text'])
                self.assertEqual(payload['pedagogy']['level'],'C2')

    def test_near_equivalent_answers_and_shallow_c2_remain_rejected(self):
        for case in ('equivalent_answers','shallow_c2','insufficient_source','uncertain'):
            with self.subTest(case=case),Harness('C2') as h:
                h.data,h.decision=objective('pilot','C2',False)
                if case=='equivalent_answers':
                    q=h.data['questions'][0]
                    q['options'][:2]=['The report does not demonstrate a causal effect.','The report does not establish causation.']
                    q['question']='Which limitation does the report acknowledge?'
                    h.decision.update(verdict='UNSUPPORTED',distractors_distinct=False,no_ambiguity=False)
                elif case=='shallow_c2':
                    h.data['questions'][0]['question']='What type of timetable was tested?'
                    h.decision.update(verdict='UNSUPPORTED',cefr_suitable=False)
                elif case=='insufficient_source':h.decision.update(verdict='UNSUPPORTED',pdf_support=False)
                else:h.decision.update(verdict='UNCERTAIN')
                with patch('app.services.supabase_service.supabase_download_object',return_value=synthetic_pdf(SOURCES['pilot'])):
                    self.assertEqual(h.generate().status_code,422)
                self.assertIsNone(h.row);self.assertEqual(len(h.calls),4)

    def test_live_shaped_three_call_rejection_is_preserved(self):
        with Harness('C2') as h:
            h.decision.update(verdict='UNSUPPORTED',cefr_suitable=False,distractors_distinct=False)
            original=h.respond
            def respond(request):
                if len(h.calls)==2:
                    h.data['questions'][0]['evidence']='An invented absent conclusion.'
                return original(request)
            traces=[]
            with patch.object(h,'respond',side_effect=respond),patch.object(diag,'_emit',side_effect=lambda d:traces.append(copy.deepcopy(d))):
                self.assertEqual(h.generate().status_code,422)
            record=traces[-1]['listening_native'];a,b=record['attempts']
            self.assertEqual(a['local_validation_rejection_code'],'VERIFIER_REJECTED')
            self.assertEqual(set(a['verifier_failed_check_category']),{'cefr_suitable','distractors_distinct'})
            self.assertEqual(b['local_validation_rejection_code'],'EVIDENCE_NOT_IN_SCRIPT')
            self.assertEqual(b['verifier_envelope_status'],'NOT_REACHED')
            self.assertEqual(record['total_provider_calls'],3)
            self.assertFalse(record['persistence_reached']);self.assertIsNone(h.row)
