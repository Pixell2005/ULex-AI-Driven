from collections import OrderedDict
from generation_test_support import semantic_transport
"""Historical audit reproducers updated to assert Phase B remediation.
Product expectations are separately marked PASS/FAIL in sanitized evidence.
No network, paid AI or live writes. Seed 160603.
"""
import asyncio
import copy
import json
import random
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
import httpx
from openai import APITimeoutError, APIConnectionError, RateLimitError, InternalServerError
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services.openai_service import generate_exercise, generation_messages, evaluate_writing, transcribe_audio, generate_tts
from app.services.exercise_design import parse_exercise, load_recent_context
from app.services.learning_review import objective_review, parse_corrective_feedback
from test_phase16_security import IDENTITY, ACTIVE, USER, OTHER, SESSION, MATERIAL
from test_phase16f1_generation import SOURCE, output, completion
from test_phase16f2_review import ANSWER, feedback, ROWS

OBSERVATIONS = []


def observe(case, verdict, observed, category='INTERNAL', severity=None):
    OBSERVATIONS.append(dict(case=case, verdict=verdict, category=category, severity=severity, observed=observed))


def tearDownModule():
    path = Path(__file__).resolve().parents[2] / 'docs/phase16f2b-audit-evidence.json'
    path.write_text(json.dumps({'seed': 160603, 'method': 'offline fault injection through actual service/route code; mocks only at external boundaries', 'observations': OBSERVATIONS}, indent=2) + '\n')


def fake_client(create=None, speech=None, transcription=None):
    return NS(chat=NS(completions=NS(create=create)), audio=NS(speech=NS(create=speech), transcriptions=NS(create=transcription)))


