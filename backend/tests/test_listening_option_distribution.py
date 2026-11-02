"""New legacy Listening option layout, synthetic sources and provider mocks only."""
import copy
import json
import unittest
from collections import Counter
from unittest.mock import patch

from app.services import listening_native as native
from test_listening_native_pdf import Harness, SESSION, candidate
from test_listening_hybrid import HybridHarness


class DistributionTests(unittest.TestCase):
    def test_all_input_keys_all_levels_preserve_meaning_pairs_and_five_questions(self):
        for level in native.LEVELS:
            for key in range(4):
                with self.subTest(level=level,key=key):
                    before=candidate(level)
                    for q in before['questions']:q['correct_index']=key
                    original=copy.deepcopy(before)
                    after=native._vary_option_positions(before)
                    self.assertEqual(before,original)
                    counts=Counter(q['correct_index'] for q in after['questions'])
                    self.assertEqual(set(counts),{0,1,2,3})
                    self.assertEqual(sorted(counts.values()),[1,1,1,2])
                    self.assertEqual(len(after['questions']),5)
                    for old,new in zip(before['questions'],after['questions']):
                        self.assertEqual(old['options'][key],new['options'][new['correct_index']])
                        self.assertEqual(dict(zip(old['options'],old['option_explanations'])),dict(zip(new['options'],new['option_explanations'])))
                        for field in ('id','type','question','evidence','explanation'):
                            self.assertEqual(old[field],new[field])

    def test_actual_verifier_persistence_evaluation_and_saved_review_all_levels(self):
        for level in native.LEVELS:
            with self.subTest(level=level),Harness(level) as h:
                self.assertEqual(h.generate().status_code,200)
                self.assertEqual(len(h.calls),2)
                verifier=json.loads(h.calls[1]['input'][0]['content'][-1]['text'])['candidate']
                saved=native.decode(h.rows[0]['reading_passage'])
                self.assertEqual(verifier['questions'],saved['questions'])
                self.assertEqual([q['correct_index'] for q in verifier['questions']],[r['correct_index'] for r in h.rows])
                self.assertEqual(set(r['correct_index'] for r in h.rows),{0,1,2,3})
                for call in h.calls:
                    self.assertIn('plausible source-related distractors',call['instructions'])
                    self.assertIn('not a word ban',call['instructions'])
                self.assertEqual(h.prepare().status_code,200)
                response=h.evaluate()
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()['score'],100)
                review=h.browser.get('/api/ai/review/'+SESSION)
                self.assertEqual(review.json(),response.json())
                self.assertEqual(len(h.calls),2)
                # Recovery must return the persisted task without reordering it.
                frozen=copy.deepcopy(h.rows)
                with patch.object(native,'_vary_option_positions',side_effect=AssertionError('NO_SAVED_REORDER')):
                    self.assertEqual(h.generate().status_code,200)
                    self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).status_code,200)
                self.assertEqual(h.rows,frozen)

    def test_wrong_selections_are_still_zero_and_review_points_to_saved_key(self):
        with Harness('C2') as h:
            self.assertEqual(h.generate().status_code,200)
            h.prepare()
            response=h.evaluate(1)
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['score'],0)
            for q,r in zip(h.rows,response.json()['review']['question_reviews']):
                self.assertEqual(r['correct_answer'],q['options'][q['correct_index']])
                self.assertFalse(r['is_correct'])

    def test_hybrid_never_invokes_legacy_permutation(self):
        with HybridHarness('C2') as h,patch.object(native,'_vary_option_positions',side_effect=AssertionError('HYBRID_UNCHANGED')):
            self.assertEqual(h.generate().status_code,200)
            self.assertEqual([r['correct_index'] for r in h.rows],[0]*5)
            self.assertEqual(len(h.calls),3)

    def test_invalid_keys_reject_before_permutation_and_veto_still_fails_closed(self):
        for key in (True,4,-1):
            with self.subTest(key=key),Harness('C2') as h,patch.object(native,'_vary_option_positions',side_effect=AssertionError('INVALID_KEY')):
                h.data['questions'][0]['correct_index']=key
                self.assertEqual(h.generate().status_code,422)
                self.assertEqual(len(h.calls),2)
                self.assertIsNone(h.row)
        for flag in ('distractors_distinct','keys_supported','cefr_suitable','pdf_support'):
            with self.subTest(flag=flag),Harness('C2') as h:
                h.decision[flag]=False
                self.assertEqual(h.generate().status_code,422)
                self.assertEqual(len(h.calls),4)
                self.assertIsNone(h.row)
