from outbound_test_support import without_outbound
"""Invented fixtures; provider and persistence boundaries are always mocked."""
import asyncio
import copy
import json
import subprocess
import unittest
from unittest.mock import patch
from app.core import generation_diagnostics as diag
from app.services import speaking_task as task,speaking_source as source,speaking_generation as generation
import test_speaking_s5_diagnostics as fixtures
from test_speaking_s3 import decision
from speaking_visible_test_support import ROOT,TASK_DIAGNOSTIC_FILES,preservation_baseline

TEXT='Maria wakes early and plans useful daily activities before class. The student prepares the daily schedule and explains useful habits before the class. The student studies with a friend and reviews daily plans after class.'
BASE={'question':'Describe your own daily routine and explain your choices.','instruction':'Give an example and explain your reasons.',
 'evidence_id':'E2','expected_response_context':'Daily habits and planning.','task_mode':'PERSONAL_DESCRIPTION',
 'context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}
GROUND=BASE|{'task_mode':'CONTEXT_EXPLANATION','context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E2']}

def prepare(data,text=TEXT,prepare=task.prepare):
    trace=diag.Trace();trace.note({'skill':'speaking'});token=diag._current.set(trace)
    diag.speaking_observe('attempt',number=1)
    try:
        try:return ('accepted',prepare(data,text,'B1',source.evidence_catalog(text))),trace
        except (ValueError,TypeError,KeyError,IndexError,AttributeError) as error:return (type(error).__name__,str(error)),trace
    finally:diag._current.reset(token)


class TaskDiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    async def assert_gate(self,data,category,text=TEXT):
        outcome,trace,call=await fixtures.DiagnosticTests().run_case([data,data],material=text)
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,2)
        self.assertEqual(trace.data['speaking']['verifier_call_count'],0)
        for item in trace.data['attempts']:
            a=item['speaking'];self.assertTrue(a['local_prepare_valid']);self.assertTrue(a['task_prepare_reached'])
            self.assertFalse(a['task_prepare_valid']);self.assertFalse(a['semantic_reached']);self.assertEqual(a['rejection_category'],category)
        return trace
    async def test_mode_context_mismatch(self):
        for mode in task.REQUIRED:await self.assert_gate(BASE|{'task_mode':mode},'MODE_CONTEXT_MISMATCH')
    async def test_self_context_ids_not_empty(self):
        for ids in [['E2'],None,{},'PRIVATE_IDS']:await self.assert_gate(BASE|{'context_evidence_ids':ids},'CONTEXT_ID_SET_INVALID')
    async def test_grounded_invalid_id_sets(self):
        for ids,reason in [(None,'WRONG_TYPE'),({},'WRONG_TYPE'),('E2','WRONG_TYPE'),([], 'COUNT_INVALID'),
            (['E1']*5,'COUNT_INVALID'),(['E2','E2'],'DUPLICATE'),(['E2','PRIVATE_ID'],'UNKNOWN_ID'),([['E2']],'MEMBER_TYPE_INVALID'),([42],'MEMBER_TYPE_INVALID')]:
            trace=await self.assert_gate(GROUND|{'context_evidence_ids':ids},'CONTEXT_ID_SET_INVALID')
            self.assertEqual(trace.data['attempts'][0]['speaking']['context_id_set_reason'],reason)
    async def test_missing_primary(self):
        trace=await self.assert_gate(GROUND|{'context_evidence_ids':['E1']},'CONTEXT_PRIMARY_EVIDENCE_MISSING')
        self.assertFalse(trace.data['attempts'][0]['speaking']['primary_evidence_included'])
    async def test_order_and_adjacency(self):
        for ids,ordered in [(['E3','E2'],False)]:
            data=GROUND|{'context_evidence_ids':ids,'evidence_id':'E3'}
            trace=await self.assert_gate(data,'CONTEXT_IDS_OUT_OF_ORDER')
            self.assertEqual(trace.data['attempts'][0]['speaking']['context_ids_ordered'],ordered)
            self.assertFalse(trace.data['attempts'][0]['speaking']['context_ids_adjacent'])
    async def test_context_too_long_including_expansion(self):
        long='The student '+('plans useful daily activities and reviews the schedule '*12).strip()+'.'
        text=long+' '+long+' She prepares useful daily activities and explains the schedule before class.'
        trace=await self.assert_gate(GROUND|{'evidence_id':'E3','context_evidence_ids':['E3']},'CONTEXT_TOO_LONG',text)
        a=trace.data['attempts'][0]['speaking'];self.assertTrue(a['antecedent_expansion_used']);self.assertEqual(a['context_length_bucket'],'OVER_LIMIT')
    async def test_source_artifact_after_expansion(self):
        text='Maria plans useful daily activities and prepares for class.\nReferences: The teacher lists books about useful daily habits.\nShe prepares useful daily activities and explains the schedule before class.'
        with patch.object(generation,'select_speaking_source',return_value=(text,'NARRATIVE')):
            trace=await self.assert_gate(GROUND,'CONTEXT_SOURCE_ARTIFACT',text)
        self.assertTrue(trace.data['attempts'][0]['speaking']['artifact_detected'])
    async def test_context_construction_defensive_terminal_guard(self):
        text='Maria wakes early and plans useful daily activities before class. The student prepares useful habits before attending class'
        start=text.index('The student');cat=source.evidence_catalog(text)
        cat['E2']={'start':start,'end':len(text),'quote':text[start:]}
        # Genuine catalog endpoints have punctuation; exercise the defensive guard
        # with a mechanically exact injected internal catalog, not a model repair.
        with patch.object(generation,'evidence_catalog',return_value=cat),patch.object(generation,'select_speaking_source',return_value=(text,'NARRATIVE')):
            await self.assert_gate(GROUND,'CONTEXT_CONSTRUCTION_FAILED',text)
    async def test_dependency_detection_promotes_without_rewriting_task(self):
        for question in ['Why does Maria wake up at 6:30? Explain her routine.',
            'Describe a daily habit you mentioned in your answer and explain its benefits.',
            'Imagine Maria is your classmate. Describe your own routine to her.']:
            candidate=BASE|{'question':question}
            outcome,trace,call=await fixtures.DiagnosticTests().run_case([candidate,decision()],material=TEXT)
            self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
            saved=outcome[1]['speaking_provenance'];self.assertEqual(saved['task'],question)
            self.assertEqual(saved['context_requirement'],'CONTEXT_GROUNDED')
            self.assertTrue(trace.data['attempts'][0]['speaking']['context_auto_promoted'])
    async def test_snapshot_v2_failure_and_flags(self):
        original=source.validate
        def validate(value,*args):
            if value['version']==2:raise ValueError('PRIVATE_EXCEPTION_SENTINEL')
            return original(value,*args)
        with patch.object(source,'validate',side_effect=validate):trace=await self.assert_gate(GROUND,'SNAPSHOT_V2_INVALID')
        a=trace.data['attempts'][0]['speaking'];self.assertTrue(a['snapshot_v2_reached']);self.assertFalse(a['snapshot_v2_valid'])
        self.assertNotIn('PRIVATE_EXCEPTION_SENTINEL',json.dumps(trace.data))
    async def test_unknown_task_value_error_fallback(self):
        with patch.object(task,'_prepare_context',side_effect=ValueError('PRIVATE_EXCEPTION')):
            await self.assert_gate(BASE,'OTHER_TASK_VALIDATION_FAILURE')
    async def test_invalid_enums_are_before_evidence_valid(self):
        for changes,category,field in [({'task_mode':'PRIVATE_MODE'},'TASK_MODE_INVALID','task_mode'),
            ({'context_requirement':'PRIVATE_FORM'},'CONTEXT_REQUIREMENT_INVALID','context_requirement')]:
            _,trace,_=await fixtures.DiagnosticTests().run_case([BASE|changes]*2,material=TEXT)
            a=trace.data['attempts'][0]['speaking'];self.assertFalse(a['local_prepare_valid']);self.assertFalse(a['task_prepare_reached'])
            self.assertEqual(a['rejection_category'],category);self.assertEqual(a['field'],field)
    async def test_accepted_forms_stage_order_and_prompt_alignment(self):
        for data in [BASE,GROUND]:
            outcome,trace,call=await fixtures.DiagnosticTests().run_case([data,decision()],material=TEXT)
            self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
            a=trace.data['attempts'][0]['speaking']
            for key in ['local_prepare_valid','task_prepare_valid','snapshot_v2_valid','semantic_reached']:self.assertTrue(a[key])
            stages=trace.data['stages']
            order=['SPEAKING_EVIDENCE_VALID','SPEAKING_TASK_PREPARATION','SPEAKING_TASK_VALID','SPEAKING_SEMANTIC_VERIFIER']
            self.assertEqual([stages.index(s) for s in order],sorted(stages.index(s) for s in order))
            prompt=call.await_args_list[0].kwargs['messages'][0]['content']
            for value in [*task.REQUIRED,'1200','no duplicates','smallest sufficient','antecedent expansion','exactly []']:
                self.assertIn(value,prompt)
    async def test_two_distinct_categories_http_422_no_persistence(self):
        first=BASE|{'task_mode':'ORAL_SUMMARY'};second=GROUND|{'evidence_id':'E3','context_evidence_ids':['E3','E1']}
        with patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
            response,snapshots,call,persist=fixtures.HttpDiagnosticTests().run_http([first,second])
        self.assertEqual(response.status_code,422);self.assertEqual(response.json()['detail']['code'],'generation_invalid')
        self.assertEqual(call.await_count,2);self.assertEqual(persist,1) # recovery only
        trace=snapshots[0];self.assertFalse(trace['persistence_reached']);self.assertEqual(trace['speaking']['verifier_call_count'],0)
        self.assertEqual([a['speaking']['rejection_category'] for a in trace['attempts']],['MODE_CONTEXT_MISMATCH','CONTEXT_IDS_OUT_OF_ORDER'])
    async def test_disabled_and_normalizer_failure_parity(self):
        for outputs in [[BASE,decision()],[GROUND|{'context_evidence_ids':[]}]*2]:
            normal,_,calls=await fixtures.DiagnosticTests().run_case(outputs,material=TEXT)
            for args in [{'enabled':False},{'sink_failure':True}]:
                result,_,new_calls=await fixtures.DiagnosticTests().run_case(outputs,material=TEXT,**args)
                self.assertEqual(result,normal);self.assertEqual(calls.await_args_list,new_calls.await_args_list)
            for args in [{'enabled':False},{'sink_failure':True},{'emit_failure':True}]:
                with patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
                    normal_http,_,c,p=fixtures.HttpDiagnosticTests().run_http(outputs)
                    actual_http,_,ac,ap=fixtures.HttpDiagnosticTests().run_http(outputs,**args)
                self.assertEqual(normal_http.status_code,actual_http.status_code);self.assertEqual(normal_http.json(),actual_http.json())
                self.assertEqual(c.await_args_list,ac.await_args_list);self.assertEqual(p,ap)
    async def test_privacy_and_normalization_bounds(self):
        sentinel='PRIVATE_TASK_SENTINEL'
        candidate=GROUND|{'question':BASE['question']+' '+sentinel,'instruction':BASE['instruction']+' '+sentinel,
            'expected_response_context':sentinel,'context_evidence_ids':['E2',sentinel]}
        _,trace,_=await fixtures.DiagnosticTests().run_case([candidate]*2,material=TEXT+' '+sentinel)
        token=diag._current.set(trace)
        try:
            diag.speaking_observe('task_facts',stage=sentinel,task_mode=sentinel,context_requirement=sentinel,
                context_length_bucket=sentinel,context_id_count=10000,artifact_detected=sentinel,context=sentinel,
                source=sentinel,offsets=[sentinel],exception=sentinel)
        finally:diag._current.reset(token)
        self.assertNotIn(sentinel,json.dumps(trace.data));self.assertEqual(trace.data['attempts'][-1]['speaking']['context_id_count'],5)
        self.assertTrue(trace.data['attempts'][-1]['speaking']['context_id_count_overflow'])


