"""Reading diagnostics and applied vocabulary fix; synthetic ASGI/SDK only."""
import copy
import json
from pathlib import Path
import random
import types
import re
import unittest
from unittest.mock import patch

from app.core import reading_generation_diagnostics as observation
from app.core import generation_diagnostics as diag
from app.services import reading_native as native
from test_reading_native_pdf import Harness, verdict


def vocabulary(h):
    h.data['questions'][0].update(type='vocabulary',
        question="What does 'roots' refer to in this passage?",
        options=['Plant organs that absorb water from soil.', 'Leaves that absorb sunlight.',
                 'Clouds that supply water.', 'Food produced by leaves.'])
    h.decision = verdict(h.data)
    h.decision['questions'][0]['correct_answer_explanation'] = 'Roots are plant organs that absorb water from the soil.'


def legacy_vocabulary_validator():
    """Reconstruct the old gate in memory for before/after regression evidence."""
    root = Path(__file__).resolve().parents[2]
    source = (root/'backend/app/services/reading_native.py').read_text(encoding='utf-8')
    diff = (root/'docs/reading-vocabulary-009.proposed.patch').read_text(encoding='utf-8').splitlines(keepends=True)
    # Preserve the original single-deletion proposal as evidence of exact scope.
    deletions = [line[1:] for line in diff[2:] if line.startswith('-')]
    if deletions != ["                'vocabulary':r'context|sentence|phrase|used|means|refers|meaning',\n"]:
        raise AssertionError('Unexpected vocabulary proposal scope')
    if any(line.startswith('+') for line in diff[2:]):
        raise AssertionError('Unexpected additions in proposal')
    if deletions[0].strip() in source: raise AssertionError('Vocabulary fix is not applied')
    # Reproduce ONLY the deleted predicate. Other deprecated style gates are
    # absent now, so their source lines are not valid reconstruction anchors.
    current = native.validate
    def with_old_vocabulary_gate(value, *, approved=True):
        result = current(value, approved=approved)
        if approved:
            for question, metadata in zip(value['questions'],value['reviews']):
                if question['type']=='vocabulary' and not re.search(r'context|sentence|phrase|used|means|refers|meaning',metadata['correct_explanation'],re.I):
                    raise ValueError('Reading explanation does not match its type.')
        return result
    return with_old_vocabulary_gate


