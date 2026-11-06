"""Focused recovery tests: real evaluator and SDK, synthetic MockTransport only."""
import asyncio
import copy
import json
import unittest
from contextvars import ContextVar
from unittest.mock import patch
import httpx
import openai
from app.core import evaluation_diagnostics as diagnostics
from app.services import writing_ai_first as ai, writing_coverage_evidence as evidence
from app.services import openai_service as provider
from test_writing_ai_first import candidate, GOOD, COMPLEX, fixture

CURRENT = ContextVar('writing_recovery_test')
BUILD = ai.catalog_builder.build


def client_factory(**kwargs):
    state = CURRENT.get();state['options'].append(kwargs)
    return state['client']


def catalog_fixture(answer):
    c = BUILD(answer);fault = CURRENT.get()['fault']
    if fault == 'binding':return evidence.Catalog('different synthetic answer', c.spans)
    if fault == 'duplicate':return evidence.Catalog(answer, c.spans + (c.spans[0],))
    if fault == 'provenance':
        s = c.spans[0]
        return evidence.Catalog(answer, (evidence.Span(s.id,s.start,s.end,'fabricated span'), *c.spans[1:]))
    return c


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for item in (patch.object(provider, '_get_client', client_factory),
                     patch.object(provider.settings, 'OPENAI_MODEL', ai.MODEL),
                     patch.object(ai.catalog_builder, 'build', catalog_fixture)):
            item.start();self.addCleanup(item.stop)

    async def evaluate(self, plan, *, level='B1', answer=GOOD, fault=None, traced=True, envelope=None):
        env = envelope or candidate(answer=answer, level=level, catalog=BUILD(answer))[0]
        calls, options, trace = [], [], {}
        token = diagnostics._current.set(trace if traced else None)

        async def respond(request):
            sent = json.loads(request.content);calls.append(sent)
            context = json.loads(sent['messages'][1]['content'])
            self.assertEqual(sent['model'], 'gpt-5.5')
            from app.services.writing_structured_feedback import contract
            self.assertEqual(sent['messages'][0]['content'], contract(level))
            self.assertEqual(context['student_answer'], answer)
            self.assertEqual(context['task'], ai.legacy.task.public(env))
            self.assertEqual(context['source_evidence'], None)
            cat = evidence.Catalog(answer, tuple(evidence.Span(**s) for s in context['answer_evidence']))
            _, _, data = candidate(answer=answer, catalog=cat, envelope=env)
            from writing_structured_test_support import packet
            data=packet(data,cat)
            kind = plan[min(len(calls)-1, len(plan)-1)]
            content, finish, refusal = None, 'stop', None
            if kind == 'timeout':raise httpx.ReadTimeout('synthetic only', request=request)
            if kind == 'http400':return httpx.Response(400, json={'error': {'message': 'synthetic only'}})
            if kind == 'null':data['relevance']['evidence_id'] = None
            elif kind == 'unknown':data['criteria']['vocabulary']['evidence_id'] = 'we_' + 'f'*32
            elif kind == 'missing':data['criteria']['grammar'].pop('confidence')
            elif kind == 'uncertain':data['criteria']['grammar']['confidence'] = 'MATERIAL_UNCERTAINTY'
            elif kind == 'refusal':refusal = 'synthetic only'
            elif kind == 'length':finish = 'length'
            elif isinstance(kind, tuple) and kind[0] == 'score':data['criteria']['grammar']['score'] = kind[1]
            elif kind == 'malformed':content = '{not JSON'
            elif kind == 'truncated':content = '{"transport_version":'
            elif kind == 'duplicate':content = '{"transport_version":2,' + json.dumps(data)[1:]
            content = json.dumps(data) if content is None else content
            return httpx.Response(200, json=dict(id='synthetic', object='chat.completion', created=0,
                model='gpt-5.5', choices=[dict(index=0, finish_reason=finish,
                    message=dict(role='assistant', content=content, refusal=refusal))]))

        client = openai.AsyncOpenAI(api_key='offline-placeholder', max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
        context_token = CURRENT.set(dict(options=options, client=client, fault=fault))
        try:
            try:result = await ai.evaluate(env['question'], answer, level, env);status='ACCEPT'
            except ai.legacy.AssessmentUncertain:result=None;status='REJECT'
            except RuntimeError:result=None;status='SERVICE_ERROR'
        finally:
            CURRENT.reset(context_token)
            diagnostics._current.reset(token)
            await client.close()
        self.assertEqual(options, [dict(max_retries=0, timeout=60.0)])
        self.assertLessEqual(len(calls), 2)
        if len(calls) == 2:
            self.assertEqual(calls[0]['messages'][:2], calls[1]['messages'][:2])
            self.assertEqual(calls[0]['response_format'], calls[1]['response_format'])
        return status, result, calls, trace

    async def test_first_valid_is_one_call_at_all_cefr_levels(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            status,result,calls,_=await self.evaluate(['valid'],level=level)
            self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),1)
            self.assertEqual(result.score,85)

    async def test_invalid_score_keeps_typed_reason_without_changing_validation(self):
        for value in (-1,101,True,'85',None):
            with self.subTest(value=value):
                status,result,calls,trace=await self.evaluate([('score',value),'valid'])
                self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)
                row=trace['writing_ai_first_failures'][0]
                self.assertEqual((row['reason_code'],row['field'],row['validation_predicate']),
                    ('AI_SCORE_INVALID','score','SCORE_INTEGER_RANGE'))
                self.assertIn('AI_SCORE_INVALID at score',calls[1]['messages'][-1]['content'])
                self.assertEqual(result.score_breakdown,dict.fromkeys(ai.legacy.CRITERIA,85))

    async def test_json_syntax_flags_are_observed_not_guessed(self):
        for kind in ('malformed','truncated'):
            status,_,calls,trace=await self.evaluate([kind,'valid'])
            self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)
            self.assertEqual(trace['writing_ai_first_failures'][0]['reason_code'],'JSON_DECODE_INVALID')
            self.assertEqual(trace['writing_ai_first_failures'][0]['validation_predicate'],'JSON_SYNTAX')
            detail=trace['writing_feedback_attempts'][0]
            self.assertEqual((detail['checkpoint'],detail['reason_code']),('JSON_DECODE','JSON_DECODE_INVALID'))
            self.assertIs(detail['json_decoded'],False)
            self.assertIsNone(detail['schema_validated']);self.assertIsNone(detail['assessment_validated'])
            self.assertEqual(trace['attempts'][0]['category'],'WRITING_PROVIDER_JSON_INVALID')
            self.assertIn('JSON_DECODE_INVALID',calls[1]['messages'][-1]['content'])

    async def test_duplicate_keys_are_contract_failure_not_fabricated_syntax_failure(self):
        status,_,_,trace=await self.evaluate(['duplicate','valid'])
        self.assertEqual(status,'ACCEPT')
        row=trace['writing_ai_first_failures'][0]
        self.assertEqual((row['reason_code'],row['validation_predicate']),('AI_SCHEMA_INVALID','JSON_UNIQUE_KEYS'))
        self.assertIsNone(trace['writing_feedback_attempts'][0]['json_decoded'])

    async def test_m1_m2_nullable_and_unknown_ids_still_retry_without_rebinding(self):
        for kind,where,predicate in (('null','relevance.evidence','EVIDENCE_REQUIRED'),
                                     ('unknown','criteria.vocabulary.evidence_id','ID_MEMBERSHIP')):
            status,_,calls,trace=await self.evaluate([kind,'valid'])
            self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)
            row=trace['writing_ai_first_failures'][0]
            self.assertEqual((row['evidence_location'],row['evidence_predicate']),(where,predicate))
            guidance=calls[1]['messages'][-1]['content']
            self.assertIn(where,guidance);self.assertIn(predicate,guidance)
            self.assertNotIn(GOOD,guidance)

    async def test_two_invalid_outputs_reject_without_third_call(self):
        for kind in ('missing','malformed','null',('score',101),'uncertain'):
            status,result,calls,trace=await self.evaluate([kind,kind,'valid'])
            self.assertEqual(status,'REJECT');self.assertIsNone(result);self.assertEqual(len(calls),2)
            self.assertEqual(len(trace['writing_ai_first_failures']),2)
            self.assertTrue(all(not x['persistence_reached'] for x in trace['writing_ai_first_failures']))

    async def test_server_catalog_invariants_stop_after_one_attempt(self):
        for fault in ('binding','duplicate','provenance'):
            status,result,calls,trace=await self.evaluate(['valid','valid'],fault=fault)
            self.assertEqual(status,'REJECT');self.assertIsNone(result);self.assertEqual(len(calls),1)
            self.assertEqual(len(trace['writing_ai_first_failures']),1)

    async def test_terminal_provider_errors_and_length_budget_unchanged(self):
        for kind in ('refusal','timeout','http400'):
            status,_,calls,_=await self.evaluate([kind,'valid'])
            self.assertEqual(status,'REJECT' if kind=='refusal' else 'SERVICE_ERROR')
            self.assertEqual(len(calls),1)
        status,_,calls,_=await self.evaluate(['length','valid'])
        self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)

    async def test_diagnostics_disabled_cannot_reopen_internal_retry(self):
        status,_,calls,trace=await self.evaluate(['valid','valid'],fault='binding',traced=False)
        self.assertEqual(status,'REJECT');self.assertEqual(len(calls),1);self.assertEqual(trace,{})
        status,_,calls,_=await self.evaluate(['malformed','valid'],traced=False)
        self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)

    async def test_diagnostic_sink_failure_does_not_control_retry_admission(self):
        with patch.object(diagnostics,'_current') as context:
            context.get.side_effect=RuntimeError('synthetic diagnostic sink failure')
            status,_,calls,_=await self.evaluate(['valid','valid'],fault='binding')
            self.assertEqual(status,'REJECT');self.assertEqual(len(calls),1)
            status,_,calls,_=await self.evaluate(['malformed','valid'])
            self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)

    async def test_concurrent_levels_and_answers_keep_separate_contexts(self):
        results=await asyncio.gather(*(self.evaluate(['unknown','valid'],level=level,answer=answer)
            for level in ('A1','A2','B1','B2','C1','C2') for answer in (GOOD,COMPLEX,'🌱 Café e\u0301. '+GOOD)))
        catalogs=[]
        for status,result,calls,trace in results:
            self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)
            catalogs.append({x['id'] for x in json.loads(calls[0]['messages'][1]['content'])['answer_evidence']})
        for i,left in enumerate(catalogs):
            for right in catalogs[i+1:]:self.assertFalse(left & right)

    async def test_material_context_is_preserved_during_recovery(self):
        for domain in ('daily_routines','environment','procedures'):
            env=fixture.envelope('B1',domain)
            status,result,calls,_=await self.evaluate(['malformed','valid'],envelope=env)
            self.assertEqual(status,'ACCEPT');self.assertEqual(len(calls),2)
            self.assertEqual(result.review['task'],ai.legacy.task.public(env))


