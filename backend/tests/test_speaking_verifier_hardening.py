from speaking_native_preservation_support import request_before_native
"""Synthetic-only gate, schema, privacy and behavior preservation regressions."""
import ast
import asyncio
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from app.core import generation_diagnostics as diag
from app.services import speaking_semantics as semantic
from test_speaking_s3 import EVIDENCE_TASK,decision,client
import test_speaking_s5_diagnostics as harness


def response(content,finish='stop',refusal=None):
    return NS(choices=[NS(message=NS(content=content,refusal=refusal),finish_reason=finish)])


def obj(value):return response(json.dumps(value))
def changed(**values):return {**decision(),**values}


CASES=[]
def case(name,category,value,field=None,json_valid=True,envelope_valid=True,reached=True):
    CASES.append((name,category,value,field,json_valid,envelope_valid,reached))
for name,value in [('missing_choices',NS()),('empty_choices',NS(choices=[])),
    ('missing_message',NS(choices=[NS(finish_reason='stop')])),('refusal',response('{}',refusal='PRIVATE_REFUSAL')),
    ('finish_length',response('{}',finish='length')),('finish_filter',response('{}',finish='content_filter'))]:
    case(name,'VERIFIER_ENVELOPE_INVALID',value,json_valid=False,envelope_valid=False,reached=False)
for name,value in [('null',None),('empty',''),('oversize','x'*20001),('malformed','{'),
    ('fenced','```json\n{}\n```'),('duplicate','{"a":1,"a":2}'),('nan','{"a":NaN}'),('infinity','{"a":Infinity}')]:
    case('json_'+name,'VERIFIER_JSON_INVALID',response(value),json_valid=False,reached=False)
for name,value in [('array',[]),('null',None),('missing',{k:v for k,v in decision().items() if k!='task_grounded'}),
    ('extra',changed(PRIVATE_UNKNOWN_FIELD='PRIVATE_PROVIDER_BODY')),
    ('reason_alias',{**{k:v for k,v in decision().items() if k!='reason_code'},'reason':'ACCEPTED'})]:
    case('keys_'+name,'VERIFIER_KEY_SET_INVALID',obj(value))
for name,value in [('string','0'),('float',0.0),('bool',False),('null',None),('nonzero',1)]:
    case('index_'+name,'VERIFIER_INDEX_INVALID',obj(changed(candidate_index=value)),'candidate_index')
for check in semantic.TASK_CHECKS:
    for name,value in [('string','true'),('int',1),('null',None)]:
        case(check+'_'+name,'VERIFIER_BOOLEAN_TYPE_INVALID',obj(changed(**{check:value})),check)
for name,value in [('unknown','PRIVATE_ARBITRARY_REASON'),('lowercase','accepted'),('null',None),('array',['ACCEPTED']),('object',{})]:
    case('reason_'+name,'VERIFIER_REASON_INVALID',obj(changed(reason_code=value)),'reason_code')
case('all_true_negative','VERIFIER_BOOLEAN_CONSISTENCY_INVALID',obj(changed(reason_code='UNCERTAIN')),'reason_code')
case('false_accepted','VERIFIER_ACCEPTED_CONSISTENCY_INVALID',obj(changed(task_grounded=False)),'reason_code')


