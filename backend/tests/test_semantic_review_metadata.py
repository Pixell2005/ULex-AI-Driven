"""Invented grounded WHY fixtures; no provider or live database requests."""
import copy
import hashlib
import unittest
from types import SimpleNamespace as NS
from app.services import semantic_review_contract as contract
from app.services.learning_review import objective_review
from app.services import reading_semantics as semantic
from test_reading_semantic_verifier import pending, verdict

PASSAGE = 'Sarah wakes early, exercises, eats breakfast and prepares for class. Sarah has a statistics class at one o’clock. If Kevin finishes his assignment early, he will meet Sarah for dinner. Kevin often misses breakfast.'
FIXTURES = [
 ('detail', 'Which class does Sarah have this afternoon?', ['Statistics class','History class','Biology class','Art class'],
  'Sarah has a statistics class at one o’clock. This identifies the class she has in the afternoon.',
  ['Statistics is the class Sarah names for one o’clock.','History is not identified as Sarah’s afternoon class.','Biology is not the class Sarah names for the afternoon.','Art is not identified as her class at one o’clock.']),
 ('main_idea', 'What is the main idea of Sarah’s routine?', ['Morning routines','Exercise habits','Evening activities','All students’ lives'],
  'Sarah discusses waking, exercise, breakfast and preparing for class. Together these details describe her overall morning routine.',
  ['Morning routines covers the several activities Sarah describes.','Exercise is mentioned but is only one detail, too narrow for the whole routine.','Evening activities does not summarize the morning activities described.','All students’ lives is broader than this account of Sarah’s routine.']),
 ('vocabulary', 'What does “statistics” mean in this context?', ['A school subject','A morning meal','A sports activity','A meeting place'],
  'Statistics appears in the phrase “statistics class”. In this context it names a school subject.',
  ['A school subject fits how statistics is used in the phrase statistics class.','A morning meal does not fit statistics as the name of a class.','A sports activity does not fit the word’s use as a school subject here.','A meeting place does not fit how the sentence uses statistics.']),
 ('cause_effect', 'What will Kevin do if he finishes early?', ['Meet Sarah for dinner','Go to bed early','Attend a history class','Skip his assignment'],
  'If Kevin finishes his assignment early, he will meet Sarah for dinner. Finishing early is the condition for their dinner plan.',
  ['Meeting Sarah for dinner is the outcome linked to finishing early.','The conversation does not connect finishing early with going to bed.','A history class is not the outcome linked to finishing the assignment.','Skipping the assignment is not the stated result of finishing it early.']),
 ('inference', 'What can be inferred about Kevin’s breakfast routine?', ['Breakfast is not a priority','He is always hungry','He never eats anything','He dislikes Sarah'],
  'Kevin often misses breakfast. This suggests that breakfast is not a high priority in his routine.',
  ['Often missing breakfast suggests it has a low priority in his routine.','Nothing in this account suggests that Kevin is always hungry.','Missing breakfast often does not mean that Kevin never eats anything.','The breakfast habit provides no clue about Kevin’s feelings toward Sarah.']),
]


def rich(kind, key=0):
    f=next(f for f in FIXTURES if f[0]==kind)
    statuses=['SUPPORTED','NOT_SUPPORTED','NOT_SUPPORTED','TOO_BROAD']
    if kind=='main_idea':statuses[1]='PARTIAL_OR_TOO_NARROW'
    if kind=='vocabulary':statuses[1:]=['WRONG_CONTEXTUAL_SENSE']*3
    if kind=='inference':statuses[1]='UNSUPPORTED_INFERENCE'
    q=NS(question_type=kind,correct_index=key)
    options=[{'option_index':i,'assessment':statuses[i],'explanation':f[4][i]} for i in range(4)]
    # Full bounded fixture is exact; production local spans come from Pending.context.
    return contract.metadata(q,f[3],options,contract.provenance(PASSAGE,PASSAGE,kind))


