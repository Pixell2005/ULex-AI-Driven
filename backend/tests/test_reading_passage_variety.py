"""Invented content and mocked DB/provider only; no live calls."""
import asyncio
import ast
from collections import OrderedDict
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import AsyncMock, patch
import uuid
from app.core import generation_diagnostics as diag
from app.services import reading_variety as variety
from app.services.reading_suitability import Window
from app.services.openai_service import generate_exercise

A = ('Mira: I wake early because the garden needs attention before school.\n'
     'Noah: I carry a small green basket containing my tools and gloves.\n'
     'Mira: The neighbors usually meet beside the old stone fountain.\n'
     'Noah: We plant yellow flowers along the shaded path every morning.\n'
     'Mira: Rain helps the young plants grow during the warmer months.\n'
     'Noah: After finishing our work, we enjoy breakfast near the gate.\n'
     'Mira: I leave at eight to catch the bus outside the library.\n'
     'Noah: My sister joins us on Fridays and brings fresh fruit.')
B = ('Mira: My alarm rings at sunrise, so I prepare for an early visit to the park.\n'
     'Noah: A canvas backpack holds my equipment, lunch and a clean towel.\n'
     'Mira: Our friends gather under the large oak next to the entrance.\n'
     'Noah: Watering the seedlings first helps them survive the afternoon heat.\n'
     'Mira: Later, I sweep the steps and arrange wooden chairs for our guests.\n'
     'Noah: We eat sandwiches and discuss the schedule for the following week.\n'
     'Mira: At nine, a tram takes me across town to my lessons.\n'
     'Noah: On weekends, my brother visits with homemade snacks for everybody.')
TASK = 'Writing Practice\nWrite a paragraph about your day.\nSelf-Check\nDid I use correct grammar?'
SOURCE = A + '\n\nReading Text Two\n' + B + '\n\n' + TASK