class GateTests(unittest.TestCase):
    def run_response(self,value,**options):
        call=AsyncMock(side_effect=[obj(EVIDENCE_TASK),value]);fake=NS(chat=NS(completions=NS(create=call)))
        with patch.object(harness,'client',return_value=(fake,call)):
            public,traces,_,rpc=harness.HttpDiagnosticTests().run_http([],**options)
        return public,traces,call,rpc
    def assert_gate(self,entry):
        name,category,value,field,json_valid,envelope_valid,reached=entry
        public,traces,call,rpc=self.run_response(value)
        self.assertEqual(public.status_code,502);self.assertEqual(public.json()['detail']['code'],'generation_unavailable')
        self.assertEqual(call.await_count,2);self.assertEqual(rpc,1)
        trace=traces[0];record=trace['attempts'][0]['speaking']
        self.assertTrue(record['local_prepare_valid']);self.assertTrue(record['semantic_returned']);self.assertTrue(record['envelope_valid']);self.assertTrue(record['json_valid'])
        self.assertEqual(record['verifier_envelope_valid'],envelope_valid);self.assertEqual(record['verifier_json_valid'],json_valid)
        self.assertEqual(record['verifier_verdict_reached'],reached);self.assertFalse(record['verifier_verdict_valid'])
        self.assertEqual(record['verifier_invalid_category'],category);self.assertEqual(record['verifier_invalid_field'],field)
        self.assertEqual(record['semantic_result'],'INVALID');self.assertIsNone(record['semantic_reason_code']);self.assertEqual(record['failed_checks'],[])
        self.assertFalse(record['verifier_transport_failed']);self.assertFalse(trace['persistence_reached']);self.assertFalse(trace['persistence_succeeded'])
        self.assertNotIn('PRIVATE',json.dumps(trace));self.assertNotIn(category,public.text)
    def test_transport_separate_from_contract_invalid(self):
        public,traces,call,rpc=self.run_response(RuntimeError('PRIVATE_EXCEPTION_KEY_TOKEN'))
        record=traces[0]['attempts'][0]['speaking']
        self.assertEqual(public.status_code,502);self.assertEqual(call.await_count,2);self.assertEqual(rpc,1)
        self.assertTrue(record['verifier_transport_failed']);self.assertFalse(record['semantic_returned']);self.assertIsNone(record['verifier_invalid_category'])
        self.assertNotIn('PRIVATE',json.dumps(traces))
    def test_unexpected_local_errors_are_safe_other(self):
        for error in [ValueError('PRIVATE_LOCAL_BODY'),RuntimeError('PRIVATE_LOCAL_BODY')]:
            with patch.object(semantic,'verdict',side_effect=error):public,traces,call,_=self.run_response(obj(decision()))
            self.assertEqual(public.status_code,502);self.assertEqual(call.await_count,2)
            self.assertEqual(traces[0]['attempts'][0]['speaking']['verifier_invalid_category'],'VERIFIER_OTHER_INVALID')
            self.assertNotIn('PRIVATE',json.dumps(traces))
    def test_json_recursion_boundary_is_safe_other(self):
        real=semantic.strict_json
        def parse(content):
            if content=='SYNTHETIC_RECURSION':raise RecursionError('PRIVATE_PARSER_EXCEPTION')
            return real(content)
        with patch.object(semantic,'strict_json',side_effect=parse):
            public,traces,call,_=self.run_response(response('SYNTHETIC_RECURSION'))
        record=traces[0]['attempts'][0]['speaking']
        self.assertEqual(public.status_code,502);self.assertEqual(call.await_count,2)
        self.assertTrue(record['verifier_envelope_valid']);self.assertFalse(record['verifier_json_valid'])
        self.assertEqual(record['verifier_invalid_category'],'VERIFIER_OTHER_INVALID');self.assertFalse(record['verifier_verdict_reached'])
        self.assertNotIn('PRIVATE',json.dumps(traces))
    def test_sink_failure_disabled_and_emit_failure_preserve_requests_and_http(self):
        for value in [obj(decision()),obj(changed(candidate_index='0')),RuntimeError('PRIVATE_PROVIDER_ERROR')]:
            baseline,_,baseline_call,baseline_rpc=self.run_response(value)
            for options in [{'sink_failure':True},{'enabled':False},{'emit_failure':True}]:
                public,_,call,rpc=self.run_response(value,**options)
                self.assertEqual(public.status_code,baseline.status_code);self.assertEqual(public.json(),baseline.json())
                self.assertEqual(call.await_args_list,baseline_call.await_args_list);self.assertEqual(rpc,baseline_rpc)
    def test_valid_acceptance_negative_repair_and_exhaustion_http(self):
        negative=decision(failed='cefr_suitable',reason='UNGROUNDED')  # no new reason-to-check mapping
        for outputs,status,calls in [([EVIDENCE_TASK,decision()],200,2),
            ([EVIDENCE_TASK,negative,EVIDENCE_TASK,decision()],200,4),([EVIDENCE_TASK,negative]*2,422,4)]:
            public,traces,call,rpc=harness.HttpDiagnosticTests().run_http(outputs)
            self.assertEqual(public.status_code,status);self.assertEqual(call.await_count,calls)
            for item in traces[0]['attempts']:
                record=item['speaking'];self.assertTrue(record['verifier_verdict_valid']);self.assertIsNone(record['verifier_invalid_category'])
                self.assertTrue(record['verifier_verdict_reached']);self.assertTrue(record['verifier_json_valid'])
            self.assertEqual(rpc,2 if status==200 else 1)
    def test_privacy_and_allowlisted_field_guards(self):
        _,traces,_,_=self.run_response(obj(changed(reason_code='PRIVATE_REASON_TOKEN')))
        trace=diag.Trace();trace.note({'skill':'speaking'});token=diag._current.set(trace)
        try:
            diag.speaking_observe('attempt',number=1)
            diag.speaking_observe('verifier_invalid',category='PRIVATE_UNKNOWN_ENUM',field='PRIVATE_UNKNOWN_KEY',
                body='PRIVATE_SOURCE_EVIDENCE_TRANSCRIPT',prompt='PRIVATE_PROMPT',exception='PRIVATE_EXCEPTION')
            diag.speaking_observe('semantic_result',result='INVALID',reason='ACCEPTED',failed_checks=['task_grounded'])
            record=trace.data['attempts'][0]['speaking']
            self.assertEqual(record['verifier_invalid_category'],'VERIFIER_OTHER_INVALID');self.assertIsNone(record['verifier_invalid_field'])
            self.assertIsNone(record['semantic_reason_code']);self.assertEqual(record['failed_checks'],[])
            self.assertNotIn('PRIVATE',json.dumps([trace.data,traces]))
        finally:diag._current.reset(token)


def add_gate_test(entry):
    def test(self):self.assert_gate(entry)
    setattr(GateTests,'test_gate_'+entry[0],test)
for entry in CASES:add_gate_test(entry)


