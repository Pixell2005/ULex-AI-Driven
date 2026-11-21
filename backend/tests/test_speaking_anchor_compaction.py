"""Invented sources; structural compaction and all providers/DB calls mocked."""
import copy
import json
import unittest
from unittest.mock import patch
from app.core import generation_diagnostics as diag
from app.services import speaking_task as task,speaking_source as source,speaking_generation as generation
import test_speaking_s5_diagnostics as fixtures
from test_speaking_s3 import decision

def sentence(number,size=200,pronoun=False,marker=''):
    text=('She' if pronoun else 'The learners')+f' review project activity {number} and explain their choices '+marker
    while len(text)+len('with useful examples ')<size:text+='with useful examples '
    return text.ljust(size-1)+'.'

UNITS=[sentence(i) for i in range(1,8)]
TEXT=' '.join(UNITS)
DATA={'question':'Which project activity do you think is most useful? Explain your opinion.',
 'instruction':'Give your opinion and explain your reasons with an example.', 'evidence_id':'E3',
 'expected_response_context':'PRIVATE_EXPECTED_OUTLINE','task_mode':'OPINION',
 'context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1','E3','E5','E7']}

async def run_case(data,text=TEXT,outputs=None):
    return await fixtures.DiagnosticTests().run_case(outputs or [data,decision()],material=text)


class RequiredAnchorsTests(unittest.IsolatedAsyncioTestCase):
    async def test_oversized_required_anchors_never_compact_or_reach_verifier(self):
        outcome,trace,call=await run_case(DATA,outputs=[DATA,DATA])
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,2)
        self.assertEqual(trace.data['speaking']['verifier_call_count'],0)
        for attempt in trace.data['attempts']:
            a=attempt['speaking'];self.assertEqual(a['rejection_category'],'CONTEXT_TOO_LONG')
            self.assertFalse(a['context_compaction_attempted']);self.assertFalse(a['context_compaction_succeeded'])
            self.assertEqual(a['provider_anchor_count'],4)
    async def test_full_bounded_range_retains_every_required_anchor(self):
        data=DATA|{'context_evidence_ids':['E1','E3','E5']}
        outcome,trace,call=await run_case(data)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
        saved=outcome[1]['speaking_provenance'];self.assertEqual(saved['public_context'],' '.join(UNITS[:5]))
        a=trace.data['attempts'][0]['speaking'];self.assertTrue(a['required_anchor_coverage_valid'])
        self.assertEqual(a['provider_anchor_count'],3);self.assertEqual(a['canonical_anchor_count'],3)
        self.assertEqual(a['anchors_dropped_count'],0)
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertEqual(payload['context'],saved['public_context']);self.assertNotIn('expected_response_context',payload)
    async def test_oversized_second_attempt_receives_fixed_narrow_hint(self):
        narrow=DATA|{'context_evidence_ids':['E3']}
        outcome,trace,call=await run_case(DATA,outputs=[DATA,narrow,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,3)
        hint=call.await_args_list[1].kwargs['messages'][-1]['content']
        self.assertIn('NARROW_SOURCE_REQUIREMENT',hint)
        for private in ['E1','E3','E7','PRIVATE_EXPECTED_OUTLINE',DATA['question'],UNITS[0]]:self.assertNotIn(private,hint)
        self.assertEqual(trace.data['speaking']['generation_call_count'],2)
    async def test_semantic_insufficiency_still_rejects_bounded_context(self):
        data=DATA|{'context_evidence_ids':['E3']}
        negative=decision(failed='visible_context_sufficient',reason='UNANSWERABLE')
        alternative=data|{'evidence_id':'E2','context_evidence_ids':['E2']}
        outcome,trace,call=await run_case(data,outputs=[data,negative,alternative,negative])
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
        self.assertEqual(trace.data['speaking']['semantic_rejection_count'],2)
    async def test_primary_promotion_over_limit_cannot_drop_antecedents(self):
        units=[sentence(1,700),sentence(2,700),sentence(3,80,True)]
        data=DATA|{'question':'Explain an opinion about the story and give your reasons.',
            'context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}
        outcome,trace,call=await run_case(data,' '.join(units),[data,data])
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,2)
        self.assertEqual(trace.data['speaking']['verifier_call_count'],0)
        self.assertTrue(trace.data['attempts'][0]['speaking']['context_auto_promoted'])
    async def test_invalid_anchor_conditions_have_no_recovery(self):
        for ids,category in [(None,'CONTEXT_ID_SET_INVALID'),([],'CONTEXT_ID_SET_INVALID'),
            (['E3']*5,'CONTEXT_ID_SET_INVALID'),(['UNKNOWN'],'CONTEXT_ID_SET_INVALID'),
            (['E3','E3'],'CONTEXT_ID_SET_INVALID'),(['E1','E5'],'CONTEXT_PRIMARY_EVIDENCE_MISSING'),
            (['E5','E3'],'CONTEXT_IDS_OUT_OF_ORDER')]:
            data=DATA|{'context_evidence_ids':ids};_,trace,call=await run_case(data,outputs=[data,data])
            self.assertEqual(call.await_count,2);self.assertEqual(trace.data['speaking']['verifier_call_count'],0)
            self.assertEqual(trace.data['attempts'][0]['speaking']['rejection_category'],category)
    async def test_safe_diagnostics_and_failure_parity(self):
        for outputs in [[DATA,DATA],[DATA|{'context_evidence_ids':['E3']},decision()]]:
            normal,trace,calls=await fixtures.DiagnosticTests().run_case(outputs,material=TEXT)
            for options in [{'enabled':False},{'sink_failure':True}]:
                result,_,new=await fixtures.DiagnosticTests().run_case(outputs,material=TEXT,**options)
                self.assertEqual(result,normal);self.assertEqual(new.await_args_list,calls.await_args_list)
            self.assertNotIn('PRIVATE_EXPECTED_OUTLINE',json.dumps(trace.data))


class CanonicalTests(unittest.TestCase):
    def test_full_required_context_persistence_recovery_and_grading(self):
        from generation_test_support import safe_rpc
        from test_phase16_security import SESSION,USER
        stored={};params={};data=DATA|{'context_evidence_ids':['E1','E3','E5']}
        def rpc(name,body):
            result=safe_rpc(name,body)
            if name=='persist_generated_practice':stored.update(result);params.update(body)
            return result
        with patch('generation_test_support.safe_rpc',side_effect=rpc),patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
            response,_,call,persist=fixtures.HttpDiagnosticTests().run_http([data,decision()])
        self.assertEqual(response.status_code,200);self.assertEqual(persist,2)
        saved=source.decode(params['p_instruction'],data['question'],'B1')
        self.assertEqual(saved['public_context'],' '.join(UNITS[:5]))
        with patch('generation_test_support.safe_rpc',return_value=stored),patch('test_speaking_s5_diagnostics.SOURCE',TEXT):
            recovered,_,new_call,_=fixtures.HttpDiagnosticTests().run_http([])
        self.assertEqual(recovered.json(),response.json());self.assertEqual(new_call.await_count,0)
        row={'id':SESSION,'student_id':USER,'cefr_level_at_session':'B1'}
        action={'owner_id':USER,'session_id':SESSION,'skill':'speaking','cefr_level':'B1','safe_response':stored}
        with patch.object(source,'supabase_select',return_value=[action]):grading=source.load(row,data['question'],'B1')
        self.assertEqual(grading['student_visible_context'],saved['public_context'])
        self.assertNotIn('expected_response_context',grading)

if __name__=='__main__':unittest.main()


