from speaking_native_legacy_test_support import legacy_generation_route
"""Invented source/transcripts; all semantic/provider boundaries mocked offline."""
import ast
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock,patch
from app.services import speaking_source as source, speaking_semantics as semantics
from app.services.speaking_generation import generate
from app.services.speaking_feedback import parse,RUBRIC,BANDS
from app.services.openai_service import evaluate_speaking,evaluate_writing
from app.services.learning_review import CRITERIA,stored_review

SOURCE='Plants use sunlight to make food in their leaves. This process helps plants grow and provides energy for living things.'
TASK={'question':'Explain how sunlight helps plants make food.','instruction':'Give a short explanation and one example from the material.',
    'source_quote':'Plants use sunlight to make food in their leaves.','expected_response_context':'Sunlight, leaves and making food for plant growth.'}
EVIDENCE_TASK={k:v for k,v in TASK.items() if k!='source_quote'}|{'evidence_id':'E1','task_mode':'CONTEXT_EXPLANATION','context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1','E2']}
TRANSCRIPT='Plants use sunlight in their leaves to make food. This gives them energy to grow.'


def decision(kind='task',failed=None,reason='ACCEPTED'):
    checks=semantics.TASK_CHECKS if kind=='task' else semantics.FEEDBACK_CHECKS
    return {'candidate_index':0,**{k:k!=failed for k in checks},'reason_code':reason}


def feedback(scores=(90,85,85,80),answer=TRANSCRIPT):
    return {'score':1,'feedback':'Your explanation addresses the task; add a concrete example.',
        'strengths':['You explain the role of sunlight.'],'improvements':['Add one example.'],
        'score_breakdown':dict(zip(CRITERIA,scores)),
        'criteria_reviews':[{'criterion':name,'score':score,'what_was_good':'Relevant ideas.' if name=='content' else 'Understandable language.',
            'issue':None,'evidence_from_student_answer':None,'correction':None,
            'explanation':'Keep building on these clear ideas.','improved_example':None,'practice_tip':'Add one concrete example.'} for name,score in zip(CRITERIA,scores)],
        'improved_version':'Sunlight allows leaves to produce food, giving plants energy for growth.'}


def client(outputs):
    call=AsyncMock(side_effect=[NS(choices=[NS(message=NS(content=json.dumps(v)),finish_reason='stop')]) for v in outputs])
    return NS(chat=NS(completions=NS(create=call))),call


