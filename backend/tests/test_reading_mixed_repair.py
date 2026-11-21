from generation_test_support import semantic_transport
"""Targeted mechanisms, exact citations and three-call resilience; offline."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.services.answer_grounding import supported_answer, resolved_names, entities
from app.services.exercise_design import candidate_pool, parse_exercise
from app.services.evidence_units import evidence_units, resolve_passage, resolve_row, candidate_budget
from app.services.openai_service import generate_exercise, generation_messages
from app.core import generation_diagnostics as diag
from fixtures.reading_mixed_repair import REFERENCE,POLARITY,PLURAL,SEMANTIC
from test_phase16f1_generation import output, SOURCE, completion


class MixedRepairTests(unittest.TestCase):
    def test_four_contextual_false_negatives_pass(self):
        for q,a,e,context in REFERENCE:
            with self.subTest(question=q):supported_answer(q,a,e,e,context,context)

    def test_reference_rejects_ambiguous_distant_object_and_conflicting_subject(self):
        clause='After the lesson, he carried a book.'
        for prefix in ['Sam visits Nora. ', 'A book belongs to Sam. ', 'Sam studies. '+('A garden is quiet. '*25), 'Nora visits the garden. ']:
            context=prefix+clause
            with self.subTest(prefix=prefix),self.assertRaises(ValueError):supported_answer('What did Sam carry?','Sam carried a book.',clause,clause,context,context)
        clause='After Sam met Nora, he carried a book.'
        self.assertEqual(resolved_names(clause,'Sam studies. '+clause),set())

    def test_context_supplies_identity_not_missing_fact(self):
        context='Sam carries a blue bag. After the lesson, he visits school.'
        with self.assertRaises(ValueError):supported_answer('What does Sam carry?','A blue bag','After the lesson, he visits school.','After the lesson, he visits school.',context,context)

    def test_four_polarity_false_negatives_pass(self):
        for q,a,e in POLARITY:
            with self.subTest(question=q):supported_answer(q,a,e,e,e,e)

    def test_common_plural_false_negative_passes_with_direct_negative_controls(self):
        q,a,e=PLURAL;supported_answer(q,a,e,e)
        self.assertFalse(entities(a))
        for a in ['James joined the program.','Five visitors','Nora joined the program.']:
            with self.subTest(answer=a),self.assertRaises(ValueError):supported_answer(q,a,e,e)
        with self.assertRaises(ValueError):supported_answer('What did Visitors carry?','A book','Sam carried a book.','Sam carried a book.')

    def test_same_predicate_negation_and_different_predicates(self):
        quote='Sam carried a book although Sam did not study a book.'
        supported_answer('What did Sam carry?','A book',quote,quote)
        with self.assertRaises(ValueError):supported_answer('What did Sam study?','A book',quote,quote)
        for quote in ['Sam did not carry a book.','Sam carried a book although Sam did not carry a book.']:
            with self.subTest(quote=quote),self.assertRaises(ValueError):supported_answer('What did Sam carry?','A book',quote,quote)
        quote='Sam carried a book although Nora did not carry a book.'
        supported_answer('What did Sam carry?','A book',quote,quote)

    def test_positive_effect_negative_cause_scope(self):
        quote='Sam carried a book because the road was not flooded.'
        supported_answer('What did Sam carry?','A book',quote,quote)
        with self.assertRaises(ValueError):supported_answer('Was the road flooded?','The road was flooded.',quote,quote)
        with self.assertRaises(ValueError):supported_answer('Why did Nora carry a book?','Because the road was not flooded.',quote,quote)
        quote='Sam did not carry a book because the road was flooded.'
        with self.assertRaises(ValueError):supported_answer('Why did Sam not study?','Because the road was flooded.',quote,quote)

    def test_twenty_five_diagnosis_matrix(self):
        accepted=0
        for q,a,e,context in REFERENCE:
            supported_answer(q,a,e,e,context,context);accepted+=1
        for q,a,e in POLARITY+[PLURAL]:
            supported_answer(q,a,e,e,e,e);accepted+=1
        citation_rejected=0
        for i in range(7):
            data=output();key='passage_quote' if i<6 else 'source_quote'
            data['questions'][0]['evidence'][key]='An invented citation.'
            with self.assertRaises(ValueError):parse_exercise(data,'reading','B1',SOURCE,'standard')
            citation_rejected+=1
        semantic_closed=0
        for _,q,a,e,_ in SEMANTIC:
            with self.assertRaises(ValueError):supported_answer(q,a,e,e,e,e)
            semantic_closed+=1
        self.assertEqual((accepted,citation_rejected,semantic_closed),(9,7,9))

    def test_nine_unresolved_mechanisms_remain_closed_with_positive_controls(self):
        for label,q,a,negative,positive in SEMANTIC:
            with self.subTest(label=label):
                with self.assertRaises(ValueError):supported_answer(q,a,negative,negative,negative,negative)
                supported_answer(q,a,positive,positive,positive,positive)

    def test_six_missing_passage_and_one_missing_source_still_fail(self):
        for i in range(7):
            data=output();key='passage_quote' if i<6 else 'source_quote'
            data['questions'][0]['evidence'][key]=f'An invented quote number {i}.'
            with self.subTest(index=i),self.assertRaises(ValueError) as caught:parse_exercise(data,'reading','B1',SOURCE,'standard')
            self.assertEqual(caught.exception.diagnostic_category,'EVIDENCE_NOT_IN_PASSAGE' if i<6 else 'EVIDENCE_NOT_IN_SOURCE')

    def test_units_are_exact_bounded_and_source_order_is_authoritative(self):
        units=evidence_units(SOURCE)
        self.assertEqual(units,evidence_units(SOURCE));self.assertTrue(all(u['text'] in SOURCE for u in units))
        result=resolve_passage({'passage_source_ids':['S2','S1'],'passage':'Invented replacement'},SOURCE,'reading')
        self.assertEqual(result['passage'],units[0]['text']+'\n'+units[1]['text'])
        self.assertTrue(all(len(u['text'])<=800 for u in evidence_units('a '*8000)))
        self.assertLessEqual(len(evidence_units('a. '*8000)),120)

    def test_invalid_reference_and_conflicting_quote_are_rejected(self):
        for ids in [['S999'],['S1','S1'],[],[1]]:
            with self.subTest(ids=ids),self.assertRaises(ValueError):resolve_passage({'passage_source_ids':ids},SOURCE,'reading')
        row=output()['questions'][0]
        for sid,pid in [('S999','P1'),('S1','P999')]:
            bad={**row,'evidence':{'source_id':sid,'passage_id':pid}}
            with self.subTest(sid=sid,pid=pid),self.assertRaises(ValueError):resolve_row(bad,SOURCE,SOURCE)
        with self.assertRaises(ValueError):resolve_row({**row,'evidence':{'source_id':'S1','passage_id':'P1','source_quote':'Invented quote'}},SOURCE,SOURCE)

    def test_bad_reference_does_not_erase_valid_pool_members_or_export_ids(self):
        data=output();data['questions'][1]['evidence']={'source_id':'S999','passage_id':'P1'}
        row=data['questions'][0];row['evidence']={'source_id':'S2','passage_id':'P2'}
        _,_,pool=candidate_pool(data,'reading','B1',SOURCE,'standard')
        self.assertEqual(len(pool),4);self.assertNotIn('source_id',json.dumps([q.__dict__ for q in pool]))

    def test_budget_focuses_all_ten_slots_on_missing_types(self):
        for kinds in [['inference'],['vocabulary','inference'],['detail','cause_effect','inference']]:
            budget=candidate_budget(kinds);self.assertEqual(sum(budget.values()),10)
            self.assertEqual(set(budget),set(kinds));self.assertTrue(all(n>=3 for n in budget.values()))
        messages=generation_messages(SOURCE,'B1','reading',[],[],1)
        self.assertIn('passage_evidence_units',json.loads(messages[1]['content']))
        self.assertIn('evidence_ids',messages[0]['content'])

    def test_reference_contract_generates_both_objective_skills_without_extra_call(self):
        for skill in ['reading','listening']:
            data=output(skill);data['passage_source_ids']=[f'S{i}' for i in range(1,6)]
            for i,row in enumerate(data['questions']):
                unit=[2,1,5,3,5][i];row['evidence']={'source_id':f'S{unit}','passage_id':f'P{unit}'}
            create=AsyncMock(return_value=completion(data))
            create=semantic_transport(create)
            if skill == 'listening':
                from generation_test_support import listening_transport
                create = listening_transport(create)
            with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                result=asyncio.run(generate_exercise(SOURCE,'B1',skill))
            self.assertEqual(create.await_count,2);self.assertEqual(len(result.questions),5)
            self.assertNotIn('source_id',json.dumps(result.questions[0].__dict__))

    def test_reference_topup_preserves_passage_and_assembles_on_third_call(self):
        from test_reading_server_passage import local_output
        create=semantic_transport(AsyncMock(side_effect=[completion(local_output([0,1])),completion(local_output([2,3,4]))]))
        with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
            result=asyncio.run(generate_exercise(SOURCE,'B1','reading'))
        self.assertEqual(create.await_count,3);self.assertEqual(len(result.questions),5)
        self.assertEqual(result.passage,SOURCE)
        self.assertEqual(len(json.loads(create.call_args.kwargs['messages'][1]['content'])['candidates']),5)
