"""Seeded synthetic transport/contract tests. Never evidence of model accuracy."""
import copy
import json
import random
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

from app.services import openai_service as service, listening_semantics as listening
from app.services import speaking_semantics as speaking
from app.services.reading_suitability import candidate_windows
from app.services.reading_passage import _spans, select_reading_passage
from app.core import evaluation_diagnostics as evaluation, generation_diagnostics as generation
import test_listening_semantics as lf
import test_reading_server_passage as rf
import test_speaking_s3 as sf
import test_phase16f1_generation as gf
import test_writing_diagnostics as wf
from test_writing_targeted_repair import review
from generation_test_support import semantic_transport

SEED = 16162026
NAMES = 'Ada Bea Cora Dina Ella Faye Gina Hana Iris Jane Kara Leah Mina Nora Orla Pia Rosa Sara Tara Una Vera Willa Xena Yara Zoe'.split()
ORDER = list(range(25))
random.Random(SEED).shuffle(ORDER)


def replaced(value, old, new):
    return json.loads(json.dumps(value).replace(old, new))


class GenerationMatrix(unittest.IsolatedAsyncioTestCase):
    async def test_listening_history_top_up_targets_least_covered_main_idea(self):
        first = lf.candidates()
        # All types exist locally, but Main Idea has only one candidate.
        for original_index in (0, 2, 3, 4):
            row = copy.deepcopy(first['questions'][original_index])
            row.update(question_index=len(first['questions']), question='In this account, ' + row['question'].lower())
            first['questions'].append(row)
        alternate = copy.deepcopy(first['questions'][1])
        alternate.update(question_index=0, question='Which overall theme connects the events in the recording?')
        outputs = iter([first, {'questions': [alternate]}])
        captured = []
        async def dispatch(**kwargs):
            captured.append(copy.deepcopy(kwargs))
            if kwargs['response_format'].get('json_schema', {}).get('name') == 'ulex_listening_semantic_verdicts':
                candidates = json.loads(kwargs['messages'][1]['content'])['candidates']
                rows = [lf.positive(i) for i in range(len(candidates))]
                rows[1] = lf.negative(1, 'MULTIPLE_SUPPORTED_OPTIONS', 'UNCERTAIN')
                return lf.completion({'results': rows})
            return lf.completion(next(outputs))
        call = AsyncMock(side_effect=dispatch)
        with patch.object(service, '_get_client', return_value=NS(chat=NS(completions=NS(create=call)))):
            result = await service.generate_exercise(lf.SCRIPT, 'B1', 'listening', [lf.QUESTIONS[0][1]])
        self.assertEqual(call.await_count, 3)
        self.assertEqual(json.loads(captured[1]['messages'][1]['content'])['requested_types'], ['main_idea'])
        self.assertEqual(result.questions[1].question, alternate['question'])

    async def run_generation(self, skill, index):
        mode = index % 5
        name = NAMES[index]
        expected_failure = mode == 4
        source = gf.SOURCE.replace('Maya', name)
        if skill == 'reading':
            good = replaced(rf.local_output(), 'Maya', name)
            bad = {'questions': []}
            outputs = [bad, bad] if expected_failure else [bad, good] if mode == 2 else [good, good]
            raw = AsyncMock(side_effect=[gf.completion(v) for v in outputs])
            call = semantic_transport(raw)
        elif skill == 'listening':
            source = lf.SCRIPT.replace('Kevin', name)
            good = replaced(lf.candidates(), 'Kevin', name)
            bad = {'questions': []}
            outputs = iter([bad, bad] if expected_failure else [bad, good] if mode == 2 else [good, good])
            async def dispatch(**kwargs):
                if kwargs['response_format'].get('json_schema', {}).get('name') == 'ulex_listening_semantic_verdicts':
                    pool = json.loads(kwargs['messages'][1]['content'])['candidates']
                    return lf.completion({'results': [lf.positive(i) for i in range(len(pool))]})
                return lf.completion(next(outputs))
            call = AsyncMock(side_effect=dispatch)
        elif skill == 'writing':
            good = {'instruction': 'Write a paragraph in English.',
                    'question': f'Describe a garden visit like {name} and explain one benefit.',
                    'source_quote': source.split('. ')[0] + '.'}
            bad = {**good, 'source_quote': 'A fact absent from the supplied material.'}
            outputs = [bad] * 3 if expected_failure else [bad, good] if mode == 2 else [good] * 3
            call = AsyncMock(side_effect=[gf.completion(v) for v in outputs])
        else:
            source = sf.SOURCE + f' {name} observes {index + 1} plants in the school garden.'
            good = copy.deepcopy(sf.EVIDENCE_TASK)
            bad = {**good, 'evidence_id': 'E999'}
            outputs = [bad, bad] if expected_failure else [bad, good, sf.decision()] if mode == 2 else [good, sf.decision()] * 2
            _, call = sf.client(outputs)
        client = NS(chat=NS(completions=NS(create=call)))
        level = ['A2', 'B1', 'B2'][index % 3] if skill == 'writing' else 'B1'
        recent = [good.get('question', good.get('questions', [{}])[0].get('question', ''))] if mode == 3 else []
        with patch.object(service, '_get_client', return_value=client):
            if expected_failure:
                with self.assertRaises(ValueError):
                    await service.generate_exercise(source, level, skill, recent, [], action_id=f'synthetic-{index}', material_id=f'fixture-{index % 5}')
            else:
                result = await service.generate_exercise(source, level, skill, recent, [], action_id=f'synthetic-{index}', material_id=f'fixture-{index % 5}')
                if skill in ('reading', 'listening'):
                    self.assertEqual(len(result.questions), 5)
                    self.assertIn(result.passage if skill == 'reading' else result.script, source)
                    self.assertEqual([q.question_type for q in result.questions], list(gf.LEVELS[level][1]))
                else:
                    self.assertTrue(result.question)
        self.assertLessEqual(call.await_count, 4 if skill == 'speaking' else 3)
        self.assertIsNone(evaluation._current.get())


