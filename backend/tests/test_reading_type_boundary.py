"""Invented semantic verdict fixtures and exact structural source cleanup."""
import copy
import json
import unittest
from app.services import reading_semantics as semantic
from app.services.reading_passage import select_reading_passage, _spans, resolve_reading_row
from app.services.reading_suitability import boundary_artifact, candidate_windows, SPEAKER
from app.services import semantic_review_contract as review
from app.services.exercise_design import select_candidates, LEVELS
from test_reading_semantic_verifier import pending, verdict
from test_reading_reason_contract import schema_accepts

DIALOGUE='\n'.join([
 'Ada: I wake early and exercise before breakfast every morning.',
 'Ben: I prepare breakfast because I need energy before our morning class.',
 'Ada: My statistics class starts at one o\u2019clock in Room 6.',
 'Ben: I usually work on my assignment in the afternoon.',
 'Ada: Finishing early makes dinner with friends possible this evening.',
 'Ben: I will meet you for dinner after completing my assignment.',
 'Ada: The quiet library is a good place for studying mathematics.',
 'Ben: I arrive at six thirty and read Chapter 6 before the evening discussion.',
])

class TypeCompatibilityTests(unittest.TestCase):
    def test_explicit_fact_cannot_fill_main_idea_even_with_correct_answer_why(self):
        p=pending('main_idea','What do Sarah and Kevin plan to do later?','Have dinner together',DIALOGUE)
        row=verdict(0,'main_idea');row['type_compatible']=False
        self.assertTrue(schema_accepts(semantic.response_format([p])['json_schema']['schema'],{'results':[row]}))
        self.assertEqual(semantic.parse_results({'results':[row]},[p]),[])
        self.assertEqual(p.question.question_type,'main_idea') # No relabel/repaired key.
        self.assertIsNone(p.question.review_metadata)

    def test_primary_semantic_types_with_independent_invented_verdicts(self):
        cases=[('detail','What do the speakers plan to do later?','Have dinner together'),
               ('main_idea','Which description captures the subjects discussed across the conversation?','Daily routines and plans'),
               ('vocabulary','What does quiet describe here?','Little noise'),
               ('cause_effect','Why does Ben prepare breakfast?','He needs energy before class'),
               ('inference','What can be concluded about Ben\u2019s approach to studying?','He sets aside time for preparation')]
        for kind,question,answer in cases:
            p=pending(kind,question,answer,DIALOGUE)
            self.assertEqual(semantic.parse_results({'results':[verdict(0,kind)]},[p]),[p.question])
        self.assertIn('A slot/label is not evidence',semantic.TYPE_INSTRUCTIONS)
        self.assertIn('Judge meaning, not question keywords',semantic.TYPE_INSTRUCTIONS)

    def test_false_type_replaced_from_pool_preserving_complete_b1_blueprint(self):
        questions=['At which hour does the statistics lesson begin?',
                   'Which description captures the subjects discussed across the conversation?',
                   'How is quiet understood in the library sentence?',
                   'Why does Ben prepare breakfast before class?',
                   'What can be concluded about the learner\u2019s study habits?']
        pool=[pending(k,q,k+' answer',DIALOGUE) for k,q in zip(LEVELS['B1'][1],questions)]
        pool.insert(1,pending('main_idea','What do they plan to do later?','Have dinner together',DIALOGUE))
        rows=[verdict(i,p.question.question_type) for i,p in enumerate(pool)];rows[1]['type_compatible']=False
        approved=semantic.parse_results({'results':rows},pool)
        selected=select_candidates(approved,'B1',[])
        self.assertEqual([q.question_type for q in selected],list(LEVELS['B1'][1]))
        self.assertNotIn(pool[1].question,selected)
        without_main=[q for q in approved if q.question_type!='main_idea']
        self.assertIsNone(select_candidates(without_main,'B1',[]))

    def test_missing_or_nonboolean_compatibility_fails_closed(self):
        p=pending('detail','What happens?','An event',DIALOGUE)
        for value in (None,1,'true',[],{}):
            row=verdict(0,'detail');row['type_compatible']=value
            with self.assertRaises(ValueError) as error:semantic.parse_results({'results':[row]},[p])
            self.assertEqual(error.exception.verifier_reason,'VERIFIER_INVALID_TYPE_COMPATIBILITY')
        row=verdict(0,'detail');del row['type_compatible']
        with self.assertRaises(ValueError):semantic.parse_results({'results':[row]},[p])

class BoundaryCleanupTests(unittest.TestCase):
    def test_confirmed_shape_excludes_units_retains_exact_dialogue_and_numbers(self):
        source='is the source text for listening practice.\n'+DIALOGUE+'\n6.'
        chosen=select_reading_passage(source,'B1',action_id='same',material_id='fixture')
        self.assertEqual(chosen.text,DIALOGUE)
        self.assertEqual(source[chosen.start:chosen.end],chosen.text)
        self.assertTrue(SPEAKER.match(chosen.text))
        self.assertIn('Room 6',chosen.text);self.assertIn('at six thirty',chosen.text);self.assertIn('Chapter 6',chosen.text)
        self.assertEqual(chosen,select_reading_passage(source,'B1',action_id='same',material_id='fixture'))

    def test_source_classification_is_whole_unit_and_contextual(self):
        for text in ('Ada: This is the source text for listening practice.','Ada: I enter Room 6.','Chapter 6 explains the topic.','The value is 6.'):
            units=_spans(text+'\n'+DIALOGUE,'S',max_units=12000)
            self.assertIsNone(boundary_artifact(units,0))
        units=_spans('The value is\n6.','S',max_units=12000)
        self.assertIsNone(boundary_artifact(units,1)) # Incomplete preceding clause, not safe to drop its value.

    def test_orphan_start_and_incomplete_end_never_fabricated(self):
        source='arrive before breakfast.\n'+DIALOGUE+'\nAda: I will prepare'
        chosen=select_reading_passage(source,'B1',action_id='fixture')
        self.assertEqual(chosen.text,DIALOGUE)
        self.assertEqual(source[chosen.start:chosen.end],chosen.text)

    def test_catalog_reference_and_review_provenance_match_cleaned_display(self):
        source='is the source text for listening practice.\n'+DIALOGUE+'\n6.'
        chosen=select_reading_passage(source,'B1',action_id='fixture')
        for unit in chosen.catalog:self.assertEqual(chosen.text[unit['start']:unit['end']],unit['text'])
        resolved=resolve_reading_row({'question_type':'detail','evidence':{'evidence_ids':['R1']}},chosen,source,semantic_scope=True)
        quote=resolved['evidence']['source_quote'];self.assertIn(quote,chosen.text)
        p=pending('detail','When does Ada exercise?','Before breakfast',quote)
        wire=verdict(0,'detail')
        meta=review.metadata(p.question,wire['correct_answer_explanation'],wire['option_assessments'],review.provenance(chosen.text,quote,'detail'))
        review.stored(meta,chosen.text,0)
        self.assertEqual(review.student_review(meta,chosen.text,0,1)['evidence'],quote)

if __name__=='__main__':unittest.main()
