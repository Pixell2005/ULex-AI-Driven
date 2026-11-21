"""Actual Writing source/parser/generation/route; SDK HTTP mocked, no live data."""
import asyncio
import copy
import hashlib
import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from openai import AsyncOpenAI
import httpx
from app.main import app
from app.core.auth import get_current_user
from app.core.config import settings
from app.core import generation_diagnostics as diag
from app.services import writing_source as source, writing_task as task, writing_generation_support as support
from app.services import openai_service as provider
from app.services.pdf_service import PDFExtractionResult
from generation_test_support import safe_rpc
from test_phase16_security import IDENTITY, MATERIAL, SESSION
from writing_grounding_test_support import supported, is_verifier
from writing_native_legacy_test_support import legacy_generation_route

IDENT = {'owner_id': IDENTITY.user_id, 'material_id': MATERIAL, 'action_id': SESSION}
BODY = ('A prototype is an early model of a planned product. Teams test it with users before building the final product. '
        'Testing helps teams find problems early and compare designs. A paper sketch is one simple prototype.')
META = 'A study of product design\nNora Example and Eli Sample\nAccepted: 4 March 2024'
CANDIDATE = {'objective': 'Explain why a team tests an early model.', 'requirements': ['Describe one reason from the text.']}
PRIVATE = 'PRIVATE_SENTINEL_NEVER_LOG'


def route(*, material=BODY, candidate=CANDIDATE, verdict=None, generation_invalid=0, unknown=False,
          malformed=None, provider_error=False, finish='stop', recent=None):
    calls=[];clients=[];traces=[];overrides=dict(app.dependency_overrides)
    def response(request):
        packet=json.loads(request.content);calls.append(packet)
        if is_verifier(packet):
            if provider_error:raise httpx.ReadTimeout(PRIVATE,request=request)
            wire=(supported(len(candidate['requirements']), packet) if verdict is None
                  else verdict(packet) if callable(verdict) else copy.deepcopy(verdict))
            content=malformed if malformed is not None else json.dumps(wire)
            reason=finish
        else:
            number=sum(not is_verifier(p) for p in calls)
            catalog=json.loads(packet['messages'][1]['content'])['source_catalog']
            content='not JSON' if number<=generation_invalid else json.dumps({**candidate,'source_id':'w_'+'0'*32 if unknown else catalog[0]['source_id']})
            reason='stop'
        return httpx.Response(200,json={'id':'synthetic','object':'chat.completion','created':1,'model':'synthetic',
            'choices':[{'index':0,'finish_reason':reason,'message':{'role':'assistant','content':content}}]})
    def construct(**kw):
        client=AsyncOpenAI(**kw,base_url='https://synthetic.invalid/v1',http_client=httpx.AsyncClient(transport=httpx.MockTransport(response)))
        clients.append(client);return client
    def read(table,*a,**kw):
        return {'id':MATERIAL,'class_id':'synthetic-class','file_url':'private.pdf'} if table=='materials' else {'id':IDENTITY.user_id,'status':'Active','role':'student','cefr_level':'B1'}
    app.dependency_overrides[get_current_user]=lambda:IDENTITY
    try:
        with patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'OPENAI_API_KEY','synthetic'),patch.object(settings,'OPENAI_MODEL','synthetic'),\
            patch.object(diag,'_emit',side_effect=lambda v:traces.append(copy.deepcopy(v))),patch.object(provider,'AsyncOpenAI',side_effect=construct),\
            patch('app.routes.ai.supabase_get_one',side_effect=read),patch('app.routes.ai.require_material_access'),\
            patch('app.routes.ai.load_recent_context',return_value=(recent or [],[])),patch('app.routes.ai.generation_rpc',side_effect=safe_rpc) as rpc,\
            patch('app.routes.ai.extract_from_private_storage',return_value=PDFExtractionResult(1,material)),legacy_generation_route(),TestClient(app) as browser:
            result=browser.post('/api/ai/exercise',json={'action_id':SESSION,'material_id':MATERIAL,'skill':'writing','level':'C2'})
        for client in clients:
            assert client.max_retries==0 and client.timeout==45.0
            asyncio.run(client.close())
        persisted=[c for c in rpc.call_args_list if c.args[0]=='persist_generated_practice']
        assert PRIVATE not in result.text+json.dumps(traces)
        return result,traces[-1],calls,persisted
    finally:
        app.dependency_overrides.clear();app.dependency_overrides.update(overrides)


