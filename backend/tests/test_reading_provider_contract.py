"""Invented offline fixtures only; no provider, database, or history mutation."""
import copy
import json
import unittest
import httpx
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace as NS
from openai import BadRequestError
from app.core import generation_diagnostics as diag
from app.core import deep_generation_diagnostics as deep
from app.core.config import settings
from app.services.reading_contract import response_format, validate_candidate
from app.services.reading_passage import select_reading_passage, resolve_reading_row
from app.services.exercise_design import candidate_pool, LEVELS
from app.services.openai_service import reading_generation_messages
import test_reading_server_passage as server_tests
from test_reading_server_passage import local_output
import test_generation_diagnostics as diagnostic_tests
from test_phase16f1_generation import SOURCE, completion


def repeated_rows(indices):
    base=local_output()['questions']
    return {'questions':[{**copy.deepcopy(base[index]),'question_index':i} for i,index in enumerate(indices)]}


def invalid_rows():
    base=local_output([0])['questions'][0]
    shapes=[]
    for count in (0,1,2,3,5):
        shapes.append(('option_count_'+str(count),{'options':['one','two','three','four','five'][:count]}))
    shapes += [('options_null',{'options':None}),('options_string',{'options':'one two three four'}),
               ('empty_option',{'options':['Blue','Red','','Green']}),
               ('whitespace_option',{'options':['Blue','Red','  ','Green']}),
               ('duplicate_option',{'options':['Blue','blue!','Red','Green']}),
               ('typed_option',{'options':['Blue',1,'Red','Green']})]
    for key in (-1,4,'0',True,None):shapes.append(('key_'+str(key),{'correct_index':key}))
    shapes += [('missing_key',{}),('evidence_null',{'evidence':None}),
               ('evidence_string',{'evidence':'bad'}),('evidence_empty',{'evidence':{}}),
               ('question_empty',{'question':'  '}),('question_long',{'question':'x'*1001}),
               ('support_long',{'evidence':{'evidence_ids':['R2'],'answer_support':'x'*501}}),
               ('support_empty',{'evidence':{'evidence_ids':['R2'],'answer_support':' '}}),
               ('difficulty_invalid',{'difficulty':'unknown'}),('index_string',{'question_index':'0'}),
               ('type_invalid',{'question_type':'unknown'})]
    for name,changes in shapes:
        row={**copy.deepcopy(base),**changes}
        if name=='missing_key':row.pop('correct_index')
        yield name,row


