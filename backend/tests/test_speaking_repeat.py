from speaking_native_preservation_support import request_before_native
from final_stabilization_test_support import historical_inventory
"""Synthetic repeat-generation contract and bounded retry, no external services."""
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import ModuleType
import sys
from feedback_verdict_diag_test_support import without_feedback_verdict_diag
from feedback_calibration_test_support import without_feedback_calibration
from feedback_faithful_test_support import without_field_role_policy
import unittest
from unittest.mock import AsyncMock,patch
from app.services import speaking_generation as generation,speaking_semantics as semantic
from app.services import speaking_source as source,speaking_viability as viability
import test_speaking_s5_diagnostics as fixtures
from test_speaking_s3 import decision
from test_speaking_material_variety import PERSONAL,NARRATIVE

ROOT=Path(__file__).resolve().parents[2]
THIN='Reflect on your daily habits. Describe one activity you would improve and explain a reason from your own experience.'
SECOND='Describe your favorite place to study. Explain how you make it comfortable and useful for learning.'
MATERIAL='Speaking Practice\n'+THIN+'\n\nSpeaking Practice\n'+SECOND+'\n\nReading\n'+NARRATIVE
FIRST=PERSONAL|{'question':'Reflect on one daily habit you would improve and explain why.',
    'task_mode':'PERSONAL_REFLECTION','expected_response_context':'A personal daily habit and one reason for improvement.'}
NEGATIVE=decision(failed='visible_context_sufficient',reason='UNANSWERABLE')
for check in ['evidence_supports_task','speaking_suitable','answerable_from_material']:
    NEGATIVE[check]=False


class RepeatTests(unittest.IsolatedAsyncioTestCase):
    async def case(self,outputs,material=MATERIAL,recent=None):
        return await fixtures.DiagnosticTests().run_case(outputs,material=material,recent=recent)

    async def test_thin_personal_reflection_can_pass_without_source_facts(self):
        outcome,trace,call=await self.case([FIRST,decision()],material=THIN)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertIsNone(payload['student_view']['context'])
        self.assertEqual(payload['task_mode'],'PERSONAL_REFLECTION')
        policy=call.await_args_list[1].kwargs['messages'][0]['content']
        for phrase in ['need not contain the learner\'s personal answer','conditional judgments, never automatic true',
                       'short meaningful Speaking-practice instruction','no context card is required']:
            self.assertIn(phrase,policy)
        self.assertNotIn('response answerable using material',policy)

    async def test_confirmed_failure_shape_switches_to_rich_source_with_full_modes(self):
        alternative=PERSONAL|{'task_mode':'CONTEXT_EXPLANATION','context_requirement':'CONTEXT_GROUNDED',
            'context_evidence_ids':['E1'],'question':'Explain how Amira prepares her assignments.',
            'instruction':'Use the visible context and give one reason.'}
        outcome,trace,call=await self.case([FIRST,NEGATIVE,alternative,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,4)
        first=json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])
        second=json.loads(call.await_args_list[2].kwargs['messages'][1]['content'])
        self.assertEqual(first['source_kind'],'SPEAKING_PRACTICE')
        self.assertEqual(len(first['evidence_catalog']),2)
        self.assertNotEqual(first['source'],second['source']);self.assertEqual(second['source'],NARRATIVE)
        self.assertEqual(second['retry_constraints']['strategy'],'ALTERNATE_SOURCE')
        self.assertIn('CONTEXT_EXPLANATION',second['allowed_modes'])
        self.assertEqual(trace.data['speaking']['verifier_call_count'],2)

    async def test_two_thin_regions_are_valid_retry_options_without_rich_context(self):
        text='Speaking Practice\n'+THIN+'\n\nSpeaking Practice\n'+SECOND
        outcome,_,call=await self.case([FIRST,NEGATIVE,PERSONAL,decision()],material=text)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,4)
        a=json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])
        b=json.loads(call.await_args_list[2].kwargs['messages'][1]['content'])
        self.assertNotEqual(a['source'],b['source']);self.assertFalse(b['context_grounded_allowed'])

    async def test_one_region_uses_different_catalog_anchor_deterministically(self):
        alternative=PERSONAL|{'evidence_id':'E2'}
        outcome,_,call=await self.case([FIRST,NEGATIVE,alternative,decision()],material=THIN)
        self.assertEqual(outcome[0],'accepted')
        packet=json.loads(call.await_args_list[2].kwargs['messages'][1]['content'])
        self.assertEqual(packet['retry_constraints']['allowed_evidence_ids'],['E2'])
        self.assertEqual(packet['retry_constraints']['strategy'],'ALTERNATE_EVIDENCE')
        for _ in range(2):
            plan=generation._answerability_retry(THIN,[],THIN,'SPEAKING_PRACTICE',source.evidence_catalog(THIN,observe=False),FIRST)
            self.assertEqual(plan[4],['E2'])

    async def test_provider_cannot_repeat_banned_evidence_on_second_attempt(self):
        outcome,trace,call=await self.case([FIRST,NEGATIVE,FIRST],material=THIN)
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,3)
        self.assertEqual(trace.data['speaking']['verifier_call_count'],1)

    async def test_single_anchor_uses_compatible_mode_not_an_invalid_source(self):
        thin='Describe your daily routine and explain one useful habit.'
        outcome,_,call=await self.case([FIRST,NEGATIVE,PERSONAL,decision()],material=thin)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,4)
        packet=json.loads(call.await_args_list[2].kwargs['messages'][1]['content'])
        self.assertEqual(packet['source'],thin);self.assertEqual(packet['allowed_modes'],['PERSONAL_DESCRIPTION'])
        self.assertEqual(packet['retry_constraints']['strategy'],'ALTERNATE_MODE')

    async def test_hidden_material_and_unrelated_personal_tasks_are_never_forced_true(self):
        for bad,negative in [
            (FIRST|{'question':'According to the material, explain the unseen example and how it changed your routine.'},NEGATIVE),
            (FIRST|{'question':'Reflect on your favorite ocean animal and explain one change.'},decision(failed='task_grounded',reason='UNGROUNDED')),
        ]:
            outcome,_,call=await self.case([bad,negative,bad,negative],material=MATERIAL)
            self.assertEqual(outcome[0],'ValueError');self.assertLessEqual(call.await_count,4)

    async def test_insufficient_visible_context_still_rejects(self):
        bad=PERSONAL|{'question':"Compare Amira's weekday and weekend activities.",
            'task_mode':'CONTEXT_PERSONAL_COMPARISON','context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1']}
        # Second provider candidate must obey the alternate-anchor plan; it is still semantically insufficient.
        second=bad|{'evidence_id':'E2','context_evidence_ids':['E2']}
        outcome,trace,call=await self.case([bad,NEGATIVE,second,NEGATIVE],material=NARRATIVE)
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
        self.assertEqual(trace.data['speaking']['semantic_rejection_count'],2)

    async def test_history_does_not_discard_only_accepted_task(self):
        outcome,_,call=await self.case([FIRST,decision(),FIRST,NEGATIVE],material=THIN,recent=[FIRST['question']]*40)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,4)
        self.assertEqual(outcome[1]['question'],FIRST['question'])

    async def test_only_compatible_pair_is_retained_without_invalid_novelty(self):
        thin='Describe your daily routine and explain one useful habit.'
        with patch.object(generation,'compatible_modes',return_value=('PERSONAL_REFLECTION',)):
            plan=generation._answerability_retry(thin,[],thin,'SPEAKING_PRACTICE',source.evidence_catalog(thin,observe=False),FIRST)
        self.assertEqual(plan[-1],'ONLY_COMPATIBLE_PAIR');self.assertIsNone(plan[3]);self.assertIsNone(plan[4])

    async def test_both_rejections_keep_safe_http_422_no_persistence(self):
        with patch('test_speaking_s5_diagnostics.SOURCE',MATERIAL):
            response,traces,call,persist=fixtures.HttpDiagnosticTests().run_http([FIRST,NEGATIVE,PERSONAL,NEGATIVE])
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,4)
        self.assertFalse(traces[0]['persistence_reached']);self.assertEqual(persist,1)
        self.assertNotIn(FIRST['question'],json.dumps(traces));self.assertNotIn(THIN,json.dumps(traces))