class SourceTests(unittest.TestCase):
    def test_exact_source_context_and_roundtrip(self):
        prepared=source.prepare(TASK,SOURCE,'B1')
        self.assertEqual(prepared['context'][prepared['quote_start']:prepared['quote_end']],TASK['source_quote'])
        self.assertEqual(source.decode(source.encode(prepared),TASK['question'],'B1'),prepared)
    def test_quote_is_exact_not_normalized_or_rewritten(self):
        for quote in ['Plants use SUNLIGHT to make food in their leaves.','Plants make food.','not in source']:
            with self.assertRaises(ValueError):source.prepare({**TASK,'source_quote':quote},SOURCE,'B1')
    def test_ambiguous_quote_rejected(self):
        with self.assertRaises(ValueError):source.prepare(TASK,SOURCE+' '+SOURCE,'B1')
    def test_metadata_breaks_contiguous_block(self):
        chosen=source.usable_source(SOURCE+'\nInstructions: submit your response to the teacher.\nSmall unrelated sentence here now.')
        self.assertEqual(chosen,SOURCE)
    def test_no_readable_or_english_source_rejected(self):
        for value in ['', 'Page 1\nCopyright 2026\nChoose the correct answer.', 'Saya belajar dengan mereka untuk ujian dan kami membaca buku setiap hari.']:
            with self.assertRaises(ValueError):source.usable_source(value)
    def test_instruction_and_objective_tasks_rejected(self):
        for task in ['Jelaskan proses dengan contoh.','Choose the correct answer.','Repeat this exact sentence.','Fill in the blank ____.','Is sunlight useful?']:
            with self.assertRaises(ValueError):source.prepare({**TASK,'question':task,'instruction':'Give your answer.'},SOURCE,'B1')
    def test_yes_no_with_explanation_and_technical_names_allowed(self):
        self.assertEqual(source.prepare({**TASK,'question':'Can photosynthesis help a plant grow? Explain why.'},SOURCE,'B1')['level'],'B1')
    def test_private_snapshot_not_returned_and_legacy_supported(self):
        prepared=source.prepare(TASK,SOURCE,'B1')
        response={'skill':'speaking','level':'B1','question':TASK['question'],'instruction':source.encode(prepared)}
        public=source.public_response(response)
        self.assertEqual(public['instruction'],TASK['instruction']);self.assertNotIn('quote',json.dumps(public))
        self.assertEqual(source.public_response({**response,'instruction':'Legacy instruction.'})['instruction'],'Legacy instruction.')
    def test_corrupt_and_cross_task_snapshot_fail_closed(self):
        prepared=source.prepare(TASK,SOURCE,'B1')
        for change in [{'task':'Other task'},{'level':'A1'},{'quote_end':9999},{'version':True},{'extra':'x'}]:
            with self.assertRaises(ValueError):source.validate({**prepared,**change},TASK['question'],'B1')
        with self.assertRaises(ValueError):source.decode(source.PREFIX+'{}',TASK['question'],'B1')
    def test_existing_migration_private_atomic_storage_support(self):
        root=Path(__file__).resolve().parents[2]
        sql=(root/'supabase/migrations/008_reading_semantic_review.sql').read_text()
        grants=(root/'supabase/migrations/006_critical_reliability.sql').read_text()
        self.assertIn("ELSE p_instruction END",sql)
        self.assertIn('sid,response',sql)
        self.assertIn('REVOKE ALL ON public.practice_generation_actions FROM PUBLIC, anon, authenticated',grants)
    def test_load_binds_owner_session_level_task(self):
        from test_phase16_security import USER,SESSION
        snapshot=source.prepare(TASK,SOURCE,'B1')
        row={'owner_id':USER,'session_id':SESSION,'skill':'speaking','cefr_level':'B1',
            'safe_response':{'session_id':SESSION,'skill':'speaking','level':'B1','question':TASK['question'],'instruction':source.encode(snapshot)}}
        session={'id':SESSION,'student_id':USER}
        with patch('app.services.speaking_source.supabase_select',return_value=[row]) as read:
            self.assertIsNone(source.load(session,TASK['question'],'B1'))  # v1 hidden facts are not grading obligations.
            self.assertEqual(read.call_args.args[1]['owner_id'],'eq.'+USER)
        for changed in [{**row,'owner_id':'other'},{**row,'cefr_level':'A2'}]:
            with patch('app.services.speaking_source.supabase_select',return_value=[changed]),self.assertRaises(ValueError):source.load(session,TASK['question'],'B1')
        with patch('app.services.speaking_source.supabase_select',return_value=[]):self.assertIsNone(source.load(session,TASK['question'],'B1'))


class SemanticContractTests(unittest.TestCase):
    def test_strict_verdict_all_fields_and_boolean_types(self):
        self.assertTrue(semantics.verdict(decision(),semantics.TASK_CHECKS))
        for failed in semantics.TASK_CHECKS:
            self.assertFalse(semantics.verdict(decision(failed=failed,reason='UNCERTAIN'),semantics.TASK_CHECKS))
        for changed in [{'candidate_index':1},{'candidate_index':False},{'task_grounded':1},{'reason_code':'private text'},{'reason_code':'UNCERTAIN'},{'extra':True}]:
            with self.assertRaises(RuntimeError):semantics.verdict({**decision(),**changed},semantics.TASK_CHECKS)
    def test_duplicate_json_nan_and_huge_response_rejected(self):
        for raw in ['{"x":1,"x":2}','{"x":NaN}','x'*20001]:
            with self.assertRaises(ValueError):semantics.strict_json(raw)


