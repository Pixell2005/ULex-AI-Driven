"""Invented cardinality fixtures; no provider calls or private text."""
import ast
import copy
import hashlib
import inspect
import json
import unittest
from pathlib import Path
from openai.types.shared.response_format_json_schema import ResponseFormatJSONSchema
from app.services import reading_semantics as semantic
from app.services.reading_contract import response_format
from app.services.reading_reference_contract import (
    REFERENCE_CARDINALITY, reference_limits, reference_rules, reference_instructions)
from app.services.reading_passage import select_reading_passage, resolve_reading_row
from app.services.openai_service import reading_generation_messages
from app.services.exercise_design import LEVELS
from test_reading_server_passage import local_output
import test_reading_server_passage as server_tests
from test_phase16f1_generation import SOURCE
from test_reading_reason_contract import schema_accepts


class ReferenceCardinalityTests(unittest.TestCase):
    def test_all_types_schema_and_validator_same_cardinality(self):
        selection=select_reading_passage(SOURCE,'B1')
        self.assertEqual(set(REFERENCE_CARDINALITY),{t for _, kinds in LEVELS.values() for t in kinds})
        for kind in REFERENCE_CARDINALITY:
            fmt=response_format('gpt-4o-mini',selection,[kind],'standard')
            schema=fmt['json_schema']['schema']
            for count in (0,1,2,3):
                with self.subTest(kind=kind,count=count):
                    row=local_output([2 if kind=='vocabulary' else 0])['questions'][0]
                    row['question_type']=kind
                    row['evidence']={'evidence_ids':[f'R{i+1}' for i in range(count)],'answer_support':'A cited fact.'}
                    minimum,maximum=reference_limits(kind)
                    allowed=minimum<=count<=maximum
                    self.assertEqual(schema_accepts(schema,{'questions':[row]}),allowed)
                    if allowed:
                        resolved=resolve_reading_row(row,selection,semantic_scope=True)
                        self.assertIn(resolved['evidence']['source_quote'],selection.text)
                    else:
                        with self.assertRaises(ValueError):resolve_reading_row(row,selection,semantic_scope=True)

    def test_vocabulary_single_prepares_two_references_still_rejected(self):
        selection=select_reading_passage(SOURCE,'B1')
        single=local_output([2])
        result=semantic.prepare(single,selection,SOURCE,'B1','standard')
        self.assertEqual(len(result),1)
        self.assertEqual(result[0].question.question_type,'vocabulary')
        for index in (0,2):
            data=local_output([index]);data['questions'][0]['evidence']={'evidence_ids':['R4','R5']}
            before=copy.deepcopy(data)
            self.assertEqual(semantic.prepare(data,selection,SOURCE,'B1','standard'),[])
            self.assertEqual(data,before)

    def test_allowed_multi_reference_types_prepare_and_context_scope_preserved(self):
        selection=select_reading_passage(SOURCE,'B1')
        for index,ids in [(1,['R1','R5']),(3,['R2','R3']),(4,['R4','R5'])]:
            data=local_output([index]);data['questions'][0]['evidence']={'evidence_ids':ids}
            result=semantic.prepare(data,selection,SOURCE,'B1','standard')
            self.assertEqual(len(result),1)
            self.assertIn(result[0].question.evidence['source_quote'],selection.text)
        for kind in ('cause_effect','inference'):
            with self.assertRaises(ValueError):resolve_reading_row({'question_type':kind,'evidence':{'evidence_ids':['R1','R5']}},selection,semantic_scope=True)
        # Unknown, duplicate and conflicting quotes remain rejected.
        for evidence in ({'evidence_ids':['R999']},{'evidence_ids':['R1','R1']},
                         {'evidence_ids':['R1'],'source_quote':'An invented fact.'}):
            with self.assertRaises(ValueError):resolve_reading_row({'question_type':'main_idea','evidence':evidence},selection,semantic_scope=True)

    def test_initial_and_vocabulary_topup_exact_rule_parity(self):
        selection=select_reading_passage(SOURCE,'B1')
        for requested,attempt in [(None,1),(['vocabulary'],2)]:
            kinds=requested or LEVELS['B1'][1]
            messages=reading_generation_messages(selection,'B1',[],[],attempt,requested)
            payload=json.loads(messages[1]['content'])
            self.assertIn(reference_instructions(kinds),messages[0]['content'])
            self.assertEqual(payload['evidence_contract']['by_question_type'],reference_rules(kinds))
            self.assertEqual(payload['evidence_contract']['by_question_type']['vocabulary'],
                             {'minItems':1,'maxItems':1,'multi_unit_allowed':False})
            self.assertEqual(payload['candidate_count'],10)
            self.assertEqual(payload['option_count'],4)
            self.assertEqual(sum(payload['candidate_count_by_type'].values()),10)
            self.assertEqual(payload['requested_types'],kinds)
            fmt=response_format('gpt-4o-mini',selection,kinds,'standard')
            self.assertEqual(ResponseFormatJSONSchema.model_validate(fmt).model_dump(by_alias=True,exclude_none=True),fmt)
            branches=fmt['json_schema']['schema']['properties']['questions']['items']['anyOf']
            self.assertEqual({k for b in branches for k in b['properties']['question_type']['enum']},set(kinds))
            branch=next(b for b in branches if 'vocabulary' in b['properties']['question_type']['enum'])
            ids=branch['properties']['evidence']['properties']['evidence_ids']
            self.assertEqual((ids['minItems'],ids['maxItems']),(1,1))
            for count in (1,2):
                row=local_output([2])['questions'][0]
                row['evidence']={'evidence_ids':['R4','R5'][:count],'answer_support':'A cited fact.'}
                self.assertEqual(schema_accepts(fmt['json_schema']['schema'],{'questions':[row]}),count==1)

    def test_real_shape_bad_topup_stops_before_verifier_fixed_topup_uses_three_calls(self):
        initial=local_output()
        initial['questions'][2]['evidence']={'evidence_ids':['R4','R5']}
        topup=local_output([2])
        topup['questions'][0]['evidence']={'evidence_ids':['R4','R5']}
        result,error,calls,trace=server_tests.ReadingServerPassageTests().generate([initial,topup])
        self.assertIsNone(result);self.assertIsInstance(error,ValueError)
        self.assertEqual(calls.await_count,2)
        self.assertFalse(any(c.kwargs['response_format'].get('json_schema',{}).get('name')=='ulex_reading_semantic_verdicts' for c in calls.call_args_list))
        self.assertEqual(json.loads(calls.call_args_list[1].kwargs['messages'][1]['content'])['requested_types'],['vocabulary'])
        result,error,calls,trace=server_tests.ReadingServerPassageTests().generate([initial,local_output([2])])
        self.assertIsNone(error);self.assertEqual(calls.await_count,3)
        self.assertEqual(len(result.questions),5)

    def test_semantic_code_and_unrelated_generation_functions_unchanged(self):
        root=Path(__file__).resolve().parents[2]
        baseline=json.loads((root/'docs/reading-reference-cardinality-baseline.json').read_text())
        for name in ('backend/app/services/reading_semantics.py','backend/app/services/reading_reason_contract.py',
                     'backend/app/services/exercise_design.py'):
            if name.endswith(('reading_semantics.py','exercise_design.py')):
                from generation_test_support import assert_review_function_preservation
                assert_review_function_preservation(self,root,name)
            else:self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),baseline['hashes'][name])
        for name,excluded in [('backend/app/services/openai_service.py','reading_generation_messages'),
                              ('backend/app/services/reading_passage.py','resolve_reading_row')]:
            nodes=ast.parse((root/name).read_text(encoding='utf-8')).body
            for node in nodes:
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name!=excluded and not (name.endswith('openai_service.py') and node.name=='generate_exercise') and not (name.endswith('reading_passage.py') and node.name=='select_reading_passage'):
                    from generation_test_support import without_listening_dispatch
                    node = without_listening_dispatch(node)
                    self.assertEqual(hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest(),baseline['function_hashes'][name][node.name])
        # Reverse only the canonical cardinality substitutions and prove the
        # resolver's ordering, diagnostics, quotes and semantic scope unchanged.
        original=inspect.getsource(resolve_reading_row)
        original=original.replace("    minimum,maximum=reference_limits(row.get('question_type'))\n",'')
        original=original.replace("'multi_unit_allowed_for_type':maximum>1",
                                  "'multi_unit_allowed_for_type':row.get('question_type') in ('main_idea','cause_effect','inference')")
        original=original.replace('if not minimum<=len(ids)<=MAX_EVIDENCE_UNITS:',
                                  'if not 1<=len(ids)<=MAX_EVIDENCE_UNITS:')
        original=original.replace("if len(ids)>maximum:fail('REFERENCE_TYPE_NOT_ALLOWED')",
                                  "if not facts['multi_unit_allowed_for_type']:fail('REFERENCE_TYPE_NOT_ALLOWED')")
        node=ast.parse(original).body[0]
        self.assertEqual(hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest(),
                         baseline['function_hashes']['backend/app/services/reading_passage.py']['resolve_reading_row'])


if __name__=='__main__':unittest.main()
