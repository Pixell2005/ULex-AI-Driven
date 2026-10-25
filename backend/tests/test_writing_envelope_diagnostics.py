"""Current production + installed SDK, synthetic transport and exact rejection controls."""
import asyncio
import ast
from collections import Counter
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from openai import AsyncOpenAI
from app.core import generation_diagnostics as diag
from app.core.writing_generation_diagnostics import EnvelopeObservation, CHECKPOINTS
from app.services import writing_task as task, openai_service as provider
import test_writing_generation_transport as harness
from test_phase16_security import USER, MATERIAL, SESSION
from writing_source_id_test_support import OFFERED_ID, offered_candidate, create_fixture
from app.services.writing_source import build_catalog
from writing_grounding_test_support import is_verifier, verifier_wire

IDENTITY = dict(owner_id=USER, material_id=MATERIAL, action_id=SESSION)
MARKER = harness.MARKER
SOURCES = {
    'garden': harness.SOURCE,
    'workplace': 'A small repair shop schedules equipment inspections every Friday. Staff record faults in a shared notebook and discuss safety measures before starting work.',
    'narrative': 'A group of travelers visited a coastal village last spring. They spoke with local guides, explored the harbor and wrote about the journey after returning home.',
}


def candidate():
    return dict(objective='Describe a relevant activity and explain your choice.',
                requirements=['Give a relevant detail using your own information.'], source_id=OFFERED_ID)


def response(content):
    return httpx.Response(200, json={'id': 'synthetic', 'object': 'chat.completion', 'created': 1,
        'model': 'synthetic', 'choices': [{'index': 0, 'finish_reason': 'stop',
        'message': {'role': 'assistant', 'content': content}}]})


