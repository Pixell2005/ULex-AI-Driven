"""Observability only: invented offline failure matrix and behavior parity."""
import asyncio
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch
import httpx
from openai import APITimeoutError,APIConnectionError,BadRequestError
from app.core import generation_diagnostics as diag,deep_generation_diagnostics as deep,verifier_diagnostics as observe
from app.core.config import settings
from app.services import reading_semantics as semantic
from test_reading_semantic_verifier import pending,verdict
from test_phase16f1_generation import SOURCE,QUESTIONS,completion
from test_reading_server_passage import local_output
from test_generation_diagnostics import DiagnosticTests

CANARY='PRIVATE_PROVIDER_BODY_CANARY'


def response(data=None,*,raw=None,refusal=None,finish='stop',usage=None):
    return NS(choices=[NS(message=NS(content=json.dumps(data) if raw is None else raw,refusal=refusal),finish_reason=finish)],usage=usage)


def result_rows(pool):return [verdict(i,p.question.question_type) for i,p in enumerate(pool)]


def failure_cases(pool):
    rows=result_rows(pool)
    request=httpx.Request('POST','https://fixture.invalid')
    yield 'timeout',APITimeoutError(request=request),'VERIFIER_TIMEOUT','VERIFIER_REQUEST_START',False
    yield 'connection',APIConnectionError(message=CANARY,request=request),'VERIFIER_CONNECTION_ERROR','VERIFIER_REQUEST_START',False
    yield 'http',BadRequestError(CANARY,response=httpx.Response(400,request=request),body={'secret':CANARY}),'VERIFIER_HTTP_ERROR','VERIFIER_REQUEST_START',False
    yield 'refusal',response({'results':rows},refusal=CANARY),'VERIFIER_REFUSAL','VERIFIER_ENVELOPE',True
    yield 'length',response({'results':rows},finish='length'),'VERIFIER_INCOMPLETE','VERIFIER_FINISH_REASON',True
    yield 'filtered',response({'results':rows},finish='content_filter'),'VERIFIER_CONTENT_FILTERED','VERIFIER_FINISH_REASON',True
    yield 'empty',response(raw=''),'VERIFIER_EMPTY_CONTENT','VERIFIER_FINISH_REASON',True
    yield 'invalid_json',response(raw=CANARY),'VERIFIER_INVALID_JSON','VERIFIER_JSON_PARSE',True
    yield 'duplicate_json',response(raw='{"results":[],"results":[]}'),'VERIFIER_DUPLICATE_JSON_FIELD','VERIFIER_JSON_PARSE',True
    yield 'invalid_json_constant',response(raw='{"results":NaN}'),'VERIFIER_INVALID_JSON','VERIFIER_JSON_PARSE',True
    yield 'missing_results',response({CANARY:CANARY}),'VERIFIER_SCHEMA_INVALID','VERIFIER_SCHEMA_PARSE',True
    yield 'extra_root',response({'results':rows,CANARY:CANARY}),'VERIFIER_SCHEMA_INVALID','VERIFIER_SCHEMA_PARSE',True
    yield 'count',response({'results':rows[:-1]}),'VERIFIER_RESULT_COUNT_MISMATCH','VERIFIER_RESULT_COUNT',True
    mutations=[
        ('missing_index',lambda r:r[0].pop('candidate_index'),'VERIFIER_MISSING_INDEX','VERIFIER_RESULT_FIELDS'),
        ('duplicate_index',lambda r:r[1].update(candidate_index=0),'VERIFIER_DUPLICATE_INDEX','VERIFIER_RESULT_INDEX'),
        ('unknown_index',lambda r:r[0].update(candidate_index=20),'VERIFIER_UNKNOWN_INDEX','VERIFIER_RESULT_INDEX'),
        ('invalid_verdict',lambda r:r[0].update(semantic_verdict=CANARY),'VERIFIER_INVALID_VERDICT','VERIFIER_RESULT_FIELDS'),
        ('invalid_boolean',lambda r:r[0].update(unique_answer=CANARY),'VERIFIER_INVALID_UNIQUE_ANSWER','VERIFIER_RESULT_FIELDS'),
        ('invalid_option',lambda r:r[0].update(supported_option_index=4),'VERIFIER_INVALID_SUPPORTED_OPTION','VERIFIER_RESULT_FIELDS'),
        ('invalid_reason',lambda r:r[0].update(reason_code=CANARY),'VERIFIER_INVALID_REASON_CODE','VERIFIER_RESULT_FIELDS')]
    for name,mutate,reason,stage in mutations:
        modified=copy.deepcopy(rows);mutate(modified)
        yield name,response({'results':modified}),reason,stage,True
    yield 'oversized',response(raw=CANARY*3000),'VERIFIER_RESPONSE_TOO_LARGE','VERIFIER_FINISH_REASON',True
    yield 'missing_envelope',NS(choices=[]),'VERIFIER_LOCAL_PARSER_ERROR','VERIFIER_ENVELOPE',True
    yield 'unknown_internal',RuntimeError(CANARY),'VERIFIER_UNKNOWN_INTERNAL_ERROR','VERIFIER_REQUEST_START',False


