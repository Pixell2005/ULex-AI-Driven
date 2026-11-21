"""Actual Writing v3 task/parser/evaluator/routes; synthetic, no live services."""
import copy
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch
from app.services import writing_task as task,writing_v3 as v3,openai_service as service
from app.services.learning_review import stored_review,REVIEW_KEY
from app.services.writing_policy import instruction
from generalization_fixtures import DOMAINS,writing_case
from writing_source_id_test_support import OFFERED_ID, offered_candidate, create_fixture
from test_phase16_security import USER,MATERIAL,SESSION,IDENTITY,ACTIVE

IDENTITY_FIELDS=dict(owner_id=USER,material_id=MATERIAL,action_id=SESSION)
ANSWER='I go campus every morning. I study English and review my notes with my classmates because careful practice helps me understand each lesson.'


def envelope(level='B1',domain='daily_routines'):
    return create_fixture({'objective':'Write about '+DOMAINS[domain]['topic']+'.',
        'requirements':['Describe a relevant activity using your own information.','Explain a reason for the activity.'],
        'source_id':OFFERED_ID},DOMAINS[domain]['source'],level,IDENTITY_FIELDS)


def packet(value=None,status='ON_TOPIC',coverage='FULFILLED',local=False):
    value=value or envelope()
    quote=ANSWER.split('. ')[0]+'.'
    rows=[dict(criterion=name,score=70,mode='NO_ISSUE',confidence='SUFFICIENT',observation=quote,
               operation=None,development_kind=None,example_kind=None) for name in v3.CRITERIA]
    if status!='ON_TOPIC' or coverage!='FULFILLED':rows[0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='TASK_COVERAGE')
    if local:
        rows[1].update(mode='LOCAL_CORRECTION',operation=dict(original=quote,occurrence=0,start=5,end=5,replacement='to ',kind='DESTINATION_TO'))
    return dict(version=3,task_id=value['action_id'],score=70,score_breakdown={k:70 for k in v3.CRITERIA},
        relevance=dict(status=status,evidence=quote),coverage=[dict(id=r['id'],status=coverage,evidence=quote if coverage in ('FULFILLED','PARTIALLY_FULFILLED') else None) for r in value['requirements']],criteria=rows)


def client(*outputs):
    replies=iter(outputs)
    async def respond(**kwargs):
        from writing_grounding_test_support import is_verifier, verifier_wire
        if is_verifier(kwargs):
            return NS(choices=[NS(finish_reason='stop',message=NS(content=json.dumps(verifier_wire(kwargs))))])
        value=offered_candidate(kwargs,next(replies))
        from writing_coverage_test_support import candidate_for_request
        value=candidate_for_request(value,kwargs)
        return NS(choices=[NS(message=NS(content=json.dumps(value)))])
    call=AsyncMock(side_effect=respond)
    return NS(chat=NS(completions=NS(create=call))),call