class SchemaPreservationTests(unittest.TestCase):
    def test_schema_exact_and_outgoing_request_task_only(self):
        public,_,call,_=harness.HttpDiagnosticTests().run_http([EVIDENCE_TASK,decision()])
        self.assertEqual(public.status_code,200)
        generation,verifier=[c.kwargs for c in call.await_args_list]
        self.assertEqual(generation['response_format'],{'type':'json_object'})
        schema=verifier['response_format'];self.assertEqual(schema['type'],'json_schema');self.assertTrue(schema['json_schema']['strict'])
        root=schema['json_schema']['schema'];required={'candidate_index','reason_code',*semantic.TASK_CHECKS}
        self.assertEqual(root['type'],'object');self.assertFalse(root['additionalProperties'])
        self.assertEqual(set(root['required']),required);self.assertEqual(set(root['properties']),required)
        self.assertEqual(root['properties']['candidate_index'],{'type':'integer','enum':[0]})
        for key in semantic.TASK_CHECKS:self.assertEqual(root['properties'][key],{'type':'boolean'})
        self.assertEqual(root['properties']['reason_code'],{'type':'string','enum':list(semantic.REASONS)})
        self.assertEqual(verifier['max_completion_tokens'],600);self.assertNotIn('temperature',verifier);self.assertFalse(verifier['store'])
        prompt=verifier['messages'][0]['content']
        for phrase in ['no additional fields','JSON integer 0','JSON true or false','ONE fixed enum string','No markdown or code fences','allowed negative enum string']:self.assertIn(phrase,prompt)
    def test_installed_sdk_serializes_schema_with_mock_http_transport(self):
        import httpx
        from openai import AsyncOpenAI
        captured=[]
        def handler(request):
            captured.append(json.loads(request.content))
            return httpx.Response(200,json={'id':'synthetic','object':'chat.completion','created':0,'model':'gpt-4o-mini',
                'choices':[{'index':0,'message':{'role':'assistant','content':json.dumps(decision())},'finish_reason':'stop'}]})
        async def run():
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
                async with AsyncOpenAI(api_key='SYNTHETIC_UNUSED',http_client=http,max_retries=0) as sdk:
                    self.assertTrue(await semantic.verify(sdk,'task',{'candidate_index':0,'level':'B1'}))
        asyncio.run(run());self.assertEqual(len(captured),1)
        self.assertEqual(captured[0]['response_format'],semantic.task_response_format())
    def test_feedback_request_prompt_and_outcomes_frozen(self):
        root=Path(__file__).resolve().parents[2]
        old={};exec(compile(subprocess.check_output(['git','show','6d26ec7:backend/app/services/speaking_semantics.py'],cwd=root),'<checkpoint>','exec'),old)
        self.assertEqual(old['TASK_CHECKS'],semantic.TASK_CHECKS[:-1]);self.assertEqual(old['REASONS'],semantic.REASONS);self.assertEqual(old['CEFR'],semantic.CEFR)
        for value in [decision('feedback'),decision('feedback',failed='scores_calibrated',reason='UNGROUNDED')]:
            requests=[];results=[]
            for verify in [old['verify'],semantic.verify]:
                fake,call=client([value]);results.append(asyncio.run(verify(fake,'feedback',{'synthetic':'payload'})));requests.append(call.await_args_list)
            self.assertEqual(results[0],results[1])
            from feedback_faithful_test_support import without_field_role_policy
            old_request=dict(requests[0][0].kwargs);new_request=without_field_role_policy(requests[1][0].kwargs)
            self.assertEqual(old_request.pop('response_format'),{'type':'json_object'})
            self.assertEqual(new_request.pop('response_format'),semantic.feedback_response_format())
            self.assertEqual(request_before_native(old_request),request_before_native(new_request))  # Only the exact field-role policy suffix is authorized.
    def test_only_two_production_files_changed_and_strict_json_unchanged(self):
        root=Path(__file__).resolve().parents[2]
        allowed={'backend/app/services/speaking_semantics.py','backend/app/core/generation_diagnostics.py'}
        paths=subprocess.check_output(['git','ls-tree','-r','--name-only','6d26ec7','--','backend/app','frontend/src','supabase'],cwd=root,text=True).splitlines()
        for name in paths:
            if name in allowed:continue
            old=subprocess.check_output(['git','show','6d26ec7:'+name],cwd=root)
            current=(root/name).read_bytes()
            from speaking_transcription_test_support import before_media
            current=before_media(name,current)
            if old.startswith(b'version https://git-lfs.github.com/spec/v1'):
                import hashlib
                self.assertIn(hashlib.sha256(current).hexdigest().encode(),old)
            else:self.assertEqual(old.replace(b'\r\n',b'\n'),current.replace(b'\r\n',b'\n'),name)
        old=subprocess.check_output(['git','show','6d26ec7:backend/app/services/speaking_semantics.py'],cwd=root)
        def function(raw):return next(ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef) and n.name=='strict_json')
        self.assertEqual(function(old),function((root/'backend/app/services/speaking_semantics.py').read_bytes()))


if __name__=='__main__':unittest.main()
