"""Real evaluator/parser and installed SDK, synthetic transport, no live calls."""
import asyncio
import copy
import hashlib
import json
import re
import unittest
from dataclasses import replace
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import httpx
import openai
from app.services import writing_coverage_evidence as evidence, writing_v3 as v3
from app.services import writing_task as task, openai_service as provider
from app.core import evaluation_diagnostics as diag
import test_writing_v3_feedback_diagnostics as fixture
import test_writing_v3 as prior


def candidate(body):
    """Explicit representative choices; no judgment is inferred from membership."""
    value=fixture.packet()
    value['task_id']=body['task']['action_id']
    value['coverage']=[dict(id=r['id'],status='FULFILLED',evidence_id=body['coverage_evidence'][0]['id'])
                       for r in body['task']['requirements']]
    quote=re.match(r'.*?[.!?]',body['student_answer'],re.S).group()
    value['relevance']['evidence']=quote
    for row in value['criteria']:row['observation']=quote
    return value


def run_sdk(outputs, answer=fixture.ANSWER, envelope=None):
    sent=[];options=[];clients=[];values=iter(outputs)
    def transport(request):
        body=json.loads(request.content);sent.append(copy.deepcopy(body))
        packet=json.loads(body['messages'][1]['content'])
        value=next(values)
        value=value(packet) if callable(value) else value
        return httpx.Response(200,json={'id':'offline','object':'chat.completion','created':1,'model':'offline',
            'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(value)}}]})
    def factory(**kwargs):
        safe_options={k:kwargs[k] for k in ('max_retries','timeout')}
        options.append(safe_options)
        client=openai.AsyncOpenAI(api_key='offline-synthetic',base_url='https://offline.invalid/v1/',
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(transport)),**safe_options)
        clients.append(client);return client
    env=envelope or fixture.envelope()
    trace={'stages':[]};token=diag._current.set(trace)
    try:
        with patch.object(provider,'AsyncOpenAI',side_effect=factory):
            try:result=asyncio.run(v3.evaluate(env['question'],answer,env['level'],env))
            except (ValueError,RuntimeError) as error:result=error
    finally:
        diag._current.reset(token)
        for client in clients:asyncio.run(client.close())
    return result,sent,options,trace


class CatalogTests(unittest.TestCase):
    def test_approved_answer_full_coverage_and_offsets_without_normalization(self):
        answer=fixture.ANSWER
        self.assertEqual(hashlib.sha256(answer.encode()).hexdigest(),
            '5d5b573b3cd0c6c3dee6bc7dc3d0b29deae2b417f31ecbdfb57b7486aafe3d8e')
        catalog=evidence.build(answer)
        self.assertLessEqual(len(catalog.spans),evidence.MAX_SPANS)
        for span in catalog.spans:
            self.assertEqual(span.text,answer[span.start:span.end])
            self.assertLessEqual(len(span.text),250)
        for index,char in enumerate(answer):
            if not char.isspace():self.assertTrue(any(s.start<=index<s.end for s in catalog.spans))

    def test_unicode_whitespace_and_duplicate_occurrences(self):
        sentence=('Élodie studies\tEnglish 🧭 every morning. '*4).strip()
        answer=sentence+'\r\n'+sentence
        catalog=evidence.build(answer)
        self.assertTrue(any('🧭' in s.text for s in catalog.spans))
        for s in catalog.spans:self.assertEqual(s.text,answer[s.start:s.end])
        # Two equal chunks still have independent original offsets and identities.
        repeated=('I study every morning with my classmates and carefully review our notes before going home after class. ')*2
        spans=evidence.build(repeated).spans
        self.assertEqual(len(spans),2);self.assertEqual(spans[0].text,spans[1].text)
        self.assertNotEqual(spans[0].id,spans[1].id);self.assertNotEqual(spans[0].start,spans[1].start)

    def test_unknown_cross_request_and_malformed_ids_fail_without_fallback(self):
        a=evidence.build(fixture.ANSWER);b=evidence.build(fixture.ANSWER)
        for key in (b.spans[0].id,'we_'+'0'*32,'bad',17,True,[],{}):
            with self.subTest(kind=type(key).__name__):
                with self.assertRaises(ValueError):evidence.resolve({'coverage':[dict(id='r1',status='FULFILLED',evidence_id=key)]},a,fixture.ANSWER)
        for row in ({'id':'r1','status':'FULFILLED'},
                    {'id':'r1','status':'FULFILLED','evidence':'a real quote'},
                    {'id':'r1','status':'FULFILLED','evidence_id':a.spans[0].id,'evidence':'extra'}):
            with self.assertRaises(ValueError):evidence.resolve({'coverage':[row]},a,fixture.ANSWER)

    def test_answer_binding_and_tampered_offsets_fail(self):
        catalog=evidence.build(fixture.ANSWER);wire={'coverage':[dict(id='r1',status='FULFILLED',evidence_id=catalog.spans[0].id)]}
        with self.assertRaises(ValueError):evidence.resolve(wire,catalog,fixture.ANSWER+' changed')
        broken=replace(catalog,spans=(replace(catalog.spans[0],start=1),))
        with self.assertRaises(ValueError):evidence.resolve(wire,broken,fixture.ANSWER)

    def test_null_and_statuses_are_not_rewritten(self):
        catalog=evidence.build(fixture.ANSWER)
        for status in v3.COVERAGE:
            packet={'coverage':[dict(id='r1',status=status,evidence_id=None)]};before=copy.deepcopy(packet)
            result=evidence.resolve(packet,catalog,fixture.ANSWER)
            self.assertEqual(result['coverage'],[dict(id='r1',status=status,evidence=None)])
            self.assertEqual(packet,before)

    def test_bounded_large_input_and_oversized_tokens_not_truncated(self):
        catalog=evidence.build(('word '*2000)[:10000])
        self.assertLessEqual(len(catalog.spans),128)
        self.assertTrue(all(len(s.text)<=250 for s in catalog.spans))
        with self.assertRaises(ValueError):evidence.build('x'*251)
        with self.assertRaises(ValueError):evidence.build('x'*10001)


class EvaluationTests(unittest.TestCase):
    def test_approved_global_requirements_use_full_answer_and_short_representatives(self):
        result,sent,options,_=run_sdk([candidate])
        self.assertNotIsInstance(result,Exception);self.assertEqual(len(sent),1)
        body=json.loads(sent[0]['messages'][1]['content'])
        self.assertEqual(body['student_answer'],fixture.ANSWER)
        self.assertEqual([r['text'] for r in body['task']['requirements']],
            ['Use at least five sentences.','Include two adverbs of frequency.','Describe activities from morning to night.'])
        self.assertEqual(options,[{'max_retries':0,'timeout':60.0}])
        for row in result.review['assessment']['coverage']:
            self.assertIn(row['evidence'],fixture.ANSWER);self.assertLessEqual(len(row['evidence']),250)
            self.assertEqual(set(row),{'id','status','evidence'})
        self.assertTrue(v3.valid_saved(result.review))
        self.assertNotIn('evidence_id',json.dumps(result.review))
        self.assertIn('FULL student_answer',sent[0]['messages'][0]['content'])
        self.assertIn('not complete proof',sent[0]['messages'][0]['content'])
        self.assertIn('Never mark FULFILLED because an ID exists',sent[0]['messages'][0]['content'])

    def test_valid_id_does_not_override_uncertainty_or_contradictions(self):
        def bad(kind):
            def packet(body):
                value=candidate(body)
                if kind=='uncertain':value['coverage'][0]['status']='UNCERTAIN'
                elif kind=='off_topic':value['relevance']['status']='OFF_TOPIC'
                elif kind=='content_omission':value['coverage'][0]['status']='NOT_FULFILLED'
                elif kind=='null_fulfilled':value['coverage'][0]['evidence_id']=None
                elif kind=='score':value['criteria'][0]['score']=101
                return value
            return packet
        for kind in ('uncertain','off_topic','content_omission','null_fulfilled','score'):
            result,sent,options,_=run_sdk([bad(kind),bad(kind)])
            self.assertIsInstance(result,v3.AssessmentUncertain);self.assertEqual(len(sent),2)
            self.assertEqual(options,[{'max_retries':0,'timeout':60.0}])

    def test_not_fulfilled_null_preserves_content_feedback(self):
        def packet(body):
            value=candidate(body);value['coverage'][0].update(status='NOT_FULFILLED',evidence_id=None)
            value['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='TASK_COVERAGE')
            return value
        result,_,_,_=run_sdk([packet]);self.assertNotIsInstance(result,Exception)
        self.assertIsNone(result.review['assessment']['coverage'][0]['evidence'])

    def test_foreign_id_first_attempt_then_valid_same_catalog_only_two_calls(self):
        other=evidence.build(fixture.ANSWER)
        def invalid(body):
            value=candidate(body);value['coverage'][0]['evidence_id']=other.spans[0].id;return value
        result,sent,_,_=run_sdk([invalid,candidate]);self.assertNotIsInstance(result,Exception)
        self.assertEqual(len(sent),2)
        self.assertEqual(sent[0]['messages'][1],sent[1]['messages'][1])
        self.assertNotIn(other.spans[0].id,sent[1]['messages'][-1]['content'])

    def test_multiple_styles_and_levels_keep_same_durable_contract(self):
        answers=[fixture.ANSWER,
            'I usually walk to school. I often study with friends. In the morning I read. After lunch I write. In the evening I rest.',
            'On weekdays, I usually begin my day with breakfast before travelling to the office. In the morning, I review the schedule and organize my work. I often discuss difficult projects with colleagues. After lunch, I complete my reports and prepare the next meeting. In the evening, I cook dinner and spend time with my family. Before bed, I read a book.']
        for level in ('A1','A2','B1','B2','C1','C2'):
            for answer in answers:
                env=prior.create_fixture(dict(objective=fixture.PUBLIC['objective'],
                    requirements=[r['text'] for r in fixture.PUBLIC['requirements']],source_id=prior.OFFERED_ID),
                    prior.DOMAINS['daily_routines']['source'],level,
                    dict(owner_id=prior.USER,material_id=fixture.PUBLIC['material_id'],action_id=fixture.PUBLIC['action_id']))
                result,_,_,_=run_sdk([candidate],answer,env)
                self.assertNotIsInstance(result,Exception);self.assertEqual(result.review['task']['level'],level)
                self.assertTrue(v3.valid_saved(result.review))

    def test_complete_route_and_history_or_invalid_no_write(self):
        def wire_client(*outputs):
            values=iter(outputs)
            async def respond(**kwargs):
                body=json.loads(kwargs['messages'][1]['content']);fn=next(values)
                return NS(choices=[NS(message=NS(content=json.dumps(fn(body))))])
            call=AsyncMock(side_effect=respond)
            return NS(chat=NS(completions=NS(create=call))),call
        env=fixture.envelope()
        with patch.object(prior,'client',side_effect=wire_client),patch.object(prior,'ANSWER',fixture.ANSWER):
            response,update,call=prior.RouteTests().run_case([candidate],value=env)
            self.assertEqual(response.status_code,200);update.assert_called_once();self.assertEqual(call.await_count,1)
            self.assertTrue(v3.valid_saved(response.json()['review']))
            def invalid(body):
                value=candidate(body);value['coverage'][0]['status']='UNCERTAIN';return value
            response,update,call=prior.RouteTests().run_case([invalid,invalid],value=env)
            self.assertEqual(response.status_code,422);update.assert_not_called();self.assertEqual(call.await_count,2)
            def unknown_id(body):
                value=candidate(body);value['coverage'][0]['evidence_id']='we_'+'f'*32;return value
            response,update,call=prior.RouteTests().run_case([unknown_id,unknown_id],value=env)
            self.assertEqual(response.status_code,422);update.assert_not_called();self.assertEqual(call.await_count,2)

    def test_model_authored_quote_fallback_is_rejected_even_when_exact(self):
        def raw_quote(body):
            value=candidate(body)
            value['coverage'][0]={'id':value['coverage'][0]['id'],'status':'FULFILLED',
                                  'evidence':body['coverage_evidence'][0]['text']}
            return value
        result,sent,_,_=run_sdk([raw_quote,raw_quote])
        self.assertIsInstance(result,v3.AssessmentUncertain);self.assertEqual(len(sent),2)

    def test_resolution_preserves_noncoverage_fields_and_catalog_is_request_local(self):
        first=evidence.build(fixture.ANSWER);second=evidence.build(fixture.ANSWER)
        self.assertTrue(set(s.id for s in first.spans).isdisjoint(s.id for s in second.spans))
        body={'task':fixture.PUBLIC,'student_answer':fixture.ANSWER,'coverage_evidence':first.offered()}
        wire=candidate(body);before=copy.deepcopy(wire);resolved=evidence.resolve(wire,first,fixture.ANSWER)
        self.assertEqual(wire,before)
        for key in wire:
            if key!='coverage':self.assertEqual(resolved[key],wire[key])
        for old,new in zip(wire['coverage'],resolved['coverage']):
            self.assertEqual(old['status'],new['status']);self.assertEqual(old['id'],new['id'])

    def test_self_consistent_model_error_is_not_proven_true_by_membership(self):
        # Deliberate limitation control: no independent semantic oracle is added.
        # It is structural acceptance, NOT proof that all model judgments are true.
        answer='The committee discussed the budget and considered several options before agreeing to meet again next week to examine the outstanding questions.'
        result,_,_,_=run_sdk([candidate],answer)
        self.assertNotIsInstance(result,Exception)
        self.assertIn('assessments',result.review['basis'])


if __name__=='__main__':unittest.main()