class SourceTests(unittest.TestCase):
    def cat(self,text):return source.build_catalog(text,'B1',IDENT,invocation=object())
    def test_publication_block_removed_body_retained(self):
        text='Vol.:(12345)\nhttps://example.invalid/paper\n1 3\n'+META+'\n© 2024\nAbstract\n'+BODY
        cat=self.cat(text)
        self.assertTrue(any('early model' in e.quote for e in cat.excerpts))
        self.assertTrue(all('Nora Example' not in e.quote and 'Accepted:' not in e.quote for e in cat.excerpts))
    def test_metadata_only_rejected(self):
        for text in (META,'Title: Topic\nAuthor: Example\nPage 1','(2024) 9:12Example Journal\nPage 2 of 9\n(2024) 9:12Example Journal'):
            with self.subTest(text=text),self.assertRaises(source.SourceCatalogError):self.cat(text)
    def test_long_pdf_wrapped_body_retained(self):
        text='\n'.join((BODY+' ')*10 for _ in range(2))
        cat=self.cat(text)
        self.assertGreater(len(cat.excerpts),1)
        self.assertGreater(sum(len(e.quote) for e in cat.excerpts),1500)
        self.assertTrue(all(len(e.quote)<=1500 and text[e.start:e.end]==e.quote for e in cat.excerpts))
    def test_unicode_offsets_are_exact(self):
        text='Title: Test\n\n'+('The café’s co\u00adworker pays 12.50 and says “no”.\r\n'*60)
        cat=self.cat(text)
        for e in cat.excerpts:self.assertEqual(text[e.start:e.end],e.quote)
        self.assertTrue(any('café' in e.quote and '12.50' in e.quote and 'co\u00adworker' in e.quote for e in cat.excerpts))
    def test_short_grammar_dialogue_and_procedure_kept(self):
        for text in ('She studies.\nShe does not study.','Maya: When is the meeting?\n\nLeo: At nine.', 'First, wash the fruit.\nNext, cut it.', 'I accepted the invitation.\nMy friend received a letter.'):
            with self.subTest(text=text):self.assertEqual(self.cat(text).excerpts[0].quote,text)
    def test_repeated_learning_sentences_not_headers(self):
        text='She studies.\n\nShe studies.\n\nShe does not study.'
        self.assertEqual(len(self.cat(text).excerpts),3)
    def test_incomplete_truncation_tail_not_offered(self):
        text=BODY+' Then the team begins a complicated unfinished pro\n\n[... text truncated ...]'
        self.assertTrue(all('unfinished pro' not in e.quote for e in self.cat(text).excerpts))
    def test_no_cross_artifact_stitch(self):
        text='Maya plants flowers.\nTitle: Metadata\nLeo grows fruit.'
        cat=self.cat(text);self.assertEqual([e.quote for e in cat.excerpts],['Maya plants flowers.','Leo grows fruit.'])
    def test_selection_deterministic_and_skips_metadata(self):
        text=('Title: Document\nAuthor: Example\nPage 1\n\n'*450)+'\n\n'+BODY
        a=source.select_writing_source(text,IDENT['owner_id'],MATERIAL,SESSION)
        self.assertEqual(a,source.select_writing_source(text,IDENT['owner_id'],MATERIAL,SESSION))
        self.assertTrue(any('early model' in e.quote for e in self.cat(a).excerpts))
    def test_selection_empty_catalog_fails_before_provider(self):
        with self.assertRaises(source.SourceCatalogError):source.select_writing_source(META,IDENT['owner_id'],MATERIAL,SESSION)


