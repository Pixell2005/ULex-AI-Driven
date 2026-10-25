"""Synthetic pre/post controls and explicitly unresolved semantic observations.

All IO uses the existing offline mock boundaries. No lexical test here is
represented as proof of general English relevance or factual entailment.
"""
import copy
import json
import unittest
from unittest.mock import patch
from app.services import openai_service as service, writing_development as dev
from app.services import learning_review as review
from app.services.writing_source import require_writing_content
from app.services.writing_policy import POLICY, word_count, bind_task, instruction
from app.services.exercise_design import LEVELS
from generalization_fixtures import DOMAINS, writing_case
from test_generalization_writing_v2 import fake

METADATA = ['Page 1', 'Title: An English Workbook\nAuthor: Synthetic Author\nPage 2\nPublisher: Example Press',
            'File name: lesson.pdf\nFile size: 12000 bytes\nPublication date: 2025\nISBN: 1234567890',
            'Title page\n© 2025 Synthetic Press\nAll rights reserved\nhttps://example.invalid', ' \n\ufeff\n', '12\n3 / 9']
MEANINGFUL = ['I read.', 'She runs', 'Open the box.', 'A: Hello!\nB: Good morning!',
              'Grammar\nShe walks. They walk.', '- Open the lid\n- Check the contents',
              'Time | Activity\n09:00 | Study\n10:00 | Review',
              'Vocabulary\nGarden: a place for growing plants.', 'Café visits help the group learn.',
              'Title: Procedures\nAuthor: Synthetic Author\n1. Open the box.']


class SourceTests(unittest.IsolatedAsyncioTestCase):
    async def test_metadata_never_constructs_provider_for_any_level(self):
        for level in LEVELS:
            for source in METADATA:
                with self.subTest(level=level,source_case=METADATA.index(source)):
                    with patch.object(service,'_get_client') as setup:
                        with self.assertRaises(ValueError):await service.generate_exercise(source,level,'writing')
                    setup.assert_not_called()

    async def test_short_and_structured_content_preserved_exactly(self):
        for source in MEANINGFUL + [d['source'] for d in DOMAINS.values()]:
            require_writing_content(source)
            packet={'question':'Describe an idea from this lesson using your own information.',
                    'instruction':'Write a response.', 'source_quote':source}
            client,call=fake(packet)
            with patch.object(service,'_get_client',return_value=client):
                result=await service.generate_exercise(source,'A2','writing')
            self.assertEqual(call.await_count,1)
            self.assertEqual(result.instruction,instruction('A2'))
            self.assertIn(source,json.loads(call.await_args.kwargs['messages'][1]['content'])['source_material'])

    async def test_content_beyond_sent_prefix_cannot_rescue_metadata(self):
        with patch.object(service,'_get_client') as setup:
            with self.assertRaises(ValueError):await service.generate_exercise('Page 1\n'+' '*12000+'I read.','B1','writing')
        setup.assert_not_called()

    def test_route_metadata_rejection_never_persists(self):
        import test_generation_diagnostics as harness
        from test_phase16_security import SESSION,MATERIAL
        response,_,create,rpc=harness.DiagnosticTests().route(
            text=METADATA[1],body={'action_id':SESSION,'material_id':MATERIAL,'skill':'writing','level':'B1'})
        self.assertEqual(response.status_code,422)
        create.assert_not_awaited()
        self.assertEqual([call.args[0] for call in rpc.call_args_list],['recover_generated_practice'])


