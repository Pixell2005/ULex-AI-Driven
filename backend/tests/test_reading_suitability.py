"""Invented text only; deterministic selection with no provider calls."""
import asyncio
import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from app.core import generation_diagnostics as diag
from app.services.reading_passage import select_reading_passage, _spans
from app.services.reading_suitability import candidate_windows, task_question, select_reading_source
from app.services.reading_contract import validate_candidate
from app.services.openai_service import generate_exercise
from test_reading_server_passage import local_output

PROSE=('Maya visits the community garden every morning. She carries a blue bag with tools. '
       'The neighbors planted flowers beside the path because the ground was empty. '
       'Rain helps the flowers grow, so Maya waters them only on dry days. '
       'The garden is quiet, and she enjoys the calm before classes begin. '
       'Her friends arrive later to share the work and talk about their plans.')
TASK=('Writing Practice Topic: My Typical Weekday\nWrite 100–120 words about your day.\n'
      'Include your morning activities and your evening activities.\nSelf-Check List\n'
      '[ ] Did I use complete sentences?\nDid I check my grammar?\nUnit Summary\n'
      'Use the present simple to complete the exercise.\n')


class SuitabilityTests(unittest.TestCase):
    def select(self, text, action='fixed'):
        trace=diag.Trace();token=diag._current.set(trace)
        try:result=select_reading_passage(text,'B1',action_id=action,material_id='fixture')
        finally:diag._current.reset(token)
        return result,trace.data['passage_selection']

    def test_task_checklist_and_prose_elsewhere(self):
        text=TASK+'\nReading Text\n'+PROSE
        for action in ('first','second','third'):
            result,meta=self.select(text,action)
            self.assertIn(result.text,PROSE)
            self.assertNotIn('Writing Practice',result.text)
            self.assertTrue(meta['selected_passage_suitable'])
            self.assertGreater(meta['suitable_window_count'],1)
            self.assertEqual(meta['blueprint_support_bucket'],'STRONG')
            self.assertEqual(result.text,text[result.start:result.end])

    def test_only_tasks_fail_before_provider_and_client_setup(self):
        with patch('app.services.openai_service._get_client',side_effect=AssertionError('No provider setup')) as client:
            with self.assertRaises(ValueError) as caught:
                asyncio.run(generate_exercise(TASK,'B1','reading'))
            self.assertEqual(caught.exception.diagnostic_category,'READING_PASSAGE_NOT_SUITABLE')
            client.assert_not_called()
        with self.assertRaises(ValueError):select_reading_source(TASK,'owner','material','action')

    def test_natural_imperatives_not_a_blacklist(self):
        text=('The park has a shaded path beside the lake. Take a deep breath and enjoy the view. '
              'Keep a little distance from the nesting birds. Visitors usually watch quietly because the birds are shy.')
        result,meta=self.select(text)
        self.assertEqual(result.text,text)
        self.assertTrue(meta['selected_passage_suitable'])

    def test_metadata_and_task_second_person_not_reading_fallback(self):
        for text in ('Unit Summary\nYou learned to use the present simple.\nThis grammar describes routines.\n',
                     'Writing Practice\nDescribe your morning and your evening in this activity.\n',
                     'Include your morning activities and your evening activities.',
                     TASK+'A learner uses a pencil.\n'):
            with self.subTest(shape=text),self.assertRaises(ValueError) as caught:
                select_reading_passage(text,'B1')
            self.assertEqual(caught.exception.diagnostic_category,'READING_PASSAGE_NOT_SUITABLE')

    def test_dialogue_continuity(self):
        text=('Lena: The library opens at nine today.\nKai: I will bring the books we borrowed.\n'
              'Lena: Please keep them dry because it is raining.\nKai: My bag has a waterproof cover.')
        result,meta=self.select(text)
        self.assertEqual(result.text,text)
        self.assertEqual(meta['content_type'],'DIALOGUE')

    def test_read_directions_separable_and_mixed_headings(self):
        for prefix in ('Read the text and answer the questions.\n',
                       'Unit 4\nDaily Life\n- Topic: routine\nRead the text and answer the questions.\n'):
            result,_=self.select(prefix+PROSE)
            self.assertIn(result.text,PROSE)
            self.assertNotIn('Read the text',result.text)
        # Actual reading content inside a Writing section can be separated.
        result,_=self.select('Writing Practice\nWrite a paragraph after this example.\n'+PROSE)
        self.assertIn(result.text,PROSE)

    def test_all_region_suitability_precedes_action_variety_and_bounds(self):
        text=(TASK*70)+'\n'+PROSE*10
        for action in ('one','two','three'):
            region=select_reading_source(text,'owner','material',action)
            result,_=self.select(region,action)
            self.assertIn(result.text,PROSE*10)
            self.assertLessEqual(len(result.text),3000)
            self.assertLessEqual(len(region),12000)
        units=_spans(PROSE*100,'S',max_units=12000)
        _,count,_,_=candidate_windows((PROSE*100)[:12000],units,3000)
        self.assertLessEqual(count,256)

    def test_task_question_guard_is_contextual(self):
        bad=('What should you include in your writing about your typical weekday?',
             'What must the student write in the assignment?',
             'What should you check before submission?')
        good=('What did Maya write in her letter?',
              'What should Maya include in her bag for the trip?',
              'Why should visitors keep their distance from the birds?')
        for text in bad:
            self.assertTrue(task_question(text))
            row=local_output([0])['questions'][0];row['question']=text
            with self.assertRaises(ValueError) as caught:validate_candidate(row,'standard')
            self.assertEqual(caught.exception.diagnostic_category,'READING_TASK_INSTRUCTION_QUESTION')
        for text in good:self.assertFalse(task_question(text))

    def test_metadata_privacy_allowlist_and_harmless_failures(self):
        trace=diag.Trace();token=diag._current.set(trace)
        try:
            diag.passage_selection(candidate_window_count=99999,passage_text='PRIVATE_CANARY',
                                   selected_window_score_bucket='PRIVATE_CANARY',
                                   passage_rejection_reason_counts={'PRIVATE_CANARY':3,'LOW_SCORE':2})
            encoded=json.dumps(trace.data)
            self.assertNotIn('PRIVATE_CANARY',encoded)
            self.assertEqual(trace.data['passage_selection']['candidate_window_count'],4096)
            with patch.object(diag,'_current') as context:
                context.get.side_effect=OSError('PRIVATE_CANARY')
                diag.passage_selection(selected_passage_suitable=True)
        finally:diag._current.reset(token)

    def test_semantic_and_reference_contract_files_unchanged(self):
        root=Path(__file__).resolve().parents[2]
        baseline=json.loads((root/'docs/reading-passage-suitability-baseline.json').read_text())
        for name in ('reading_semantics.py','reading_reason_contract.py','reading_reference_contract.py','exercise_design.py'):
            key='backend/app/services/'+name
            if name in ('reading_semantics.py','exercise_design.py'):
                from generation_test_support import assert_review_function_preservation
                assert_review_function_preservation(self,root,key)
            else:self.assertEqual(hashlib.sha256((root/key).read_bytes()).hexdigest(),baseline['hashes'][key])


if __name__=='__main__':unittest.main()
