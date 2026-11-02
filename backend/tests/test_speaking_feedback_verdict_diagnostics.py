from speaking_native_preservation_support import request_before_native
from final_stabilization_test_support import historical_inventory
from tts_reuse_test_support import without_tts_reuse
"""Safe fixed feedback-verdict facts only; real gates/routes, mocked I/O."""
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
from app.services import speaking_semantics as semantic
import test_speaking_s3 as fixtures
import test_speaking_evaluation_422 as route
from feedback_calibration_test_support import without_feedback_calibration
from feedback_faithful_test_support import without_field_role_policy

ROOT=Path(__file__).resolve().parents[2]
REASON='feedback_verifier_reason_code'
FAILED='feedback_verifier_failed_checks'


def negative(reason='INVALID_CORRECTION',checks=('corrections_real',)):
    return {'candidate_index':0,**{key:key not in checks for key in semantic.FEEDBACK_CHECKS},'reason_code':reason}


class VerifierTests(unittest.IsolatedAsyncioTestCase):
    async def case(self,verdict):
        fake,call=fixtures.client([verdict]);trace={'stages':[]};token=diag._current.set(trace)
        try:
            diag.observe(attempt=1)
            try:result=await semantic.verify(fake,'feedback',{'transcript':'PRIVATE_TRANSCRIPT_SENTINEL'})
            except Exception as error:result=error
            return result,trace,call
        finally:diag._current.reset(token)

    async def test_accepted_verdict_has_no_rejection_metadata(self):
        result,trace,call=await self.case(fixtures.decision('feedback'))
        self.assertIs(result,True);self.assertEqual(call.await_count,1)
        for record in [trace,*trace['attempts']]:
            self.assertNotIn(REASON,record);self.assertNotIn(FAILED,record)

    async def test_invalid_correction_records_exact_single_check(self):
        result,trace,_=await self.case(negative())
        self.assertIs(result,False)
        for record in [trace,*trace['attempts']]:
            self.assertEqual(record[REASON],'INVALID_CORRECTION');self.assertEqual(record[FAILED],['corrections_real'])

    async def test_multiple_false_checks_are_complete_and_canonical(self):
        names=('scores_calibrated','explanations_match','corrections_real')
        result,trace,_=await self.case(negative(checks=names))
        self.assertIs(result,False)
        self.assertEqual(trace[FAILED],[key for key in semantic.FEEDBACK_CHECKS if key in names])

    async def test_praise_score_uncertain_and_all_negative_reason_enums(self):
        for reason in semantic.REASONS:
            if reason=='ACCEPTED':continue
            checks=('praise_supported',) if reason=='UNSUPPORTED_PRAISE' else ('scores_calibrated',) if reason=='SCORE_MISMATCH' else ('corrections_real',)
            result,trace,_=await self.case(negative(reason,checks))
            self.assertIs(result,False);self.assertEqual(trace[REASON],reason);self.assertEqual(trace[FAILED],list(checks))

    async def test_invalid_schema_or_consistency_never_manufactures_reason(self):
        accepted=fixtures.decision('feedback')
        for value,category in [
            ({},'FEEDBACK_VERIFIER_SCHEMA_INVALID'),
            (accepted|{'PRIVATE_EXTRA':'PRIVATE_BODY'},'FEEDBACK_VERIFIER_SCHEMA_INVALID'),
            (accepted|{'reason_code':'PRIVATE_REASON'},'FEEDBACK_VERIFIER_SCHEMA_INVALID'),
            (accepted|{'corrections_real':False},'FEEDBACK_VERIFIER_VERDICT_INVALID'),
            (accepted|{'reason_code':'UNCERTAIN'},'FEEDBACK_VERIFIER_VERDICT_INVALID'),
        ]:
            result,trace,_=await self.case(value)
            self.assertIsInstance(result,semantic.FeedbackVerifierUnavailable)
            self.assertEqual(result.category,category)
            for record in [trace,*trace['attempts']]:
                self.assertNotIn(REASON,record);self.assertNotIn(FAILED,record)

    async def test_before_after_boolean_exception_and_provider_requests_identical(self):
        module=ModuleType('feedback_verdict_before');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/feedback-verdict-diag-before-speaking_semantics.py.txt').read_text(),'before-verdict-diagnostics','exec'),module.__dict__)
            for value in [fixtures.decision('feedback'),negative(),negative('SCORE_MISMATCH',('scores_calibrated',)),{}]:
                outcomes=[];requests=[]
                for implementation in [module.verify,semantic.verify]:
                    fake,call=fixtures.client([value])
                    try:outcome=await implementation(fake,'feedback',{'transcript':'Synthetic transcript.'})
                    except Exception as error:outcome=(type(error).__name__,str(error),getattr(error,'category',None))
                    outcomes.append(outcome);requests.append(without_field_role_policy(call.call_args.kwargs))
                self.assertEqual(outcomes[0],outcomes[1]);self.assertEqual(request_before_native(requests[0]),request_before_native(requests[1]))
        finally:sys.modules.pop(module.__name__,None)