class ParserTests(unittest.TestCase):
    def test_supported_and_origins(self):
        for origin in support.ORIGINS:
            wire=supported(1);wire['requirements'][0]['response_origin']=origin
            self.assertEqual(support.parse(json.dumps(wire),1),wire)
    def test_boolean_and_field_contract(self):
        for key,value in [('source_substantive','true'),('objective_supported',1),('answerable',None),('english_suitable',[])]:
            wire=supported(1);wire[key]=value
            with self.subTest(key=key),self.assertRaises(support.GroundingError):support.parse(json.dumps(wire),1)
    def test_unknown_duplicate_extra_and_wrong_indexes(self):
        for mutate in (lambda w:w.update(verdict='PASS'),lambda w:w.update(reason_code=PRIVATE),lambda w:w.update(raw=PRIVATE),
                       lambda w:w.update(requirements=[]),lambda w:w['requirements'][0].update(index=True),lambda w:w['requirements'][0].update(index=1)):
            wire=supported(1);mutate(wire)
            with self.assertRaises(support.GroundingError):support.parse(json.dumps(wire),1)
        with self.assertRaises(support.GroundingError):support.parse('{"verdict":"SUPPORTED","verdict":"SUPPORTED"}',1)
    def test_false_support_cannot_be_relabelled_supported(self):
        for field in support.FLAGS:
            wire=supported(1);wire[field]=False
            with self.subTest(field=field),self.assertRaises(support.GroundingError):support.parse(json.dumps(wire),1)
        wire=supported(1);wire['requirements'][0]['unstated_external_knowledge']=True
        with self.assertRaises(support.GroundingError):support.parse(json.dumps(wire),1)


class IntegrationTests(unittest.TestCase):
    def test_supported_persists_once_with_unchanged_envelope(self):
        result,trace,calls,saved=route();self.assertEqual(result.status_code,200);self.assertEqual(len(calls),2);self.assertEqual(len(saved),1)
        self.assertEqual(trace['provider_call_count'],2);self.assertEqual(trace['writing_grounding']['reason_code'],'GROUNDING_SUPPORTED')
        env=task.decode(saved[0].args[1]['p_instruction']);self.assertEqual(env['word_policy'],{'minimum_submit':20,'recommended':[80,120]})
        self.assertEqual(env['level'],'B1');self.assertEqual(env['source']['quote'],BODY)
    def test_one_invalid_then_supported_uses_total_three(self):
        result,trace,calls,saved=route(generation_invalid=1)
        self.assertEqual(result.status_code,200);self.assertEqual(len(calls),3);self.assertEqual(sum(is_verifier(p) for p in calls),1);self.assertEqual(len(saved),1)
    def test_two_invalid_stop_with_no_unverifiable_third_candidate(self):
        result,trace,calls,saved=route(generation_invalid=9)
        self.assertEqual(result.status_code,422);self.assertEqual(len(calls),2);self.assertEqual(saved,[])
    def reject(self,wire,**kw):
        result,trace,calls,saved=route(verdict=wire,**kw)
        self.assertEqual(result.status_code,422);self.assertEqual(len(calls),2);self.assertEqual(saved,[]);self.assertFalse(trace['persistence_reached'])
        return trace
    def test_unsupported_and_uncertain_stop(self):
        for verdict,reason in [('UNSUPPORTED','REQUIREMENT_UNSUPPORTED'),('UNCERTAIN','UNCERTAIN')]:
            wire=supported(1);wire.update(verdict=verdict,reason_code=reason);wire['requirements'][0]['verdict']=verdict
            self.reject(wire)
    def test_invalid_verifier_and_finish_never_persist(self):
        for text in ('not JSON','null',json.dumps({'verdict':'SUPPORTED'})):
            self.reject(None,malformed=text)
        self.reject(None,finish='length')
    def test_verifier_transport_failure_not_content_success(self):
        result,trace,calls,saved=route(provider_error=True)
        self.assertEqual(result.status_code,502);self.assertEqual(len(calls),2);self.assertEqual(saved,[])
        self.assertEqual(trace['writing_grounding']['reason_code'],'GROUNDING_PROVIDER_ERROR')
    def test_valid_id_does_not_override_bad_semantics(self):
        wire=supported(1);wire.update(verdict='UNSUPPORTED',reason_code='CEFR_MISMATCH',cefr_suitable=False)
        self.reject(wire,candidate={'objective':'Derive stochastic observability conditions.','requirements':['Analyze the coupled state-space model.']})
    def test_duplicate_fallback_also_requires_verification(self):
        question=task.render(CANDIDATE['objective'],[{'text':CANDIDATE['requirements'][0]}])
        wire=supported(1);wire.update(verdict='UNSUPPORTED',reason_code='REQUIREMENT_UNSUPPORTED');wire['requirements'][0]['verdict']='UNSUPPORTED'
        result,trace,calls,saved=route(recent=[question],verdict=wire)
        self.assertEqual(len(calls),3);self.assertEqual(result.status_code,422);self.assertEqual(saved,[])
    def test_verifier_prompt_excludes_private_identity_and_uses_exact_source(self):
        _,_,calls,_=route();packet=json.loads(calls[-1]['messages'][1]['content'])
        self.assertEqual(packet['source_excerpt'],BODY);self.assertEqual(packet['requirements'],CANDIDATE['requirements'])
        for value in IDENT.values():self.assertNotIn(value,json.dumps(packet))