class PreservationTests(unittest.IsolatedAsyncioTestCase):
    async def test_feedback_verifier_requests_and_results_byte_equivalent(self):
        module=ModuleType('repeat_before');sys.modules[module.__name__]=module
        try:
            exec(compile((ROOT/'docs/speaking-repeat-before-speaking_semantics.py.txt').read_text(),'repeat-before','exec'),module.__dict__)
            verdict={'candidate_index':0,**{k:True for k in semantic.FEEDBACK_CHECKS},'reason_code':'ACCEPTED'}
            from test_speaking_s3 import client
            results=[];calls=[]
            for implementation in [module.verify,semantic.verify]:
                fake,call=client([verdict])
                results.append(await implementation(fake,'feedback',{'transcript':'Synthetic transcript.'}))
                calls.append(without_field_role_policy(call.call_args.kwargs))
            self.assertEqual(results,[True,True]);self.assertEqual(request_before_native(calls[0]),request_before_native(calls[1]))
            old=ast.parse((ROOT/'docs/speaking-repeat-before-speaking_semantics.py.txt').read_text())
            new=ast.parse(without_feedback_calibration('backend/app/services/speaking_semantics.py',(ROOT/'backend/app/services/speaking_semantics.py').read_bytes()).decode())
            functions=lambda t:{n.name:ast.dump(n) for n in t.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name!='_verify'}
            current=functions(new);current.pop('verify_task')
            self.assertEqual(functions(old),current)
        finally:sys.modules.pop(module.__name__,None)

    async def test_production_scope_frozen_evaluation_lifecycle_and_other_skills(self):
        before=json.loads((ROOT/'docs/speaking-repeat-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(without_feedback_verdict_diag(p.relative_to(ROOT).as_posix(),p.read_bytes())).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_inventory(now,before)
        self.assertEqual({n for n in set(before)|set(now) if before.get(n)!=now.get(n)},
            {'backend/app/services/speaking_generation.py','backend/app/services/speaking_semantics.py'})