class GuidanceTests(unittest.TestCase):
    def test_all_five_focuses_have_six_distinct_guides_from_level_contract(self):
        self.assertEqual(set(LEVELS),set(POLICY['recommended']))
        for kind in dev.DEVELOPMENT:
            self.assertEqual(set(dev.LEVEL_GUIDANCE[kind]),set(LEVELS))
            self.assertEqual(len(set(dev.LEVEL_GUIDANCE[kind].values())),6)

    def test_old_v2_guidance_remains_readable_without_rewriting(self):
        for domain in DOMAINS:
            for focus in dev.DEVELOPMENT:
                question,answer,data=writing_case(domain,'DEVELOPMENTAL_FEEDBACK',focus)
                old=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)
                frozen=json.dumps(old,sort_keys=True)
                self.assertEqual(next(r for r in old['criteria_reviews'] if r['development_kind']==focus)['guidance'],dev.DEVELOPMENT[focus][2])
                self.assertIsNotNone(review.stored_review(old))
                self.assertEqual(json.dumps(old,sort_keys=True),frozen)

    def test_saved_guidance_pair_cannot_be_fabricated_or_mixed(self):
        question,answer,data=writing_case('environment','DEVELOPMENTAL_FEEDBACK','IDEA_DEVELOPMENT')
        saved=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question,writing_level='C2')
        for field in ('guidance','explanation','practice_tip','issue'):
            bad=copy.deepcopy(saved);bad['criteria_reviews'][0][field]='You traveled to Paris.'
            self.assertIsNone(review.stored_review(bad))
        saved['criteria_reviews'][0]['explanation']=dev.guidance_for('IDEA_DEVELOPMENT','A1')
        self.assertIsNone(review.stored_review(saved))


