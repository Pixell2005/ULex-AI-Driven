"""Invented provider verdicts; exercise real parser/finalizer and atomic route boundary."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.core import generation_diagnostics as diag, deep_generation_diagnostics as deep
from app.services import reading_semantics as semantic
from app.services.exercise_design import LEVELS, select_candidates
from app.services.reading_passage import select_reading_passage
from test_reading_semantic_verifier import pending, verdict, envelope
from test_reading_server_passage import local_output
from test_phase16f1_generation import SOURCE
import test_generation_diagnostics as route_fixture
from generation_test_support import review_wire

KINDS=['detail','detail','main_idea','main_idea','vocabulary','cause_effect','cause_effect','inference','inference',
       'detail','detail','main_idea','main_idea','vocabulary','vocabulary','cause_effect','inference','inference']

def fixture():
    selection=select_reading_passage(SOURCE,'B1')
    bases=semantic.prepare(local_output(),selection,SOURCE,'B1','standard')
    pool=[]
    for i,kind in enumerate(KINDS):
        p=copy.deepcopy(next(p for p in bases if p.question.question_type==kind))
        p.question.question+=f' (fixture {i})'
        pool.append(p)
    rows=[]
    for i,p in enumerate(pool):
        row=verdict(i,p.question.question_type)
        row.update(supported_option_index=p.question.correct_index,**review_wire(p.question.question_type,p.question.correct_index))
        rows.append(row)
    return pool,rows

class CandidateIsolationTests(unittest.TestCase):
    def parse(self,pool,rows):
        trace=diag.Trace();token=diag._current.set(trace)
        capture=NS(data={},clean=lambda x:x);dt=deep._current.set(capture)
        try:
            deep.semantic_batch(None,{'results':rows},[p.question.question_type for p in pool])
            result=semantic.parse_results({'results':rows},pool)
            return result,copy.deepcopy(trace.data['semantic_verifier']),capture.data
        finally:diag._current.reset(token);deep._current.reset(dt)

    def test_18_rows_generic_vocabulary_rejected_later_rows_valid_blueprint_survives(self):
        pool,rows=fixture();rows[14]['option_assessments'][1]['explanation']='Compare the answer with the passage.'
        approved,record,capture=self.parse(pool,rows)
        self.assertEqual(len(approved),17);self.assertNotIn(pool[14].question,approved)
        self.assertIsNone(pool[14].question.review_metadata)
        self.assertTrue(all(pool[i].question in approved for i in (15,16,17)))
        self.assertEqual(record['candidate_count_verified'],18)
        self.assertEqual(record['semantic_review_metadata_valid_count'],17)
        self.assertEqual(record['semantic_review_metadata_invalid_count'],1)
        self.assertEqual(record['candidate_count_rejected'],1)
        self.assertEqual(record['first_candidate_failure'],'SEMANTIC_REVIEW_GENERIC_EXPLANATION')
        self.assertNotIn('verifier_failure_reason',record)
        snap=capture['semantic_verifier_output']['results']
        self.assertEqual(snap[14]['review_validation_result'],'FAIL')
        self.assertEqual(snap[14]['first_failure']['failing_style_check'],'GENERAL_EXPLANATION_INVALID')
        self.assertEqual(snap[17]['review_validation_result'],'PASS')
        self.assertEqual([q.question_type for q in select_candidates(approved,'B1',[])],LEVELS['B1'][1])

    def test_type_contradiction_and_invalid_status_isolate_with_replacements(self):
        pool,rows=fixture();rows[2]['type_compatible']=False
        rows[9]=verdict(9,'detail',False)
        rows[4]['option_assessments'][1]['assessment']='PARTIAL_OR_TOO_NARROW'
        approved,record,_=self.parse(pool,rows)
        self.assertEqual(len(approved),15)
        for i in (2,9,4):self.assertIsNone(pool[i].question.review_metadata)
        self.assertEqual(len(select_candidates(approved,'B1',[])),5)
        self.assertEqual(record['candidate_count_rejected'],3)
        self.assertEqual(record['first_candidate_failure'],'SEMANTIC_TYPE_INCOMPATIBLE')

    def test_relationship_and_malformed_review_failures_are_local(self):
        pool,rows=fixture()
        rows[0]['reason_code']='SUPPORTED_MAIN_IDEA'
        rows[1]['unique_answer']=False
        rows[4]['option_assessments']=None
        rows[5]['supported_option_index']=(pool[5].question.correct_index+1)%4
        rows[7].pop('correct_answer_explanation')
        rows[9]['correct_answer_explanation']='Compare the answer with the passage.'
        approved,record,_=self.parse(pool,rows)
        self.assertEqual(len(approved),12)
        self.assertEqual(len(select_candidates(approved,'B1',[])),5)
        self.assertEqual(record['semantic_review_metadata_invalid_count'],3)
        self.assertNotIn('verifier_failure_reason',record)

    def test_no_valid_main_idea_fails_blueprint_and_no_metadata_reuse(self):
        pool,rows=fixture()
        for i in (2,3,11,12):
            pool[i].question.review_metadata={'stale':'must not persist'}
            rows[i]['type_compatible']=False
        approved,_,_=self.parse(pool,rows)
        self.assertIsNone(select_candidates(approved,'B1',[]))
        with self.assertRaises(ValueError) as caught:
            semantic.finalize(approved,select_reading_passage(SOURCE,'B1'),SOURCE,'B1','standard',[])
        self.assertEqual(caught.exception.diagnostic_category,'BLUEPRINT_MISMATCH')
        self.assertTrue(all(pool[i].question.review_metadata is None for i in (2,3,11,12)))

    def test_batch_correspondence_preflight_no_partial_approval(self):
        for mutation in ('duplicate','missing','unknown','top'):
            pool,rows=fixture()
            if mutation=='duplicate':rows[-1]['candidate_index']=0
            elif mutation=='missing':rows[-1].pop('candidate_index')
            elif mutation=='unknown':rows[-1]['candidate_index']=99
            data={'results':rows} if mutation!='top' else {'results':rows,'extra':True}
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):semantic.parse_results(data,pool)
            self.assertTrue(all(p.question.review_metadata is None for p in pool))

    def test_route_success_only_five_valid_rows_persist_no_fourth_call(self):
        pool,rows=fixture();rows[14]['option_assessments'][1]['explanation']='Compare the answer with the passage.'
        # Force the existing history-driven second generation; mock only external
        # verifier transport and invented candidate batches, never finalization/RPC payload.
        create=AsyncMock(return_value=envelope({'results':rows}))
        original=semantic.verify
        async def verify(client,model,actual):
            self.assertEqual(len(actual),18)
            return await original(NS(chat=NS(completions=NS(create=create))),model,actual)
        with patch.object(semantic,'prepare',side_effect=[pool[:9],pool[9:]]),patch.object(semantic,'verify',side_effect=verify):
            response,traces,generation,rpc=route_fixture.DiagnosticTests().route(recent=[pool[0].question.question])
        self.assertEqual(response.status_code,200)
        self.assertEqual(generation.await_count+create.await_count,3)
        self.assertTrue(traces[0]['persistence_succeeded'])
        persisted=next(c for c in rpc.call_args_list if c.args[0]=='persist_generated_practice')
        payload=persisted.args[1]
        self.assertNotIn(pool[14].question.question,json.dumps(payload))
        self.assertEqual(len(response.json()['questions']),5)

    def test_route_missing_main_idea_fails_controlled_without_persistence(self):
        pool,rows=fixture()
        for i in (2,3,11,12):rows[i]['type_compatible']=False
        original=semantic.verify;create=AsyncMock(return_value=envelope({'results':rows}))
        async def verify(client,model,actual):return await original(NS(chat=NS(completions=NS(create=create))),model,actual)
        with patch.object(semantic,'prepare',side_effect=[pool[:9],pool[9:]]),patch.object(semantic,'verify',side_effect=verify):
            response,traces,generation,rpc=route_fixture.DiagnosticTests().route(recent=[pool[0].question.question])
        self.assertEqual(response.status_code,422)
        self.assertEqual(traces[0]['application_error_code'],'generation_invalid')
        self.assertFalse(traces[0]['persistence_reached'])
        self.assertEqual([c.args[0] for c in rpc.call_args_list],['recover_generated_practice'])
        self.assertEqual(generation.await_count+create.await_count,3)

    def test_unexpected_internal_validator_exception_remains_batch_fatal(self):
        pool,rows=fixture()
        with patch.object(semantic.review_contract,'validate',side_effect=RuntimeError('PRIVATE internal error')):
            with self.assertRaises(RuntimeError):semantic.parse_results({'results':rows},pool)
