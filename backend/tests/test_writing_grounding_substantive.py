"""Synthetic excerpt-only adversarial controls; real parser/route, mocked SDK.

No fixture verdict is a semantic oracle. Optimistic SUPPORTED verdicts are used
against missing-detail controls to verify that exact provenance cannot override
the additional necessary checks. No real PDF, identity or provider response.
"""
import copy
import json
import unittest
import ast
import hashlib
from pathlib import Path
from app.services import writing_generation_support as support, writing_task as task
from test_writing_generation_grounding import route, BODY, CANDIDATE
from writing_grounding_test_support import supported, is_verifier

STAGES = ('The case study has four stages: preparations, data collection, data analysis, and validation. '
          'Preparations use an interview guide to help the team plan clear questions. '
          'The team invites local companies to take part in the study.')
TASK = {'objective': 'Explain the stages of a case study as presented in the excerpt.',
        'requirements': ['Identify the four stages of the case study.',
                         'Describe the purpose of the preparation stage.',
                         'Explain the data analysis stage and its methods.',
                         'Discuss the role of validation in the case study process.']}


def envelope(source=STAGES, candidate=TASK):
    return {'source': {'quote': source}, 'objective': candidate['objective'],
            'requirements': [{'text': r} for r in candidate['requirements']]}


def optimistic(packet):
    return supported(len(json.loads(packet['messages'][1]['content'])['requirements']), packet)


