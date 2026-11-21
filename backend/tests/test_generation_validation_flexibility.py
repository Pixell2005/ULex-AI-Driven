"""Synthetic regression oracles, never a claim about historical private output."""
import copy
import json
import unittest

from app.services import reading_native, listening_native, writing_pdf, speaking_pdf
from app.services import semantic_review_contract as review
from app.services.generation_format import exact_evidence, unnumbered_requirements
from test_reading_native_pdf import Harness as ReadingHarness
from test_listening_native_pdf import Harness as ListeningHarness
from test_writing_native_pdf import CANDIDATE as WRITING, IDENT, PDF, route
from speaking_native_test_support import Harness as SpeakingHarness


class FormatRegressionTests(unittest.TestCase):
    def test_evidence_normalization_never_repairs_semantics_or_missing_tokens(self):
        passage = 'Maya did not buy 12 red flowers.\nShe took a bus home.'
        for quote in ('Maya did buy 12 red flowers.', 'Maya did not buy 13 red flowers.',
                      'Maya did not buy 12 blue flowers.', 'Maya did not buy flowers.',
                      'Maya did not buy 12 red flowers She took a bus home.',
                      'maya did not buy 12 red flowers.', 'Maya did not buy 12 red flowers…'):
            with self.subTest(quote=quote):
                self.assertEqual(exact_evidence(passage, quote), quote)
                self.assertNotIn(exact_evidence(passage, quote), passage)
        self.assertEqual(exact_evidence(passage, 'flowers. She'), 'flowers.\nShe')
        self.assertEqual(unnumbered_requirements(['2. Explain the source.']), ['2. Explain the source.'])
        self.assertEqual(unnumbered_requirements(['1.5 litres is the amount.']), ['1.5 litres is the amount.'])

    def test_missing_evidence_and_unsupported_keyword_output_remain_rejected(self):
        for Harness in (ReadingHarness, ListeningHarness):
            for mode in ('missing', 'unsupported', 'uncertain'):
                with self.subTest(skill=Harness.__module__, mode=mode), Harness('C2') as h:
                    h.data['objective'] = 'Explain the main idea because clues suggest its meaning.'
                    if mode == 'missing': h.data['questions'][0]['evidence'] = 'Invented absent fact.'
                    else: h.decision['verdict'] = 'UNSUPPORTED' if mode == 'unsupported' else 'UNCERTAIN'
                    self.assertEqual(h.generate().status_code, 422)
                    self.assertIsNone(h.row)
                    if Harness is ReadingHarness:
                        self.assertEqual(len(h.calls), 1 if mode == 'missing' else 2)
                        continue
                    self.assertLessEqual(len(h.calls), 4)
                    retry = json.loads(h.calls[2 if mode != 'missing' else 1]['input'][0]['content'][1]['text'])
                    self.assertEqual(retry['previous_rejection']['code'],
                        'VERIFIER_REJECTED' if mode != 'missing' else
                        'EVIDENCE_NOT_IN_SCRIPT')
                    self.assertNotIn('Invented', json.dumps(retry['previous_rejection']))

    def test_all_answer_positions_keep_keys_reviews_and_grading_aligned(self):
        for Harness in (ReadingHarness, ListeningHarness):
            for key in range(4):
                with self.subTest(skill=Harness.__module__, key=key), Harness() as h:
                    for i, q in enumerate(h.data['questions']):
                        q['options'][0], q['options'][key] = q['options'][key], q['options'][0]
                        q['correct_index'] = key
                        if Harness is ReadingHarness:
                            options = h.decision['questions'][i]['option_assessments']
                            options[0], options[key] = options[key], options[0]
                            for j, o in enumerate(options): o['option_index'] = j
                        else:
                            options = q['option_explanations']
                            options[0], options[key] = options[key], options[0]
                    self.assertEqual(h.generate().status_code, 200)
                    if Harness is ListeningHarness: self.assertEqual(h.prepare().status_code, 200)
                    # Harness index is an offset from each canonical saved key.
                    response = h.evaluate(index=0)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()['score'], 100)
                    self.assertEqual(len(h.calls), 2)

    def test_supported_reading_paraphrase_without_type_keywords(self):
        with ReadingHarness('C2') as h:
            for q, r in zip(h.data['questions'], h.decision['questions']):
                if q['type'] == 'implication':
                    # Synthetic plant passage: this is cautious interpretation,
                    # without suggest/infer/clue/may/likely.
                    r['correct_answer_explanation'] = 'Without adequate light, a plant would struggle to produce its food.'
            response = h.generate()
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(h.calls), 2)

    def test_inference_explanation_can_distinguish_stated_fact_from_inference(self):
        with ReadingHarness('B1') as h:
            r = next(r for q, r in zip(h.data['questions'], h.decision['questions']) if q['type'] == 'inference')
            r['correct_answer_explanation'] = 'The passage says leaves make food; this suggests growth depends on adequate light.'
            self.assertEqual(h.generate().status_code, 200)
            self.assertEqual(len(h.calls), 2)

    def test_whitespace_only_evidence_is_canonicalized_before_verification(self):
        for Harness, visible in ((ReadingHarness, 'passage'), (ListeningHarness, 'script')):
            with self.subTest(skill=visible), Harness('B1') as h:
                h.data[visible] = h.data[visible].replace('water and', 'water\nand')
                h.data['questions'][0]['evidence'] = 'Plants need water and sunlight to grow.'
                response = h.generate()
                self.assertEqual(response.status_code, 200)
                packet = json.loads(h.calls[1]['input'][0]['content'][1]['text'])
                candidate = packet['candidate']
                self.assertIn(candidate['questions'][0]['evidence'], candidate[visible])
                self.assertIn('\n', candidate['questions'][0]['evidence'])
                self.assertEqual(len(h.calls), 2)

    def test_decimal_quantity_is_not_list_numbering(self):
        value = copy.deepcopy(WRITING)
        value['requirements'] = ['1.5 litres is the stated amount; explain its role using the context.']
        # Structural admission only: the real semantic verifier must still judge
        # whether the PDF actually supports this quantity.
        self.assertIn('1.5 litres', writing_pdf.candidate(value, PDF, 'B1', IDENT)['requirements'][0]['text'])
        with SpeakingHarness() as h:
            h.candidate['requirements'] = value['requirements']
            snapshot = speaking_pdf.candidate(h.candidate, h.pdf, 'B1',
                {'owner_id': IDENT['owner_id'], 'material_id': IDENT['material_id'], 'action_id': IDENT['action_id']})
            self.assertIn('1.5 litres', snapshot['requirements'][0]['text'])

    def test_sequential_list_markup_is_removed_before_mandatory_verifier(self):
        value = copy.deepcopy(WRITING)
        value['requirements'] = ['1. ' + text for text in value['requirements']]
        response, trace, calls, saved, downloads = route(candidate=value)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(calls), 2)
        packet = json.loads(calls[1]['input'][0]['content'][1]['text'])
        self.assertFalse(packet['student_visible_task']['requirements'][0]['text'].startswith('1. '))
        with SpeakingHarness() as h:
            h.candidate['requirements'] = [f'{i+1}) {text}' for i, text in enumerate(h.candidate['requirements'])]
            self.assertEqual(h.generate().status_code, 200)
            self.assertEqual(len(h.calls), 2)


if __name__ == '__main__':
    unittest.main()
