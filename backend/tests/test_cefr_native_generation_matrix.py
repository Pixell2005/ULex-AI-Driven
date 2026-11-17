"""All 24 CEFR/skill contracts via existing offline ASGI + SDK harnesses.

Positive/negative verdicts are explicit synthetic oracles, not GPT reliability proof.
No evaluation, STT or TTS is requested by this suite.
"""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import httpx

from fastapi.testclient import TestClient
from app.core import generation_diagnostics as diagnostics
from app.services import reading_native, listening_native, writing_pdf, writing_task, speaking_source
from app.services.exercise_design import LEVELS as RULES
from app.services.speaking_semantics import CEFR as SPEAKING_RULES
from app.services.writing_policy import POLICY
from app.services.generation_pedagogy import policy as pedagogical_policy, instructions as pedagogical_instructions
from fixtures.cefr_native_materials import LEVELS, SOURCES, TEXTS, CHALLENGE, questions
from test_reading_native_pdf import Harness as ReadingHarness
from test_listening_native_pdf import Harness as ListeningHarness
from speaking_native_test_support import Harness as SpeakingHarness, verdict as speaking_verdict
from test_writing_native_pdf import route as writing_route, supported as writing_verdict, synthetic_pdf
from generation_test_support import safe_rpc

SKILLS = ('reading', 'listening', 'speaking', 'writing')
MODES = ('valid', 'unsupported', 'cefr_rejected', 'schema', 'bad_action', 'bad_profile', 'binding', 'wrong_key',
         'paraphrase', 'keyword_invalid', 'absent_evidence', 'uncertain', 'insufficient_source', 'ambiguous', 'crlf')
PDFS = {name: synthetic_pdf(source) for name, source in SOURCES.items()}
RESULTS = []


def objective(topic, level, reading):
    rows = questions(topic, level, RULES[level][1])
    if reading:
        return {'objective': CHALLENGE[level][0], 'passage': TEXTS[topic][level],
                'questions': [{k: q[k] for k in ('id', 'type', 'question', 'options', 'correct_index', 'evidence')} for q in rows]}, {
                    'verdict': 'SUPPORTED', **{k: True for k in reading_native.CHECKS},
                    'questions': [{'id': q['id'], 'supported': True, 'visible_answerable': True,
                                   'correct_answer_explanation': q['explanation'],
                                   'option_assessments': [{'option_index': j, 'assessment': 'SUPPORTED' if j == q['correct_index'] else 'NOT_SUPPORTED',
                                                           'explanation': q['option_explanations'][j]} for j in range(4)]} for q in rows]}
    return {'objective': CHALLENGE[level][0], 'script': TEXTS[topic][level], 'questions': rows}, {
        'verdict': 'SUPPORTED', **{k: True for k in listening_native.CHECKS},
        'questions': [{'id': q['id'], 'supported': True, 'audible_answer': True} for q in rows]}


