"""Invented Teacher sources only; all provider/database boundaries mocked."""
import copy
import json
import subprocess
import unittest
from unittest.mock import patch
from app.core import generation_diagnostics as diag
from app.services import speaking_task as task,speaking_source as source,speaking_generation as generation
import test_speaking_s5_diagnostics as fixtures
from test_speaking_s3 import decision
from speaking_visible_test_support import ROOT

UNITS=[
 'Elena studies plants and plans a small garden project with her friends.',
 'The group chooses seeds and compares plants suitable for the garden.',
 'She prepares the soil and checks the garden before planting seeds.',
 'The friends use rainwater and record the amount used each morning.',
 'The group measures growth and discusses changes in the plant leaves.',
 'They share their results and explain the project to another class.',
 'The class reviews the project and suggests improvements for next term.']
TEXT=' '.join(UNITS)
PROMOTED={'question':"Which part of Elena's project do you think is most useful? Explain your opinion.",
 'instruction':'Give your opinion and explain your reasons using an example.', 'evidence_id':'E1',
 'expected_response_context':'Plant study and a shared garden project.','task_mode':'OPINION',
 'context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}
GAPPED=PROMOTED|{'question':"How would you improve Elena's project? Explain your choices.",
 'task_mode':'PERSONAL_REFLECTION','context_requirement':'CONTEXT_GROUNDED',
 'evidence_id':'E3','context_evidence_ids':['E1','E3','E5','E7']}


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def accepted(self,data,text=TEXT):
        outcome,trace,call=await fixtures.DiagnosticTests().run_case([data,decision()],material=text)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
        saved=outcome[1]['speaking_provenance'];a=trace.data['attempts'][0]['speaking']
        self.assertTrue(a['local_prepare_valid']);self.assertTrue(a['task_prepare_valid']);self.assertTrue(a['semantic_reached'])
        self.assertEqual(trace.data['speaking']['verifier_call_count'],1)
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertEqual(payload['student_view']['context'],saved['public_context']);self.assertEqual(payload['level'],'B1')
        expected=data['instruction']
        if data['task_mode'] in generation.PERSONAL_MODES:expected+=' '+generation.PERSONAL_OPTION
        self.assertEqual(saved['task'],data['question']);self.assertEqual(saved['instruction'],expected)
        self.assertEqual(payload['student_view']['instruction'],expected)
        self.assertEqual(saved['task_mode'],data['task_mode']);self.assertEqual(saved['context_requirement'],'CONTEXT_GROUNDED')
        self.assertIn(saved['public_context'],text)
        return saved,a,call
    async def rejected(self,data,category,text=TEXT):
        outcome,trace,call=await fixtures.DiagnosticTests().run_case([data,data],material=text)
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,2)
        self.assertEqual(trace.data['speaking']['verifier_call_count'],0)
        for a in trace.data['attempts']:
            self.assertEqual(a['speaking']['rejection_category'],category)
            self.assertFalse(a['speaking']['task_prepare_valid']);self.assertFalse(a['speaking']['semantic_reached'])
        return trace
    async def test_incident_a_promotes_and_verifies_exact_primary_without_rewrite(self):
        saved,a,call=await self.accepted(PROMOTED)
        self.assertTrue(a['context_auto_promoted']);self.assertEqual(a['context_requirement'],'CONTEXT_GROUNDED')
        self.assertEqual(saved['public_context'],UNITS[0])
        self.assertEqual(PROMOTED['context_requirement'],'SELF_CONTAINED');self.assertEqual(PROMOTED['context_evidence_ids'],[])
        with patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
            response,traces,calls,persist=fixtures.HttpDiagnosticTests().run_http([PROMOTED,decision()])
        self.assertEqual(response.status_code,200);self.assertEqual(persist,2)
        self.assertTrue(traces[0]['persistence_succeeded']);self.assertEqual(response.json()['speaking_context']['text'],UNITS[0])
    async def test_incident_b_four_ordered_nonconsecutive_anchors_keep_all_middle_source(self):
        saved,a,call=await self.accepted(GAPPED)
        self.assertEqual(saved['public_context'],TEXT)
        self.assertEqual(a['context_id_count'],4)
        for key in ['context_ids_known','context_ids_unique','primary_evidence_included','context_ids_ordered','context_anchor_gap_present']:
            self.assertTrue(a[key])
        self.assertFalse(a['context_ids_adjacent']);self.assertFalse(a['context_auto_promoted']);self.assertIsNone(a['rejection_category'])
    async def test_semantic_context_insufficiency_still_rejects_both_recoveries(self):
        negative=decision(failed='visible_context_sufficient',reason='UNANSWERABLE')
        for data in [PROMOTED,GAPPED]:
            alternative=data|{'evidence_id':'E2','context_evidence_ids':['E2'] if data['context_requirement']=='CONTEXT_GROUNDED' else []}
            outcome,trace,call=await fixtures.DiagnosticTests().run_case([data,negative,alternative,negative],material=TEXT)
            self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
            self.assertEqual(trace.data['speaking']['semantic_rejection_count'],2)
            for a in trace.data['attempts']:
                self.assertTrue(a['speaking']['task_prepare_valid']);self.assertEqual(a['speaking']['rejection_category'],'SEMANTIC_REJECTED')
        with patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
            response,traces,calls,persist=fixtures.HttpDiagnosticTests().run_http([PROMOTED,negative]*2)
        self.assertEqual(response.status_code,422);self.assertEqual(persist,1);self.assertFalse(traces[0]['persistence_reached'])
    async def test_all_other_semantic_checks_remain_required(self):
        from app.services.speaking_semantics import TASK_CHECKS
        for check in TASK_CHECKS:
            negative=decision(failed=check,reason='UNCERTAIN')
            outcome,trace,call=await fixtures.DiagnosticTests().run_case([PROMOTED,negative]*2,material=TEXT)
            self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
            self.assertIn(check,trace.data['attempts'][0]['speaking']['failed_checks'])
    async def test_negative_anchors_still_fail_without_verifier(self):
        for ids,primary,category in [(['E1','UNKNOWN'],'E1','CONTEXT_ID_SET_INVALID'),
            (['E1','E1'],'E1','CONTEXT_ID_SET_INVALID'),(['E1','E5'],'E3','CONTEXT_PRIMARY_EVIDENCE_MISSING'),
            ([], 'E3','CONTEXT_ID_SET_INVALID'),(['E1','E2','E3','E4','E5'],'E3','CONTEXT_ID_SET_INVALID'),
            (['E5','E3','E1'],'E3','CONTEXT_IDS_OUT_OF_ORDER'),(['E1','E5','E3'],'E3','CONTEXT_IDS_OUT_OF_ORDER')]:
            await self.rejected(GAPPED|{'context_evidence_ids':ids,'evidence_id':primary},category)
    async def test_gapped_required_span_over_limit_rejects_without_dropping_primary_or_other_anchors(self):
        long='The friends '+('study the plants and discuss the garden project '*14).strip()+'.'
        text=' '.join([long,UNITS[1],long])
        trace=await self.rejected(GAPPED|{'evidence_id':'E1','context_evidence_ids':['E1','E3']},'CONTEXT_TOO_LONG',text)
        self.assertFalse(trace.data['attempts'][0]['speaking']['context_compaction_attempted'])
    async def test_gapped_artifact_or_teacher_only_span_not_dropped(self):
        for middle in ['References: The teacher lists books about garden plants.',
            'Teacher note about the project and its expected answer.',
            'The resource is available at https://private.invalid/example.',
            'Copyright information about the garden project.']:
            text=UNITS[0]+'\n'+middle+'\n'+UNITS[-1]
            # URL/copyright split source selection; use exact local builder to
            # prove it cannot bridge those excluded lines in a supplied source.
            cat=source.evidence_catalog(text);ids=[next(iter(cat)),list(cat)[-1]]
            trace=diag.Trace();trace.note({'skill':'speaking'});token=diag._current.set(trace)
            try:
                diag.speaking_observe('attempt',number=1)
                with self.assertRaises(ValueError):task.prepare(GAPPED|{'evidence_id':ids[0],'context_evidence_ids':ids},text,'B1',cat)
                self.assertEqual(trace.data['attempts'][0]['speaking']['rejection_category'],'CONTEXT_SOURCE_ARTIFACT')
                self.assertFalse(trace.data['attempts'][0]['speaking']['semantic_reached'])
            finally:diag._current.reset(token)
    async def test_promotion_introduces_antecedent_with_exact_source(self):
        saved,a,_=await self.accepted(PROMOTED|{'evidence_id':'E3'})
        self.assertEqual(saved['public_context'],' '.join(UNITS[:3]));self.assertTrue(a['antecedent_expansion_used'])
    async def test_dialogue_promotion_preserves_complete_labelled_turns(self):
        text='Nora: I would like to plan a garden project with you.\nLeo: We can discuss the seeds and explain our choices.'
        data=PROMOTED|{'question':'Which suggestion in the dialogue do you think is most useful? Explain your opinion.','evidence_id':'E2'}
        saved,a,_=await self.accepted(data,text)
        self.assertEqual(saved['public_context'],text);self.assertTrue(a['antecedent_expansion_used'])
    async def test_promoted_span_over_limit_fails_specific_gate(self):
        long='Elena studies '+('the plants and the garden with her friends '*15).strip()+'.'
        text=long+' '+long+' She explains the garden project and shares the results with friends.'
        trace=await self.rejected(PROMOTED|{'evidence_id':'E3'},'CONTEXT_TOO_LONG',text)
        self.assertTrue(trace.data['attempts'][0]['speaking']['context_auto_promoted'])
    async def test_promoted_antecedent_artifact_fails_specific_gate(self):
        text=UNITS[0]+'\nReferences: The teacher lists books about garden plants.\nShe explains the garden project and shares the results with friends.'
        # Isolate the context guard; production source selection now excludes
        # artifact-separated regions before generation.
        with patch.object(generation,'select_speaking_source',return_value=(text,'NARRATIVE')):
            await self.rejected(PROMOTED|{'evidence_id':'E2'},'CONTEXT_SOURCE_ARTIFACT',text)
    async def test_unsafe_boundary_for_both_promoted_and_anchored_context(self):
        text=UNITS[0]+' She explains the garden project and shares the results with friends'
        start=text.index('She explains');cat=source.evidence_catalog(text)
        cat['E2']={'start':start,'end':len(text),'quote':text[start:]}
        with patch.object(generation,'evidence_catalog',return_value=cat),patch.object(generation,'select_speaking_source',return_value=(text,'NARRATIVE')):
            for data in [PROMOTED|{'evidence_id':'E2'},GAPPED|{'evidence_id':'E2','context_evidence_ids':['E2']}]:
                await self.rejected(data,'CONTEXT_CONSTRUCTION_FAILED',text)
    async def test_required_context_modes_still_cannot_self_promote(self):
        for mode in task.REQUIRED:await self.rejected(PROMOTED|{'task_mode':mode},'MODE_CONTEXT_MISMATCH')
    async def test_nonempty_self_ids_invalid_before_promotion(self):
        for ids in [['E1'],None,{},'E1']:
            trace=await self.rejected(PROMOTED|{'context_evidence_ids':ids},'CONTEXT_ID_SET_INVALID')
            self.assertFalse(trace.data['attempts'][0]['speaking']['context_auto_promoted'])
    async def test_general_self_task_stays_self_and_nonprimary_dependency_is_not_invented(self):
        data=PROMOTED|{'question':'Describe your own garden project and explain your choices.'}
        outcome,trace,call=await fixtures.DiagnosticTests().run_case([data,decision()],material=TEXT)
        self.assertEqual(outcome[0],'accepted');saved=outcome[1]['speaking_provenance']
        self.assertEqual(saved['context_requirement'],'SELF_CONTAINED');self.assertIsNone(saved['public_context'])
        self.assertFalse(trace.data['attempts'][0]['speaking']['context_auto_promoted'])
    async def test_all_five_optional_modes_keep_their_mode_when_promoted(self):
        for mode in set(task.MODES)-task.REQUIRED:await self.accepted(PROMOTED|{'task_mode':mode})
    async def test_two_candidate_budget_semantic_reject_then_recovered_alternative(self):
        negative=decision(failed='visible_context_sufficient',reason='UNANSWERABLE')
        outcome,trace,call=await fixtures.DiagnosticTests().run_case([PROMOTED,negative,GAPPED,decision()],material=TEXT)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,4)
        self.assertEqual(trace.data['speaking']['generation_call_count'],2);self.assertEqual(trace.data['speaking']['verifier_call_count'],2)
        self.assertEqual(outcome[1]['speaking_provenance']['public_context'],TEXT)
    async def test_provider_contract_and_no_sdk_retry_change(self):
        _,_,call=await self.accepted(GAPPED)
        prompt=call.await_args_list[0].kwargs['messages'][0]['content']
        for fragment in ['do NOT need to be consecutive','exact contiguous source span','smallest sufficient anchor range','server may promote','1200']:
            self.assertIn(fragment,prompt)
        self.assertNotIn('consecutive adjacent catalog positions',prompt)
        raw=(ROOT/'backend/app/services/speaking_generation.py').read_text()
        self.assertIn('_get_client(max_retries=0,timeout=45.0)',raw)
    async def test_diagnostics_disabled_broken_sink_and_emitter_preserve_recovery(self):
        for data in [PROMOTED,GAPPED]:
            normal,_,calls=await fixtures.DiagnosticTests().run_case([data,decision()],material=TEXT)
            for options in [{'enabled':False},{'sink_failure':True}]:
                actual,_,new=await fixtures.DiagnosticTests().run_case([data,decision()],material=TEXT,**options)
                self.assertEqual(actual,normal);self.assertEqual(calls.await_args_list,new.await_args_list)
            with patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
                base,_,c,p=fixtures.HttpDiagnosticTests().run_http([data,decision()])
                for options in [{'enabled':False},{'sink_failure':True},{'emit_failure':True}]:
                    actual,_,ac,ap=fixtures.HttpDiagnosticTests().run_http([data,decision()],**options)
                    self.assertEqual(actual.json(),base.json());self.assertEqual(actual.status_code,base.status_code)
                    self.assertEqual(c.await_args_list,ac.await_args_list);self.assertEqual(p,ap)
    async def test_safe_diagnostics_no_private_text_or_ids(self):
        sentinel='PRIVATE_RECOVERY_SENTINEL'
        text=TEXT+' '+sentinel
        data=PROMOTED|{'question':PROMOTED['question']+' '+sentinel,'instruction':PROMOTED['instruction']+' '+sentinel,
            'expected_response_context':sentinel}
        _,trace,_=await fixtures.DiagnosticTests().run_case([data,decision()],material=text)
        token=diag._current.set(trace)
        try:diag.speaking_observe('task_facts',context_auto_promoted=sentinel,context_anchor_gap_present=sentinel,
            context=sentinel,question=sentinel,context_evidence_ids=['PRIVATE_EVIDENCE_ID'])
        finally:diag._current.reset(token)
        safe=json.dumps(trace.data);self.assertNotIn(sentinel,safe);self.assertNotIn('PRIVATE_EVIDENCE_ID',safe)
        for unit in UNITS:self.assertNotIn(unit,safe)


