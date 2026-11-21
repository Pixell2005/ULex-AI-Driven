"""Actual production v4/parser/routes + mocked SDK; synthetic data only."""
import asyncio
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import httpx
import openai
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.services import writing_v4 as v4, writing_v3 as v3, writing_task as task
from app.services import writing_coverage_evidence as evidence, openai_service as provider
from app.services.learning_review import stored_review, REVIEW_KEY
import test_writing_v3 as h
from writing_coverage_test_support import candidate_for_request

STRONG = ('I usually attend classes in the morning. I often review my notes with friends because discussion helps us learn. '
          'Later, I finish my assignments and prepare for the following day. In the evening, I read before going to bed.')


def candidate(answer=STRONG, level='B1', case='secure'):
    env = h.envelope(level)
    d = h.packet(env)
    quote = answer.split('. ')[0] + '.'
    codes = ['C_TASK_ADDRESSED', 'G_CONTROL_SECURE', 'V_ADEQUATE', 'O_CLEAR']
    for row in d['criteria']:
        row.update(score=85, observation=quote)
    d['relevance']['evidence'] = quote
    for row in d['coverage']: row['evidence'] = quote
    if case == 'strong':
        for row in d['criteria']: row['score'] = 95
        codes = ['C_TASK_ADDRESSED', 'G_CONTROL_STRONG', 'V_PRECISE', 'O_EFFECTIVE']
    if case == 'grammar':
        d = h.packet(env, local=True)
        for row in d['criteria']: row['score'] = 85
        codes[1] = 'G_SUPPORTED_EDIT'
    if case in ('organization', 'vocabulary'):
        i, focus = (3, 'ORGANIZATION') if case == 'organization' else (2, 'VOCABULARY_REPETITION')
        d['criteria'][i].update(score=70, mode='DEVELOPMENTAL_FEEDBACK', development_kind=focus)
        codes[i] = 'O_DEVELOP' if i == 3 else 'V_REPETITION'
    if case in ('incomplete', 'offtopic'):
        d['criteria'][0].update(score=50 if case == 'incomplete' else 25,
            mode='DEVELOPMENTAL_FEEDBACK', development_kind='TASK_COVERAGE')
        d['coverage'][0].update(status='NOT_FULFILLED', evidence=None)
        if case == 'offtopic':
            d['relevance']['status'] = 'OFF_TOPIC'
            for row in d['coverage']: row.update(status='NOT_FULFILLED', evidence=None)
        codes[0] = 'C_TASK_GAP'
    d['score_breakdown'] = {r['criterion']: r['score'] for r in d['criteria']}
    d['score'] = v4.total(d['score_breakdown'])
    return env, d, codes


def legacy_wire(data, codes, catalog):
    request = {'messages': [{}, {'content': json.dumps({'coverage_evidence': catalog.offered(), 'student_answer': catalog.answer})}]}
    value = candidate_for_request(data, request)
    value['score_explanations'] = [dict(criterion=r['criterion'], band=v4.band(r['score'])['code'],
        basis=[dict(code=c, evidence_id=catalog.spans[0].id)]) for r, c in zip(data['criteria'], codes)]
    return value


def wire(data, codes, catalog):
    value = legacy_wire(data, codes, catalog)
    value['score_explanations'] = [dict(criterion=r['criterion'], evidence_id=catalog.spans[0].id)
                                  for r in data['criteria']]
    return value


def historical_resolve(data, catalog, answer, public_task):
    """Exercise unchanged durable validator, not the superseded provider route."""
    base_data = {k: v for k, v in data.items() if k != 'score_explanations'}
    review = v3.parse(evidence.resolve(base_data, catalog, answer), answer, public_task)
    selected = copy.deepcopy(data['score_explanations'])
    for row in selected:
        for item in row['basis']:
            span = next(s for s in catalog.spans if s.id == item.pop('evidence_id'))
            item['evidence'] = dict(start=span.start, end=span.end, text=span.text)
    return v4.render(review, selected)


def saved(answer=STRONG, level='B1', case='secure'):
    env, d, codes = candidate(answer, level, case); cat = evidence.build(answer)
    return v4.resolve(wire(d, codes, cat), cat, answer, task.public(env))


