from speaking_native_preservation_support import request_before_native
from final_stabilization_test_support import historical_inventory
from tts_reuse_test_support import without_tts_reuse
"""Bounded semantic-rejection repair, real parser/verifier gates, mocked I/O."""
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import ModuleType
import sys
import unittest
from unittest.mock import patch
from app.core import evaluation_diagnostics as diag
from app.services import speaking_semantics as semantic,speaking_feedback as feedback
import test_speaking_s3 as fixtures
import test_speaking_evaluation_422 as route
from feedback_invented_test_support import without_invented_prompt
from feedback_faithful_test_support import without_feedback_faithful,without_field_role_policy

ROOT=Path(__file__).resolve().parents[2]
REASON='feedback_verifier_reason_code'
FAILED='feedback_verifier_failed_checks'
GENERIC='Feedback failed validation. Reassess the original transcript against the supplied task, source and rubric. Use real fragments, no invented errors/facts/praise and a consistent example answer.'


def mismatch():
    data=fixtures.decision('feedback',failed='scores_calibrated',reason='SCORE_MISMATCH')
    data['transcript_faithful']=False
    return data


class HandoffTests(unittest.IsolatedAsyncioTestCase):
    async def test_validated_negative_facts_pass_without_diagnostics(self):
        fake,call=fixtures.client([mismatch()]);rejection={};token=diag._current.set(None)
        try:result=await semantic.verify(fake,'feedback',{'transcript':'PRIVATE_TRANSCRIPT'},rejection=rejection)
        finally:diag._current.reset(token)
        self.assertIs(result,False);self.assertEqual(call.await_count,1)
        self.assertEqual(rejection,{'reason_code':'SCORE_MISMATCH','failed_checks':('transcript_faithful','scores_calibrated')})
        self.assertNotIn('PRIVATE',json.dumps(rejection))

    async def test_reused_collector_clears_on_accepted_or_invalid_verdict(self):
        for value in [fixtures.decision('feedback'),{},mismatch()|{'reason_code':'PRIVATE_REASON'}]:
            fake,_=fixtures.client([value]);rejection={'reason_code':'SCORE_MISMATCH','failed_checks':('scores_calibrated',)}
            try:result=await semantic.verify(fake,'feedback',{},rejection=rejection)
            except semantic.FeedbackVerifierUnavailable:result='invalid'
            self.assertEqual(rejection,{})
            self.assertIn(result,[True,'invalid'])

    async def test_verifier_policy_requests_boolean_and_errors_unchanged(self):
        module=ModuleType('calibration_before');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/feedback-calibration-before-speaking_semantics.py.txt').read_text(),'before-calibration','exec'),module.__dict__)
            for value in [fixtures.decision('feedback'),mismatch(),{},mismatch()|{'reason_code':'ACCEPTED'}]:
                outcomes=[];calls=[]
                for implementation in [module.verify,semantic.verify]:
                    fake,call=fixtures.client([value])
                    try:outcome=await implementation(fake,'feedback',{'transcript':'Synthetic transcript.'})
                    except Exception as error:outcome=(type(error).__name__,str(error),getattr(error,'category',None))
                    outcomes.append(outcome);calls.append(without_field_role_policy(call.call_args.kwargs))
                self.assertEqual(outcomes[0],outcomes[1]);self.assertEqual(request_before_native(calls[0]),request_before_native(calls[1]))
        finally:sys.modules.pop(module.__name__,None)


