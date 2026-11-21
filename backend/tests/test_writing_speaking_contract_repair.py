"""Current production safety/selection boundaries; synthetic data, mocked providers.

Replaces unsafe acceptance expectations after actual parser reproduction proved
that null-operation corrections could fabricate facts and survive stored_review.
No preservation adapter substitutes for the application in these tests.
"""
import copy
import json
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
from app.services import learning_review as review, writing_corrections as operations
from app.services import speaking_task as task, speaking_generation as generation
from app.core import generation_diagnostics as diagnostics
from test_phase16f2_review import feedback, ANSWER
from test_writing_operations import case, parse
from test_speaking_s3 import decision, client
import test_writing_diagnostics as writing_harness

UNSAFE = [
    ('person', 'I visit Anna.', 'I visit Maria.'),
    ('place', 'I visit Manado.', 'I visit Jakarta.'),
    ('activity', 'I study English.', 'I play football.'),
    ('experience', 'I study English.', 'I won a language competition.'),
    ('time', 'I study at 7 AM.', 'I study at 7 PM.'),
    ('negation', "I don't study English.", 'I study English.'),
    ('relationship', 'Anna helps Maria.', 'Maria helps Anna.'),
    ('detail', 'I study English.', 'I study English with my uncle.'),
    ('grammar', 'I can speak English.', 'I can speaks English.'),
    ('unrelated', 'I study English.', 'I study English daily.'),
]


def null_issue(answer, corrected, criterion='content'):
    data=feedback();data['improved_version']=None
    for row in data['criteria_reviews']:
        row.update(issue=None,evidence_from_student_answer=None,correction=None,
                   improved_example=None,correction_operation=None)
    row=next(r for r in data['criteria_reviews'] if r['criterion']==criterion)
    row.update(issue='A claimed weakness.',evidence_from_student_answer=answer,
               correction=corrected,improved_example=corrected,
               explanation='Keep learning.',correction_operation=None)
    return data


class WritingSafetyTests(unittest.TestCase):
    def test_all_four_criteria_reject_null_corrections(self):
        for criterion in review.CRITERIA:
            for _,answer,corrected in UNSAFE:
                with self.subTest(criterion=criterion,answer=answer):
                    with self.assertRaises(operations.InvalidOperation):
                        parse(null_issue(answer,corrected,criterion),answer)

    def test_unrelated_explanation_and_example_require_operation_proof(self):
        for field,value in [('explanation','Keep learning.'),('improved_example','Bananas grow in gardens.')]:
            data=case();data['criteria_reviews'][1][field]=value
            with self.assertRaises(operations.InvalidOperation):parse(data,'The lesson start early every day.')

    def test_supported_grammar_saved_v1_and_scores(self):
        result=parse(feedback(),ANSWER)
        self.assertIsNotNone(review.stored_review(result))
        self.assertEqual(result['version'],1)
        self.assertNotIn('correction_operation',json.dumps(result))
        self.assertEqual([r['score'] for r in result['criteria_reviews']],[70]*4)
        self.assertEqual(result['criteria_reviews'][1]['correction'],'I go to campus every morning.')

    def test_correct_no_issue_and_future_practice_still_valid(self):
        data=null_issue('I study English.','I study English with classmates.')
        data['criteria_reviews'][0].update(issue=None,evidence_from_student_answer=None,correction=None,improved_example=None)
        data['improvements']=['In future writing, consider describing your study routine.']
        result=parse(data,'I study English.')
        self.assertTrue(all(row['issue'] is None for row in result['criteria_reviews']))
        self.assertIsNotNone(review.stored_review(result))

    def test_nonlocal_weakness_is_not_relabelled_or_persisted(self):
        data=null_issue('I study English.','I study English with classmates.')
        before=copy.deepcopy(data)
        with self.assertRaises(operations.InvalidOperation):parse(data,'I study English.')
        self.assertEqual(data,before)

    def test_missing_operation_and_no_issue_with_operation_reject(self):
        for kind in ['missing','unexpected']:
            data=feedback()
            if kind=='missing':del data['criteria_reviews'][0]['correction_operation']
            else:data['criteria_reviews'][0]['correction_operation']={'invented':True}
            with self.assertRaises(operations.InvalidOperation):parse(data,ANSWER)

    def test_exact_quote_and_fabricated_structured_edit_reject(self):
        data=case()
        with self.assertRaises(ValueError):parse(data,'Another response.')
        data['criteria_reviews'][1]['correction']='The lesson starts in Paris every day.'
        with self.assertRaises(operations.InvalidOperation):parse(data,'The lesson start early every day.')

    def test_historical_reviews_remain_loadable_without_revalidation(self):
        # Loading historical v1 data is compatibility, never acceptance of new output.
        old=review.parse_corrective_feedback(feedback(),ANSWER,False)
        self.assertIsNotNone(review.stored_review(old))


