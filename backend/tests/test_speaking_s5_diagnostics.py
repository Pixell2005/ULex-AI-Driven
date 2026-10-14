"""Only synthetic candidates; no provider/live database calls or private capture."""
import asyncio
import copy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from app.core import generation_diagnostics as diag
from app.services import speaking_generation as generation,speaking_source as source,speaking_semantics as semantic
from test_speaking_s3 import SOURCE,TASK,decision,client


class DiagnosticTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self,outputs,*,material=SOURCE,recent=None,enabled=True,sink_failure=False,prepare_error=None):
        fake,call=client(outputs)
        trace=diag.Trace();trace.note({'skill':'speaking','cefr':'B1'});token=diag._current.set(trace if enabled else None)
        try:
            with patch('app.services.openai_service._get_client',return_value=fake):
                with patch.object(diag,'_speaking_event',side_effect=RuntimeError('PRIVATE LOGGER BODY')) if sink_failure else patch.object(diag,'_speaking_event',wraps=diag._speaking_event):
                    with patch.object(generation,'prepare',side_effect=prepare_error) if prepare_error else patch.object(generation,'prepare',wraps=generation.prepare):
                        try:
                            result=await generation.generate(material,'B1',recent or [],[])
                            outcome=('accepted',result.__dict__)
                        except (ValueError,RuntimeError,TypeError,KeyError,IndexError,AttributeError) as error:
                            outcome=(type(error).__name__,str(error))
            return outcome,trace,call
        finally:diag._current.reset(token)
    def attempts(self,trace):return [a['speaking'] for a in trace.data['attempts']]
    def kinds(self,trace):return [c['call_kind'] for c in trace.data['speaking']['calls']]
    async def test_schema_invalid_twice_has_exact_categories_two_calls_and_final_reason(self):
        bad={**TASK,'PRIVATE_EXTRA_FIELD':'PRIVATE_BODY'}
        outcome,trace,call=await self.run_case([bad,bad])
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,2)
        self.assertEqual(self.kinds(trace),['GENERATION','GENERATION'])
        for a in self.attempts(trace):
            self.assertEqual(a['rejection_category'],'SCHEMA_FIELD_SET_INVALID');self.assertTrue(a['envelope_valid']);self.assertTrue(a['json_valid'])
            self.assertTrue(a['local_prepare_reached']);self.assertFalse(a['local_prepare_valid']);self.assertFalse(a['semantic_reached'])
        self.assertEqual(trace.data['speaking']['final_category'],'NO_VALID_SPEAKING_CANDIDATE')
        self.assertEqual(trace.data['final_stage'],'SPEAKING_NO_VALID_CANDIDATE')
    async def test_quote_zero_and_multiple_are_distinct(self):
        for quote,material,category,occurrence in [('Absent synthetic fact.',SOURCE,'QUOTE_NOT_FOUND','ZERO'),(TASK['source_quote'],SOURCE+' '+SOURCE,'QUOTE_NOT_UNIQUE','MULTIPLE')]:
            bad={**TASK,'source_quote':quote};_,trace,_=await self.run_case([bad,bad],material=material)
            self.assertEqual(self.attempts(trace)[0]['rejection_category'],category);self.assertEqual(self.attempts(trace)[0]['quote_occurrence'],occurrence)
    async def test_all_text_categories_and_known_fields(self):
        for field in ['question','instruction','source_quote','expected_response_context']:
            for value,category in [(42,'TEXT_TYPE_INVALID'),('  ','TEXT_EMPTY'),('x'*3001,'TEXT_LENGTH_INVALID'),('x\x00y','TEXT_CONTROL_INVALID')]:
                bad={**TASK,field:value};_,trace,_=await self.run_case([bad,bad])
                a=self.attempts(trace)[0];self.assertEqual(a['rejection_category'],category);self.assertEqual(a['field'],field)
    async def test_local_language_productivity_and_binary_categories(self):
        for task,category in [('Jelaskan dengan contoh.','LOCAL_NON_ENGLISH'),('Choose the correct answer.','LOCAL_NOT_PRODUCTIVE'),('Is sunlight useful?','LOCAL_YES_NO_ONLY')]:
            bad={**TASK,'question':task,'instruction':'Give your answer.'};_,trace,_=await self.run_case([bad,bad])
            self.assertEqual(self.attempts(trace)[0]['rejection_category'],category)
    async def test_envelope_and_json_categories(self):
        for response,category in [(NS(choices=[]),'GENERATION_ENVELOPE_INVALID'),
            (NS(choices=[NS(message=NS(content='{}',refusal=None),finish_reason='length')]),'GENERATION_ENVELOPE_INVALID'),
            (NS(choices=[NS(message=NS(content='{',refusal=None),finish_reason='stop')]),'GENERATION_JSON_INVALID'),
            (NS(choices=[NS(message=NS(content='{"x":1,"x":2}',refusal=None),finish_reason='stop')]),'GENERATION_JSON_INVALID')]:
            create=AsyncMock(side_effect=[response,response]);fake=NS(chat=NS(completions=NS(create=create)))
            trace=diag.Trace();trace.note({'skill':'speaking'});token=diag._current.set(trace)
            try:
                with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(ValueError):await generation.generate(SOURCE,'B1',[],[])
                self.assertEqual(self.attempts(trace)[0]['rejection_category'],category)
                self.assertEqual(create.await_count,2)
            finally:diag._current.reset(token)
    async def test_local_rejection_then_success_is_three_calls(self):
        outcome,trace,call=await self.run_case([{**TASK,'source_quote':'absent'},TASK,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,3)
        self.assertEqual(self.kinds(trace),['GENERATION','GENERATION','TASK_VERIFIER'])
        self.assertEqual(self.attempts(trace)[1]['semantic_result'],'ACCEPTED');self.assertTrue(self.attempts(trace)[1]['accepted_candidate'])
        self.assertEqual(self.attempts(trace)[1]['quote_occurrence'],'ONE')
    async def test_semantic_rejection_then_acceptance_four_calls_and_fixed_reason(self):
        negative=decision(failed='cefr_suitable',reason='CEFR_MISMATCH')
        outcome,trace,call=await self.run_case([TASK,negative,TASK,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,4)
        a=self.attempts(trace)[0];self.assertEqual(a['semantic_reason_code'],'CEFR_MISMATCH');self.assertEqual(a['failed_checks'],['cefr_suitable'])
        self.assertEqual(a['rejection_category'],'SEMANTIC_REJECTED')
    async def test_both_semantic_rejected_exhaust_without_extra_call(self):
        negative=decision(failed='task_grounded',reason='UNGROUNDED')
        outcome,trace,call=await self.run_case([TASK,negative]*2)
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
        self.assertEqual(trace.data['speaking']['semantic_rejection_count'],2)
        self.assertEqual(self.kinds(trace),['GENERATION','TASK_VERIFIER']*2)
    async def test_malformed_verifier_invalid_no_regeneration(self):
        for response in [{'candidate_index':999},{**decision(),'task_grounded':1},{**decision(),'reason_code':'PRIVATE_REASON'}]:
            outcome,trace,call=await self.run_case([TASK,response])
            self.assertEqual(outcome[0],'RuntimeError');self.assertEqual(call.await_count,2)
            a=self.attempts(trace)[0];self.assertTrue(a['semantic_returned']);self.assertEqual(a['semantic_result'],'INVALID');self.assertEqual(a['rejection_category'],'SEMANTIC_RESPONSE_INVALID')
    async def test_accepted_first_and_source_metrics(self):
        outcome,trace,call=await self.run_case([TASK,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
        self.assertEqual(trace.data['speaking']['source'],{'source_outer_length':len(SOURCE),'speaking_block_length':len(SOURCE),'eligible_block_count':1,'usable_source':True})
        self.assertIn('SPEAKING_SEMANTIC_VERIFIER',trace.data['stages']);self.assertIn('SPEAKING_CANDIDATE_ACCEPTED',trace.data['stages'])
    async def test_unusable_source_zero_calls(self):
        outcome,trace,call=await self.run_case([],material='Page 1')
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,0)
        self.assertEqual(trace.data['speaking']['final_category'],'SOURCE_UNUSABLE')
    async def test_unknown_exception_only_other_and_original_behavior(self):
        for error in [ValueError('PRIVATE EXCEPTION BODY'),TypeError('PRIVATE EXCEPTION BODY')]:
            outputs=[TASK,TASK] if isinstance(error,ValueError) else [TASK]
            outcome,trace,call=await self.run_case(outputs,prepare_error=error)
            self.assertEqual(self.attempts(trace)[0]['rejection_category'],'OTHER_VALIDATION_FAILURE')
            self.assertNotIn('PRIVATE',json.dumps(trace.data))
            self.assertEqual(call.await_count,2 if isinstance(error,ValueError) else 1)
    async def test_disabled_and_broken_sink_do_not_change_behavior_requests_or_budget(self):
        for outputs in [[TASK,decision()],[{**TASK,'extra':1}]*2,[TASK,decision(failed='task_grounded',reason='UNGROUNDED')]*2,[TASK,{'candidate_index':1}]]:
            normal,_,normal_call=await self.run_case(outputs)
            for kwargs in [{'enabled':False},{'sink_failure':True}]:
                result,trace,call=await self.run_case(outputs,**kwargs)
                self.assertEqual(result,normal);self.assertEqual(call.await_args_list,normal_call.await_args_list)
                self.assertNotIn('speaking',trace.data)
    async def test_private_sentinels_absent_from_trace_and_generation_jsonl(self):
        sentinels=['PRIVATE_SOURCE_SENTINEL','PRIVATE_QUOTE_SENTINEL','PRIVATE_PROVIDER_BODY','sk-PRIVATE_KEY','Bearer PRIVATE_TOKEN','PRIVATE_TRANSCRIPT']
        material=SOURCE+' '+' '.join(sentinels)
        bad={**TASK,'extra':sentinels}
        _,trace,_=await self.run_case([bad,bad],material=material)
        token=diag._current.set(trace)
        try:
            diag.speaking_observe('rejection_detail',category=sentinels[0],field=sentinels[1],transcript=sentinels[-1],body=sentinels)
            diag.speaking_observe('semantic_result',result='INVALID',reason=sentinels[0],failed_checks=sentinels)
        finally:diag._current.reset(token)
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'generation.jsonl'
            logger=NS(info=lambda value:path.write_text(value,encoding='utf-8'))
            with patch.object(diag,'_logger',logger):diag._emit(trace.data)
            serialized=path.read_text(encoding='utf-8')
            for sentinel in sentinels:self.assertNotIn(sentinel,serialized)
        private_task={**TASK,'question':TASK['question']+' '+sentinels[0],
            'instruction':TASK['instruction']+' '+sentinels[-1],
            'expected_response_context':sentinels[2]}
        variants=[{**private_task,'source_quote':sentinels[1]},
            {**private_task,'instruction':'Choose the correct answer. '+sentinels[2]},
            {**private_task,'question':'Jelaskan dengan contoh. '+sentinels[0]},
            {**private_task,'question':'Is sunlight useful? '+sentinels[0],'instruction':sentinels[2]},
            {**private_task,'source_quote':sentinels[1]+'x'*801},
            {**private_task,'instruction':sentinels[2]+'\x00'}]
        traces=[]
        for candidate in variants:
            _,record,_=await self.run_case([candidate,candidate],material=material);traces.append(record.data)
        for outputs in [[private_task,decision()],[private_task,decision(failed='task_grounded',reason='UNGROUNDED')]*2,
            [private_task,{'reason_code':sentinels[2]}]]:
            _,record,_=await self.run_case(outputs,material=material);traces.append(record.data)
        for payload in traces:
            for sentinel in sentinels:self.assertNotIn(sentinel,json.dumps(payload))
    async def test_unknown_fields_enums_and_counts_are_bounded(self):
        _,trace,_=await self.run_case([TASK,decision()])
        token=diag._current.set(trace)
        try:
            diag.speaking_observe('source_result',block_length=999999,eligible_count=999999)
            for i in range(10):diag.speaking_observe('provider_start',kind='GENERATION')
            diag.speaking_observe('semantic_result',result='REJECTED',reason='PRIVATE_REASON',failed_checks=['task_grounded','PRIVATE_CHECK'])
        finally:diag._current.reset(token)
        record=trace.data['speaking'];self.assertLessEqual(len(record['calls']),4);self.assertLessEqual(record['generation_call_count'],2)
        self.assertEqual(record['source']['speaking_block_length'],4000);self.assertEqual(record['source']['eligible_block_count'],12000)
        self.assertNotIn('PRIVATE',json.dumps(trace.data))


class PreservationTests(unittest.TestCase):
    def test_only_four_expected_production_files_modified(self):
        from speaking_s5_diagnostics_test_support import ROOT,FILES
        baseline=json.loads((ROOT/'docs/speaking-s5-diagnostics-baseline.json').read_text(encoding='utf-8-sig'))
        for name,digest in baseline['files'].items():
            if name.replace('\\','/') not in FILES:self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest().upper(),digest,name)
    def test_original_source_acceptance_and_provenance_equal_on_fixtures(self):
        from speaking_s5_diagnostics_test_support import original
        old={};exec(compile(original('backend/app/services/speaking_source.py'),'<checkpoint>','exec'),old)
        for material in [SOURCE,SOURCE+'\nInstructions: submit your response.',SOURCE+' '+SOURCE,'Page 1','x'*4001]:
            for function in ['usable_source','prepare']:
                args=(material,) if function=='usable_source' else (TASK,material,'B1')
                def outcome(call):
                    try:return ('value',call(*args))
                    except Exception as error:return (type(error).__name__,str(error))
                self.assertEqual(outcome(old[function]),outcome(getattr(source,function)))
        for field in TASK:
            for value in [None,42,'',' '*5,'x'*3001,'x\x00y']:
                data={**TASK,field:value}
                def outcome(call):
                    try:return ('value',call(data,SOURCE,'B1'))
                    except Exception as error:return (type(error).__name__,str(error))
                self.assertEqual(outcome(old['prepare']),outcome(source.prepare))
    def test_generation_outcome_and_actual_sdk_arguments_equal_checkpoint(self):
        from speaking_s5_diagnostics_test_support import original
        old_source={};old_semantic={};old_generation={}
        for name,namespace in [('speaking_source',old_source),('speaking_semantics',old_semantic),('speaking_generation',old_generation)]:
            exec(compile(original('backend/app/services/'+name+'.py'),'<checkpoint>','exec'),namespace)
        old_generation.update(usable_source=old_source['usable_source'],prepare=old_source['prepare'],request=old_semantic['request'],verify=old_semantic['verify'])
        negative=decision(failed='task_grounded',reason='UNGROUNDED')
        cases=[[TASK,decision()],[{**TASK,'extra':1}]*2,[{**TASK,'source_quote':'absent'},TASK,decision()],
            [TASK,negative,TASK,decision()],[TASK,negative]*2,[TASK,{'candidate_index':999}]]
        for outputs in cases:
            results=[];requests=[]
            for function in [old_generation['generate'],generation.generate]:
                fake,call=client(outputs)
                with patch('app.services.openai_service._get_client',return_value=fake):
                    try:results.append(('accepted',asyncio.run(function(SOURCE,'B1',[],[])).__dict__))
                    except (ValueError,RuntimeError) as error:results.append((type(error).__name__,str(error)))
                requests.append(call.await_args_list)
            self.assertEqual(results[0],results[1]);self.assertEqual(requests[0],requests[1])


class HttpDiagnosticTests(unittest.TestCase):
    def run_http(self,outputs,*,enabled=True,emit_failure=False,sink_failure=False):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from app.core.config import settings
        from test_phase16_security import MATERIAL,SESSION,ACTIVE,IDENTITY
        from generation_test_support import safe_rpc
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        snapshots=[];fake,call=client(outputs)
        def emit(data):
            snapshots.append(copy.deepcopy(data))
            if emit_failure:raise RuntimeError('PRIVATE LOGGER CREDENTIAL')
        try:
            with (TestClient(app) as browser,patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',enabled),
                patch('app.routes.ai.require_material_access'),patch('app.routes.ai.supabase_get_one',side_effect=lambda table,*a,**k:{'id':MATERIAL,'file_url':'private.pdf'} if table=='materials' else {**ACTIVE,'cefr_level':'B1'}),
                patch('app.routes.ai.load_recent_context',return_value=([],[])),patch('app.routes.ai.extract_from_private_storage',return_value=NS(text=SOURCE)),
                patch('app.routes.ai.generation_rpc',side_effect=safe_rpc) as persist,patch('app.services.openai_service._get_client',return_value=fake),
                patch.object(diag,'_emit',side_effect=emit)):
                with patch.object(diag,'_speaking_event',side_effect=RuntimeError('PRIVATE OBSERVER CREDENTIAL')) if sink_failure else patch.object(diag,'_speaking_event',wraps=diag._speaking_event):
                    response=browser.post('/api/ai/exercise',json={'action_id':SESSION,'material_id':MATERIAL,'skill':'speaking','level':'B1'})
            return response,snapshots,call,persist.call_count
        finally:app.dependency_overrides.clear()
    def test_public_422_and_no_persistence_with_private_diagnostics(self):
        bad={**TASK,'extra':'PRIVATE RESPONSE BODY'}
        negative=decision(failed='task_grounded',reason='UNGROUNDED')
        for outputs,count in [([bad,bad],2),([TASK,negative]*2,4)]:
            response,snapshots,call,persistence=self.run_http(outputs)
            self.assertEqual(response.status_code,422);self.assertEqual(response.json()['detail']['code'],'generation_invalid')
            self.assertEqual(call.await_count,count);self.assertEqual(persistence,1)  # Recovery query only.
            self.assertFalse(snapshots[0]['persistence_reached']);self.assertEqual(snapshots[0]['speaking']['final_category'],'NO_VALID_SPEAKING_CANDIDATE')
            self.assertNotIn('SCHEMA_FIELD_SET_INVALID',response.text);self.assertNotIn('SEMANTIC_REJECTED',response.text);self.assertNotIn('PRIVATE',json.dumps(snapshots))
    def test_malformed_verifier_retains_safe_502(self):
        response,snapshots,call,persistence=self.run_http([TASK,{'candidate_index':999}])
        self.assertEqual(response.status_code,502);self.assertEqual(response.json()['detail']['code'],'generation_unavailable')
        self.assertEqual(call.await_count,2);self.assertEqual(persistence,1)
        self.assertEqual(snapshots[0]['attempts'][0]['speaking']['semantic_result'],'INVALID')
    def test_emit_failure_sink_failure_and_disabled_trace_preserve_response_and_calls(self):
        for outputs in [[TASK,decision()],[{**TASK,'extra':1}]*2]:
            normal,_,normal_calls,normal_persist=self.run_http(outputs)
            for options in [{'emit_failure':True},{'sink_failure':True},{'enabled':False}]:
                response,_,call,persist=self.run_http(outputs,**options)
                self.assertEqual(response.status_code,normal.status_code);self.assertEqual(response.json(),normal.json())
                self.assertEqual(call.await_args_list,normal_calls.await_args_list);self.assertEqual(persist,normal_persist)

if __name__=='__main__':unittest.main()
