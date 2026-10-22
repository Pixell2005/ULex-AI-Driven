"""Approved performance-basis policy, synthetic offline production-path tests."""
import asyncio
import copy
import unittest
from unittest.mock import patch
from app.services import writing_ai_first as ai, writing_v3 as base, writing_v4 as rubric
from app.services import openai_service as provider
from app.services.learning_review import stored_review
import test_writing_ai_first as h


def limited(name, score, level='B1', envelope=None, answer=h.GOOD):
    env, cat, packet = h.candidate(answer, level, envelope=envelope)
    row = packet['criteria'][name]
    row.update(score=score, performance_basis=h.basis(name, env, 'LIMITED_DEMONSTRATION'),
               guidance='Develop the task-relevant aspect explained above; no local correction is being claimed.')
    return env, cat, packet


def individual_state(name, score):
    def test(self):
        env, cat, packet = limited(name, score)
        before = copy.deepcopy(packet)
        review = ai.resolve(packet, cat, h.GOOD, base.task.public(env))
        result = review['ai_assessment']['criteria'][name]
        self.assertEqual(result['finding'], 'NO_ISSUE'); self.assertEqual(result['score'], score)
        self.assertEqual(result['corrections'], []); self.assertIsNone(result['focus'])
        self.assertEqual(result['performance_basis']['task_expectation'], env['objective'])
        self.assertEqual(result['performance_basis']['level_descriptor'], rubric.POLICY['levels']['B1'][name])
        self.assertTrue(ai.valid_saved(review)); self.assertEqual(stored_review(review), review)
        self.assertEqual(packet, before)
        # A low score is not automatically accepted without actual basis structure.
        for change in (lambda b:b.update(observation=''), lambda b:b.update(observation='Needs improvement.'),
                       lambda b:b.update(task_relation='This meets the task.'), lambda b:b.update(task_anchor='R999'),
                       lambda b:b.update(code=h.basis(name, env)['code']),
                       lambda b:b.update(code=h.basis('vocabulary' if name != 'vocabulary' else 'grammar', env, 'LIMITED_DEMONSTRATION')['code'])):
            bad = copy.deepcopy(packet); change(bad['criteria'][name]['performance_basis'])
            with self.assertRaises(ValueError): ai.resolve(bad, cat, h.GOOD, base.task.public(env))
            self.assertEqual(bad['criteria'][name]['score'], score)
    return test


class TwelveStates(unittest.TestCase):
    pass


for criterion in base.CRITERIA:
    for band in ('DEVELOPING', 'LIMITED', 'MINIMAL'):
        minimum = next(b['minimum'] for b in rubric.POLICY['bands'] if b['code'] == band)
        setattr(TwelveStates, 'test_' + criterion + '_' + band.lower(), individual_state(criterion, minimum))