class VerifierObservabilityTests(unittest.TestCase):
    def pool(self):return [pending('detail','Who started early?','The student','The student began early.'),pending('vocabulary',"What does 'quiet' mean?",'Making very little sound','It was quiet.')]

    def run_verify(self,value,pool=None):
        pool=pool or self.pool();trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(2)
        diag.provider(started=True,returned=True,status='success')
        before=copy.deepcopy(trace.attempt)
        create=AsyncMock(side_effect=value) if isinstance(value,Exception) else AsyncMock(return_value=value)
        try:
            try:result=asyncio.run(semantic.verify(NS(chat=NS(completions=NS(create=create))),'fixture-model',pool));error=None
            except ValueError as exc:result=None;error=exc
        finally:diag._current.reset(token)
        return result,error,trace.data,create,before

    def test_exact_offline_failure_matrix_and_independent_transport(self):
        total=0
        for name,value,reason,stage,returned in failure_cases(self.pool()):
            total+=1
            with self.subTest(case=name):
                result,error,trace,create,before=self.run_verify(value)
                self.assertIsNone(result);self.assertIsInstance(error,ValueError)
                record=trace['semantic_verifier']
                self.assertEqual(record['verifier_failure_reason'],reason)
                self.assertEqual(record['verifier_substage'],stage)
                self.assertTrue(record['verifier_request_started'])
                self.assertEqual(record['verifier_transport_returned'],returned)
                self.assertEqual(create.await_count,1)
                self.assertEqual(trace['provider_call_count'],2)
                self.assertEqual(trace['attempts'][0]['provider_status_class'],before['provider_status_class'])
                self.assertNotIn(CANARY,json.dumps(trace));self.assertNotIn(CANARY,str(error))
                self.assertGreaterEqual(record['verifier_elapsed_ms'],0)
                self.assertLessEqual(record['verifier_elapsed_ms'],180000)
                if name=='http':self.assertEqual(record['verifier_http_status_class'],'4xx')
        self.assertEqual(total,23)

    def test_all_contract_failures_safe_route_no_persistence_or_fourth_call(self):
        route_pool=[pending(r['question_type'],'Invented',r['options'][0],'Invented context') for r in local_output()['questions']]
        original=semantic.verify
        for name,value,reason,stage,returned in failure_cases(route_pool):
            with self.subTest(case=name):
                create=AsyncMock(side_effect=value) if isinstance(value,Exception) else AsyncMock(return_value=value)
                async def boundary(client,model,pool):
                    return await original(NS(chat=NS(completions=NS(create=create))),model,pool)
                with patch('app.services.reading_semantics.verify',side_effect=boundary):
                    result,traces,generation,rpc=DiagnosticTests().route(recent=QUESTIONS)
                self.assertEqual(result.status_code,422)
                self.assertEqual(traces[0]['semantic_verifier']['verifier_failure_reason'],reason)
                self.assertEqual(traces[0]['provider_call_count'],3)
                self.assertEqual(generation.await_count+create.await_count,3)
                self.assertFalse(traces[0]['persistence_reached'])
                self.assertEqual([call.args[0] for call in rpc.call_args_list],['recover_generated_practice'])
                self.assertNotIn(CANARY,result.text);self.assertNotIn(CANARY,json.dumps(traces))

    def test_valid_rejection_key_and_uniqueness_are_not_contract_failures(self):
        pool=self.pool()
        cases=[]
        for v in ('CONTRADICTED','UNCERTAIN'):
            row=verdict(0,'detail',False);row['semantic_verdict']=v;cases.append(row)
        row=verdict(0,'detail');row['supported_option_index']=1;cases.append(row)
        row=verdict(0,'detail');row['unique_answer']=False;cases.append(row)
        row=verdict(0,'detail',False,'MULTIPLE_DEFENSIBLE_OPTIONS');row['semantic_verdict']='UNCERTAIN';cases.append(row)
        for row in cases:
            result,error,trace,create,_=self.run_verify(response({'results':[row,result_rows(pool)[1]]}))
            self.assertIsNone(error);self.assertEqual(len(result),1)
            record=trace['semantic_verifier']
            self.assertNotIn('verifier_failure_reason',record)
            self.assertEqual(record['verifier_substage'],'VERIFIER_COMPLETE')
            self.assertEqual(record['candidate_count_verified'],2)
            self.assertTrue(record['candidate_rejection_counts'])

    def test_transport_usage_and_allowlists(self):
        result,error,trace,_,_=self.run_verify(response({'results':result_rows(self.pool())},usage=NS(prompt_tokens=400,completion_tokens=300,total_tokens=700)))
        self.assertIsNone(error);self.assertEqual(len(result),2)
        record=trace['semantic_verifier']
        self.assertEqual(record['verifier_finish_reason'],'stop')
        self.assertEqual(record['verifier_prompt_tokens'],400)
        self.assertEqual(record['verifier_completion_tokens'],300)
        self.assertEqual(record['verifier_total_tokens'],700)
        token=diag._current.set(diag.Trace())
        try:
            observe.note(verifier_sdk_exception_class=CANARY,verifier_finish_reason=CANARY,verifier_prompt_tokens=CANARY,headers=CANARY,provider_id=CANARY,content=CANARY)
            self.assertNotIn(CANARY,json.dumps(diag._current.get().data))
        finally:diag._current.reset(token)

    def test_private_invalid_structure_capture_has_no_raw_body_or_unknown_strings(self):
        pool=self.pool();bad=result_rows(pool);bad[0]['reason_code']=CANARY;bad[0][CANARY]=CANARY
        with tempfile.TemporaryDirectory() as folder,patch.object(deep,'OUTPUT',Path(folder)),patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True):
            token=deep.start('00000000-0000-4000-8000-000000000456')
            try:self.run_verify(response({'results':bad,CANARY:CANARY}))
            finally:deep.finish(token)
            file=next(Path(folder).glob('*.json'));data=json.loads(file.read_text())
            structure=data['semantic_verifier_output']
            self.assertEqual(structure['result_count'],2)
            self.assertEqual(structure['extra_root_field_count'],1)
            self.assertIsNone(structure['results'][0]['reason_code'])
            self.assertNotIn(CANARY,json.dumps(structure))
            self.assertLessEqual(file.stat().st_size,262144)
        with patch.object(settings,'APP_ENV','production'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True):
            self.assertIsNone(deep.start('00000000-0000-4000-8000-000000000456'))

    def test_history_measurement_does_not_change_call_schedule(self):
        for recent,expected_calls,triggered in [([],2,False),(QUESTIONS,3,True)]:
            result,traces,create,rpc=DiagnosticTests().route(recent=recent)
            self.assertEqual(result.status_code,200);self.assertEqual(create.await_count,expected_calls)
            first=traces[0]['attempts'][0]
            self.assertTrue(first['history_variety_checked']);self.assertEqual(first['history_variety_triggered'],triggered)
            self.assertEqual(first['pending_candidate_count_before_history_check'],5)
            self.assertTrue(first['complete_blueprint_before_history_check'])
            self.assertEqual(first['history_comparison_count'],1 if triggered else 0)
        _,traces,_,_=DiagnosticTests().route(response=NS(choices=[]))
        first=traces[0]['attempts'][0]
        self.assertFalse(first['history_variety_checked']);self.assertIsNone(first['history_variety_triggered'])
        self.assertIsNone(first['complete_blueprint_before_history_check'])

    def test_diagnostics_on_off_io_failure_parity(self):
        for recent in ([],QUESTIONS):
            on=DiagnosticTests().route(recent=recent)
            off=DiagnosticTests().route(recent=recent,enabled=False)
            failed=DiagnosticTests().route(recent=recent,emit_failure=True)
            for other in (off,failed):
                self.assertEqual(on[0].status_code,other[0].status_code)
                self.assertEqual(on[0].json(),other[0].json())
                self.assertEqual(on[2].call_args_list,other[2].call_args_list)
                self.assertEqual(on[3].call_args_list,other[3].call_args_list)
        on=self.run_verify(response({'results':result_rows(self.pool())}))
        with patch.object(observe,'_record',side_effect=OSError(CANARY)):
            failed=self.run_verify(response({'results':result_rows(self.pool())}))
        self.assertEqual(on[:2],failed[:2]);self.assertEqual(on[3].call_args_list,failed[3].call_args_list)
        with tempfile.TemporaryDirectory() as folder,patch.object(deep,'OUTPUT',Path(folder)),patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True):
            token=deep.start('00000000-0000-4000-8000-000000000789')
            try:private=self.run_verify(response({'results':result_rows(self.pool())}))
            finally:
                with patch.object(Path,'open',side_effect=OSError(CANARY)):deep.finish(token)
            self.assertEqual(on[:2],private[:2])
            self.assertFalse(list(Path(folder).glob('*.json')))

    def test_parser_semantic_decision_parity_with_frozen_previous_contract(self):
        # Frozen pre-observability logic: compare accepted candidates/failure,
        # without pretending these invented responses measure model accuracy.
        def previous(data,pool):
            def invalid():raise ValueError('contract')
            if not isinstance(data,dict) or set(data)!={'results'} or not isinstance(data['results'],list) or len(data['results'])!=len(pool):invalid()
            seen=set();approved=[]
            required={'candidate_index','semantic_verdict','unique_answer','type_compatible','supported_option_index','reason_code','correct_answer_explanation','option_assessments'}
            for row in data['results']:
                if not isinstance(row,dict) or set(row)!=required:invalid()
                index=row['candidate_index'];option=row['supported_option_index'];v=row['semantic_verdict'];reason=row['reason_code']
                if type(index) is not int or not 0<=index<len(pool) or index in seen:invalid()
                if type(v) is not str or v not in semantic.VERDICTS or type(reason) is not str or reason not in semantic.REASONS or type(row['unique_answer']) is not bool:invalid()
                if type(row['type_compatible']) is not bool:invalid()
                if option is not None and (type(option) is not int or not 0<=option<4):invalid()
                seen.add(index)
                if v=='SUPPORTED':
                    kind=pool[index].question.question_type
                    expected={'vocabulary':'SUPPORTED_CONTEXTUAL_DEFINITION','main_idea':'SUPPORTED_MAIN_IDEA','cause_effect':'SUPPORTED_CAUSAL_RELATION','inference':'SUPPORTED_CONSERVATIVE_INFERENCE','implication':'SUPPORTED_CONSERVATIVE_INFERENCE'}.get(kind,'SUPPORTED_PARAPHRASE')
                    if reason!=expected:continue # Authorized candidate relationship isolation.
                    if not row['type_compatible']:continue
                    if not row['unique_answer'] or option!=pool[index].question.correct_index:continue
                    q=pool[index].question
                    if kind!='vocabulary' and semantic.factual_veto(q.options[option],q.evidence['source_quote']):continue
                    semantic.review_contract.validate(kind,option,row['correct_answer_explanation'],row['option_assessments'])
                    approved.append(q)
                elif reason not in semantic.NEGATIVE or option is not None or row['unique_answer'] or row['correct_answer_explanation'] is not None or row['option_assessments'] != []:continue
            return approved
        pool=self.pool();good={'results':result_rows(pool)}
        cases=[good,{'results':list(reversed(good['results']))},None,[],{'other':[]}]
        for field,values in {
            'candidate_index':[None,True,-1,0,1,2,'0'],
            'semantic_verdict':['SUPPORTED','CONTRADICTED','UNCERTAIN',None,False,[],CANARY],
            'unique_answer':[True,False,None,0,1,CANARY],
            'supported_option_index':[None,True,-1,0,1,3,4,'0'],
            'reason_code':list(semantic.REASONS)+[None,[],CANARY]}.items():
            for value in values:
                data=copy.deepcopy(good);data['results'][0][field]=value;cases.append(data)
        for data in cases:
            outcomes=[]
            for fn in (previous,semantic.parse_results):
                try:outcomes.append(('accepted',[id(q) for q in fn(data,pool)]))
                except ValueError:outcomes.append(('contract_failed',[]))
            self.assertEqual(outcomes[0],outcomes[1])

    def test_policy_schema_payload_and_generation_source_preserved(self):
        import ast
        root=Path(__file__).resolve().parents[2]
        before=json.loads((root/'docs/reading-semantic-verifier-observability-baseline.json').read_text())
        s=(root/'backend/app/services/reading_semantics.py').read_text(encoding='utf-8');tree=ast.parse(s)
        for node in tree.body:
            # Reason-contract remediation intentionally replaces the schema;
            # retain every other policy/payload and base-instruction hash.
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in before['policy_function_hashes'] and node.name not in ('response_format','parse_results','verify','finalize'):
                self.assertEqual(hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest(),before['policy_function_hashes'][node.name])
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='INSTRUCTIONS' for t in node.targets):
                # Align multiple-options wording with the two existing negative
                # verdicts; preserve every other base policy instruction.
                base = ast.literal_eval(node.value).replace(' with concise public justifications, no chain-of-thought', ', no explanations or chain-of-thought').replace(
                    'If another option is defensible, unique_answer=false and supported_option_index=null. Use MULTIPLE_DEFENSIBLE_OPTIONS with UNCERTAIN for ambiguity, or CONTRADICTED if the proposed answer is also contradicted.',
                    'If another option is defensible, unique_answer=false, reason_code=MULTIPLE_DEFENSIBLE_OPTIONS, semantic_verdict=UNCERTAIN, supported_option_index=null.')
                self.assertEqual(hashlib.sha256(base.encode()).hexdigest(),before['policy_function_hashes']['INSTRUCTIONS'])
        for name in ['backend/app/services/exercise_design.py']:
            from generation_test_support import assert_review_function_preservation
            assert_review_function_preservation(self,root,name)
        # Cardinality remediation changes only the generation message builder
        # and resolver's canonical lookup; all other functions stay byte-for-AST.
        cardinality=json.loads((root/'docs/reading-reference-cardinality-baseline.json').read_text())
        for name, excluded in [('backend/app/services/openai_service.py', 'reading_generation_messages'),
                               ('backend/app/services/reading_passage.py', 'resolve_reading_row')]:
            for node in ast.parse((root/name).read_text(encoding='utf-8')).body:
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name != excluded and not (name.endswith('openai_service.py') and node.name=='generate_exercise') and not (name.endswith('reading_passage.py') and node.name=='select_reading_passage'):
                    from generation_test_support import without_listening_dispatch
                    node = without_listening_dispatch(node)
                    self.assertEqual(hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest(),cardinality['function_hashes'][name][node.name])


if __name__=='__main__':unittest.main()
