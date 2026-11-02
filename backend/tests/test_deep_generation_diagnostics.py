from generation_test_support import semantic_transport
"""Sensitive diagnostic tests use toy content in temporary private directories.

No fixture/private files are copied into docs; no live SQL or provider calls.
"""
import asyncio
import copy
import json
from pathlib import Path
import tempfile
import unittest
import uuid
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch
from app.core.config import Settings, settings
from app.core import generation_diagnostics as diag
from app.core import deep_generation_diagnostics as deep
from app.services.exercise_design import candidate_pool
from app.services.openai_service import generate_exercise
from fixtures.reading_calibration_corpus import POSITIVE, NEGATIVE
from app.services.answer_grounding import supported_answer
import test_generation_diagnostics as metadata_tests
from test_phase16f1_generation import output, SOURCE, completion


def rejected_pool():
    data=output()
    data['questions'][0]['options'][0]='An unsupported rocket'
    return data


class DeepDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.directory=Path(self.tmp.name)/'private'
        self.output_patch=patch.object(deep,'OUTPUT',self.directory);self.output_patch.start()
        self.environment_patch=patch.object(settings,'APP_ENV','test');self.environment_patch.start()
        self.normal_patch=patch.object(settings,'GENERATION_DIAGNOSTICS',True);self.normal_patch.start()
        self.flag_patch=patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True);self.flag_patch.start()

    def tearDown(self):
        for p in [self.flag_patch,self.normal_patch,self.environment_patch,self.output_patch]:p.stop()
        self.tmp.cleanup()

    def capture_pool(self,data=None):
        token=deep.start(str(uuid.uuid4())); trace_token=diag._current.set(diag.Trace())
        try:
            diag.begin_attempt(1)
            result=candidate_pool(data or rejected_pool(),'reading','B1',SOURCE,'standard')
            trace=copy.deepcopy(diag._current.get().data)
        finally:
            deep.finish(token);diag._current.reset(trace_token)
        paths=list(self.directory.glob('*.json'))
        return result,trace,json.loads(paths[-1].read_text()) if paths else None

    def test_disabled_by_default_and_parent_flag_required(self):
        self.assertFalse(Settings.model_fields['GENERATION_DEEP_DIAGNOSTICS'].default)
        for normal,private in [(True,False),(False,True),(False,False)]:
            with patch.object(settings,'GENERATION_DIAGNOSTICS',normal),patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',private):
                self.assertIsNone(deep.start(str(uuid.uuid4())))
        self.assertFalse(self.directory.exists())

    def test_production_never_writes_even_with_both_flags(self):
        for environment in ['production','PRODUCTION','staging','development','DEVELOPMENT','']:
            with patch.object(settings,'APP_ENV',environment):self.assertIsNone(deep.start(str(uuid.uuid4())))
        self.assertFalse(self.directory.exists())

    def test_only_test_environment_can_explicitly_capture_synthetic_fixtures(self):
        for environment in ['test']:
            with patch.object(settings,'APP_ENV',environment):self.capture_pool()
        self.assertEqual(len(list(self.directory.glob('*.json'))),1)
        self.assertFalse((self.directory/'.capture.lock').exists())

    def test_private_candidate_schema_and_normal_metadata_separation(self):
        _,normal,capture=self.capture_pool()
        self.assertEqual(len(capture['rejected_candidates']),1)
        record=capture['rejected_candidates'][0]
        self.assertEqual(record['attempt'],1)
        self.assertEqual(record['primary_category'],'ANSWER_NOT_SUPPORTED')
        self.assertEqual(record['secondary_category'],'ANSWER_LEXICAL_SUPPORT_LOW')
        self.assertEqual(record['correct_option'],'An unsupported rocket')
        self.assertEqual(len(record['options']),4)
        self.assertEqual(record['source']['answer_anchors'],['rocket','unsupported'])
        self.assertTrue(record['source']['visited'])
        self.assertFalse(record['passage']['visited'])
        self.assertEqual(record['source']['clauses'][0]['resolved_names'],['maya'])
        self.assertEqual(record['membership'],{'source_quote_in_source':True,'passage_quote_in_displayed_passage':True})
        self.assertIn('no_matching_clause',[step['step'] for step in record['decision_path']])
        for private in [SOURCE,'rocket','source_quote','correct_index','Maya']:
            self.assertNotIn(private,json.dumps(normal))

    def test_membership_failure_snapshot_and_no_complete_pdf(self):
        data=output();data['questions'][0]['evidence']['source_quote']='Absent educational excerpt.'
        _,_,capture=self.capture_pool(data)
        record=capture['rejected_candidates'][0]
        self.assertEqual(record['primary_category'],'EVIDENCE_NOT_IN_SOURCE')
        self.assertFalse(record['membership']['source_quote_in_source'])
        self.assertFalse(record['source']['visited'])
        self.assertNotIn('source_context',json.dumps(capture))
        self.assertNotIn('material_text',json.dumps(capture))

    def test_secret_and_identity_redaction_and_unknown_fields_ignored(self):
        token=deep.start('00000000-0000-4000-8000-000000000123')
        try:
            deep.exclude_auth({'id':'11111111-1111-1111-1111-111111111111','email':'fixture@example.invalid',
                               'user_metadata':{'name':'Secret Student'}},'TOKEN_SENTINEL')
            data=rejected_pool();row=data['questions'][0]
            row['question']='Secret Student TOKEN_SENTINEL fixture@example.invalid'
            row['options'][0]='eyJabc.def.ghi https://storage.invalid/private?token=SECRET_URL'
            row['evidence']['answer_support']='Authorization: Bearer HEADER_SENTINEL\npassword=PASSWORD_SENTINEL\nrefresh_token=REFRESH_SENTINEL\nCookie=COOKIE_SENTINEL'
            row['headers']={'Authorization':'UNKNOWN_HEADER_SECRET'}
            row['provider_body']='UNKNOWN_PROVIDER_SECRET'
            deep.attempt(1);deep.begin_candidate(row,data['passage'],['detail']);deep.rejected('ANSWER_NOT_SUPPORTED')
        finally:deep.finish(token)
        serialized=next(self.directory.glob('*.json')).read_text()
        for forbidden in ['Secret Student','Secret','Student','TOKEN_SENTINEL','fixture@example.invalid','11111111-',
                          'eyJabc','def','ghi','storage.invalid','SECRET_URL','HEADER_SENTINEL','PASSWORD_SENTINEL',
                          'REFRESH_SENTINEL','COOKIE_SENTINEL','UNKNOWN_HEADER_SECRET','UNKNOWN_PROVIDER_SECRET']:
            self.assertNotIn(forbidden,serialized)

    def test_configured_keys_cannot_enter_excerpts_or_anchors(self):
        with patch.object(settings,'OPENAI_API_KEY','KEY_SENTINEL'),patch.object(settings,'SUPABASE_SERVICE_ROLE_KEY','ROLE_SENTINEL'):
            data=rejected_pool();data['questions'][0]['options'][0]='KEY_SENTINEL ROLE_SENTINEL'
            self.capture_pool(data)
        serialized=next(self.directory.glob('*.json')).read_text()
        self.assertNotIn('KEY_SENTINEL',serialized);self.assertNotIn('ROLE_SENTINEL',serialized)

    def test_candidate_string_and_byte_limits(self):
        token=deep.start(str(uuid.uuid4()))
        try:
            deep.attempt(1)
            row=output()['questions'][0]
            row['question']='q'*5000;row['options']=['o'*1000]*4
            row['evidence']['source_quote']='x'*10000
            for _ in range(50):
                deep.begin_candidate(row,'p'*10000,['detail']);deep.rejected('ANSWER_NOT_SUPPORTED')
        finally:deep.finish(token)
        path=next(self.directory.glob('*.json'));data=json.loads(path.read_text())
        self.assertLessEqual(path.stat().st_size,deep.MAX_BYTES)
        self.assertLessEqual(len(data['rejected_candidates']),deep.MAX_CANDIDATES)
        self.assertTrue(data['truncated'])
        for record in data['rejected_candidates']:
            self.assertLessEqual(len(record['question']),1000)
            self.assertLessEqual(len(record['source_quote']),3000)
            self.assertTrue(all(len(option)<=500 for option in record['options']))

    def test_only_one_request_capture_at_a_time(self):
        token=deep.start(str(uuid.uuid4()))
        self.assertIsNotNone(token)
        self.assertIsNone(deep.start(str(uuid.uuid4())))
        deep.finish(token)
        next_token=deep.start(str(uuid.uuid4()));self.assertIsNotNone(next_token);deep.finish(next_token)

    def test_io_failure_never_changes_http_response_or_leaks_exception(self):
        baseline,_,_,_=metadata_tests.DiagnosticTests().route(response=completion(rejected_pool()))
        original=Path.open
        def fail_json(path,*args,**kwargs):
            if path.suffix=='.json':raise OSError('PRIVATE_IO_SECRET')
            return original(path,*args,**kwargs)
        with patch.object(Path,'open',fail_json):actual,_,_,_=metadata_tests.DiagnosticTests().route(response=completion(rejected_pool()))
        self.assertEqual(actual.status_code,baseline.status_code)
        self.assertEqual(actual.json(),baseline.json())
        self.assertNotIn('PRIVATE_IO_SECRET',actual.text)
        self.assertFalse((self.directory/'.capture.lock').exists())

    def test_start_and_observer_failures_cannot_change_decisions(self):
        self.directory.parent.joinpath('private').write_text('blocked directory')
        response,_,_,_=metadata_tests.DiagnosticTests().route()
        self.assertEqual(response.status_code,200)
        self.directory.unlink()
        token=deep.start(str(uuid.uuid4()))
        try:
            deep.begin_candidate(output()['questions'][0],SOURCE,['detail'])
            deep.observe('source',lambda:1/0)
            supported_answer('What does John carry?','A book','John carries a book.','John carries a book.')
        finally:deep.finish(token)

    def test_generation_http_prompt_call_count_and_persistence_parity(self):
        # The route now downloads native PDF bytes, not a local text window.
        # Keep legacy selector parity tests below, but exercise the current
        # route with the actual native SDK mock and its mandatory reviewer.
        from test_reading_native_pdf import Harness
        for rejected in (False,True):
            outcomes=[]
            for enabled in [False,True]:
                with patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',enabled),Harness() as harness:
                    if rejected:harness.decision.update(verdict='UNSUPPORTED',pdf_support=False)
                    response=harness.generate()
                    self.assertEqual(response.status_code,422 if rejected else 200)
                    self.assertEqual(len(harness.calls),4 if rejected else 2)
                    self.assertEqual(harness.row is None,rejected)
                    outcomes.append((response.status_code,response.json(),harness.calls,harness.row))
            self.assertEqual(outcomes[0],outcomes[1])

    def test_all_calibration_candidate_decisions_unchanged(self):
        results=[]
        for enabled in [False,True]:
            with patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',enabled):token=deep.start(str(uuid.uuid4()))
            decisions=[]
            try:
                for _,q,a,e in POSITIVE+NEGATIVE:
                    deep.begin_candidate({'question':q,'options':[a,'b','c','d'],'correct_index':0,
                        'evidence':{'source_quote':e,'passage_quote':e}},e,['detail'])
                    try:supported_answer(q,a,e,e,e);decisions.append(None)
                    except ValueError as exc:
                        decisions.append((type(exc).__name__,str(exc),exc.diagnostic_category))
                        deep.rejected(exc.diagnostic_category)
            finally:deep.finish(token)
            results.append(decisions)
        self.assertEqual(results[0],results[1])

    def test_private_directory_is_git_ignored(self):
        root=Path(__file__).resolve().parents[2]
        self.assertIn('backend/.diagnostics/',(root/'.gitignore').read_text())

    def test_seventeen_candidate_real_trace_shape_captures_all_rejections(self):
        # Historical lexical diagnostics are still exercised directly; live
        # Reading uses semantic preparation and never claims these as semantics.
        from app.services.exercise_design import candidate_pool
        data=output();data['questions'][0]['options'][0]='Unsupported rocket'
        token=deep.start(str(uuid.uuid4()))
        try:
            _,_,pool=candidate_pool(data,'reading','B1',SOURCE,'standard')
        finally:deep.finish(token)
        self.assertEqual(len(pool),4)
        capture=json.loads(next(self.directory.glob('*.json')).read_text())
        self.assertEqual(capture['rejected_candidates'][0]['primary_category'],'ANSWER_NOT_SUPPORTED')

    def test_source_success_passage_failure_is_observed_independently(self):
        token=deep.start(str(uuid.uuid4()))
        try:
            row={'question':'What did John buy?','options':['Five books','a','b','c'],'correct_index':0,
                 'evidence':{'source_quote':'John bought five books.','passage_quote':'John bought six books.'}}
            deep.begin_candidate(row,'John bought six books.',['detail'])
            with self.assertRaises(ValueError) as caught:supported_answer(row['question'],row['options'][0],row['evidence']['source_quote'],row['evidence']['passage_quote'])
            deep.rejected(caught.exception.diagnostic_category)
        finally:deep.finish(token)
        record=json.loads(next(self.directory.glob('*.json')).read_text())['rejected_candidates'][0]
        self.assertEqual(record['source']['selected_clause'],'John bought five books.')
        self.assertTrue(record['passage']['visited'])
        self.assertEqual(record['secondary_category'],'ANSWER_NUMBER_MISMATCH')
        self.assertEqual(record['passage']['clauses'][0]['numbers'],['6'])