# Separate negative test results for each reproduced safety defect.
def negative_case(name,answer,corrected):
    def check(self):
        data=null_issue(answer,corrected,'grammar' if name=='grammar' else 'content')
        if name=='unrelated':data['criteria_reviews'][0]['improved_example']='Bananas grow in gardens.'
        with self.assertRaises(operations.InvalidOperation):parse(data,answer)
    return check
for _name,_answer,_corrected in UNSAFE:
    setattr(WritingSafetyTests,'test_reject_'+_name,negative_case(_name,_answer,_corrected))


class WritingProviderBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_null_bypass_repair_contract_and_two_attempt_budget(self):
        bad=null_issue('I study English.','I study English with classmates.')
        result,_,calls=await writing_harness.ServiceTests().run_evaluation([bad,bad],answer='I study English.')
        self.assertIsInstance(result,ValueError);self.assertEqual(len(calls),2)
        initial=calls[0]['messages'][0]['content'];retry=calls[1]['messages'][-1]['content']
        for text in [initial,retry]:
            self.assertIn(operations.CONTRACT,text)
            self.assertIn('must fail validation, not fabricate success',text)
        self.assertIn('null ONLY when issue is null',initial)


class WritingPersistenceBoundaryTests(unittest.TestCase):
    def test_invalid_null_issue_cannot_complete_session(self):
        fixture=writing_harness.RouteTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        bad=null_issue(ANSWER,'I study English with classmates.')
        response,_,update,create=fixture.run_case([bad,bad])
        self.assertEqual(response.status_code,422);self.assertEqual(create.await_count,2)
        update.assert_not_called()


def speaking_fixture():
    units=[f'Anna studies English on day {n} before school.' for n in range(1,7)]
    text=' '.join(units);catalog={};pos=0
    for index,unit in enumerate(units,1):
        pos=text.index(unit,pos);catalog[f'E{index}']={'quote':unit,'start':pos,'end':pos+len(unit)};pos+=len(unit)
    candidate={'question':'Imagine you are Anna and explain your study routine to a new classmate.',
        'instruction':'Describe your daily activities using complete sentences.','evidence_id':'E2',
        'context_evidence_ids':['E2','E3','E4','E5'],'task_mode':'SCENARIO_ROLEPLAY',
        'context_requirement':'CONTEXT_GROUNDED','expected_response_context':'Anna studies English before school.'}
    return text,catalog,candidate


class SpeakingCountTests(unittest.TestCase):
    def test_four_valid_five_rejected_with_truthful_bounded_diagnostics(self):
        text,catalog,_=speaking_fixture()
        for size in [0,4,5,10000]:
            trace=NS(data={'skill':'speaking','stages':[]},attempt={'number':1})
            token=diagnostics._current.set(trace)
            try:
                diagnostics._speaking_event('attempt',{})
                if size in [4,5]:
                    if size==4:self.assertIn(task.visible_context(text,catalog,list(catalog)[:size],'E1'),text)
                    else:
                        with self.assertRaises(ValueError):task.visible_context(text,catalog,list(catalog)[:size],'E1')
                else:diagnostics.speaking_observe('task_facts',context_id_count=size,source='PRIVATE_SENTINEL')
                facts=trace.attempt['speaking']
                self.assertEqual(facts['context_id_count'],min(size,5))
                self.assertEqual(facts['context_id_count_overflow'],size>4)
                self.assertNotIn('PRIVATE_SENTINEL',json.dumps(trace.data))
                self.assertNotIn('E1',json.dumps(trace.data))
            finally:diagnostics._current.reset(token)

    def test_all_modes_use_same_four_id_boundary(self):
        text,catalog,candidate=speaking_fixture()
        for mode in task.MODES:
            data=candidate|{'task_mode':mode}
            self.assertIsNotNone(task.prepare(data,text,'B1',catalog))
            with self.assertRaises(ValueError):task.prepare(data|{'context_evidence_ids':list(catalog)[:5]},text,'B1',catalog)

    def test_required_mode_cannot_claim_self_contained(self):
        text,catalog,candidate=speaking_fixture()
        with self.assertRaises(ValueError):task.prepare(candidate|{'task_mode':'CONTEXT_EXPLANATION','context_requirement':'SELF_CONTAINED','context_evidence_ids':[]},text,'B1',catalog)