class RouteTests(unittest.TestCase):
    def run_case(self,outputs,*,enabled=True,broken_sink=False):
        fixture=route.EvaluationTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        persist=fixture.fixture.stack.enter_context(patch('app.routes.evaluate.supabase_update_one',side_effect=fixture.fixture.commit))
        fake,call=fixtures.client(outputs)
        with patch('app.services.openai_service._get_client',return_value=fake),patch.object(diag.settings,'GENERATION_DIAGNOSTICS',enabled):
            if broken_sink:
                with patch.object(diag,'_emit',side_effect=RuntimeError('PRIVATE_SINK')):response=fixture.run_evaluation()
            else:response=fixture.run_evaluation()
        return response,fixture,call,persist

    def test_confirmed_failure_receives_fixed_score_transcript_and_complete_schema_repair(self):
        result,fixture,call,persist=self.run_case([fixtures.feedback(),mismatch(),fixtures.feedback(),fixtures.decision('feedback')])
        self.assertEqual(result.status_code,200);self.assertEqual(call.await_count,4);persist.assert_called_once()
        repair=call.await_args_list[2].kwargs['messages'][-1]['content']
        for text in [feedback.SEMANTIC_STRUCTURE_REPAIR,feedback.SCORE_CALIBRATION_REPAIR,feedback.TRANSCRIPT_FAITHFUL_REPAIR,GENERIC]:
            self.assertIn(text,repair)
        for text in ['EXACTLY FOUR rows','content, grammar, vocabulary, organization','no omission, duplicate or extra criterion',
                     'SCORES_MUST_MATCH_OBSERVED_TRANSCRIPT_PERFORMANCE','ORIGINAL authoritative','no audio is available']:
            self.assertIn(text,repair)
        self.assertEqual(call.await_args_list[0].kwargs['messages'][:2],call.await_args_list[2].kwargs['messages'][:2])
        self.assertTrue(fixture.traces[-1]['attempts'][1]['semantic_accepted'])

    def test_repair_contains_no_rejected_content_identifiers_or_reasoning(self):
        bad=fixtures.feedback();bad['feedback']='PRIVATE_PROVIDER_SENTINEL'
        result,fixture,call,_=self.run_case([bad,mismatch(),fixtures.feedback(),fixtures.decision('feedback')])
        self.assertEqual(result.status_code,200)
        repair=call.await_args_list[2].kwargs['messages'][-1]['content']
        for value in ['PRIVATE_PROVIDER_SENTINEL',fixtures.TRANSCRIPT,fixtures.SOURCE,fixtures.TASK['question'],
                      fixture.fixture.row['id'],fixture.fixture.row['student_id']]:
            self.assertNotIn(value,repair);self.assertNotIn(value,json.dumps(fixture.traces))

    def test_latest_real_sequence_second_missing_criterion_safe_422_without_third_attempt(self):
        bad=fixtures.feedback();bad['criteria_reviews']=bad['criteria_reviews'][:3]
        result,fixture,call,persist=self.run_case([fixtures.feedback(),mismatch(),bad])
        self.assertEqual(result.status_code,422);self.assertEqual(call.await_count,3);persist.assert_not_called()
        trace=fixture.traces[-1];first,second=trace['attempts']
        self.assertEqual(first[REASON],'SCORE_MISMATCH')
        self.assertEqual(first[FAILED],['transcript_faithful','scores_calibrated'])
        self.assertEqual(second['category'],'FEEDBACK_CRITERIA_MISSING');self.assertFalse(second['feedback_parsed'])
        self.assertFalse(second['verifier_started']);self.assertFalse(trace['persistence_reached'])
        for record in [trace,second]:
            self.assertNotIn(REASON,record);self.assertNotIn(FAILED,record)

    def test_two_genuine_negative_verdicts_still_safe_422_no_persistence(self):
        result,fixture,call,persist=self.run_case([fixtures.feedback(),mismatch()]*2)
        self.assertEqual(result.status_code,422);self.assertEqual(call.await_count,4);persist.assert_not_called()
        for attempt in fixture.traces[-1]['attempts']:
            self.assertEqual(attempt['category'],'FEEDBACK_VERIFIER_REJECTED')
            self.assertEqual(attempt[REASON],'SCORE_MISMATCH');self.assertFalse(attempt['semantic_accepted'])

    def test_non_targeted_negative_gets_structure_plus_generic_without_score_repair(self):
        negative=fixtures.decision('feedback',failed='praise_supported',reason='UNSUPPORTED_PRAISE')
        result,_,call,_=self.run_case([fixtures.feedback(),negative,fixtures.feedback(),fixtures.decision('feedback')])
        self.assertEqual(result.status_code,200)
        repair=call.await_args_list[2].kwargs['messages'][-1]['content']
        self.assertIn(feedback.SEMANTIC_STRUCTURE_REPAIR,repair);self.assertIn(GENERIC,repair)
        self.assertNotIn('SCORES_MUST_MATCH_OBSERVED_TRANSCRIPT_PERFORMANCE',repair)
        self.assertNotIn('FEEDBACK_MUST_BE_FAITHFUL_TO_AUTHORITATIVE_TRANSCRIPT',repair)

    def test_targeted_repair_works_with_disabled_or_broken_diagnostics(self):
        for options in [{'enabled':False},{'broken_sink':True}]:
            result,fixture,call,persist=self.run_case([fixtures.feedback(),mismatch(),fixtures.feedback(),fixtures.decision('feedback')],**options)
            self.assertEqual(result.status_code,200);self.assertEqual(call.await_count,4);persist.assert_called_once()
            repair=call.await_args_list[2].kwargs['messages'][-1]['content']
            self.assertIn(feedback.SCORE_CALIBRATION_REPAIR,repair);self.assertIn(feedback.TRANSCRIPT_FAITHFUL_REPAIR,repair)
            self.assertEqual(fixture.traces,[])

    def test_no_hard_score_suppression_and_server_total_preserved(self):
        for scores,expected in [((95,94,93,92),94),((20,19,18,17),19),((0,0,0,2),1)]:
            result,_,call,persist=self.run_case([fixtures.feedback(),mismatch(),fixtures.feedback(scores),fixtures.decision('feedback')])
            self.assertEqual(result.status_code,200);self.assertEqual(result.json()['score'],expected)
            self.assertEqual(call.await_count,4);persist.assert_called_once()
            proposed=json.loads(call.await_args_list[3].kwargs['messages'][1]['content'])['proposed_feedback']
            self.assertEqual(proposed['score'],expected)

    def test_strict_score_types_matching_rows_and_acoustic_claims_remain_rejected(self):
        for value in [75.0,'75','75%',True,None,-1,101]:
            data=fixtures.feedback();data['score']=value
            with self.assertRaises(ValueError):feedback.parse(data,fixtures.TRANSCRIPT)
        data=fixtures.feedback();data['criteria_reviews'][0]['score']=89
        with self.assertRaisesRegex(ValueError,'Criterion score mismatch'):feedback.parse(data,fixtures.TRANSCRIPT)
        data=fixtures.feedback();data['feedback']='Your pronunciation is clear.'
        with self.assertRaisesRegex(ValueError,'Unsupported audio assessment'):feedback.parse(data,fixtures.TRANSCRIPT)