class SavedRecoveryTests(unittest.TestCase):
    def test_canonical_rpc_persistence_action_recovery_review_and_grading(self):
        from generation_test_support import safe_rpc
        from app.services.speaking_saved_review import context
        from test_phase16_security import SESSION,USER
        for data in [PROMOTED,GAPPED]:
            stored={};params={}
            def rpc(name,body):
                result=safe_rpc(name,body)
                if name=='persist_generated_practice':stored.update(result);params.update(body)
                return result
            with patch('generation_test_support.safe_rpc',side_effect=rpc),patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
                response,_,calls,persist=fixtures.HttpDiagnosticTests().run_http([data,decision()])
            self.assertEqual(response.status_code,200);self.assertEqual(persist,2)
            saved=source.decode(params['p_instruction'],data['question'],'B1')
            self.assertEqual(saved['context_requirement'],'CONTEXT_GROUNDED');self.assertEqual(saved['task_mode'],data['task_mode'])
            public=response.json();self.assertEqual(public['speaking_context']['text'],saved['public_context'])
            for forbidden in ['expected_response_context','quote_start','context_evidence_ids','task_mode',source.PREFIX]:self.assertNotIn(forbidden,json.dumps(public))
            with patch('generation_test_support.safe_rpc',return_value=stored),patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
                recovered,_,new_calls,new_persist=fixtures.HttpDiagnosticTests().run_http([])
            self.assertEqual(recovered.status_code,200);self.assertEqual(recovered.json(),public)
            self.assertEqual(new_calls.await_count,0);self.assertEqual(new_persist,1)
            action={'owner_id':USER,'session_id':SESSION,'skill':'speaking','cefr_level':'B1','safe_response':stored}
            row={'id':SESSION,'student_id':USER,'cefr_level_at_session':'B1'}
            def read(table,*args):return {'question_text':data['question']} if table=='exercise_questions' else action
            self.assertEqual(context(row,read=read)['text'],saved['public_context'])
            with patch.object(source,'supabase_select',return_value=[action]):grade=source.load(row,data['question'],'B1')
            self.assertEqual(grade['student_visible_context'],saved['public_context']);self.assertEqual(grade['task'],data['question'])
            for forbidden in ['expected_response_context','quote','quote_start','context_evidence_ids']:self.assertNotIn(forbidden,grade)
    def test_confirmed_gates_rejected_by_old_checkpoint(self):
        old={};raw=subprocess.check_output(['git','show','0126a3c:backend/app/services/speaking_task.py'],cwd=ROOT)
        exec(compile(raw,'<checkpoint>','exec'),old)
        for data in [PROMOTED,GAPPED]:
            with self.assertRaises(ValueError):old['prepare'](data,TEXT,'B1',source.evidence_catalog(TEXT))
            self.assertEqual(task.prepare(data,TEXT,'B1',source.evidence_catalog(TEXT))['context_requirement'],'CONTEXT_GROUNDED')
    def test_variety_inference_and_ranking_equal_checkpoint(self):
        old={};exec(compile(subprocess.check_output(['git','show','0126a3c:backend/app/services/speaking_task.py'],cwd=ROOT),'<checkpoint>','exec'),old)
        recent=[PROMOTED['question'],GAPPED['question'],'Describe your own garden and explain your choices.']
        for text in recent:
            self.assertEqual(task.classify(text),old['classify'](text))
            for mode in task.MODES:self.assertEqual(task.variety_cost(text,mode,recent),old['variety_cost'](text,mode,recent))

if __name__=='__main__':unittest.main()