class GenerationTests(unittest.IsolatedAsyncioTestCase):
    async def test_valid_cefr_matrix_and_bounded_evidence(self):
        tasks={'A1':'Describe how a plant gets food.','A2':'Explain how sunlight helps a plant grow.',
            'B1':EVIDENCE_TASK['question'],'B2':'Discuss the relationship between sunlight and plant growth.',
            'C1':'Synthesize the material to explain the significance of sunlight for plant growth.'}
        for level,question in tasks.items():
            candidate={**EVIDENCE_TASK,'question':question};fake,call=client([candidate,decision()])
            with patch('app.services.openai_service._get_client',return_value=fake) as setup:
                exercise=await generate(SOURCE,level,[],[])
            self.assertEqual(exercise.question,question);self.assertEqual(call.await_count,2)
            setup.assert_called_once_with(max_retries=0,timeout=45.0)
            payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
            self.assertEqual(payload['level'],level);self.assertEqual(payload['quote'],TASK['source_quote'])
    async def test_genuine_quote_unrelated_task_rejected_then_repaired(self):
        bad={**EVIDENCE_TASK,'question':'Describe your favorite holiday.'}
        fake,call=client([bad,decision(failed='task_grounded',reason='UNGROUNDED'),EVIDENCE_TASK,decision()])
        with patch('app.services.openai_service._get_client',return_value=fake):result=await generate(SOURCE,'B1',[],[])
        self.assertEqual(result.question,EVIDENCE_TASK['question']);self.assertEqual(call.await_count,4)
    async def test_cefr_english_answerability_and_task_semantic_rejections(self):
        for field in ['english_suitable','cefr_suitable','speaking_suitable','evidence_supports_task','answerable_from_material','not_trivia_only','not_yes_no_only','no_unsupported_source_claim']:
            fake,call=client([EVIDENCE_TASK,decision(failed=field,reason='UNCERTAIN'),EVIDENCE_TASK,decision(failed=field,reason='UNCERTAIN')])
            with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(ValueError):await generate(SOURCE,'B1',[],[])
            self.assertEqual(call.await_count,4)
        for level,question in [('A1','Critically evaluate nuanced implications of photosynthesis for ecosystems.'),
            ('C1','Name one thing plants use.')]:
            candidate={**EVIDENCE_TASK,'question':question}
            fake,call=client([candidate,decision(failed='cefr_suitable',reason='CEFR_MISMATCH')]*2)
            with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(ValueError):await generate(SOURCE,level,[],[])
            self.assertEqual(call.await_count,4)
    async def test_local_failure_skips_verifier_then_repairs(self):
        for candidate in [{**EVIDENCE_TASK,'evidence_id':'E99'},{**EVIDENCE_TASK,'question':'Jelaskan dengan contoh.'},{**EVIDENCE_TASK,'question':'Choose the correct answer.'}]:
            fake,call=client([candidate,EVIDENCE_TASK,decision()])
            with patch('app.services.openai_service._get_client',return_value=fake):await generate(SOURCE,'B1',[],[])
            self.assertEqual(call.await_count,3)
    async def test_history_variation_preferred_valid_fallback_allowed(self):
        alternative={**EVIDENCE_TASK,'question':'Describe the role of leaves in making food for plant growth.'}
        fake,call=client([EVIDENCE_TASK,decision(),alternative,decision()])
        with patch('app.services.openai_service._get_client',return_value=fake):result=await generate(SOURCE,'B1',[EVIDENCE_TASK['question']],[45])
        self.assertEqual(result.question,alternative['question']);self.assertEqual(call.await_count,4)
        fake,call=client([EVIDENCE_TASK,decision(),{**EVIDENCE_TASK,'evidence_id':'E99'}])
        with patch('app.services.openai_service._get_client',return_value=fake):result=await generate(SOURCE,'B1',[EVIDENCE_TASK['question']],[])
        self.assertEqual(result.question,EVIDENCE_TASK['question']);self.assertEqual(call.await_count,3)
    async def test_malformed_verifier_fails_closed_no_more_generation(self):
        fake,call=client([EVIDENCE_TASK,{'candidate_index':999}])
        with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(RuntimeError):await generate(SOURCE,'B1',[],[])
        self.assertEqual(call.await_count,2)
    async def test_unsuitable_material_never_sets_up_provider(self):
        with patch('app.services.openai_service._get_client') as setup,self.assertRaises(ValueError):await generate('Page 1','B1',[],[])
        setup.assert_not_called()


