"""Observation-only regression: actual route/SDK mock, no live providers/data."""
import ast
import asyncio
import copy
import hashlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock

from app.core import generation_diagnostics as generation, writing_generation_diagnostics as diagnostics
from app.services import writing_generation_support as support
from test_writing_generation_grounding import route, BODY, CANDIDATE
from test_writing_grounding_substantive import STAGES, TASK, optimistic, envelope
from writing_grounding_test_support import supported

SENTINEL = 'PRIVATE_SENTINEL_DIAGNOSTICS_NEVER_RETAIN'


def wire_with(**changes):
    def wire(packet):
        value = optimistic(packet)
        value['requirements'][0].update(changes)
        return value
    return wire


class DiagnosticTests(unittest.TestCase):
    def detail(self, trace):
        detail = trace['writing_grounding_support']
        self.assertEqual(set(detail), {'checkpoint', 'json_decoded', 'schema_validated',
                         'support_checks_completed', 'finish_reason', 'requirements'})
        self.assertNotIn(SENTINEL, json.dumps(trace))
        return detail

    def test_supported_has_completed_actual_checks(self):
        response, trace, calls, saved = route()
        self.assertEqual(response.status_code, 200); self.assertEqual(len(calls), 2); self.assertEqual(len(saved), 1)
        self.assertEqual(trace['writing_grounding']['semantic_reason'], 'SUPPORTED')
        detail = self.detail(trace)
        self.assertEqual(detail['checkpoint'], 'COMPLETE')
        for key in ('json_decoded', 'schema_validated', 'support_checks_completed'): self.assertIs(detail[key], True)
        self.assertEqual(detail['finish_reason'], 'stop')
        self.assertEqual(detail['requirements'][0]['check_code'], 'SUPPORT_CHECK_PASSED')
        self.assertIs(detail['requirements'][0]['evidence_units_valid'], True)

    def test_real_case_shape_records_actual_rejection_and_unvisited_row(self):
        response, trace, calls, saved = route(material=STAGES, candidate=TASK, verdict=optimistic)
        self.assertEqual(response.status_code, 422); self.assertEqual(len(calls), 2); self.assertEqual(saved, [])
        aggregate = trace['writing_grounding']
        self.assertEqual(aggregate['reason_code'], 'GROUNDING_UNSUPPORTED')
        self.assertEqual(aggregate['semantic_reason'], 'REQUIREMENT_UNSUPPORTED')
        self.assertEqual(aggregate['requirement_count'], 4)
        detail = self.detail(trace); self.assertEqual(detail['checkpoint'], 'REQUIREMENT_SUPPORT')
        self.assertIs(detail['support_checks_completed'], False)
        rows = detail['requirements']
        self.assertEqual([r['check_status'] for r in rows], ['PASS', 'PASS', 'FAIL', 'NOT_CHECKED'])
        self.assertEqual(rows[2]['check_code'], 'NAMED_ITEM_DETAIL_MISSING')
        self.assertEqual(rows[2]['support_level'], 'SUBSTANTIVE')
        self.assertIs(rows[2]['evidence_units_valid'], True)  # References exact, semantics insufficient.
        self.assertIsNone(rows[3]['evidence_units_valid']); self.assertIsNone(rows[3]['check_code'])
        self.assertFalse(trace['persistence_reached'])

    def test_provider_unsupported_and_uncertain_are_observed_not_guard_passes(self):
        for verdict in ('UNSUPPORTED', 'UNCERTAIN'):
            def wire(packet):
                value = optimistic(packet)
                value.update(verdict=verdict, reason_code='UNCERTAIN' if verdict == 'UNCERTAIN' else 'REQUIREMENT_UNSUPPORTED')
                value['requirements'][0]['verdict'] = verdict
                return value
            response, trace, calls, saved = route(verdict=wire)
            self.assertEqual(response.status_code, 422); self.assertEqual(saved, [])
            detail = self.detail(trace); self.assertEqual(detail['checkpoint'], 'MODEL_VERDICT')
            self.assertIs(detail['support_checks_completed'], True)  # Loop returned; task NOT accepted.
            row = detail['requirements'][0]
            self.assertEqual(row['check_status'], 'SKIPPED'); self.assertEqual(row['check_code'], 'MODEL_' + verdict)
            self.assertIsNone(row['evidence_units_valid']); self.assertFalse(trace['persistence_reached'])

    def test_malformed_json_flags_do_not_invent_schema_or_rows(self):
        response, trace, calls, saved = route(malformed='not JSON ' + SENTINEL)
        self.assertEqual(response.status_code, 422); self.assertEqual(saved, [])
        self.assertEqual(trace['writing_grounding']['requirement_count'], 1)  # Known from authoritative task.
        detail = self.detail(trace); self.assertEqual(detail['checkpoint'], 'JSON_DECODE')
        self.assertIs(detail['json_decoded'], False); self.assertIsNone(detail['schema_validated'])
        self.assertIsNone(detail['support_checks_completed']); self.assertEqual(detail['requirements'], [])

    def test_malformed_schema_does_not_log_unvalidated_support_values(self):
        response, trace, _, saved = route(verdict=wire_with(support_level=SENTINEL))
        self.assertEqual(response.status_code, 422); self.assertEqual(saved, [])
        detail = self.detail(trace); self.assertEqual(detail['checkpoint'], 'SCHEMA_VALIDATION')
        self.assertIs(detail['json_decoded'], True); self.assertIs(detail['schema_validated'], False)
        self.assertEqual(detail['requirements'], []); self.assertIsNone(detail['support_checks_completed'])

    def test_finish_reason_and_envelope_failure_remain_unknown_where_unobserved(self):
        response, trace, _, saved = route(finish='length')
        self.assertEqual(response.status_code, 422); self.assertEqual(saved, [])
        detail = self.detail(trace); self.assertEqual(detail['finish_reason'], 'length')
        self.assertEqual(detail['checkpoint'], 'RESPONSE_ENVELOPE')
        self.assertIsNone(detail['json_decoded']); self.assertIsNone(detail['schema_validated'])

    def test_missing_choices_records_response_envelope_boundary(self):
        trace = SimpleNamespace(data={'skill': 'writing', 'provider_call_count': 2}, attempt={'number': 2})
        token = generation._current.set(trace)
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(return_value=SimpleNamespace(choices=[])))))
        env = {**envelope(BODY, CANDIDATE), 'level': 'B1', 'word_policy': {'minimum_submit': 20, 'recommended': [80, 120]}}
        try:
            with self.assertRaises(support.GroundingError): asyncio.run(support.verify(client, env, 'synthetic'))
        finally: generation._current.reset(token)
        self.assertEqual(client.chat.completions.create.await_count, 1)
        detail = self.detail(trace.data)
        self.assertEqual(detail['checkpoint'], 'RESPONSE_ENVELOPE')
        self.assertIsNone(detail['finish_reason']); self.assertIsNone(detail['json_decoded'])
        self.assertEqual(trace.data['writing_grounding']['reason_code'], 'GROUNDING_RESPONSE_INVALID')

    def test_provider_error_has_no_inferred_response_information(self):
        response, trace, _, saved = route(provider_error=True)
        self.assertEqual(response.status_code, 502); self.assertEqual(saved, [])
        detail = self.detail(trace); self.assertEqual(detail['checkpoint'], 'SDK_REQUEST')
        self.assertIsNone(detail['finish_reason']); self.assertIsNone(detail['json_decoded'])
        self.assertEqual(detail['requirements'], [])

    def check_rejection(self, candidate, source, wire, code, units_valid=True):
        response, trace, calls, saved = route(material=source, candidate=candidate, verdict=wire)
        self.assertEqual(response.status_code, 422); self.assertEqual(len(calls), 2); self.assertEqual(saved, [])
        detail = self.detail(trace); row = next(r for r in detail['requirements'] if r['check_status'] == 'FAIL')
        self.assertEqual(row['check_code'], code); self.assertIs(row['evidence_units_valid'], units_valid)
        self.assertFalse(trace['persistence_reached'])
        return trace

    def test_invalid_unit_records_reference_failure_not_semantic_conclusion(self):
        trace = self.check_rejection(CANDIDATE, BODY, wire_with(evidence_units=[1499]), 'EVIDENCE_UNIT_UNKNOWN', False)
        self.assertEqual(trace['writing_grounding']['reason_code'], 'GROUNDING_SCHEMA_INVALID')
        self.assertIsNone(trace['writing_grounding']['semantic_reason'])

    def test_empty_and_none_support_record_distinct_observed_causes(self):
        self.check_rejection(CANDIDATE, BODY, wire_with(evidence_units=[]), 'EVIDENCE_EMPTY')
        self.check_rejection(CANDIDATE, BODY, wire_with(support_level='NONE'), 'SUPPORT_NONE')

    def test_origin_and_source_application_mismatches(self):
        self.check_rejection(CANDIDATE, BODY, wire_with(response_origin='LEARNER_PERSONAL', support_level='APPLICATION'), 'ORIGIN_APPLICATION_MISMATCH')
        self.check_rejection(CANDIDATE, BODY, wire_with(support_level='APPLICATION'), 'SOURCE_APPLICATION_MISMATCH')

    def test_personal_objective_cannot_relabel_source_fact_observation(self):
        candidate = {'objective': 'Discuss your own opinion about the case study.', 'requirements': TASK['requirements'][2:3]}
        self.check_rejection(candidate, STAGES, wire_with(response_origin='LEARNER_PERSONAL', support_level='APPLICATION'), 'SOURCE_FACT_RELABELED')

    def test_mention_only_and_label_only_rejections_remain_distinct(self):
        self.check_rejection(CANDIDATE, BODY, wire_with(support_level='MENTION_ONLY'), 'MENTION_ONLY_FOR_DETAIL')
        candidate = {'objective': TASK['objective'], 'requirements': TASK['requirements'][2:3]}
        self.check_rejection(candidate, STAGES, wire_with(evidence_units=[0]), 'LABEL_ONLY_SUPPORT')

    def test_diagnostic_sink_failure_does_not_change_outcome_or_budget(self):
        for method in ('__init__', 'mark', 'parsed', 'check', 'record'):
            for reject in (False, True):
                options = {'material': STAGES, 'candidate': TASK, 'verdict': optimistic} if reject else {}
                expected, _, expected_calls, expected_saved = route(**options)
                with patch.object(diagnostics.SupportObservation, method, side_effect=RuntimeError(SENTINEL)):
                    actual, trace, calls, saved = route(**options)
                with self.subTest(method=method, reject=reject):
                    self.assertEqual(actual.status_code, expected.status_code)
                    self.assertEqual(actual.json(), expected.json())
                    self.assertEqual(len(calls), len(expected_calls)); self.assertEqual(len(saved), len(expected_saved))
                    self.assertNotIn(SENTINEL, json.dumps(trace))

    def test_callbacks_none_and_enabled_preserve_all_existing_decisions(self):
        env = envelope(BODY, CANDIDATE)
        wires = [supported(1), supported(1)]
        wires[1]['requirements'][0]['support_level'] = 'MENTION_ONLY'
        for wire in wires:
            results = []
            for observer in (None, diagnostics.SupportObservation()):
                try:
                    value = support.parse(json.dumps(wire), 1, observer)
                    diagnostics.observe_support(observer, 'parsed', value)
                    result = support.validate_support(value, env, observer)
                    results.append(('RETURNED', result))
                except support.GroundingError as error:
                    results.append(('RAISED', type(error).__name__, error.code, str(error)))
            self.assertEqual(results[0], results[1])

    def test_privacy_filters_observer_fields_to_fixed_metadata(self):
        trace = SimpleNamespace(data={'skill': 'writing'})
        token = generation._current.set(trace)
        try:
            obs = diagnostics.SupportObservation()
            value = supported(1); obs.parsed(value)
            obs.requirements[0].update(raw=SENTINEL, evidence_units=[SENTINEL], support_level=SENTINEL)
            obs.finish_reason = SENTINEL; diagnostics.observe_support(obs, 'record')
            encoded = json.dumps(trace.data)
            self.assertNotIn(SENTINEL, encoded)
            self.assertNotIn('"evidence_units"', encoded)
            self.assertIsNone(trace.data['writing_grounding_support']['requirements'][0]['support_level'])
        finally: generation._current.reset(token)

    def test_nonwriting_trace_is_not_modified(self):
        trace = SimpleNamespace(data={'skill': 'reading'}); before = copy.deepcopy(trace.data)
        token = generation._current.set(trace)
        try: diagnostics.observe_support(diagnostics.SupportObservation(), 'mark', 'SDK_REQUEST')
        finally: generation._current.reset(token)
        self.assertEqual(trace.data, before)

    def test_three_call_path_keeps_same_budget_and_no_sdk_retry(self):
        question = CANDIDATE['objective'] + '\n\nRequirements:\n1. ' + CANDIDATE['requirements'][0]
        response, trace, calls, saved = route(recent=[question])
        self.assertEqual(response.status_code, 200); self.assertEqual(len(calls), 3); self.assertEqual(len(saved), 1)
        self.assertEqual(trace['writing_grounding']['provider_call'], 3)

    def test_exact_delta_preserves_predicates_prompts_and_other_production_declarations(self):
        from writing_grounding_diagnostics_preservation_support import DELTA, before_grounding_diagnostics
        from writing_gpt55_preservation_support import before_gpt55
        root = Path(__file__).resolve().parents[2]
        self.assertEqual(set(DELTA), {'backend/app/services/writing_generation_support.py', 'backend/app/core/writing_generation_diagnostics.py'})
        for name, item in DELTA.items():
            current = before_gpt55(name,(root / name).read_bytes()); before = before_grounding_diagnostics(name, current)
            self.assertEqual(hashlib.sha256(current).hexdigest(), item['new'])
            self.assertEqual(hashlib.sha256(before).hexdigest(), item['old'])
            old = {n.name: n for n in ast.parse(before).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
            new = {n.name: n for n in ast.parse(current).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
            if name.endswith('writing_generation_support.py'):
                for fn in ('validate_support', 'parse'):
                    tests = lambda node: [ast.dump(n.test) for n in ast.walk(node) if isinstance(n, ast.If)]
                    self.assertEqual(tests(old[fn]), tests(new[fn]))
                allowed = {'validate_support', 'parse', 'verify', 'GroundingError'}
            else: allowed = set()
            for key in set(old) - allowed:
                self.assertEqual(ast.dump(old[key]), ast.dump(new[key]), key)
            if 'verify' in old:
                calls = lambda node: [ast.dump(n) for n in ast.walk(node) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute) and n.func.attr == 'create']
                self.assertEqual(calls(old['verify']), calls(new['verify']))


if __name__ == '__main__': unittest.main()