class GenerationAudit(unittest.TestCase):
    def run_candidates(self, candidates, skill='reading', recent=None, source=SOURCE):
        create = AsyncMock(side_effect=[completion(c) if not isinstance(c, BaseException) else c for c in candidates])
        create=semantic_transport(create)
        if skill == 'listening':
            from generation_test_support import listening_transport
            create = listening_transport(create)
        with patch('app.services.openai_service._get_client', return_value=fake_client(create)),patch('app.services.speaking_generation.verify',new_callable=AsyncMock,return_value=True):
            try:
                result = asyncio.run(generate_exercise(source, 'B1', skill, recent, [60]))
                return result, None, create.await_count
            except Exception as exc:
                return None, exc, create.await_count

    def test_accumulated_history_all_four_skills(self):
        for skill in ('reading', 'listening', 'writing', 'speaking'):
            candidate = output(skill) if skill in ('reading', 'listening') else {'instruction': 'Respond to the task.', 'question': 'Describe why Maya enjoys a visit to the garden.', 'source_quote': SOURCE}
            if skill=='speaking':candidate['expected_response_context']='Maya visits the garden and enjoys its quiet mornings.';candidate.pop('source_quote');candidate['evidence_id']='E1';candidate.update(task_mode='CONTEXT_EXPLANATION',context_requirement='CONTEXT_GROUNDED',context_evidence_ids=['E1'])
            texts = [q['question'] for q in candidate['questions']] if 'questions' in candidate else [candidate['question']]
            for practices in (0, 1, 5, 10, 20, 50):
                recent = (texts * practices)[:40]
                result, error, calls = self.run_candidates([candidate] * 3, skill, recent)
                if practices == 0:
                    self.assertIsNotNone(result); self.assertEqual(calls, 2 if skill in ('reading','listening') else 1)
                    observe(f'history/{skill}/{practices}', 'PASS', {'prior_practices': practices, 'history_questions': len(recent), 'calls': calls})
                else:
                    self.assertIsNotNone(result); self.assertIsNone(error); self.assertEqual(calls, 2 if skill=='speaking' else 3)
                    observe(f'history/{skill}/{practices}', 'PASS', {'prior_practices': practices, 'history_questions': len(recent), 'calls': calls, 'fallback': 'finite-source reuse'}, severity='P1')

    def test_malformed_candidates_bounded_retry_and_valid_recovery(self):
        variants = {}
        for name in ('missing_questions', 'one_question', 'four_questions', 'three_options', 'five_options', 'duplicate_options', 'duplicate_questions', 'bool_key', 'negative_key', 'out_of_range_key', 'unsupported_evidence', 'punctuation_evidence', 'wrong_blueprint', 'malformed_type', 'mixed_good_bad'):
            bad = output()
            if name == 'missing_questions': bad.pop('questions')
            elif name == 'one_question': bad['questions'] = bad['questions'][:1]
            elif name == 'four_questions': bad['questions'].pop()
            elif name == 'three_options': bad['questions'][0]['options'].pop()
            elif name == 'five_options': bad['questions'][0]['options'].append('Fifth')
            elif name == 'duplicate_options': bad['questions'][0]['options'][1] = bad['questions'][0]['options'][0]
            elif name == 'duplicate_questions': bad['questions'][1]['question'] = bad['questions'][0]['question']
            elif name == 'bool_key': bad['questions'][0]['correct_index'] = True
            elif name == 'negative_key': bad['questions'][0]['correct_index'] = -1
            elif name == 'out_of_range_key': bad['questions'][0]['correct_index'] = 4
            elif name == 'unsupported_evidence': bad['questions'][0]['evidence']['source_quote'] = 'Not present in source'
            elif name == 'punctuation_evidence': bad['questions'][0]['evidence']['source_quote'] = '!!!'
            elif name == 'wrong_blueprint': bad['questions'][0]['question_type'] = 'implication'
            elif name == 'malformed_type': bad['questions'][0]['question_type'] = []
            elif name == 'mixed_good_bad': bad['questions'][4]['correct_index'] = 99
            variants[name] = bad
        for name, bad in variants.items():
            result, error, calls = self.run_candidates([bad, output()])
            self.assertIsNotNone(result, name); self.assertEqual(calls, 3)
            _, error, calls = self.run_candidates([bad] * 3)
            self.assertIsInstance(error, ValueError); self.assertEqual(calls, 2)
            observe('malformed/' + name, 'PASS', {'valid_second_candidate_accepted': True, 'invalid_only_calls': 2, 'invalid_only_rejected': True})
        observe('mixed_questions/selection', 'PASS', 'Valid candidates retained for bounded top-up.')

    def test_invalid_json_empty_truncated_and_malformed_envelope(self):
        for name, raw in [('invalid_json', '{no'), ('empty', ''), ('truncated', '{"questions":[')]:
            create = AsyncMock(side_effect=[NS(choices=[NS(message=NS(content=raw))]), completion(output())])
            create=semantic_transport(create)
            with patch('app.services.openai_service._get_client', return_value=fake_client(create)):
                self.assertEqual(len(asyncio.run(generate_exercise(SOURCE, 'B1', 'reading')).questions), 5)
            observe('envelope/' + name, 'PASS', {'calls': create.await_count})
        create = AsyncMock(return_value=NS(choices=[]))
        create=semantic_transport(create)
        with patch('app.services.openai_service._get_client', return_value=fake_client(create)):
            with self.assertRaises(ValueError): asyncio.run(generate_exercise(SOURCE, 'B1', 'reading'))
        observe('envelope/missing_choices', 'PASS', 'Malformed provider envelope is bounded and controlled.')

    def test_source_window_and_bounded_history(self):
        from app.services.source_windows import source_windows, select_source
        import uuid
        source = (SOURCE + '\n\n') * 200 + 'LATER_SOURCE_SENTINEL'
        windows = source_windows(source)
        chosen = [select_source(source, USER, MATERIAL, 'reading', str(uuid.UUID(int=i))) for i in range(len(windows))]
        self.assertEqual(set(chosen), set(windows))
        self.assertTrue(any('LATER_SOURCE_SENTINEL' in x for x in chosen))
        self.assertTrue(all(len(x) <= 12000 for x in chosen))
        observe('source/long_window', 'PASS', 'Actions cover all bounded regions including the final sentinel.')
        with patch('app.services.exercise_design.supabase_select', side_effect=[[{'id': SESSION}], [{'question_text': 'Own question'}], [{'score': 0}]]) as read:
            questions, scores = load_recent_context(USER, MATERIAL, 'reading')
        self.assertEqual(scores, [0]); self.assertEqual(questions, ['Own question'])
        for call in (read.call_args_list[0], read.call_args_list[2]): self.assertEqual(call.args[1]['student_id'], f'eq.{USER}')
        self.assertEqual(read.call_args_list[1].args[1]['session_id'], f'in.({SESSION})')
        observe('history/cross_student_scope', 'PASS', 'Student/material/skill filters precede session-ID-scoped question lookup.', 'SECURITY')

    def test_bad_semantic_key_with_membership_quotes_rejected(self):
        candidate = output(); candidate['questions'][0]['correct_index'] = 1  # Red, but source explicitly says blue.
        with self.assertRaises(ValueError): parse_exercise(candidate, 'reading', 'B1', SOURCE, 'standard')
        observe('grounding/semantically_wrong_key', 'PASS', 'Wrong Red key rejected against Blue evidence.', severity='P2')

    def test_random_histories_seeded(self):
        rng = random.Random(160603)
        for _ in range(30):
            n = rng.randrange(0, 80); candidate = output(); old = [q['question'] for q in candidate['questions']] if n else []
            result, error, calls = self.run_candidates([candidate] * 3, recent=(old * n)[:40])
            self.assertLessEqual(calls, 3)
            self.assertIsNotNone(result)
        observe('random/history_seed_160603', 'PASS', '30 trials recover hard-valid finite-source fallback within three calls.')