class VarietyTests(unittest.TestCase):
    def setUp(self):
        self.cache = patch.object(variety, '_snapshots', OrderedDict()); self.cache.start(); self.addCleanup(self.cache.stop)
    def choose(self, history=(), action='new', text=SOURCE):
        return variety.choose_passage(text, 'B1', 'owner', 'material', action, list(history))
    def test_exact_whitespace_only_fingerprint_and_meaningful_words(self):
        self.assertEqual(variety.fingerprint('A calm\n morning.'), variety.fingerprint(' A  calm morning. '))
        self.assertNotEqual(variety.fingerprint('A calm morning.'), variety.fingerprint('A busy morning.'))
        self.assertTrue(variety.match_history(A, [A]).exact)
    def test_shifted_near_duplicate_and_contained_suffix(self):
        words=A.split(); shifted=' '.join(words[6:])+' An extra nearby detail.'
        self.assertEqual(variety.match_history(shifted,[A]).tier,2)
        self.assertEqual(variety.match_history(' '.join(words[12:]),[A]).bucket,'HIGH_OVERLAP_REUSE')
    def test_same_topic_characters_different_vocabulary_allowed(self):
        self.assertLess(variety.match_history(B,[A]).tier,2)
        choice=self.choose([A])
        self.assertIn(choice.passage.text,B); self.assertFalse(choice.metadata['selected_passage_reused'])
    def test_moderate_overlap_allowed(self):
        original=' '.join(f'word{i}' for i in range(100))
        changed=' '.join(f'word{i}' for i in range(40,100))+' '+' '.join(f'fresh{i}' for i in range(40))
        match=variety.match_history(changed,[original]);self.assertEqual(match.bucket,'MODERATE_OVERLAP');self.assertEqual(match.tier,1)
    def test_expansion_with_new_content_is_not_rejected_as_containment(self):
        old=' '.join(f'old{i}' for i in range(60))
        extended=old+' '+' '.join(f'new{i}' for i in range(40))
        self.assertEqual(variety.match_history(extended,[old]).bucket,'MODERATE_OVERLAP')
        self.assertEqual(variety.match_history(old,[extended]).bucket,'HIGH_OVERLAP_REUSE')
    def test_fresh_suitable_preferred_on_new_action(self):
        first=self.choose(action='first'); second=self.choose([first.passage.text],action='second')
        self.assertNotEqual(first.passage.text,second.passage.text)
        self.assertEqual(second.metadata['selection_reason'],'FRESH_SUITABLE_CONTENT')
        self.assertEqual(second.metadata['blueprint_support_bucket'],'STRONG')
    def test_only_suitable_content_reused_never_task(self):
        first=self.choose(text=A+'\n'+TASK)
        repeated=self.choose([first.passage.text], text=A+'\n'+TASK)
        self.assertTrue(repeated.metadata['selected_passage_reused'])
        self.assertEqual(repeated.metadata['selection_reason'],'ONLY_SUITABLE_CONTENT_REUSED')
        self.assertNotIn('Writing Practice',repeated.passage.text)
    def test_quality_outweighs_freshness(self):
        text=A+'\n'+B; second_start=len(A)+1
        windows=[Window(0,len(A),95,1,0,'DIALOGUE','STRONG'),Window(second_start,len(text),80,1,0,'DIALOGUE','STRONG')]
        with patch.object(variety,'candidate_windows',return_value=(windows,2,{},{})):
            result=self.choose([A],text=text)
        self.assertEqual(result.passage.text,A);self.assertTrue(result.metadata['selected_passage_reused'])
    def test_blueprint_support_precedes_novelty_within_quality_band(self):
        text=A+'\n'+B; start=len(A)+1
        windows=[Window(0,len(A),90,1,0,'DIALOGUE','STRONG'),Window(start,len(text),91,1,0,'DIALOGUE','LIMITED')]
        with patch.object(variety,'candidate_windows',return_value=(windows,2,{},{})):
            result=self.choose([A],text=text)
        self.assertEqual(result.passage.text,A)
    def test_snapshot_same_action_history_changes_and_new_action(self):
        loader=unittest.mock.Mock(return_value=[])
        first=variety.select_for_action(SOURCE,'B1','owner','material','first',loader)
        loader.return_value=[first.passage.text]
        retry=variety.select_for_action(SOURCE,'B1','owner','material','first',loader)
        self.assertIs(first,retry);self.assertEqual(loader.call_count,1)
        new=variety.select_for_action(SOURCE,'B1','owner','material','new',loader)
        self.assertNotEqual(first.passage.text,new.passage.text);self.assertEqual(loader.call_count,2)
    def test_concurrent_same_action_uses_first_snapshot_without_holding_network_lock(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        barrier=Barrier(2)
        def run(history):
            def load():barrier.wait(timeout=3);return history
            return variety.select_for_action(SOURCE,'B1','owner','material','race',load)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures=[executor.submit(run,history) for history in ([],[A])]
            results=[future.result(timeout=5) for future in futures]
        self.assertIs(results[0],results[1])

    def test_snapshot_bound_and_source_validity(self):
        loader=lambda:[]
        variety.select_for_action(SOURCE,'B1','owner','material','old',loader)
        with self.assertRaises(RuntimeError):variety.select_for_action(SOURCE+' changed','B1','owner','material','old',loader)
        with patch.object(variety,'SNAPSHOT_LIMIT',2):
            for action in ('two','three'):variety.select_for_action(SOURCE,'B1','owner','material',action,loader)
            self.assertEqual(len(variety._snapshots),2)
            self.assertNotIn(('owner','material','B1','old'),variety._snapshots)
    def test_history_query_bounded_completed_owned_material_and_question_zero(self):
        ids=[str(uuid.UUID(int=i+1)) for i in range(8)]
        sessions=[{'id':sid,'created_at':'fixture'} for sid in ids]
        rows=[{'session_id':sid,'reading_passage':f'Passage {i}'} for i,sid in reversed(list(enumerate(ids)))]
        with patch.object(variety,'supabase_select',side_effect=[sessions,rows]) as query:
            values=variety.load_recent_passages('owner','material')
        self.assertEqual(values,[f'Passage {i}' for i in range(8)])
        params=query.call_args_list[0].args[1]
        self.assertEqual(params['score'],'not.is.null');self.assertEqual(params['skill'],'eq.reading')
        self.assertEqual(params['student_id'],'eq.owner');self.assertEqual(params['material_id'],'eq.material')
        self.assertEqual(params['limit'],'8');self.assertEqual(params['order'],'created_at.desc,id.desc')
        question_params=query.call_args_list[1].args[1]
        self.assertEqual(question_params['question_index'],'eq.0');self.assertEqual(question_params['limit'],'8')
        self.assertNotIn('correct_index',question_params['select'])
    def test_failed_unfinished_absent_and_no_completed_history_no_question_read(self):
        with patch.object(variety,'supabase_select',return_value=[]) as query:
            self.assertEqual(variety.load_recent_passages('owner','material'),[])
        self.assertEqual(query.call_count,1);self.assertEqual(query.call_args.args[1]['score'],'not.is.null')
    def test_missing_legacy_passage_and_outside_session_not_used(self):
        sid=str(uuid.UUID(int=1))
        with patch.object(variety,'supabase_select',side_effect=[[{'id':sid}], [{'session_id':sid,'reading_passage':None},{'session_id':'other','reading_passage':'Outside'}]]):
            self.assertEqual(variety.load_recent_passages('owner','material'),[])
    def test_history_bounded_in_ranker_and_older_reuse_less_penalized(self):
        self.assertEqual(variety.match_history(A,[B]*8+[A]).tier,0)
        self.assertLess(variety.match_history(A,[B,A]).penalty,variety.match_history(A,[A,B]).penalty)
    def test_no_suitable_windows_fail_without_provider(self):
        with self.assertRaises(ValueError) as error:self.choose(text=TASK)
        self.assertEqual(error.exception.diagnostic_category,'READING_PASSAGE_NOT_SUITABLE')
    def test_long_unpunctuated_source_still_has_bounded_exact_passage(self):
        source='ordinary words ' * 300 + '.'
        choice=self.choose(text=source)
        self.assertLessEqual(len(choice.passage.text),3000)
        self.assertEqual(choice.passage.text,choice.source[choice.passage.start:choice.passage.end])
    def test_generation_and_topup_use_same_selected_passage_with_three_call_budget(self):
        from generation_test_support import semantic_transport
        from test_reading_server_passage import local_output
        from test_phase16f1_generation import SOURCE as source, completion
        choice=self.choose(text=source)
        create=semantic_transport(AsyncMock(side_effect=[completion(local_output([0,1])),completion(local_output([2,3,4]))]))
        with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))), patch('app.services.reading_passage.select_reading_passage',side_effect=AssertionError('Do not reselect')):
            result=asyncio.run(generate_exercise(choice.source,'B1','reading',reading_selection=choice.passage))
        self.assertEqual(result.passage,choice.passage.text);self.assertEqual(len(result.questions),5)
        self.assertEqual(create.await_count,3)
        for call in create.call_args_list[:2]:
            payload=json.loads(call.kwargs['messages'][1]['content'])
            self.assertEqual(payload['authoritative_passage'],choice.passage.text)
    def test_diagnostics_no_private_or_arbitrary_strings_and_retry_metadata(self):
        trace=diag.Trace();token=diag._current.set(trace)
        try:
            choice=variety.select_for_action(SOURCE,'B1','owner','material','diag',lambda:[A])
            diag.passage_variety(**choice.metadata,passage_text='PRIVATE_CANARY')
            self.assertNotIn('PRIVATE_CANARY',json.dumps(trace.data));self.assertNotIn(A,json.dumps(trace.data))
            self.assertEqual(trace.data['passage_variety']['recent_passage_count'],1)
            diag.passage_variety(selection_reason='PRIVATE_CANARY',recent_passage_count=999)
            self.assertNotIn('PRIVATE_CANARY',json.dumps(trace.data));self.assertEqual(trace.data['passage_variety']['recent_passage_count'],8)
        finally:diag._current.reset(token)
    def test_preserved_scorer_verifier_contracts_ui_persistence_and_all_other_generation_functions(self):
        root=Path(__file__).resolve().parents[2]; baseline=json.loads((root/'docs/reading-passage-variety-baseline.json').read_text())
        changed={'backend/app/routes/ai.py','backend/app/services/openai_service.py','backend/app/core/generation_diagnostics.py','backend/app/services/reading_semantics.py','backend/app/services/exercise_design.py','backend/app/core/verifier_diagnostics.py'}
        changed.add('backend/app/services/reading_suitability.py') # Authorized structural boundary cleanup.
        for name,digest in baseline['hashes'].items():
            if name not in changed:
                data = (root/name).read_bytes()
                from speaking_test_support import before_speaking_s1
                data = before_speaking_s1(name,data)
                if name == 'frontend/src/pages/student/Exercise.tsx':
                    from generation_test_support import before_listening_l3_frontend
                    data = before_listening_l3_frontend(data)
                self.assertEqual(hashlib.sha256(data).hexdigest(),digest,name)
        for name in ['backend/app/services/openai_service.py']:
            for node in ast.parse((root/name).read_text()).body:
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name!='generate_exercise':
                    from generation_test_support import without_listening_dispatch
                    node = without_listening_dispatch(node)
                    self.assertEqual(hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest(),baseline['functions'][name][node.name],node.name)