class FeedbackTests(unittest.IsolatedAsyncioTestCase):
    async def run_feedback(self,outputs,answer=TRANSCRIPT,level='B1'):
        fake,call=client(outputs)
        with patch('app.services.openai_service._get_client',return_value=fake):
            result=await evaluate_speaking(TASK['question'],answer,level,source.prepare(TASK,SOURCE,level))
        return result,call
    async def test_strong_paraphrase_positive_only_and_half_up(self):
        data=feedback((90,85,85,82))
        result,call=await self.run_feedback([data,decision('feedback')])
        self.assertEqual(result.score,86);self.assertEqual(call.await_count,2)
        self.assertEqual(json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])['proposed_feedback']['score'],86)
        self.assertIsNotNone(stored_review(result.review))
        self.assertTrue(all(row['issue'] is None for row in result.review['criteria_reviews']))
        self.assertEqual(set(result.score_breakdown),set(RUBRIC));self.assertEqual(len(BANDS),5)
    async def test_calibrated_relevance_grammar_vocabulary_organization_matrix(self):
        cases=[('They uses sunlight for food.',(85,45,75,70)),('My favorite holiday is a beach trip.',(10,90,85,80)),
            ('Plants make food without sunlight.',(20,90,80,75)),('Plants.',(15,50,35,20)),
            ('Um, uh, um.',(5,10,5,5)),('I refuse to answer.',(5,70,60,50)),
            (TASK['question'],(10,80,60,20)),('Plants do a food thing with sun stuff.',(70,65,35,55)),
            ('Grow. Sunlight. Leaves make food. Energy.',(65,55,65,25))]
        for answer,scores in cases:
            data=feedback(scores);data['feedback']='Develop an answer relevant to the task.';data['strengths']=[]
            result,_=await self.run_feedback([data,decision('feedback')],answer=answer)
            self.assertEqual(result.score_breakdown,dict(zip(CRITERIA,scores)))
    async def test_actual_error_correction_can_change_source_fact(self):
        answer='Plants make food without sunlight.';data=feedback((25,80,75,65))
        row=data['criteria_reviews'][0]
        row.update(issue='This contradicts the material.',evidence_from_student_answer=answer,
            correction='Plants use sunlight to make food.',explanation='The material describes sunlight helping plants make food.',
            improved_example='Plants use sunlight in their leaves to make food.')
        result,_=await self.run_feedback([data,decision('feedback')],answer=answer)
        self.assertIn('sunlight',result.review['criteria_reviews'][0]['correction'])
    async def test_real_grammar_and_vocabulary_corrections(self):
        for criterion,answer,correction,explanation in [('grammar','Plants uses sunlight.','Plants use sunlight.','Use use with plural plants.'),
            ('vocabulary','Plants do food from sunlight.','Plants make food using sunlight.','Make describes food production more accurately.')]:
            data=feedback();data['criteria_reviews'][CRITERIA.index(criterion)].update(issue='Word form or choice needs improvement.',
                evidence_from_student_answer=answer,correction=correction,explanation=explanation,improved_example=correction)
            result,_=await self.run_feedback([data,decision('feedback')],answer=answer)
            self.assertEqual(result.review['criteria_reviews'][CRITERIA.index(criterion)]['correction'],correction)
    async def test_semantically_wrong_feedback_rejected_or_bounded_repair(self):
        for check in semantics.FEEDBACK_CHECKS:
            fake,call=client([feedback(),decision('feedback',check,'UNCERTAIN'),feedback(),decision('feedback',check,'UNCERTAIN')])
            with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(ValueError):await evaluate_speaking(TASK['question'],TRANSCRIPT,'B1')
            self.assertEqual(call.await_count,4)
        result,call=await self.run_feedback([feedback(),decision('feedback','corrections_real','INVENTED_ERROR'),feedback(),decision('feedback')])
        self.assertEqual(call.await_count,4);self.assertEqual(result.score,85)
    async def test_invented_fragment_and_acoustic_claims_local_rejection(self):
        for claim in ['Your pronunciation is good.','Your accent is weak.','Your voice quality is good.',
            'You sound confident.','Your pacing is good.','Your pauses are natural.']:
            data=feedback();data['feedback']=claim
            with self.assertRaises(ValueError):parse(data,TRANSCRIPT)
        data=feedback();data['criteria_reviews'][0]['evidence_from_student_answer']='Student never said this.'
        with self.assertRaises(ValueError):parse(data,TRANSCRIPT)
    async def test_malformed_verifier_no_result(self):
        with self.assertRaises(RuntimeError):await self.run_feedback([feedback(),{'candidate_index':0}])
    async def test_invented_errors_unsupported_facts_and_unrelated_examples_fail(self):
        cases=[]
        invented=feedback();invented['criteria_reviews'][1].update(issue='The plural verb is wrong.',
            evidence_from_student_answer='Plants use sunlight',correction='Plants uses sunlight',
            explanation='Use uses for plural plants.',improved_example='Plants uses sunlight in their leaves.')
        cases.append((invented,'corrections_real','INVENTED_ERROR'))
        unsupported=feedback();unsupported['feedback']='The material says plants need exactly seven hours of sunlight.'
        cases.append((unsupported,'source_claims_supported','UNSUPPORTED_FACT'))
        unrelated=feedback();unrelated['improved_version']='My favorite holiday is a trip to the beach.'
        cases.append((unrelated,'improved_answer_relevant','IRRELEVANT_EXAMPLE'))
        for data,check,reason in cases:
            fake,call=client([data,decision('feedback',check,reason),data,decision('feedback',check,reason)])
            with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(ValueError):
                await evaluate_speaking(TASK['question'],TRANSCRIPT,'B1',source.prepare(TASK,SOURCE,'B1'))
            self.assertEqual(call.await_count,4)
    async def test_legacy_evidence_explicitly_unavailable(self):
        fake,call=client([feedback(),decision('feedback')])
        with patch('app.services.openai_service._get_client',return_value=fake):await evaluate_speaking(TASK['question'],TRANSCRIPT,'B1')
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertIsNone(payload['trusted_source'])
        self.assertIn('source facts cannot be asserted',call.await_args_list[1].kwargs['messages'][0]['content'])
    async def test_provider_error_safe_and_no_hidden_retry(self):
        create=AsyncMock(side_effect=RuntimeError('private transcript credential'))
        with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
            with self.assertRaises(RuntimeError) as error:await evaluate_speaking(TASK['question'],TRANSCRIPT,'B1')
        self.assertNotIn('private',str(error.exception));self.assertEqual(create.await_count,1)


class RouteTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.addCleanup(app.dependency_overrides.clear)
        self.client=TestClient(app);self.addCleanup(self.client.close)
    def test_generation_atomic_snapshot_cefr_and_private_public_recovery(self):
        from app.routes import ai as route
        from app.services import openai_service as provider
        self.assertIs(route.generate_exercise,provider.generate_exercise)
        from test_phase16_security import MATERIAL,SESSION,ACTIVE
        from generation_test_support import safe_rpc
        saved=[]
        def rpc(name,params):
            if name=='recover_generated_practice':return saved[0] if saved else None
            result=safe_rpc(name,params);saved.append(result);return result
        fake,call=client([EVIDENCE_TASK,decision()])
        with (patch('app.routes.ai.require_material_access'),patch('app.routes.ai.supabase_get_one',side_effect=lambda table,*a,**k:
            {'id':MATERIAL,'file_url':'private.pdf'} if table=='materials' else {**ACTIVE,'cefr_level':'B1'}),
            patch('app.routes.ai.load_recent_context',return_value=([],[])),legacy_generation_route(),patch('app.routes.ai.extract_from_private_storage',return_value=NS(text=SOURCE)),
            patch('app.routes.ai.generation_rpc',side_effect=rpc) as persist,patch('app.services.openai_service._get_client',return_value=fake)):
            body={'action_id':SESSION,'material_id':MATERIAL,'level':'C1','skill':'speaking'}
            first=self.client.post('/api/ai/exercise',json=body)
            second=self.client.post('/api/ai/exercise',json=body)
        self.assertEqual(first.status_code,200,first.text);self.assertEqual(second.json(),first.json());self.assertEqual(call.await_count,2)
        self.assertEqual(first.json()['level'],'B1');self.assertEqual(first.json()['instruction'],TASK['instruction'])
        self.assertNotIn('source_quote',first.text);self.assertNotIn(source.PREFIX,first.text)
        self.assertIn(source.PREFIX,persist.call_args_list[1].args[1]['p_instruction'])
        self.assertEqual(len(persist.call_args_list[1].args[1]['p_questions']),1)
    def test_evaluation_uses_saved_source_receipt_and_no_browser_metadata(self):
        from test_phase16_security import USER,SESSION,ACTIVE,MATERIAL
        from speaking_test_support import established,RECEIPT
        from evaluation_singleflight_test_support import EvaluationRpcFixture
        row=established({'id':SESSION,'student_id':USER,'material_id':MATERIAL,'skill':'speaking','cefr_level_at_session':'B1','score':None},TRANSCRIPT)
        evidence=source.prepare(TASK,SOURCE,'B1')
        def read(table,*a,**k):return {'question_text':TASK['question']} if table=='exercise_questions' else copy.deepcopy(row)
        def commit(**kwargs):row.update(copy.deepcopy(kwargs['data']));return copy.deepcopy(row)
        fake,call=client([feedback(),decision('feedback')])
        with (patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=read),
            patch('app.routes.evaluate.load_speaking_source',return_value=evidence) as load,
            patch('app.services.evaluation_singleflight.rpc',side_effect=EvaluationRpcFixture()) as rpc,
            patch('app.routes.evaluate.supabase_update_one',side_effect=commit),patch('app.services.openai_service._get_client',return_value=fake)):
            body={'session_id':SESSION,'transcription_receipt':RECEIPT,'answers':{'source':'forged','level':'C2','score':100}}
            first=self.client.post('/api/ai/evaluate',json=body);second=self.client.post('/api/ai/evaluate',json=body)
        self.assertEqual(first.status_code,200,first.text);self.assertEqual(second.json(),first.json())
        self.assertEqual(call.await_count,2);self.assertEqual(load.call_count,1)
        self.assertEqual([c.args[0] for c in rpc.call_args_list],[
            'claim_practice_evaluation','touch_practice_evaluation','touch_practice_evaluation','complete_claimed_evaluation'])
        payload=json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertEqual(payload['trusted_source'],evidence);self.assertEqual(payload['transcript'],TRANSCRIPT)
        self.assertNotIn('forged',json.dumps(payload));self.assertNotIn(source.PREFIX,first.text)
    def test_wrong_owner_fails_before_source_and_provider(self):
        from test_phase16_security import USER,OTHER,SESSION,ACTIVE
        from speaking_test_support import established,RECEIPT
        row=established({'id':SESSION,'student_id':OTHER,'skill':'speaking','score':None},TRANSCRIPT)
        with (patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.evaluate.supabase_get_one',return_value=row),
            patch('app.routes.evaluate.load_speaking_source') as load,patch('app.services.openai_service._get_client') as provider):
            result=self.client.post('/api/ai/evaluate',json={'session_id':SESSION,'transcription_receipt':RECEIPT})
        self.assertEqual(result.status_code,403);load.assert_not_called();provider.assert_not_called()
    def test_malformed_source_prevents_evaluation_write(self):
        from test_phase16_security import USER,SESSION,ACTIVE
        from speaking_test_support import established,RECEIPT
        row=established({'id':SESSION,'student_id':USER,'skill':'speaking','score':None,'cefr_level_at_session':'B1'},TRANSCRIPT)
        with (patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda table,*a,**k: {'question_text':TASK['question']} if table=='exercise_questions' else row),
            patch('app.routes.evaluate.load_speaking_source',side_effect=ValueError('Saved Speaking evidence is unavailable.')),
            patch('app.routes.evaluate.supabase_update_one') as write,patch('app.services.openai_service._get_client') as provider):
            result=self.client.post('/api/ai/evaluate',json={'session_id':SESSION,'transcription_receipt':RECEIPT})
        self.assertEqual(result.status_code,422);write.assert_not_called();provider.assert_not_called()