class PreservationTests(unittest.IsolatedAsyncioTestCase):
    async def test_valid_first_attempt_requests_results_and_budgets_identical(self):
        module=ModuleType('calibration_feedback_before');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/feedback-calibration-before-speaking_feedback.py.txt').read_text(),'before-feedback-calibration','exec'),module.__dict__)
            calls=[];results=[]
            for function in [module.evaluate,feedback.evaluate]:
                fake,call=fixtures.client([fixtures.feedback(),fixtures.decision('feedback')])
                with patch('app.services.openai_service._get_client',return_value=fake):
                    result=await function(fixtures.TASK['question'],fixtures.TRANSCRIPT,'B1')
                results.append(result.__dict__);calls.append([without_invented_prompt(entry.kwargs) for entry in call.await_args_list])
            self.assertEqual(results[0],results[1]);self.assertEqual(request_before_native(calls[0]),request_before_native(calls[1]))
            self.assertEqual(request_before_native(calls[1][0])['max_tokens'],2800);self.assertEqual(request_before_native(calls[1][1])['max_tokens'],600)
        finally:sys.modules.pop(module.__name__,None)

    async def test_production_scope_parser_and_old_repair_constants_frozen(self):
        before=json.loads((ROOT/'docs/feedback-calibration-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(without_tts_reuse(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},
            {'backend/app/services/speaking_feedback.py','backend/app/services/speaking_semantics.py'})
        for filename in ['speaking_feedback.py','speaking_semantics.py']:
            old=ast.parse((ROOT/'docs'/('feedback-calibration-before-'+filename+'.txt')).read_text())
            name='backend/app/services/'+filename
            new=ast.parse(without_feedback_faithful(name,(ROOT/name).read_bytes()).decode())
            funcs=lambda tree:{n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
            a,b=funcs(old),funcs(new)
            allowed={'evaluate'} if filename=='speaking_feedback.py' else {'verify','_verify'}
            for name in a:
                if name not in allowed:self.assertEqual(a[name],b[name],name)
            assigns=lambda tree:{n.targets[0].id:ast.dump(n) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
            a,b=assigns(old),assigns(new)
            for name in a:self.assertEqual(a[name],b[name],name)
