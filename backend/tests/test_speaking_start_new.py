"""Actual Start-New route validation and metadata-only diagnostics, offline."""
import copy
import json
import unittest
from unittest.mock import patch
from app.core import speaking_lifecycle_diagnostics as diag
from app.core.config import settings
from app.services import speaking_lifecycle as life, speaking_state as stt
import test_speaking_lifecycle as fixtures


class StartNewTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.LifecycleTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.traces=[]
        self.fixture.fixture.stack.enter_context(patch.object(settings,'APP_ENV','test'))
        self.fixture.fixture.stack.enter_context(patch.object(settings,'GENERATION_DIAGNOSTICS',True))
        self.fixture.fixture.stack.enter_context(patch.object(diag,'_emit',side_effect=lambda value:self.traces.append(copy.deepcopy(value))))

    def request(self,body=None,content_type='application/json'):
        if body is None:body={'expected_session_id':fixtures.SESSION,'action_id':fixtures.ACTION}
        return self.fixture.fixture.client.post('/api/ai/speaking/start-new/'+fixtures.MATERIAL,
            content=json.dumps(body),headers={'Content-Type':content_type})

    def test_original_browser_string_body_reproduces_422_before_lifecycle(self):
        response=self.request(content_type='text/plain;charset=UTF-8')
        self.assertEqual(response.status_code,422)
        self.assertEqual(response.json(),{'detail':'Please check the information and try again.'})
        self.assertEqual(self.fixture.writes,[]);self.fixture.fixture.access.assert_not_called()
        trace=self.traces[-1]
        self.assertEqual(trace['category'],'REQUEST_BODY_FORMAT_INVALID');self.assertEqual(trace['stage'],'REQUEST_VALIDATION')
        self.assertEqual(trace['unfinished_count_bucket'],'NOT_SCANNED')
        for key in ['material_present','expected_session_present','action_id_present']:self.assertTrue(trace[key])
        self.assertFalse(trace['retirement_started']);self.assertFalse(trace['replacement_authorized'])

    def test_correct_header_same_legacy_transcribed_payload_succeeds(self):
        old=copy.deepcopy(self.fixture.rows[0]['answers'])
        self.assertEqual(self.request().status_code,200)
        row=self.fixture.rows[0];self.assertTrue(life.abandoned(row));self.assertIsNone(row['score'])
        self.assertEqual(row['answers'][stt.KEY],old[stt.KEY])
        trace=self.traces[-1]
        for key in ['pending_found','pending_match','retirement_started','retirement_completed','replacement_authorized']:self.assertTrue(trace[key])
        self.assertEqual(trace['unfinished_count_bucket'],'1');self.assertEqual(trace['category'],'SUCCESS')
        self.fixture.fixture.provider.assert_not_called()

    def test_generated_legacy_without_lifecycle_marker_succeeds(self):
        self.fixture.rows[0].update(answers={},writing_text=None)
        self.assertEqual(self.request().status_code,200);self.assertTrue(life.abandoned(self.fixture.rows[0]))

    def test_request_validation_categories_never_write(self):
        cases=[({'expected_session_id':fixtures.SESSION},'ACTION_ID_INVALID'),
            ({'expected_session_id':fixtures.SESSION,'action_id':'invalid'},'ACTION_ID_INVALID'),
            ({'expected_session_id':'invalid','action_id':fixtures.ACTION},'EXPECTED_SESSION_INVALID'),
            ({'expected_session_id':fixtures.SESSION,'action_id':fixtures.ACTION,'PRIVATE_SENTINEL':'PRIVATE_SENTINEL'},'REQUEST_INVALID')]
        for body,category in cases:
            self.assertEqual(self.request(body).status_code,422);self.assertEqual(self.traces[-1]['category'],category)
        self.assertEqual(self.fixture.writes,[]);self.assertNotIn('PRIVATE_SENTINEL',json.dumps(self.traces))

    def test_stale_selection_rejected(self):
        response=self.request({'expected_session_id':fixtures.OTHER,'action_id':fixtures.ACTION})
        self.assertEqual(response.status_code,409);self.assertEqual(self.traces[-1]['category'],'EXPECTED_SESSION_STALE')
        self.assertEqual(self.fixture.writes,[])

    def test_persisted_action_reuse_rejected(self):
        original=self.fixture.select
        def select(table,params):return [{'action_id':fixtures.ACTION}] if table=='practice_generation_actions' else original(table,params)
        with patch('app.services.speaking_lifecycle.supabase_select',side_effect=select):response=self.request()
        self.assertEqual(response.status_code,409);self.assertEqual(self.traces[-1]['category'],'ACTION_ALREADY_USED')
        self.assertEqual(self.fixture.writes,[])

    def test_replay_is_canonical_not_second_retirement(self):
        first=self.request();second=self.request({'expected_session_id':fixtures.SESSION,'action_id':fixtures.SECOND})
        self.assertEqual(first.json(),second.json());self.assertEqual(len(self.fixture.writes),1)
        self.assertFalse(self.traces[-1]['retirement_started']);self.assertTrue(self.traces[-1]['replacement_authorized'])

    def test_cas_failure_never_authorizes(self):
        with patch('app.services.speaking_lifecycle.supabase_update_one',return_value=None):response=self.request()
        self.assertEqual(response.status_code,409);trace=self.traces[-1]
        self.assertEqual(trace['category'],'CAS_RETIRE_FAILED');self.assertFalse(trace['replacement_authorized'])
        self.assertFalse(trace['retirement_completed']);self.fixture.fixture.provider.assert_not_called()

    def test_ambiguous_write_error_safe_category(self):
        with patch('app.services.speaking_lifecycle.supabase_update_one',side_effect=RuntimeError('PRIVATE_SENTINEL')):response=self.request()
        self.assertEqual(response.status_code,502);self.assertEqual(self.traces[-1]['category'],'CAS_RETIRE_AMBIGUOUS')
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(self.traces));self.assertFalse(self.traces[-1]['replacement_authorized'])

    def test_diagnostic_privacy_fixed_keys_and_context_reset(self):
        self.request()
        allowed={'request_id','stage','category','unfinished_count_bucket','http_status',*diag.FLAGS}
        self.assertTrue(set(self.traces[-1])<=allowed)
        encoded=json.dumps(self.traces)
        for private in [fixtures.SESSION,fixtures.ACTION,fixtures.MATERIAL,fixtures.USER,self.fixture.fixture.row.get('writing_text','')]:
            if private:self.assertNotIn(private,encoded)
        self.assertIsNone(diag._current.get())

    def test_disabled_production_and_broken_sink_preserve_behavior(self):
        with patch.object(settings,'APP_ENV','production'):self.assertEqual(self.request().status_code,200)
        self.assertEqual(self.traces,[])
        with patch.object(diag,'_emit',side_effect=RuntimeError('PRIVATE_SENTINEL')):self.assertEqual(self.request().status_code,200)

    def test_observe_rejects_content_ids_and_unknown_categories(self):
        trace={};token=diag._current.set(trace)
        try:
            diag.observe(session_id='PRIVATE_SENTINEL',category='PRIVATE_SENTINEL',answers={'private':1},retirement_started='PRIVATE_SENTINEL')
            self.assertEqual(trace,{})
        finally:diag._current.reset(token)
