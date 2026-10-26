from final_stabilization_test_support import without_final_stabilization
from outbound_test_support import without_outbound
"""Offline strict feedback verifier contract and defensive route boundaries."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from app.services import speaking_semantics as semantic
from app.core import evaluation_diagnostics as diag
from speaking_runtime_identity_test_support import runtime_identity
import test_speaking_s3 as fixtures
import test_speaking_feedback_verifier as boundary

ROOT=Path(__file__).resolve().parents[2]


class SchemaTests(unittest.TestCase):
    def test_exact_schema_all_fields_and_types(self):
        result=semantic.feedback_response_format()
        self.assertEqual(result['type'],'json_schema')
        definition=result['json_schema'];self.assertIs(definition['strict'],True)
        self.assertEqual(definition['name'],'ulex_speaking_feedback_verdict')
        schema=definition['schema'];expected={'candidate_index',*semantic.FEEDBACK_CHECKS,'reason_code'}
        self.assertEqual(len(semantic.FEEDBACK_CHECKS),12);self.assertEqual(len(expected),14)
        self.assertEqual(set(schema['properties']),expected);self.assertEqual(set(schema['required']),expected)
        self.assertEqual(len(schema['required']),14);self.assertEqual(schema['type'],'object')
        self.assertIs(schema['additionalProperties'],False)
        self.assertEqual(schema['properties']['candidate_index'],{'type':'integer','enum':[0]})
        for key in semantic.FEEDBACK_CHECKS:self.assertEqual(schema['properties'][key],{'type':'boolean'})
        self.assertEqual(schema['properties']['reason_code'],{'type':'string','enum':list(semantic.REASONS)})
        self.assertNotEqual(semantic.task_response_format(),result)

    def test_every_existing_reason_remains_locally_valid(self):
        for reason in semantic.REASONS:
            value=fixtures.decision('feedback');value['reason_code']=reason
            value['corrections_real']=reason=='ACCEPTED'
            self.assertEqual(semantic.verdict(value,semantic.FEEDBACK_CHECKS),reason=='ACCEPTED')

    def test_identity_scope_unchanged_and_no_unrelated_production_changes(self):
        expected=json.loads((ROOT/'docs/speaking-worker-identity-expected.json').read_text())
        updated=json.loads((ROOT/'docs/feedback-invented-identity-expected.json').read_text())
        # The evaluator prompt/repair code changed; all score identity flags stay frozen.
        self.assertEqual({k:v for k,v in updated.items() if k!='source_signature'},
                         {k:v for k,v in expected.items() if k!='source_signature'})
        from speaking_phase3_test_support import identity_before_phase3
        self.assertEqual(identity_before_phase3(runtime_identity()),updated)
        before=json.loads((ROOT/'docs/speaking-feedback-schema-baseline.json').read_text())
        allowed={'backend/app/routes/ai.py','backend/app/routes/evaluate.py','backend/app/routes/speaking_pending.py','backend/app/routes/transcribe.py','backend/app/services/speaking_state.py','frontend/src/lib/speaking-pending.ts','frontend/src/pages/student/Exercise.tsx','frontend/src/pages/student/GeneratePractice.tsx','backend/app/services/speaking_semantics.py','backend/app/core/evaluation_diagnostics.py'}
        # Current task's source edits are authorized; other paths remain frozen.
        allowed.update({'backend/app/services/speaking_generation.py','backend/app/services/speaking_source.py',
            'frontend/src/components/layout/AppShell.tsx'})
        for name,digest in before.items():
            if name not in allowed:
                path=ROOT/name
                raw=path.read_bytes() if path.exists() else (ROOT/'docs'/('final-stabilization-before-'+name.replace('/','__')+'.txt')).read_bytes()
                self.assertEqual(hashlib.sha256(without_outbound(name,raw)).hexdigest(),digest,name)

    def test_diagnostics_only_fixed_schema_subcategory(self):
        token=diag._current.set({'stages':[]})
        try:
            diag.observe(attempt=1,schema_failure='PRIVATE_SENTINEL',returned_keys=['PRIVATE_SENTINEL'])
            self.assertNotIn('PRIVATE_SENTINEL',json.dumps(diag._current.get()))
        finally:diag._current.reset(token)


class RouteTests(unittest.TestCase):
    def run_case(self,value):
        fixture=boundary.BoundaryTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        response,calls=fixture.run_case(boundary.reply(value))
        return fixture,response,calls

    def assert_invalid(self,value,detail):
        fixture,response,calls=self.run_case(value)
        self.assertEqual(response.status_code,502);fixture.persist.assert_not_called()
        self.assertEqual(calls.await_count,2)
        trace=fixture.fixture.traces[-1];attempt=trace['attempts'][0]
        self.assertEqual(trace['category'],'FEEDBACK_VERIFIER_SCHEMA_INVALID')
        self.assertEqual(attempt['schema_failure'],detail);self.assertEqual(trace['schema_failure'],detail)
        self.assertTrue(attempt['feedback_parsed']);self.assertTrue(attempt['verifier_json_valid'])
        self.assertTrue(attempt['verifier_verdict_reached']);self.assertFalse(attempt['verifier_verdict_valid'])
        self.assertFalse(trace['persistence_reached'])
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(trace))

    def test_missing_check(self):
        value=fixtures.decision('feedback');value.pop('english_suitable')
        self.assert_invalid(value,'FEEDBACK_VERIFIER_KEYS_INVALID')

    def test_extra_key(self):
        value=fixtures.decision('feedback');value['PRIVATE_SENTINEL']='PRIVATE_SENTINEL'
        self.assert_invalid(value,'FEEDBACK_VERIFIER_KEYS_INVALID')

    def test_index_strict_integer_zero(self):
        for index in ['0',0.0,True,None,1]:
            self.assert_invalid({**fixtures.decision('feedback'),'candidate_index':index},'FEEDBACK_VERIFIER_INDEX_INVALID')

    def test_boolean_type_strict(self):
        for value in ['true',1,None]:
            self.assert_invalid({**fixtures.decision('feedback'),'corrections_real':value},'FEEDBACK_VERIFIER_CHECK_TYPE_INVALID')

    def test_unknown_reason(self):
        self.assert_invalid({**fixtures.decision('feedback'),'reason_code':'PRIVATE_SENTINEL'},'FEEDBACK_VERIFIER_REASON_INVALID')

    def test_consistency_still_separate(self):
        for value in [{**fixtures.decision('feedback'),'reason_code':'UNCERTAIN'},
                      {**fixtures.decision('feedback'),'corrections_real':False}]:
            fixture,response,calls=self.run_case(value)
            self.assertEqual(response.status_code,502);fixture.persist.assert_not_called()
            self.assertEqual(fixture.fixture.traces[-1]['category'],'FEEDBACK_VERIFIER_VERDICT_INVALID')

    def test_valid_accepted_strict_request_stages_and_duplicate(self):
        fixture,response,calls=self.run_case(fixtures.decision('feedback'))
        self.assertEqual(response.status_code,200);self.assertEqual(fixture.persist.call_count,1)
        self.assertEqual(calls.await_args_list[0].kwargs['response_format'],__import__('app.services.speaking_semantics',fromlist=['evaluation_response_format']).evaluation_response_format())
        self.assertEqual(calls.await_args_list[1].kwargs['response_format'],semantic.feedback_response_format())
        stages=fixture.fixture.traces[-1]['stages'];cursor=0
        for expected in ['EVALUATION_PROVIDER','EVALUATION_PROVIDER_RETURNED','FEEDBACK_PARSE','FEEDBACK_VERIFY','PERSISTENCE','SUCCESS']:
            cursor=stages.index(expected,cursor)+1
        self.assertEqual(fixture.fixture.run_evaluation().status_code,200)
        self.assertEqual(calls.await_count,2);self.assertEqual(fixture.persist.call_count,1)

    def test_valid_semantic_rejection_stays_422(self):
        fixture=boundary.BoundaryTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        rejected=fixtures.decision('feedback','corrections_real','INVALID_CORRECTION')
        client,calls=fixtures.client([fixtures.feedback(),rejected]*2)
        with patch('app.services.openai_service._get_client',return_value=client):response=fixture.fixture.run_evaluation()
        self.assertEqual(response.status_code,422);fixture.persist.assert_not_called()
        for attempt in fixture.fixture.traces[-1]['attempts']:
            self.assertTrue(attempt['verifier_verdict_valid']);self.assertFalse(attempt['semantic_accepted'])
