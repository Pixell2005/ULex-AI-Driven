"""Synthetic answers, actual v5 parser/routes and SDK MockTransport only."""
import asyncio
import copy
import json
import unittest
from unittest.mock import patch
import httpx
import openai
from fastapi.testclient import TestClient
from app.services import writing_ai_first as ai, writing_v3 as base, writing_v4 as old
from app.services import writing_evaluation_transport as catalog_builder, writing_coverage_evidence as ev
from app.services import openai_service as provider
from app.services.learning_review import REVIEW_KEY, stored_review
from app.core.auth import get_current_user
from app.main import app
import test_writing_v3 as fixture
from test_writing_typed_contract import matches
from writing_structured_test_support import packet as structured_packet
from app.services import writing_structured_feedback as structured
from evaluation_singleflight_test_support import EvaluationRpcFixture

GOOD = ('I usually attend classes in the morning. I often review my notes with friends because discussion helps us learn. '
        'Later, I finish my assignments and prepare for the following day. In the evening, I read before going to bed.')
COMPLEX = ('Although the workshop was crowded, I was able to explain my plan, which the other students had not seen before. '
           'If we had more time yesterday, we would have tested each idea; nevertheless, our discussion was useful and clear.')


def basis(name, env, kind='DEMONSTRATED_ACHIEVEMENT'):
    observations = {
        'content': 'The answer presents activities across different parts of the day.',
        'grammar': 'The answer uses subject-and-verb clauses to describe familiar activities.',
        'vocabulary': 'The answer selects concrete words for study activities and daily tasks.',
        'organization': 'The time expressions place the activities in a readable sequence.',
    }
    relations = {
        'content': 'the reader needs relevant activities with detail to understand the described day',
        'grammar': 'the intended activities need clear sentence patterns and time reference',
        'vocabulary': 'the activity words must express what happens rather than unrelated information',
        'organization': 'the order must help the reader follow the activities from beginning to end',
    }
    if kind == 'LIMITED_DEMONSTRATION':
        observations = {
            'content': 'The response names the activities but gives little explanation of their purpose.',
            'grammar': 'The demonstrated clauses use a narrow set of repeated sentence patterns.',
            'vocabulary': 'The demonstrated word choices stay within a small set of familiar activity terms.',
            'organization': 'The response relies on a simple chronological list with few developed links.',
        }
    if kind == 'OBSERVED_ISSUE':
        observations = {n: f'The {n} assessment identifies a specific weakness in the selected part of the response.' for n in base.CRITERIA}
    code = next(c for c, rule in ai.PERFORMANCE_POLICY['codes'].items() if rule['criterion'] == name and rule['kind'] == kind)
    return dict(code=code, task_anchor='OBJECTIVE', observation=observations[name],
        task_relation=f'For the {env["level"]} task "{env["objective"]}", {relations[name]}.')


def candidate(answer=GOOD, level='B1', issue=False, weak=False, catalog=None, envelope=None):
    envelope = envelope or fixture.envelope(level)
    catalog = catalog or catalog_builder.build(answer)
    key = catalog.spans[0].id
    rows = {}
    for name in base.CRITERIA:
        rows[name] = dict(score=85, finding='NO_ISSUE', confidence='SUFFICIENT', focus=None,
            evidence_id=key, performance_basis=basis(name, envelope),
            strength='The submitted sentences communicate a clear sequence.', guidance=None,
            corrections=[], correction_unavailable_reason=None)
    if issue or weak:
        r = rows['grammar']
        r.update(score=35 if weak else 70, finding='ISSUE_IDENTIFIED', focus='GRAMMAR_CONTROL',
            strength=None, performance_basis=basis('grammar', envelope, 'OBSERVED_ISSUE'),
            guidance='Check the subject and verb form in each sentence.',
            correction_unavailable_reason='NO_SAFE_LOCAL_CORRECTION')
    if weak:
        for name in ('content', 'vocabulary', 'organization'):
            rows[name].update(score=25, finding='ISSUE_IDENTIFIED', focus=ai.FOCUSES[name][0], strength=None,
                performance_basis=basis(name, envelope, 'OBSERVED_ISSUE'),
                guidance='Develop one clear task-related idea at a time.')
    packet = dict(transport_version=2, relevance=dict(status='ON_TOPIC', evidence_id=key),
        coverage=[dict(id=r['id'], status='NOT_FULFILLED' if weak else 'FULFILLED', evidence_id=None if weak else key)
                  for r in envelope['requirements']], criteria=rows)
    return envelope, catalog, packet