class TaskTests(unittest.IsolatedAsyncioTestCase):
    def test_exact_private_source_roundtrip_public_stripping_and_versions(self):
        value=envelope();raw=task.encode(value)
        self.assertEqual(task.decode(raw),value)
        from app.routes.ai import ExerciseResponse
        public=ExerciseResponse(success=True,session_id=SESSION,material_id=MATERIAL,level='B1',skill='writing',
             question=value['question'],instruction=raw,options=None,passage=None).model_dump()
        self.assertEqual(public['instruction'],instruction('B1'))
        self.assertEqual(public['writing_task']['requirements'],value['requirements'])
        self.assertNotIn(value['source']['quote'],json.dumps(public))
        self.assertNotIn('source',public['writing_task']);self.assertNotIn('owner_id',public['writing_task'])
        for bad in (raw.replace('"version":1','"version":2'),raw.replace('"version":1','"version":1,"version":1'),raw.replace('_v1:','_v9:')):
            with self.assertRaises(ValueError):task.decode(bad)
        self.assertIsNone(task.decode('Historical instruction.'))

    async def test_generation_uses_authoritative_identity_cefr_and_source(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            source=DOMAINS['environment']['source'];candidate={'objective':'Describe a garden plan.','requirements':['Explain one reason for your plan.'],'source_id':OFFERED_ID}
            fake,call=client(candidate)
            with patch.object(service,'_get_client',return_value=fake) as setup:
                result=await service.generate_exercise(source,level,'writing',[],[],writing_identity=IDENTITY_FIELDS)
            self.assertEqual(result.writing_envelope['owner_id'],USER);self.assertEqual(result.writing_envelope['level'],level)
            self.assertIn('1. Explain one reason',result.question);self.assertEqual(call.await_count,2)
            self.assertEqual(setup.call_args.kwargs,dict(max_retries=0,timeout=45.0))

    async def test_invalid_task_retry_and_metadata_zero_calls(self):
        candidate={'objective':'Describe a plan.','requirements':['Explain a reason.'],'source_id':'w_'+'0'*32}
        fake,call=client(candidate,candidate,candidate)
        with patch.object(service,'_get_client',return_value=fake),patch('app.services.writing_ai_first.evaluate',side_effect=v3.evaluate):
            with self.assertRaises(ValueError):await task.generate('Plants grow in a garden.','B1',IDENTITY_FIELDS)
        self.assertEqual(call.await_count,2)
        with patch.object(service,'_get_client') as setup:
            with self.assertRaises(ValueError):await task.generate('Page 1','B1',IDENTITY_FIELDS)
        setup.assert_not_called()

    def test_task_binding_rejects_foreign_identity_and_malformed_saved_action(self):
        value=envelope();row=dict(action_id=SESSION,owner_id=USER,session_id=SESSION,material_id=MATERIAL,skill='writing',cefr_level='B1',
            safe_response=dict(session_id=SESSION,material_id=MATERIAL,skill='writing',level='B1',question=value['question'],instruction=task.encode(value)))
        session=dict(id=SESSION,student_id=USER,material_id=MATERIAL)
        with patch.object(task,'supabase_select',return_value=[row]) as read:
            self.assertEqual(task.load(session,value['question'],'B1'),value)
        self.assertEqual(read.call_args.args[1]['owner_id'],'eq.'+USER)
        for key in ('owner_id','material_id','action_id','cefr_level'):
            bad=copy.deepcopy(row);bad[key]='22222222-2222-4222-8222-222222222222'
            with patch.object(task,'supabase_select',return_value=[bad]),self.assertRaises(ValueError):task.load(session,value['question'],'B1')
        with patch.object(task,'supabase_select',side_effect=RuntimeError('offline failure')),self.assertRaises(RuntimeError):task.load(session,value['question'],'B1')


class ParserTests(unittest.TestCase):
    def test_realistic_topic_controls_across_levels_are_structurally_assessed_not_keyword_filtered(self):
        from test_writing_unified_contract_audit import answer_for
        for level in ('A1','A2','B1','B2','C1','C2'):
            value=envelope(level,'environment')
            for case,status,coverage in [('relevant','ON_TOPIC','FULFILLED'),('paraphrase','ON_TOPIC','FULFILLED'),
                    ('partial','PARTIALLY_ON_TOPIC','PARTIALLY_FULFILLED'),('unrelated','OFF_TOPIC','NOT_FULFILLED'),
                    ('shared_vocabulary_other_topic','OFF_TOPIC','NOT_FULFILLED'),('foreign_material','OFF_TOPIC','NOT_FULFILLED')]:
                answer=answer_for('environment',case);data=packet(value,status,coverage)
                quote=answer.split('. ')[0]+('.' if '. ' in answer else '')
                data['relevance']['evidence']=quote
                for row in data['criteria']:row['observation']=quote
                for row in data['coverage']:row['evidence']=quote if coverage!='NOT_FULFILLED' else None
                with self.subTest(level=level,case=case):
                    parsed=v3.parse(data,answer,task.public(value))
                    self.assertEqual(parsed['assessment']['relevance']['status'],status)
                    self.assertEqual(parsed['assessment']['score'],70)
    def test_all_relevance_outcomes_preserve_scores_and_other_criteria(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            for domain in ('environment','academic_subjects','business_communication'):
                value=envelope(level,domain)
                for status,coverage in [('ON_TOPIC','FULFILLED'),('PARTIALLY_ON_TOPIC','PARTIALLY_FULFILLED'),('OFF_TOPIC','NOT_FULFILLED')]:
                    with self.subTest(level=level,domain=domain,status=status):
                        parsed=v3.parse(packet(value,status,coverage,local=True),ANSWER,task.public(value))
                        self.assertEqual(parsed['assessment']['score'],70)
                        self.assertEqual(parsed['criteria_reviews'][1]['correction'],'I go to campus every morning.')
                        self.assertIsNotNone(stored_review(parsed))

    def test_paraphrase_quote_is_accepted_without_keyword_overlap(self):
        value=envelope(domain='environment');answer='Our neighbors turn vegetable scraps into compost. It feeds the plants, so less kitchen waste needs disposal and the soil benefits.'
        data=packet(value)
        for row in data['criteria']:row['observation']=None
        data['relevance']['evidence']=answer
        for row in data['coverage']:row['evidence']=answer
        self.assertTrue(v3.valid_saved(v3.parse(data,answer,task.public(value))))

    def test_uncertainty_material_blocks_minor_does_not(self):
        value=envelope()
        for location in ('relevance','coverage','criterion'):
            data=packet(value)
            if location=='relevance':data['relevance']['status']='UNCERTAIN'
            elif location=='coverage':data['coverage'][0]['status']='UNCERTAIN'
            else:data['criteria'][1]['confidence']='MATERIAL_UNCERTAINTY'
            with self.assertRaises(v3.AssessmentUncertain):v3.parse(data,ANSWER,task.public(value))
        data=packet(value);data['criteria'][1]['confidence']='MINOR_UNCERTAINTY'
        self.assertTrue(v3.valid_saved(v3.parse(data,ANSWER,task.public(value))))

    def test_contradictions_and_unknown_ids_do_not_hide_omissions(self):
        value=envelope()
        for edit in (lambda d:d['coverage'][0].update(status='NOT_FULFILLED',evidence=None),
                     lambda d:d['coverage'][0].update(id='R99'),lambda d:d['coverage'][0].update(evidence='Invented quote.'),
                     lambda d:d['coverage'].reverse(),lambda d:d['relevance'].update(status='OFF_TOPIC')):
            data=packet(value);edit(data)
            with self.assertRaises(ValueError):v3.parse(data,ANSWER,task.public(value))

    def test_free_claims_rejected_in_every_new_provider_field(self):
        value=envelope()
        for field in ('feedback','strengths','improvements','summary','explanation'):
            data=packet(value);data[field]='You visited Lisbon with Elena at midnight.'
            with self.assertRaises(ValueError):v3.parse(data,ANSWER,task.public(value))
        for field in ('issue','explanation','what_was_good','practice_tip'):
            data=packet(value,local=True);data['criteria'][1][field]='You won a competition.'
            with self.assertRaises(ValueError):v3.parse(data,ANSWER,task.public(value))

    def test_safe_development_guidance_and_hypothetical_keep_all_levels(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            value=envelope(level);data=packet(value)
            data['criteria'][0].update(mode='DEVELOPMENTAL_FEEDBACK',development_kind='IDEA_DEVELOPMENT',example_kind='PLACEHOLDER')
            parsed=v3.parse(data,ANSWER,task.public(value));row=parsed['criteria_reviews'][0]
            self.assertIn('[',row['hypothetical_example']);self.assertIsNone(row['correction'])
            bad=copy.deepcopy(parsed);bad['criteria_reviews'][0]['guidance']='You visited Lisbon.'
            self.assertFalse(v3.valid_saved(bad))

    def test_fallback_regenerates_from_validated_v3_and_suppresses_corruption(self):
        value=envelope();parsed=v3.parse(packet(value),ANSWER,task.public(value))
        self.assertEqual(v3.saved_fields(parsed,stored_review(parsed)),v3.fields(parsed))
        bad=copy.deepcopy(parsed);bad['criteria_reviews'][0]['what_was_good']='Invented experience.'
        safe=v3.saved_fields(bad,stored_review(bad))
        self.assertEqual(safe['strengths'],[]);self.assertNotIn('Invented',safe['feedback'])


class EvaluatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_minor_uncertainty_and_valid_negative_assessments_need_only_one_call(self):
        value=envelope(domain='environment')
        for status,coverage in [('ON_TOPIC','FULFILLED'),('PARTIALLY_ON_TOPIC','PARTIALLY_FULFILLED'),('OFF_TOPIC','NOT_FULFILLED')]:
            data=packet(value,status,coverage,local=True);data['criteria'][2]['confidence']='MINOR_UNCERTAINTY'
            fake,call=client(data)
            with patch.object(service,'_get_client',return_value=fake),patch('app.services.writing_ai_first.evaluate',side_effect=v3.evaluate):
                result=await v3.evaluate(value['question'],ANSWER,'B1',value)
            self.assertEqual(result.score,70);self.assertEqual(call.await_count,1)
    async def test_repair_and_exhaustion_share_schema_budget_and_safe_failure(self):
        value=envelope();bad=packet(value);bad['relevance']['status']='UNCERTAIN';good=packet(value)
        for outputs,success in [([bad,good],True),([bad,bad],False)]:
            fake,call=client(*outputs)
            with patch.object(service,'_get_client',return_value=fake) as setup:
                if success:
                    result=await v3.evaluate(value['question'],ANSWER,'B1',value);self.assertEqual(result.score,70)
                else:
                    with self.assertRaisesRegex(v3.AssessmentUncertain,'could not be completed reliably'):await v3.evaluate(value['question'],ANSWER,'B1',value)
            self.assertEqual(call.await_count,2);self.assertEqual(setup.call_args.kwargs,dict(max_retries=0,timeout=60.0))
            self.assertEqual(call.await_args_list[0].kwargs['messages'][0],call.await_args_list[1].kwargs['messages'][0])
            system=call.await_args_list[0].kwargs['messages'][0]['content']
            self.assertNotIn('correction_operation',system);self.assertNotIn('criteria_reviews',system)
            from app.services.writing_coverage_evidence import provider_schema
            self.assertIn(json.dumps(provider_schema(v3.SCHEMA)),system)
            for request in call.await_args_list:self.assertEqual(request.kwargs['max_completion_tokens'],8000)


class RouteTests(unittest.TestCase):
    def run_case(self,outputs,value=None):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        value=value or envelope();fake,call=client(*outputs);row=dict(id=SESSION,student_id=USER,material_id=value['material_id'],skill='writing',score=None,answers={},cefr_level_at_session=value['level'])
        previous=dict(app.dependency_overrides);app.dependency_overrides[get_current_user]=lambda:IDENTITY
        try:
            with TestClient(app) as browser,patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),\
                 patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**k:row if table=='practice_sessions' else {'id':'question','question_text':value['question']}),\
                 patch('app.services.writing_task.load',return_value=value),patch('app.routes.evaluate.supabase_update_one') as update,\
                 patch.object(service,'_get_client',return_value=fake),patch('app.services.writing_ai_first.evaluate',side_effect=v3.evaluate):
                from writing_saved_review_test_support import commit
                update.side_effect=commit(row)
                response=browser.post('/api/ai/evaluate',json={'session_id':SESSION,'answer':ANSWER})
                if response.status_code==200:
                    row.update(update.call_args.kwargs['data'])
                    row['feedback']='You visited a fictional country.';row['strengths']=['Invented strength.']
                    history=browser.get('/api/ai/review/'+SESSION)
                    recovered=browser.post('/api/ai/evaluate',json={'session_id':SESSION,'answer':ANSWER})
                    self.assertEqual(history.status_code,200);self.assertEqual(history.json()['review'],response.json()['review'])
                    self.assertNotIn('fictional',history.json()['feedback']);self.assertEqual(recovered.json()['review'],response.json()['review'])
                return response,update,call
        finally:app.dependency_overrides.clear();app.dependency_overrides.update(previous)

    def test_negative_academic_outcome_completes_and_history_is_safe(self):
        value=envelope(domain='environment')
        response,update,call=self.run_case([packet(value,status='OFF_TOPIC',coverage='NOT_FULFILLED',local=True)],value)
        self.assertEqual(response.status_code,200);self.assertEqual(response.json()['score'],70)
        self.assertEqual(response.json()['review']['version'],3);self.assertEqual(call.await_count,1);update.assert_called_once()

    def test_final_uncertainty_preserves_pending_without_write(self):
        data=packet();data['coverage'][0]['status']='UNCERTAIN'
        response,update,call=self.run_case([data,data])
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,2);update.assert_not_called()
        self.assertEqual(response.json()['detail'],v3.FAILURE)

    def test_generation_route_atomic_envelope_authority_public_response(self):
        import test_generation_diagnostics as harness
        from writing_native_legacy_test_support import legacy_generation_route
        source=DOMAINS['environment']['source']
        candidate={'objective':'Describe a garden plan.','requirements':['Explain one reason for your plan.'],'source_id':OFFERED_ID}
        candidate['source_id']='w_'+'a'*32
        with patch('app.services.writing_source.secrets.token_hex',return_value='a'*32),legacy_generation_route():
            response,_,call,rpc=harness.DiagnosticTests().route(text=source,
            body={'action_id':SESSION,'material_id':MATERIAL,'skill':'writing','level':'C2','student_id':MATERIAL},
            response=NS(choices=[NS(message=NS(content=json.dumps(candidate)))]))
        self.assertEqual(response.status_code,200);self.assertEqual(call.await_count,2)
        persisted=rpc.call_args_list[-1].args[1]
        self.assertEqual(rpc.call_args_list[-1].args[0],'persist_generated_practice')
        encoded=task.decode(persisted['p_instruction'])
        self.assertEqual(encoded['owner_id'],USER);self.assertEqual(encoded['level'],'B1');self.assertEqual(encoded['material_id'],MATERIAL)
        self.assertEqual(response.json()['question'],encoded['question'])
        self.assertEqual(response.json()['writing_task'],task.public(encoded))
        self.assertNotIn(source,response.text)


