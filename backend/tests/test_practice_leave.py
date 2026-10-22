from final_stabilization_test_support import historical_inventory
from writing_diag_test_support import historical_writing_file
from outbound_test_support import without_outbound
"""Synthetic lifecycle transitions and source capability; no live services."""
import copy
import json
import unittest
from unittest.mock import patch
from app.services import speaking_lifecycle as life, speaking_state as stt
from app.services import speaking_source as source, speaking_viability as viability
import test_speaking_lifecycle as fixtures
from test_speaking_material_variety import NARRATIVE,DIALOGUE,GRAMMAR,PERSONAL
from test_speaking_s3 import decision
import test_speaking_s5_diagnostics as diagnostic


class LeaveLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.LifecycleTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
    def fresh(self):
        return self.f.fixture.client.post('/api/ai/speaking/start-new/'+fixtures.MATERIAL,
            json={'action_id':fixtures.ACTION,'fresh':True})
    def leave(self):
        return self.f.fixture.client.post('/api/ai/speaking/abandon/'+fixtures.SESSION)
    def test_fresh_without_pending_read_retires_legacy_and_preserves_stt(self):
        old=copy.deepcopy(self.f.rows[0]['answers'])
        with patch('app.routes.speaking_pending.pending_speaking',side_effect=AssertionError('No recovery')):
            self.assertEqual(self.fresh().status_code,200)
        self.assertTrue(life.abandoned(self.f.rows[0]));self.assertIsNone(self.f.rows[0]['score'])
        self.assertEqual(self.f.rows[0]['answers'][stt.KEY],old[stt.KEY])
        self.f.fixture.provider.assert_not_called()
    def test_generated_legacy_cleanup(self):
        self.f.rows[0].update(answers={},writing_text=None)
        self.assertEqual(self.fresh().status_code,200);self.assertTrue(life.abandoned(self.f.rows[0]))
    def test_explicit_leave_retires_current_without_score_or_provider(self):
        self.assertEqual(self.leave().status_code,200)
        self.assertTrue(life.abandoned(self.f.rows[0]));self.assertIsNone(self.f.rows[0]['score'])
        self.f.fixture.provider.assert_not_called()
    def test_double_leave_idempotent(self):
        self.assertEqual(self.leave().status_code,200);self.assertEqual(self.leave().status_code,200)
        self.assertEqual(len(self.f.writes),1)
    def test_completed_leave_is_rejected_and_untouched(self):
        self.f.rows[0]['score']=0
        self.assertEqual(self.leave().status_code,409);self.assertFalse(self.f.writes)
    def test_failed_leave_cas_cannot_succeed(self):
        with patch.object(life,'supabase_update_one',return_value=None):self.assertEqual(self.leave().status_code,409)
        self.assertFalse(life.abandoned(self.f.rows[0]))
    def test_ambiguous_leave_does_not_authorize_success(self):
        with patch.object(life,'supabase_update_one',side_effect=RuntimeError('PRIVATE')):
            response=self.leave()
        self.assertEqual(response.status_code,502);self.assertNotIn('PRIVATE',response.text)
    def test_multiple_stale_rows_retired_foreign_and_completed_untouched(self):
        self.f.rows.extend([dict(copy.deepcopy(self.f.rows[0]),id=fixtures.SECOND,created_at='2026-10-13'),
            dict(copy.deepcopy(self.f.rows[0]),id=fixtures.THIRD,score=70),
            dict(copy.deepcopy(self.f.rows[0]),id=fixtures.OTHER,student_id=fixtures.OTHER)])
        self.assertEqual(self.fresh().status_code,200)
        self.assertTrue(all(life.abandoned(r) for r in self.f.rows[:2]))
        self.assertTrue(all(not life.abandoned(r) for r in self.f.rows[2:]))
    def test_fresh_retry_after_retirement_canonical_and_no_new_writes(self):
        first=self.fresh();second=self.fresh()
        self.assertEqual(first.json(),second.json());self.assertEqual(len(self.f.writes),1)
    def test_used_action_cannot_point_at_foreign_context(self):
        original=self.f.select
        def select(table,params):
            return [{'owner_id':fixtures.OTHER,'material_id':fixtures.MATERIAL,'skill':'speaking'}] if table=='practice_generation_actions' else original(table,params)
        with patch.object(life,'supabase_select',side_effect=select):self.assertEqual(self.fresh().status_code,409)
        self.assertFalse(self.f.writes)

    def test_foreign_leave_rejected_before_writes(self):
        self.f.rows[0]['student_id']=fixtures.OTHER
        self.assertEqual(self.leave().status_code,404);self.assertFalse(self.f.writes)
    def test_teacher_leave_rejected(self):
        self.f.fixture.profile['role']='teacher'
        self.assertEqual(self.leave().status_code,403);self.assertFalse(self.f.writes)
    def test_material_access_denial_preserved(self):
        from fastapi import HTTPException
        self.f.fixture.access.side_effect=HTTPException(403,'Access denied.')
        self.assertEqual(self.leave().status_code,403);self.assertFalse(self.f.writes)
    def test_wrong_session_returned_by_read_cannot_retire_another_owned_row(self):
        from fastapi import HTTPException
        row=copy.deepcopy(self.f.rows[0]);row['id']=fixtures.OTHER
        with patch.object(life,'supabase_get_one',return_value=row),self.assertRaises(HTTPException):
            life.retire(fixtures.USER,fixtures.MATERIAL,fixtures.SESSION,fixtures.ACTION)
        self.assertFalse(self.f.writes)