def parse(answer=GOOD, level='B1', **kwargs):
    env, cat, packet = candidate(answer, level, **kwargs)
    return ai.resolve(packet, cat, answer, base.task.public(env))


class ParserTests(unittest.TestCase):
    def test_all_criterion_focus_score_band_and_level_combinations(self):
        for level in old.POLICY['levels']:
            for name in base.CRITERIA:
                for focus in ai.FOCUSES[name]:
                    for band in old.POLICY['bands']:
                        env, cat, d = candidate(level=level)
                        d['criteria'][name].update(score=band['minimum'], finding='ISSUE_IDENTIFIED', focus=focus,
                            performance_basis=basis(name, env, 'OBSERVED_ISSUE'),
                            guidance='Revise the selected aspect using the task and the whole response.', strength=None)
                        if name == 'grammar':
                            d['criteria'][name]['correction_unavailable_reason'] = 'NO_SAFE_LOCAL_CORRECTION'
                        r = ai.resolve(d, cat, GOOD, base.task.public(env))
                        self.assertEqual(r['ai_assessment']['criteria'][name]['score'], band['minimum'])
                        self.assertTrue(ai.valid_saved(r))

    def test_a1_c2_strong_weak_wrong_partial_and_complex_answers(self):
        for level in old.POLICY['levels']:
            for answer in (GOOD, COMPLEX, 'me go yesterday shop and buy things me not know how explain but I try say what happen then we home again'):
                for weak in (False, True):
                    env, cat, data = candidate(answer, level, weak=weak)
                    self.assertTrue(matches(ai.schema(base.task.public(env), cat), data))
                    review = ai.resolve(data, cat, answer, base.task.public(env))
                    self.assertTrue(ai.valid_saved(review)); self.assertEqual(stored_review(review), review)
                    self.assertEqual(review['ai_assessment']['score_breakdown'], {n: r['score'] for n, r in data['criteria'].items()})
                    self.assertEqual(review['answer_text'], answer)
            env, cat, data = candidate(level=level, weak=True)
            for relevance in ('PARTIALLY_ON_TOPIC', 'OFF_TOPIC'):
                data['relevance']['status'] = relevance
                self.assertTrue(ai.valid_saved(ai.resolve(data, cat, GOOD, base.task.public(env))))

    def test_twelve_no_issue_states_require_supported_performance_basis(self):
        accepted = rejected = 0
        for name in base.CRITERIA:
            for band in old.POLICY['bands']:
                env, cat, data = candidate(); data['criteria'][name]['score'] = band['minimum']
                if band['minimum'] < 80:
                    row = data['criteria'][name]
                    row.update(performance_basis=basis(name, env, 'LIMITED_DEMONSTRATION'),
                               guidance='Develop the task-relevant aspect described in the performance explanation.')
                    review = ai.resolve(data, cat, GOOD, base.task.public(env))
                    self.assertEqual(review['ai_assessment']['criteria'][name]['score'], band['minimum'])
                    self.assertEqual(review['ai_assessment']['criteria'][name]['finding'], 'NO_ISSUE')
                    accepted += 1
                    row['performance_basis'] = basis(name, env)
                    with self.assertRaises(ai.InvalidAssessment) as error:
                        ai.resolve(data, cat, GOOD, base.task.public(env))
                    self.assertEqual(error.exception.reason, 'AI_PERFORMANCE_BASIS_INVALID'); rejected += 1
                else:
                    self.assertTrue(ai.valid_saved(ai.resolve(data, cat, GOOD, base.task.public(env))))
        self.assertEqual((accepted, rejected), (12, 12))

    def test_many_natural_corrections_and_no_operation_engine(self):
        from test_writing_internal_transport import ANSWER
        env, cat, data = candidate(ANSWER, issue=True)
        cases = [('A prototype give them a common way to discuss what the product should do.',
                  'A prototype gives them a common way to discuss what the product should do.', 'A singular subject takes gives.'),
                 ('Customers may thinks it is almost ready and expect the final system too soon.',
                  'Customers may think it is almost ready and expect the final system too soon.', 'Use the base form after may.')]
        data['criteria']['grammar'].update(correction_unavailable_reason=None,
            corrections=[dict(evidence_id=next(s.id for s in cat.spans if s.text == original),
                              corrected_text=corrected, explanation=why) for original, corrected, why in cases])
        with patch('app.services.writing_corrections.reconstruct', side_effect=AssertionError('Legacy operation invoked')):
            r = ai.resolve(data, cat, ANSWER, base.task.public(env))
        self.assertEqual(len(r['ai_assessment']['criteria']['grammar']['corrections']), 2)
        self.assertNotIn('evidence_id', json.dumps(r)); self.assertNotIn('operation', json.dumps(r))
        self.assertEqual(base.word_count(ANSWER), 101)
        self.assertTrue(ai.valid_saved(r))

    def test_complex_correction_outside_old_four_operations_and_unavailable(self):
        env, cat, data = candidate(COMPLEX, issue=True)
        s = next(s for s in cat.spans if 'If we had' in s.text)
        data['criteria']['grammar'].update(correction_unavailable_reason=None,
            corrections=[dict(evidence_id=s.id, corrected_text=s.text.replace('had more time yesterday', 'had had more time yesterday'),
                              explanation='Use the past perfect for the unreal past condition.')])
        self.assertTrue(ai.valid_saved(ai.resolve(data, cat, COMPLEX, base.task.public(env))))
        self.assertTrue(ai.valid_saved(parse(COMPLEX, issue=True)))

    def test_provenance_unicode_duplicate_and_cross_request(self):
        answer = 'Café 😀 visitors have a useful plan. Café 😀 visitors have a useful plan. They explain it clearly and then discuss the next steps.'
        env, cat, data = candidate(answer)
        for s in cat.spans:
            data['criteria']['grammar']['evidence_id'] = s.id
            r = ai.resolve(data, cat, answer, base.task.public(env))
            selected = r['ai_assessment']['criteria']['grammar']['evidence']
            self.assertEqual(answer[selected['start']:selected['end']], selected['text'])
        for value in (None, True, {}, 'unknown', catalog_builder.build(answer).spans[0].id):
            data['criteria']['grammar']['evidence_id'] = value
            with self.assertRaises(ValueError): ai.resolve(data, cat, answer, base.task.public(env))
        from dataclasses import replace
        data['criteria']['grammar']['evidence_id'] = cat.spans[0].id
        corrupt = replace(cat, spans=tuple(replace(s, text='fabricated') for s in cat.spans))
        with self.assertRaises(ValueError): ai.resolve(data, corrupt, answer, base.task.public(env))

    def test_invalid_outputs_coverage_uncertainty_and_score_tampering(self):
        mutations = [lambda d: d.update(score=100), lambda d: d.update(transport_version=True),
            lambda d: d['criteria']['grammar'].update(score=True), lambda d: d['criteria']['grammar'].update(score=-1),
            lambda d: d['criteria']['grammar'].update(score=101), lambda d: d['criteria']['grammar'].update(guidance='Hidden issue'),
            lambda d: d['criteria']['grammar'].update(confidence='MATERIAL_UNCERTAINTY'),
            lambda d: d['criteria']['content'].update(focus='UNKNOWN'), lambda d: d['criteria']['content'].pop('performance_basis'),
            lambda d: d['coverage'][0].update(status='UNCERTAIN'), lambda d: d['coverage'][0].update(status='NOT_FULFILLED', evidence_id=None),
            lambda d: d['relevance'].update(status='OFF_TOPIC'), lambda d: d['relevance'].update(status='UNCERTAIN', evidence_id=None)]
        for mutate in mutations:
            env, cat, d = candidate(); mutate(d)
            with self.subTest(mutate=mutations.index(mutate)), self.assertRaises(ValueError): ai.resolve(d, cat, GOOD, base.task.public(env))
        good = parse()
        for mutate in (lambda r: r['ai_assessment'].update(score=0), lambda r: r['ai_assessment']['score_breakdown'].update(grammar=0),
                       lambda r: r['ai_assessment']['criteria']['grammar']['evidence'].update(text='fiction')):
            bad = copy.deepcopy(good); mutate(bad)
            self.assertFalse(ai.valid_saved(bad)); self.assertIsNone(stored_review(bad))
            self.assertEqual(ai.saved_fields(bad, None)['strengths'], [])

    def test_invalid_natural_correction_shapes_never_become_no_issue(self):
        env, cat, packet = candidate(issue=True)
        for change in (lambda r: r.update(corrections=[{}]),
                       lambda r: r.update(correction_unavailable_reason=None),
                       lambda r: r.update(correction_unavailable_reason='UNKNOWN'),
                       lambda r: r.update(corrections=[dict(evidence_id=cat.spans[0].id, corrected_text=cat.spans[0].text, explanation='No change')], correction_unavailable_reason=None),
                       lambda r: r.update(corrections=[dict(evidence_id='foreign', corrected_text='Changed', explanation='Changed')], correction_unavailable_reason=None)):
            d = copy.deepcopy(packet); change(d['criteria']['grammar'])
            with self.assertRaises(ValueError): ai.resolve(d, cat, GOOD, base.task.public(env))
            self.assertEqual(d['criteria']['grammar']['finding'], 'ISSUE_IDENTIFIED')

    def test_empty_and_below_minimum_rejected_before_provider(self):
        env = fixture.envelope()
        for answer in ('', '  ', 'Only three words.'):
            with patch.object(provider, '_get_client') as client, self.assertRaises(ValueError):
                asyncio.run(ai.evaluate(env['question'], answer, 'B1', env))
            client.assert_not_called()

    def test_half_up_and_model_judgments_not_adjusted(self):
        for values in ((80,80,80,81), (80,80,81,81), (0,1,2,3), (99,99,100,100)):
            env, cat, d = candidate(weak=values[0] < 80)
            for name, score in zip(base.CRITERIA, values): d['criteria'][name]['score'] = score
            r = ai.resolve(d, cat, GOOD, base.task.public(env))
            self.assertEqual(r['ai_assessment']['score'], (sum(values)+2)//4)
            self.assertEqual(list(r['ai_assessment']['score_breakdown'].values()), list(values))

    def test_strict_schema_reuses_bounded_evidence_enum_for_long_answers(self):
        answer = 'I read a short report every morning and discuss ideas with friends. ' * 100
        env, cat, data = candidate(answer)
        schema = ai.schema(base.task.public(env), cat)
        self.assertTrue(matches(schema, data)); self.assertNotIn('anyOf', schema)
        self.assertEqual(schema['$defs']['evidence_id']['enum'], [s.id for s in cat.spans])
        enums = 0
        def visit(value):
            nonlocal enums
            if isinstance(value, dict):
                enums += len(value.get('enum', []))
                if value.get('type') == 'object':
                    self.assertFalse(value['additionalProperties'])
                    self.assertEqual(set(value['required']), set(value['properties']))
                for child in value.values(): visit(child)
            elif isinstance(value, list):
                for child in value: visit(child)
        visit(schema)
        self.assertEqual(json.dumps(schema).count(cat.spans[0].id), 1)


class SDKTests(unittest.TestCase):
    def run_case(self, invalid=0, outcome='normal', route=False, answer=GOOD, envelope=None, language_errors=False):
        calls, clients, options = [], [], []
        env = envelope or fixture.envelope()
        def respond(request):
            sent = json.loads(request.content); calls.append(sent)
            payload = json.loads(sent['messages'][1]['content'])
            cat = ev.Catalog(answer, tuple(ev.Span(**s) for s in payload['answer_evidence']))
            _, _, d = candidate(answer, catalog=cat, envelope=env, issue=language_errors)
            if language_errors:
                g = d['criteria']['grammar']; g['correction_unavailable_reason'] = None
                originals = {'A prototype give them a common way to discuss what the product should do.',
                             'Customers may thinks it is almost ready and expect the final system too soon.'}
                g['corrections'] = [dict(evidence_id=s.id, corrected_text=s.text.replace('prototype give ', 'prototype gives ').replace('may thinks ', 'may think '),
                    explanation='Use agreement with a singular subject and the base verb after a modal.')
                    for s in cat.spans if s.text in originals]
            self.assertEqual(payload['student_answer'], answer)
            self.assertEqual(sent['model'], 'gpt-5.5')
            d = structured_packet(d, cat)
            self.assertEqual(sent['response_format']['json_schema']['schema'], structured.provider_schema(base.task.public(env), cat))
            self.assertTrue(matches(sent['response_format']['json_schema']['schema'], d))
            if len(calls) <= invalid: d['criteria']['grammar']['score'] = 101
            if outcome == 'http': return httpx.Response(503, json={'error': {'message':'synthetic'}})
            if outcome == 'timeout': raise httpx.ConnectTimeout('synthetic')
            message = dict(role='assistant', content=json.dumps(d))
            finish = 'stop'
            if outcome == 'refusal': message['refusal'] = 'synthetic refusal'
            if outcome == 'length': finish = 'length'
            if outcome == 'json': message['content'] = '{'
            if outcome == 'duplicate': message['content'] = '{"transport_version":1,"transport_version":1}'
            if outcome == 'uncertain':
                d['criteria']['grammar']['confidence'] = 'MATERIAL_UNCERTAINTY'; message['content'] = json.dumps(d)
            return httpx.Response(200, json={'id':'offline','object':'chat.completion','created':1,'model':'gpt-5.5',
                'choices':[dict(index=0, finish_reason=finish, message=message)]})
        def factory(**kwargs):
            options.append(kwargs)
            c = openai.AsyncOpenAI(api_key='offline-only', base_url='https://offline.invalid/v1/',
                max_retries=kwargs['max_retries'], http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
            clients.append(c); return c
        previous = dict(app.dependency_overrides)
        try:
            with patch.object(provider, '_get_client', side_effect=factory), patch.object(provider.settings, 'OPENAI_MODEL', 'gpt-4o-mini'):
                if route:
                    row = dict(id=fixture.SESSION, student_id=fixture.USER, material_id=fixture.MATERIAL,
                        skill='writing', score=None, answers={}, cefr_level_at_session='B1')
                    def commit(**kwargs):
                        row.update(kwargs['data'])
                        return dict(row)

                    app.dependency_overrides[get_current_user] = lambda: fixture.IDENTITY
                    with TestClient(app, raise_server_exceptions=False) as browser, \
                         patch('app.core.authorization.supabase_get_one', return_value=fixture.ACTIVE), \
                         patch('app.routes.evaluate.supabase_get_one', side_effect=lambda table,*a,**kw: row if table=='practice_sessions' else {'question_text':env['question']}), \
                         patch.object(base.task, 'load', return_value=env), \
                         patch('app.services.evaluation_singleflight.rpc', side_effect=EvaluationRpcFixture()) as rpc, \
                         patch('app.routes.evaluate.supabase_update_one', side_effect=commit) as update:
                        result = browser.post('/api/ai/evaluate', json={'session_id': fixture.SESSION, 'answer': answer})
                    written = update.call_count
                    operations = [call.args[0] for call in rpc.call_args_list]
                    self.assertEqual(operations, ['claim_practice_evaluation'] + ['touch_practice_evaluation'] * len(calls) +
                        ['complete_claimed_evaluation' if written else 'finish_practice_evaluation'])
                    if written:
                        payload = update.call_args.kwargs['data']; r = payload['answers'][REVIEW_KEY]
                        self.assertEqual(payload['writing_text'], answer)
                        self.assertTrue(ai.valid_saved(r)); self.assertEqual(r['version'], 5)
                        from app.routes.evaluate import get_session_review, _completed_response
                        from app.routes.evaluate import EvaluateRequest
                        from writing_saved_review_test_support import read
                        with patch('app.routes.evaluate._get_profile', return_value=fixture.ACTIVE), patch('app.routes.evaluate.supabase_get_one', side_effect=read({**row, **payload},env)), patch.object(base.task,'load',return_value=env):
                            trusted = asyncio.run(get_session_review(fixture.SESSION, fixture.IDENTITY))
                            recovered = _completed_response({**row, **payload}, EvaluateRequest(session_id=fixture.SESSION, answer=answer), fixture.IDENTITY)
                        self.assertEqual(trusted['review'], r); self.assertEqual(trusted['feedback'], ai.fields(r)['feedback'])
                        self.assertEqual(recovered.review, r)
                else:
                    written = 0
                    try: result = asyncio.run(ai.evaluate(env['question'], answer, env['level'], env))
                    except (ValueError, RuntimeError) as error: result = error
        finally:
            app.dependency_overrides.clear(); app.dependency_overrides.update(previous)
            for client in clients: asyncio.run(client.close())
        self.assertEqual(options, [dict(max_retries=0, timeout=60.0)])
        self.assertLessEqual(len(calls), 2)
        return result, calls, written

    def test_actual_sdk_serialization_success_retry_and_budget(self):
        for invalid, count in ((0,1), (1,2), (2,2)):
            result, calls, _ = self.run_case(invalid)
            self.assertEqual(len(calls), count)
            if invalid < 2: self.assertTrue(ai.valid_saved(result.review))
            else: self.assertIsInstance(result, base.AssessmentUncertain)
        for level in old.POLICY['levels']:
            env = fixture.envelope(level)
            result, calls, _ = self.run_case(envelope=env)
            self.assertTrue(ai.valid_saved(result.review))
            self.assertEqual(result.review['task']['level'], level)
            self.assertIn(json.dumps(old.POLICY['levels'][level]), calls[0]['messages'][0]['content'])

    def test_provider_envelopes_fail_closed_without_sdk_retries(self):
        for outcome, calls in (('http',1), ('timeout',1), ('refusal',1), ('length',2), ('json',2), ('duplicate',2)):
            result, observed, _ = self.run_case(outcome=outcome)
            self.assertIsInstance(result, (RuntimeError, base.AssessmentUncertain)); self.assertEqual(len(observed), calls)

    def test_actual_route_persistence_and_trusted_readback(self):
        result, calls, written = self.run_case(route=True)
        self.assertEqual(result.status_code, 200); self.assertEqual(written, 1); self.assertEqual(len(calls), 1)

    def test_101_word_four_requirement_task_and_two_corrections_through_actual_route(self):
        from test_writing_internal_transport import ANSWER
        env = fixture.create_fixture(dict(objective='Discuss communication in prototyping and its effect on product development.',
            requirements=['Explain communication between developers and stakeholders.', 'Describe requirements elicitation.',
                          'Discuss risks about customer expectations.', 'Give a hypothetical decision-making example.'], source_id=fixture.OFFERED_ID),
            'Prototypes help stakeholders communicate requirements. An early example may look complete. Teams discuss needs and choose the next step.',
            'B1', fixture.IDENTITY_FIELDS)
        result, calls, written = self.run_case(route=True, answer=ANSWER, envelope=env, language_errors=True)
        self.assertEqual(result.status_code, 200); self.assertEqual(written, 1); self.assertEqual(len(calls), 1)
        review = result.json()['review']; a = review['ai_assessment']
        self.assertEqual(review['answer_word_count'], 101); self.assertEqual(len(a['coverage']), 4)
        self.assertEqual(a['criteria']['grammar']['score'], 70); self.assertEqual(a['score'], 81)
        self.assertEqual(len(a['criteria']['grammar']['corrections']), 2)

    def test_invalid_or_uncertain_assessment_does_not_complete(self):
        result, calls, written = self.run_case(invalid=2, route=True)
        self.assertEqual(result.status_code, 422); self.assertEqual(written, 0); self.assertEqual(len(calls), 2)
        result, calls, written = self.run_case(outcome='uncertain', route=True)
        self.assertEqual(result.status_code, 422); self.assertEqual(written, 0); self.assertEqual(len(calls), 2)

    def test_wrong_configured_model_does_not_silently_change_provider(self):
        env = fixture.envelope()
        with patch.object(provider.settings, 'WRITING_EVALUATION_MODEL', 'unapproved'), patch.object(provider, '_get_client') as client:
            with self.assertRaises(RuntimeError): asyncio.run(ai.evaluate(env['question'], GOOD, 'B1', env))
            client.assert_not_called()

    def test_safe_diagnostics_do_not_capture_content_or_ids(self):
        from app.core import evaluation_diagnostics as diagnostic
        trace = {}; token = diagnostic._current.set(trace)
        try:
            ai.failure(ai.InvalidAssessment('AI_FEEDBACK_INVALID'), 3)
            self.assertNotIn('writing_ai_first_failures', trace)
            for n in (1,1,2,3): ai.failure(ai.InvalidAssessment('AI_FEEDBACK_INVALID', 'criteria.grammar'), n)
            self.assertEqual(len(trace['writing_ai_first_failures']), 2)
            self.assertNotIn(GOOD, json.dumps(trace)); self.assertNotIn('evidence_id', json.dumps(trace))
        finally: diagnostic._current.reset(token)


class PreservationTests(unittest.TestCase):
    def test_exact_delta_pins_and_unknown_edits_fail_closed(self):
        # Rebase obsolete task-scope snapshots onto the approved checkpoint.
        # Full production inventory, exact deltas and mutation controls remain.
        from validator_hardening_preservation_support import assert_checkpoint_preserved
        assert_checkpoint_preserved(self)

    def test_historical_v3_v4_review_readers_are_still_actual_production(self):
        import test_writing_v4 as historical
        for level in old.POLICY['levels']:
            r = historical.saved(historical.STRONG, level)
            self.assertEqual(stored_review(r), r)
            self.assertEqual(ai.saved_fields(r,r), old.fields(r))