class SubstantiveTests(unittest.TestCase):
    def wire(self, env):
        wire = supported(len(env['requirements']))
        for row in wire['requirements']:
            row['evidence_units'] = [u['index'] for u in support.source_units(env)][:8]
        return wire

    def reject(self, env, mutate=lambda w: None):
        wire = self.wire(env); mutate(wire)
        parsed = support.parse(json.dumps(wire), len(env['requirements']))
        with self.assertRaises(support.GroundingError):
            support.validate_support(parsed, env)

    def test_recorded_task_optimistic_supported_cannot_persist(self):
        response, trace, calls, saved = route(material=STAGES, candidate=TASK, verdict=optimistic)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(len(calls), 2)
        self.assertEqual(saved, [])
        self.assertFalse(trace['persistence_reached'])
        self.assertEqual(trace['writing_grounding']['reason_code'], 'GROUNDING_UNSUPPORTED')

    def test_methods_and_validation_each_independently_rejected(self):
        for requirement in TASK['requirements'][2:]:
            with self.subTest(requirement=requirement):
                self.reject(envelope(candidate={'objective': TASK['objective'], 'requirements': [requirement]}))

    def test_identification_and_explained_preparation_allowed(self):
        env = envelope(candidate={**TASK, 'requirements': TASK['requirements'][:2]})
        support.validate_support(self.wire(env), env)

    def test_actual_explanations_make_all_four_requirements_feasible(self):
        source = STAGES + (' Data analysis uses thematic coding to group repeated interview ideas. '
                           'Validation checks the descriptions with participants to correct misunderstandings.')
        env = envelope(source)
        support.validate_support(self.wire(env), env)
        response, _, calls, saved = route(material=source, candidate=TASK, verdict=optimistic)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(saved), 1)

    def test_wider_pdf_details_are_not_sent_to_verifier(self):
        packet = json.loads(support.messages({**envelope(), 'level': 'B1',
            'word_policy': {'minimum_submit': 20, 'recommended': [80, 120]}})[1]['content'])
        self.assertEqual(packet['source_excerpt'], STAGES)
        self.assertNotIn('thematic coding', json.dumps(packet))
        self.reject(envelope())

    def test_label_only_false_acceptance_controls(self):
        controls = [
            ('The cycle has three phases: evaporation, condensation, and rainfall. '
             'Scientists study the weather each day.', 'Explain the cause of condensation.'),
            ('The project has three steps: planning, testing, and deployment. '
             'Planning uses a shared calendar.', 'Describe the methods of testing.'),
            ('The lesson includes these tools: a ruler, a compass, and a thermometer. '
             'A ruler measures length.', 'Explain how a thermometer works.'),
            ('The stages are drafting, revision and publication. '
             'Drafting begins with an outline.', 'Explain the purpose of publication.'),
        ]
        for source, requirement in controls:
            with self.subTest(requirement=requirement):
                self.reject(envelope(source, {'objective': 'Use the selected text.', 'requirements': [requirement]}))

    def test_copular_label_is_not_substantive_detail(self):
        self.reject(envelope(STAGES + ' Validation is a stage in the process.'))

    def test_mention_only_flag_rejected_for_explanation(self):
        env = envelope(BODY, CANDIDATE)
        self.reject(env, lambda w: w['requirements'][0].update(support_level='MENTION_ONLY'))

    def test_identification_may_use_mention_only(self):
        env = envelope(candidate={**TASK, 'requirements': TASK['requirements'][:1]})
        wire = self.wire(env); wire['requirements'][0].update(support_level='MENTION_ONLY', evidence_units=[0])
        support.validate_support(wire, env)

    def test_procedure_and_dialogue_colons_are_not_just_named_stage_lists(self):
        for source, requirement in [
            ('To make tea: boil water, add leaves, and wait.', 'Explain how to make tea.'),
            ('Maya: I work, study and sleep.', 'Explain what Maya does.'),
        ]:
            env = envelope(source, {'objective': 'Use the selected text.', 'requirements': [requirement]})
            with self.subTest(source=source):
                support.validate_support(self.wire(env), env)

    def test_empty_evidence_is_not_support(self):
        self.reject(envelope(BODY, CANDIDATE), lambda w: w['requirements'][0].update(evidence_units=[]))

    def test_unknown_unit_cannot_claim_other_excerpt(self):
        self.reject(envelope(BODY, CANDIDATE), lambda w: w['requirements'][0].update(evidence_units=[1499]))

    def test_unrelated_nonlist_unit_cannot_launder_list(self):
        self.reject(envelope(), lambda w: w['requirements'][2].update(evidence_units=[0, 1, 2]))

    def test_missing_new_attestation_cannot_use_legacy_blind_verdict(self):
        wire = supported(1)
        del wire['requirements'][0]['support_level']
        del wire['requirements'][0]['evidence_units']
        with self.assertRaises(support.GroundingError): support.parse(json.dumps(wire), 1)

    def test_malformed_duplicate_boolean_or_unbounded_units_rejected(self):
        for indices in ([True], [-1], [0, 0], [1500], list(range(9)), ['0'], None):
            wire = supported(1); wire['requirements'][0]['evidence_units'] = indices
            with self.subTest(indices=indices), self.assertRaises(support.GroundingError):
                support.parse(json.dumps(wire), 1)

    def test_exact_unicode_offsets_no_rewrite_or_duplicate_merging(self):
        source = 'Café teams meet.\nCafé teams meet. They use “notes” to plan.\n\nA price is 12.50.'
        units = support.source_units(envelope(source))
        self.assertEqual([u['text'] for u in units[:2]], ['Café teams meet.', 'Café teams meet.'])
        self.assertNotEqual(units[0]['start'], units[1]['start'])
        for unit in units:
            self.assertEqual(source[unit['start']:unit['end']], unit['text'])
        self.assertTrue(all(a['end'] <= b['start'] for a, b in zip(units, units[1:])))
        self.assertEqual(''.join(source[u['start']:u['end']] for u in units).replace(' ', ''), source.replace(' ', '').replace('\n', ''))

    def test_personal_and_hypothetical_one_through_four_requirements(self):
        for origin, phrase in [('LEARNER_PERSONAL', 'Describe your own practice'),
                               ('HYPOTHETICAL', 'Imagine a hypothetical practice'),
                               ('INDEPENDENT_EXAMPLE', 'Give an independent familiar example')]:
            for count in range(1, 5):
                candidate = {'objective': phrase + ' based on the material.',
                             'requirements': [phrase + f' for situation {i}.' for i in range(count)]}
                env = envelope(BODY, candidate); wire = self.wire(env)
                for row in wire['requirements']:
                    row.update(response_origin=origin, support_level='APPLICATION')
                with self.subTest(origin=origin, count=count): support.validate_support(wire, env)

    def test_source_fact_cannot_be_relabelled_personal(self):
        env = envelope(candidate={**TASK, 'objective': 'Discuss your own opinion about the stages.'})
        def mutate(wire):
            for row in wire['requirements']: row.update(response_origin='LEARNER_PERSONAL', support_level='APPLICATION')
        self.reject(env, mutate)

    def test_unsupported_uncertain_still_do_not_persist(self):
        for verdict in ('UNSUPPORTED', 'UNCERTAIN'):
            def wire(packet, verdict=verdict):
                value = optimistic(packet)
                value.update(verdict=verdict, reason_code='UNCERTAIN' if verdict == 'UNCERTAIN' else 'REQUIREMENT_UNSUPPORTED')
                value['requirements'][0]['verdict'] = verdict
                return value
            response, trace, calls, saved = route(verdict=wire)
            self.assertEqual(response.status_code, 422); self.assertEqual(len(calls), 2)
            self.assertFalse(trace['persistence_reached']); self.assertEqual(saved, [])

    def test_similar_locally_valid_first_candidate_uses_second_then_one_verifier(self):
        question = task.render(CANDIDATE['objective'], [{'text': r} for r in CANDIDATE['requirements']])
        response, trace, calls, saved = route(recent=[question])
        self.assertEqual(response.status_code, 200); self.assertEqual(len(calls), 3)
        self.assertEqual([is_verifier(c) for c in calls], [False, False, True])
        self.assertEqual([r['reason_code'] for r in trace['writing_envelope_attempts']], ['ACCEPTED', 'ACCEPTED'])
        self.assertIn('different grounded angle', calls[1]['messages'][-1]['content'])
        self.assertEqual(len(saved), 1)

    def test_similar_then_false_support_stops_without_fourth_call(self):
        question = task.render(TASK['objective'], [{'text': r} for r in TASK['requirements']])
        response, trace, calls, saved = route(material=STAGES, candidate=TASK, recent=[question], verdict=optimistic)
        self.assertEqual(response.status_code, 422); self.assertEqual(len(calls), 3)
        self.assertEqual(saved, []); self.assertFalse(trace['persistence_reached'])

    def test_same_source_contract_works_at_every_supported_level(self):
        from app.services.writing_policy import POLICY
        for level in POLICY['recommended']:
            env = {**envelope(BODY, CANDIDATE), 'level': level,
                   'word_policy': {'minimum_submit': 20, 'recommended': POLICY['recommended'][level]}}
            with self.subTest(level=level):
                support.validate_support(self.wire(env), env)
                packet = json.loads(support.messages(env)[1]['content'])
                self.assertEqual(packet['level'], level)
                self.assertEqual(packet['source_excerpt'], BODY)

    def test_verifier_instruction_distinguishes_names_from_detail(self):
        env = {**envelope(), 'level': 'B1', 'word_policy': {'minimum_submit': 20, 'recommended': [80, 120]}}
        system = support.messages(env)[0]['content']
        for phrase in ('other PDF sections', 'data', 'methods', 'MENTION_ONLY', 'exact unit', 'NEVER proves', 'UNCERTAIN'):
            self.assertIn(phrase, system)

    def test_exact_current_delta_is_scoped_and_not_executed_as_snapshot(self):
        from writing_substantive_preservation_support import DELTA, before_substantive
        from writing_grounding_diagnostics_preservation_support import before_grounding_diagnostics
        from writing_native_pdf_preservation_support import before_native
        root = Path(__file__).resolve().parents[2]
        self.assertEqual(set(DELTA), {'backend/app/services/writing_task.py', 'backend/app/services/writing_generation_support.py'})
        for name, entry in DELTA.items():
            current = before_grounding_diagnostics(name, before_native(name,(root / name).read_bytes()))
            self.assertEqual(hashlib.sha256(current).hexdigest(), entry['new'])
            previous = before_substantive(name, current)
            self.assertEqual(hashlib.sha256(previous).hexdigest(), entry['old'])
            if name.endswith('writing_task.py'):
                def declarations(raw):
                    return {n.name: ast.dump(n) for n in ast.parse(raw).body
                            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name != 'generate'}
                self.assertEqual(declarations(current), declarations(previous))


if __name__ == '__main__': unittest.main()