THIN='Describe your typical weekday from morning to night and explain one habit.'
class ViabilityTests(unittest.TestCase):
    def modes(self,text):return viability.compatible_modes(text,source.evidence_catalog(text,observe=False))
    def test_thin_instruction_accepts_self_task_not_factual_comparison(self):
        modes=self.modes(THIN)
        self.assertIn('PERSONAL_DESCRIPTION',modes)
        self.assertNotIn('CONTEXT_PERSONAL_COMPARISON',modes);self.assertNotIn('SCENARIO_ROLEPLAY',modes)
    def test_short_independent_activity_remains_eligible(self):
        text='Describe your typical weekday.'
        self.assertEqual(source.select_speaking_source('Speaking Practice\n'+text,[])[0],text)
    def test_rich_dialogue_supports_response_and_roleplay(self):
        for mode in ['DIALOGUE_RESPONSE','SCENARIO_ROLEPLAY']:self.assertIn(mode,self.modes(DIALOGUE))
    def test_rich_narrative_supports_factual_forms(self):
        for mode in ['CONTEXT_EXPLANATION','CONTEXT_PERSONAL_COMPARISON','ORAL_SUMMARY']:self.assertIn(mode,self.modes(NARRATIVE))
    def test_one_fact_never_assumed_sufficient_for_context_comparison(self):
        catalog=source.evidence_catalog(THIN,observe=False)
        self.assertFalse(viability.compatible('CONTEXT_PERSONAL_COMPARISON','CONTEXT_GROUNDED',THIN,catalog))
    def test_viability_overrides_novelty_and_priority_for_requested_mode(self):
        material='Speaking Practice\n'+THIN+'\n\nReading\n'+NARRATIVE
        selected,kind=source.select_speaking_source(material,['Explain the narrative routine.']*40,'CONTEXT_PERSONAL_COMPARISON')
        self.assertEqual(selected,NARRATIVE);self.assertEqual(kind,'NARRATIVE')
    def test_grammar_vocab_productive_compatible_rule_recall_excluded(self):
        for heading in ['Grammar','Vocabulary']:
            selected,_=source.select_speaking_source(heading+'\n'+GRAMMAR,[])
            self.assertIn('PERSONAL_DESCRIPTION',self.modes(selected))
        with self.assertRaises(ValueError):source.select_speaking_source('Grammar\nExplain the third-person singular suffix rule.',[])


class GenerationTests(unittest.IsolatedAsyncioTestCase):
    async def case(self,outputs,material=THIN):
        return await diagnostic.DiagnosticTests().run_case(outputs,material=material)
    async def test_single_thin_source_personal_task_succeeds_with_verifier(self):
        outcome,trace,call=await self.case([PERSONAL,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
        packet=json.loads(call.await_args_list[0].kwargs['messages'][1]['content'])
        self.assertFalse(packet['context_grounded_allowed']);self.assertNotIn('CONTEXT_PERSONAL_COMPARISON',packet['allowed_modes'])
    async def test_incompatible_candidate_rejected_before_verifier_then_simple_task(self):
        bad=PERSONAL|{'task_mode':'CONTEXT_PERSONAL_COMPARISON','context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1']}
        outcome,trace,call=await self.case([bad,PERSONAL,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,3)
        self.assertIn('USE_SIMPLER_SELF_CONTAINED_TASK',call.await_args_list[1].kwargs['messages'][-1]['content'])
    async def test_unanswerable_switches_source_with_fixed_hint_at_most_two_pairs(self):
        material='Speaking Practice\n'+THIN+'\n\nReading\n'+NARRATIVE
        negative=decision(failed='visible_context_sufficient',reason='UNANSWERABLE')
        outcome,trace,call=await self.case([PERSONAL,negative,PERSONAL,decision()],material)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,4)
        second=call.await_args_list[2].kwargs['messages']
        self.assertEqual(json.loads(second[1]['content'])['source'],NARRATIVE)
        self.assertIn('USE_RICHER_SOURCE_REGION',second[-1]['content'])
        self.assertNotIn(PERSONAL['question'],second[-1]['content'])
    async def test_both_semantic_rejected_fail_closed_no_third_attempt(self):
        negative=decision(failed='visible_context_sufficient',reason='UNANSWERABLE')
        alternative=PERSONAL|{'task_mode':'PERSONAL_REFLECTION','question':'Reflect on a daily habit you would improve and explain why.'}
        outcome,trace,call=await self.case([PERSONAL,negative,alternative,negative])
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
    async def test_no_viable_source_zero_provider_setup(self):
        with patch('app.services.openai_service._get_client',side_effect=AssertionError('No provider setup')):
            from app.services.speaking_generation import generate
            with self.assertRaises(ValueError):await generate('Answer key: secret.', 'B1',[],[])


class PreservationTests(unittest.TestCase):
    def test_exact_production_allowlist_and_frozen_other_skills(self):
        import hashlib
        from pathlib import Path
        root=Path(__file__).resolve().parents[2]
        baseline=json.loads((root/'docs/practice-leave-baseline.json').read_text(encoding='utf-8'))
        allowed=set(json.loads((root/'docs/practice-leave-allowlist.json').read_text(encoding='utf-8')))
        allowed.add('backend/app/core/outbound_transport_diagnostics.py')
        current={p.relative_to(root).as_posix():hashlib.sha256(without_outbound(p.relative_to(root).as_posix(),p.read_bytes())).hexdigest()
            for part in ['backend/app','frontend/src','supabase'] for p in (root/part).rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and historical_writing_file(p)}
        current=historical_inventory(current,baseline)
        changed={name for name in baseline if current.get(name)!=baseline[name]}|set(current).difference(baseline)
        self.assertFalse(changed-allowed,sorted(changed-allowed))
        self.assertTrue(all(current.get(name)==digest for name,digest in baseline.items() if name not in allowed))
