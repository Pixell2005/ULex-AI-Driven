from final_stabilization_test_support import historical_inventory
"""Writing-only provider contract and unchanged strict parser; mocked I/O."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import unittest
from app.services import openai_service as service
from app.services.learning_review import parse_corrective_feedback, CRITERIA
from app.core import writing_evaluation_diagnostics as writing
from test_phase16f2_review import ANSWER, feedback
import test_writing_diagnostics as harness
from writing_morphology_test_support import without_writing_morphology

ROOT=Path(__file__).resolve().parents[2]


class ParserTests(unittest.TestCase):
    def invalid(self,data,category):
        with self.assertRaises(ValueError) as failed:parse_corrective_feedback(data,ANSWER,False)
        self.assertEqual(writing.PARSE_REASONS[str(failed.exception)],category)

    def test_exact_four_unique_and_any_order_accepted(self):
        for order in [(0,1,2,3),(3,1,0,2)]:
            data=feedback();data['criteria_reviews']=[data['criteria_reviews'][i] for i in order]
            self.assertEqual(len(parse_corrective_feedback(data,ANSWER,False)['criteria_reviews']),4)

    def test_three_five_missing_and_nonarray_criteria_rejected(self):
        for rows in [feedback()['criteria_reviews'][:3],feedback()['criteria_reviews']+[feedback()['criteria_reviews'][0]],None,{}]:
            data=feedback();data['criteria_reviews']=rows;self.invalid(data,'WRITING_CRITERIA_MISSING')

    def test_duplicate_unknown_and_score_mismatch_rejected(self):
        data=feedback();data['criteria_reviews'][3]=copy.deepcopy(data['criteria_reviews'][0]);self.invalid(data,'WRITING_CRITERION_INVALID')
        data=feedback();data['criteria_reviews'][3]['criterion']='another';self.invalid(data,'WRITING_CRITERION_INVALID')
        data=feedback();data['criteria_reviews'][0]['score']=69;self.invalid(data,'WRITING_SCORE_MISMATCH')

    def test_empty_arrays_allowed_and_malformed_items_never_dropped(self):
        data=feedback();data['strengths']=[];data['improvements']=[];self.assertIsNotNone(parse_corrective_feedback(data,ANSWER,False))
        for field in ['strengths','improvements']:
            for value in ['', ' \n',False,None,{}]:
                data=feedback();data[field]=['Supported item.',value];self.invalid(data,'WRITING_TEXT_INVALID')

    def test_required_and_nullable_text_never_accept_empty_strings(self):
        for field in ['feedback','what_was_good','issue','evidence_from_student_answer','correction','explanation','improved_example','practice_tip']:
            data=feedback()
            (data if field=='feedback' else data['criteria_reviews'][1])[field]=''
            self.invalid(data,'WRITING_TEXT_INVALID')

    def test_no_issue_nulls_and_grounded_real_issue(self):
        data=feedback();parsed=parse_corrective_feedback(data,ANSWER,False)
        self.assertEqual(parsed['criteria_reviews'][1]['evidence_from_student_answer'],'I go campus every morning.')
        self.assertEqual(parsed['criteria_reviews'][1]['correction'],'I go to campus every morning.')
        self.assertIsNone(parsed['criteria_reviews'][0]['issue']);self.assertIsNone(parsed['criteria_reviews'][0]['correction'])
        self.assertIsNone(parsed['criteria_reviews'][0]['improved_example'])
        data['criteria_reviews'][0]['improved_example']='Invented example.';self.invalid(data,'WRITING_CORRECTION_WITHOUT_ISSUE')

    def test_corrected_or_paraphrased_evidence_rejected(self):
        for quote in ['I go to campus every morning.','I attend campus daily.']:
            data=feedback();data['criteria_reviews'][1]['evidence_from_student_answer']=quote;self.invalid(data,'WRITING_QUOTE_INVALID')

    def test_writing_optional_model_answer_and_original_limits_retained(self):
        for variant in ['missing',None]:
            data=feedback()
            if variant=='missing':data.pop('improved_version')
            else:data['improved_version']=variant
            self.assertIsNone(parse_corrective_feedback(data,ANSWER,False)['improved_version'])
        data=feedback();data['improved_version']='';self.invalid(data,'WRITING_TEXT_INVALID')
        data=feedback();data['improved_version']=' '.join([ANSWER]*10)
        self.assertGreater(len(data['improved_version']),900);self.assertLess(len(data['improved_version']),1500)
        self.assertIsNotNone(parse_corrective_feedback(data,ANSWER,False))
        data=feedback();data['strengths']=['x'*1500]*8;data['criteria_reviews'][0]['what_was_good']='x'*1500
        self.assertIsNotNone(parse_corrective_feedback(data,ANSWER,False))
        data['strengths'].append('Ninth item.');self.invalid(data,'WRITING_LIST_INVALID')

    def test_score_types_and_writing_total_remain_strict(self):
        for value in [75.0,'75','75%',True,None]:
            for location in ['score','breakdown','criterion']:
                data=feedback()
                if location=='score':data['score']=value
                elif location=='breakdown':data['score_breakdown']['content']=value
                else:data['criteria_reviews'][0]['score']=value
                self.invalid(data,'WRITING_SCORE_INVALID')
        data=feedback();data['score']=13
        self.assertIsNotNone(parse_corrective_feedback(data,ANSWER,False))

    def test_existing_relationship_and_content_rejections_remain(self):
        for category,data,answer in harness.cases():
            if category.startswith('WRITING_CORRECTION_') or category=='WRITING_IMPROVED_VERSION_CONTENT_CHANGED':
                with self.assertRaises(ValueError) as failed:parse_corrective_feedback(data,answer,False)
                self.assertEqual(writing.PARSE_REASONS[str(failed.exception)],category)


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self,outputs,**kwargs):return await harness.ServiceTests().run_evaluation(outputs,**kwargs)

    async def test_schema_has_four_explicit_rows_and_complete_writing_contract(self):
        result,trace,calls=await self.run_case([feedback()]);self.assertEqual(result.score,70)
        schema=service.WRITING_FEEDBACK_SCHEMA
        self.assertEqual([row['criterion'] for row in schema['criteria_reviews']],list(CRITERIA))
        self.assertEqual(set(schema['score_breakdown']),set(CRITERIA));self.assertEqual(len(schema['criteria_reviews']),4)
        system=calls[0]['messages'][0]['content']
        for contract in [service.WRITING_CRITERIA_CONTRACT,service.WRITING_TEXT_CONTRACT,service.WRITING_GROUNDING_CONTRACT]:self.assertIn(contract,system)
        for unwanted in ['Whisper','SERVER TRANSCRIPT','Speaking','pronunciation','student_visible_context']:self.assertNotIn(unwanted,system)
        self.assertEqual(calls[0]['response_format'],{'type':'json_object'});self.assertEqual(calls[0]['max_completion_tokens'],8000);self.assertEqual(calls[0]['extra_body'],{'reasoning_effort':'low'});self.assertNotIn('temperature',calls[0])
        self.assertEqual(json.loads(calls[0]['messages'][1]['content']),{'question':'Describe your morning.','student_answer':ANSWER})
        self.assertEqual(trace['stage'],'WRITING_SUCCESS')

    async def test_confirmed_categories_receive_only_fixed_targeted_repairs(self):
        for category in ['WRITING_CRITERIA_MISSING','WRITING_TEXT_INVALID']:
            bad=feedback()
            if category=='WRITING_CRITERIA_MISSING':bad['criteria_reviews']=bad['criteria_reviews'][:3]
            else:bad['strengths']=['']
            bad['feedback']='PRIVATE_PROVIDER_SENTINEL'
            result,trace,calls=await self.run_case([bad,feedback()])
            self.assertIsInstance(result,service.EvaluationResult);self.assertEqual(len(calls),2)
            self.assertEqual(trace['attempts'][0]['category'],category);self.assertTrue(trace['attempts'][1]['feedback_parsed'])
            repair=calls[1]['messages'][-1]['content']
            marker='CRITERIA_REVIEWS_MUST_CONTAIN_EXACTLY_FOUR_UNIQUE_ROWS' if category=='WRITING_CRITERIA_MISSING' else 'TEXT_FIELDS_MUST_MATCH_SCHEMA'
            self.assertIn(marker,repair);self.assertIn(service.WRITING_CRITERIA_CONTRACT,repair);self.assertIn(service.WRITING_TEXT_CONTRACT,repair)
            for private in ['PRIVATE_PROVIDER_SENTINEL',ANSWER,'Missing corrective criteria.','Invalid corrective feedback text.']:self.assertNotIn(private,repair)
            for private in ['PRIVATE_PROVIDER_SENTINEL',ANSWER]:self.assertNotIn(private,json.dumps(trace))

    async def test_two_confirmed_failures_no_third_attempt(self):
        first=feedback();first['criteria_reviews']=first['criteria_reviews'][:3]
        second=feedback();second['criteria_reviews'][0]['what_was_good']=''
        result,trace,calls=await self.run_case([first,second])
        self.assertIsInstance(result,ValueError);self.assertEqual(len(calls),2)
        self.assertEqual([a['category'] for a in trace['attempts']],['WRITING_CRITERIA_MISSING','WRITING_TEXT_INVALID'])

    async def test_repair_does_not_depend_on_diagnostics_and_writing_total_unchanged(self):
        bad=feedback();bad['criteria_reviews']=[];good=feedback();good['score']=13
        result,trace,calls=await self.run_case([bad,good],enabled=False)
        self.assertEqual(result.score,13);self.assertEqual(trace,{'stages':[]});self.assertEqual(len(calls),2)
        self.assertIn('CRITERIA_REVIEWS_MUST_CONTAIN_EXACTLY_FOUR_UNIQUE_ROWS',calls[1]['messages'][-1]['content'])

    async def test_legacy_speaking_provider_input_unchanged(self):
        from types import ModuleType
        import sys
        module=ModuleType('writing_contract_before');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/writing-contract-before-openai_service.py.txt').read_text(encoding='utf-8'),'before-writing-contract','exec'),module.__dict__)
            old,_,old_calls=await harness.ServiceTests().run_evaluation([feedback()],speaking=True,function=module._evaluate_productive)
            new,trace,new_calls=await self.run_case([feedback()],speaking=True)
            self.assertEqual(old_calls,new_calls);self.assertEqual(old.score,new.score);self.assertEqual(trace,{'stages':[]})
        finally:sys.modules.pop(module.__name__,None)


class RouteTests(unittest.TestCase):
    def fixture(self):
        test=harness.RouteTests();test.setUp();self.addCleanup(test.doCleanups);return test

    def test_both_confirmed_failures_safe_422_and_no_persistence(self):
        first=feedback();first['criteria_reviews']=first['criteria_reviews'][:3]
        second=feedback();second['feedback']=''
        result,traces,update,calls=self.fixture().run_case([first,second])
        self.assertEqual(result.status_code,422);self.assertEqual(result.json(),{'detail':'Please check the information and try again.'})
        self.assertEqual(calls.await_count,2);update.assert_not_called()
        self.assertEqual([a['category'] for a in traces[0]['attempts']],['WRITING_CRITERIA_MISSING','WRITING_TEXT_INVALID'])

    def test_second_valid_persists_same_owned_session_once(self):
        bad=feedback();bad['improvements']=['']
        result,traces,update,calls=self.fixture().run_case([bad,feedback()])
        self.assertEqual(result.status_code,200);self.assertEqual(calls.await_count,2);update.assert_called_once()
        self.assertEqual(update.call_args.kwargs['data']['writing_text'],ANSWER)
        self.assertTrue(traces[0]['attempts'][1]['feedback_parsed'])


class PreservationTests(unittest.TestCase):
    def test_scope_diagnostics_parser_and_other_skills_frozen(self):
        before=json.loads((ROOT/'docs/writing-contract-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(without_writing_morphology(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},{'backend/app/services/openai_service.py'})
        from generalization_remediation_test_support import before_remediation
        name='backend/app/services/openai_service.py'
        old=ast.parse((ROOT/'docs/writing-contract-before-openai_service.py.txt').read_text(encoding='utf-8'));new=ast.parse(before_remediation(name,(ROOT/name).read_bytes()))
        def functions(tree):return {n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name!='_evaluate_productive'}
        self.assertEqual(functions(old),functions(new))