class DiagnosticsTests(unittest.TestCase):
    def run_case(self, configure=lambda h: None, expected=422):
        traces = []
        with Harness() as h:
            configure(h)
            with patch.object(diag, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                response = h.generate()
            self.assertEqual(response.status_code, expected)
            record = traces[-1]['reading_native']
            self.assertEqual(record['total_provider_calls'], len(h.calls))
            self.assertLessEqual(len(h.calls), 2)
            self.assertEqual(len(record['attempts']), 1)
            self.assertEqual(record['persistence_reached'], expected == 200)
            if expected != 200: self.assertIsNone(h.row)
            return record, response.json(), len(h.calls)

    def test_full_staging_matches_development_and_reports_the_actual_rejection(self):
        settings = native.settings
        for code, configure, calls, schema, verifier in (
            ('JSON_INVALID', lambda h: setattr(h, 'wire_mode', 'bad_json'), 1, 'NOT_REACHED', 'NOT_REACHED'),
            ('GENERATOR_SCHEMA_INVALID', lambda h: h.data.pop('objective'), 1, 'FAIL', 'NOT_REACHED'),
            ('EVIDENCE_NOT_IN_PASSAGE', lambda h: h.data['questions'][0].update(evidence='PRIVATE_EVIDENCE'),
             1, 'PASS', 'NOT_REACHED'),
            ('VERIFIER_SCHEMA_INVALID', lambda h: h.decision.pop('verdict'), 2, 'PASS', 'NOT_REACHED'),
            ('VERIFIER_REJECTED', lambda h: h.decision.update(verdict='UNSUPPORTED', pdf_support=False),
             2, 'PASS', 'UNSUPPORTED'),
        ):
            with self.subTest(code=code):
                responses = []
                for environment in ('development', 'staging-full'):
                    traces = []
                    with patch.multiple(settings, APP_ENV=environment, STAGING_LIVE_AI_ENABLED=True,
                                        PANELIST_SAVED_ONLY_MODE=False, GENERATION_DIAGNOSTICS=True,
                                        GENERATION_DEEP_DIAGNOSTICS=True), Harness('A2') as h, \
                            patch.object(diag, '_emit', side_effect=traces.append), \
                            patch('app.services.listening_native.random.SystemRandom',
                                  side_effect=lambda: random.Random(41)), \
                            patch.object(diag.deep, 'start', return_value=None) as deep_start:
                        configure(h)
                        h.browser.headers.update({'Authorization': 'Bearer PRIVATE_JWT', 'Cookie': 'PRIVATE_COOKIE'})
                        response = h.generate()
                        self.assertEqual(response.status_code, 422)
                        self.assertEqual(len(h.calls), calls)
                        self.assertIsNone(h.row)
                        responses.append((response.json(), copy.deepcopy(h.calls)))
                    self.assertEqual(len(traces), 1)
                    trace = traces[0]
                    self.assertEqual(trace['request_id'], response.headers['X-ULex-Request-ID'])
                    self.assertEqual(trace['application_error_code'], 'generation_invalid')
                    self.assertEqual(trace['cefr'], 'A2')
                    self.assertEqual(trace['provider_call_count'], calls)
                    attempt = trace['reading_native']['attempts'][0]
                    self.assertEqual(attempt['local_validation_rejection_code'], code)
                    self.assertEqual(attempt['schema_validation_status'], schema)
                    self.assertEqual(attempt['verifier_verdict_category'], verifier)
                    self.assertEqual(attempt['verifier_call_started'], calls == 2)
                    if environment == 'staging-full':
                        deep_start.assert_not_called()
                        self.assertEqual(trace['environment'], environment)
                        self.assertNotIn('action_id', trace)
                        self.assertNotIn('material_id', trace)
                        serialized = json.dumps(trace)
                        for private in ('PRIVATE_', 'offline-placeholder', 'student@example.invalid',
                                        'file_data', 'source_quote', h.data['passage']):
                            self.assertNotIn(private, serialized)
                self.assertTrue(responses[0] == responses[1], 'Full Staging changed the request or public response.')

    def test_success_attempt_roles_counts_parse_schema_and_persistence(self):
        record, _, count = self.run_case(expected=200)
        self.assertEqual(count, 2)
        attempt = record['attempts'][0]
        self.assertEqual(attempt['attempt'], 1)
        for role in ('generator', 'verifier'):
            self.assertTrue(attempt[role+'_call_started'])
            self.assertEqual(attempt[role+'_envelope_status'], 'COMPLETE')
            self.assertEqual(attempt[role+'_parse_status'], 'PASS')
        self.assertEqual(attempt['schema_validation_status'], 'PASS')
        self.assertEqual(attempt['verifier_verdict_category'], 'SUPPORTED')
        self.assertTrue(attempt['accepted'])

    def test_generator_json_schema_and_local_validation_are_distinguishable(self):
        cases = [
            (lambda h: setattr(h, 'wire_mode', 'bad_json'), 'JSON_INVALID'),
            (lambda h: h.data.pop('objective'), 'GENERATOR_SCHEMA_INVALID'),
            (lambda h: h.data['questions'][0].update(correct_index=True), 'KEY_OR_OPTIONS_INVALID'),
            (lambda h: h.data['questions'][0].update(evidence='PRIVATE_HIDDEN_PDF_ONLY'), 'EVIDENCE_NOT_IN_PASSAGE'),
            (lambda h: h.data['questions'][0]['options'].__setitem__(1, h.data['questions'][0]['options'][0]), 'DUPLICATE_OPTIONS'),
        ]
        for configure, code in cases:
            with self.subTest(code=code):
                record, _, _ = self.run_case(configure)
                for attempt in record['attempts']:
                    self.assertEqual(attempt['local_validation_rejection_code'], code)
                    self.assertFalse(attempt['verifier_call_started'])
                    self.assertEqual(attempt['model_role'], 'generation')
                    if code == 'KEY_OR_OPTIONS_INVALID': self.assertEqual(attempt['schema_validation_status'], 'FAIL')
                    if code == 'EVIDENCE_NOT_IN_PASSAGE': self.assertEqual(attempt['schema_validation_status'], 'PASS')

    def test_verifier_schema_and_semantic_negative_flags_are_distinguishable(self):
        for status in ('UNSUPPORTED', 'UNCERTAIN'):
            with self.subTest(status=status):
                record, _, count = self.run_case(lambda h: h.decision.update(verdict=status, pdf_support=False))
                self.assertEqual(count, 2)
                for attempt in record['attempts']:
                    self.assertEqual(attempt['verifier_verdict_category'], status)
                    self.assertEqual(attempt['verifier_failed_check_category'], ['pdf_support'])
                    self.assertEqual(attempt['local_validation_rejection_code'], 'VERIFIER_REJECTED')
                    self.assertEqual(attempt['model_role'], 'verifier')
        record, _, _ = self.run_case(lambda h: h.decision.pop('verdict'))
        self.assertEqual(record['attempts'][0]['verifier_parse_status'], 'PASS')
        self.assertEqual(record['attempts'][0]['local_validation_rejection_code'], 'VERIFIER_SCHEMA_INVALID')

    def test_verifier_json_failure_is_labeled_with_verifier_role(self):
        # Fail only verifier parsing after a valid Generator response.
        original = Harness.respond
        def respond(h, request):
            if json.loads(request.content)['text']['format']['name'].endswith('verifier_v1'):
                h.wire_mode = 'bad_json'
            return original(h, request)
        with patch.object(Harness, 'respond', respond):
            record, _, _ = self.run_case()
        self.assertEqual(record['attempts'][0]['model_role'], 'verifier')
        self.assertEqual(record['attempts'][0]['generator_parse_status'], 'PASS')
        self.assertEqual(record['attempts'][0]['verifier_parse_status'], 'FAIL')
        self.assertEqual(record['attempts'][0]['local_validation_rejection_code'], 'JSON_INVALID')

    def test_invalid_first_candidate_does_not_start_another_generator(self):
        original = Harness.respond
        def respond(h, request):
            if not h.calls:
                h.wire_mode = 'bad_json'
                try: return original(h, request)
                finally: h.wire_mode = None
            return original(h, request)
        with patch.object(Harness, 'respond', respond):
            record, _, count = self.run_case(lambda h: h.decision.update(pdf_support=False))
        self.assertEqual(count, 1)
        self.assertEqual([a['attempt'] for a in record['attempts']], [1])
        self.assertEqual([a['model_role'] for a in record['attempts']], ['generation'])
        self.assertEqual([a['local_validation_rejection_code'] for a in record['attempts']],
                         ['JSON_INVALID'])

    def test_refusal_incomplete_and_transport_preserve_existing_error_budget(self):
        for mode, status, code, expected, calls in (
            ('refusal', 'REFUSED', 'REFUSED_OUTPUT', 422, 1),
            ('incomplete', 'INCOMPLETE', 'INCOMPLETE_OR_ERROR_ENVELOPE', 502, 1),
            ('timeout', 'ERROR', 'PROVIDER_API_OR_TRANSPORT_ERROR', 502, 1),
            ('missing_output', 'INVALID', 'PROVIDER_ENVELOPE_INVALID', 422, 1),
        ):
            with self.subTest(mode=mode):
                record, _, count = self.run_case(lambda h: setattr(h, 'wire_mode', mode), expected)
                self.assertEqual(count, calls)
                self.assertEqual(record['attempts'][0]['generator_envelope_status'], status)
                self.assertEqual(record['attempts'][0]['local_validation_rejection_code'], code)

    def test_wrong_supported_key_and_ambiguous_options_fail_without_persistence(self):
        for index, status, code in ((0, 'CONTRADICTED', 'SEMANTIC_REVIEW_CORRECT_OPTION_NOT_SUPPORTED'),
                                    (1, 'SUPPORTED', 'SEMANTIC_REVIEW_MULTIPLE_SUPPORTED_OPTIONS')):
            with self.subTest(code=code):
                record, _, count = self.run_case(lambda h: h.decision['questions'][0]['option_assessments'][index].update(assessment=status))
                self.assertEqual(count, 2)
                self.assertEqual(record['attempts'][0]['local_validation_rejection_code'], code)

    def test_legacy_vocabulary_gate_false_rejection_reproduced_in_memory(self):
        with patch.object(native, 'validate', legacy_vocabulary_validator()):
            record, _, count = self.run_case(vocabulary)
        self.assertEqual(count, 2)
        self.assertEqual([a['local_validation_rejection_code'] for a in record['attempts']], ['TYPE_STYLE_GATE'])

    def test_applied_vocabulary_fix_accepts_previously_rejected_valid_explanation(self):
        record, _, count = self.run_case(vocabulary, 200)
        self.assertEqual(count, 2)
        self.assertTrue(record['attempts'][0]['accepted'])

    def test_applied_fix_preserves_semantic_evidence_keys_and_ambiguity_rejection(self):
        def invalid_explanation(h):
            vocabulary(h)
            h.decision['questions'][0]['correct_answer_explanation'] = 'The correct answer is option A.'
        def hidden_evidence(h):
            vocabulary(h); h.data['questions'][0]['evidence'] = 'PRIVATE_HIDDEN_PDF_ONLY'
        def wrong_key(h):
            vocabulary(h); h.decision['questions'][0]['option_assessments'][0]['assessment'] = 'CONTRADICTED'
        def ambiguous(h):
            vocabulary(h); h.decision['questions'][0]['option_assessments'][1]['assessment'] = 'SUPPORTED'
        def unsupported(h):
            vocabulary(h); h.decision['pdf_support'] = False
        def uncertain(h):
            vocabulary(h); h.decision['verdict'] = 'UNCERTAIN'
        for configure in (invalid_explanation, hidden_evidence, wrong_key, ambiguous, unsupported, uncertain):
            with self.subTest(case=configure.__name__): self.run_case(configure)

    def test_diagnostics_noninterference_disabled_and_failed_sink(self):
        self.run_case(expected=200)
        with patch.object(observation, '_observe', side_effect=RuntimeError('PRIVATE_OBSERVER_SECRET')):
            with Harness() as h:
                generated = h.generate()
                self.assertEqual(generated.status_code, 200)
                self.assertEqual(len(h.calls), 2)
                self.assertNotIn('PRIVATE_OBSERVER_SECRET', generated.text)
        with patch.object(observation, '_observe', side_effect=RuntimeError('PRIVATE_OBSERVER_SECRET')):
            with Harness() as h:
                h.decision['pdf_support'] = False
                self.assertEqual(h.generate().status_code, 422)
                self.assertIsNone(h.row)
                self.assertEqual(len(h.calls), 2)
        token = diag._current.set(None)
        try: observation.observe('call', role='generation')
        finally: diag._current.reset(token)
        with patch.object(native.settings, 'GENERATION_DIAGNOSTICS', False):
            with Harness() as h:
                self.assertEqual(h.generate().status_code, 200)
                self.assertEqual(len(h.calls), 2)
        with Harness() as h, patch.object(diag, '_emit', side_effect=OSError('PRIVATE_SINK_SECRET')):
            response = h.generate()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(h.calls), 2)
            self.assertNotIn('PRIVATE_SINK_SECRET', response.text)

    def test_privacy_allowlists_bounded_trace_and_no_other_skill_observation(self):
        record, _, _ = self.run_case(expected=200)
        encoded = json.dumps(record)
        self.assertNotIn('Roots', encoded)
        self.assertNotIn('Plants', encoded)
        self.assertNotIn('11111111', encoded)
        trace = diag.Trace(); trace.data['skill'] = 'reading'; token = diag._current.set(trace)
        try:
            for n in range(1, 9):
                diag.begin_attempt(n); observation.observe('attempt')
                for _ in range(6): observation.observe('call', role='generation')
                observation.observe('rejection', code='PRIVATE_TOKEN_OR_PASSAGE')
                observation.observe('parse', role='verifier', status='PRIVATE_OUTPUT')
                observation.observe('verdict', status='SUPPORTED', failed_checks=['PRIVATE_FLAG', 'visible_answerability'])
            data = trace.data['reading_native']
            self.assertEqual(len(data['attempts']), 2)
            self.assertEqual(data['total_provider_calls'], 4)
            self.assertNotIn('PRIVATE_', json.dumps(data))
            self.assertEqual(observation.reason(ValueError('PRIVATE_TOKEN_OR_PASSAGE')), 'UNKNOWN_VALIDATION')
            trace.data = {'skill': 'speaking'}
            observation.observe('attempt')
            self.assertNotIn('reading_native', trace.data)
        finally: diag._current.reset(token)

    def test_local_sql_contracts_keep_008_keyword_and_009_removes_it(self):
        root = Path(__file__).resolve().parents[2]
        predicate = "IF kind='vocabulary' AND t !~*"
        self.assertIn(predicate, (root/'supabase/migrations/008_reading_semantic_review.sql').read_text(encoding='utf-8'))
        self.assertNotIn(predicate, (root/'supabase/migrations/009_semantic_review_meaning_validation.sql').read_text(encoding='utf-8'))


if __name__ == '__main__': unittest.main()