class IsolationTests(unittest.TestCase):
    def test_attempt_start_clears_latest_but_preserves_previous_record(self):
        trace={'stages':[]};token=diag._current.set(trace)
        try:
            diag.observe(attempt=1);diag.feedback_rejection('INVALID_CORRECTION',['corrections_real'])
            diag.observe(attempt=2)
            self.assertNotIn(REASON,trace);self.assertNotIn(FAILED,trace)
            self.assertNotIn(REASON,trace['attempts'][1])
            self.assertEqual(trace['attempts'][0][REASON],'INVALID_CORRECTION')
            diag.feedback_rejection('SCORE_MISMATCH',['scores_calibrated'])
            self.assertEqual(trace['attempts'][1][REASON],'SCORE_MISMATCH')
            self.assertEqual(trace[FAILED],['scores_calibrated'])
            self.assertEqual(trace['attempts'][0][FAILED],['corrections_real'])
        finally:diag._current.reset(token)

    def test_private_unknown_duplicate_empty_and_oversized_metadata_rejected(self):
        for reason,names in [('PRIVATE_REASON',['corrections_real']),('INVALID_CORRECTION',['PRIVATE_CHECK']),
            ('INVALID_CORRECTION',[]),('INVALID_CORRECTION',['corrections_real']*20),
            ('INVALID_CORRECTION',['corrections_real']*2),('INVALID_CORRECTION',[True]),
            ([],['corrections_real']),('ACCEPTED',['corrections_real'])]:
            trace={'stages':[]};token=diag._current.set(trace)
            try:
                diag.observe(attempt=1);diag.feedback_rejection(reason,names)
                diag.observe(feedback_verifier_reason_code='PRIVATE_REASON',feedback_verifier_failed_checks=['PRIVATE_CHECK'],transcript='PRIVATE')
                self.assertNotIn(REASON,trace);self.assertNotIn(FAILED,trace)
                self.assertNotIn('PRIVATE',json.dumps(trace))
            finally:diag._current.reset(token)

    def test_recorded_lists_are_copies_and_unavailable_trace_is_safe(self):
        trace={'stages':[]};token=diag._current.set(trace)
        try:
            diag.observe(attempt=1);names=['corrections_real'];diag.feedback_rejection('INVALID_CORRECTION',names)
            names.append('PRIVATE')
            trace[FAILED].append('LOCAL_TEST_MUTATION')
            self.assertEqual(trace['attempts'][0][FAILED],['corrections_real'])
        finally:diag._current.reset(token)
        for state in [None,object()]:
            token=diag._current.set(state)
            try:diag.feedback_rejection('INVALID_CORRECTION',['corrections_real'])
            finally:diag._current.reset(token)