class ParserTests(unittest.TestCase):
    def test_levels_modes_strong_secure_and_development(self):
        for level in v4.POLICY['levels']:
            for case in ('secure', 'strong', 'organization', 'incomplete', 'offtopic'):
                with self.subTest(level=level, case=case):
                    r = saved(level=level, case=case)
                    self.assertTrue(v4.valid_saved(r)); self.assertEqual(stored_review(r), r)
                    self.assertEqual(r['assessment']['score'], v4.total(r['assessment']['score_breakdown']))
                    self.assertIn(level, r['score_explanations'][0]['interpretation'])
    def test_genuine_grammar_edit(self):
        r = saved(h.ANSWER, case='grammar')
        self.assertEqual(r['criteria_reviews'][1]['correction'], 'I go to campus every morning.')
        self.assertEqual(r['score_explanations'][1]['guidance_kind'], 'SUPPORTED_TARGET')
        self.assertFalse(any(s.startswith('Grammar:') for s in v4.fields(r)['strengths']))
    def test_vocabulary_repetition_requires_actual_answer_evidence(self):
        answer = 'I study English in the morning. I study English at college. I study English with friends because practice helps me learn.'
        self.assertTrue(v4.valid_saved(saved(answer, case='vocabulary')))
        with self.assertRaises(ValueError): saved(case='vocabulary')
    def test_half_up_and_all_band_boundaries(self):
        for score in (0,39,40,64,65,79,80,89,90,100): self.assertTrue(v4.band(score))
        self.assertEqual(v4.total(dict(zip(v3.CRITERIA, [80,80,81,81]))),81)
        for bad in (True, -1, 101, 85.0):
            with self.assertRaises(ValueError): v4.total(dict.fromkeys(v3.CRITERIA, bad))
    def test_id_failures_no_quote_or_offsets_fallback(self):
        env,d,codes=candidate();cat=evidence.build(STRONG);original=wire(d,codes,cat)
        for value in (None,'foreign',evidence.build(STRONG).spans[0].id,{},12):
            data=copy.deepcopy(original);data['score_explanations'][0]['evidence_id']=value
            with self.assertRaises(ValueError):v4.resolve(data,cat,STRONG,task.public(env))
        for key in ('evidence_id','criterion'):
            data=copy.deepcopy(original);del data['score_explanations'][0][key]
            with self.assertRaises(ValueError):v4.resolve(data,cat,STRONG,task.public(env))
    def test_unicode_duplicate_occurrences_and_catalog_binding(self):
        answer=('I read café stories — every day. '*12).strip();env,d,codes=candidate(answer);cat=evidence.build(answer)
        data=wire(d,codes,cat)
        for row in data['score_explanations']:row['evidence_id']=cat.spans[-1].id
        r=v4.resolve(data,cat,answer,task.public(env));e=r['score_explanations'][0]['basis'][0]['evidence']
        self.assertGreater(e['start'],0);self.assertEqual(answer[e['start']:e['end']],e['text'])
        with self.assertRaises(ValueError):v4.resolve(data,cat,answer+' changed',task.public(env))
    def test_adversarial_explanations_and_saved_prose_fail_closed(self):
        r=saved()
        mutations=[lambda x:x.update(rubric_id='unknown'),lambda x:x['assessment'].update(score=0),
            lambda x:x['score_explanations'][0].update(band='MINIMAL'),
            lambda x:x['score_explanations'][0]['basis'][0].update(code='G_CONTROL_SECURE'),
            lambda x:x['score_explanations'][0]['basis'][0]['evidence'].update(text='invented'),
            lambda x:x['score_explanations'][0].update(guidance='You visited another country.'),
            lambda x:x['score_explanations'].pop(),lambda x:x['score_explanations'][0]['basis'].append(x['score_explanations'][0]['basis'][0])]
        for mutate in mutations:
            bad=copy.deepcopy(r);mutate(bad);self.assertFalse(v4.valid_saved(bad));self.assertIsNone(stored_review(bad))
            self.assertEqual(v4.saved_fields(bad,None)['strengths'],[])
    def test_material_uncertainty_and_content_contradictions_reject(self):
        env,d,codes=candidate();cat=evidence.build(STRONG)
        for location in ('relevance','coverage','criterion'):
            bad=copy.deepcopy(d)
            if location=='relevance':bad['relevance']['status']='UNCERTAIN'
            elif location=='coverage':bad['coverage'][0]['status']='UNCERTAIN'
            else:bad['criteria'][0]['confidence']='MATERIAL_UNCERTAINTY'
            with self.assertRaises(v3.AssessmentUncertain):v4.resolve(wire(bad,codes,cat),cat,STRONG,task.public(env))
        d['coverage'][0].update(status='NOT_FULFILLED',evidence=None)
        with self.assertRaises(ValueError):v4.resolve(wire(d,codes,cat),cat,STRONG,task.public(env))
    def test_historical_v3_is_not_regraded_or_extended(self):
        r=v3.parse(h.packet(),h.ANSWER,task.public(h.envelope()))
        self.assertEqual(stored_review(r),r);self.assertNotIn('rubric_id',r)
        self.assertEqual(v4.saved_fields(r,r),v3.fields(r))
    def test_exact_ids_do_not_prove_semantic_quality(self):
        # The model can still misjudge a grammatically flawed sentence as secure.
        # Document this semantic boundary; never claim ID validation fixes it.
        self.assertTrue(v4.valid_saved(saved(h.ANSWER)))
    def test_failure_metadata_is_bounded_allowlisted_and_content_free(self):
        from app.core import evaluation_diagnostics as diag
        trace={};token=diag._current.set(trace)
        try:
            for n in (1,1,2,3):v4.observe_failure(v4.InvalidExplanation('V4_TOTAL_MISMATCH'),n)
            v4.observe_failure(v4.InvalidExplanation(STRONG),1)
            rows=trace['writing_v4_failures'];self.assertEqual(len(rows),2)
            self.assertTrue(all(r['reason_code']=='V4_TOTAL_MISMATCH' for r in rows));self.assertNotIn(STRONG,json.dumps(trace))
        finally:diag._current.reset(token)


