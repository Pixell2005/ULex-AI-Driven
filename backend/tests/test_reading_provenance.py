from generation_test_support import semantic_transport
"""Instrumentation parity using invented fixtures, private temporary output only."""
import asyncio
import copy
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.core import generation_diagnostics as diag, deep_generation_diagnostics as deep
from app.core.config import settings
from app.services.reading_passage import select_reading_passage
from app.services.exercise_design import candidate_pool
from app.services.openai_service import generate_exercise
from test_reading_server_passage import local_output
from test_phase16f1_generation import SOURCE, completion
import test_generation_diagnostics as route_tests


class ReadingProvenanceTests(unittest.TestCase):
    def capture(self, data, source=SOURCE, enabled=True, environment='test'):
        with tempfile.TemporaryDirectory() as tmp, patch.object(deep,'OUTPUT',Path(tmp)/'private'), patch.object(settings,'APP_ENV',environment), patch.object(settings,'GENERATION_DIAGNOSTICS',True), patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',enabled):
            trace=diag.Trace();token=diag._current.set(trace)
            ident=str(uuid.uuid4());private=deep.start(ident);diag.begin_attempt(1)
            try:
                selection=select_reading_passage(source,'B1')
                result=candidate_pool({'questions':data,'passage':source,'instruction':'Read.'},'reading','B1',source,'standard',reading_selection=selection)
                current=deep._current.get()
                active=copy.deepcopy(current.candidate) if current else None
            finally:deep.finish(private);diag._current.reset(token)
            path=Path(tmp)/'private'/f'{ident}.json'
            capture=json.loads(path.read_text()) if path.exists() else None
            return result,trace.data,capture,active

    def test_nonadjacent_gap_matrix_positions_before_rejection(self):
        source=' '.join(f'Nora visits garden {i}.' for i in range(20))
        for end,gap in ((2,1),(3,2),(19,18)):
            row=local_output([1])['questions'][0]
            row['evidence']={'evidence_ids':['R1',f'R{end+1}']}
            _,normal,capture,_=self.capture([row],source)
            record=capture['rejected_candidates'][0];provenance=record['reference_provenance']
            self.assertEqual(record['secondary_category'],'REFERENCE_NON_ADJACENT')
            self.assertEqual(provenance['selected_catalog_positions'],[0,end])
            self.assertEqual(provenance['index_distance'],end)
            self.assertEqual(provenance['intervening_unit_count'],gap)
            self.assertEqual(provenance['minimum_position'],0);self.assertEqual(provenance['maximum_position'],end)
            self.assertEqual(provenance['reference_count'],2)
            selection=select_reading_passage(source,'B1')
            self.assertEqual(provenance['contiguous_span_character_count'],selection.catalog[end]['end']-selection.catalog[0]['start'])
            self.assertIsNone(record['source_quote']) # provenance precedes resolution
            self.assertNotIn('selected_catalog_positions',json.dumps(normal))
            for private in ('R1',f'R{end+1}',source,row['question']):self.assertNotIn(private,json.dumps(normal))

    def test_single_and_adjacent_pair_deterministic_counts(self):
        # Unsupported answer makes the successfully resolved row capturable.
        for ids,positions,distance in ((['R2'],[1],0),(['R2','R1'],[0,1],1)):
            row=local_output([1])['questions'][0]
            row['evidence']={'evidence_ids':ids};row['options'][0]='Unsupported spaceship'
            _,_,capture,_=self.capture([row])
            record=capture['rejected_candidates'][0];p=record['reference_provenance']
            self.assertEqual(p['selected_catalog_positions'],positions)
            self.assertEqual(p['index_distance'],distance);self.assertEqual(p['intervening_unit_count'],0)
            self.assertEqual(record['primary_category'],'ANSWER_NOT_SUPPORTED')

    def test_paragraph_provenance_unavailable_even_with_blank_lines(self):
        # Catalog stores offsets, not paragraph identities. Never guess semantics.
        for source in ('Nora visits a garden. Nora carries a bag. Nora studies.',
                       'Nora visits a garden.\n\nNora carries a bag.\n\nNora studies.'):
            row=local_output([1])['questions'][0];row['evidence']={'evidence_ids':['R1','R3']}
            _,_,capture,_=self.capture([row],source)
            p=capture['rejected_candidates'][0]['reference_provenance']
            self.assertFalse(p['paragraph_provenance_available'])
            for key in ('same_paragraph','same_or_adjacent_paragraph','paragraph_distance'):self.assertIsNone(p[key])

    def test_malformed_unknown_and_overbound_refs_do_not_create_positions(self):
        for ids in (None,[],['R999'],['R1','R2','R3'],['R1','R1']):
            row=local_output([1])['questions'][0];row['evidence']={'evidence_ids':ids}
            _,_,capture,_=self.capture([row])
            self.assertNotIn('reference_provenance',capture['rejected_candidates'][0])

    def test_grounding_provenance_counts_and_decisions_unchanged(self):
        row=local_output([0])['questions'][0];row['options'][0]='A spaceship'
        on=self.capture([row]);off=self.capture([row],enabled=False)
        self.assertEqual(on[0],off[0])
        self.assertEqual(on[1]['attempts'][0]['rejections'],off[1]['attempts'][0]['rejections'])
        record=on[2]['rejected_candidates'][0];p=record['grounding_provenance']
        self.assertEqual(p['normalized_answer_anchor_count'],1)
        self.assertEqual(p['supported_anchor_count'],0);self.assertEqual(p['missing_anchor_count'],1)
        self.assertFalse(p['all_missing_anchors_elsewhere_in_display'])
        self.assertFalse(p['all_missing_anchors_known_morphology_in_cited_span'])
        self.assertEqual(p['question_type'],'detail')
        self.assertEqual(p['primary_category'],record['primary_category'])
        self.assertEqual(p['secondary_category'],record['secondary_category'])
        self.assertNotIn('grounding_provenance',json.dumps(on[1]))

    def test_known_morphology_count_uses_existing_closed_normalization(self):
        record={'correct_option':'Maya carried a spaceship.','source_quote':'Maya carries a blue bag.',
                'displayed_passage':'Maya carries a blue bag. A spaceship is mentioned elsewhere.',
                'source':{'clauses':[{'anchors':['maya','carry','blue','bag'],'resolved_names':[]}]},
                'question_type':'detail','secondary_category':'ANSWER_LEXICAL_SUPPORT_LOW'}
        deep.grounding_provenance(record)
        p=record['grounding_provenance']
        self.assertEqual(p['known_normalization_variant_count'],1)
        self.assertEqual(p['missing_anchor_count'],1)
        self.assertTrue(p['all_missing_anchors_elsewhere_in_display'])
        self.assertFalse(p['all_missing_anchors_known_morphology_in_cited_span'])

    def run_generation(self,responses,enabled=True,write_failure=False):
        with tempfile.TemporaryDirectory() as tmp, patch.object(deep,'OUTPUT',Path(tmp)/'private'), patch.object(settings,'APP_ENV','test'), patch.object(settings,'GENERATION_DIAGNOSTICS',enabled), patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',enabled):
            trace=diag.Trace();token=diag._current.set(trace) if enabled else None
            private=deep.start(str(uuid.uuid4()))
            create=AsyncMock(side_effect=[completion(copy.deepcopy(d)) for d in responses])
            create=semantic_transport(create)
            try:
                with patch('app.services.openai_service._get_client',return_value=NS(chat=NS(completions=NS(create=create)))):
                    try:result=asyncio.run(generate_exercise(SOURCE,'B1','reading',action_id='fixed',material_id='fixture'));error=None
                    except ValueError:result=None;error='generation_invalid'
            finally:
                if write_failure:
                    with patch.object(Path,'open',side_effect=OSError('PRIVATE_IO_SENTINEL')):deep.finish(private)
                else:deep.finish(private)
                if token is not None:diag._current.reset(token)
            captures=list((Path(tmp)/'private').glob('*.json'))
            captured=json.loads(captures[0].read_text()) if captures else None
            return result,error,create,trace.data,captured

    def test_three_attempt_parity_and_exact_enum_progress(self):
        responses=[local_output([0]),local_output([1,2,3,4])]
        on=self.run_generation(responses);off=self.run_generation(responses,enabled=False)
        self.assertEqual(on[:2],off[:2]);self.assertEqual(on[2].call_args_list,off[2].call_args_list)
        self.assertEqual(on[2].await_count,3)
        expected=[['detail'],['detail','main_idea','vocabulary','cause_effect','inference']]
        self.assertEqual([a['retained_blueprint_types_after_attempt'] for a in on[3]['attempts']],expected)
        self.assertEqual([a['retained_blueprint_types_after_attempt'] for a in on[4]['attempt_progress']],expected)

    def test_failed_final_progress_and_http_persistence_parity(self):
        valid=local_output();invalid=local_output([0]);invalid['questions'][0]['options'][0]='Unsupported spaceship'
        for data,status in ((valid,200),(invalid,422)):
            with patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',False):
                on=route_tests.DiagnosticTests().route(response=completion(data),enabled=True)
                off=route_tests.DiagnosticTests().route(response=completion(data),enabled=False)
            self.assertEqual(on[0].status_code,status);self.assertEqual(on[0].json(),off[0].json())
            self.assertEqual(on[2].call_args_list,off[2].call_args_list)
            self.assertEqual(on[3].call_args_list,off[3].call_args_list)
        responses=[invalid,local_output([0]),invalid]
        result=self.run_generation(responses)
        self.assertEqual(result[1],'generation_invalid')
        self.assertEqual([a['retained_blueprint_types_after_attempt'] for a in result[3]['attempts']],[['detail'],['detail']])

    def test_production_never_writes_private_provenance(self):
        row=local_output([1])['questions'][0];row['evidence']={'evidence_ids':['R1','R5']}
        result=self.capture([row],environment='production')
        self.assertIsNone(result[2]);self.assertIsNone(result[3])

    def test_capture_write_failure_does_not_change_result(self):
        responses=[local_output()]
        normal=self.run_generation(responses);failed=self.run_generation(responses,write_failure=True)
        self.assertEqual(normal[:2],failed[:2]);self.assertEqual(normal[2].call_args_list,failed[2].call_args_list)
        self.assertIsNone(failed[4]);self.assertIsNone(deep._current.get())


if __name__=='__main__':unittest.main()
