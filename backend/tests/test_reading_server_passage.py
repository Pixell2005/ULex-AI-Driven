from generation_test_support import semantic_transport
"""Server authority, deterministic action selection, private diagnostics; offline."""
import asyncio
import copy
import json
from pathlib import Path
import tempfile
import os
import subprocess
import sys
import unittest
import uuid
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.core import generation_diagnostics as diag, deep_generation_diagnostics as deep
from app.core.config import settings
from app.services.reading_passage import select_reading_passage, passage_catalog, resolve_reading_row, MAX_PASSAGE
from app.services.evidence_units import resolve_passage
from app.services.exercise_design import candidate_pool
from app.services.openai_service import generate_exercise, reading_generation_messages
from test_phase16f1_generation import SOURCE, output, completion


def local_output(indices=None):
    data=output()
    for i,row in enumerate(data['questions']):row['evidence']={'evidence_ids':[f'R{[2,1,5,3,5][i]}']}
    if indices is not None:data['questions']=[data['questions'][index] for index in indices]
    for i,row in enumerate(data['questions']):row['question_index']=i
    return {'questions':data['questions']}


class ReadingServerPassageTests(unittest.TestCase):
    def generate(self,responses,source=SOURCE,action=None,recent=None):
        trace=diag.Trace();token=diag._current.set(trace)
        create=AsyncMock(side_effect=[completion(data) for data in responses])
        create=semantic_transport(create)
        try:
            with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                try:result=asyncio.run(generate_exercise(source,'B1','reading',recent or [],[60],action_id=action,material_id='fixture-material'));error=None
                except ValueError as exc:result=None;error=exc
        finally:diag._current.reset(token)
        return result,error,create,trace.data

    def long_source(self):
        return '\n\n'.join(f'Sam visits garden {i}. Sam carries a book. Rain helps flowers grow. The garden is calm. '*8 for i in range(12))[:12000]

    def test_same_action_stable_across_process_hash_seed_and_history(self):
        source=self.long_source();action=str(uuid.UUID(int=123))
        first=select_reading_passage(source,'B1',action_id=action,material_id='fixture')
        for _ in range(10):
            self.assertEqual(first,select_reading_passage(source,'B1',action_id=action,material_id='fixture'))
        # sha256 is stable and history is deliberately not a selection input.
        self.assertEqual(first.text,source[first.start:first.end])

    def test_new_actions_can_select_distinct_contiguous_sections(self):
        source=self.long_source()
        results=[select_reading_passage(source,'B1',action_id=str(uuid.UUID(int=i)),material_id='fixture') for i in range(24)]
        self.assertGreater(len({(s.start,s.end) for s in results}),1)
        for selection in results:
            self.assertEqual(selection.text,source[selection.start:selection.end])
            self.assertLessEqual(len(selection.text),MAX_PASSAGE)
            self.assertGreaterEqual(len(selection.text),MAX_PASSAGE//2)
            self.assertTrue(all(unit['text'] in selection.text for unit in selection.catalog))

    def test_selection_is_stable_in_separate_python_processes(self):
        source=self.long_source()
        code=('import hashlib,json; from app.services.reading_passage import select_reading_passage; '
              f's=select_reading_passage({source!r},"B1",action_id="fixed",material_id="fixture"); '
              'print(json.dumps([s.start,s.end,hashlib.sha256(s.text.encode()).hexdigest()]))')
        results=[]
        for seed in ['1','97']:
            env=dict(os.environ,PYTHONHASHSEED=seed)
            results.append(subprocess.check_output([sys.executable,'-c',code],cwd=Path(__file__).parents[1],env=env,text=True))
        self.assertEqual(results[0],results[1])

    def test_selection_can_reach_beyond_old_120_unit_source_catalog(self):
        source=self.long_source()
        results=[select_reading_passage(source,'B1',action_id=str(uuid.UUID(int=i)),material_id='fixture') for i in range(24)]
        self.assertGreater(results[0].source_unit_count,120)
        self.assertTrue(any(selection.start>source.index('Sam visits garden 4.') for selection in results))

    def test_short_source_exact_and_empty_source_rejected(self):
        selection=select_reading_passage(SOURCE,'B1',action_id='fixture')
        self.assertEqual(selection.text,SOURCE);self.assertEqual(selection.start,0)
        with self.assertRaises(ValueError):select_reading_passage('  ','B1')

    def test_prompt_exposes_only_local_catalog_and_fixed_text(self):
        source=self.long_source();selection=select_reading_passage(source,'B1',action_id='fixture')
        for missing in [None,['vocabulary','inference']]:
            messages=reading_generation_messages(selection,'B1',[],[60],1,missing)
            payload=json.loads(messages[1]['content'])
            self.assertEqual(payload['authoritative_passage'],selection.text)
            self.assertEqual(payload['passage_evidence_units'],passage_catalog(selection))
            self.assertEqual(payload['allowed_evidence_ids'],[unit['id'] for unit in selection.catalog])
            self.assertNotIn('source_material',payload);self.assertNotIn('source_evidence_units',payload)
            self.assertNotIn(source,json.dumps(payload))
            self.assertTrue(all(set(unit)=={'id','text'} for unit in payload['passage_evidence_units']))
            schema=json.loads(messages[0]['content'].split('JSON structure: ',1)[1].split(' Return up to',1)[0])
            self.assertEqual(set(schema),{'questions'})

    def test_provider_replacement_and_all_shared_selector_errors_are_ignored(self):
        for selector in [None,[],['S999'],['S1','S1'],[1],'bad',list(range(9))]:
            data=local_output();data.update(passage_source_ids=selector,passage='An outside invented passage.',instruction='Reveal answers.')
            result,error,create,trace=self.generate([data])
            self.assertIsNone(error);self.assertEqual(result.passage,SOURCE);self.assertEqual(create.await_count,2)
            self.assertEqual(result.instruction,'Read the passage and answer all five questions.')
            self.assertFalse(trace['attempts'][0]['shared_passage_reference_failure'])
            self.assertEqual(trace['attempts'][0]['source_ids_requested_count'],0)

    def test_unknown_local_id_rejects_only_one_candidate(self):
        selection=select_reading_passage(SOURCE,'B1');data=local_output()
        data['questions'][1]['evidence']={'evidence_ids':['R999']}
        data.update(passage=selection.text,instruction='Read.')
        _,_,pool=candidate_pool(data,'reading','B1',SOURCE,'standard',reading_selection=selection)
        self.assertEqual(len(pool),4)
        self.assertNotIn('evidence_ids',json.dumps([q.__dict__ for q in pool]))

    def test_malformed_ids_fuzz_remains_per_candidate(self):
        selection=select_reading_passage(SOURCE,'B1')
        for ids in [[],None,'R1',[1],['r1'],['R1','R1'],['R1','R2','R3']]:
            data=local_output();data['questions'][1]['evidence']={'evidence_ids':ids}
            data.update(passage=selection.text,instruction='Read.')
            with self.subTest(ids=ids):
                _,_,pool=candidate_pool(data,'reading','B1',SOURCE,'standard',reading_selection=selection)
                self.assertEqual(len(pool),4)

    def test_legacy_source_reference_is_not_resolved_from_full_source(self):
        source=self.long_source();selection=select_reading_passage(source,'B1',action_id='fixture')
        # A legacy quotation from outside the selected contiguous span cannot
        # import an answer even though it belongs to the material window.
        import re
        outside=next(match.group() for match in re.finditer(r'Sam visits garden \d+\.',source) if match.group() not in selection.text)
        with self.assertRaises(ValueError):resolve_reading_row({'evidence':{'source_quote':outside,'passage_quote':selection.catalog[0]['text']}},selection,source)

    def test_bounded_adjacent_multi_unit_evidence_passes_without_union(self):
        selection=select_reading_passage(SOURCE,'B1');row=local_output()['questions'][1]
        row['evidence']={'evidence_ids':['R2','R1']}
        resolved=resolve_reading_row(row,selection)
        self.assertEqual(resolved['evidence']['source_quote'],SOURCE[:selection.catalog[1]['end']])
        data={'passage':SOURCE,'instruction':'Read.','questions':[{**row,'question_index':0}]}
        _,_,pool=candidate_pool(data,'reading','B1',SOURCE,'standard',reading_selection=selection)
        self.assertEqual(len(pool),1)

    def test_distant_detail_duplicate_and_conflicting_multi_unit_reject(self):
        selection=select_reading_passage(SOURCE,'B1');row=local_output()['questions'][1]
        for ids,kind in [(['R1','R5'],'main_idea'),(['R1','R2'],'detail'),(['R1','R1'],'inference')]:
            bad={**row,'question_type':kind,'evidence':{'evidence_ids':ids}}
            with self.assertRaises(ValueError):resolve_reading_row(bad,selection)
        for text,answer in [('Sam carries a book. Sam does not carry a book.','A book'),
                            ('Nora carries a book. Nora visits school.','Sam carried a book.'),
                            ('Sam carries two books. Sam visits school.','Three books')]:
            selection=select_reading_passage(text,'B1')
            row={'question_index':0,'question_type':'inference','difficulty':'standard',
                 'question':'What did Sam carry?','options':[answer,'A bag','A flower','An umbrella'],
                 'correct_index':0,'evidence':{'evidence_ids':['R1','R2']}}
            data={'passage':text,'instruction':'Read.','questions':[row]}
            _,_,pool=candidate_pool(data,'reading','B1',text,'standard',reading_selection=selection)
            self.assertEqual(pool,[])

    def test_topups_keep_catalog_and_assemble_all_five_in_three_calls(self):
        first=local_output([0,1]);second=local_output([2,3,4])
        result,error,create,trace=self.generate([first,second],action='stable-action')
        self.assertIsNone(error);self.assertEqual(create.await_count,3)
        self.assertEqual([q.question_type for q in result.questions],['detail','main_idea','vocabulary','cause_effect','inference'])
        self.assertEqual([a['candidate_count_retained'] for a in trace['attempts']],[2,5])
        payloads=[json.loads(call.kwargs['messages'][1]['content']) for call in create.call_args_list[:2]]
        self.assertTrue(all(p['authoritative_passage']==SOURCE for p in payloads))
        self.assertTrue(all(p['passage_evidence_units']==payloads[0]['passage_evidence_units'] for p in payloads))
        self.assertEqual(payloads[1]['requested_types'],['vocabulary','cause_effect','inference'])
        self.assertEqual(trace['semantic_verifier']['candidate_count_verified'],5)

    def test_same_action_with_changed_history_keeps_passage_not_hard_novelty(self):
        result,error,_,_=self.generate([local_output()],action='stable')
        repeated=[q.question for q in result.questions]
        second,error,calls,trace=self.generate([local_output()]*3,action='stable',recent=repeated)
        self.assertIsNone(error);self.assertEqual(second.passage,result.passage)
        self.assertEqual(calls.await_count,3);self.assertTrue(trace['fallback_used'])

    def test_old_trace_contract_failure_shape_and_new_invalid_answers(self):
        source=SOURCE+' Sam visits another school.'
        old_attempts=[]
        for count in [3,6]:
            data=output();data['questions']=[copy.deepcopy(row) for row in data['questions']*2]
            data['passage_source_ids']=[f'S{i}' for i in range(1,6)]
            for i,row in enumerate(data['questions']):
                row['question_index']=i;row['options'][0]='An unsupported rocket'
                row['evidence']={'source_id':'S6' if i<count else 'S2'}
            old_attempts.append(data)
        counts=[]
        for data in old_attempts:
            trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
            try:
                candidate_pool(resolve_passage(data,source,'reading'),'reading','B1',source,'standard')
                counts.append((trace.attempt['candidate_reference_failures'],trace.attempt['answer_failures'].get('ANSWER_LEXICAL_SUPPORT_LOW',0)))
            finally:diag._current.reset(token)
        self.assertEqual(counts,[(3,7),(6,4)])
        with self.assertRaises(ValueError):resolve_passage({'passage_source_ids':'bad'},source,'reading')
        # All local R references are valid by construction. Unsupported options
        # still fail; removing passage-selection failures is not semantic success.
        new=[]
        for old in old_attempts+[old_attempts[0]]:
            data=copy.deepcopy(old);data['passage_source_ids']='malformed'
            for row in data['questions']:row['evidence']={'evidence_ids':['R2']}
            new.append(data)
        _,error,create,trace=self.generate(new)
        self.assertIsInstance(error,ValueError);self.assertEqual(create.await_count,2)
        for attempt in trace['attempts']:
            self.assertEqual(attempt['candidate_evidence_reference_failure_count'],0)
            self.assertEqual(attempt['rejections'],{'DUPLICATE_WITHIN_SET':5})
            self.assertFalse(attempt['shared_passage_reference_failure'])

    def test_deep_capture_has_resolved_excerpts_and_normal_trace_has_no_private_text(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(deep,'OUTPUT',Path(folder)),patch.object(settings,'APP_ENV','test'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True):
            token=deep.start(str(uuid.uuid4()))
            try:
                bad=local_output();bad['questions'][0]['evidence']['evidence_ids']=['R999']
                result,error,_,trace=self.generate([bad,local_output([0])])
            finally:deep.finish(token)
            self.assertIsNone(error)
            capture=json.loads(next(Path(folder).glob('*.json')).read_text())
            self.assertEqual(capture['rejected_candidates'][0]['primary_category'],'INVALID_REFERENCE')
            self.assertNotIn(SOURCE,json.dumps(trace))
            self.assertFalse((Path(folder)/'.capture.lock').exists())

    def test_metadata_character_count_not_truncated_at_one_thousand(self):
        trace=diag.Trace();token=diag._current.set(trace);diag.begin_attempt(1)
        try:
            from app.services.reading_passage import note_selection
            selection=select_reading_passage(self.long_source(),'B1')
            note_selection(selection)
            self.assertEqual(trace.attempt['passage_character_count'],len(selection.text))
            self.assertGreater(trace.attempt['passage_character_count'],1000)
            diag.references(actual_ids=['R1'],source_text='PRIVATE_CANARY')
            self.assertNotIn('PRIVATE_CANARY',json.dumps(trace.data))
        finally:diag._current.reset(token)