class PolicyTests(unittest.IsolatedAsyncioTestCase):
    def test_exact_approved_targets_and_no_mandatory_maximum(self):
        self.assertEqual(POLICY['recommended'],dict(A1=[20,40],A2=[40,70],B1=[80,120],B2=[140,190],C1=[220,260],C2=[260,320]))
        self.assertEqual(POLICY['minimum_submit'],20)
        for level in LEVELS:
            result=bind_task({'question':'Describe your own study experiences.','instruction':'Write exactly 500 words.'},level)
            self.assertEqual(result['instruction'],instruction(level))
            self.assertNotIn('500',result['instruction'])

    def test_word_counter_boundaries_whitespace_unicode_and_punctuation(self):
        cases=[('',0),(' \t\r\n',0),("don't re-enter café 東京 — !",6),
               ('one\u00a0two\ufeffthree\u2003four\u2028five',5),('one\u0085two',1)]
        for text,count in cases:self.assertEqual(word_count(text),count)
        for count in (19,20,21,40,70,80,120,140,190,220,260,320,321,600):
            self.assertEqual(word_count(' '.join(['word']*count)),count)

    async def test_task_embedded_numeric_and_written_counts_reject_with_same_budget(self):
        source=DOMAINS['daily_routines']['source']
        for question in ('Write 100–120 words about your day.','Use five hundred words to describe your day.',
                         'Describe your day in 20 words.','Write 80 to 120 words.'):
            client,call=fake(dict(question=question,instruction='Write.',source_quote=source))
            with patch.object(service,'_get_client',return_value=client):
                with self.assertRaises(ValueError):await service.generate_exercise(source,'B1','writing')
            self.assertEqual(call.await_count,3)

    def test_submit_minimum_and_advisory_boundaries_use_authorized_route(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import SESSION,USER,IDENTITY,ACTIVE
        from unittest.mock import AsyncMock
        previous=dict(app.dependency_overrides)
        app.dependency_overrides[get_current_user]=lambda:IDENTITY
        try:
            with TestClient(app) as client,patch('app.services.writing_task.load',return_value=None):
                for level in LEVELS:
                    for count in (19,20,POLICY['recommended'][level][0]-1,POLICY['recommended'][level][1]+1,600):
                        row=dict(id=SESSION,student_id=USER,skill='writing',score=None,cefr_level_at_session=level,writing_text=None)
                        def commit_row(*,table,filters,data):
                            self.assertEqual(table,'practice_sessions')
                            if filters!={'id':row['id'],'student_id':row['student_id'],'score':None} or row['score'] is not None:
                                return None
                            row.update(copy.deepcopy(data))
                            return copy.deepcopy(row)
                        pending=copy.deepcopy(row)
                        for invalid_filter in ({'id':'wrong-session','student_id':USER,'score':None},
                                               {'id':SESSION,'student_id':'wrong-owner','score':None},
                                               {'id':SESSION,'student_id':USER,'score':70}):
                            self.assertIsNone(commit_row(table='practice_sessions',filters=invalid_filter,data={'score':99}))
                            self.assertEqual(row,pending)
                        evaluator=AsyncMock(return_value=service.EvaluationResult(70,'Review the response.',[],[],{c:70 for c in review.CRITERIA}))
                        answer=' '.join(['word']*count)
                        with patch('app.core.authorization.supabase_get_one',return_value=ACTIVE),patch('app.routes.evaluate.supabase_get_one',side_effect=lambda *a,**k:copy.deepcopy(row)),\
                             patch('app.routes.evaluate.supabase_select',return_value=[{'question_text':'Describe your study activities.'}]),\
                             patch('app.routes.evaluate.evaluate_writing',evaluator),patch('app.routes.evaluate.supabase_update_one',side_effect=commit_row) as update:
                            response=client.post('/api/ai/evaluate',json={'session_id':SESSION,'answer':answer})
                        with self.subTest(level=level,count=count):
                            self.assertEqual(response.status_code,422 if count<20 else 200)
                            self.assertEqual(evaluator.await_count,0 if count<20 else 1)
                            self.assertEqual(update.call_count,0 if count<20 else 1)
                            if count>=20:
                                self.assertEqual(evaluator.call_args.kwargs['level'],level)
                                self.assertEqual(response.json()['score'],70)
                                self.assertEqual(row['writing_text'],answer.strip());self.assertEqual(row['score'],70)
                                self.assertEqual(row['score_breakdown'],{c:70 for c in review.CRITERIA})
                                winner=copy.deepcopy(row)
                                self.assertIsNone(commit_row(table='practice_sessions',filters={'id':SESSION,'student_id':USER,'score':None},data={'score':99,'writing_text':'different'}))
                                self.assertEqual(row,winner)
                            else:self.assertEqual(row,pending)
        finally:
            app.dependency_overrides.clear();app.dependency_overrides.update(previous)

    def test_completed_short_legacy_submission_is_recovered_without_re_evaluation(self):
        from app.routes.evaluate import _completed_response,EvaluateRequest
        from test_phase16_security import SESSION,USER,IDENTITY
        row=dict(id=SESSION,student_id=USER,skill='writing',score=70,writing_text='I study.',answers={})
        result=_completed_response(row,EvaluateRequest(session_id=SESSION,answer='I study.'),IDENTITY)
        self.assertEqual(result.score,70)


class RemainingSemanticObservations(unittest.TestCase):
    def test_unrelated_actual_answer_is_still_not_semantically_verified(self):
        for level in LEVELS:
            for domain in ('academic_subjects','procedures','environment'):
                question,_,data=writing_case(domain,'NO_ISSUE')
                answer='I play basketball with my friends. We enjoy the game and talk together after practice in our free time every week.'
                parsed=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question,writing_level=level)
                self.assertEqual(parsed['task_reference'],question)
                self.assertTrue(all(r['issue'] is None for r in parsed['criteria_reviews']))

    def test_free_prose_claims_have_no_entailment_contract(self):
        question,answer,data=writing_case('academic_subjects','NO_ISSUE')
        claim='You visited Paris with Maria and won a competition.'
        data['feedback']=claim;data['strengths']=[claim];data['improvements']=[claim]
        for field in ('what_was_good','explanation','practice_tip'):
            data['criteria_reviews'][0][field]=claim
        parsed=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)
        self.assertEqual(parsed['criteria_reviews'][0]['explanation'],claim)
        # This is a reproduced unresolved acceptance gap, never an approval.

    def test_local_operation_does_not_validate_every_free_prose_claim(self):
        question,answer,data=writing_case('daily_routines','LOCAL_CORRECTION')
        claim='You visited Paris with Maria and won a competition.'
        data['criteria_reviews'][1]['issue']=claim
        data['criteria_reviews'][1]['explanation']+=' '+claim
        parsed=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)
        self.assertEqual(parsed['criteria_reviews'][1]['issue'],claim)
        self.assertEqual(parsed['criteria_reviews'][1]['correction'],DOMAINS['daily_routines']['corrected'])

    def test_plain_text_task_omission_remains_a_semantic_gap(self):
        for level in LEVELS:
            for domain in ('academic_subjects','business_communication','environment'):
                _,answer,data=writing_case(domain,'NO_ISSUE')
                task='Compare two alternative plans, give a reason for each, and identify a limitation of both plans.'
                parsed=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=task,writing_level=level)
                self.assertTrue(all(r['issue'] is None for r in parsed['criteria_reviews']))