class PredicateTests(unittest.TestCase):
    def test_non_evidence_predicates_only_annotate_existing_rejections(self):
        env,cat,baseline=candidate();public=ai.legacy.task.public(env)
        cases=(('OBJECT_SHAPE',lambda d:d['criteria']['grammar'].pop('finding')),
               ('NO_ISSUE_FIELDS',lambda d:d['criteria']['grammar'].update(focus='GRAMMAR_CONTROL')))
        for predicate,mutate in cases:
            d=copy.deepcopy(baseline);mutate(d)
            with self.assertRaises(ValueError) as raised:ai.resolve(d,cat,GOOD,public)
            self.assertEqual(ai.failure_details(raised.exception)['validation_predicate'],predicate)
        for predicate,change in (
            ('ISSUE_FOCUS_GUIDANCE',dict(guidance='')),
            ('GRAMMAR_CORRECTION_AVAILABILITY',dict(correction_unavailable_reason=None))):
            _,_,d=candidate(catalog=cat,envelope=env,issue=True);d['criteria']['grammar'].update(change)
            with self.assertRaises(ValueError) as raised:ai.resolve(d,cat,GOOD,public)
            self.assertEqual(ai.failure_details(raised.exception)['validation_predicate'],predicate)

    def test_privacy_fixed_reason_field_predicate_relationships_and_no_inference(self):
        error=ai.InvalidAssessment('AI_FEEDBACK_INVALID','criteria.grammar',validation_predicate='PRIVATE_ANSWER')
        self.assertNotIn('validation_predicate',ai.failure_details(error))
        error=ai.InvalidAssessment('AI_FEEDBACK_INVALID','criteria.grammar',validation_predicate='JSON_SYNTAX')
        self.assertNotIn('validation_predicate',ai.failure_details(error))
        error=ai.InvalidAssessment('PRIVATE_PROVIDER_OUTPUT','PRIVATE_STUDENT',location='PRIVATE_ID',predicate='PRIVATE_QUOTE')
        details=ai.failure_details(error)
        self.assertEqual(details,dict(reason_code='AI_SCHEMA_INVALID',field='assessment'))
        self.assertNotIn('PRIVATE',ai.retry_instruction(error))
        for value in ([],{},None):
            self.assertEqual(ai.failure_details(ai.InvalidAssessment(value,value)),dict(reason_code='AI_SCHEMA_INVALID',field='assessment'))

    def test_only_proven_internal_evidence_failures_are_terminal(self):
        for predicate in ('CATALOG_TYPE','CATALOG_ANSWER_BINDING','CATALOG_ID_UNIQUENESS'):
            self.assertTrue(ai.internal_catalog_failure(ai.evidence_error('catalog',predicate)))
        self.assertTrue(ai.internal_catalog_failure(ai.evidence_error('criteria.grammar.evidence','SPAN_NOT_EXACT')))
        self.assertFalse(ai.internal_catalog_failure(ai.evidence_error('relevance.evidence','EVIDENCE_REQUIRED')))
        self.assertFalse(ai.internal_catalog_failure(ai.evidence_error('PRIVATE_PATH','SPAN_NOT_EXACT')))
        self.assertFalse(ai.internal_catalog_failure(ai.InvalidAssessment('AI_MATERIAL_UNCERTAINTY')))


if __name__=='__main__':unittest.main()