def negative(name,material,reason,candidate=CANDIDATE,deterministic=False):
    def test(self):
        wire=supported(len(candidate['requirements']));wire.update(verdict='UNSUPPORTED',reason_code=reason)
        wire['requirements'][0]['verdict']='UNSUPPORTED'
        result,trace,calls,saved=route(material=material,candidate=candidate,verdict=wire)
        self.assertEqual(result.status_code,422);self.assertEqual(saved,[]);self.assertFalse(trace['persistence_reached'])
        self.assertEqual(len(calls),0 if deterministic else 2)
    return test
for name,material,reason,candidate,deterministic in [
    ('unlabelled_metadata',META,'SOURCE_METADATA_ONLY',CANDIDATE,True),
    ('unsupported_requirement',BODY,'REQUIREMENT_UNSUPPORTED',{'objective':'Discuss prototypes.','requirements':['Name a real product launch and its historical cost.']},False),
    ('unrelated_objective',BODY,'OBJECTIVE_UNSUPPORTED',{'objective':'Explain orbital mechanics.','requirements':['Derive an orbital equation.']},False),
    ('mixed_short_metadata',META+'\n\n'+BODY,'REQUIREMENT_UNSUPPORTED',{'objective':'Discuss prototypes.','requirements':['Explain a fact not supplied by the excerpt.']},False),
    ('mixed_long_metadata',META+'\n\n'+BODY*20,'REQUIREMENT_UNSUPPORTED',{'objective':'Discuss prototypes.','requirements':['Name a real product launch cost.']},False),
    ('specialist_b1',BODY,'CEFR_MISMATCH',{'objective':'Derive identifiability conditions.','requirements':['Explain a coupled stochastic model.']},False),
    ('contradicted_fact','The library opens at nine in the morning.','REQUIREMENT_UNSUPPORTED',{'objective':'Explain why the library opens at midnight.','requirements':['Use the opening time from the material.']},False)]:
    setattr(IntegrationTests,'test_reproduced_negative_'+name,negative(name,material,reason,candidate,deterministic))

class PreservationTests(unittest.TestCase):
    def test_exact_grounding_delta_and_scoped_declarations(self):
        import ast,base64,hashlib,zlib
        from pathlib import Path
        from writing_grounding_preservation_support import DELTA
        from writing_substantive_preservation_support import before_substantive
        root=Path(__file__).resolve().parents[2]
        expected={
            'backend/app/services/writing_source.py':{'_teaching_line','_artifact_indices','_split_span','_excerpt_spans','select_writing_source'},
            'backend/app/services/writing_task.py':{'generate'},
            'backend/app/core/writing_generation_diagnostics.py':{'grounding'},
            'backend/app/routes/ai.py':{'generate_exercise_endpoint'},
        }
        self.assertEqual(set(DELTA['changes']),set(expected))
        self.assertEqual(set(DELTA['added']),{'backend/app/services/writing_generation_support.py'})
        for name,item in DELTA['changes'].items():
            raw=before_substantive(name,(root/name).read_bytes());before=zlib.decompress(base64.b64decode(item['before_zlib']))
            self.assertEqual(hashlib.sha256(raw).hexdigest(),item['new'])
            self.assertEqual(hashlib.sha256(before).hexdigest(),item['old'])
            def declarations(data):
                return {n.name:ast.dump(n) for n in ast.parse(data).body
                    if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name not in expected[name]}
            self.assertEqual(declarations(raw),declarations(before))
        for name,digest in DELTA['added'].items():self.assertEqual(hashlib.sha256(before_substantive(name,(root/name).read_bytes())).hexdigest(),digest)

if __name__=='__main__':unittest.main()