class SpeakingOfferedSetTests(unittest.IsolatedAsyncioTestCase):
    async def run_candidate(self,counts=4,outside=False,reject_semantic=False):
        text,catalog,candidate=speaking_fixture();packets=[]
        candidate=candidate|{'context_evidence_ids':list(catalog)[:counts],'evidence_id':'E1'}
        window=task.planned_window(text,catalog)
        if outside:
            window=dict(window,ids=list(catalog)[:4],context=' '.join(v['quote'] for v in list(catalog.values())[:4]))
            candidate=candidate|{'evidence_id':'E5','context_evidence_ids':['E5']}
        async def request(client,messages,**kwargs):
            packet=json.loads(messages[1]['content']);packets.append(packet)
            result=copy.deepcopy(candidate)
            retry=packet.get('retry_constraints')
            if reject_semantic and retry and retry.get('allowed_evidence_ids'):
                primary=next(key for key in packet['allowed_context_evidence_ids'] if key in retry['allowed_evidence_ids'])
                result.update(evidence_id=primary,context_evidence_ids=[primary])
            return result
        async def verify(client,evidence,rejection):
            if reject_semantic:rejection.update(reason_code='UNANSWERABLE',failed_checks=['visible_context_sufficient'])
            return not reject_semantic
        verifier=AsyncMock(side_effect=verify)
        with patch.object(generation,'select_speaking_source',return_value=(text,'NARRATIVE')),patch.object(generation,'evidence_catalog',return_value=catalog),patch.object(generation,'planned_window',return_value=window),patch.object(generation.provider,'_get_client',return_value=object()),patch.object(generation,'request',side_effect=request),patch.object(generation,'verify',new=verifier):
            try:result=await generation.generate(text,'B1',[],[])
            except ValueError as error:result=error
        return result,packets,verifier

    async def test_full_offered_catalog_consistent_and_four_returned(self):
        result,packets,verifier=await self.run_candidate()
        self.assertNotIsInstance(result,ValueError);self.assertEqual(verifier.await_count,1)
        packet=packets[0]
        self.assertEqual(packet['allowed_context_evidence_ids'],list(packet['evidence_catalog']))
        self.assertEqual(len(packet['allowed_context_evidence_ids']),6)
        self.assertEqual(packet['max_context_evidence_ids'],4)
        self.assertIn(packet['evidence_catalog']['E4'],result.speaking_provenance['public_context'])

    async def test_five_returned_not_truncated_and_never_verified(self):
        result,packets,verifier=await self.run_candidate(counts=5)
        self.assertIsInstance(result,ValueError);self.assertEqual(len(packets),2);verifier.assert_not_awaited()
        for packet in packets:self.assertEqual(packet['max_context_evidence_ids'],4)

    async def test_known_full_source_outside_current_offered_set_rejects(self):
        result,packets,verifier=await self.run_candidate(outside=True)
        self.assertIsInstance(result,ValueError);self.assertEqual(len(packets),2);verifier.assert_not_awaited()
        for packet in packets:self.assertNotIn('E5',packet['allowed_context_evidence_ids'])

    async def test_unanswerable_still_rejected_with_same_bounded_retry(self):
        result,packets,verifier=await self.run_candidate(reject_semantic=True)
        self.assertIsInstance(result,ValueError);self.assertEqual(len(packets),2);self.assertEqual(verifier.await_count,2)
        for packet in packets:
            self.assertEqual(packet['allowed_context_evidence_ids'],list(packet['evidence_catalog']))


if __name__=='__main__':unittest.main()
