"""Exercise the active two-call pipeline inside isolated provider/storage fixtures."""
import base64
from copy import deepcopy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

import httpx
from fastapi import HTTPException

from app.core.auth import AuthenticatedUser
from app.core.config import settings
from app.core import generation_diagnostics as diag
from app.routes import ai
from app.services import listening_generation_v3 as v3, listening_native as native
from app.services.listening_audio import SegmentCache, generate_listening_audio, parse_turns
from app.services.listening_narration import narration_chunks
from fixtures.cefr_native_materials import (
    CHALLENGE, SOURCES, TEXTS, listening_cloze_questions, listening_mixed_questions, questions,
)
from fixtures.listening_b2_calibration import PILOT_SCRIPT, TRIAL, pilot_questions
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
        if topic == 'pilot' and level in ('B1', 'B2'):
            self.data.update(script=PILOT_SCRIPT, questions=pilot_questions(level))
        self.pdf = synthetic_pdf(SOURCES[topic])
        self.generation_fault = None
        self.verifier_fault = None
        self.mutate_draft = lambda value: None
        self.mutate_verdict = lambda value: None
        self.replaced_question_id = None
        self.replacements = []
        self.mutate_final_review = lambda value: None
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
        if role == 'ulex_listening_pdf_repair_v3':
            fields = packet['text']['format']['schema']['properties']['questions']['items']['properties']
            return completed({'questions': [{key: row[key] for key in fields} for row in self.replacements]})
        if role == 'ulex_listening_pdf_generation_v3':
            value = {**deepcopy(self.data), 'questions': [
                {key: q[key] for key in native.QUESTION_CORE if key != 'id'}
                for q in deepcopy(self.data['questions'])]}
            if self.level == 'B2':
                turns = parse_turns(value['script'])
                segments = [turn.text for turn in turns] if turns else [value['script']]
                for draft, item in zip(value['questions'], self.data['questions'], strict=True):
                    quote = item['evidence']
                    segment = next((i for i, text in enumerate(segments) if quote in text), 0)
                    draft.update(evidence=quote, evidence_segment=segment)
            # Exercise the private draft contract while fixtures keep canonical audio text.
            turns = parse_turns(value['script'])
            if turns:
                speakers = list(dict.fromkeys(turn.speaker for turn in turns))
                value['script'] = [{'speaker': speakers.index(turn.speaker) + 1, 'text': turn.text}
                                   for turn in turns]
            self.mutate_draft(value)
            fault = self.generation_fault
        else:
            assert role == 'ulex_listening_pdf_verifier_v3'
            sent = json.loads(packet['input'][0]['content'][-1]['text'])
            value = {'verdict': 'SUPPORTED', **{key: True for key in v3.CHECKS}, 'questions': [], 'failure_reasons': []}
            by_question = {row['question']: row for row in [*self.data['questions'], *self.replacements]}
            primary = sent['questions'][:5]
            if len(sent['questions']) == 6:
                value['replaced_question_id'] = self.replaced_question_id
                primary = [sent['questions'][5] if question['id'] == self.replaced_question_id else question
                           for question in primary]
            for question in primary:
                expected = by_question[question['question']]
                assert not question.keys() & {'correct_index', 'explanation', 'evidence', 'evidence_segment'}
                key = question['options'].index(expected['options'][expected['correct_index']])
                quote = expected['evidence']
                segment = next((i for i, item in enumerate(sent['audible_segments']) if quote in item['text']), 0)
                value['questions'].append({'id': question['id'], 'supported': True, 'audible_answer': True,
                    'correct_index': key, 'evidence_segment': segment, 'evidence': quote,
                    'explanation': expected['explanation'], 'option_explanations': [
                        expected['option_explanations'][expected['options'].index(option)] for option in question['options']]})
            if sum(call['text']['format']['name'] == role for call in self.calls) > 1:
                self.mutate_final_review(value)
            else:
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
    def generate_with_trace(self, harness):
        trace = diag.Trace(full_staging=True)
        trace.note({'skill': 'listening'})
        token = diag._current.set(trace)
        try:
            response = harness.generate_fixture()
        finally:
            diag._current.reset(token)
        emitted = []
        with patch.object(diag, '_logger', SimpleNamespace(info=emitted.append)):
            diag._emit(trace.data)
        return response, json.loads(emitted[0])['listening_native']

    def test_bus_pilot_distinguishes_b2_comprehension_from_fact_matching(self):
        pdfs = []
        question_sets = []
        for level, fact_matching in (('B1', False), ('B2', False), ('B2', True)):
            with self.subTest(level=level, fact_matching=fact_matching), V3Harness(level, 'pilot') as h:
                if fact_matching:
                    h.data['questions'] = pilot_questions(level, fact_matching=True)
                    h.mutate_verdict = lambda value: value.update(
                        verdict='UNSUPPORTED', cefr_suitable=False,
                        failure_reasons=[{'reason_code': 'CEFR_TOO_EASY', 'question_index': None}],
                    )
                response, record = self.generate_with_trace(h)
                self.assertEqual((response.status_code, len(h.calls)), (422 if fact_matching else 200, 2))
                author, verifier = (json.loads(call['input'][0]['content'][-1]['text']) for call in h.calls)
                self.assertEqual(author['pedagogy'], verifier['pedagogy'])
                self.assertEqual('matching isolated facts' in author['pedagogy']['cognitive_demand'], level == 'B2')
                self.assertEqual(verifier['audible_segments'], [{'text': PILOT_SCRIPT}])
                pdfs.append(h.pdf)
                question_sets.append({row['question'] for row in verifier['questions']})

                attempt, = record['attempts']
                self.assertEqual(attempt['local_validation_status'], 'PASS')
                self.assertEqual(attempt['verifier_contract_status'], 'PASS')
                self.assertEqual(record['persistence_reached'], not fact_matching)
                if fact_matching:
                    self.assertEqual(response.json()['detail']['code'], 'generation_invalid')
                    self.assertEqual(attempt['first_failed_stage'], 'VERIFIER_VERDICT')
                    self.assertEqual(attempt['verifier_failed_check_category'], ['cefr_suitable'])
                    self.assertEqual(attempt['verifier_failure_reasons'],
                                     [{'reason_code': 'CEFR_TOO_EASY', 'question_index': None}])
                    self.assertIsNone(h.row)
                    self.assertNotIn('persist_claimed_practice', h.rpc_names)

        self.assertEqual(len(set(pdfs)), 1)
        self.assertTrue(question_sets[0].isdisjoint(question_sets[1]))
        self.assertTrue(question_sets[1].isdisjoint(question_sets[2]))

    def test_b2_checks_candidate_audio_evidence_before_calling_verifier(self):
        cases = (
            ('one turn', lambda row: None, None),
            ('whitespace mapping', lambda row: row.update(evidence=row['evidence'].replace(' ', '\u00a0')), None),
            ('missing quote', lambda row: row.pop('evidence'), 'QUESTION_SCHEMA_INVALID'),
            ('wrong turn', lambda row: row.update(evidence_segment=0), 'EVIDENCE_NOT_IN_SCRIPT'),
            ('missing turn', lambda row: row.update(evidence_segment=2), 'EVIDENCE_REFERENCE_INVALID'),
            ('boolean index', lambda row: row.update(evidence_segment=True), 'EVIDENCE_REFERENCE_INVALID'),
            ('cross-turn quote', lambda row: row.update(evidence=PILOT_SCRIPT), 'EVIDENCE_NOT_IN_SCRIPT'),
            ('invented quote', lambda row: row.update(evidence='The fixed timetable caused shorter waits.'),
             'EVIDENCE_NOT_IN_SCRIPT'),
            ('long quote', lambda row: row.update(evidence='a' * 601), 'CONTENT_INVALID'),
        )
        for label, mutate, rejection in cases:
            with self.subTest(case=label), V3Harness('B2', 'pilot') as h:
                turn = PILOT_SCRIPT.removeprefix(TRIAL + ' ')
                h.data['script'] = f'Speaker 1: {TRIAL}\nSpeaker 2: {turn}'
                for row in h.data['questions']:
                    row['evidence'] = row['evidence'].removeprefix(TRIAL + ' ')
                h.mutate_draft = lambda draft: mutate(draft['questions'][1])
                response, record = self.generate_with_trace(h)
                attempt, = record['attempts']
                if rejection:
                    self.assertEqual((response.status_code, len(h.calls)), (422, 1))
                    self.assertEqual(attempt['local_validation_rejection_code'], rejection)
                    self.assertFalse(attempt['verifier_call_started'])
                    self.assertFalse(record['persistence_reached'])
                    self.assertIsNone(h.row)
                else:
                    self.assertEqual((response.status_code, len(h.calls)), (200, 2))
                    self.assertTrue(record['persistence_reached'])
                    stored = native.decode(h.rows[0]['reading_passage'])['questions'][1]
                    self.assertEqual(stored['evidence'], turn)
                    self.assertNotIn('evidence_segment', stored)

    def test_b2_contiguous_draft_quote_cannot_override_unsupported_question(self):
        with V3Harness('B2', 'pilot') as h:
            def reject_second_item(verdict):
                verdict.update(verdict='UNSUPPORTED', keys_supported=False)
                verdict['questions'][1].update(
                    supported=False, correct_index=None, evidence_segment=None,
                    evidence=None, explanation=None, option_explanations=[],
                )

            h.mutate_verdict = reject_second_item
            response, record = self.generate_with_trace(h)
            self.assertEqual((response.status_code, len(h.calls)), (422, 2))
            self.assertEqual(h.options[0]['max_retries'], 0)
            attempt, = record['attempts']
            self.assertEqual(attempt['local_validation_status'], 'PASS')
            self.assertEqual(attempt['first_failed_stage'], 'VERIFIER_VERDICT')
            self.assertEqual(attempt['verifier_failed_questions'], [{'ordinal': 'Q2', 'failed': ['supported']}])
            self.assertNotIn('persist_claimed_practice', h.rpc_names)
            self.assertIsNone(h.row)

    def test_verifier_reports_overlapping_distractors_at_the_question_index(self):
        key = 'Students reported a difference, and its cause remains unproven.'
        cause_proven = 'The plan was shown to reduce waiting times.'
        for distinct, other in (
            (True, 'The report found no difference in waiting time.'),
            (False, 'The timetable was proven to shorten the wait.'),
        ):
            with self.subTest(distinct=distinct), V3Harness('B2', 'pilot') as h:
                question_index = next(i for i, q in enumerate(h.data['questions']) if q['type'] == 'inference')
                options = [key, cause_proven, other, 'The report identified a different cause of shorter waits.']
                h.data['questions'][question_index].update(
                    question='What do the shorter waits show according to the report?',
                    options=options, correct_index=0,
                    evidence='The report distinguishes this observation from proof that the plan caused the difference.',
                    explanation='Reported shorter waits do not establish their cause.',
                )
                expected = [{'reason_code': 'DISTRACTORS_OVERLAP', 'question_index': question_index}]
                if not distinct:
                    h.mutate_verdict = lambda value: value.update(
                        verdict='UNSUPPORTED', distractors_distinct=False, failure_reasons=expected,
                    )
                response, record = self.generate_with_trace(h)
                attempt, = record['attempts']
                self.assertEqual((response.status_code, len(h.calls)), (200 if distinct else 422, 2))
                self.assertEqual(h.options[0]['max_retries'], 0)
                schema = h.calls[1]['text']['format']['schema']
                self.assertIn('failure_reasons', schema['required'])
                reasons = schema['properties']['failure_reasons']['items']
                self.assertFalse(reasons['additionalProperties'])
                self.assertEqual(set(reasons['required']), {'reason_code', 'question_index'})
                self.assertEqual(set(reasons['properties']['reason_code']['enum']),
                                 {'CEFR_TOO_EASY', 'CEFR_TOO_HARD', 'DISTRACTORS_OVERLAP'})
                self.assertEqual(attempt['local_validation_status'], 'PASS')
                self.assertEqual(record['persistence_reached'], distinct)
                self.assertEqual('persist_claimed_practice' in h.rpc_names, distinct)
                if distinct:
                    self.assertNotIn('verifier_failure_reasons', attempt)
                    self.assertNotIn('failure_reasons', response.text)
                    self.assertNotIn('failure_reasons', h.rows[0]['reading_passage'])
                else:
                    self.assertEqual(attempt['first_failed_stage'], 'VERIFIER_VERDICT')
                    self.assertEqual(attempt['verifier_failed_questions'], [])
                    self.assertEqual(attempt['verifier_failure_reasons'], expected)
                    self.assertEqual(response.json()['detail']['code'], 'generation_invalid')
                    self.assertIsNone(h.row)
                logged = json.dumps(record)
                for private_content in (h.data['script'], h.data['questions'][question_index]['question'], *options):
                    self.assertNotIn(private_content, logged)

    def test_verifier_reports_cefr_direction_at_item_or_set_level(self):
        for level, code, index in (('B2', 'CEFR_TOO_HARD', 4), ('B2', 'CEFR_TOO_EASY', None),
                                   ('C1', 'CEFR_TOO_EASY', None)):
            with self.subTest(level=level, code=code), V3Harness(level) as h:
                expected = [{'reason_code': code, 'question_index': index}]
                h.mutate_verdict = lambda value: value.update(
                    verdict='UNSUPPORTED', cefr_suitable=False, failure_reasons=expected,
                )
                response, record = self.generate_with_trace(h)
                self.assertEqual((response.status_code, len(h.calls)), (422, 2))
                attempt, = record['attempts']
                self.assertEqual(attempt['verifier_failed_check_category'], ['cefr_suitable'])
                self.assertEqual(attempt['verifier_failure_reasons'], expected)
                self.assertFalse(record['persistence_reached'])

    def test_verifier_reasons_are_allowlisted_and_cannot_change_acceptance(self):
        valid = {'reason_code': 'CEFR_TOO_EASY', 'question_index': 0}
        rows = [valid, valid, {'reason_code': 'CEFR_TOO_HARD', 'question_index': True},
                {'reason_code': 'CEFR_TOO_HARD', 'question_index': -1},
                {'reason_code': 'CEFR_TOO_HARD', 'question_index': 5},
                {'reason_code': 'CEFR_TOO_HARD', 'question_index': 'PRIVATE_SCRIPT'},
                {'reason_code': 'PRIVATE_OPTION', 'question_index': 2},
                {'reason_code': 'CEFR_TOO_EASY', 'question_index': 3, 'quote': 'PRIVATE_QUESTION'},
                {'reason_code': 'CEFR_TOO_HARD'},
                {'reason_code': 'DISTRACTORS_OVERLAP', 'question_index': 3}]
        for supported, annotations in ((False, rows), (True, rows), (False, 'PRIVATE_PDF')):
            with self.subTest(supported=supported, malformed=type(annotations) is not list), V3Harness() as h:
                # A SUPPORTED verdict is still rejected when a mandatory check is false.
                h.mutate_verdict = lambda value: value.update(cefr_suitable=supported, failure_reasons=annotations)
                response, record = self.generate_with_trace(h)
                self.assertEqual((response.status_code, len(h.calls)), (200 if supported else 422, 2))
                attempt, = record['attempts']
                self.assertEqual(attempt.get('verifier_failure_reasons', []),
                                 [valid] if not supported and type(annotations) is list else [])
                self.assertNotIn('PRIVATE_', json.dumps(record))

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
                    self.assertNotIn('evidence', public.text)
                    self.assertNotIn(h.data['script'], public.text)
                    items = public.json()['questions']
                    self.assertEqual(len(items), 5)
                    for item in items:
                        self.assertEqual(set(item), {'question_index', 'question', 'options'})
                        self.assertNotIn('__', item['question'])
                        self.assertEqual(len(item['options']), 4)
                        self.assertEqual(len(set(item['options'])), 4)
                    self.assertEqual(len(h.calls), 2)
                    self.assertEqual(h.options[0]['max_retries'], 0)
                    self.assertEqual(sum(call['max_output_tokens'] for call in h.calls), 10000)
                    author_prompt = h.calls[0]['instructions']
                    item_schema = h.calls[0]['text']['format']['schema']['properties']['questions']['items']
                    expected_fields = set(native.QUESTION_CORE) - {'id'}
                    if level == 'B2':
                        expected_fields.update(('evidence_segment', 'evidence'))
                        self.assertEqual(item_schema['required'][:2], ['evidence_segment', 'evidence'])
                    self.assertEqual(set(item_schema['required']), expected_fields)
                    self.assertNotIn('id', item_schema['properties'])
                    self.assertFalse(item_schema['additionalProperties'])
                    self.assertEqual(item_schema['properties']['type']['enum'], native.LEVELS[level][1])
                    verifier_input = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
                    self.assertEqual([q['id'] for q in verifier_input['questions']], [f'Q{i}' for i in range(1, 6)])
                    self.assertIn('Prefer plain narration', author_prompt)
                    self.assertIn('line-opening labels like "Important:"', author_prompt)
                    narration, dialogue = h.calls[0]['text']['format']['schema']['properties']['script']['anyOf']
                    self.assertEqual(narration, native.string(v3.MAX_SCRIPT_CHARS))
                    self.assertEqual(dialogue['maxItems'], v3.MAX_TURNS)
                    self.assertEqual(dialogue['items']['properties']['text'], native.string(v3.MAX_SCRIPT_CHARS))
                    self.assertIn(f'return script as an array of 2 to {v3.MAX_TURNS} turns', author_prompt)
                    for call in h.calls:
                        self.assertEqual(call['reasoning'], {'effort': 'low'})
                        self.assertIn('ordinary multiple-choice questions', call['instructions'])
                        self.assertIn(v3.AUDIO_EVIDENCE, call['instructions'])
                        self.assertNotIn('______', call['instructions'])
                        packet = json.loads(call['input'][0]['content'][-1]['text'])
                        self.assertEqual(packet['level'], level)
                        self.assertEqual(call['model'], 'gpt-5.5')
                        self.assertFalse(call['store'])
                        self.assertEqual(base64.b64decode(call['input'][0]['content'][0]['file_data'].split(',', 1)[1]), h.pdf)
                    stored = native.decode(h.rows[0]['reading_passage'])
                    self.assertEqual(stored['version'], 2)
                    self.assertEqual({q['correct_index'] for q in stored['questions']}, {0, 1, 2, 3})
                    for index, (authored, reviewed) in enumerate(zip(h.data['questions'], stored['questions'], strict=True)):
                        self.assertEqual(reviewed['id'], f'Q{index + 1}')
                        self.assertEqual(h.rows[index]['question_index'], index)
                        self.assertEqual(reviewed['type'], authored['type'])
                        self.assertEqual(reviewed['question'], authored['question'])
                        answer = authored['options'][authored['correct_index']]
                        self.assertEqual(reviewed['options'][reviewed['correct_index']], answer)
                        self.assertEqual(reviewed['options'].count(answer), 1)
                        self.assertEqual(reviewed['evidence'], authored['evidence'])
                        self.assertIn(reviewed['evidence'], stored['script'])
                    self.assertEqual(h.generate_fixture().json(), public.json())
                    self.assertEqual(h.prepare(OTHER).status_code, 403)
                    self.assertEqual(h.prepare().status_code, 200)
                    self.assertIs(h.audio.await_args.kwargs['legacy_language'], False)
                    selection = {str(i): (q['correct_index'] + (i >= score)) % 4 for i, q in enumerate(stored['questions'])}
                    h.lost_ack = True
                    grade = h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': selection})
                    self.assertEqual(grade.status_code, 200, grade.text)
                    self.assertEqual(grade.json()['score'], score * 20)
                    self.assertEqual(grade.json()['review']['transcript'], h.data['script'])
                    self.assertEqual([q['question_id'] for q in grade.json()['review']['question_reviews']],
                                     [f'Q{i}' for i in range(1, 6)])
                    self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), grade.json())
                    self.assertEqual(h.browser.get('/api/ai/review/' + SESSION,
                                                       headers={'x-synthetic-owner': OTHER}).status_code, 403)
                    self.assertEqual((h.writes, h.downloads, len(h.calls)), (2, 1, 2))

    def test_one_listening_reserve_replaces_only_the_rejected_slot_in_two_calls(self):
        with V3Harness('A1', 'routine') as h:
            primary = h.data['questions'][:]
            reserve = {**primary[2], 'id': 'Q6', 'question': 'Which statement does the speaker make about the routine?'}
            h.data['questions'].append(reserve)
            h.replaced_question_id = 'Q3'
            with patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', False):
                response = h.generate()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(h.calls), 2)
            self.assertEqual(h.calls[0]['text']['format']['schema']['properties']['questions']['maxItems'], 6)
            sent = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
            self.assertEqual([q['id'] for q in sent['questions']], [f'Q{i}' for i in range(1, 7)])
            stored = native.decode(h.rows[0]['reading_passage'])
            final = [*primary[:2], reserve, *primary[3:]]
            self.assertEqual(stored['script'], h.data['script'])
            self.assertEqual([q['id'] for q in stored['questions']], [f'Q{i}' for i in range(1, 6)])
            self.assertEqual([q['question'] for q in stored['questions']], [q['question'] for q in final])
            self.assertEqual([q['options'] for q in stored['questions']],
                             [sent['questions'][i]['options'] for i in (0, 1, 5, 3, 4)])
            self.assertNotIn('replaced_question_id', response.text)
            self.assertNotIn('correct_index', response.text)
            self.assertEqual(h.prepare().status_code, 200)
            answers = {str(i): q['correct_index'] for i, q in enumerate(stored['questions'])}
            grade = h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': answers})
            self.assertEqual(grade.status_code, 200, grade.text)
            self.assertEqual(grade.json()['score'], 100)

    def test_listening_rechecks_the_usable_reserve_without_requesting_a_replacement(self):
        with V3Harness('A1', 'routine') as h:
            reserve = {**h.data['questions'][2], 'id': 'Q6', 'question': 'Which routine does the speaker mention?'}
            h.data['questions'].append(reserve)

            def reject_primary(value):
                value.update(verdict='UNSUPPORTED', audio_answerable=False, failure_report={
                    'scope': 'QUESTIONS', 'level_reason': None, 'reserve_usable': True,
                    'items': [{'id': 'Q3', 'reason': 'UNANSWERABLE'}],
                })
                value['questions'][2].update(audible_answer=False, supported=False)

            h.mutate_verdict = reject_primary
            response = h.generate_fixture()

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual([call['text']['format']['name'] for call in h.calls],
                             ['ulex_listening_pdf_generation_v3', 'ulex_listening_pdf_verifier_v3',
                              'ulex_listening_pdf_verifier_v3'])
            self.assertEqual(response.json()['questions'][2]['question'], reserve['question'])
            self.assertEqual(native.decode(h.rows[0]['reading_passage'])['script'], h.data['script'])

    def test_listening_reserve_requires_matching_key_and_final_level(self):
        for failure in ('key', 'cefr', 'missing reserve'):
            with self.subTest(failure=failure), V3Harness('A1', 'routine') as h:
                primary = h.data['questions'][:]
                if failure != 'missing reserve':
                    h.data['questions'].append({**primary[2], 'id': 'Q6', 'question': 'What routine is mentioned?'})
                h.replaced_question_id = 'Q3'
                if failure == 'key':
                    h.mutate_verdict = lambda value: value['questions'][2].update(
                        correct_index=(value['questions'][2]['correct_index'] + 1) % 4,
                    )
                elif failure == 'cefr':
                    h.mutate_verdict = lambda value: value.update(cefr_suitable=False)
                else:
                    h.mutate_verdict = lambda value: value.update(replaced_question_id='Q3')

                response = h.generate_fixture()

                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(len(h.calls), 2)
                self.assertIsNone(h.row)

    def test_listening_keeps_the_primary_set_when_the_reserve_is_invalid(self):
        with V3Harness('B2', 'pilot') as h:
            primary = h.data['questions'][:]
            h.data['questions'].append({**primary[0], 'id': 'Q6', 'question': 'What is an unrelated fact?',
                                       'evidence': 'Outside the script.'})
            response = h.generate_fixture()
            self.assertEqual(response.status_code, 200, response.text)
            sent = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
            self.assertEqual(len(sent['questions']), 5)
            self.assertNotIn('unrelated fact', response.text)

    def test_listening_batches_two_replacements_and_verifies_against_the_original_audio(self):
        for failure in (None, 'bad quote', 'final verdict'):
            with self.subTest(failure=failure), V3Harness('A1', 'routine') as h:
                original = h.data['questions'][:]
                h.replacements = [{**original[index], 'question': prompt, 'evidence_segment': 0}
                                  for index, prompt in ((1, 'What does the speaker say happens next?'),
                                                        (2, 'What does the speaker mention doing first?'))]
                if failure == 'bad quote':
                    h.replacements[0]['evidence'] = 'Outside the final script.'
                def reject_primary(value):
                    value.update(verdict='UNSUPPORTED', audio_answerable=False, failure_report={
                        'scope': 'QUESTIONS', 'level_reason': None, 'reserve_usable': False,
                        'items': [{'id': qid, 'reason': 'UNANSWERABLE'} for qid in ('Q2', 'Q3')],
                    })
                    for index in (1, 2):
                        value['questions'][index].update(audible_answer=False, supported=False)
                h.mutate_verdict = reject_primary
                if failure == 'final verdict':
                    h.mutate_final_review = lambda value: value.update(verdict='UNSUPPORTED', cefr_suitable=False)

                response = h.generate_fixture()

                self.assertEqual(len(h.calls), 3 if failure == 'bad quote' else 4)
                request = json.loads(h.calls[2]['input'][0]['content'][-1]['text'])
                self.assertEqual([item['id'] for item in request['replace']], ['Q2', 'Q3'])
                self.assertEqual([part['type'] for part in h.calls[2]['input'][0]['content']], ['input_text'])
                self.assertEqual(response.status_code, 422 if failure else 200, response.text)
                if failure:
                    self.assertIsNone(h.row)
                    continue
                stored = native.decode(h.rows[0]['reading_passage'])
                sent = json.loads(h.calls[3]['input'][0]['content'][-1]['text'])['audible_segments']
                self.assertEqual(sent, [{'text': h.data['script']}])
                self.assertEqual(stored['script'], h.data['script'])
                self.assertEqual([q['question'] for q in stored['questions']],
                                 [q['question'] for q in (original[0], *h.replacements, *original[3:])])
                self.assertEqual(h.prepare().status_code, 200)
                answers = {str(i): q['correct_index'] for i, q in enumerate(stored['questions'])}
                grade = h.browser.post('/api/ai/evaluate', json={'session_id': SESSION, 'answers': answers})
                self.assertEqual(grade.json()['score'], 100)

    def test_dense_dialogue_and_narration_reach_review_without_legacy_heuristic(self):
        for level, dialogue in (('C2', False), ('C2', True), ('C1', False), ('C1', True)):
            with self.subTest(level=level, dialogue=dialogue), V3Harness(level) as h:
                units = DENSE.split('. ')
                if dialogue:
                    h.data['script'] = '\n'.join(f'Speaker {i % 2 + 1}: {unit.rstrip(".")}.' for i, unit in enumerate(units))
                elif level == 'C1':
                    first, remaining = DENSE.split('. ', 1)
                    h.data['script'] = first + '.\n\n' + remaining
                else:
                    h.data['script'] = DENSE
                items = (
                    ('What do fibrous roots do along exposed riverbanks?', 'They bind loose sediments.', 1),
                    ('What is the account mainly about?', 'Riverbank change and stabilization.', 0),
                    ('What role does erosion play during floods?', 'It helps reshape the channels.', 2),
                    ('Why does the account mention monitoring?', 'To identify a requirement for restoration.', 3),
                    ('What kind of monitoring does restoration require?', 'Monitoring specific to each site.', 3),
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
                if level == 'C1':
                    with patch.object(settings, 'LISTENING_NEW_GENERATION_DISABLED', False):
                        result = h.generate()
                else:
                    result = h.generate_fixture()
                self.assertEqual(result.status_code, 200, result.text)
                snapshot = native.decode(h.rows[0]['reading_passage'])
                self.assertEqual(snapshot['script'], h.data['script'])
                if not dialogue:
                    verifier = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
                    self.assertEqual(verifier['audible_segments'], [{'text': snapshot['script']}])
                for index, (saved, (_, correct, evidence_index)) in enumerate(
                        zip(snapshot['questions'], items, strict=True), start=1):
                    self.assertEqual(saved['id'], f'Q{index}')
                    self.assertEqual(saved['options'][saved['correct_index']], correct)
                    self.assertEqual(saved['evidence'], units[evidence_index].rstrip('.') + '.')
                h.audio.side_effect = generate_listening_audio
                with patch('app.services.listening_audio.SEGMENT_CACHE', new=SegmentCache()):
                    self.assertEqual(h.prepare().status_code, 200)
                planned = ([turn.text for turn in parse_turns(h.data['script'])] if dialogue else
                           [chunk.text for chunk in narration_chunks(h.data['script'], legacy_language=False)])
                spoken = [call['input'] for call in h.tts_calls]
                self.assertEqual(spoken, planned)
                if not dialogue:
                    self.assertEqual(' '.join(spoken).split(), snapshot['script'].split())
                self.assertEqual(len(h.calls), 2)

    def test_historical_hybrid_flag_cannot_select_a_third_provider_call(self):
        with V3Harness() as h, patch.object(settings, 'LISTENING_HYBRID_PILOT', True), \
                patch('app.services.listening_hybrid.generate', side_effect=AssertionError('Historical path')):
            result = h.generate_fixture()
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(len(h.calls), 2)

    def test_saved_plain_native_mcq_cloze_and_mixed_work_with_generation_gate_true(self):
        for version, gap_count, fixture in (
                (None, 0, None), (1, 0, None), (2, 0, None),
                (2, 5, listening_cloze_questions), (2, 2, listening_mixed_questions)):
            with self.subTest(version=version, gap_count=gap_count), V3Harness() as h:
                draft = candidate(h.level)
                if fixture:
                    draft = {'objective': h.data['objective'], 'script': h.data['script'],
                             'questions': fixture('routine', h.level, native.LEVELS[h.level][1])}
                snapshot = native.encode({'version': version or 1, 'owner': OWNER, 'material': MATERIAL, 'action': ACTION,
                    'level': h.level, 'source': {'kind': 'NATIVE_PDF', 'sha256': native.digest(h.pdf),
                    'byte_count': len(h.pdf)}, **draft})
                prefix = native.V2_PREFIX if version == 2 else native.PREFIX
                wrong_prefix = native.PREFIX if version == 2 else native.V2_PREFIX
                self.assertTrue(snapshot.startswith(prefix))
                self.assertEqual(native.decode(snapshot)['version'], version or 1)
                self.assertIsNone(native.decode(draft['script']))
                with self.assertRaises(ValueError):
                    native.decode(wrong_prefix + snapshot.removeprefix(prefix))
                self.assertEqual(sum('______' in q['question'] for q in draft['questions']), gap_count)
                Harness.rpc(h, 'persist_generated_practice', {'p_action': ACTION, 'p_owner': OWNER,
                    'p_material': MATERIAL, 'p_skill': 'listening', 'p_level': h.level,
                    'p_instruction': 'Listen and answer.', 'p_questions': draft['questions'],
                    'p_passage': draft['script'] if version is None else snapshot})
                self.assertEqual(h.generate().status_code, 503)
                self.assertEqual(h.prepare().status_code, 200)
                if version == 2:
                    self.assertIs(h.audio.await_args.kwargs['legacy_language'], False)
                else:
                    self.assertNotIn('legacy_language', h.audio.await_args.kwargs)
                result = h.evaluate()
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.json()['score'], 100)
                self.assertEqual(h.browser.get('/api/ai/review/' + SESSION).json(), result.json())
                self.assertEqual((h.calls, h.downloads), ([], 0))

    def test_structured_dialogue_uses_the_same_words_in_audio_and_review(self):
        with V3Harness('C1', 'routine') as h:
            speech = h.data['script']
            h.data['script'] = ('Speaker 1: ' + speech
                                + '\nSpeaker 2: Please consider the same details carefully.')
            result = h.generate_fixture()
            self.assertEqual((result.status_code, len(h.calls)), (200, 2), result.text)
            schema = h.calls[0]['text']['format']['schema']['properties']['script']['anyOf']
            self.assertEqual(schema[1]['items']['properties']['speaker']['enum'], [1, 2])
            packet = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
            self.assertEqual(packet['audible_segments'][0]['text'], speech)
            saved = native.decode(h.rows[0]['reading_passage'])
            self.assertEqual(saved['script'], h.data['script'])
            self.assertEqual({q['correct_index'] for q in saved['questions']}, {0, 1, 2, 3})
            self.assertNotIn('Please consider', result.text)

    def test_dialogue_structure_rejects_inline_labels_and_bad_turns_before_verifier(self):
        for invalid in (
            [{'speaker': True, 'text': 'A complete spoken sentence.'}] * 2,
            [{'speaker': 1, 'text': 'A complete line. Speaker 2: Hidden label.'}] * 2,
            [{'speaker': 1, 'text': 'A complete line.\nSpeaker 3: Another line.'}] * 2,
            'Let us start.\nSpeaker 1: This is a turn.',
        ):
            with self.subTest(invalid=invalid), V3Harness('C1', 'routine') as h:
                h.mutate_draft = lambda value: value.update(script=invalid)
                result = h.generate_fixture()
                self.assertEqual((result.status_code, len(h.calls)), (422, 1))
                self.assertIsNone(h.row)

    def test_trim_only_the_incomplete_tail_and_verify_the_actual_audio(self):
        for level in ('C1', 'C2'):
            with self.subTest(level=level), V3Harness(level) as h:
                tail = 'The speaker then begins to consider'
                raw = h.data['script'].ljust(v3.MAX_SCRIPT_CHARS - len(tail)) + tail
                h.mutate_draft = lambda draft: draft.update(script=raw)

                result = h.generate_fixture()

                self.assertEqual((result.status_code, len(h.calls)), (200, 2), result.text)
                sent = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
                self.assertEqual(sent['audible_segments'], [{'text': h.data['script']}])
                self.assertEqual(native.decode(h.rows[0]['reading_passage'])['script'], h.data['script'])

    def test_quote_from_the_removed_tail_is_replaced_before_the_verifier(self):
        with V3Harness('B2', 'pilot') as h:
            reserve = {**h.data['questions'][0], 'id': 'Q6', 'question': 'Which point does the speaker make about the pilot?'}
            h.data['questions'].append(reserve)
            tail = 'The last speaker then begins to consider'
            def add_incomplete_tail(draft):
                draft['script'] += ' ' + tail
                draft['questions'][0]['evidence'] = tail
            h.mutate_draft = add_incomplete_tail

            response = h.generate_fixture()

            self.assertEqual((response.status_code, len(h.calls)), (200, 2), response.text)
            packet = json.loads(h.calls[1]['input'][0]['content'][-1]['text'])
            self.assertEqual(packet['audible_segments'], [{'text': h.data['script']}])
            self.assertEqual(packet['questions'][0]['question'], reserve['question'])
            self.assertNotIn(tail, json.dumps(packet))

    def test_incomplete_inner_passage_stays_rejected(self):
        with V3Harness('C1') as h:
            h.mutate_draft = lambda draft: draft.update(script='Before the speaker has finished\n\n' + h.data['script'])
            result, record = self.generate_with_trace(h)
            self.assertEqual((result.status_code, len(h.calls), h.writes), (422, 1, 0))
            attempt, = record['attempts']
            self.assertEqual(attempt['first_failed_stage'], 'SCRIPT_FORMAT')
            self.assertEqual(attempt['script_parser_reason'], 'PENDING_AT_PARAGRAPH')

    def test_canonical_line_labels_can_be_recovered_without_changing_either_turn(self):
        with V3Harness('C2') as h:
            h.data['script'] = 'Speaker 1: ' + h.data['script'] + '\nSpeaker 2: That is a useful distinction.'
            h.mutate_draft = lambda value: value.update(script=h.data['script'])
            result = h.generate_fixture()
            self.assertEqual((result.status_code, len(h.calls)), (200, 2), result.text)
            self.assertEqual(native.decode(h.rows[0]['reading_passage'])['script'], h.data['script'])

    def test_type_from_another_level_is_rejected_before_verifier(self):
        known_types = sorted({kind for _, kinds in native.LEVELS.values() for kind in kinds})
        for level, (_, allowed_types) in native.LEVELS.items():
            with self.subTest(level=level), V3Harness(level) as h:
                disallowed = next(kind for kind in known_types if kind not in allowed_types)
                h.mutate_draft = lambda draft: draft['questions'][0].update(type=disallowed)
                response = h.generate_fixture()
                self.assertEqual(response.status_code, 422, response.text)
                self.assertEqual(response.json()['detail']['code'], 'generation_invalid')
                self.assertEqual((len(h.calls), h.writes), (1, 0))
                self.assertNotIn('persist_claimed_practice', h.rpc_names)

    def test_faults_never_retry_or_reach_persistence(self):
        def different_key(result):
            row = result['questions'][0]
            row['correct_index'] = (row['correct_index'] + 1) % 4

        def mixed_draft(draft):
            for row, cloze in zip(draft['questions'],
                                 listening_mixed_questions('routine', 'B1', native.LEVELS['B1'][1]), strict=True):
                row['question'] = cloze['question']

        def swapped_ids(verdict):
            verdict['questions'][0]['id'], verdict['questions'][1]['id'] = 'Q2', 'Q1'

        def duplicate_ids(value):
            value['questions'][0]['id'] = value['questions'][1]['id'] = 'Q1'

        mutations = (
            ('draft one cloze', 'mutate_draft', lambda x: x['questions'][0].update(question='She arrives by ______.'), 422, 1),
            ('draft short gap', 'mutate_draft', lambda x: x['questions'][0].update(question='She arrives by ___.'), 422, 1),
            ('draft mixed format', 'mutate_draft', mixed_draft, 422, 1),
            ('blank in audio script', 'mutate_draft', lambda x: x.update(script=x['script'] + ' She takes the ______.'), 422, 1),
            ('draft malformed', 'mutate_draft', lambda x: x['questions'][0].update(correct_index=True), 422, 1),
            ('unknown question type', 'mutate_draft', lambda x: x['questions'][0].update(type='cloze'), 422, 1),
            ('draft supplies an ID', 'mutate_draft', lambda x: x['questions'][0].update(id='Q1'), 422, 1),
            ('draft supplies IDs out of order', 'mutate_draft', swapped_ids, 422, 1),
            ('draft supplies duplicate IDs', 'mutate_draft', duplicate_ids, 422, 1),
            ('draft fragment before a paragraph', 'mutate_draft',
             lambda x: x.update(script='An incomplete phrase\n\n' + x['script']), 422, 1),
            ('unlabeled dialogue intro', 'mutate_draft',
             lambda x: x.update(script='Let us talk about Lina.\nSpeaker 1: ' + x['script']), 422, 1),
            ('narration with label-like prefix', 'mutate_draft',
             lambda x: x.update(script=x['script'] + '\n\nImportant: Lina reads before class.'), 422, 1),
            ('draft transport', 'generation_fault', 'timeout', 502, 1),
            ('draft JSON', 'generation_fault', 'invalid_json', 422, 1),
            ('verifier envelope', 'verifier_fault', 'incomplete', 502, 2),
            ('verifier refusal', 'verifier_fault', 'refusal', 422, 2),
            ('verifier IDs out of order', 'mutate_verdict', swapped_ids, 422, 2),
            ('verifier duplicate ID', 'mutate_verdict', duplicate_ids, 422, 2),
            ('wrong independently chosen key', 'mutate_verdict', different_key, 422, 2),
            ('invalid verdict schema', 'mutate_verdict', lambda x: x.pop('spoken_english'), 422, 2),
            ('bad language', 'mutate_verdict', lambda x: x.update(spoken_english=False), 422, 2),
            ('incoherent text', 'mutate_verdict', lambda x: x.update(coherent_script=False), 422, 2),
            ('wrong CEFR', 'mutate_verdict', lambda x: x.update(cefr_suitable=False), 422, 2),
            ('unsupported PDF', 'mutate_verdict', lambda x: x.update(pdf_support=False), 422, 2),
            ('answer not audible', 'mutate_verdict', lambda x: x['questions'][0].update(audible_answer=False), 422, 2),
            ('indistinct distractors', 'mutate_verdict', lambda x: x.update(distractors_distinct=False), 422, 2),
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