class EnvelopeTests(unittest.TestCase):
    def route(self, outputs, *, source=harness.SOURCE, mutation=None, level="B1"):
        original = httpx.MockTransport
        sent = []
        def factory(handler):
            def transport(request):
                packet = json.loads(request.content)
                sent.append(packet)
                if is_verifier(packet):
                    self.assertEqual(packet['max_completion_tokens'],3000)
                    self.assertEqual(packet['reasoning_effort'],'low');self.assertNotIn('temperature',packet)
                    return response(json.dumps(verifier_wire(packet)))
                self.assertEqual(packet['response_format'], {'type': 'json_object'})
                self.assertEqual(packet['max_completion_tokens'], 6000)
                self.assertEqual(packet['reasoning_effort'],'low');self.assertNotIn('temperature',packet)
                self.assertIn('JSON', packet['messages'][0]['content'])
                value = outputs[min(len(sent)-1, len(outputs)-1)]
                if callable(value):value=value(packet)
                if mutation == 'missing_choices':return httpx.Response(200, json={'choices': []})
                return response(value if isinstance(value, str) else json.dumps(offered_candidate(packet,value)))
            return original(transport)
        with patch.object(httpx, 'MockTransport', side_effect=factory), patch.object(harness, 'SOURCE', source):
            result = harness.TransportTests().route('success',profile_level=level)
        return (*result, sent)

    def reject(self, output, reason, *, source=harness.SOURCE, mutation=None):
        result, trace, _, saved, sent = self.route([output], source=source, mutation=mutation)
        self.assertEqual(result.status_code, 422)
        self.assertEqual(saved, [])
        self.assertEqual(len(sent), 2)
        self.assertEqual(trace['provider_call_count'], 2)
        rows = trace['writing_envelope_attempts']
        self.assertEqual([r['attempt'] for r in rows], [1, 2])
        self.assertTrue(all(r['reason_code'] == reason for r in rows))
        self.assertTrue(all(r['persistence_reached'] is False for r in rows))
        self.assertFalse(trace.get('persistence_reached'))
        self.assertNotIn(MARKER, json.dumps(rows))
        # Repeated same rejection retains the same fixed, allowlisted retry hint.
        from app.core.writing_generation_diagnostics import retry_instruction
        self.assertEqual(retry_instruction(reason), sent[1]['messages'][-1]['content'])
        return rows

    def test_malformed_json_is_distinct_from_schema(self):
        rows = self.reject('{'+MARKER, 'JSON_DECODE_FAILED')
        self.assertTrue(all(r['json_decoded'] is False and r['schema_validated'] is None for r in rows))

    def test_missing_sdk_envelope_is_distinct_from_json(self):
        rows = self.reject(candidate(), 'PROVIDER_ENVELOPE_INVALID', mutation='missing_choices')
        self.assertTrue(all(r['json_decoded'] is None for r in rows))

    def test_json_null_decodes_but_is_not_candidate_object(self):
        # JSON null is decoded successfully, then rejected by the candidate schema.
        rows = self.reject('null', 'CANDIDATE_FIELDS_INVALID')
        self.assertTrue(all(r['json_decoded'] is True and r['schema_validated'] is False for r in rows))

    def test_metadata_evidence_rejected_without_weakening_source_gate(self):
        source='Title: Synthetic worksheet\n'+harness.SOURCE
        value=candidate();value['source_id']='w_'+'0'*32
        token=object();catalog=build_catalog(source,'B1',IDENTITY,invocation=token)
        self.assertTrue(all('Title:' not in row.quote for row in catalog.excerpts))
        rows=self.reject(value, 'SOURCE_ID_UNKNOWN', source=source)
        self.assertTrue(all(r['schema_validated'] is True and r['envelope_validated'] is None for r in rows))

    def test_unknown_source_evidence_is_distinct_from_metadata(self):
        value=candidate();value['source_id']='w_'+'0'*32
        self.reject(value, 'SOURCE_ID_UNKNOWN')

    def test_word_policy_conflict_remains_rejected(self):
        value=candidate();value['objective']='Write 90 words about a garden.'
        self.reject(value, 'WORD_POLICY_CONFLICT')

    def test_envelope_validation_failure_is_not_json_failure(self):
        with patch.object(task, 'validate', side_effect=ValueError(MARKER)):
            rows=self.reject(candidate(), 'ENVELOPE_VALIDATION_FAILED')
        self.assertTrue(all(r['json_decoded'] and r['schema_validated'] and r['envelope_validated'] is False for r in rows))

    def test_unexpected_local_failure_is_not_candidate_schema_failure(self):
        with patch('app.services.exercise_design.ExerciseData', side_effect=TypeError(MARKER)):
            result,trace,_,saved,sent=self.route([candidate()])
        self.assertEqual(result.status_code,422);self.assertEqual(len(sent),2);self.assertEqual(saved,[])
        self.assertEqual(trace['writing_grounding']['reason_code'],'GROUNDING_SUPPORTED')

    def test_unexpected_runtime_failure_is_observed_without_new_retry(self):
        with patch('app.services.exercise_design.ExerciseData', side_effect=RuntimeError(MARKER)):
            result, trace, _, saved, sent=self.route([candidate()])
        self.assertEqual(result.status_code,502);self.assertEqual(len(sent),2);self.assertEqual(saved,[])
        self.assertEqual(trace['writing_envelope_attempts'][0]['reason_code'],'ACCEPTED')

    def test_first_invalid_second_valid_and_verifier_use_three_calls(self):
        result, trace, _, saved, sent=self.route(['{', candidate()])
        self.assertEqual(result.status_code, 200);self.assertEqual(len(sent), 3);self.assertEqual(len(saved), 1)
        self.assertEqual([r['reason_code'] for r in trace['writing_envelope_attempts']], ['JSON_DECODE_FAILED','ACCEPTED'])
        self.assertTrue(trace['persistence_reached']);self.assertTrue(trace['persistence_succeeded'])
        self.assertEqual(result.json()['writing_task']['version'], 1)

    def test_third_candidate_cannot_use_reserved_verifier_call(self):
        result, trace, _, saved, sent=self.route(['{', [], candidate()])
        self.assertEqual(result.status_code, 422);self.assertEqual(len(sent), 2);self.assertEqual(len(saved), 0)
        self.assertEqual(trace['provider_call_count'], 2)

    def test_schema_validity_does_not_claim_semantic_grounding(self):
        value=candidate();value['objective']='Describe a lunar expedition and its scientific instruments.'
        result, trace, _, _, _=self.route([value])
        # This transport explicitly supplies a positive semantic fixture; it
        # proves schema and verifier dispatch, not correctness of a model verdict.
        self.assertEqual(result.status_code, 200)
        self.assertEqual(trace['writing_envelope_attempts'][0]['reason_code'], 'ACCEPTED')
        self.assertEqual(trace['writing_grounding']['reason_code'],'GROUNDING_SUPPORTED')

    def test_invalid_server_configuration_has_no_provider_authority(self):
        for identity, level in [(IDENTITY, 'B9'), ({**IDENTITY, 'owner_id': 'invalid'}, 'B1')]:
            trace=diag.Trace();trace.data['skill']='writing';token=diag._current.set(trace)
            try:
                diag.begin_attempt(1);obs=EnvelopeObservation();obs.mark('CANDIDATE_FIELDS_INVALID',json_ok=True)
                with self.assertRaises((ValueError, KeyError)):
                    token_id=object();catalog=build_catalog(harness.SOURCE,'B1',IDENTITY,invocation=token_id)
                    value=candidate();value['source_id']=catalog.excerpts[0].source_id
                    task.create(value,harness.SOURCE,level,identity,catalog=catalog,invocation=token_id,observation=obs)
                obs.record();self.assertEqual(trace.data['writing_envelope_attempts'][0]['category'], 'SERVER')
            finally:diag._current.reset(token)

    def test_diagnostic_values_are_allowlisted_bounded_and_fail_open(self):
        trace=diag.Trace();trace.data['skill']='writing';token=diag._current.set(trace)
        try:
            diag.begin_attempt(1);obs=EnvelopeObservation()
            for _ in range(8):obs.mark(MARKER, json_ok=MARKER, schema_ok=MARKER);obs.record()
            self.assertEqual(len(trace.data['writing_envelope_attempts']), 3)
            self.assertNotIn(MARKER, json.dumps(trace.data))
            self.assertTrue(all(r['reason_code']=='UNEXPECTED_LOCAL' for r in trace.data['writing_envelope_attempts']))
            class Broken:
                def mark(self,*args,**kwargs):raise RuntimeError(MARKER)
            self.assertEqual(create_fixture(candidate(),harness.SOURCE,'B1',IDENTITY,observation=Broken())['version'],1)
        finally:diag._current.reset(token)

    def test_observation_never_emits_without_writing_trace(self):
        for skill in ['reading', 'listening', 'speaking']:
            trace=diag.Trace();trace.data['skill']=skill;token=diag._current.set(trace)
            try:
                diag.begin_attempt(1);EnvelopeObservation().record()
                self.assertNotIn('writing_envelope_attempts', trace.data)
            finally:diag._current.reset(token)
        EnvelopeObservation().record()

    def test_historical_reasons_are_not_backfilled(self):
        # Observation does not read, enrich or rewrite historical evidence.
        source=Path(__file__).resolve().parents[1]/'app/core/writing_generation_diagnostics.py'
        text=source.read_text()
        self.assertNotIn('read_text(',text);self.assertNotIn('write_text(',text)
        self.assertNotIn('str(error)',text);self.assertNotIn('repr(error)',text)

    def test_prompt_budget_non_generation_contract_and_old_diagnostics_unchanged(self):
        from writing_v3_test_support import before_envelope, before_source_ids, ROOT
        for name, changed in [('backend/app/services/writing_task.py',{'create','generate'}),
                              ('backend/app/core/writing_generation_diagnostics.py',{'EnvelopeObservation'})]:
            raw=before_source_ids(name,(ROOT/name).read_bytes());previous=before_envelope(name,raw)
            declarations=lambda data:{n.name:ast.dump(n) for n in ast.parse(data).body
                if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name not in changed}
            self.assertEqual(declarations(raw),declarations(previous))
        raw=before_source_ids('backend/app/services/writing_task.py',(ROOT/'backend/app/services/writing_task.py').read_bytes())
        previous=before_envelope('backend/app/services/writing_task.py',raw)
        def settings(data):
            fn=next(n for n in ast.parse(data).body if isinstance(n,ast.AsyncFunctionDef) and n.name=='generate')
            return ([ast.dump(n) for n in ast.walk(fn) if isinstance(n,ast.Assign) and
                     any(isinstance(t,ast.Name) and t.id in ('system','messages') for t in n.targets)],
                    [n.value for n in ast.walk(fn) if isinstance(n,ast.Constant) and isinstance(n.value,str)],
                    [ast.dump(n) for n in ast.walk(fn) if isinstance(n,ast.Call) and
                     ((isinstance(n.func,ast.Attribute) and n.func.attr in ('_get_client','create') and
                       not (isinstance(n.func.value,ast.Name) and n.func.value.id=='observation')) or
                      isinstance(n.func,ast.Name) and n.func.id=='range')])
        # The unchanged prompt/message assignments above retain exact AST order.
        # Splitting JSON decode into a checkpointed statement changes AST depth,
        # so compare other literal multiplicities, excluding checkpoint enums.
        old_assign,old_literals,old_calls=settings(previous)
        new_assign,new_literals,new_calls=settings(raw)
        self.assertEqual(old_assign,new_assign)
        self.assertEqual(Counter(old_literals),Counter(x for x in new_literals if x not in CHECKPOINTS))
        self.assertEqual(old_calls,new_calls)


