"""Synthetic multi-region Teacher materials; no real provider or database."""
import json
import unittest
from unittest.mock import patch
from app.core import generation_diagnostics as diag
from app.services import speaking_source as source,speaking_task as task,speaking_generation as generation
import test_speaking_s5_diagnostics as fixtures
from test_speaking_s3 import client,decision
from test_speaking_anchor_compaction import sentence

NARRATIVE='Amira studies in the library after class and prepares her assignments in the evening. She visits her family on weekends and plays badminton with friends.'
DIALOGUE='Lina: I usually prepare breakfast before class and review my lecture notes.\nOwen: I sometimes skip breakfast, but I would like to plan my mornings better.'
PRACTICE='Describe your typical weekday from morning to night and explain your choices.\nCompare your study routine with a friend and discuss one useful habit.'
GRAMMAR='I usually review my notes after class and prepare for the next lesson. We sometimes study together in the library and share our ideas.'
MATERIAL='Reading\n'+NARRATIVE+'\n\nListening Dialogue\n'+DIALOGUE+'\n\nSpeaking Practice\n'+PRACTICE+'\n\nGrammar\nAdverbs of Frequency\n'+GRAMMAR
PERSONAL={'question':'Describe your typical weekday and explain one habit you would improve.',
 'instruction':'Give reasons and an example from your own experience.','evidence_id':'E1',
 'expected_response_context':'Weekday activities and useful habits.','task_mode':'PERSONAL_DESCRIPTION',
 'context_requirement':'SELF_CONTAINED','context_evidence_ids':[]}


class SourceSelectionTests(unittest.TestCase):
    def test_material_candidates_cover_multiple_communicative_regions_exactly(self):
        candidates=source.source_candidates(MATERIAL)
        self.assertEqual({row['kind'] for row in candidates},{'NARRATIVE','DIALOGUE','SPEAKING_PRACTICE','GRAMMAR_COMMUNICATIVE'})
        for row in candidates:self.assertIn(row['text'],MATERIAL)
    def test_bounded_history_changes_source_preference_without_randomness(self):
        history=[];kinds=[]
        for question in ['Describe your typical weekday from morning to night.',
            'What advice would you give Owen about skipping breakfast?',
            "Compare Amira's weekday studies and weekend activities."]:
            selected,kind=source.select_speaking_source(MATERIAL,history)
            self.assertEqual((selected,kind),source.select_speaking_source(MATERIAL,history))
            kinds.append(kind);history.insert(0,question)
        self.assertEqual(kinds,['SPEAKING_PRACTICE','DIALOGUE','NARRATIVE'])
    def test_repeated_named_narrative_history_does_not_pin_material(self):
        _,kind=source.select_speaking_source(MATERIAL,["Explain Amira's library and weekend routine."]*40)
        self.assertNotEqual(kind,'NARRATIVE')
    def test_single_useful_source_remains_available_despite_history(self):
        selected,kind=source.select_speaking_source(NARRATIVE,["Compare Amira's routines."]*40)
        self.assertEqual(selected,NARRATIVE)
    def test_communicative_vocab_examples_accepted_raw_rule_and_reference_tables_excluded(self):
        good='Vocabulary\n'+GRAMMAR
        self.assertEqual(source.select_speaking_source(good,[])[1],'VOCABULARY_COMMUNICATIVE')
        for bad in ['Grammar\nThe third-person singular takes a suffix and uses different verb forms.',
            'Vocabulary\nRoutine: A repeated activity.\nSchedule: A plan for the day.',
            'Teacher note: Describe the private model answer and explain its meaning.',
            'Answer key: The correct solution is hidden from the learner.']:
            with self.assertRaises(ValueError):source.select_speaking_source(bad,[])
    def test_headers_artifacts_and_non_english_never_become_evidence(self):
        material='Page 4\nCopyright for testing only.\nhttps://private.invalid/file\n'+MATERIAL+'\nTeacher note about an expected response that must not be exposed.'
        for row in source.source_candidates(material):
            for bad in ['Copyright','https://','Teacher note','Page 4']:self.assertNotIn(bad,row['text'])
        with self.assertRaises(ValueError):source.select_speaking_source('Saya belajar dengan mereka untuk ujian dan kami membaca buku setiap hari.',[])
    def test_pdf_line_wraps_and_crlf_preserve_exact_regions(self):
        material=MATERIAL.replace('\n','\r\n')
        for row in source.source_candidates(material):self.assertIn(row['text'],material)
        self.assertGreaterEqual(len(source.source_candidates(material)),4)
    def test_candidates_and_history_are_finite(self):
        material=('Reading\n'+NARRATIVE+'\n\n')*500
        rows=source.source_candidates(material)
        self.assertLessEqual(len(rows),64);self.assertTrue(all(len(row['text'])<=4000 for row in rows))
        forty=['Explain Amira\'s weekday.']*40
        self.assertEqual(source.select_speaking_source(MATERIAL,forty),source.select_speaking_source(MATERIAL,forty+['SECRET_EXTRA_HISTORY']*500))
    def test_material_after_old_generic_window_is_accessible_within_scan_bound(self):
        material=('Page 1\n'*2000)+'Speaking Practice\n'+PRACTICE
        self.assertGreater(len(material),12000)
        self.assertEqual(source.select_speaking_source(material,[])[0],PRACTICE)


class CompletenessTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self,data,text,outputs=None):
        return await fixtures.DiagnosticTests().run_case(outputs or [data,decision()],material=text)
    async def test_incomplete_weekday_weekend_task_must_semantically_reject(self):
        text='Amira prepares breakfast before class and studies in the library each weekday. She reviews her assignments in the evening before going to sleep. On weekends she visits her family and plays badminton with friends.'
        data=PERSONAL|{'question':"How do Amira's weekends differ from weekdays? Explain both sides.",
            'task_mode':'CONTEXT_PERSONAL_COMPARISON','context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1']}
        negative=decision(failed='visible_context_sufficient',reason='UNANSWERABLE')
        alternative=data|{'evidence_id':'E2','context_evidence_ids':['E2']}
        outcome,trace,call=await self.run_case(data,text,[data,negative,alternative,negative])
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
        payload=json.loads(call.await_args_list[1].kwargs['messages'][1]['content'])
        self.assertNotIn('weekends',payload['student_view']['speaking_context'].lower())
        policy=call.await_args_list[1].kwargs['messages'][0]['content']
        for phrase in ['EVERY source-specific requirement','weekday-versus-weekend','MUST be false','private expected response']:
            self.assertIn(phrase,policy)
        self.assertEqual(trace.data['speaking']['semantic_rejection_count'],2)
    async def test_visible_weekday_weekend_complete_range_can_pass(self):
        text=NARRATIVE
        data=PERSONAL|{'question':"Compare Amira's weekday activities and weekends.",'task_mode':'CONTEXT_PERSONAL_COMPARISON',
            'context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1','E2']}
        outcome,trace,call=await self.run_case(data,text)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,2)
        self.assertEqual(outcome[1]['speaking_provenance']['public_context'],text)
        self.assertTrue(trace.data['attempts'][0]['speaking']['required_anchor_coverage_valid'])
    async def test_broad_required_range_rejects_then_narrow_complete_alternative_persists(self):
        units=[sentence(1,650),sentence(2,650),
            'Amira studies in the library each weekday and prepares assignments in the evening.',
            'On weekends she visits her family and plays badminton with friends.']
        text=' '.join(units)
        broad=PERSONAL|{'question':'Explain morning, study, evening and weekend activities and compare them.',
            'task_mode':'CONTEXT_PERSONAL_COMPARISON','context_requirement':'CONTEXT_GROUNDED',
            'evidence_id':'E3','context_evidence_ids':['E1','E3','E4']}
        narrow=broad|{'question':"Compare Amira's weekday and weekend activities.",'context_evidence_ids':['E3','E4']}
        outcome,trace,call=await self.run_case(broad,text,[broad,narrow,decision()])
        self.assertEqual(outcome[0],'accepted');self.assertEqual(call.await_count,3)
        self.assertEqual(trace.data['attempts'][0]['speaking']['rejection_category'],'CONTEXT_TOO_LONG')
        self.assertFalse(trace.data['attempts'][0]['speaking']['context_compaction_attempted'])
        self.assertEqual(outcome[1]['speaking_provenance']['public_context'],' '.join(units[2:]))
        self.assertIn('NARROW_SOURCE_REQUIREMENT',call.await_args_list[1].kwargs['messages'][-1]['content'])
        with patch('test_speaking_s5_diagnostics.SOURCE',text):
            response,snapshots,calls,persist=fixtures.HttpDiagnosticTests().run_http([broad,narrow,decision()])
        self.assertEqual(response.status_code,200);self.assertEqual(calls.await_count,3);self.assertEqual(persist,2)
    async def test_general_personal_task_has_no_context_card(self):
        outcome,trace,call=await self.run_case(PERSONAL,MATERIAL)
        self.assertEqual(outcome[0],'accepted');saved=outcome[1]['speaking_provenance']
        self.assertEqual(saved['context_requirement'],'SELF_CONTAINED');self.assertIsNone(saved['public_context'])
        response=source.public_response({'skill':'speaking','level':'B1','question':PERSONAL['question'],'instruction':source.encode(saved)})
        self.assertNotIn('speaking_context',response)
        prompt=call.await_args_list[0].kwargs['messages'][0]['content']
        for phrase in ['one main question','closely related follow-up','never drop selected anchors','grammar-rule recall']:
            self.assertIn(phrase,prompt)
    async def test_dialogue_based_task_uses_complete_intentional_context(self):
        data=PERSONAL|{'question':'What advice would you give Owen in this conversation?',
            'task_mode':'DIALOGUE_RESPONSE','context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1','E2']}
        outcome,_,call=await self.run_case(data,DIALOGUE)
        self.assertEqual(outcome[0],'accepted');self.assertEqual(outcome[1]['speaking_provenance']['public_context'],DIALOGUE)
    async def test_bad_verifier_breadth_decision_remains_mandatory(self):
        data=PERSONAL|{'question':'Describe many distant facts and every part of this material.'}
        negative=decision(failed='speaking_suitable',reason='NOT_PRODUCTIVE')
        outcome,trace,call=await self.run_case(data,MATERIAL,[data,negative]*2)
        # Explicit unseen-material dependency now fails locally on the thin
        # Speaking instruction source, before any semantic verifier is invoked.
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,2)
        self.assertEqual(trace.data['speaking']['verifier_call_count'],0)
        # Without that local dependency signal, the independent semantic breadth
        # verdict still rejects both candidates; no automatic acceptance by mode.
        data=data|{'question':'Describe many distant facts and every part of the topic.'}
        outcome,trace,call=await self.run_case(data,MATERIAL,[data,negative]*2)
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,4)
        self.assertEqual(trace.data['speaking']['semantic_rejection_count'],2)
    async def test_required_anchor_corrupt_offset_cannot_claim_coverage(self):
        catalog=source.evidence_catalog(NARRATIVE);catalog['E2']['start']=0
        data=PERSONAL|{'context_requirement':'CONTEXT_GROUNDED','context_evidence_ids':['E1','E2']}
        with patch.object(generation,'evidence_catalog',return_value=catalog):
            outcome,trace,call=await self.run_case(data,NARRATIVE,[data,data])
        self.assertEqual(outcome[0],'ValueError');self.assertEqual(call.await_count,2)
        self.assertEqual(trace.data['speaking']['verifier_call_count'],0)
        self.assertEqual(trace.data['attempts'][0]['speaking']['rejection_category'],'CONTEXT_CONSTRUCTION_FAILED')
    async def test_source_and_hint_diagnostics_never_publish_private_text(self):
        data=PERSONAL|{'expected_response_context':'PRIVATE_EXPECTED_VALUE'}
        _,trace,_=await self.run_case(data,MATERIAL)
        token=diag._current.set(trace)
        try:
            diag.speaking_observe('source_choice',kind='PRIVATE_SOURCE',count=9999,history_count=9999,source=MATERIAL)
            diag.speaking_observe('alternative_hint',hint='PRIVATE_HINT',question='PRIVATE_QUESTION')
        finally:diag._current.reset(token)
        safe=json.dumps(trace.data)
        for value in ['PRIVATE_',NARRATIVE,DIALOGUE,PRACTICE]:self.assertNotIn(value,safe)

if __name__=='__main__':unittest.main()