class RouteTests(unittest.TestCase):
    def setup_case(self):
        fixture=route.EvaluationTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        persist=fixture.fixture.stack.enter_context(patch('app.routes.evaluate.supabase_update_one',side_effect=fixture.fixture.commit))
        return fixture,persist

    def run_case(self,verdicts,*,enabled=True,broken_sink=False):
        fixture,persist=self.setup_case()
        outputs=[]
        for value in verdicts:outputs.extend([fixtures.feedback(),value])
        fake,call=fixtures.client(outputs)
        with patch('app.services.openai_service._get_client',return_value=fake),patch.object(diag.settings,'GENERATION_DIAGNOSTICS',enabled):
            if broken_sink:
                with patch.object(diag,'_emit',side_effect=RuntimeError('PRIVATE_SINK')):response=fixture.run_evaluation()
            else:response=fixture.run_evaluation()
        return response,fixture,call,persist

    def test_two_rejections_record_own_reason_without_persistence_or_extra_calls(self):
        response,fixture,call,persist=self.run_case([negative(),negative('SCORE_MISMATCH',('scores_calibrated',))])
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4);persist.assert_not_called()
        trace=fixture.traces[-1];self.assertFalse(trace['persistence_reached'])
        first,second=trace['attempts']
        self.assertEqual(first[REASON],'INVALID_CORRECTION');self.assertEqual(second[REASON],'SCORE_MISMATCH')
        self.assertEqual(first[FAILED],['corrections_real']);self.assertEqual(second[FAILED],['scores_calibrated'])
        for record in [first,second]:
            self.assertEqual(record['category'],'FEEDBACK_VERIFIER_REJECTED')
            self.assertTrue(record['feedback_parsed']);self.assertTrue(record['verifier_verdict_valid'])
            self.assertFalse(record['semantic_accepted'])
        repair=call.await_args_list[2].kwargs['messages'][-1]['content']
        self.assertIn('SEMANTIC_RETRY_MUST_PRESERVE_COMPLETE_FEEDBACK_SCHEMA',repair)
        self.assertIn('Feedback failed validation.',repair)
        self.assertNotIn('INVALID_CORRECTION',repair);self.assertNotIn('scores_calibrated',repair)

    def test_rejected_then_accepted_persists_once_and_has_no_stale_latest_reason(self):
        response,fixture,call,persist=self.run_case([negative(),fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(call.await_count,4);persist.assert_called_once()
        trace=fixture.traces[-1]
        self.assertEqual(trace['attempts'][0][REASON],'INVALID_CORRECTION')
        for record in [trace,trace['attempts'][1]]:
            self.assertNotIn(REASON,record);self.assertNotIn(FAILED,record)
        self.assertTrue(trace['attempts'][1]['semantic_accepted']);self.assertTrue(trace['persistence_succeeded'])

    def test_disabled_and_broken_sink_keep_same_accepted_and_rejected_behavior(self):
        for options in [{'enabled':False},{'broken_sink':True}]:
            for second,status in [(negative(),422),(fixtures.decision('feedback'),200)]:
                response,fixture,call,persist=self.run_case([negative(),second],**options)
                self.assertEqual(response.status_code,status);self.assertEqual(call.await_count,4)
                self.assertEqual(persist.call_count,1 if status==200 else 0)
                self.assertEqual(fixture.traces,[])

    def test_invalid_second_verdict_clears_old_reason_and_preserves_502(self):
        response,fixture,call,persist=self.run_case([negative(),{}])
        self.assertEqual(response.status_code,502);self.assertEqual(call.await_count,4);persist.assert_not_called()
        trace=fixture.traces[-1]
        self.assertEqual(trace['attempts'][1]['category'],'FEEDBACK_VERIFIER_SCHEMA_INVALID')
        for record in [trace,trace['attempts'][1]]:
            self.assertNotIn(REASON,record);self.assertNotIn(FAILED,record)

    def test_no_private_feedback_transcript_source_or_identifiers_in_trace(self):
        response,fixture,_,_=self.run_case([negative(),negative('UNCERTAIN',tuple(semantic.FEEDBACK_CHECKS))])
        self.assertEqual(response.status_code,422)
        traces=copy.deepcopy(fixture.traces)
        for item in traces:
            self.assertEqual(item.pop('session_id'),str(fixture.fixture.row['id']))
        # Only the explicitly authorized root correlation ID is exempt.
        trace=json.dumps(traces)
        data=fixtures.feedback()
        private=[fixtures.SOURCE,fixtures.TRANSCRIPT,fixtures.TASK['question'],data['feedback'],
                 data['improved_version'],*data['strengths'],*data['improvements'],
                 fixture.fixture.row['id'],fixture.fixture.row['student_id']]
        for value in private:self.assertNotIn(value,trace)


class PreservationTests(unittest.TestCase):
    def test_semantics_whole_ast_identical_after_removing_exact_observation(self):
        before=ast.parse((ROOT/'docs/feedback-verdict-diag-before-speaking_semantics.py.txt').read_text())
        current=ast.parse(without_feedback_calibration('backend/app/services/speaking_semantics.py',(ROOT/'backend/app/services/speaking_semantics.py').read_bytes()).decode())
        hook=ast.parse("if kind=='feedback' and not result:\n evaluation_diag.feedback_rejection(data['reason_code'],[key for key in checks if not data[key]])").body[0]
        removed=[]
        class RemoveHook(ast.NodeTransformer):
            def visit_If(self,node):
                if ast.dump(node)==ast.dump(hook):removed.append(True);return None
                return self.generic_visit(node)
        self.assertEqual(ast.dump(before),ast.dump(RemoveHook().visit(current)))
        self.assertEqual(len(removed),1)

    def test_exact_production_scope_and_diagnostics_function_preservation(self):
        before=json.loads((ROOT/'docs/feedback-verdict-diag-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(without_feedback_calibration(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},
            {'backend/app/services/speaking_semantics.py','backend/app/core/evaluation_diagnostics.py'})
        old=ast.parse((ROOT/'docs/feedback-verdict-diag-before-evaluation_diagnostics.py.txt').read_text())
        new=ast.parse((ROOT/'backend/app/core/evaluation_diagnostics.py').read_text())
        functions=lambda tree:{n.name:ast.dump(n) for n in tree.body if isinstance(n,ast.FunctionDef) and n.name not in {'observe','feedback_rejection'}}
        self.assertEqual(functions(old),functions(new))