def negative_test(value, reason):
    def test(self):self.reject(value, reason)
    return test


cases = {'candidate_list':([], 'CANDIDATE_FIELDS_INVALID'),
         'missing_objective':({k:v for k,v in candidate().items() if k!='objective'}, 'CANDIDATE_FIELDS_INVALID'),
         'missing_requirements':({k:v for k,v in candidate().items() if k!='requirements'}, 'CANDIDATE_FIELDS_INVALID'),
         'missing_source':({k:v for k,v in candidate().items() if k!='source_id'}, 'SOURCE_ID_MISSING')}
for name, field, value, reason in [
    ('objective_type','objective',False,'OBJECTIVE_TYPE_INVALID'),
    ('objective_empty','objective',' ','OBJECTIVE_INVALID'),
    ('objective_long','objective','x'*401,'OBJECTIVE_INVALID'),
    ('requirements_type','requirements','Describe a plan.','REQUIREMENTS_TYPE_INVALID'),
    ('requirements_empty','requirements',[],'REQUIREMENT_COUNT_INVALID'),
    ('requirements_five','requirements',['A','B','C','D','E'],'REQUIREMENT_COUNT_INVALID'),
    ('requirement_type','requirements',[{'text':'A'}],'REQUIREMENT_TYPE_INVALID'),
    ('requirement_empty','requirements',[' '],'REQUIREMENT_INVALID'),
    ('requirement_long','requirements',['x'*201],'REQUIREMENT_INVALID'),
    ('requirement_duplicate','requirements',['Describe a plan.','DESCRIBE A PLAN.'],'REQUIREMENTS_DUPLICATE'),
    ('source_type','source_id',None,'SOURCE_ID_INVALID'),
    ('source_empty','source_id','','SOURCE_ID_INVALID'),
    ('source_long','source_id','x'*1501,'SOURCE_ID_INVALID')]:
    value_packet=candidate();value_packet[field]=value;cases[name]=(value_packet,reason)