class TransportTests(unittest.TestCase):
    def run_case(self, invalid_attempts=0, route=False):
        env,d,codes=candidate();sent=[];clients=[];options=[];previous=dict(app.dependency_overrides)
        def transport(request):
            body=json.loads(request.content);sent.append(body)
            offered=json.loads(body['messages'][1]['content']);cat=evidence.Catalog(STRONG,tuple(evidence.Span(**x) for x in offered['coverage_evidence']))
            from writing_internal_test_support import internal_wire
            result=internal_wire(d,codes,cat)
            if len(sent)<=invalid_attempts:result['score']=0
            return httpx.Response(200,json={'id':'offline','object':'chat.completion','created':1,'model':'offline','choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(result)}}]})
        def factory(**kwargs):
            options.append(kwargs);c=openai.AsyncOpenAI(api_key='offline-only',base_url='https://offline.invalid/v1/',max_retries=kwargs['max_retries'],timeout=kwargs['timeout'],http_client=httpx.AsyncClient(transport=httpx.MockTransport(transport)));clients.append(c);return c
        try:
            with patch.object(provider,'_get_client',side_effect=factory):
                if route:
                    app.dependency_overrides[get_current_user]=lambda:h.IDENTITY
                    row=dict(id=h.SESSION,student_id=h.USER,material_id=h.MATERIAL,skill='writing',score=None,answers={},cefr_level_at_session='B1')
                    with patch('app.services.writing_ai_first.evaluate',side_effect=v4.evaluate),TestClient(app,raise_server_exceptions=False) as browser,patch('app.core.authorization.supabase_get_one',return_value=h.ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**kw:row if table=='practice_sessions' else {'question_text':env['question']}),patch.object(task,'load',return_value=env),patch('app.routes.evaluate.supabase_update_one') as update:
                        update.side_effect=lambda **kw:{**row,**kw['data']}
                        result=browser.post('/api/ai/evaluate',json={'session_id':h.SESSION,'answer':STRONG})
                    written=update.call_count
                    if written:
                        payload=update.call_args.kwargs['data'];self.assertTrue(v4.valid_saved(payload['answers'][REVIEW_KEY]))
                        complete={**row,**payload}
                        from writing_saved_review_test_support import read
                        with patch('app.routes.evaluate._get_profile',return_value=h.ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=read(complete,env)),patch.object(task,'load',return_value=env):
                            from app.routes.evaluate import get_session_review
                            loaded=asyncio.run(get_session_review(h.SESSION,h.IDENTITY))
                        self.assertEqual(loaded['review'],payload['answers'][REVIEW_KEY]);self.assertEqual(loaded['score'],85)
                else:
                    try:result=asyncio.run(v4.evaluate(env['question'],STRONG,'B1',env))
                    except Exception as err:result=err
                    written=0
        finally:
            app.dependency_overrides.clear();app.dependency_overrides.update(previous)
            for c in clients:asyncio.run(c.close())
        self.assertEqual(options,[{'max_retries':0,'timeout':60.0}])
        self.assertLessEqual(len(sent),2);self.assertEqual(json.loads(sent[0]['messages'][1]['content'])['student_answer'],STRONG)
        self.assertIn('one JSON object',sent[0]['messages'][0]['content'])
        return result,sent,written
    def test_successful_sdk_and_real_route_persistence_readback(self):
        result,sent,written=self.run_case(route=True);self.assertEqual(result.status_code,200);self.assertEqual(len(sent),1);self.assertEqual(written,1)
    def test_invalid_total_repairs_within_two_calls(self):
        result,sent,_=self.run_case(1);self.assertEqual(len(sent),2);self.assertEqual(result.review['version'],4)
    def test_two_invalid_attempts_do_not_complete(self):
        result,sent,written=self.run_case(2,route=True);self.assertEqual(result.status_code,422);self.assertEqual(len(sent),2);self.assertEqual(written,0)
