from outbound_test_support import without_outbound
"""Synthetic student-view, persistence and material-boundary regressions."""
import asyncio
import copy
import json
import subprocess
import unittest
from unittest.mock import patch
from app.services import speaking_source as source,speaking_task as task,speaking_generation as generation,speaking_semantics as semantic
from speaking_visible_test_support import ROOT,FILES,TASK_DIAGNOSTIC_FILES,preservation_baseline
from test_speaking_s3 import client,decision

MATERIAL=('Maria wakes up at 6:30 every weekday morning. She studies her lessons in the afternoon after class. '
    'She completes her homework in the evening before bed. Maria visits her family on weekends and rests at home.')
PROMPT='Compare Maria\'s weekday and weekend routines.'
DATA={'question':PROMPT,'instruction':'Explain the differences in your own words.','evidence_id':'E1',
    'expected_response_context':'Weekday study and weekend family routines.','task_mode':'CONTEXT_PERSONAL_COMPARISON',
    'context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1','E2','E3']}


class SourceTests(unittest.TestCase):
    def test_exact_context_roundtrip_projection_and_private_boundaries(self):
        saved=task.prepare(DATA,MATERIAL,'B1',source.evidence_catalog(MATERIAL))
        self.assertEqual(saved['public_context'],MATERIAL);self.assertEqual(saved['version'],2)
        encoded=source.encode(saved);self.assertEqual(source.decode(encoded,PROMPT,'B1'),saved)
        public=source.public_response({'skill':'speaking','question':PROMPT,'level':'B1','instruction':encoded})
        self.assertEqual(public['speaking_context'],{'text':MATERIAL});self.assertEqual(public['instruction'],DATA['instruction'])
        for key in ['expected_response_context','quote_start','task_mode','evidence_id',source.PREFIX]:self.assertNotIn(key,json.dumps(public))
        grading=task.grading_source(saved);self.assertEqual(grading['student_visible_context'],MATERIAL)
        self.assertNotIn('expected_response_context',grading);self.assertNotIn('quote',grading)
    def test_named_dependency_gets_exact_canonical_visible_context(self):
        bad={**DATA,'task_mode':'PERSONAL_DESCRIPTION','context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}
        saved=task.prepare(bad,MATERIAL,'B1',source.evidence_catalog(MATERIAL))
        self.assertEqual(saved['context_requirement'],'CONTEXT_GROUNDED');self.assertEqual(saved['task_mode'],'PERSONAL_DESCRIPTION')
        self.assertIn(saved['public_context'],MATERIAL);self.assertIn(source.evidence_catalog(MATERIAL)['E1']['quote'],saved['public_context'])
    def test_personal_and_context_modes(self):
        for mode in ['PERSONAL_DESCRIPTION','PERSONAL_REFLECTION','OPINION','SCENARIO_ROLEPLAY','PROBLEM_SOLVING']:
            data={**DATA,'question':'Describe your own morning routine and explain one useful habit.','task_mode':mode,'context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}
            saved=task.prepare(data,MATERIAL,'B1',source.evidence_catalog(MATERIAL))
            self.assertIsNone(saved['public_context']);self.assertIsNone(task.grading_source(saved)['student_visible_context'])
            self.assertNotIn('speaking_context',source.public_response({'skill':'speaking','question':data['question'],'level':'B1','instruction':source.encode(saved)}))
    def test_pronoun_context_introduces_antecedent_without_rewriting(self):
        data={**DATA,'question':'Explain how Maria studies in the afternoon.','task_mode':'CONTEXT_EXPLANATION','evidence_id':'E1','context_evidence_ids':['E1']}
        saved=task.prepare(data,MATERIAL,'B1',source.evidence_catalog(MATERIAL))
        self.assertTrue(saved['public_context'].startswith('Maria wakes'));self.assertTrue(saved['public_context'].endswith('after class.'))
        self.assertIn(saved['public_context'],MATERIAL)
    def test_no_fuzzy_ids_out_of_order_or_provider_authored_context(self):
        for change in [{'context_evidence_ids':['E3','E1']},{'context_evidence_ids':['e1']},{'public_context':'Invented facts.'},
            {'task_mode':'RANDOM_TOPIC'},{'context_evidence_ids':[]}]:
            with self.assertRaises(ValueError):task.prepare({**DATA,**change},MATERIAL,'B1',source.evidence_catalog(MATERIAL))
    def test_context_does_not_include_teacher_only_model_answer(self):
        material='Maria wakes early and prepares for class.\nModel answer: Maria is a perfect student with excellent habits.'
        catalog=source.evidence_catalog(material)
        saved=task.prepare({**DATA,'context_evidence_ids':list(catalog)},material,'B1',catalog)
        self.assertNotIn('Model answer',saved['public_context'])
    def test_legacy_v1_still_roundtrips_and_unrelated_projection_unchanged(self):
        from test_speaking_s3 import SOURCE,TASK
        legacy=source.prepare(TASK,SOURCE,'B1');self.assertEqual(source.decode(source.encode(legacy),TASK['question'],'B1'),legacy)
        self.assertEqual(source.public_response({'skill':'reading','instruction':'Original'}),{'skill':'reading','instruction':'Original'})
    def test_complete_dialogue_can_need_more_than_800_but_stays_bounded(self):
        material='Maria: '+('I would like to discuss the daily routine with you. '*9).strip()+'\nJohn: '+('We can discuss useful daily habits and explain our choices. '*9).strip()
        self.assertTrue(800<len(material)<=1200)
        data={**DATA,'question':'How would you respond to Maria in this conversation?','task_mode':'DIALOGUE_RESPONSE','context_evidence_ids':['E1','E2']}
        saved=task.prepare(data,material,'B1',source.evidence_catalog(material));self.assertEqual(saved['public_context'],material)
    def test_saved_owner_review_exact_context_and_no_regeneration(self):
        from app.services.speaking_saved_review import context
        saved=task.prepare(DATA,MATERIAL,'B1',source.evidence_catalog(MATERIAL))
        from test_phase16_security import SESSION,USER
        row={'id':SESSION,'student_id':USER,'cefr_level_at_session':'B1'}
        action={'owner_id':USER,'session_id':SESSION,'skill':'speaking','cefr_level':'B1','safe_response':
            {'skill':'speaking','session_id':SESSION,'level':'B1','question':PROMPT,'instruction':source.encode(saved)}}
        def read(table,*args):return {'question_text':PROMPT} if table=='exercise_questions' else action
        with patch('app.services.openai_service._get_client') as provider:
            self.assertEqual(context(row,read=read)['text'],MATERIAL);self.assertEqual(context(row,read=read)['text'],MATERIAL);provider.assert_not_called()
        action['owner_id']='wrong';self.assertNotIn('text',context(row,read=read))
    def test_loaded_evaluation_only_uses_saved_visible_stimulus(self):
        from test_phase16_security import SESSION,USER
        saved=task.prepare(DATA,MATERIAL,'B1',source.evidence_catalog(MATERIAL))
        action={'owner_id':USER,'session_id':SESSION,'skill':'speaking','cefr_level':'B1','safe_response':
            {'skill':'speaking','session_id':SESSION,'level':'B1','question':PROMPT,'instruction':source.encode(saved)}}
        with patch('app.services.speaking_source.supabase_select',return_value=[action]):
            self.assertEqual(source.load({'id':SESSION,'student_id':USER},PROMPT,'B1'),task.grading_source(saved))


class SemanticTests(unittest.IsolatedAsyncioTestCase):
    async def test_maria_missing_weekend_named_intro_pronoun_missing_fact_and_answer_leak_rejected(self):
        # These are synthetic semantic negative verdicts, not claims of a live
        # model understanding. Each rejects on the new mandatory visibility gate.
        for label,question,ids in [('missing_weekend',PROMPT,['E1','E2']),('missing_fact','Explain where Maria travels each summer.',['E1']),
            ('missing_person','Explain how John studies each evening.',['E1']),('pronoun','Explain why he left the village.',['E1']),
            ('model_answer','Explain the supplied model answer.',['E1'])]:
            candidate={**DATA,'question':question,'context_evidence_ids':ids}
            alternative=candidate|{'evidence_id':'E2','context_evidence_ids':['E2']}
            fake,call=client([candidate,decision(failed='visible_context_sufficient',reason='UNANSWERABLE'),
                              alternative,decision(failed='visible_context_sufficient',reason='UNANSWERABLE')])
            with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(ValueError):await generation.generate(MATERIAL,'B1',[],[])
            self.assertEqual(call.await_count,4)
    async def test_sufficient_maria_comparison_has_student_view_and_cefr(self):
        fake,call=client([DATA,decision()])
        with patch('app.services.openai_service._get_client',return_value=fake):saved=await generation.generate(MATERIAL,'B1',[],[])
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertEqual(payload['student_view']['context'],MATERIAL);self.assertEqual(payload['level'],'B1')
        self.assertEqual(saved.speaking_provenance['public_context'],MATERIAL);self.assertEqual(call.await_count,2)
    async def test_topic_drift_fails_existing_material_grounding_gate(self):
        bad={**DATA,'question':'Describe your favorite tourist destination.','task_mode':'PERSONAL_DESCRIPTION','context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}
        fake,call=client([bad,decision(failed='task_grounded',reason='UNGROUNDED')]*2)
        with patch('app.services.openai_service._get_client',return_value=fake),self.assertRaises(ValueError):await generation.generate(MATERIAL,'B1',[],[])
        self.assertEqual(call.await_count,4)
    async def test_mode_variety_preferred_but_valid_limited_material_fallback(self):
        first={**DATA,'question':'Describe your own morning routine before class.','task_mode':'PERSONAL_DESCRIPTION','context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}
        alternative={**first,'question':'Which morning habit do you think is most useful? Explain why.','task_mode':'OPINION'}
        for second,expected in [(alternative,alternative['question']),({**first,'question':'Describe your own daily activities before lessons.'},first['question'])]:
            fake,call=client([first,decision(),second,decision()])
            with patch('app.services.openai_service._get_client',return_value=fake):result=await generation.generate(MATERIAL,'B1',['Describe your routine as a student.'],[])
            if second is alternative:self.assertEqual(result.question,expected)
            self.assertEqual(call.await_count,4)
        self.assertGreater(task.variety_cost(first['question'],'PERSONAL_DESCRIPTION',['Describe your routine.']),task.variety_cost(alternative['question'],'OPINION',['Describe your routine.']))
    async def test_dialogue_exact_visible_stimulus(self):
        material='Maria: I would like to order some soup, please.\nJohn: You can choose vegetable soup or chicken soup.'
        data={**DATA,'question':'How would you respond to Maria as a waiter?','task_mode':'DIALOGUE_RESPONSE','context_evidence_ids':['E1','E2']}
        saved=task.prepare(data,material,'B1',source.evidence_catalog(material));self.assertEqual(saved['public_context'],material)


class PreservationTests(unittest.TestCase):
    def test_all_other_tracked_production_files_frozen(self):
        from writing_targeted_test_support import historical_tracked_paths
        paths=historical_tracked_paths(ROOT)
        for name in paths:
            if name in FILES or name in TASK_DIAGNOSTIC_FILES:continue
            raw=subprocess.check_output(['git','show',preservation_baseline(name)+':'+name],cwd=ROOT);current=without_outbound(name,(ROOT/name).read_bytes())
            if raw.startswith(b'version https://git-lfs.github.com/spec/v1'):
                import hashlib
                self.assertIn(hashlib.sha256(current).hexdigest().encode(),raw)
            else:self.assertEqual(raw.replace(b'\r\n',b'\n'),current.replace(b'\r\n',b'\n'),name)
        self.assertEqual(len(semantic.TASK_CHECKS),10);self.assertEqual(semantic.TASK_CHECKS[-1],'visible_context_sufficient')


if __name__=='__main__':unittest.main()