class EvaluationMatrix(unittest.IsolatedAsyncioTestCase):
    async def run_evaluation(self, skill, index):
        mode = index % 5
        if skill in ('reading', 'listening'):
            case = gf.RouteTests(); case.setUp()
            try:
                answers = {str(i): (index // (4 ** i)) % 4 for i in range(5)}
                if mode == 4: answers.pop('4')
                response, _, update = case.evaluate(answers, skill)
                self.assertEqual(response.status_code, 400 if mode == 4 else 200)
                if mode == 4: update.assert_not_called()
                else:
                    self.assertEqual(response.json()['score'], 20 * sum(v == 0 for v in answers.values()))
                    self.assertEqual(update.call_args.kwargs['filters']['score'], None)
            finally:
                case.tearDown(); case.doCleanups()
            return
        if skill == 'writing':
            pairs = [('I go campus every morning.', 'I go to campus every morning.'),
                     ('She does works daily.', 'She does work daily.'),
                     ('I can speaks English.', 'I can speak English.'),
                     ('They did cooked dinner.', 'They did cook dinner.'),
                     ('She study daily.', 'She studies daily.')]
            original, correction = pairs[index // 5]
            good = review(original, correction)
            good['criteria_reviews'][1]['explanation'] = 'Use ' + correction + ' to correct ' + original + ' for subject agreement, base auxiliary or destination.'
            good['score'] = 50 + index
            bad = copy.deepcopy(good)
            if mode == 1: bad['criteria_reviews'][1]['evidence_from_student_answer'] = 'Absent quotation.'
            elif mode == 2: bad['criteria_reviews'].pop()
            else: bad['criteria_reviews'][1].update(correction='Travel abroad tomorrow.', improved_example='Travel abroad tomorrow.')
            outputs = [bad, bad] if mode == 4 else [bad, good] if mode in (1, 2, 3) else [good]
            result, trace, calls = await wf.ServiceTests().run_evaluation(outputs, answer=original)
            self.assertIsInstance(result, ValueError if mode == 4 else service.EvaluationResult)
            self.assertEqual(len(calls), 1 if mode == 0 else 2)
            if mode == 4: self.assertFalse(trace['attempts'][-1]['feedback_parsed'])
        else:
            answer = sf.TRANSCRIPT + f' I observe {index + 1} plants in our school garden.'
            good = sf.feedback(scores=(60 + index, 70, 75, 80), answer=answer)
            positive = sf.decision('feedback')
            negative = sf.decision('feedback', ['no_invented_error', 'transcript_faithful', 'praise_supported', 'no_acoustic_claim', 'scores_calibrated'][index // 5], 'UNCERTAIN')
            if mode == 0: outputs = [good, positive]
            elif mode == 1: outputs = [good, negative, good, positive]
            elif mode == 2: outputs = [{**good, 'score': '80'}, good, positive]
            elif mode == 3: outputs = [good, {**positive, 'reason_code': 'UNCERTAIN'}]
            else: outputs = [good, negative] * 2
            client, call = sf.client(outputs)
            with patch.object(service, '_get_client', return_value=client):
                if mode in (3, 4):
                    with self.assertRaises(RuntimeError if mode == 3 else ValueError):
                        await service.evaluate_speaking(sf.TASK['question'], answer, 'B1')
                else:
                    result = await service.evaluate_speaking(sf.TASK['question'], answer, 'B1')
                    self.assertEqual(result.score, (sum(good['score_breakdown'].values()) + 2) // 4)
            self.assertLessEqual(call.await_count, 4)
        self.assertIsNone(evaluation._current.get())


def install_matrix(cls, method, phase):
    # Separate unittest cases (not a count inferred from identical repetitions).
    for skill in ('reading', 'listening', 'writing', 'speaking'):
        for index in ORDER:
            async def test(self, skill=skill, index=index):
                await getattr(self, method)(skill, index)
            setattr(cls, f'test_{phase}_{skill}_{index:02d}', test)


install_matrix(GenerationMatrix, 'run_generation', 'generation')
install_matrix(EvaluationMatrix, 'run_evaluation', 'evaluation')


class BoundaryTests(unittest.TestCase):
    def test_exact_production_inventory_and_reversible_deltas(self):
        import hashlib
        from four_skill_test_support import ROOT, EVIDENCE, CHANGES, before_four_skill
        actual = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                  for part in ('backend/app', 'frontend/src', 'supabase')
                  for p in (ROOT / part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        expected = dict(EVIDENCE['production'])
        expected.update({name: item['new'] for name, item in CHANGES.items()})
        from architecture_repair_test_support import MANIFEST
        expected.update({name:item['new'] for name,item in MANIFEST['changes'].items()})
        expected.update(MANIFEST['added'])
        self.assertEqual(actual, expected)
        for name, item in CHANGES.items():
            self.assertEqual(hashlib.sha256(before_four_skill(name, (ROOT / name).read_bytes())).hexdigest(), item['old'])

    def test_complete_dialogue_cannot_offer_reply_suffix(self):
        source = ('Maya: Why are we visiting the garden today?\n'
                  'Tom: Because the plants need water after several dry days.\n'
                  'Maya: I will bring tools and three bottles of water.\n'
                  'Tom: The gate opens at nine and we can work before classes.\n'
                  'Maya: The shade keeps the soil cool during the morning.\n'
                  'Tom: We can return tomorrow to check the plants together.')
        for separator in ('\n', '\n\n'):
            text = source.replace('\n', separator)
            windows, _, _, _ = candidate_windows(text, _spans(text, 'S'), 3000)
            self.assertTrue(windows)
            self.assertTrue(all(w.start == 0 and w.end == len(text) for w in windows))
            self.assertEqual(select_reading_passage(text, 'B1').text, text)
        orphan = source[source.index('Tom:'):]
        with self.assertRaises(ValueError): select_reading_passage(orphan, 'B1')
        with self.assertRaises(ValueError): select_reading_passage(source * 12, 'B1')
        inconsistent = source.replace('Tom:', 'tom:')
        windows, _, _, _ = candidate_windows(inconsistent, _spans(inconsistent, 'S'), 3000)
        self.assertTrue(windows)
        self.assertTrue(all(w.start == 0 for w in windows))
        from app.services.reading_variety import choose_passage
        with self.assertRaises(ValueError):
            choose_passage(source * 45, 'B1', 'owner', 'material', 'action', [])

    def test_semantic_main_idea_loss_never_fills_with_invalid_candidate(self):
        pool = listening.prepare(lf.candidates(), lf.SCRIPT, 'B1', 'standard')
        for reason in ('MULTIPLE_SUPPORTED_OPTIONS', 'TYPE_MISMATCH', 'KEY_MISMATCH', 'INSUFFICIENT_SUPPORT'):
            rows = [lf.positive(i) for i in range(5)]
            rows[1] = lf.negative(1, reason)
            approved = listening.parse_results({'results': rows}, pool)
            self.assertEqual(len(approved), 4)
            with self.assertRaises(ValueError) as error:
                listening.finalize(approved, lf.SCRIPT, 'B1', 'standard', [])
            self.assertEqual(error.exception.diagnostic_category, 'BLUEPRINT_MISMATCH')

    def test_both_inconsistent_verdict_directions_remain_fail_closed(self):
        valid = sf.decision('feedback')
        for changed in ({'reason_code': 'UNCERTAIN'}, {'corrections_real': False}):
            with self.assertRaises(speaking.FeedbackVerifierUnavailable) as error:
                speaking.verdict({**valid, **changed}, speaking.FEEDBACK_CHECKS)
            self.assertEqual(error.exception.category, 'FEEDBACK_VERIFIER_VERDICT_INVALID')

    def test_request_context_failure_isolation(self):
        first = {'stages': []}; second = {'stages': []}
        token = evaluation._current.set(first)
        try:
            evaluation.observe(category='FEEDBACK_VERIFIER_VERDICT_INVALID')
            inner = evaluation._current.set(second)
            try: self.assertNotIn('category', evaluation._current.get())
            finally: evaluation._current.reset(inner)
            self.assertEqual(evaluation._current.get()['category'], 'FEEDBACK_VERIFIER_VERDICT_INVALID')
        finally: evaluation._current.reset(token)
        self.assertIsNone(evaluation._current.get())


if __name__ == '__main__': unittest.main()