class SemanticReviewTests(unittest.TestCase):
    def rows(self, kind):
        f=next(f for f in FIXTURES if f[0]==kind)
        return [{'question_index':0,'question_text':f[1],'options':f[2],'correct_index':0,'reading_passage':PASSAGE,'review_metadata':rich(kind)}]

    def test_all_b1_types_true_why_for_correct_and_every_selected_distractor(self):
        for kind,*_ in FIXTURES:
            results=[]
            for selected in range(4):
                review=objective_review(self.rows(kind),{'0':selected},'reading');q=review['question_reviews'][0]
                self.assertFalse(q['legacy_review']);self.assertEqual(q['question_type'],kind)
                self.assertEqual(q['explanation'],rich(kind)['correct_explanation'])
                self.assertEqual(q['selected_explanation'],None if selected==0 else rich(kind)['options'][selected]['explanation'])
                self.assertNotIn('Compare',q['explanation']);self.assertNotIn('correct_index',str(review));self.assertNotIn('assessment',str(review));self.assertNotIn('passage_sha256',str(review))
                if q['evidence']:self.assertIn(q['evidence'],PASSAGE)
                results.append(q['selected_explanation'])
            self.assertEqual(len(set(results[1:])),3)

    def test_main_idea_narrow_detail_inference_caution_and_contextual_vocabulary(self):
        self.assertIn('one detail',rich('main_idea')['options'][1]['explanation'])
        self.assertIn('suggests',rich('inference')['correct_explanation'])
        self.assertIn('in this context',rich('vocabulary')['correct_explanation'].lower())
        self.assertIn('condition',rich('cause_effect')['correct_explanation'])

    def test_malformed_metadata_fails_closed_without_legacy_fabrication(self):
        mutations=[lambda m:m.pop('correct_explanation'),lambda m:m.update(correct_explanation=''),lambda m:m.update(correct_explanation='x'*241),
            lambda m:m['options'].pop(),lambda m:m['options'].append(m['options'][0]),lambda m:m['options'][1].update(option_index=0),
            lambda m:m['options'][1].pop('option_index'),lambda m:m['options'][1].update(assessment='UNKNOWN'),lambda m:m['options'][0].update(assessment='NOT_SUPPORTED'),
            lambda m:m['options'][1].update(assessment='SUPPORTED'),lambda m:m['options'][1].update(explanation=''),lambda m:m.update(question_type='unknown'),
            lambda m:m['options'][1].update(assessment='WRONG_CONTEXTUAL_SENSE'),lambda m:m.update(version=True),lambda m:m['evidence'].update(start=-1),
            lambda m:m['evidence'].update(passage_sha256='0'*64),lambda m:m.update(correct_explanation='Compare the answer with the passage.'),
            lambda m:m.update(correct_explanation='The correct choice is Statistics class; you chose History class.'),lambda m:m.update(correct_explanation='The stored answer uses evidence ID R1 and correct_index.'),
            lambda m:m.update(scratchpad='hidden analysis')]
        for mutate in mutations:
            rows=self.rows('detail');mutate(rows[0]['review_metadata'])
            with self.subTest(mutate=mutate),self.assertRaises(RuntimeError):objective_review(rows,{'0':1},'reading')

    def test_legacy_null_preserves_limited_review_and_listening_unchanged(self):
        rows=self.rows('detail');rows[0]['review_metadata']=None
        self.assertTrue(objective_review(rows,{'0':1},'reading')['question_reviews'][0]['legacy_review'])
        self.assertNotIn('legacy_review',objective_review(rows,{'0':1},'listening')['question_reviews'][0])

    def test_metadata_cannot_override_unique_key_veto_or_negative_verdict(self):
        p=pending('detail','What happened?','John did not buy books.','John did buy books.')
        wire=verdict(0,'detail');wire.update(correct_answer_explanation=rich('detail')['correct_explanation'],option_assessments=rich('detail')['options'])
        self.assertEqual(semantic.parse_results({'results':[wire]},[p]),[])
        p=pending('detail','What class?','Statistics class',PASSAGE)
        for key,unique in [(1,True),(0,False)]:
            wire=verdict(0,'detail');wire.update(supported_option_index=key,unique_answer=unique)
            self.assertEqual(semantic.parse_results({'results':[wire]},[p]),[])
        self.assertEqual(semantic.parse_results({'results':[verdict(0,'detail',False)]},[p]),[])

    def test_verifier_rejects_malformed_new_fields_before_selection(self):
        p=pending('detail','Which class?','Statistics class',PASSAGE)
        for field,value in [('correct_answer_explanation',None),('correct_answer_explanation','Compare the answer with the passage.'),('option_assessments',[]),('option_assessments',None)]:
            wire=verdict(0,'detail');wire[field]=value
            self.assertEqual(semantic.parse_results({'results':[wire]},[p]),[])
            self.assertIsNone(p.question.review_metadata)

    def test_exact_context_provenance_detects_passage_change_and_extra_fields(self):
        meta=rich('detail')
        with self.assertRaises(contract.ReviewContractError):contract.stored(meta,PASSAGE+' More.',0)
        meta['options'][1]['provider_body']='private'
        with self.assertRaises(contract.ReviewContractError):contract.stored(meta,PASSAGE,0)

    def test_type_aware_status_still_enforced_without_lexical_style_gate(self):
        for kind in ('main_idea','vocabulary','cause_effect','inference'):
            meta=rich(kind)
            meta['correct_explanation']='The speakers discuss waking up, exercising, breakfast and preparing for class.'
            contract.stored(meta,PASSAGE,0) # Structural acceptance only, not semantic accuracy.
        meta=rich('detail');meta['options'][1]['assessment']='PARTIAL_OR_TOO_NARROW'
        with self.assertRaises(contract.ReviewContractError):contract.stored(meta,PASSAGE,0)

    def test_generic_circular_and_hidden_reasoning_are_rejected(self):
        for text in ['Statistics is correct because Statistics is correct.', 'Internal analysis: first I should consider which option is supported.', 'Step 1: think about the passage before picking the answer.']:
            with self.assertRaises(contract.ReviewContractError):contract.explanation(text,240,'SEMANTIC_REVIEW_MISSING_EXPLANATION')

    def test_normal_observability_contains_counts_only(self):
        import json
        from app.core import generation_diagnostics as diag
        token=diag._current.set(diag.Trace())
        try:
            p=pending('detail','Which class?','Statistics class',PASSAGE)
            semantic.parse_results({'results':[verdict(0,'detail')]},[p])
            trace=diag._current.get().data;record=trace['semantic_verifier']
            self.assertTrue(record['semantic_review_metadata_expected']);self.assertEqual(record['semantic_review_metadata_valid_count'],1)
            self.assertNotIn('Statistics',json.dumps(trace));self.assertNotIn('correct_answer_explanation',json.dumps(trace))
        finally:diag._current.reset(token)


