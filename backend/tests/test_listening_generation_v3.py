"""Exercise the active two-call pipeline inside isolated provider/storage fixtures."""
import base64
from copy import deepcopy
import json
import unittest
from unittest.mock import patch
import uuid

import httpx
from fastapi import HTTPException

from app.core.auth import AuthenticatedUser
from app.core.config import settings
from app.routes import ai
from app.services import listening_generation_v3 as v3, listening_native as native
from app.services.listening_audio import SegmentCache, generate_listening_audio, parse_turns
from app.services.listening_narration import narration_chunks
from fixtures.cefr_native_materials import CHALLENGE, SOURCES, TEXTS, questions
from test_listening_native_pdf import ACTION, MATERIAL, OTHER, OWNER, SESSION, Harness, candidate
from test_writing_native_pdf import synthetic_pdf


DENSE = ('Vegetation stabilizes exposed riverbanks. Fibrous roots bind loose sediments. '
         'Seasonal flooding reshapes channels through erosion. Restoration requires site-specific monitoring.')


def completed(value):
    return httpx.Response(200, json={'status': 'completed', 'output': [{'type': 'message', 'role': 'assistant',
        'content': [{'type': 'output_text', 'text': json.dumps(value)}]}]})


class V3Harness(Harness):
    historical_authoring = False

    def __init__(self, level='B1', topic='routine'):
        super().__init__(level)
        self.action_id = ACTION
        self.data = {'objective': CHALLENGE[level][0], 'script': TEXTS[topic][level],
                     'questions': questions(topic, level, native.LEVELS[level][1])}
        self.pdf = synthetic_pdf(SOURCES[topic])
        self.generation_fault = None
        self.verifier_fault = None
        self.mutate_draft = lambda value: None
        self.mutate_verdict = lambda value: None
        self.rpc_names = []

    def __enter__(self):
        super().__enter__()
        self.stack.enter_context(patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', True))
        self.stack.enter_context(patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', True))
        self.stack.enter_context(patch('app.services.generation_singleflight.generation_rpc', side_effect=self.rpc))
        return self

    def rpc(self, name, params):
        self.rpc_names.append(name)
        if name == 'claim_practice_generation':
            if self.action:
                return {'version': 1, 'status': 'COMPLETED', 'response': deepcopy(self.action['safe_response'])}
            return {'version': 1, 'status': 'ACQUIRED', 'fence': 1, 'lease_seconds': 120}
        if name == 'touch_practice_generation':
            return {'version': 1, 'status': 'STARTED' if params['p_reserve_provider'] else 'RENEWED'}
        if name == 'finish_practice_generation':
            return {'version': 1, 'status': 'FINISHED'}
        return super().rpc('persist_generated_practice' if name == 'persist_claimed_practice' else name, params)

    def download(self, bucket, path):
        super().download(bucket, path)
        return self.pdf

    def respond(self, request):
        if request.url.path.endswith('/audio/speech'):
            return super().respond(request)
        packet = json.loads(request.content)
        self.calls.append(packet)
        role = packet['text']['format']['name']
        if role == 'ulex_listening_pdf_generation_v3':
            value = {**deepcopy(self.data), 'questions': [
                {key: q[key] for key in native.QUESTION_CORE} for q in deepcopy(self.data['questions'])]}
            self.mutate_draft(value)
            fault = self.generation_fault
        else:
            assert role == 'ulex_listening_pdf_verifier_v3'
            sent = json.loads(packet['input'][0]['content'][-1]['text'])
            value = {'verdict': 'SUPPORTED', **{key: True for key in v3.CHECKS}, 'questions': []}
            for expected, question in zip(self.data['questions'], sent['questions']):
                assert 'correct_index' not in question and 'explanation' not in question and 'evidence' not in question
                key = question['options'].index(expected['options'][expected['correct_index']])
                quote = expected['evidence']
                segment = next((i for i, item in enumerate(sent['audible_segments']) if quote in item['text']), 0)
                value['questions'].append({'id': question['id'], 'supported': True, 'audible_answer': True,
                    'correct_index': key, 'evidence_segment': segment, 'evidence': quote,
                    'explanation': expected['explanation'], 'option_explanations': [
                        expected['option_explanations'][expected['options'].index(option)] for option in question['options']]})
            self.mutate_verdict(value)
            fault = self.verifier_fault
        if fault == 'timeout':
            raise httpx.ReadTimeout('Synthetic provider timeout', request=request)
        if fault == 'incomplete':
            return httpx.Response(200, json={'status': 'incomplete', 'incomplete_details': {'reason': 'max_output_tokens'}})
        if fault == 'refusal':
            return httpx.Response(200, json={'status': 'completed', 'output': [{'type': 'message', 'role': 'assistant',
                'content': [{'type': 'refusal', 'refusal': 'Synthetic refusal'}]}]})
        if fault == 'invalid_json':
            return httpx.Response(200, json={'status': 'completed', 'output': [{'type': 'message', 'role': 'assistant',
                'content': [{'type': 'output_text', 'text': '{not-json'}]}]})
        assert fault is None
        return completed(value)

    def generate_fixture(self, owner=OWNER, requested_level='C2'):
        # Keep the deployed endpoint locked. Exercise the actual post-gate
        # orchestration with synthetic identity and the normal access checker.
        async def invoke():
            user = AuthenticatedUser(owner, 'fixture@offline.invalid')
            body = ai.ExerciseRequest(material_id=MATERIAL, action_id=self.action_id,
                                      skill='listening', level=requested_level)
            material = ai.supabase_get_one('materials', {'id': MATERIAL}, '*')
            ai.require_material_access(user=user, material_row=material)
            profile = ai.supabase_get_one('profiles', {'id': owner}, '*')
            return await ai._generate_with_coordination(body, user, profile, material, profile['cefr_level'])

        try:
            result = self.browser.portal.call(invoke)
        except HTTPException as exc:
            return httpx.Response(exc.status_code, json={'detail': exc.detail})
        return httpx.Response(200, json=result.model_dump())


class ListeningGenerationV3Tests(unittest.TestCase):
    def test_real_http_gate_blocks_before_claim_storage_and_provider(self):
        for old_pilot in (False, True):
            with self.subTest(old_pilot=old_pilot), V3Harness() as h, \
                    patch.object(settings, 'LISTENING_HYBRID_PILOT', old_pilot):
                self.assertEqual(h.generate().status_code, 503)
                self.assertEqual((h.rpc_names, h.calls, h.downloads, h.writes), ([], [], 0, 0))

    def test_no_provider_or_persistence_without_a_successful_reservation(self):
        for singleflight in (False, True):
            with self.subTest(singleflight=singleflight), V3Harness() as h, \
                    patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', singleflight):
                def rpc(name, params):
                    if name == 'touch_practice_generation':
                        self.assertTrue(params['p_reserve_provider'])
                        h.rpc_names.append(name)
                        return {'version': 1, 'status': 'LOST'}
                    return h.rpc(name, params)

                with patch('app.services.generation_singleflight.generation_rpc', side_effect=rpc), \
                        patch('app.services.openai_service._get_client') as provider:
                    result = h.generate_fixture()
                    self.assertEqual(result.status_code, 503, result.text)
                    self.assertEqual(result.json()['detail']['code'], 'generation_coordination_unavailable')
                    provider.assert_not_called()
                    self.assertIsNone(h.row)
                    self.assertEqual(h.writes, 0)
                    self.assertNotIn('persist_claimed_practice', h.rpc_names)
                    self.assertNotIn('persist_generated_practice', h.rpc_names)

    def test_two_materials_all_levels_and_stored_result(self):
        for score, level in enumerate(native.LEVELS):
            for topic in SOURCES:
                with self.subTest(level=level, topic=topic), V3Harness(level, topic) as h:
                    public = h.generate_fixture()
                    self.assertEqual(public.status_code, 200, public.text)
                    self.assertEqual(public.json()['level'], level)
                    self.assertIsNone(public.json()['script'])
                    self.assertNotIn('correct_index', public.text)
                    self.assertEqual(len(h.calls), 2)
                    self.assertEqual(h.options[0]['max_retries'], 0)
                    self.assertEqual(sum(call['max_output_tokens'] for call in h.calls), 10000)
                    for call in h.calls:
                        packet = json.loads(call['input'][0]['content'][-1]['text'])
                        self.assertEqual(packet['level'], level)
                        self.assertEqual(call['model'], 'gpt-5.5')
                        self.assertFalse(call['store'])
                        self.assertEqual(base64.b64decode(call['input'][0]['content'][0]['file_data'].split(',', 1)[1]), h.pdf)
                    stored = native.decode(h.rows[0]['reading_passage'])
                    self.assertEqual(stored['version'], 2)
                    self.assertEqual({q['correct_index'] for q in stored['questions']}, {0, 1, 2, 3})
                    self.assertEqual(h.generate_fixture().json(), public.json())
                    self.assertEqual(h.prepare(OTHER).status_code, 403)
                    self.assertEqual(h.prepare().status_code, 200)
                    self.assertIs(h.audio.await_args.kwargs['legacy_language'], False)
                    selection = {str(i): (q['correct_index'] + (i >= score)) % 4 for i, q in enumerate(stored['questions'])}
                    h.lost_ack = True
                    grade = h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': selection})
                    self.assertEqual(grade.status_code, 200, grade.text)
                    self.assertEqual(grade.json()['score'], score * 20)
                    self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), grade.json())
                    self.assertEqual(h.browser.get('/api/ai/review/' + SESSION,
                                                       headers={'x-synthetic-owner': OTHER}).status_code, 403)
                    self.assertEqual((h.writes, h.downloads, len(h.calls)), (2, 1, 2))

    def test_dense_dialogue_and_narration_reach_review_without_legacy_heuristic(self):
        for dialogue in (False, True):
            with self.subTest(dialogue=dialogue), V3Harness('C2') as h:
                units = DENSE.split('. ')
                h.data['script'] = ('\n'.join(f'Speaker {i % 2 + 1}: {unit.rstrip(".")}.' for i, unit in enumerate(units))
                                    if dialogue else DENSE)
                items = (
                    ('Which mechanism accounts for stabilization?', 'Fibrous roots bind loose sediments.', 1),
                    ('What is the account chiefly about?', 'How riverbanks change and can be stabilized.', 0),
                    ('What does erosion do in this context?', 'It helps reshape the channels during floods.', 2),
                    ('Why does the account mention monitoring?', 'To identify a requirement for restoration.', 3),
                    ('What limit does the account place on restoration?', 'Monitoring has to account for individual sites.', 3),
                )
                for q, (question, correct, evidence) in zip(h.data['questions'], items):
                    q.update(question=question, correct_index=0,
                             options=[correct, 'Flooding eliminates the need for monitoring.',
                                      'Roots loosen the sediment.', 'Every site requires the same response.'],
                             evidence=units[evidence].rstrip('.') + '.', explanation=correct,
                             option_explanations=[correct, 'Monitoring is required.', 'Roots bind sediment.',
                                                  'The requirement is site-specific.'])
                with self.assertRaises(ValueError):
                    native.spoken_segments(h.data['script'], legacy=True)
                h.pdf = synthetic_pdf(DENSE)
                result = h.generate_fixture()
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(native.decode(h.rows[0]['reading_passage'])['script'], h.data['script'])
                h.audio.side_effect = generate_listening_audio
                with patch('app.services.listening_audio.SEGMENT_CACHE', new=SegmentCache()):
                    self.assertEqual(h.prepare().status_code, 200)
                planned = ([turn.text for turn in parse_turns(h.data['script'])] if dialogue else
                           [chunk.text for chunk in narration_chunks(DENSE, legacy_language=False)])
                self.assertEqual([call['input'] for call in h.tts_calls], planned)
                self.assertEqual(len(h.calls), 2)

    def test_historical_hybrid_flag_cannot_select_a_third_provider_call(self):
        with V3Harness() as h, patch.object(settings, 'LISTENING_HYBRID_PILOT', True), \
                patch('app.services.listening_hybrid.generate', side_effect=AssertionError('Historical path')):
            result = h.generate_fixture()
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(len(h.calls), 2)

    def test_saved_native_v1_and_plain_legacy_work_with_generation_gate_true(self):
        for legacy_plain in (False, True):
            with self.subTest(legacy_plain=legacy_plain), V3Harness() as h:
                draft = candidate(h.level)
                snapshot = native.encode({'version': 1, 'owner': OWNER, 'material': MATERIAL, 'action': ACTION,
                    'level': h.level, 'source': {'kind': 'NATIVE_PDF', 'sha256': native.digest(h.pdf),
                    'byte_count': len(h.pdf)}, **draft})
                self.assertTrue(snapshot.startswith(native.PREFIX))
                self.assertEqual(native.decode(snapshot)['version'], 1)
                self.assertIsNone(native.decode(draft['script']))
                with self.assertRaises(ValueError):
                    native.decode(native.V2_PREFIX + snapshot.removeprefix(native.PREFIX))
                Harness.rpc(h, 'persist_generated_practice', {'p_action': ACTION, 'p_owner': OWNER,
                    'p_material': MATERIAL, 'p_skill': 'listening', 'p_level': h.level,
                    'p_instruction': 'Listen and answer.', 'p_questions': draft['questions'],
                    'p_passage': draft['script'] if legacy_plain else snapshot})
                self.assertEqual(h.generate().status_code, 503)
                self.assertEqual(h.prepare().status_code, 200)
                self.assertNotIn('legacy_language', h.audio.await_args.kwargs)
                result = h.evaluate()
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.json()['score'], 100)
                self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), result.json())
                self.assertEqual((h.calls, h.downloads), ([], 0))

    def test_faults_never_retry_or_reach_persistence(self):
        def different_key(result):
            row = result['questions'][0]
            row['correct_index'] = (row['correct_index'] + 1) % 4

        mutations = (
            ('draft malformed', 'mutate_draft', lambda x: x['questions'][0].update(correct_index=True), 422, 1),
            ('draft script fragment', 'mutate_draft', lambda x: x.update(script=x['script'] + ' An incomplete phrase'), 422, 1),
            ('draft transport', 'generation_fault', 'timeout', 502, 1),
            ('draft JSON', 'generation_fault', 'invalid_json', 422, 1),
            ('verifier envelope', 'verifier_fault', 'incomplete', 502, 2),
            ('verifier refusal', 'verifier_fault', 'refusal', 422, 2),
            ('wrong independently chosen key', 'mutate_verdict', different_key, 422, 2),
            ('invalid verdict schema', 'mutate_verdict', lambda x: x.pop('spoken_english'), 422, 2),
            ('bad language', 'mutate_verdict', lambda x: x.update(spoken_english=False), 422, 2),
            ('incoherent text', 'mutate_verdict', lambda x: x.update(coherent_script=False), 422, 2),
            ('wrong CEFR', 'mutate_verdict', lambda x: x.update(cefr_suitable=False), 422, 2),
            ('unsupported PDF', 'mutate_verdict', lambda x: x.update(pdf_support=False), 422, 2),
            ('ambiguous answer', 'mutate_verdict', lambda x: x.update(no_ambiguity=False), 422, 2),
            ('uncertain verdict', 'mutate_verdict', lambda x: x.update(verdict='UNCERTAIN'), 422, 2),
            ('hidden evidence', 'mutate_verdict', lambda x: x['questions'][0].update(evidence='Hidden PDF fact.'), 422, 2),
            ('invalid segment', 'mutate_verdict', lambda x: x['questions'][0].update(evidence_segment=True), 422, 2),
        )
        for label, attr, value, status, calls in mutations:
            with self.subTest(label=label), V3Harness() as h:
                setattr(h, attr, value)
                result = h.generate_fixture()
                self.assertEqual(result.status_code, status, result.text)
                self.assertEqual(len(h.calls), calls)
                self.assertNotIn('persist_claimed_practice', h.rpc_names)
                self.assertIsNone(h.row)
                self.assertEqual(h.writes, 0)
