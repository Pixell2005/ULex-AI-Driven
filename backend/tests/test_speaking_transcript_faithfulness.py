from speaking_native_preservation_support import request_before_native
from final_stabilization_test_support import historical_inventory
from tts_reuse_test_support import without_tts_reuse
"""Field-role prompt contract and mandatory gates; synthetic semantic verdicts only."""
from feedback_invented_test_support import without_feedback_invented
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import ModuleType
import sys
import unittest
from app.services import speaking_feedback as feedback,speaking_semantics as semantic
from speaking_runtime_identity_test_support import runtime_identity
import test_speaking_feedback_contract as contract
import test_speaking_s3 as fixtures

ROOT=Path(__file__).resolve().parents[2]


def rejected(checks,reason='SCORE_MISMATCH'):
    return {'candidate_index':0,**{key:key not in checks for key in semantic.FEEDBACK_CHECKS},'reason_code':reason}


class FieldRoleTests(unittest.TestCase):
    def fixture(self,*,task=None,instruction=None):
        test=contract.RouteTests();test.setUp();self.addCleanup(test.doCleanups)
        if task:test.fixture.snapshot['task']=task
        if instruction:test.fixture.snapshot['instruction']=instruction
        return test

    def accepted(self,data,**kwargs):
        test=self.fixture(**kwargs)
        response,call=test.run_case([data,fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(call.await_count,2)
        self.assertEqual(test.persist.call_count,1)
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertEqual(payload['transcript'],contract.LEARNER)
        self.assertTrue(test.fixture.traces[-1]['attempts'][0]['semantic_accepted'])
        return test,call,payload

    def test_real_issue_exact_evidence_and_new_corrected_words_are_permitted(self):
        data=contract.good(issue=True)
        row=data['criteria_reviews'][1]
        self.assertIn(row['evidence_from_student_answer'],contract.LEARNER)
        for name in ['correction','explanation','improved_example']:
            self.assertNotIn(row[name],contract.LEARNER)
        _,call,_=self.accepted(data)
        policy=call.await_args_list[1].kwargs['messages'][0]['content']
        self.assertIn(semantic.FEEDBACK_FIELD_ROLE_CONTRACT,policy)
        for phrase in ['not whether generated guidance was already spoken','GROUND STUDENT-RESPONSE CLAIMS',
                       'NOT a field-wide exemption','Keep each check independent']:
            self.assertIn(phrase,policy)

    def test_model_answer_can_add_relevant_guidance_not_attributed_to_student(self):
        data=contract.good(issue=True)
        data['improved_version']='I water my plants every morning. I check the soil so I can decide when to water them.'
        self.assertNotIn(data['improved_version'],contract.LEARNER)
        _,call,_=self.accepted(data)
        policy=call.await_args_list[1].kwargs['messages'][0]['content']
        self.assertIn('an additional relevant reason/example may be legitimate model guidance',policy)
        self.assertIn('Never present generated wording as an original Student quote or achievement',policy)

    def test_prospective_tip_from_task_goal_need_not_be_spoken(self):
        data=contract.good(issue=True)
        data['criteria_reviews'][0]['practice_tip']='Try adding one specific reason after your main idea.'
        _,call,_=self.accepted(data,task='Describe how you care for your plants and give one reason.',instruction='Explain one daily activity and why it matters.')
        policy=call.await_args_list[1].kwargs['messages'][0]['content']
        self.assertIn('real observed weakness OR an explicit productive task goal',policy)
        self.assertIn('unrelated generic coaching fails',policy)

    def test_fabricated_vocabulary_praise_remains_rejected(self):
        data=contract.good(issue=True);data['strengths']=['You used the technical word horticulture.']
        self.assertNotIn('horticulture',contract.LEARNER)
        negative=rejected(('transcript_faithful','praise_supported'),'UNSUPPORTED_PRAISE')
        test=self.fixture();response,call=test.run_case([data,negative]*2)
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4);test.persist.assert_not_called()

    def test_unrequired_omission_claim_is_rejected(self):
        data=contract.good(issue=True);data['feedback']='You omitted the flower colors required by the task.'
        test=self.fixture(task='Describe how you care for your plants.',instruction='Give two related details.')
        response,call=test.run_case([data,rejected(('transcript_faithful',),'UNGROUNDED')]*2)
        self.assertEqual(response.status_code,422);test.persist.assert_not_called();self.assertEqual(call.await_count,4)

    def test_actual_required_omission_can_be_faithful(self):
        data=contract.good(issue=True);data['feedback']='You describe a daily action and place, but do not explain a reason for the care routine.'
        _,call,_=self.accepted(data,task='Describe your plant care routine and explain one reason for it.',instruction='Give one reason for your daily action.')
        policy=call.await_args_list[1].kwargs['messages'][0]['content']
        self.assertIn('public task explicitly required that component AND the transcript genuinely lacks it',policy)
        self.assertIn('Extra detail in a model answer does not establish a Student omission',policy)

    def test_guidance_field_with_fabricated_student_attribution_is_not_exempt(self):
        data=contract.good(issue=True)
        data['criteria_reviews'][0]['practice_tip']='Because you described soil chemistry, explain a related example next time.'
        test=self.fixture();response,call=test.run_case([data,rejected(('transcript_faithful',),'UNGROUNDED')]*2)
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4);test.persist.assert_not_called()

    def test_guidance_checks_still_reject_even_with_faithful_student_claims(self):
        for check in ['corrections_real','explanations_match','improved_answer_relevant','improved_answer_consistent','source_claims_supported']:
            data=contract.good(issue=True);negative=rejected((check,),'INVALID_CORRECTION')
            self.assertTrue(negative['transcript_faithful'])
            test=self.fixture();response,call=test.run_case([data,negative]*2)
            self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4);test.persist.assert_not_called()

    def test_latest_shape_only_faithfulness_false_is_valid_negative_not_score_error(self):
        negative=rejected(('transcript_faithful',),'SCORE_MISMATCH')
        self.assertTrue(negative['scores_calibrated'])
        self.assertIs(semantic.verdict(negative,semantic.FEEDBACK_CHECKS),False)
        test=self.fixture();response,call=test.run_case([contract.good(issue=True),negative]*2)
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4);test.persist.assert_not_called()
        for attempt in test.fixture.traces[-1]['attempts']:
            self.assertEqual(attempt['feedback_verifier_failed_checks'],['transcript_faithful'])
            self.assertEqual(attempt['category'],'FEEDBACK_VERIFIER_REJECTED')

    def test_second_candidate_requires_acceptance_and_shared_role_repair_is_private_safe(self):
        data=contract.good(issue=True);first=rejected(('transcript_faithful','scores_calibrated'))
        test=self.fixture();response,call=test.run_case([data,first,data,fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(call.await_count,4);test.persist.assert_called_once()
        repair=call.await_args_list[2].kwargs['messages'][-1]['content']
        for fixed in [feedback.SCORE_CALIBRATION_REPAIR,feedback.SEMANTIC_STRUCTURE_REPAIR,semantic.FEEDBACK_FIELD_ROLE_CONTRACT]:
            self.assertIn(fixed,repair)
        traces=copy.deepcopy(test.fixture.traces)
        for item in traces:
            self.assertEqual(item.pop('session_id'),str(test.fixture.fixture.row['id']))
        for private in [contract.LEARNER,contract.MODEL,data['feedback'],test.fixture.snapshot['task'],test.fixture.fixture.row['id']]:
            self.assertNotIn(private,repair);self.assertNotIn(private,json.dumps(traces))
        self.assertNotIn('feedback_verifier_reason_code',test.fixture.traces[-1]['attempts'][1])

    def test_positive_only_and_acoustic_prohibition_unchanged(self):
        positive=contract.good(issue=False)
        positive['feedback']='You describe a clear daily action and a place.'
        positive['improvements']=[]
        test=self.fixture()
        test.fixture.fixture.row=contract.established(test.fixture.fixture.row,contract.MODEL)
        response,call=test.run_case([positive,fixtures.decision('feedback')])
        self.assertEqual(response.status_code,200);self.assertEqual(call.await_count,2);test.persist.assert_called_once()
        data=contract.good(issue=True);data['feedback']='Your pronunciation is accurate.'
        test=self.fixture();response,call=test.run_case([data,data])
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,2);test.persist.assert_not_called()


class PreservationTests(unittest.IsolatedAsyncioTestCase):
    async def test_entire_semantic_module_unchanged_except_explicit_role_contract(self):
        old=ast.parse((ROOT/'docs/feedback-faithful-before-speaking_semantics.py.txt').read_text())
        from four_skill_test_support import before_four_skill
        new=ast.parse(before_four_skill('backend/app/services/speaking_semantics.py',
            (ROOT/'backend/app/services/speaking_semantics.py').read_bytes()))
        hook=ast.parse("if kind=='feedback':system+=' '+FEEDBACK_FIELD_ROLE_CONTRACT").body[0]
        removed=[]
        class RemoveRoleContract(ast.NodeTransformer):
            def visit_Assign(self,node):
                if any(isinstance(target,ast.Name) and target.id=='FEEDBACK_FIELD_ROLE_CONTRACT' for target in node.targets):
                    removed.append('constant');return None
                return self.generic_visit(node)
            def visit_If(self,node):
                if ast.dump(node)==ast.dump(hook):removed.append('hook');return None
                return self.generic_visit(node)
        self.assertEqual(ast.dump(old),ast.dump(RemoveRoleContract().visit(new)))
        self.assertEqual(sorted(removed),['constant','hook'])

    async def test_task_verifier_request_and_result_are_identical(self):
        module=ModuleType('faithful_before');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/feedback-faithful-before-speaking_semantics.py.txt').read_text(),'before-faithfulness','exec'),module.__dict__)
            calls=[];results=[]
            for function in [module.verify,semantic.verify]:
                fake,call=fixtures.client([fixtures.decision()])
                results.append(await function(fake,'task',{'candidate_index':0,'level':'B1'}))
                calls.append(copy.deepcopy(call.call_args.kwargs))
            from architecture_repair_test_support import before_architecture_task_prompt
            self.assertEqual(results,[True,True]);self.assertEqual(request_before_native(calls[0]),request_before_native(before_architecture_task_prompt(calls[1])))
        finally:sys.modules.pop(module.__name__,None)

    async def test_exact_scope_score_calibration_other_functions_constants_and_identity_frozen(self):
        before=json.loads((ROOT/'docs/feedback-faithful-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(without_tts_reuse(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},
                         {'backend/app/services/speaking_feedback.py','backend/app/services/speaking_semantics.py'})
        for filename in ['speaking_feedback.py','speaking_semantics.py']:
            old=ast.parse((ROOT/'docs'/('feedback-faithful-before-'+filename+'.txt')).read_text())
            name='backend/app/services/'+filename
            new=ast.parse(without_feedback_invented(name,(ROOT/name).read_bytes()).decode())
            funcs=lambda tree:{n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
            a,b=funcs(old),funcs(new)
            for name in a:
                if name!='_verify':self.assertEqual(a[name],b[name],name)
            assignments=lambda tree:{n.targets[0].id:ast.dump(n) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
            a,b=assignments(old),assignments(new)
            for name in a:
                if name!='TRANSCRIPT_FAITHFUL_REPAIR':self.assertEqual(a[name],b[name],name)
        from speaking_phase3_test_support import identity_before_phase3
        self.assertEqual(identity_before_phase3(runtime_identity()),json.loads((ROOT/'docs/feedback-invented-identity-expected.json').read_text()))