if __name__=='__main__':unittest.main()


class RichReviewRouteTests(unittest.TestCase):
    def setUp(self):
        from test_phase16f2_review import RouteTests
        self.fixture=RouteTests();self.fixture.setUp();self.client=self.fixture.client
        self.addCleanup(self.fixture.doCleanups)
    def tearDown(self):self.fixture.tearDown()
    def test_completed_owner_receives_whitelisted_selected_why(self):
        from unittest.mock import patch
        from test_phase16_security import SESSION
        rows=SemanticReviewTests().rows('detail')
        with patch('app.routes.evaluate.supabase_get_one',return_value={**self.fixture.session(0,'reading',feedback='Saved'),'answers':{'0':1}}),patch('app.routes.evaluate.supabase_select',return_value=rows):
            response=self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code,200)
        body=response.text
        self.assertIn(rich('detail')['correct_explanation'],body)
        for field in ('correct_index','review_metadata','assessment','passage_sha256','reason_code','SUPPORTED'):self.assertNotIn(field,body)
    def test_incomplete_wrong_owner_nonstudent_denied_before_metadata_query(self):
        from unittest.mock import patch
        from test_phase16_security import SESSION,OTHER,ACTIVE
        cases=[(self.fixture.session(None,'reading'),ACTIVE,409),(dict(self.fixture.session(0,'reading'),student_id=OTHER),ACTIVE,403),(self.fixture.session(0,'reading'),{**ACTIVE,'role':'teacher'},403)]
        for row,profile,status in cases:
            with patch('app.core.authorization.supabase_get_one',return_value=profile),patch('app.routes.evaluate.supabase_get_one',return_value=row),patch('app.routes.evaluate.supabase_select') as query:
                response=self.client.get(f'/api/ai/review/{SESSION}')
            self.assertEqual(response.status_code,status);query.assert_not_called();self.assertNotIn('correct_explanation',response.text)
    def test_corrupt_rich_metadata_does_not_downgrade_to_generic_review(self):
        from unittest.mock import patch
        from test_phase16_security import SESSION
        rows=SemanticReviewTests().rows('detail');rows[0]['review_metadata']={}
        with patch('app.routes.evaluate.supabase_get_one',return_value={**self.fixture.session(0,'reading'),'answers':{'0':1}}),patch('app.routes.evaluate.supabase_select',return_value=rows):response=self.client.get(f'/api/ai/review/{SESSION}')
        self.assertEqual(response.status_code,502);self.assertNotIn('correct_answer',response.text)


class RichGenerationRouteTests(unittest.TestCase):
    def setUp(self):
        from test_critical_reliability import GenerationRouteTests
        self.fixture=GenerationRouteTests();self.fixture.setUp();self.client=self.fixture.client
        self.addCleanup(self.fixture.doCleanups)
    def tearDown(self):self.fixture.tearDown()
    def test_generation_keeps_metadata_server_side_in_atomic_rpc_only(self):
        response=self.client.post('/api/ai/exercise',json=self.fixture.body)
        self.assertEqual(response.status_code,200)
        for field in ('review_metadata','correct_explanation','option_assessments','assessment','correct_index','passage_sha256'):self.assertNotIn(field,response.text)
        questions=self.fixture.rpc.call_args.args[1]['p_questions']
        self.assertEqual(len(questions),5)
        for q in questions:contract.stored(q['review_metadata'],self.fixture.ai.return_value.passage,q['correct_index'])
    def test_missing_metadata_never_reaches_persistence_or_fake_review(self):
        self.fixture.ai.return_value.questions[-1].review_metadata=None
        response=self.client.post('/api/ai/exercise',json=self.fixture.body)
        self.assertEqual(response.status_code,502)
        self.assertEqual([c.args[0] for c in self.fixture.rpc.call_args_list],['recover_generated_practice'])
        self.assertNotIn('correct_answer',response.text)