class ProviderAudit(unittest.TestCase):
    def test_generation_provider_errors_are_bounded(self):
        request = httpx.Request('POST', 'https://provider.invalid')
        errors = [('timeout', APITimeoutError(request=request)), ('connection', APIConnectionError(request=request))]
        errors += [(str(status), (RateLimitError if status == 429 else InternalServerError)('AUDIT_PROVIDER_DIAGNOSTIC', response=httpx.Response(status, request=request), body={})) for status in (429, 500, 502, 503)]
        for name, error in errors:
            _, raised, calls = GenerationAudit().run_candidates([error])
            self.assertIsInstance(raised, RuntimeError); self.assertEqual(calls, 1)
            self.assertNotIn('AUDIT_PROVIDER_DIAGNOSTIC', str(raised))
            observe('provider/generation/' + name, 'PASS', {'calls': calls, 'wrapped_error': type(raised).__name__, 'provider_body_hidden': True}, 'EXTERNAL')

    def test_tts_empty_wrong_type_and_provider_failures(self):
        speech = AsyncMock(return_value=NS(read=lambda: b''))
        with patch('app.services.openai_service._get_client', return_value=fake_client(speech=speech)):
            with self.assertRaises(RuntimeError): asyncio.run(generate_tts('Hello', 'B1'))
        observe('provider/tts/empty', 'PASS', 'Empty bytes rejected; no phantom success.', 'EXTERNAL')
        speech = AsyncMock(return_value=NS(read=lambda: b'{"provider_error":"synthetic"}', headers={'content-type': 'application/json'}))
        with patch('app.services.openai_service._get_client', return_value=fake_client(speech=speech)):
            with self.assertRaises(RuntimeError): asyncio.run(generate_tts('Hello', 'B1'))
        observe('provider/tts/wrong_media', 'PASS', 'JSON media rejected before audio response.', severity='P2')
        request = httpx.Request('POST', 'https://provider.invalid')
        for kind, error in [('timeout', APITimeoutError(request=request)), ('429', RateLimitError('AUDIT_PROVIDER_DIAGNOSTIC', response=httpx.Response(429, request=request), body={})), ('500', InternalServerError('AUDIT_PROVIDER_DIAGNOSTIC', response=httpx.Response(500, request=request), body={}))]:
            speech = AsyncMock(side_effect=error)
            with patch('app.services.openai_service._get_client', return_value=fake_client(speech=speech)):
                with self.assertRaises(RuntimeError) as raised: asyncio.run(generate_tts('Hello', 'B1'))
            observe('provider/tts/' + kind, 'FAIL' if 'AUDIT_PROVIDER_DIAGNOSTIC' in str(raised.exception) else 'PASS', 'Failure rejected; Provider diagnostics hidden by controlled media error.' if kind == '500' else 'Failure rejected.', 'EXTERNAL', 'P2' if kind == '500' else None)

    def test_whisper_empty_and_malformed(self):
        from speaking_media_test_support import wav
        for name, raw in [('empty', ''), ('whitespace', '   '), ('missing_text', NS()), ('null', NS(text=None)), ('non_string_text', NS(text=42)), ('object', NS(text={}))]:
            transcription = AsyncMock(return_value=raw)
            with patch('app.services.openai_service._get_client', return_value=fake_client(transcription=transcription)):
                with self.assertRaises((ValueError, RuntimeError)):
                    asyncio.run(transcribe_audio(wav(), 'fixture.wav', 'audio/wav'))
            observe('provider/whisper/' + name, 'PASS', 'Empty/malformed transcript rejected with controlled error.')
        request = httpx.Request('POST', 'https://provider.invalid')
        for kind, error in [('timeout', APITimeoutError(request=request)), ('429', RateLimitError('synthetic', response=httpx.Response(429, request=request), body={}))]:
            transcription = AsyncMock(side_effect=error)
            with patch('app.services.openai_service._get_client', return_value=fake_client(transcription=transcription)):
                with self.assertRaises(RuntimeError): asyncio.run(transcribe_audio(wav(), 'fixture.wav', 'audio/wav'))
            observe('provider/whisper/' + kind, 'PASS', 'Failure rejected; one wrapper call.', 'EXTERNAL')

    def test_productive_bad_scores_quotes_criteria_and_audio_claims(self):
        for name in ('missing_score', 'negative', 'over100', 'criteria_missing', 'fake_quote', 'bad_correction', 'pronunciation', 'accent', 'intonation', 'speech_rate', 'bad_review'):
            data = feedback()
            if name == 'missing_score': data.pop('score')
            elif name == 'negative': data['score'] = -1
            elif name == 'over100': data['score'] = 101
            elif name == 'criteria_missing': data.pop('criteria_reviews')
            elif name == 'fake_quote': data['criteria_reviews'][1]['evidence_from_student_answer'] = 'Not said by Student'
            elif name == 'bad_correction': data['criteria_reviews'][0]['correction'] = 'Invented issue for handled-well criterion'
            elif name == 'bad_review': data['criteria_reviews'] = 'wrong type'
            else: data['feedback'] = {'pronunciation': 'Poor pronunciation', 'accent': 'Your accent is wrong', 'intonation': 'Improve intonation', 'speech_rate': 'You spoke too quickly'}[name]
            with self.assertRaises(ValueError): parse_corrective_feedback(data, ANSWER, name in ('pronunciation', 'accent', 'intonation', 'speech_rate'))
            observe('productive/' + name, 'PASS', 'Malformed/unsupported structured feedback rejected before persistence.')
        bad = feedback(); bad['criteria_reviews'][1]['correction'] = 'I fly to Mars.'
        with self.assertRaises(ValueError): parse_corrective_feedback(bad, ANSWER, False)
        observe('productive/meaning_not_validated', 'PASS', 'Unrelated Mars correction rejected.', severity='P2')
        create = AsyncMock(return_value=completion({}))
        create=semantic_transport(create)
        with patch('app.services.openai_service._get_client', return_value=fake_client(create)):
            with self.assertRaises(ValueError): asyncio.run(evaluate_writing('Prompt', ANSWER, 'B1'))
        self.assertEqual(create.await_count, 2)
        observe('productive/retry_bound', 'PASS', 'Exactly two calls maximum on invalid output.')