class PreservationTests(unittest.TestCase):
    def test_exact_current_raw_inventory_and_before_evidence(self):
        import hashlib
        from generalization_remediation_test_support import ROOT,EVIDENCE,before_remediation
        actual={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for part in ('backend/app','frontend/src','supabase') for p in (ROOT/part).rglob('*')
                if p.is_file() and '__pycache__' not in p.parts}
        expected=dict(EVIDENCE['baseline'])
        from four_skill_test_support import EVIDENCE as earlier
        expected.update({name:digest for name,digest in earlier['production'].items() if name.startswith('supabase/.temp/')})
        expected.update({name:item['new'] for name,item in EVIDENCE['changes'].items()})
        expected.update(EVIDENCE['added'])
        from writing_v3_test_support import EVIDENCE as v3
        expected.update({name:item['new'] for name,item in v3['changes'].items()});expected.update(v3['added'])
        self.assertEqual(actual,expected)
        for name,item in EVIDENCE['changes'].items():
            self.assertEqual(hashlib.sha256(before_remediation(name,(ROOT/name).read_bytes())).hexdigest(),EVIDENCE['baseline'][name])

    def test_unrelated_service_functions_and_pre_writing_ui_preserved(self):
        import ast
        from writing_v3_test_support import before_v3
        from generalization_remediation_test_support import ROOT,before_remediation
        for name,allowed in [('backend/app/services/openai_service.py',{'generate_exercise','_evaluate_productive'}),
                             ('backend/app/services/learning_review.py',{'parse_corrective_feedback'})]:
            raw=before_v3(name,(ROOT/name).read_bytes())
            functions=lambda data:{n.name:ast.dump(n) for n in ast.parse(data).body
                                   if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name not in allowed}
            self.assertEqual(functions(raw),functions(before_remediation(name,raw)))
        name='backend/app/services/openai_service.py';raw=before_v3(name,(ROOT/name).read_bytes())
        get=lambda data:next(n for n in ast.parse(data).body if isinstance(n,ast.AsyncFunctionDef) and n.name=='generate_exercise')
        current,previous=get(raw),get(before_remediation(name,raw))
        class StripWriting(ast.NodeTransformer):
            def visit_If(self,node):
                if (ast.dump(node.test)==ast.dump(ast.parse("skill == 'writing'",mode='eval').body)
                        and isinstance(node.body[0],ast.ImportFrom) and node.body[0].module in
                        ('app.services.writing_source','app.services.writing_policy')):
                    return None
                return self.generic_visit(node)
        self.assertEqual(ast.dump(StripWriting().visit(current)),ast.dump(previous))
        name='frontend/src/pages/student/Exercise.tsx';raw=before_v3(name,(ROOT/name).read_bytes())
        current=raw.decode().replace('\r\n','\n').replace('import { writingPolicy, writingWordCount } from "../../lib/writing-policy";\n','')
        previous=before_remediation(name,raw).decode().replace('\r\n','\n')
        boundary='  // ── WRITING ─'
        self.assertEqual(current.split(boundary)[0],previous.split(boundary)[0])


if __name__=='__main__':unittest.main()