class PolicyTests(unittest.TestCase):
    def test_each_state_at_all_cefr_levels_and_existing_band_boundaries(self):
        for level in rubric.POLICY['levels']:
            for name in base.CRITERIA:
                for band in rubric.POLICY['bands']:
                    if band['code'] in ('STRONG', 'SECURE'): continue
                    for score in (band['minimum'], band['maximum']):
                        env, cat, packet = limited(name, score, level)
                        review = ai.resolve(packet, cat, h.GOOD, base.task.public(env))
                        self.assertEqual(review['ai_assessment']['criteria'][name]['score'], score)
                        self.assertEqual(review['ai_assessment']['score'], rubric.total({n:r['score'] for n,r in packet['criteria'].items()}))

    def test_requirement_anchor_and_durable_basis_tampering(self):
        env, cat, packet = limited('grammar', 70)
        packet['criteria']['grammar']['performance_basis']['task_anchor'] = 'R1'
        review = ai.resolve(packet, cat, h.GOOD, base.task.public(env))
        b = review['ai_assessment']['criteria']['grammar']['performance_basis']
        self.assertEqual(b['task_expectation'], env['requirements'][0]['text'])
        for change in (lambda r:r['performance_basis'].update(task_expectation='Different task'),
                       lambda r:r['performance_basis'].update(level_descriptor='Another level'),
                       lambda r:r.update(explanation='Unsupported unrelated explanation'),
                       lambda r:r['performance_basis'].update(observation=r['evidence']['text']),
                       lambda r:r['performance_basis'].update(task_relation=r['performance_basis']['observation'])):
            bad = copy.deepcopy(review); change(bad['ai_assessment']['criteria']['grammar'])
            self.assertFalse(ai.valid_saved(bad)); self.assertIsNone(stored_review(bad))

    def test_repeated_boilerplate_and_unknown_policy_cannot_be_downgraded(self):
        env, cat, packet = limited('grammar', 70)
        for name in base.CRITERIA: packet['criteria'][name]['performance_basis']['observation'] = 'The response could express its intended meaning more effectively.'
        with self.assertRaises(ValueError): ai.resolve(packet, cat, h.GOOD, base.task.public(env))
        review = h.parse()
        for value in (None, True, 1, 3, '2'):
            bad = copy.deepcopy(review); bad['policy_revision'] = value
            self.assertFalse(ai.valid_saved(bad))
        del review['policy_revision']
        self.assertFalse(ai.valid_saved(review))

    def test_content_coverage_and_material_uncertainty_stay_closed(self):
        env, cat, packet = limited('content', 40)
        for change in (lambda d:d['coverage'][0].update(status='NOT_FULFILLED', evidence_id=None),
                       lambda d:d['relevance'].update(status='OFF_TOPIC'),
                       lambda d:d['coverage'][0].update(status='UNCERTAIN'),
                       lambda d:d['criteria']['grammar'].update(confidence='MATERIAL_UNCERTAINTY')):
            bad = copy.deepcopy(packet); change(bad)
            with self.assertRaises(ValueError): ai.resolve(bad, cat, h.GOOD, base.task.public(env))
        for name in base.CRITERIA:
            env, cat, packet = limited(name, 40)
            packet['criteria'][name]['performance_basis'] = h.basis(name, env, 'OBSERVED_ISSUE')
            with self.assertRaises(ValueError): ai.resolve(packet, cat, h.GOOD, base.task.public(env))

    def test_minimum_19_20_21_no_length_deduction_at_any_level(self):
        words = 'I study English at home every morning and read a short story before I visit the library with friends today again'.split()
        self.assertEqual(len(words), 21)
        for level in rubric.POLICY['levels']:
            env = h.fixture.envelope(level)
            with patch.object(provider, '_get_client') as client, self.assertRaises(ValueError):
                asyncio.run(ai.evaluate(env['question'], ' '.join(words[:19]), level, env))
            client.assert_not_called()
            scores = []
            for count in (20, 21):
                answer = ' '.join(words[:count])
                result, calls, _ = h.SDKTests().run_case(answer=answer, envelope=env)
                self.assertEqual(result.review['answer_word_count'], count)
                self.assertEqual(len(calls), 1); scores.append(result.score)
            self.assertEqual(scores, [85,85])  # Mock scores retained, no word-count deduction.

    def test_simple_complex_tasks_and_wrong_answers_are_structurally_assessable(self):
        for level in rubric.POLICY['levels']:
            for objective, requirements in (
                ('Describe a familiar study day.', ['Mention morning and evening activities.']),
                ('Explain a study-plan decision and its trade-off.', ['Explain the chosen plan.', 'Compare one alternative.', 'Give a reason for the decision.'])):
                env = h.fixture.create_fixture(dict(objective=objective, requirements=requirements, source_id=h.fixture.OFFERED_ID),
                    'A study day can include morning classes and evening reading. Plans can balance independent reading with group discussion.',
                    level, h.fixture.IDENTITY_FIELDS)
                correct = h.GOOD if len(requirements) == 1 else (
                    'I choose group discussion because I can ask questions about difficult passages. Independent reading gives me more quiet time, '
                    'but it does not let me hear another explanation immediately. For this reason, I would discuss the lesson first and read alone afterwards.')
                for answer in (correct, 'me go morning I no understand the words then we try again and say little things before going back home later'):
                    _, cat, packet = h.candidate(answer, level, envelope=env, weak=answer != correct)
                    r = ai.resolve(packet, cat, answer, base.task.public(env))
                    self.assertEqual(r['ai_assessment']['criteria']['grammar']['performance_basis']['task_expectation'], objective)
                    self.assertTrue(ai.valid_saved(r))

    def test_untagged_v5_and_historical_v1_v4_not_reinterpreted(self):
        import pathlib,json
        fixtures = json.loads((pathlib.Path(__file__).resolve().parents[2]/'frontend/tests/writing-ai-first-fixtures.json').read_text(encoding='utf-8'))
        for fixture in fixtures:
            if 'policy_revision' not in fixture['review']:
                self.assertTrue(ai.valid_saved(fixture['review']))
        # Historical v1-v4 validators and fixtures are checked by the full suite;
        # this test specifically exercises untagged v5 policy compatibility.


class PreservationTests(unittest.TestCase):
    def test_policy_delta_is_exact_and_unknown_changes_are_not_normalized(self):
        import hashlib
        from pathlib import Path
        import writing_ai_first_policy_test_support as support
        root = Path(__file__).resolve().parents[2]
        support.verify(root)
        for name, item in support.DELTA['changes'].items():
            current = (root/name).read_bytes()
            self.assertEqual(hashlib.sha256(support.before_policy(name, current)).hexdigest(), item['old'])
            changed = current + b'\n# unapproved edit\n'
            self.assertEqual(support.before_policy(name, changed), changed)
            self.assertEqual(support.before_policy('unrelated.py', current), current)
        for name in support.DELTA['added']:
            with self.assertRaises(AssertionError): support.inventory_before_policy({name:'0'*64})