class VarietyRouteTests(unittest.TestCase):
    def setUp(self):
        from contextlib import ExitStack
        from fastapi.testclient import TestClient
        from app.main import app
        from app.core.auth import get_current_user
        from test_phase16_security import IDENTITY, ACTIVE, MATERIAL, SESSION
        from generation_test_support import safe_rpc
        self.app=app; app.dependency_overrides[get_current_user]=lambda:IDENTITY
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(variety,'_snapshots',OrderedDict()))
        self.access=self.stack.enter_context(patch('app.routes.ai.require_material_access'))
        self.stack.enter_context(patch('app.routes.ai.supabase_get_one',side_effect=lambda *a,**k:
            {'id':MATERIAL,'file_url':'private.pdf'} if k.get('table')=='materials' else {**ACTIVE,'cefr_level':'B1'}))
        self.stack.enter_context(patch('app.routes.ai.load_recent_context',return_value=([],[])))
        self.history=self.stack.enter_context(patch('app.routes.ai.load_recent_passages',return_value=[]))
        self.pdf=self.stack.enter_context(patch('app.routes.ai.extract_from_private_storage',return_value=NS(text=SOURCE)))
        self.selected=[];self.fail_once=False;self.saved={}
        async def generate(**kwargs):
            selection=kwargs['reading_selection'];self.selected.append(selection.text)
            if self.fail_once:self.fail_once=False;raise RuntimeError('Synthetic provider failure')
            from generation_test_support import attach_review
            return attach_review(NS(instruction='Read',passage=selection.text,questions=[NS(question=f'Fixture question {i}',options=['A','B','C','D'],correct_index=0) for i in range(5)]))
        self.generate=self.stack.enter_context(patch('app.routes.ai.generate_exercise',side_effect=generate))
        def rpc(name,params):
            if name=='recover_generated_practice':return self.saved.get(params['p_action'])
            result=safe_rpc(name,params);self.saved[params['p_action']]=result;return result
        self.rpc=self.stack.enter_context(patch('app.routes.ai.generation_rpc',side_effect=rpc))
        self.body={'action_id':SESSION,'material_id':MATERIAL,'skill':'reading','level':'B1'}
        self.client=TestClient(app)
    def tearDown(self):self.client.close();self.app.dependency_overrides.clear()
    def test_failed_retry_keeps_passage_new_action_fresh_and_commit_recovery_skips_ai(self):
        self.fail_once=True
        first=self.client.post('/api/ai/exercise',json=self.body);self.assertEqual(first.status_code,502)
        self.assertEqual(self.saved,{})
        self.history.return_value=[self.selected[0]]
        second=self.client.post('/api/ai/exercise',json=self.body);self.assertEqual(second.status_code,200)
        self.assertEqual(self.selected[0],self.selected[1]);self.assertEqual(self.history.call_count,1)
        self.assertEqual(second.json()['passage'],self.selected[0]);self.assertNotIn('correct_index',second.text)
        recover=self.client.post('/api/ai/exercise',json=self.body);self.assertEqual(recover.json(),second.json())
        self.assertEqual(self.generate.call_count,2);self.assertEqual(self.pdf.call_count,2)
        fresh=self.client.post('/api/ai/exercise',json={**self.body,'action_id':str(uuid.uuid4())})
        self.assertEqual(fresh.status_code,200);self.assertNotEqual(fresh.json()['passage'],second.json()['passage'])
        self.assertLess(variety.match_history(fresh.json()['passage'],[second.json()['passage']]).tier,2)
    def test_authorization_precedes_passage_history_and_selection(self):
        from fastapi import HTTPException
        self.access.side_effect=HTTPException(403,'Unavailable')
        result=self.client.post('/api/ai/exercise',json=self.body)
        self.assertEqual(result.status_code,403);self.history.assert_not_called();self.pdf.assert_not_called();self.generate.assert_not_called()
    def test_history_read_failure_has_no_provider_call_or_persistence(self):
        self.history.side_effect=RuntimeError('Synthetic read failure')
        result=self.client.post('/api/ai/exercise',json=self.body)
        self.assertEqual(result.status_code,502);self.generate.assert_not_called();self.assertEqual(self.saved,{})


if __name__=='__main__':unittest.main()