class PreservationTests(unittest.TestCase):
    def test_s3_actual_unrelated_files_frozen(self):
        root=Path(__file__).resolve().parents[2]
        baseline=json.loads((root/'docs/speaking-s3-baseline.json').read_text(encoding='utf-8-sig'))
        allowed={'backend/app/routes/ai.py','backend/app/routes/evaluate.py','backend/app/services/openai_service.py','backend/app/services/learning_review.py'}
        for name,digest in baseline['files'].items():
            normalized=name.replace('\\','/')
            from speaking_s4_test_support import before_s4
            if normalized not in allowed and '__pycache__' not in normalized:self.assertEqual(hashlib.sha256(before_s4(normalized,(root/name).read_bytes())).hexdigest().upper(),digest,name)
    def test_shared_functions_only_speaking_dispatch_changed(self):
        from speaking_s3_test_support import original
        root=Path(__file__).resolve().parents[2]
        def functions(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        from writing_diag_test_support import without_writing_diag
        path='backend/app/services/openai_service.py';old=functions(original(path).decode('utf-8'));new=functions(without_writing_diag(path,(root/path).read_bytes()).decode('utf-8'))
        for name in old:
            if name not in {'generate_exercise','evaluate_speaking'}:self.assertEqual(old[name],new[name],name)
        from generalization_remediation_test_support import before_remediation
        raw=before_remediation(path,(root/path).read_bytes()).decode().replace('\r\n','\n')
        raw=raw.replace("    if skill == 'speaking':\n        from app.services.speaking_generation import generate\n        return await generate(material_text,level,recent_questions or [],recent_scores or [])\n",'')
        self.assertEqual(functions(raw)['generate_exercise'],old['generate_exercise'])
        raw=raw.replace('async def evaluate_speaking(question: str, transcript: str, level: str, source: dict | None = None)',
            'async def evaluate_speaking(question: str, transcript: str, level: str)')
        raw=raw.replace('    from app.services.speaking_feedback import evaluate\n    result = await evaluate(question, transcript, level, source)',
            '    result = await _evaluate_productive(question, transcript, level, True)')
        self.assertEqual(functions(raw)['evaluate_speaking'],old['evaluate_speaking'])
    def test_routes_and_review_only_add_speaking_source_boundaries(self):
        from speaking_s3_test_support import original
        root=Path(__file__).resolve().parents[2]
        transforms={
            'backend/app/routes/ai.py':[
                ('from app.services.speaking_source import encode as encode_speaking_source, public_response\n',''),
                ('ExerciseResponse(**public_response(existing))','ExerciseResponse(**existing)'),
                ('ExerciseResponse(**public_response(saved))','ExerciseResponse(**saved)'),
                ("        instruction = encode_speaking_source(exercise.speaking_provenance) if body.skill == 'speaking' else exercise.instruction\n",''),
                ("'p_instruction': instruction","'p_instruction': exercise.instruction")],
            'backend/app/routes/evaluate.py':[
                ('from app.services.speaking_source import load as load_speaking_source\n',''),
                ('            source = load_speaking_source(session_row, question_text, level)\n',''),
                ('                source=source,\n','')],
            'backend/app/services/learning_review.py':[
                ('speaking: bool, *, semantic_speaking=False','speaking: bool'),
                ("if row['issue'] and not (speaking and semantic_speaking):","if row['issue']:"),
                ('if improved and not (speaking and semantic_speaking):','if improved:')],
        }
        for name,edits in transforms.items():
            from speaking_s4_test_support import before_s4
            raw=before_s4(name,(root/name).read_bytes()).decode('utf-8').replace('\r\n','\n')
            for before,after in edits:
                self.assertIn(before,raw);raw=raw.replace(before,after)
            self.assertEqual(ast.dump(ast.parse(raw),include_attributes=False),ast.dump(ast.parse(original(name).decode('utf-8')),include_attributes=False),name)

if __name__=='__main__':unittest.main()
