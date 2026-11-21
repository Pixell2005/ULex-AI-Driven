"""Invented failures and differential parity; no provider/private capture I/O."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
from app.services import semantic_review_contract as contract
from app.services import reading_semantics as semantic
from app.core import semantic_review_diagnostics as facts
from app.core import verifier_diagnostics as observe
from app.core import deep_generation_diagnostics as deep
from app.core import generation_diagnostics as diag
from generation_test_support import review_wire
from test_reading_semantic_verifier import pending, verdict

ROOT=Path(__file__).resolve().parents[2]

def wire(kind):return copy.deepcopy(review_wire(kind))

class ReviewObservabilityTests(unittest.TestCase):
    def run_case(self,kind,data):
        p=pending(kind,'INVENTED PRIVATE QUESTION','INVENTED PRIVATE OPTION','INVENTED PRIVATE CONTEXT')
        capture=NS(data={},clean=lambda x:x)
        dt=deep._current.set(capture);gt=diag._current.set(diag.Trace())
        row={**verdict(0,kind),**data}
        try:
            deep.semantic_batch(None,{'results':[row]},[kind])
            error=None
            try:semantic.parse_results({'results':[row]},[p])
            except Exception as exc:error=exc
            observe.finish(1)
            normal=copy.deepcopy(diag._current.get().data)
            private=copy.deepcopy(capture.data)
            serialized=json.dumps({'normal':normal,'private':private})
            for secret in ('INVENTED PRIVATE','correct_answer_explanation',data['correct_answer_explanation']):
                if secret=='correct_answer_explanation':continue # field presence is safe
                self.assertNotIn(secret,serialized)
            for option in data['option_assessments']:self.assertNotIn(option['explanation'],serialized)
            return error,normal['semantic_verifier'],private['semantic_verifier_output']['results'][0]
        finally:deep._current.reset(dt);diag._current.reset(gt)

    def test_valid_primary_types_and_all_four_structural_options(self):
        for kind in ('detail','main_idea','vocabulary','cause_effect','inference'):
            with self.subTest(kind=kind):
                error,normal,row=self.run_case(kind,wire(kind))
                self.assertIsNone(error);self.assertEqual(row['authoritative_question_type'],kind)
                self.assertEqual(row['review_validation_result'],'PASS')
                self.assertEqual(row['correct_explanation_style_check_result'],'PASS')
                self.assertEqual([o['option_index'] for o in row['option_assessments']],[0,1,2,3])
                self.assertTrue(all(o['explanation_style_check_result']=='PASS' for o in row['option_assessments']))
                self.assertNotIn('semantic_review_failure_subreason',normal)

    def test_failure_matrix_exact_status_style_and_first_gate(self):
        cases=[]
        d=wire('detail');d['option_assessments'][1]['assessment']='PARTIAL_OR_TOO_NARROW'
        cases.append(('detail',d,'STATUS_TYPE_INCOMPATIBLE',None,'PARTIAL_OR_TOO_NARROW',1,'STATUS_MATRIX'))
        d=wire('detail');d['option_assessments'][0]['assessment']='NOT_SUPPORTED'
        cases.append(('detail',d,'CORRECT_OPTION_STATUS_INVALID',None,'NOT_SUPPORTED',0,'KEY_SUPPORTED'))
        d=wire('detail');d['option_assessments'][1]['assessment']='SUPPORTED'
        cases.append(('detail',d,'DISTRACTOR_STATUS_INVALID',None,'SUPPORTED',1,'SOLE_SUPPORTED'))
        d=wire('detail');d['option_assessments'][1]['assessment']='UNRECOGNIZED_PRIVATE_STATUS'
        cases.append(('detail',d,'DISTRACTOR_STATUS_INVALID',None,None,1,'STATUS_ENUM'))
        d=wire('detail');d['option_assessments'][0]['assessment']='UNRECOGNIZED_PRIVATE_STATUS'
        cases.append(('detail',d,'CORRECT_OPTION_STATUS_INVALID',None,None,0,'STATUS_ENUM'))
        d=wire('detail');d['correct_answer_explanation']='Compare the answer with the passage.'
        cases.append(('detail',d,'CORRECT_EXPLANATION_STYLE_INCOMPATIBLE','GENERAL_EXPLANATION_INVALID',None,None,'CORRECT_EXPLANATION'))
        d=wire('detail');d['option_assessments'][1]['explanation']='Compare the answer with the passage.'
        cases.append(('detail',d,'DISTRACTOR_EXPLANATION_STYLE_INCOMPATIBLE','GENERAL_EXPLANATION_INVALID','NOT_SUPPORTED',1,'OPTION_EXPLANATION'))
        for kind,d,subreason,rule,status,index,gate in cases:
            with self.subTest(kind=kind,subreason=subreason,rule=rule):
                error,normal,row=self.run_case(kind,d)
                self.assertIsNone(error) # Known review failures reject this row, not its batch.
                self.assertEqual(normal['candidate_count_rejected'],1)
                self.assertNotIn('verifier_failure_reason',normal)
                self.assertEqual(normal['semantic_review_failure_subreason'],'SEMANTIC_REVIEW_'+subreason)
                self.assertEqual(normal['semantic_review_failing_question_type'],kind)
                self.assertEqual(normal['semantic_review_failing_assessment_enum'],status)
                self.assertEqual(normal['semantic_review_failing_style_rule'],rule)
                failure=row['first_failure']
                self.assertEqual(failure['failing_candidate_index'],0)
                self.assertEqual(failure['failing_option_index'],index)
                self.assertEqual(failure['validation_order'][-1],gate)
                self.assertEqual(failure['failing_relationship'],'STATUS_TYPE_INCOMPATIBLE' if subreason=='STATUS_TYPE_INCOMPATIBLE' else 'EXPLANATION_STYLE_INCOMPATIBLE' if rule else subreason)

    def test_unknown_exception_fixed_reason_and_no_exception_text(self):
        with patch.object(contract,'_validate',side_effect=RuntimeError('PRIVATE EXCEPTION BODY')):
            error,normal,row=self.run_case('detail',wire('detail'))
        self.assertEqual(type(error),RuntimeError)
        self.assertEqual(normal['semantic_review_failure_subreason'],'SEMANTIC_REVIEW_UNKNOWN_RELATIONSHIP_FAILURE')
        self.assertNotIn('PRIVATE EXCEPTION BODY',json.dumps(row))
        token=diag._current.set(diag.Trace())
        try:
            observe.review_result(0,'detail',error)
            observe.failure('VERIFIER_UNKNOWN_INTERNAL_ERROR')
            self.assertEqual(diag._current.get().data['semantic_verifier']['semantic_review_failure_subreason'],'SEMANTIC_REVIEW_UNKNOWN_RELATIONSHIP_FAILURE')
        finally:diag._current.reset(token)

    def test_validator_behavior_matches_saved_preinstrumentation_source(self):
        import ast
        original={}
        exec(json.loads((ROOT/'docs/reading-semantic-review-observability-baseline.json').read_text())['original_contract_source'],original)
        before=ast.parse(json.loads((ROOT/'docs/reading-semantic-review-observability-baseline.json').read_text())['original_contract_source'])
        after=ast.parse((ROOT/'backend/app/services/semantic_review_contract.py').read_text())
        # Authorized meaning fix removes only old type-specific lexical checks.
        class RemoveLexicalGates(ast.NodeTransformer):
            def visit_If(self,node):
                if any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='re' and n.func.attr=='search' for n in ast.walk(node.test)):
                    return None
                return self.generic_visit(node)
        old=next(n for n in before.body if isinstance(n,ast.FunctionDef) and n.name=='validate')
        old=RemoveLexicalGates().visit(old)
        original['validate']=None
        original_module=ast.parse(json.loads((ROOT/'docs/reading-semantic-review-observability-baseline.json').read_text())['original_contract_source'])
        original_module.body=[old if isinstance(n,ast.FunctionDef) and n.name=='validate' else n for n in original_module.body]
        exec(compile(ast.fix_missing_locations(original_module),'<authorized-meaning-contract>','exec'),original)
        new=next(n for n in after.body if isinstance(n,ast.FunctionDef) and n.name=='_validate')
        class WithoutObservation(ast.NodeTransformer):
            def visit_Expr(self,node):
                if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Attribute) and isinstance(node.value.func.value,ast.Name) and node.value.func.value.id=='review_diag':return None
                return self.generic_visit(node)
            def visit_Call(self,node):
                if isinstance(node.func,ast.Name) and node.func.id=='fail':
                    node.args=node.args[:1];node.keywords=[]
                return self.generic_visit(node)
        new=WithoutObservation().visit(new);new.name='validate'
        self.assertEqual(ast.dump(old,include_attributes=False),ast.dump(new,include_attributes=False))
        self.assertEqual(contract.ALLOWED,original['ALLOWED'])
        expected_prompt=original['INSTRUCTIONS'].replace('Correct explanation <= 240','Correct explanation 25-240').replace('Each option explanation <= 180','Each option explanation 25-180').replace(
            "INFERENCE/IMPLICATION: name supporting clues, use 'suggests', 'may' or 'can be inferred';\nnever present the inferred conclusion as directly stated. Explain insufficient clues",
            'INFERENCE/IMPLICATION: identify the support and express appropriate uncertainty;\nno particular keyword is required. Never present the inferred conclusion as directly stated. Explain insufficient clues')
        self.assertEqual(contract.INSTRUCTIONS,expected_prompt)
        expected_fields=original['fields']()
        expected_fields['correct_answer_explanation']['minLength']=25
        expected_fields['option_assessments']['items']['properties']['explanation']['minLength']=25
        self.assertEqual(contract.fields(),expected_fields)
        self.assertEqual(set(contract.TYPES),facts.TYPES);self.assertEqual(set(contract.STATUSES),facts.STATUSES)
        def outcome(call,kind,data):
            try:return ('OK',call(kind,0,data['correct_answer_explanation'],data['option_assessments']))
            except Exception as error:return (type(error).__name__,getattr(error,'verifier_reason',None))
        for kind in contract.TYPES:
            cases=[wire(kind)]
            for status in contract.STATUSES:
                d=wire(kind);d['option_assessments'][1]['assessment']=status;cases.append(d)
            for text in ('','Compare the answer with the passage.','Sarah exercises before breakfast every morning.','The passage states something that may be inferred.','X'*241):
                d=wire(kind);d['correct_answer_explanation']=text;cases.append(d)
            for count in (0,3,5):
                d=wire(kind);d['option_assessments']=(d['option_assessments']*2)[:count];cases.append(d)
            for d in cases:self.assertEqual(outcome(contract.validate,kind,d),outcome(original['validate'],kind,d))

    def test_write_failures_are_harmless_and_snapshot_is_bounded(self):
        with patch.object(deep,'review_result',side_effect=OSError('PRIVATE IO ERROR')):
            error,normal,row=self.run_case('detail',wire('detail'))
        self.assertIsNone(error)
        d={'results':[{**verdict(i,'detail'),'option_assessments':[{'option_index':99,'assessment':'PRIVATE UNKNOWN','explanation':'PRIVATE BODY'}]*100} for i in range(30)]}
        snap=deep.verifier_structure(d,['detail']*30)
        self.assertEqual(len(snap['results']),20)
        self.assertTrue(all(len(r['option_assessments'])==4 for r in snap['results']))
        self.assertNotIn('PRIVATE',json.dumps(snap))
        self.assertEqual(facts.safe_failure({'failing_question_type':'PRIVATE','validation_order':['PRIVATE']} )['validation_order'],[])

    def test_diagnostic_values_are_whitelisted_and_first_failure_preserved(self):
        token=diag._current.set(diag.Trace())
        try:
            poison=NS(review_structure={'subreason':'PRIVATE SECRET','assessment':{'secret':'PRIVATE SECRET'},'style_rule':'PRIVATE SECRET','validation_order':['PRIVATE SECRET'],'explanation':'PRIVATE SECRET'})
            observe.review_result(2,'PRIVATE SECRET',poison)
            observe.review_result(3,'detail',poison)
            value=diag._current.get().data['semantic_verifier']
            self.assertIsNone(value['semantic_review_failing_question_type'])
            self.assertNotIn('PRIVATE SECRET',json.dumps(value))
        finally:diag._current.reset(token)

    def test_private_first_failure_and_size_cap_remain_harmless(self):
        capture=NS(data={},clean=lambda x:x)
        token=deep._current.set(capture)
        try:
            deep.semantic_batch(None,{'results':[verdict(0,'detail')]},['detail'])
            original={'failing_candidate_index':0,'failing_question_type':'detail','failure_subreason':'SEMANTIC_REVIEW_STATUS_TYPE_INCOMPATIBLE','failing_relationship':'STATUS_TYPE_INCOMPATIBLE','failing_option_index':1,'failing_option_assessment':'WRONG_CONTEXTUAL_SENSE','validation_order':['STATUS_MATRIX'],'failing_style_check':None}
            deep.review_result(0,False,original)
            deep.review_result(0,False,{'explanation':'PRIVATE BODY'})
            row=capture.data['semantic_verifier_output']['results'][0]
            self.assertEqual(row['first_failure']['failure_subreason'],original['failure_subreason'])
            self.assertNotIn('PRIVATE BODY',json.dumps(capture.data))
            previous=copy.deepcopy(capture.data['semantic_verifier_output'])
            with patch.object(deep,'MAX_BYTES',256):deep.semantic_batch(None,{'results':[verdict(0,'detail')]},['detail'])
            self.assertEqual(capture.data['semantic_verifier_output'],previous)
            self.assertTrue(capture.data['truncated'])
        finally:deep._current.reset(token)

    def test_diagnostics_off_on_and_gate_parity(self):
        from app.core.config import settings
        with patch.object(settings,'APP_ENV','production'),patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True):
            self.assertIsNone(deep.start('11111111-1111-4111-8111-111111111111'))
        for enabled in (False,True):
            token=diag._current.set(diag.Trace() if enabled else None)
            try:
                p=pending('detail','Invented fact?','Invented answer.','Invented context.')
                self.assertEqual(len(semantic.parse_results({'results':[verdict(0,'detail')]},[p])),1)
            finally:diag._current.reset(token)

if __name__=='__main__':unittest.main()
