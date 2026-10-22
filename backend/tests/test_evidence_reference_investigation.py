"""Deterministic reference contract fuzzing; no live/provider/private data."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.core import generation_diagnostics as diag
from app.services.answer_grounding import supported_answer, facts
from app.services.evidence_units import evidence_units, resolve_passage, resolve_row
from app.services.exercise_design import candidate_pool
from app.services.openai_service import generate_exercise, generation_messages
from test_phase16f1_generation import output, SOURCE, completion


def referenced(indices=None):
    data=output();data.pop('passage')
    data['passage_source_ids']=[f'S{i}' for i in range(1,6)]
    for i,row in enumerate(data['questions']):
        row['evidence']={'source_id':f'S{[2,1,5,3,5][i]}'}
    if indices is not None:
        data['questions']=[data['questions'][i] for i in indices]
        for i,row in enumerate(data['questions']):row['question_index']=i
    return data


class EvidenceReferenceInvestigationTests(unittest.TestCase):
    def traced(self,responses):
        trace=diag.Trace();token=diag._current.set(trace)
        create=AsyncMock(side_effect=[completion(data) for data in responses])
        try:
            with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                try:result=asyncio.run(generate_exercise(SOURCE,'B1','reading'));error=None
                except ValueError as exc:result=None;error=exc
        finally:diag._current.reset(token)
        return trace.data,create,result,error

    def test_shared_selector_fuzz_rejects_without_salvage(self):
        for ids,reason in [(['S999'],'unknown'),(['S1','S1'],'duplicate'),([], 'malformed'),
                           ('S1','malformed'),([1],'malformed'),(['s1'],'unknown'),
                           ([None],'malformed'),(['S1']*9,'malformed')]:
            with self.subTest(ids=ids):
                trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
                try:
                    with self.assertRaises(ValueError):resolve_passage({'passage_source_ids':ids},SOURCE,'reading')
                    self.assertTrue(trace.attempt['shared_passage_reference_failure'])
                    self.assertEqual(trace.attempt['shared_passage_reference_reason'],reason)
                finally:diag._current.reset(token)

    def test_valid_all_and_out_of_order_ids_are_exact_and_ordered(self):
        ids=[u['id'] for u in evidence_units(SOURCE)]
        expected='\n'.join(u['text'] for u in evidence_units(SOURCE))
        for selection in [ids,list(reversed(ids))]:
            self.assertEqual(resolve_passage({'passage_source_ids':selection},SOURCE,'reading')['passage'],expected)

    def test_missing_selector_without_legacy_passage_is_shared_failure(self):
        with self.assertRaises(ValueError):resolve_passage({'questions':[]},SOURCE,'reading')
        data=output();self.assertEqual(resolve_passage(data,SOURCE,'reading'),data)

    def test_oversized_shared_passage_remains_invalid(self):
        material=' '.join(['word']*150)+'!\n'
        material*=5
        with self.assertRaises(ValueError):resolve_passage({'passage_source_ids':['S1','S2','S3','S4','S5']},material,'reading')

    def test_candidate_reference_fuzz_is_independent(self):
        invalid=[{'source_id':'S999'}, {'source_id':'s2'}, {'source_id':2},
                 {'source_id':['S2']}, {'passage_id':'P2'}, {},
                 {'source_id':'S2','passage_id':'P999'},
                 {'source_id':'S2','passage_id':None},
                 {'source_id':'S2','passage_id':2},
                 {'source_id':'S2','passage_id':'p2'},
                 {'source_id':'S2','source_quote':'Invented evidence.'}]
        for evidence in invalid:
            data=referenced();data['questions'][1]['evidence']=evidence
            with self.subTest(evidence=evidence):
                safe=resolve_passage(data,SOURCE,'reading')
                _,_,pool=candidate_pool(safe,'reading','B1',SOURCE,'standard')
                self.assertEqual(len(pool),4)

    def test_initial_source_only_has_exact_displayed_membership(self):
        row=referenced()['questions'][0]
        resolved=resolve_row(row,SOURCE,SOURCE)
        self.assertEqual(resolved['evidence']['source_quote'],resolved['evidence']['passage_quote'])
        with self.assertRaises(ValueError):resolve_row(row,SOURCE,'An unrelated passage.')
        with self.assertRaises(ValueError):resolve_row({**row,'evidence':{'source_id':'S2','passage_id':'P999'}},SOURCE,SOURCE)

    def test_legacy_and_consistent_both_forms_remain_strict(self):
        row=output()['questions'][0]
        self.assertEqual(resolve_row(row,SOURCE,SOURCE),row)
        quote=evidence_units(SOURCE)[1]['text']
        both={**row,'evidence':{'source_id':'S2','passage_id':'P2','source_quote':quote,'passage_quote':quote}}
        self.assertEqual(resolve_row(both,SOURCE,SOURCE)['evidence']['source_quote'],quote)
        for field in ['source_quote','passage_quote']:
            bad=copy.deepcopy(both);bad['evidence'][field]='Invented evidence.'
            with self.assertRaises(ValueError):resolve_row(bad,SOURCE,SOURCE)

    def test_initial_contract_does_not_guess_selected_p_ids(self):
        # Selected-source ordinal is not the source catalog ordinal. Initial
        # generation need not compute a second ID space to cite this exact unit.
        material='Sam carries a book.\nNora visits school.'
        data={'passage_source_ids':['S2'],'instruction':'Read.', 'questions':[]}
        passage=resolve_passage(data,material,'reading')['passage']
        row={'evidence':{'source_id':'S2'}}
        self.assertEqual(resolve_row(row,material,passage)['evidence']['passage_quote'],'Nora visits school.')
        self.assertEqual(evidence_units(passage,'P')[0]['id'],'P1')

    def test_prompt_modes_match_parser_and_catalog(self):
        for skill in ['reading','listening']:
            initial=generation_messages(SOURCE,'B1',skill,[],[],1)
            payload=json.loads(initial[1]['content'])
            if skill=='reading':
                self.assertEqual(payload['allowed_evidence_ids'],[f'R{i}' for i in range(1,6)])
                self.assertFalse(payload['evidence_contract']['provider_selects_passage'])
                self.assertNotIn('source_evidence_units',payload)
                continue
            self.assertEqual(payload['evidence_contract']['allowed_source_ids'],[u['id'] for u in evidence_units(SOURCE)])
            self.assertEqual(payload['evidence_contract']['candidate_evidence_required'],['source_id'])
            self.assertIn('omit passage_id',initial[0]['content'])
            self.assertNotIn('source_quote must be verbatim',initial[0]['content'])
            top=generation_messages(SOURCE,'B1',skill,[],[],2,['inference'])
            self.assertEqual(json.loads(top[1]['content'])['evidence_contract']['candidate_evidence_required'],['source_id'])
            self.assertNotIn('"passage_id":',top[0]['content'])
            self.assertNotIn('choose 1 to 8',top[0]['content'])
            self.assertNotIn('Build the passage',top[0]['content'])

    def test_ten_rows_three_bad_ids_seven_continue_grounding(self):
        data=referenced();extra=copy.deepcopy(data['questions'])
        for row in extra:row['question']+=' For this text'
        data['questions']+=extra
        for i,row in enumerate(data['questions']):row['question_index']=i
        for i in [1,6,9]:data['questions'][i]['evidence']={'source_id':'S999'}
        safe=resolve_passage(data,SOURCE,'reading')
        with patch('app.services.exercise_design._parse_question',wraps=__import__('app.services.exercise_design',fromlist=['_parse_question'])._parse_question) as check:
            _,_,pool=candidate_pool(safe,'reading','B1',SOURCE,'standard')
        self.assertEqual(check.call_count,7)
        self.assertEqual(len(pool),7)

    def test_malformed_row_next_to_valid_row_survives(self):
        data=referenced();data['questions'][1]='Malformed row'
        _,_,pool=candidate_pool(resolve_passage(data,SOURCE,'reading'),'reading','B1',SOURCE,'standard')
        self.assertEqual(len(pool),4)

    def test_real_trace_shape_remains_failed_for_genuinely_invalid_output(self):
        bad=referenced();bad['passage_source_ids']=['S999']
        middle=output();middle['passage']='Blue flowers grow.'
        middle['script']=middle.pop('passage')
        answers=['Ten blue books','Nora','silver boat crossed river','red kite reached hill','small train crossed bridge']
        for row,answer in zip(middle['questions'],answers):
            row['options'][0]=answer
            row['evidence']={'source_quote':'Blue flowers grow.','passage_quote':'Blue flowers grow.'}
        # SOURCE parameter includes the exact quote for this abstract trace.
        trace=diag.Trace();token=diag._current.set(trace)
        create=AsyncMock(side_effect=[completion(d) for d in [bad,middle,bad]])
        try:
            with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                with self.assertRaises(ValueError):asyncio.run(generate_exercise(SOURCE+' Blue flowers grow.','B1','listening'))
        finally:diag._current.reset(token)
        self.assertEqual(create.await_count,2)
        self.assertEqual([a['candidate_count_parsed'] for a in trace.data['attempts']],[0,0])
        # Listening now rejects script replacement before candidate grounding;
        # unrelated server text cannot legitimise a provider-selected script.
        self.assertEqual(trace.data['attempts'][1]['answer_failures'],{})
        self.assertEqual(trace.data['attempts'][1]['answer_anchor_count'],0)
        self.assertEqual(trace.data['attempts'][1]['supported_anchor_count'],0)
        # New accounting reports observed rows despite a shared failure.
        self.assertEqual([a['candidate_count_returned'] for a in trace.data['attempts']],[5,5])
        self.assertFalse(trace.data['attempts'][0]['legacy_quote_path_used'])

    def test_corrected_three_attempts_retain_real_grounded_progress(self):
        # Reading reserves call three for semantic verification; an incomplete
        # two-pool blueprint must fail before verification or persistence.
        first=referenced([0,1,2]);first['questions'][2]['evidence']={'source_id':'S999'}
        second=referenced([2,3]);second.pop('passage_source_ids')
        for row in second['questions']:row['evidence']['passage_id']='P'+row['evidence']['source_id'][1:]
        trace,create,result,error=self.traced([first,second])
        self.assertIsNone(result);self.assertIsInstance(error,ValueError)
        self.assertEqual(create.await_count,2)
        self.assertNotIn('semantic_verifier',trace)

    def test_grounding_positive_negative_pairs_do_not_relax_support(self):
        pairs=[('How many books did Sam carry?','Three books','Sam carried three books.','Sam carried two books.'),
               ('Who carried a book?','Sam','Sam carried a book.','Nora carried a book.'),
               ('What did Sam carry?','A blue bag','Sam carried a blue bag.','Sam carried a red bag.'),
               ('Why did Sam carry a book?','Because the road was flooded.','Sam carried a book because the road was flooded.','Nora carried a book because the road was flooded.'),
               ('What did Sam carry?','A book','Sam carried a book although Sam did not study.','Sam did not carry a book.')]
        for q,a,positive,negative in pairs:
            with self.subTest(question=q):
                supported_answer(q,a,positive,positive)
                with self.assertRaises(ValueError):supported_answer(q,a,negative,negative)

    def test_anchor_metrics_count_executed_checks_not_semantic_fraction(self):
        trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
        try:
            supported_answer('What did Sam carry?','A book','Sam carried a book.','Sam carried a book.')
            self.assertEqual(trace.attempt['answer_anchor_count'],2*len(facts('A book')))
            self.assertEqual(trace.attempt['supported_anchor_count'],trace.attempt['answer_anchor_count'])
        finally:diag._current.reset(token)

    def test_failed_source_check_does_not_count_unexecuted_passage(self):
        trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
        try:
            with self.assertRaises(ValueError):
                supported_answer('What did Sam carry?','A blue bag','Sam carried a red bag.','Sam carried a blue bag.')
            self.assertEqual(trace.attempt['answer_anchor_count'],2)
            self.assertEqual(trace.attempt['supported_anchor_count'],1)
        finally:diag._current.reset(token)

    def test_metadata_whitelist_rejects_private_text_ids_and_arbitrary_strings(self):
        trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
        try:
            diag.references(source_text='PRIVATE_CANARY',ids=['S1'],shared_passage_reference_reason='PRIVATE_CANARY',source_ids_valid_count=True)
            self.assertNotIn('PRIVATE_CANARY',json.dumps(trace.data))
            self.assertNotIn('S1',json.dumps(trace.data))
            self.assertEqual(trace.attempt['source_ids_valid_count'],0)
        finally:diag._current.reset(token)
