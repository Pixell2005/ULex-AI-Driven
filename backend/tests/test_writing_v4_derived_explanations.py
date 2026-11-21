"""Complete structural state matrix against current production, synthetic only."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
from app.services import writing_v4 as v, writing_v3 as base, writing_coverage_evidence as evidence
from app.services import openai_service as provider
import test_writing_v4 as h


def states():
    for name in base.CRITERIA:
        modes = [('NO_ISSUE', None)] + ([('LOCAL_CORRECTION', None)] if name == 'grammar' else
            [('DEVELOPMENTAL_FEEDBACK', f) for f in {
                'content': ['TASK_COVERAGE', 'MISSING_DETAIL', 'IDEA_DEVELOPMENT'],
                'vocabulary': ['VOCABULARY_REPETITION'], 'organization': ['ORGANIZATION']}[name]])
        for band in v.POLICY['bands']:
            for mode, focus in modes:
                yield name, band, mode, focus


def fixture(state):
    name, band, mode, focus = state
    answer, case = h.STRONG, 'secure'
    if mode == 'LOCAL_CORRECTION': answer, case = h.h.ANSWER, 'grammar'
    if focus == 'TASK_COVERAGE': case = 'incomplete'
    if focus == 'ORGANIZATION': case = 'organization'
    if focus == 'VOCABULARY_REPETITION':
        answer = 'I study English in the morning. I study English at college. I study English with friends because practice helps me learn.'
        case = 'vocabulary'
    env, data, codes = h.candidate(answer, case=case)
    row = data['criteria'][base.CRITERIA.index(name)]
    row.update(score=band['minimum'], mode=mode, development_kind=focus)
    data['score_breakdown'] = {r['criterion']: r['score'] for r in data['criteria']}
    data['score'] = v.total(data['score_breakdown'])
    allowed = [c for c, rule in v.POLICY['reasons'].items()
               if rule['criterion'] == name and band['code'] in rule['bands'] and mode in rule['modes']
               and (not rule.get('focus') or rule['focus'] == focus)]
    return env, data, codes, answer, allowed


class StateMatrixTests(unittest.TestCase):
    def check_state(self, state):
        env, data, codes, answer, allowed = fixture(state)
        cat = evidence.build(answer)
        original = copy.deepcopy(data)
        wire = h.wire(data, codes, cat)
        old = base.parse(evidence.resolve({k: val for k, val in wire.items() if k != 'score_explanations'}, cat, answer), answer, base.task.public(env))
        before = copy.deepcopy(wire)
        if not allowed:
            with self.assertRaises(v.InvalidExplanation) as caught:
                v.resolve(wire, cat, answer, base.task.public(env))
            self.assertEqual(caught.exception.reason, 'V4_REASON_CONTRADICTION')
            self.assertIsNone(caught.exception.selected_reason)
        else:
            self.assertEqual(len(allowed), 1)
            review = v.resolve(wire, cat, answer, base.task.public(env))
            index = base.CRITERIA.index(state[0])
            selected = review['score_explanations'][index]
            self.assertEqual(selected['band'], state[1]['code'])
            self.assertEqual(selected['basis'][0]['code'], allowed[0])
            self.assertEqual(review['assessment'], old['assessment'])
            self.assertTrue(v.valid_saved(review))
            self.assertEqual(h.stored_review(review), review)
        self.assertEqual(data, original)
        self.assertEqual(wire, before)

    def test_complete_matrix_counts(self):
        all_states = list(states())
        self.assertEqual(len(all_states), 50)
        self.assertEqual(sum(bool(fixture(s)[-1]) for s in all_states), 38)
        self.assertEqual(sum(not fixture(s)[-1] for s in all_states), 12)


def add_state(state):
    def test(self): self.check_state(state)
    setattr(StateMatrixTests, 'test_state_' + '_'.join([state[0], state[1]['code'], state[2], state[3] or 'NONE']), test)


for _state in states(): add_state(_state)


class SafetyTests(unittest.TestCase):
    def test_650_historical_reason_combinations_keep_original_acceptance(self):
        accepted = rejected = 0
        for state in states():
            env, data, codes, answer, allowed = fixture(state)
            cat = evidence.build(answer)
            index = base.CRITERIA.index(state[0])
            for code in v.POLICY['reasons']:
                selected = list(codes); selected[index] = code
                with self.subTest(state=state[:1] + state[2:], band=state[1]['code'], code=code):
                    wire = h.legacy_wire(data, selected, cat)
                    if code in allowed:
                        self.assertTrue(v.valid_saved(h.historical_resolve(wire, cat, answer, base.task.public(env))))
                        accepted += 1
                    else:
                        with self.assertRaises(v.InvalidExplanation):
                            h.historical_resolve(wire, cat, answer, base.task.public(env))
                        rejected += 1
        self.assertEqual((accepted, rejected), (38, 612))

    def test_internal_transport_rejects_old_authored_reasons_and_extra_fields(self):
        env, data, codes = h.candidate(); cat = evidence.build(h.STRONG)
        for field, value in [('band', 'SECURE'), ('basis', []), ('code', 'C_TASK_ADDRESSED'),
                             ('evidence', 'invented'), ('start', 0)]:
            wire = h.wire(data, codes, cat); wire['score_explanations'][0][field] = value
            with self.assertRaises(v.InvalidExplanation): v.resolve(wire, cat, h.STRONG, base.task.public(env))
        with self.assertRaises(v.InvalidExplanation):
            v.resolve(h.legacy_wire(data, codes, cat), cat, h.STRONG, base.task.public(env))

    def test_valid_ids_do_not_bypass_content_gap_guard(self):
        env, data, codes = h.candidate()
        data['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK', development_kind='TASK_COVERAGE')
        cat = evidence.build(h.STRONG)
        with self.assertRaises(v.InvalidExplanation) as caught:
            v.resolve(h.wire(data, codes, cat), cat, h.STRONG, base.task.public(env))
        self.assertEqual(caught.exception.predicate, 'CONTENT_GAP_REQUIRED')

    def test_ambiguous_future_policy_fails_closed(self):
        env, data, codes = h.candidate(); cat = evidence.build(h.STRONG)
        duplicate = copy.deepcopy(v.POLICY['reasons']['C_TASK_ADDRESSED'])
        with patch.dict(v.POLICY['reasons'], {'SYNTHETIC_DUPLICATE': duplicate}), self.assertRaises(v.InvalidExplanation):
            v.resolve(h.wire(data, codes, cat), cat, h.STRONG, base.task.public(env))

    def test_prompt_scope_and_schema(self):
        from app.services.writing_evaluation_contract import schema as legacy_schema
        contract = v.contract('B1'); schema = legacy_schema()['properties']['score_explanations']['items']['properties']
        self.assertEqual(set(schema), {'criterion', 'evidence_id'})
        self.assertNotIn('Select 1-2', contract)
        self.assertIn('grammar operation', contract)
        self.assertIn('complete answer', contract.lower())
        self.assertIn('never change an academic score', contract)

    def test_unsupported_policy_retries_at_most_twice_without_success(self):
        env, data, codes = h.candidate()
        data['criteria'][0]['score'] = 70
        data['score_breakdown']['content'] = 70; data['score'] = v.total(data['score_breakdown'])
        calls = []; setups = []
        async def create(**kwargs):
            calls.append(kwargs)
            user = json.loads(kwargs['messages'][1]['content'])
            self.assertEqual(user['student_answer'], h.STRONG)
            cat = evidence.Catalog(h.STRONG, tuple(evidence.Span(**s) for s in user['coverage_evidence']))
            from writing_internal_test_support import internal_wire
            return NS(choices=[NS(message=NS(content=json.dumps(internal_wire(data, codes, cat))), finish_reason='stop')])
        def setup(**kwargs):
            setups.append(kwargs); return NS(chat=NS(completions=NS(create=create)))
        with patch.object(provider, '_get_client', side_effect=setup), self.assertRaises(base.AssessmentUncertain):
            asyncio.run(v.evaluate(env['question'], h.STRONG, 'B1', env))
        self.assertEqual(len(calls), 2)
        self.assertEqual(setups, [{'max_retries': 0, 'timeout': 60.0}])
        self.assertEqual(data['criteria'][0]['score'], 70)