class ProviderContractTests(unittest.TestCase):
    def test_valid_four_options_keys_zero_and_three_initial_and_topup(self):
        harness=server_tests.ReadingServerPassageTests()
        for key in (0,3):
            for topup in (False,True):
                data=local_output()
                for row in data['questions']:
                    row['options'][0],row['options'][key]=row['options'][key],row['options'][0]
                    row['correct_index']=key
                first=copy.deepcopy(data);first['questions']=first['questions'][:1]
                later=copy.deepcopy(data);later['questions']=later['questions'][1:]
                for i,row in enumerate(later['questions']):row['question_index']=i
                result,error,calls,_=harness.generate([first,later] if topup else [data])
                with self.subTest(key=key,topup=topup):
                    self.assertIsNone(error);self.assertEqual(len(result.questions),5)
                    self.assertTrue(all(q.correct_index==key and len(q.options)==4 for q in result.questions))
                    self.assertEqual(calls.await_count,3 if topup else 2)

    def test_invalid_matrix_isolated_and_no_persistence(self):
        from test_reading_native_pdf import Harness
        selection=select_reading_passage(SOURCE,'B1')
        for name,row in invalid_rows():
            with self.subTest(shape=name):
                data={'questions':[row], 'passage':SOURCE,'instruction':'Read.'}
                self.assertEqual(candidate_pool(data,'reading','B1',SOURCE,'standard',reading_selection=selection)[2],[])
                # Keep legacy pure-validator coverage above; exercise the actual
                # native-PDF route below, with the corresponding wire shape.
                with Harness() as harness:
                    question=harness.data['questions'][0]
                    if name.startswith(('option_count_','options_')) or name in ('empty_option','whitespace_option','typed_option'):
                        question['options']=row['options']
                    elif name=='duplicate_option':question['options']=['Blue','blue','Red','Green']
                    elif name.startswith('key_'):question['correct_index']=row['correct_index']
                    elif name=='missing_key':question.pop('correct_index')
                    elif name=='evidence_null':question['evidence']=None
                    elif name in ('evidence_string','evidence_empty'):question['evidence']='Absent evidence.'
                    elif name.startswith('question_'):question['question']=row['question']
                    elif name=='support_long':question['evidence']='x'*3001
                    elif name=='support_empty':question['evidence']=' '
                    elif name=='difficulty_invalid':question['difficulty']='unknown'
                    elif name=='index_string':question['id']='0'
                    elif name=='type_invalid':question['type']='unknown'
                    else:self.fail('Unmapped native negative control: '+name)
                    traces=[]
                    with patch.object(diag,'_emit',side_effect=lambda record:traces.append(copy.deepcopy(record))):
                        response=harness.generate()
                    self.assertEqual(response.status_code,422)
                    self.assertEqual(response.json()['detail']['code'],'generation_invalid')
                    self.assertEqual(len(harness.calls),2)
                    self.assertTrue(all('generation' in call['text']['format']['name'] for call in harness.calls))
                    self.assertFalse(traces[-1]['persistence_reached'])
                    self.assertIsNone(harness.row);self.assertIsNone(harness.action)
                    self.assertEqual(harness.writes,0)

    def test_bad_options_precede_bad_reference_without_repair(self):
        row=local_output([0])['questions'][0];row['options']=row['options'][:3]
        row['evidence']={'evidence_ids':['R999']}
        with self.assertRaises(ValueError) as caught:validate_candidate(row,'standard')
        self.assertEqual(caught.exception.diagnostic_category,'INVALID_OPTIONS')
        self.assertEqual(len(row['options']),3)

    def test_initial_topup_schema_and_rendered_prompt_parity(self):
        selection=select_reading_passage(SOURCE,'B1')
        baseline=None
        for kinds in (None,['main_idea','vocabulary','cause_effect','inference'],['inference']):
            messages=reading_generation_messages(selection,'B1',[],[],1,kinds)
            payload=json.loads(messages[1]['content'])
            self.assertEqual(payload['candidate_count'],10);self.assertEqual(payload['option_count'],4)
            self.assertEqual(sum(payload['candidate_count_by_type'].values()),10)
            self.assertNotIn('alternatives_per_type',payload)
            self.assertIn('EXACTLY 4',messages[0]['content'])
            fmt=response_format('gpt-4o-mini',selection,kinds or LEVELS['B1'][1],'standard')
            self.assertTrue(fmt['json_schema']['strict'])
            from app.services.reading_reference_contract import reference_limits
            branches=fmt['json_schema']['schema']['properties']['questions']['items']['anyOf']
            for branch in branches:
                props=branch['properties']
                if baseline is None:baseline=props
                for field in ('options','correct_index','difficulty'):
                    self.assertEqual(props[field],baseline[field])
                self.assertEqual(props['options']['minItems'],4);self.assertEqual(props['options']['maxItems'],4)
                self.assertEqual(props['correct_index']['maximum'],3)
                ids=props['evidence']['properties']['evidence_ids']
                self.assertEqual(ids['items']['enum'],['R1','R2','R3','R4','R5'])
                for kind in props['question_type']['enum']:
                    self.assertEqual((ids['minItems'],ids['maxItems']),reference_limits(kind))

    def test_unknown_model_explicit_json_fallback_keeps_local_guards(self):
        self.assertEqual(response_format('unverified-model',select_reading_passage(SOURCE,'B1'),['detail'],'standard'),{'type':'json_object'})
        row=next(invalid_rows())[1]
        with self.assertRaises(ValueError):validate_candidate(row,'standard')

    def test_real_shape_bad_topups_fail_fixed_contract_preserving_one(self):
        first=local_output([0])
        second=repeated_rows([1,2,3,4]*2);third=local_output([1,2,3,4])
        for data in (second,third):
            for row in data['questions']:row['options']=row['options'][:3]
        result,error,calls,trace=server_tests.ReadingServerPassageTests().generate([first,second,third])
        self.assertIsNone(result);self.assertIsInstance(error,ValueError);self.assertEqual(calls.await_count,2)
        self.assertEqual([a['candidate_count_returned'] for a in trace['attempts']],[1,8])
        self.assertEqual([a['candidate_count_retained'] for a in trace['attempts']],[1,1])
        self.assertEqual([a['rejections'].get('INVALID_OPTIONS',0) for a in trace['attempts']],[0,8])

    def test_corrected_real_shape_assembles_five_in_three_calls(self):
        first=local_output([0]);second=repeated_rows([1,2,3,4]*2)
        result,error,calls,trace=server_tests.ReadingServerPassageTests().generate([first,second])
        self.assertIsNone(error);self.assertEqual(calls.await_count,3)
        self.assertEqual([a['candidate_count_returned'] for a in trace['attempts']],[1,8])
        self.assertEqual([a['candidate_count_retained'] for a in trace['attempts']],[1,5])
        self.assertEqual([q.question_type for q in result.questions],LEVELS['B1'][1])
        self.assertEqual(result.passage,SOURCE)
        self.assertEqual(calls.call_args.kwargs['response_format']['json_schema']['name'],'ulex_reading_semantic_verdicts')

    def test_refusal_and_truncation_safe_bounded(self):
        for choice in (NS(message=NS(content='PRIVATE_BODY',refusal='PRIVATE_REASON')),
                       NS(message=NS(content='PRIVATE_BODY'),finish_reason='length')):
            response=NS(choices=[choice])
            trace,calls,result,error=diagnostic_tests.DiagnosticTests().service([response]*3)
            self.assertIsInstance(error,ValueError);self.assertIsNone(result);self.assertEqual(calls.await_count,2)
            self.assertTrue(all(a['attempt_failures']=={'PROVIDER_CONTRACT_FAILURE':1} for a in trace['attempts']))
            self.assertNotIn('PRIVATE_',json.dumps(trace))

    def test_schema_api_rejection_safe_no_downgrade_or_extra_call(self):
        exc=BadRequestError('PRIVATE_BODY',response=httpx.Response(400,request=httpx.Request('POST','https://fixture.invalid')),body={'private':'PRIVATE_BODY'})
        trace,calls,result,error=diagnostic_tests.DiagnosticTests().service([exc])
        self.assertIsInstance(error,ValueError);self.assertEqual(calls.await_count,1)
        self.assertEqual(trace['attempts'][0]['attempt_failures'],{'PROVIDER_CONTRACT_FAILURE':1})
        self.assertNotIn('PRIVATE_',json.dumps(trace))

    def test_reference_subreasons_and_bounded_private_free_facts(self):
        cases=[(None,'REFERENCE_MISSING'),('bad','REFERENCE_MALFORMED'),({},'REFERENCE_MISSING'),
               ({'evidence_ids':None},'REFERENCE_MALFORMED'),
               ({'evidence_ids':[]},'REFERENCE_CARDINALITY_INVALID'),
               ({'evidence_ids':['R1','R2','R3']},'REFERENCE_CARDINALITY_INVALID'),
               ({'evidence_ids':['R1','R1']},'REFERENCE_DUPLICATE'),
               ({'evidence_ids':['PRIVATE_UNKNOWN']},'REFERENCE_UNKNOWN'),
               ({'evidence_ids':['R1','R5']},'REFERENCE_NON_ADJACENT'),
               ({'evidence_ids':['R1'],'source_quote':'PRIVATE_CONFLICT'},'REFERENCE_EXPLICIT_QUOTE_CONFLICT')]
        selection=select_reading_passage(SOURCE,'B1')
        for evidence,reason in cases:
            trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
            try:
                with self.assertRaises(ValueError) as caught:resolve_reading_row({'question_type':'inference','evidence':evidence},selection)
                self.assertEqual(caught.exception.diagnostic_category,'INVALID_REFERENCE')
                self.assertEqual(trace.attempt['reference_failures'],{reason:1})
                self.assertNotIn('PRIVATE_',json.dumps(trace.data));self.assertNotIn('R1',json.dumps(trace.data))
            finally:diag._current.reset(token)
        trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
        try:
            with self.assertRaises(ValueError):resolve_reading_row({'question_type':'detail','evidence':{'evidence_ids':['R1','R2']}},selection)
            self.assertEqual(trace.attempt['reference_failures'],{'REFERENCE_TYPE_NOT_ALLOWED':1})
            self.assertTrue(trace.attempt['reference_facts'][0]['adjacent_reference_flag'])
            self.assertFalse(trace.attempt['reference_facts'][0]['multi_unit_allowed_for_type'])
            diag.reference_result('PRIVATE_REASON',reference_count=999999,source='PRIVATE_TEXT',duplicate_reference_flag='PRIVATE_TEXT')
            self.assertEqual(trace.attempt['reference_facts'][-1],{'reference_count':1000})
        finally:diag._current.reset(token)

    def test_literal_membership_and_reference_admissibility_are_separate(self):
        selection=select_reading_passage(SOURCE,'B1')
        trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
        try:
            with self.assertRaises(ValueError) as caught:
                resolve_reading_row({'evidence':{'source_quote':'A wholly absent toy quote.','passage_quote':'A wholly absent toy quote.'}},selection)
            self.assertEqual(caught.exception.diagnostic_category,'EVIDENCE_NOT_IN_SOURCE')
            self.assertEqual(trace.attempt['reference_failures'],{})
            row=local_output([0])['questions'][0]
            row['evidence']={'evidence_ids':['R2'],'source_quote':selection.catalog[1]['text']}
            resolved=resolve_reading_row(row,selection)
            self.assertEqual(resolved['evidence']['source_quote'],selection.catalog[1]['text'])
            facts=trace.attempt['reference_facts'][-1]
            self.assertEqual(facts,{'reference_count':1,'duplicate_reference_flag':False,
                'adjacent_reference_flag':True,'multi_unit_allowed_for_type':False,
                'explicit_quote_present':True,'explicit_quote_consistent':True})
        finally:diag._current.reset(token)

    def test_private_capture_keeps_original_count_and_fixed_reference_provenance(self):
        # Private diagnostics enabled only inside a temporary invented fixture.
        with tempfile.TemporaryDirectory() as directory, patch.object(deep,'OUTPUT',Path(directory)/'private'), patch.object(settings,'APP_ENV','test'), patch.object(settings,'GENERATION_DIAGNOSTICS',True), patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True):
            request_id=str(uuid.uuid4());private_token=deep.start(request_id)
            trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
            try:
                rows=local_output([0,1])['questions']
                rows[0]['options'].append('Extra invented option')
                rows[1]['evidence']={'evidence_ids':['R1','R5']}
                selection=select_reading_passage(SOURCE,'B1')
                candidate_pool({'questions':rows,'passage':SOURCE,'instruction':'Read.'},'reading','B1',SOURCE,'standard',reading_selection=selection)
            finally:deep.finish(private_token);diag._current.reset(token)
            capture=json.loads((Path(directory)/'private'/f'{request_id}.json').read_text())
            records=capture['rejected_candidates']
            self.assertEqual(records[0]['option_count'],5);self.assertEqual(len(records[0]['options']),4)
            self.assertEqual(records[1]['primary_category'],'INVALID_REFERENCE')
            self.assertEqual(records[1]['secondary_category'],'REFERENCE_NON_ADJACENT')
            self.assertFalse(records[1]['reference_facts']['adjacent_reference_flag'])
            normal=json.dumps(trace.data)
            self.assertNotIn(SOURCE,normal);self.assertNotIn('R1',normal);self.assertNotIn('R5',normal)


if __name__=='__main__':unittest.main()