for field in ['level','owner_id','material_id','word_policy','task_type']:
    cases['provider_authority_'+field]=({**candidate(),field:MARKER},'CANDIDATE_FIELDS_INVALID')
for name, (value, reason) in cases.items():setattr(EnvelopeTests,'test_reject_'+name,negative_test(value,reason))


def level_test(level, topic):
    def test(self):
        calls=[];clients=[];source=SOURCES[topic];trace=diag.Trace();trace.data['skill']='writing'
        def transport(request):
            packet=json.loads(request.content);calls.append(packet)
            if is_verifier(packet):return response(json.dumps(verifier_wire(packet)))
            return response(json.dumps(offered_candidate(packet,candidate())))
        def construct(**kwargs):
            client=AsyncOpenAI(**kwargs,base_url='https://synthetic.invalid/v1',
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(transport)))
            clients.append(client);return client
        async def run():
            with patch.object(provider,'AsyncOpenAI',side_effect=construct):
                result=await provider.generate_exercise(source,level,'writing',[],[],writing_identity=IDENTITY)
            for client in clients:
                self.assertEqual(client.max_retries,0);self.assertEqual(client.timeout,45.0);await client.close()
            return result
        token=diag._current.set(trace)
        try:result=asyncio.run(run())
        finally:diag._current.reset(token)
        self.assertEqual(len(calls),2);self.assertIn('JSON',calls[0]['messages'][0]['content'])
        self.assertEqual(result.writing_envelope['level'],level)
        self.assertEqual(result.writing_envelope['owner_id'],USER)
        self.assertEqual(result.writing_envelope['source']['quote'],source)
        self.assertEqual(result.writing_envelope['material_id'],MATERIAL)
        row=trace.data['writing_envelope_attempts'][0]
        self.assertEqual(row['reason_code'],'ACCEPTED')
        self.assertTrue(row['json_decoded'] and row['schema_validated'] and row['envelope_validated'])
    return test


for level in ['A1','A2','B1','B2','C1','C2']:
    for topic in SOURCES:setattr(EnvelopeTests,'test_valid_'+level+'_'+topic,level_test(level,topic))


if __name__=='__main__':unittest.main()