class MatrixTests(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        # New external artifact only, supplied by the isolated runner's caller.
        path = os.environ.get('ULEX_CEFR_MATRIX_REPORT')
        if path:
            Path(path).write_text(json.dumps(RESULTS, indent=2), encoding='utf-8')

    def run_combination(self, level, skill, topic, mode):
        previous = TestClient.post
        def post(browser, url, *args, **kwargs):
            if url == '/api/ai/exercise':
                body = dict(kwargs['json']); body['level'] = 'B1'  # intentionally stale UI
                if mode == 'bad_action': body['action_id'] = 'invalid-action'
                kwargs['json'] = body
            return previous(browser, url, *args, **kwargs)

        expected = 200 if mode in ('valid', 'binding', 'paraphrase', 'crlf') else 409 if mode == 'bad_profile' else 422
        traces = []
        content = PDFS[topic]
        if mode == 'insufficient_source':
            content = synthetic_pdf('Course title. Author and publication metadata only.')
        if skill == 'writing':
            candidate = {'category': 'SOURCE_DEPENDENT', 'context': TEXTS[topic][level],
                         'objective': CHALLENGE[level][0], 'requirements': [CHALLENGE[level][1], 'Use only the supplied context for source facts.'],
                         'source_summary': SOURCES[topic]}
            decision = writing_verdict(2)
            if mode == 'crlf': candidate['context'] = candidate['context'].replace('. ', '.\r\n', 1)
            if mode == 'unsupported': decision.update(verdict='UNSUPPORTED', reason='OBJECTIVE_UNSUPPORTED', objective_supported=False)
            if mode == 'cefr_rejected': decision.update(verdict='UNSUPPORTED', reason='CEFR_MISMATCH', cefr_suitable=False)
            if mode == 'schema': candidate.pop('objective')
            if mode == 'paraphrase':
                candidate['requirements'] = [f'{i+1}. {r}' for i, r in enumerate(candidate['requirements'])]
            if mode in ('keyword_invalid', 'absent_evidence', 'insufficient_source', 'ambiguous'):
                if mode == 'keyword_invalid': candidate['objective'] += ' Explain the main idea because clues suggest it.'
                decision.update(verdict='UNSUPPORTED', reason='CONTEXT_UNSUPPORTED', context_supported=False)
                if mode == 'insufficient_source': decision['source_substantive'] = False
            if mode == 'uncertain': decision.update(verdict='UNCERTAIN', reason='UNCERTAIN')
            with patch.object(TestClient, 'post', post):
                response, trace, packets, saved, downloads = writing_route(level='INVALID' if mode == 'bad_profile' else level,
                    candidate=candidate, verdict=decision, pdf=content)
            persisted = len(saved)
            if mode == 'binding' and response.status_code == 200:
                params = saved[0].args[1]; public = safe_rpc('persist_generated_practice', params)
                session = {'id': public['session_id'], 'student_id': params['p_owner'], 'material_id': params['p_material']}
                action = {'action_id': params['p_action'], 'owner_id': params['p_owner'], 'material_id': params['p_material'],
                          'session_id': session['id'], 'skill': skill, 'cefr_level': level, 'safe_response': public}
                with patch.object(writing_task, 'supabase_select', return_value=[action]), self.assertRaises(ValueError):
                    writing_task.load(session, response.json()['question'], 'A2' if level == 'A1' else 'A1')
        else:
            harness = {'reading': ReadingHarness, 'listening': ListeningHarness, 'speaking': SpeakingHarness}[skill]
            with harness(level) as h:
                if skill in ('reading', 'listening'):
                    h.data, h.decision = objective(topic, level, skill == 'reading')
                    if mode == 'crlf':
                        field = 'passage' if skill == 'reading' else 'script'
                        h.data[field] = h.data[field].replace('. ', '.\r\n', 1)
                    h.download = lambda bucket, path: content
                    # __enter__ bound the download mock before this assignment.
                    with_download = patch('app.services.supabase_service.supabase_download_object', return_value=content)
                    if mode == 'unsupported': h.decision.update(verdict='UNSUPPORTED', pdf_support=False)
                    if mode == 'cefr_rejected': h.decision.update(verdict='UNSUPPORTED', cefr_suitable=False)
                    if mode == 'schema': h.data.pop('objective')
                    if mode == 'paraphrase':
                        # Preserve every source token; alter only quote whitespace.
                        for q in h.data['questions']:
                            q['evidence'] = q['evidence'].replace(' ', '  ')
                        if skill == 'reading':
                            for q, row in zip(h.data['questions'], h.decision['questions']):
                                row['correct_answer_explanation'] = q['options'][q['correct_index']].rstrip('.') + '; this matches the described relationship.'
                    if mode == 'absent_evidence': h.data['questions'][0]['evidence'] = 'An absent rocket crossed a violet ocean.'
                    if mode in ('keyword_invalid', 'insufficient_source'):
                        if mode == 'keyword_invalid': h.data['objective'] += ' Main idea because clues suggest meaning.'
                        h.decision.update(verdict='UNSUPPORTED', pdf_support=False)
                    if mode == 'ambiguous':
                        h.decision.update(verdict='UNSUPPORTED')
                        h.decision['unique_keys' if skill == 'reading' else 'no_ambiguity'] = False
                    if mode == 'uncertain': h.decision.update(verdict='UNCERTAIN')
                    if mode == 'wrong_key':
                        h.data['questions'][0]['correct_index'] = 1
                        if skill == 'listening': h.decision.update(verdict='UNSUPPORTED', keys_supported=False)
                else:
                    h.pdf = content
                    h.candidate.update(objective=CHALLENGE[level][0], requirements=[CHALLENGE[level][1], 'Use only the visible context for source facts.'],
                                       public_context=TEXTS[topic][level])
                    if mode == 'crlf': h.candidate['public_context'] = h.candidate['public_context'].replace('. ', '.\r\n', 1)
                    with_download = patch('app.services.supabase_service.supabase_download_object', return_value=content)
                    if mode in ('unsupported', 'cefr_rejected'):
                        row = speaking_verdict(2)
                        row.update(verdict='UNSUPPORTED', reason='CEFR_MISMATCH' if mode == 'cefr_rejected' else 'UNSUPPORTED')
                        row['cefr_suitable' if mode == 'cefr_rejected' else 'objective_supported'] = False
                        h.verdicts = [copy.deepcopy(row), copy.deepcopy(row)]
                    if mode == 'schema': h.candidate.pop('objective')
                    if mode == 'paraphrase':
                        h.candidate['requirements'] = [f'{i+1}) {r}' for i, r in enumerate(h.candidate['requirements'])]
                    if mode in ('keyword_invalid', 'absent_evidence', 'insufficient_source', 'ambiguous', 'uncertain'):
                        if mode == 'keyword_invalid': h.candidate['objective'] += ' Explain the main idea because clues suggest it.'
                        row = speaking_verdict(2)
                        row.update(verdict='UNCERTAIN' if mode == 'uncertain' else 'UNSUPPORTED',
                                   reason='UNCERTAIN' if mode == 'uncertain' else 'UNSUPPORTED')
                        row['context_supported'] = False
                        if mode == 'insufficient_source': row['source_substantive'] = False
                        h.verdicts = [copy.deepcopy(row), copy.deepcopy(row)]
                if mode == 'bad_profile': h.level = 'INVALID'
                with with_download, patch.object(TestClient, 'post', post), patch.object(diagnostics, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                    response = h.generate()
                trace = traces[-1]
                packets = [p for _, p in h.calls] if skill == 'speaking' else h.calls
                persisted = h.generated if skill == 'speaking' else int(h.row is not None)
                if mode == 'binding' and response.status_code == 200:
                    other = 'A2' if level == 'A1' else 'A1'
                    if skill == 'speaking':
                        with self.assertRaises(ValueError): speaking_source.decode(h.action['safe_response']['instruction'], h.question['question_text'], other)
                    else:
                        h.row['cefr_level_at_session'] = other
                        with self.assertRaises(ValueError):
                            if skill == 'reading': reading_native.load(h.row, h.rows, h.read)
                            else: listening_native.bound(h.row, h.rows)
        self.assertEqual(response.status_code, expected, (level, skill, topic, mode))
        self.assertEqual(persisted, int(expected == 200), (level, skill, topic, mode))
        bound = 2 if skill == 'writing' else 4
        self.assertLessEqual(len(packets), bound)
        if mode in ('bad_action', 'bad_profile'): self.assertEqual(len(packets), 0)
        if skill == 'writing' and mode == 'schema': self.assertEqual(len(packets), 1)
        if expected == 200:
            self.assertEqual(response.json()['level'], level)
            self.assertEqual(len(packets), 2)
            if mode == 'crlf':
                # The mandatory reviewer must see the original line endings,
                # not a silently normalized replacement.
                supplied = json.loads(packets[1]['input'][0]['content'][1]['text'])
                def strings(value):
                    if isinstance(value, str): yield value
                    elif isinstance(value, dict):
                        for row in value.values(): yield from strings(row)
                    elif isinstance(value, list):
                        for row in value: yield from strings(row)
                self.assertTrue(any('\r\n' in row for row in strings(supplied)))
        for packet in packets:
            self.assertEqual(packet['model'], 'gpt-5.5')
            self.assertFalse(packet['store'])
            file, packet_text = packet['input'][0]['content']
            self.assertEqual(file['type'], 'input_file')
            self.assertEqual(base64.b64decode(file['file_data'].split(',', 1)[1]), content)
            supplied = json.loads(packet_text['text'])
            self.assertEqual(supplied['pedagogy'], pedagogical_policy(skill, level))
            self.assertEqual(supplied.get('cefr', supplied.get('level')), level)
            if skill == 'writing':
                self.assertEqual(supplied['level_rule'], supplied['pedagogy']['cognitive_demand'])
                self.assertNotEqual(supplied['level_rule'], RULES[level][0])
            elif 'level_rule' in supplied:
                self.assertEqual(supplied['level_rule'], SPEAKING_RULES[level] if skill == 'speaking' else RULES[level][0])
            role = packet['text']['format']['name']
            is_verifier = 'support' in role or 'verifier' in role
            self.assertIn(pedagogical_instructions(skill, verifier=is_verifier), packet['instructions'])
            if 'support' in role or 'verifier' in role:
                self.assertIn('level_rule', supplied)
        if expected == 200:
            self.assertFalse(trace.get('durable_action_found'))
            self.assertTrue(trace['persistence_reached'])
        if skill == 'listening' and mode in ('unsupported', 'cefr_rejected'):
            for attempt in trace['listening_native']['attempts']:
                self.assertEqual(attempt['local_validation_rejection_code'], 'VERIFIER_REJECTED')
                self.assertIn('cefr_suitable' if mode == 'cefr_rejected' else 'pdf_support', attempt['verifier_failed_check_category'])
        RESULTS.append({'level': level, 'skill': skill, 'fixture': topic, 'case': mode,
                        'http_status': response.status_code, 'provider_calls': len(packets), 'persisted': bool(persisted), 'status': 'OFFLINE PASS'})

    def test_all_24_combinations_on_two_sources_positive_and_negative(self):
        for level in LEVELS:
            for skill in SKILLS:
                for topic in SOURCES:
                    for mode in MODES:
                        if mode == 'wrong_key' and skill not in ('reading', 'listening'): continue
                        with self.subTest(level=level, skill=skill, topic=topic, case=mode):
                            self.run_combination(level, skill, topic, mode)

    def test_expected_progression_and_all_level_policies_are_explicit(self):
        self.assertEqual(tuple(RULES), LEVELS)
        self.assertEqual(tuple(SPEAKING_RULES), LEVELS)
        self.assertEqual(tuple(POLICY['recommended']), LEVELS)
        self.assertEqual(len(set(v[0] for v in RULES.values())), 6)
        self.assertEqual(len(set(SPEAKING_RULES.values())), 6)
        self.assertEqual(len(set(CHALLENGE.values())), 6)
        ranges = [POLICY['recommended'][level] for level in LEVELS]
        self.assertTrue(all(a[0] < b[0] and a[1] < b[1] for a, b in zip(ranges, ranges[1:])))
        self.assertNotIn('inference', RULES['A1'][1])
        self.assertIn('implication', RULES['C2'][1])
        self.assertNotIn('detail', RULES['C2'][1])

    def test_listening_observer_failure_does_not_change_acceptance_or_calls(self):
        from app.core import listening_generation_diagnostics as observe
        with patch.object(observe, '_observe', side_effect=RuntimeError('PRIVATE_OBSERVER_ERROR')):
            with ListeningHarness('C2') as h:
                self.assertEqual(h.generate().status_code, 200)
                self.assertEqual(len(h.calls), 2)
            with ListeningHarness('C2') as h:
                h.decision.update(verdict='UNSUPPORTED', pdf_support=False)
                self.assertEqual(h.generate().status_code, 422)
                self.assertEqual(len(h.calls), 4)
                self.assertIsNone(h.row)
        self.assertEqual(observe.reason(ValueError('PRIVATE_PROVIDER_OUTPUT')), 'UNKNOWN_VALIDATION')

    def test_listening_diagnostics_separate_json_schema_and_local_rejection(self):
        from app.core import listening_generation_diagnostics as observe
        original = ListeningHarness.respond
        for mode, expected in (('json', 'JSON_INVALID'), ('verifier_schema', 'VERIFIER_SCHEMA_INVALID'),
                               ('hidden', 'EVIDENCE_NOT_IN_SCRIPT')):
            with self.subTest(mode=mode), ListeningHarness('C2') as h:
                if mode == 'verifier_schema': h.decision.pop('verdict')
                if mode == 'hidden': h.data['questions'][0]['evidence'] = 'PRIVATE_HIDDEN_EVIDENCE'
                def respond(request):
                    if mode != 'json': return original(h, request)
                    h.calls.append(json.loads(request.content))
                    return httpx.Response(200, json={'status': 'completed', 'output': [
                        {'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': 'PRIVATE_BAD_JSON'}]}]})
                traces = []
                with patch.object(h, 'respond', side_effect=respond), patch.object(diagnostics, '_emit', side_effect=lambda d: traces.append(copy.deepcopy(d))):
                    self.assertEqual(h.generate().status_code, 422)
                record = traces[-1]['listening_native']
                self.assertTrue(all(a['local_validation_rejection_code'] == expected for a in record['attempts']))
                self.assertEqual(len(h.calls), 4 if mode == 'verifier_schema' else 2)
                self.assertFalse(record['persistence_reached'])
                self.assertNotIn('PRIVATE_', json.dumps(record))
                self.assertIsNone(h.row)

    def test_listening_observation_is_bounded_allowlisted_and_skill_scoped(self):
        from app.core import listening_generation_diagnostics as observe
        trace = diagnostics.Trace(); trace.data['skill'] = 'listening'
        token = diagnostics._current.set(trace)
        try:
            for attempt in (1, 2, 3):
                diagnostics.begin_attempt(attempt); observe.observe('attempt')
                for _ in range(8): observe.observe('call', role='generation')
                observe.observe('rejection', code='PRIVATE_REASON')
                observe.observe('verdict', status='UNSUPPORTED', failed_checks=['pdf_support', 'PRIVATE_FLAG'])
            record = trace.data['listening_native']
            self.assertEqual(len(record['attempts']), 2)
            self.assertEqual(record['total_provider_calls'], 4)
            self.assertNotIn('PRIVATE_', json.dumps(record))
            trace.data = {'skill': 'writing'}; observe.observe('attempt')
            self.assertNotIn('listening_native', trace.data)
        finally: diagnostics._current.reset(token)


if __name__ == '__main__': unittest.main()