class PreservationTests(unittest.TestCase):
    def test_exact_current_production_and_unchanged_other_skill_functions(self):
        import ast,hashlib
        from pathlib import Path
        from writing_v3_test_support import ROOT,EVIDENCE,before_v3,before_source_ids
        expected={n:h for n,h in EVIDENCE['baseline'].items() if n.startswith(('backend/app/','frontend/src/','supabase/'))}
        expected.update({n:x['new'] for n,x in EVIDENCE['changes'].items()});expected.update(EVIDENCE['added'])
        from four_skill_test_support import EVIDENCE as earlier
        expected.update({n:h for n,h in earlier['production'].items() if n.startswith('supabase/.temp/')})
        actual={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for part in ('backend/app','frontend/src','supabase')
                for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        self.assertEqual(actual,expected)
        allowed={'backend/app/services/openai_service.py':{'generate_exercise'},'backend/app/services/learning_review.py':{'stored_review'},
                 'backend/app/routes/ai.py':{'generate_exercise_endpoint','ExerciseResponse'},
                 'backend/app/routes/evaluate.py':{'_evaluate_session','_completed_response','get_session_review'}}
        for name,changed in allowed.items():
            from speaking_phase3_test_support import before_phase3
            from writing_gpt55_preservation_support import before_gpt55
            raw=before_phase3(name,before_gpt55(name,(ROOT/name).read_bytes()))
            declarations=lambda data:{n.name:ast.dump(n) for n in ast.parse(data).body
                        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name not in changed}
            self.assertEqual(declarations(raw),declarations(before_v3(name,raw)))
        for name in ('writing_development.py','writing_policy.py','writing_policy.json','writing_source.py'):
            full='backend/app/services/'+name
            self.assertEqual(hashlib.sha256(before_source_ids(full,(ROOT/full).read_bytes())).hexdigest(),EVIDENCE['baseline'][full])


if __name__=='__main__':unittest.main()