class RouteAudit(unittest.TestCase):
    def test_exact_history_is_http_422_in_all_skills(self):
        pending=patch('app.services.speaking_lifecycle.active_rows',return_value=[])
        pending.start();self.addCleanup(pending.stop)
        latest=patch('app.services.speaking_lifecycle.newest',return_value=None)
        latest.start();self.addCleanup(latest.stop)
        for skill in ('reading', 'listening', 'writing', 'speaking'):
            candidate = output(skill) if skill in ('reading', 'listening') else {'instruction': 'Respond to the task.', 'question': 'Describe why Maya enjoys a visit to the garden.', 'source_quote': SOURCE}
            if skill=='speaking':candidate['expected_response_context']='Maya visits the garden and enjoys its quiet mornings.';candidate.pop('source_quote');candidate['evidence_id']='E1';candidate.update(task_mode='CONTEXT_EXPLANATION',context_requirement='CONTEXT_GROUNDED',context_evidence_ids=['E1'])
            recent = [q['question'] for q in candidate['questions']] if 'questions' in candidate else [candidate['question']]
            if skill == 'writing':
                from writing_source_id_test_support import create_fixture as create, OFFERED_ID
                candidate={'objective':candidate['question'],'requirements':['Respond to this Writing task.'],'source_id':OFFERED_ID}
                recent=[create(candidate,SOURCE,'B1',{'owner_id':USER,'material_id':MATERIAL,'action_id':SESSION})['question']]
            create = AsyncMock(return_value=completion(candidate))
            if skill == 'writing':
                from writing_source_id_test_support import offered_candidate
                async def writing_reply(**kwargs):return completion(offered_candidate(kwargs,candidate))
                create = AsyncMock(side_effect=writing_reply)
            create=semantic_transport(create)
            if skill == 'listening':
                from generation_test_support import listening_transport
                create = listening_transport(create)
            with patch('app.routes.ai.require_material_access'), patch('app.routes.ai.supabase_get_one', side_effect=[{'id': MATERIAL, 'file_url': 'private.pdf'}, {**ACTIVE, 'cefr_level': 'B1'}]), patch('app.routes.ai.load_recent_passages',return_value=[]),patch('app.services.reading_variety._snapshots',new_callable=OrderedDict),patch('app.routes.ai.load_recent_context', return_value=(recent, [60])), patch('app.routes.ai.extract_from_private_storage', return_value=NS(text=SOURCE)), patch('app.services.openai_service._get_client', return_value=fake_client(create)), patch('app.services.supabase_service.supabase_insert') as insert,patch('app.services.speaking_generation.verify',new_callable=AsyncMock,return_value=True):
                response = self.client.post('/api/ai/exercise', json={'action_id': SESSION, 'material_id': MATERIAL, 'level': 'B1', 'skill': skill})
            self.assertEqual(response.status_code, 200); self.assertEqual(create.await_count, 2 if skill=='speaking' else 3); insert.assert_not_called()
            observe('route/history_fallback/' + skill, 'PASS', {'http': 200, 'generation_calls': create.await_count, 'persistence': 'RPC'})

    def setUp(self):
        app.dependency_overrides[get_current_user] = lambda: IDENTITY
        self.client = TestClient(app, raise_server_exceptions=False)
        from generation_test_support import safe_rpc
        rpc=patch('app.routes.ai.generation_rpc',side_effect=safe_rpc)
        self.rpc=rpc.start(); self.addCleanup(rpc.stop)
        self.profile = patch('app.core.authorization.supabase_get_one', return_value=ACTIVE)
        self.profile.start(); self.addCleanup(self.profile.stop)

    def tearDown(self):
        app.dependency_overrides.clear(); self.client.close()

    def test_completed_session_replay_overwrites_score_after_key_release(self):
        row = {'id': SESSION, 'student_id': USER, 'skill': 'reading', 'score': None, 'question_count': 5}
        def write(**kwargs):
            if any(row.get(k)!=v for k,v in kwargs['filters'].items()):return None
            row.update(kwargs['data']);return copy.deepcopy(row)
        def read(table=None,filters=None,columns=None,**kwargs):
            return copy.deepcopy(row) if table=='practice_sessions' else None
        with patch('app.routes.evaluate.supabase_get_one', side_effect=read), patch('app.routes.evaluate.supabase_select', return_value=ROWS), patch('app.routes.evaluate.supabase_update_one', side_effect=write) as update:
            first = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': {str(i): 1 for i in range(5)}})
            self.assertEqual(first.json()['score'], 0)
            self.assertTrue(first.json()['review']['question_reviews'][0]['correct_answer'])
            same = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': {str(i): 1 for i in range(5)}})
            self.assertEqual(same.status_code,200);self.assertEqual(same.json(),first.json())
            second = self.client.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': {str(i): 0 for i in range(5)}})
        self.assertEqual(second.status_code, 409); self.assertEqual(row['score'], 0)
        self.assertEqual(update.call_count,1)
        self.assertIsNone(update.call_args.kwargs['filters']['score'])
        observe('evaluation/replay_after_key_release', 'PASS', {'first_score': 0, 'replayed_score': 0, 'writes': update.call_count}, 'SECURITY')

    def test_generation_transaction_failure_never_uses_compensation(self):
        from test_critical_reliability import GenerationRouteTests
        case=GenerationRouteTests();case.setUp()
        try:
            from generation_test_support import safe_rpc
            def fail(name,params):
                if name=='persist_generated_practice':raise RuntimeError('question insert failed; transaction rolls back')
                return safe_rpc(name,params)
            case.rpc.side_effect=fail
            with patch('app.services.supabase_service.supabase_insert') as insert, patch('app.services.supabase_service.supabase_delete') as delete:
                response=case.client.post('/api/ai/exercise',json=case.body)
            self.assertEqual(response.status_code,502);insert.assert_not_called();delete.assert_not_called()
            observe('generation/atomic_failure','PASS','Only RPC used; real rollback invariant tested in SQL.')
        finally:case.tearDown();case.doCleanups()

    def test_lost_commit_response_same_action_recovers(self):
        from test_critical_reliability import GenerationRouteTests
        case=GenerationRouteTests();case.setUp()
        try:
            case.test_ambiguous_commit_then_recover_without_another_generation()
            observe('generation/commit_response_loss','PASS','Retry recovers same committed action before PDF or AI.')
        finally:case.tearDown();case.doCleanups()

    def test_provider_envelope_route_500_no_persistence(self):
        with patch('app.routes.ai.require_material_access'), patch('app.routes.ai.supabase_get_one', side_effect=[{'id': MATERIAL, 'file_url': 'private.pdf'}, {**ACTIVE, 'cefr_level': 'B1'}]), patch('app.routes.ai.load_recent_passages',return_value=[]),patch('app.services.reading_variety._snapshots',new_callable=OrderedDict),patch('app.routes.ai.load_recent_context', return_value=([], [])), patch('app.routes.ai.extract_from_private_storage', return_value=NS(text=SOURCE)), patch('app.routes.ai.generate_exercise', new_callable=AsyncMock, side_effect=IndexError('synthetic provider envelope')), patch('app.services.supabase_service.supabase_insert') as insert:
            response = self.client.post('/api/ai/exercise', json={'action_id': SESSION, 'material_id': MATERIAL, 'level': 'B1', 'skill': 'reading'})
        self.assertEqual(response.status_code, 422); insert.assert_not_called()
        observe('generation/envelope_http', 'PASS', 'Controlled typed validation error; no persistence.')

    def test_review_scores_historical_structures_and_seeded_answers(self):
        rng = random.Random(160603)
        for score in (None, 0, 20, 100):
            for answers in (None, {}, [], {'0': 'bad'}, {str(i): rng.randrange(4) for i in range(5)}):
                row = {'id': SESSION, 'student_id': USER, 'skill': 'listening', 'score': score, 'answers': answers}
                with patch('app.routes.evaluate.supabase_get_one', return_value=row), patch('app.routes.evaluate.supabase_select', return_value=ROWS) as query:
                    response = self.client.get(f'/api/ai/review/{SESSION}')
                self.assertEqual(response.status_code, 409 if score is None else 200)
                if score is None: query.assert_not_called()
                self.assertNotIn('correct_index', response.text)
        observe('review/score_null_zero_20_100', 'PASS', '20 score/answers combinations: NULL denied before questions, zero allowed, malformed/history maps safely omit review.', 'SECURITY')
        for version in (None, 1, 2):
            row = {'id': SESSION, 'student_id': USER, 'skill': 'writing', 'score': 0, 'answers': {'_ulex_review_v1': {'version': version, 'criteria_reviews': 'corrupt'}}}
            with patch('app.routes.evaluate.supabase_get_one', return_value=row): response = self.client.get(f'/api/ai/review/{SESSION}')
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(response.json()['review'])
        observe('review/version1_shape', 'PASS', 'Malformed version 1 review omitted while aggregate remains.', severity='P2')

    def test_material_storage_first_partial_delete_retains_metadata(self):
        path = f'{MATERIAL}/{USER}/{SESSION}.pdf'
        row = {'id': MATERIAL, 'class_id': MATERIAL, 'added_by': USER, 'file_url': path, 'deletion_state': 'pending_delete'}
        with patch('app.routes.materials._fetch_and_authorize', return_value=row), patch('app.routes.materials._require_teacher_class'), patch('app.routes.materials.supabase_delete_object') as storage, patch('app.routes.materials.supabase_delete', side_effect=RuntimeError('synthetic DB failure')):
            response = self.client.delete(f'/api/materials/{MATERIAL}')
        self.assertEqual(response.status_code, 502); storage.assert_called_once()
        self.assertIn('cleanup is pending', response.text)
        observe('material/partial_delete', 'PASS', 'DB failure leaves pending cleanup; full reconciliation regression in Phase B tests.', severity='P2')