class PreservationTests(unittest.TestCase):
    def test_acceptance_and_snapshot_equal_checkpoint_matrix(self):
        raw=subprocess.check_output(['git','show','258e73b:backend/app/services/speaking_task.py'],cwd=ROOT)
        original={};exec(compile(raw,'<checkpoint>','exec'),original)
        for mode in task.MODES:
            for form in task.FORMS:
                for ids in [[],['E2'],['E1','E2'],['E2','E2'],['E1','E3'],None,['UNKNOWN']]:
                    data=BASE|{'task_mode':mode,'context_requirement':form,'context_evidence_ids':ids}
                    self.assertEqual(prepare(data)[0],prepare(data,prepare=original['prepare'])[0])
    def test_current_scope_and_introduced_baseline_not_arbitrary_skip(self):
        introduced='backend/app/services/speaking_task.py'
        self.assertEqual(preservation_baseline(introduced),'501cc80')
        self.assertEqual(preservation_baseline('backend/app/unexpected_new.py'),'a63c538')
        self.assertNotEqual(subprocess.run(['git','cat-file','-e','a63c538:'+introduced],cwd=ROOT,capture_output=True).returncode,0)
        self.assertTrue(subprocess.check_output(['git','show',preservation_baseline(introduced)+':'+introduced],cwd=ROOT))
        from writing_targeted_test_support import historical_tracked_paths
        paths=historical_tracked_paths(ROOT)
        for name in paths:
            if name in TASK_DIAGNOSTIC_FILES:continue
            raw=subprocess.check_output(['git','show','258e73b:'+name],cwd=ROOT)
            current=without_outbound(name,(ROOT/name).read_bytes())
            if raw.startswith(b'version https://git-lfs.github.com/spec/v1'):
                import hashlib
                self.assertIn(hashlib.sha256(current).hexdigest().encode(),raw)
            else:self.assertEqual(raw.replace(b'\r\n',b'\n'),current.replace(b'\r\n',b'\n'),name)

if __name__=='__main__':unittest.main()
