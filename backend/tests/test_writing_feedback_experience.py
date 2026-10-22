"""Feedback instructions exercise the unchanged AI-first SDK/parser boundary offline."""
import copy
import json
import unittest
from app.services import writing_ai_first as ai, writing_v3 as base
import test_writing_ai_first as h
import test_writing_v3 as task_fixture


class FeedbackContractTests(unittest.TestCase):
    def test_actual_sdk_full_answer_cefr_and_simple_language_instructions(self):
        runner = h.SDKTests()
        for level in ('A1','A2','B1','B2','C1','C2'):
            for answer in (h.GOOD, h.COMPLEX):
                env = task_fixture.envelope(level)
                result, calls, _ = runner.run_case(answer=answer, envelope=env)
                self.assertTrue(ai.valid_saved(result.review))
                self.assertEqual(result.review['task']['level'], level)
                sent = calls[0]
                self.assertEqual(json.loads(sent['messages'][1]['content'])['student_answer'], answer)
                instruction = sent['messages'][0]['content']
                for rule in ('CEFR is the task standard, not an age group', 'simple English',
                             'modal', 'base verb', 'never as words the learner used',
                             'No fixed word-count deductions'):
                    self.assertIn(rule, instruction)
                self.assertTrue(sent['response_format']['json_schema']['strict'])
                self.assertEqual(len(calls), 1)

    def test_feedback_does_not_introduce_required_fields_or_rescore(self):
        env, cat, packet = h.candidate()
        for name, row in packet['criteria'].items():
            row['strength'] = None
        before = copy.deepcopy(packet)
        review = ai.resolve(packet, cat, h.GOOD, base.task.public(env))
        self.assertEqual(ai.fields(review)['strengths'], [])
        self.assertEqual(packet, before)
        self.assertEqual(review['ai_assessment']['score_breakdown'], {n:r['score'] for n,r in packet['criteria'].items()})
        self.assertEqual(set(ai.schema(base.task.public(env),cat)['properties']),
                         {'transport_version','relevance','coverage','criteria'})

    def test_true_grammar_rule_explanation_exact_original_and_example_label(self):
        answer = ('A gardener grow vegetables near the school. The children can learns about plants there. '
                  'They visit the garden every week and talk about the food that grows there.')
        env, cat, packet = h.candidate(answer=answer, issue=True)
        g = packet['criteria']['grammar']; g['correction_unavailable_reason'] = None
        g['guidance'] = 'Check the verb after a singular subject and after can. Example: a reader reads, but a reader can read.'
        g['corrections'] = []
        for span in cat.spans:
            if span.text in ('A gardener grow vegetables near the school.', 'The children can learns about plants there.'):
                g['corrections'].append({'evidence_id':span.id,
                    'corrected_text':span.text.replace('gardener grow','gardener grows').replace('can learns','can learn'),
                    'explanation':'Use grows with the singular subject. After can, use the base verb learn.'})
        self.assertEqual(len(g['corrections']),2)
        review=ai.resolve(packet,cat,answer,base.task.public(env))
        for correction in review['ai_assessment']['criteria']['grammar']['corrections']:
            evidence=correction['evidence']
            self.assertEqual(answer[evidence['start']:evidence['end']],evidence['text'])
        bad=copy.deepcopy(packet);bad['criteria']['grammar']['corrections'][0]['evidence_id']='invented'
        with self.assertRaises(ValueError):ai.resolve(bad,cat,answer,base.task.public(env))

    def test_invalid_assessment_still_two_calls_no_completion(self):
        result,calls,writes=h.SDKTests().run_case(invalid=2,route=True)
        self.assertEqual(result.status_code,422);self.assertEqual(len(calls),2);self.assertEqual(writes,0)

    def test_only_exact_reviewed_delta_is_normalized_for_historical_comparisons(self):
        import hashlib
        from pathlib import Path
        import writing_feedback_experience_test_support as support
        root=Path(__file__).resolve().parents[2]
        support.verify(root)
        for name,item in support.DELTA['changes'].items():
            data=(root/name).read_bytes()
            self.assertEqual(hashlib.sha256(support.before_feedback(name,data)).hexdigest(),item['old'])
            self.assertEqual(support.before_feedback(name,data+b' unapproved'),data+b' unapproved')
            self.assertEqual(support.before_feedback('unrelated.py',data),data)
