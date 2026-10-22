"""Actual v4 parser/evaluator, synthetic answers and mocked SDK only."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from app.services import writing_v4 as v4, writing_v3 as v3
from app.services import writing_coverage_evidence as evidence, openai_service as provider
from app.core.writing_evaluation_diagnostics import FeedbackObservation
from app.services.writing_corrections import reconstruct
import test_writing_v4 as support
import test_writing_v3 as legacy


class RequestedGrammarAcceptanceTests(unittest.TestCase):
    """Required acceptance cases for the explicitly approved bounded extension."""
    def check_correction(self, original, wrong, right, kind):
        start = original.index(wrong)
        end = start + len(wrong)
        corrected = original[:start] + right + original[end:]
        row = {'criterion':'grammar', 'evidence_from_student_answer':original,
               'correction_operation':{'original':original,'occurrence':0,'start':start,'end':end,'replacement':right,'kind':kind},
               'correction':corrected,'improved_example':corrected,
               'explanation':'Use subject agreement and the auxiliary base form '+right+'.'}
        self.assertEqual(reconstruct(row, original), corrected)

    def test_singular_noun_subject_present_agreement(self):
        self.check_correction('A prototype give people a shared language.', 'give', 'gives', 'PRESENT_AGREEMENT')

    def test_plural_noun_subject_modal_base(self):
        self.check_correction('Customers may thinks the product is complete.', 'thinks', 'think', 'AUXILIARY_BASE')


class StrictParserTests(unittest.TestCase):
    def test_no_issue_rejects_each_non_null_field(self):
        env, data, codes = support.candidate()
        cat = evidence.build(support.STRONG)
        for field, value in [('operation', {}), ('development_kind', 'TASK_COVERAGE'), ('example_kind', 'PLACEHOLDER')]:
            with self.subTest(field=field):
                wire = support.wire(data, codes, cat)
                wire['criteria'][1][field] = value
                observed = FeedbackObservation()
                with self.assertRaises(ValueError):
                    v4.resolve(wire, cat, support.STRONG, v3.task.public(env), observation=observed)
                self.assertEqual(observed.code, 'NO_ISSUE_FIELDS_INVALID')
                self.assertEqual(observed.field, 'criteria.grammar')

    def test_wrong_total_still_rejected_not_repaired_by_parser(self):
        env, data, codes = support.candidate()
        cat = evidence.build(support.STRONG)
        wire = support.wire(data, codes, cat)
        wire['score'] -= 1
        before = copy.deepcopy(wire)
        with self.assertRaises(v4.InvalidExplanation) as caught:
            v4.resolve(wire, cat, support.STRONG, v3.task.public(env))
        self.assertEqual(caught.exception.reason, 'V4_TOTAL_MISMATCH')
        self.assertEqual(wire, before)

    def test_half_up_equal_weights_and_invalid_types(self):
        for scores, expected in [([80,80,80,81],80), ([80,80,81,81],81), ([80,81,81,81],81), ([0,0,0,0],0), ([100,100,100,100],100)]:
            self.assertEqual(v4.total(dict(zip(v3.CRITERIA, scores))), expected)
        for value in (True, 85.0, -1, 101):
            with self.assertRaises(v4.InvalidExplanation):
                v4.total(dict.fromkeys(v3.CRITERIA, value))


class ProviderContractTests(unittest.TestCase):
    def test_provider_schema_explicitly_matches_null_and_score_rules(self):
        schema = v4.provider_schema()
        self.assertNotIn('score', schema['properties'])
        self.assertNotIn('score_breakdown', schema['properties'])
        row = schema['$defs']['no_issue']['properties']
        for field in ('operation', 'development_kind', 'example_kind'):
            self.assertEqual(row[field], {'type':'null'})
        grammar = schema['$defs']['grammar_local']['properties']
        self.assertEqual(grammar['operation'], {'$ref':'#/$defs/operation'})
        self.assertEqual(grammar['development_kind'], {'type':'null'})

    def test_retry_is_specific_and_never_echoes_arbitrary_exception(self):
        observation = FeedbackObservation()
        observation.mark('NO_ISSUE_FIELDS_INVALID', 'criteria.grammar')
        repair = v4.retry_instruction(ValueError('PRIVATE_SENTINEL'), observation)
        self.assertIn('NO_ISSUE_FIELDS_INVALID', repair)
        self.assertIn('criteria.grammar', repair)
        self.assertIn('operation', repair)
        self.assertNotIn('PRIVATE_SENTINEL', repair)
        total = v4.retry_instruction(v4.InvalidExplanation('V4_TOTAL_MISMATCH'), FeedbackObservation())
        self.assertIn('V4_TOTAL_MISMATCH', total)
        self.assertIn('score_breakdown', total)
        self.assertIn('half-up', total)
        self.assertNotIn('PRIVATE_SENTINEL', v4.retry_instruction(ValueError('PRIVATE_SENTINEL'), FeedbackObservation()))

    def run_transport(self, fault, exhausted=False):
        answer = legacy.ANSWER
        env, data, codes = support.candidate(answer, case='grammar')
        calls = []; options = []
        async def create(**kwargs):
            calls.append(copy.deepcopy(kwargs))
            body = json.loads(kwargs['messages'][1]['content'])
            self.assertEqual(body['student_answer'], answer)
            cat = evidence.Catalog(answer, tuple(evidence.Span(**s) for s in body['coverage_evidence']))
            from writing_internal_test_support import internal_wire
            wire = internal_wire(data, codes, cat)
            if len(calls) == 1 or exhausted:
                if fault == 'mode': wire['criteria']['grammar']['mode'] = 'NO_ISSUE'
                else: wire['score'] = 0
            return NS(choices=[NS(message=NS(content=json.dumps(wire)), finish_reason='stop')])
        def client(**kwargs):
            options.append(kwargs)
            return NS(chat=NS(completions=NS(create=create)))
        with patch.object(provider, '_get_client', side_effect=client):
            if exhausted:
                with self.assertRaises(v3.AssessmentUncertain):
                    asyncio.run(v4.evaluate(env['question'], answer, 'B1', env))
                result = None
            else:
                result = asyncio.run(v4.evaluate(env['question'], answer, 'B1', env))
        self.assertEqual(len(calls), 2)
        self.assertEqual(options, [{'max_retries':0, 'timeout':60.0}])
        return result, calls

    def test_no_issue_contradiction_retry_preserves_real_issue(self):
        result, calls = self.run_transport('mode')
        self.assertEqual(result.review['version'], 4)
        self.assertEqual(result.review['assessment']['criteria'][1]['mode'], 'LOCAL_CORRECTION')
        self.assertIn('NO_ISSUE_FIELDS_INVALID', calls[1]['messages'][-1]['content'])
        self.assertNotIn(legacy.ANSWER, calls[1]['messages'][-1]['content'])

    def test_total_mismatch_retry_then_exact_valid_aggregation(self):
        result, calls = self.run_transport('total')
        self.assertEqual(result.score, v4.total(result.review['assessment']['score_breakdown']))
        self.assertIn('V4_SCHEMA_INVALID', calls[1]['messages'][-1]['content'])

    def test_two_invalid_responses_never_return_a_completed_result(self):
        for fault in ('mode','total'):
            with self.subTest(fault=fault): self.run_transport(fault, exhausted=True)

