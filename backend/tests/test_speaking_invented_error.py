from speaking_native_preservation_support import request_before_native
from final_stabilization_test_support import historical_inventory
from tts_reuse_test_support import without_tts_reuse
"""Invented transcripts and mock verdicts: enforce contracts, not model intelligence."""
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS,ModuleType
import sys
import unittest
from unittest.mock import patch
from app.services import speaking_feedback as feedback,speaking_semantics as semantic
from speaking_runtime_identity_test_support import runtime_identity
import test_speaking_feedback_contract as contract
import test_speaking_s3 as fixtures
from feedback_invented_test_support import without_invented_prompt

ROOT=Path(__file__).resolve().parents[2]
MARKER='ONLY_REPORT_ERRORS_DEMONSTRATED_BY_AUTHORITATIVE_TRANSCRIPT'


def negative(*checks,reason='SCORE_MISMATCH'):
    return {'candidate_index':0,**{key:key not in checks for key in semantic.FEEDBACK_CHECKS},'reason_code':reason}


def positive():
    data=contract.good()
    data.update(feedback='You describe a daily action and a place.',improvements=[])
    return data


class GroundedFeedbackTests(unittest.TestCase):
    def fixture(self,transcript=contract.MODEL,task=None):
        test=contract.RouteTests();test.setUp();self.addCleanup(test.doCleanups)
        test.fixture.fixture.row=contract.established(test.fixture.fixture.row,transcript)
        if task:test.fixture.snapshot.update(task=task,instruction=task)
        return test

    def accepted(self,data,transcript=contract.MODEL,task=None):
        test=self.fixture(transcript,task)
        response,call=test.run_case([data,fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(call.await_count,2);test.persist.assert_called_once()
        self.assertEqual(json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])['transcript'],transcript)
        self.assertIn(feedback.ERROR_EVIDENCE_CONTRACT,call.await_args_list[0].kwargs['messages'][0]['content'])
        return test,call

    def denied(self,data,checks,transcript=contract.MODEL,reason='SCORE_MISMATCH'):
        test=self.fixture(transcript)
        response,call=test.run_case([data,negative(*checks,reason=reason)]*2)
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4)
        test.persist.assert_not_called();self.assertFalse(test.fixture.traces[-1]['persistence_reached'])
        self.assertEqual(len(test.fixture.traces[-1]['attempts']),2)
        return test,call

    def test_simple_grammatical_sentence_needs_no_invented_grammar_issue(self):
        data=positive();self.accepted(data)
        self.assertIsNone(data['criteria_reviews'][1]['issue'])
        self.assertIn('simple sentences, repetition, limited complexity',feedback.ERROR_EVIDENCE_CONTRACT)
        self.assertIn('grammatical informal wording and valid alternative phrasing',feedback.ERROR_EVIDENCE_CONTRACT)

    def test_correct_basic_vocabulary_can_have_limited_range_score_and_tip(self):
        data=positive();row=data['criteria_reviews'][2]
        row.update(score=60,practice_tip='Practice a wider range of plant-care words in another short description.')
        data['score_breakdown']['vocabulary']=60
        self.accepted(data);self.assertIsNone(row['issue']);self.assertIsNone(row['correction'])
        self.assertIn('distinguish demonstrably incorrect/inappropriate word use from limited range',feedback.ERROR_EVIDENCE_CONTRACT)

    def test_real_grammar_error_with_exact_evidence_can_pass(self):
        data=contract.good(issue=True);self.accepted(data,contract.LEARNER)
        self.assertIn(data['criteria_reviews'][1]['evidence_from_student_answer'],contract.LEARNER)

    def test_real_word_misuse_with_exact_evidence_can_pass(self):
        transcript='I drink my plants every morning. They grow near my window.'
        data=positive();data.update(feedback='You describe an action and place; use water for giving plants water.',improvements=['Use water as the verb for this action.'])
        data['criteria_reviews'][2].update(issue='Drink describes consuming liquid, not giving water to plants.',
            evidence_from_student_answer='I drink my plants every morning.',correction='I water my plants every morning.',
            explanation='Use water for giving plants water.',improved_example='I water my plants every morning.',
            practice_tip='Describe watering plants using water as a verb.')
        self.accepted(data,transcript)

    def test_all_no_issue_nulls_accepted_without_forcing_perfect_scores(self):
        data=positive();self.accepted(data)
        for row in data['criteria_reviews']:
            for key in ['issue','evidence_from_student_answer','correction','improved_example']:self.assertIsNone(row[key])
            self.assertLess(row['score'],100)

    def test_optional_exact_positive_evidence_parser_contract_is_preserved(self):
        data=positive();data['criteria_reviews'][0]['evidence_from_student_answer']='They grow near my window.'
        self.accepted(data)

    def test_exact_quote_does_not_make_a_style_preference_a_real_error(self):
        data=positive();row=data['criteria_reviews'][1]
        row.update(issue='This simple grammatical sentence is wrong because it is not sophisticated.',
            evidence_from_student_answer='I water my plants every morning.',correction='Each morning, I provide my plants with water.',
            improved_example='Each morning, I provide my plants with water.')
        # Structure alone passes; independent negative semantic verdict MUST still block.
        feedback.parse(data,contract.MODEL)
        test,_=self.denied(data,('transcript_faithful','no_invented_error'))
        self.assertTrue(test.fixture.traces[-1]['attempts'][0]['feedback_parsed'])

    def test_required_reason_omission_is_expressible_without_invented_local_quote(self):
        data=positive();data.update(feedback='You describe a daily action and place, but do not give the required reason.',
            improvements=['Add a reason for the routine.'])
        data['criteria_reviews'][0].update(explanation='The task asks for a reason as well as the description.',
            practice_tip='After the action, explain why you do it.')
        self.accepted(data,task='Describe your plant care routine and give a reason for it.')
        for key in ['issue','evidence_from_student_answer','correction','improved_example']:self.assertIsNone(data['criteria_reviews'][0][key])

    def test_global_organization_weakness_is_expressible_without_arbitrary_quote(self):
        transcript='I water my plants every morning. My window gets sunlight. First I check the soil.'
        data=positive();data.update(feedback='The order of the routine is difficult to follow because the first step is mentioned last.',
            improvements=['Present the routine in the order you perform it.'])
        data['criteria_reviews'][3].update(explanation='The first step is mentioned after the watering action.',
            practice_tip='Start with the soil check, then describe watering.')
        self.accepted(data,transcript,task='Describe your plant care routine in order.')
        for key in ['issue','evidence_from_student_answer','correction','improved_example']:self.assertIsNone(data['criteria_reviews'][3][key])

    def test_model_answer_extra_reason_does_not_create_required_omission(self):
        data=positive();data['improved_version']=contract.MODEL+' I check the soil so I know when to water.'
        self.accepted(data)
        bad=copy.deepcopy(data);bad['feedback']='You failed to explain a reason required by this task.'
        self.denied(bad,('transcript_faithful','no_invented_error'),reason='UNGROUNDED')

    def test_invented_praise_is_still_rejected(self):
        data=positive();data['strengths']=['You correctly used the word horticulture.']
        self.denied(data,('transcript_faithful','praise_supported'),reason='UNSUPPORTED_PRAISE')

    def test_repair_selected_by_failed_check_regardless_broad_reason(self):
        for reason in semantic.REASONS:
            if reason=='ACCEPTED':continue
            test=self.fixture();response,call=test.run_case([positive(),negative('no_invented_error',reason=reason),positive(),fixtures.decision('feedback')])
            self.assertEqual(response.status_code,200)
            repair=call.await_args_list[2].kwargs['messages'][-1]['content']
            self.assertIn(feedback.INVENTED_ERROR_REPAIR,repair)
            self.assertIn('EXACTLY FOUR rows',repair)
            self.assertEqual(feedback.SCORE_CALIBRATION_REPAIR in repair,reason=='SCORE_MISMATCH')

    def test_unrelated_failed_check_does_not_activate_invented_error_repair(self):
        for check in semantic.FEEDBACK_CHECKS:
            if check=='no_invented_error':continue
            self.assertNotIn(MARKER,feedback._semantic_repair({'reason_code':'UNGROUNDED','failed_checks':(check,)}))

    def test_repair_does_not_depend_on_diagnostics_sink(self):
        for options in [{'enabled':False},{'broken_sink':True}]:
            test=self.fixture();response,call=test.run_case([positive(),negative('no_invented_error'),positive(),fixtures.decision('feedback')],**options)
            self.assertEqual(response.status_code,200);self.assertEqual(call.await_count,4);test.persist.assert_called_once()
            self.assertIn(MARKER,call.await_args_list[2].kwargs['messages'][-1]['content']);self.assertEqual(test.fixture.traces,[])

    def test_fixed_repair_contains_no_student_provider_or_session_text(self):
        data=positive();data['feedback']='PRIVATE_REJECTED_PROVIDER_SENTINEL'
        test=self.fixture();response,call=test.run_case([data,negative('no_invented_error'),positive(),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200)
        repair=call.await_args_list[2].kwargs['messages'][-1]['content']
        for private in [data['feedback'],contract.MODEL,test.fixture.snapshot['task'],test.fixture.fixture.row['id']]:
            self.assertNotIn(private,repair);self.assertNotIn(private,json.dumps(test.fixture.traces))
        self.assertIn('exact transcript quote proves only',repair)

    def test_latest_real_semantic_shape_keeps_score_and_field_role_repairs(self):
        verdict=negative('transcript_faithful','no_invented_error')
        self.assertTrue(verdict['scores_calibrated'])
        test=self.fixture();response,call=test.run_case([positive(),verdict,positive(),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);test.persist.assert_called_once()
        repair=call.await_args_list[2].kwargs['messages'][-1]['content']
        for fixed in [feedback.INVENTED_ERROR_REPAIR,feedback.SCORE_CALIBRATION_REPAIR,feedback.TRANSCRIPT_FAITHFUL_REPAIR,semantic.FEEDBACK_FIELD_ROLE_CONTRACT]:self.assertIn(fixed,repair)
        self.assertEqual(test.fixture.traces[-1]['attempts'][0]['feedback_verifier_failed_checks'],['transcript_faithful','no_invented_error'])

    def test_each_of_twelve_negative_checks_still_blocks_persistence(self):
        for check in semantic.FEEDBACK_CHECKS:
            self.denied(positive(),(check,),reason='UNCERTAIN')

    def test_second_candidate_is_not_accepted_without_verifier_acceptance(self):
        test=self.fixture();response,call=test.run_case([positive(),negative('no_invented_error'),positive(),{}])
        self.assertNotEqual(response.status_code,200);self.assertEqual(call.await_count,4);test.persist.assert_not_called()

    def test_provider_invalid_then_latest_negative_shape_is_bounded_422(self):
        test=self.fixture();fake,call=fixtures.client([positive(),negative('transcript_faithful','no_invented_error')])
        invalid=NS(choices=[NS(message=NS(content='not valid JSON'),finish_reason='stop')])
        valid=call.side_effect;call.side_effect=[invalid,*valid]
        with patch('app.services.openai_service._get_client',return_value=fake):response=test.fixture.run_evaluation()
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,3);test.persist.assert_not_called()
        first,second=test.fixture.traces[-1]['attempts']
        self.assertEqual(first['category'],'PROVIDER_RESPONSE_INVALID');self.assertFalse(first['provider_returned']);self.assertFalse(first['verifier_started'])
        self.assertEqual(second['category'],'FEEDBACK_VERIFIER_REJECTED');self.assertTrue(second['feedback_parsed'])
        self.assertEqual(second['feedback_verifier_failed_checks'],['transcript_faithful','no_invented_error'])


class PreservationTests(unittest.IsolatedAsyncioTestCase):
    async def test_before_after_requests_results_budgets_identical_except_new_contract(self):
        module=ModuleType('invented_before');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/feedback-invented-before-speaking_feedback.py.txt').read_text(),'before-invented-error','exec'),module.__dict__)
            calls=[];results=[]
            for function in [module.evaluate,feedback.evaluate]:
                fake,call=fixtures.client([positive(),fixtures.decision('feedback')])
                with patch('app.services.openai_service._get_client',return_value=fake) as get_client:
                    result=await function('Describe your plant care routine.',contract.MODEL,'B1')
                get_client.assert_called_once_with(max_retries=0,timeout=60.0)
                results.append(result.__dict__);calls.append([without_invented_prompt(entry.kwargs) for entry in call.await_args_list])
            self.assertEqual(results[0],results[1]);self.assertEqual([request_before_native(p) for p in calls[0]],[request_before_native(p) for p in calls[1]])
            self.assertEqual(request_before_native(calls[1][0])['max_tokens'],2800);self.assertEqual(request_before_native(calls[1][1])['max_tokens'],600)
        finally:sys.modules.pop(module.__name__,None)

    async def test_only_feedback_production_file_changed_all_old_constants_and_parser_frozen(self):
        before=json.loads((ROOT/'docs/feedback-invented-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(without_tts_reuse(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({name for name in set(before)|set(now) if before.get(name)!=now.get(name)},{'backend/app/services/speaking_feedback.py'})
        old=ast.parse((ROOT/'docs/feedback-invented-before-speaking_feedback.py.txt').read_text())
        from speaking_phase3_test_support import before_phase3
        new=ast.parse(before_phase3('backend/app/services/speaking_feedback.py',(ROOT/'backend/app/services/speaking_feedback.py').read_bytes()))
        assigns=lambda tree:{n.targets[0].id:ast.dump(n) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
        a,b=assigns(old),assigns(new)
        for name in a:self.assertEqual(a[name],b[name],name)
        funcs=lambda tree:{n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        self.assertEqual(funcs(old)['parse'],funcs(new)['parse'])
        from speaking_phase3_test_support import identity_before_phase3
        self.assertEqual(identity_before_phase3(runtime_identity()),json.loads((ROOT/'docs/feedback-invented-identity-expected.json').read_text()))

    async def test_exact_function_delta_is_only_primary_policy_and_fixed_check_repair(self):
        old=ast.parse((ROOT/'docs/feedback-invented-before-speaking_feedback.py.txt').read_text())
        from speaking_phase3_test_support import before_phase3
        new=ast.parse(before_phase3('backend/app/services/speaking_feedback.py',(ROOT/'backend/app/services/speaking_feedback.py').read_bytes()))
        hook=ast.parse("if 'no_invented_error' in rejection.get('failed_checks',()):repair+=INVENTED_ERROR_REPAIR").body[0]
        primary=ast.parse("system+=' '+ERROR_EVIDENCE_CONTRACT").body[0]
        removed=[]
        class Normalize(ast.NodeTransformer):
            def visit_Assign(self,node):
                if isinstance(node.targets[0],ast.Name) and node.targets[0].id in {'ERROR_EVIDENCE_CONTRACT','INVENTED_ERROR_REPAIR'}:
                    removed.append(node.targets[0].id);return None
                return self.generic_visit(node)
            def visit_If(self,node):
                if ast.dump(node)==ast.dump(hook):removed.append('repair');return None
                return self.generic_visit(node)
            def visit_AugAssign(self,node):
                if ast.dump(node)==ast.dump(primary):removed.append('primary');return None
                return self.generic_visit(node)
        self.assertEqual(ast.dump(old),ast.dump(Normalize().visit(new)))
        self.assertEqual(set(removed),{'ERROR_EVIDENCE_CONTRACT','INVENTED_ERROR_REPAIR','repair','primary'})
