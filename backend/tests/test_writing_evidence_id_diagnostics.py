"""Typed safe diagnostics at real rejection boundaries; no live providers."""
import copy
import json
import unittest
from dataclasses import replace
from unittest.mock import patch
from app.services import writing_coverage_evidence as e, writing_v3 as v3
from app.core import writing_evaluation_diagnostics as d, evaluation_diagnostics as base
import test_writing_representative_evidence as h

MARKER='SYNTHETIC_UNLOGGABLE_DIAGNOSTIC_SENTINEL'


def invalid(kind):
    def output(body):
        value=h.candidate(body);row=value['coverage'][0]
        if kind=='missing':row.pop('evidence_id')
        elif kind=='type':row['evidence_id']={'private':MARKER}
        elif kind=='format':row['evidence_id']=MARKER
        elif kind=='unknown':row['evidence_id']='we_'+'0'*32
        elif kind=='foreign':row['evidence_id']=e.build(h.fixture.ANSWER).spans[0].id
        return value
    return output


class DiagnosticsTests(unittest.TestCase):
    def test_distinct_id_reasons_actual_sdk_both_attempts_no_content(self):
        for kind,suffix in [('missing','MISSING'),('type','MALFORMED'),('format','MALFORMED'),
                            ('unknown','UNKNOWN'),('foreign','UNKNOWN')]:
            with self.subTest(kind=kind):
                result,sent,options,trace=h.run_sdk([invalid(kind),invalid(kind)])
                self.assertIsInstance(result,v3.AssessmentUncertain)
                self.assertEqual(len(sent),2);self.assertEqual(options,[{'max_retries':0,'timeout':60.0}])
                self.assertEqual([r['attempt'] for r in trace['writing_feedback_attempts']],[1,2])
                for row in trace['writing_feedback_attempts']:
                    self.assertEqual(row['reason_code'],'COVERAGE_EVIDENCE_ID_'+suffix)
                    self.assertEqual(row['checkpoint'],'EVIDENCE_ID_RESOLVE')
                    self.assertEqual(row['field'],'coverage.evidence_id')
                    self.assertTrue(row['json_decoded']);self.assertFalse(row['assessment_validated'])
                    self.assertFalse(row['persistence_reached'])
                text=json.dumps(trace)
                self.assertNotIn(MARKER,text);self.assertNotIn(h.fixture.ANSWER,text)
                body=json.loads(sent[0]['messages'][1]['content'])
                self.assertTrue(all(s['id'] not in text and s['text'] not in text for s in body['coverage_evidence']))

    def test_binding_and_offset_provenance_have_typed_reason(self):
        catalog=e.build(h.fixture.ANSWER)
        for broken in (replace(catalog,answer=MARKER),
                       replace(catalog,spans=(replace(catalog.spans[0],start=1),)+catalog.spans[1:])):
            with patch.object(e,'build',return_value=broken):
                result,_,_,trace=h.run_sdk([h.candidate,h.candidate])
            self.assertIsInstance(result,v3.AssessmentUncertain)
            for row in trace['writing_feedback_attempts']:
                self.assertEqual(row['reason_code'],'COVERAGE_EVIDENCE_PROVENANCE_INVALID')
                self.assertEqual(row['checkpoint'],'EVIDENCE_PROVENANCE_VALIDATE')
                self.assertEqual(row['field'],'coverage_evidence.catalog')
            self.assertNotIn(MARKER,json.dumps(trace))

    def test_empty_catalog_actual_builder_before_client_without_attempt(self):
        answer=' '.join(['x'*251]*20)
        result,sent,options,trace=h.run_sdk([],answer=answer)
        self.assertIsInstance(result,e.EvidenceFailure);self.assertEqual(sent,[]);self.assertEqual(options,[])
        self.assertNotIn('attempts',trace);self.assertNotIn('writing_feedback_attempts',trace)
        row=trace['writing_pre_provider_failure']
        self.assertIsNone(row['attempt']);self.assertFalse(row['provider_started'])
        self.assertEqual(row['reason_code'],'COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE')
        self.assertEqual(row['checkpoint'],'EVIDENCE_CATALOG_BUILD')
        self.assertFalse(row['persistence_reached']);self.assertIsNone(row['assessment_validated'])
        self.assertNotIn(answer,json.dumps(trace))

    def test_rejected_inputs_and_fixed_public_messages_remain_valueerrors(self):
        for answer,message in [('', 'Invalid Writing evidence catalog input.'),
                               ('x'*251,'Writing evidence catalog is unavailable.')]:
            with self.assertRaises(ValueError) as caught:e.build(answer)
            self.assertEqual(str(caught.exception),message)
            self.assertEqual(caught.exception.reason,'COVERAGE_EVIDENCE_CATALOG_UNAVAILABLE')

    def test_no_arbitrary_message_classification_or_reason_leak(self):
        trace={};token=base._current.set(trace)
        try:
            d.evidence_failure(ValueError('Writing evidence catalog is unavailable.'))
            d.evidence_failure(e.EvidenceFailure(MARKER,MARKER))
            self.assertEqual(trace,{})
            obs=d.FeedbackObservation();before=obs.code
            d.evidence_failure(ValueError(MARKER),observation=obs)
            self.assertEqual(obs.code,before)
        finally:base._current.reset(token)

    def test_diagnostics_failure_cannot_change_invalid_or_valid_outcomes(self):
        with patch.object(d,'evidence_failure',side_effect=RuntimeError(MARKER)):
            result,_,_,_=h.run_sdk([h.candidate]);self.assertNotIsInstance(result,Exception)
            result,sent,_,_=h.run_sdk([invalid('unknown'),invalid('unknown')])
            self.assertIsInstance(result,v3.AssessmentUncertain);self.assertEqual(len(sent),2)
            result,sent,options,_=h.run_sdk([],answer=' '.join(['x'*251]*20))
            self.assertIsInstance(result,e.EvidenceFailure);self.assertEqual(sent,[]);self.assertEqual(options,[])

    def test_valid_result_unchanged_with_observer_disabled(self):
        result,_,_,_=h.run_sdk([h.candidate])
        with patch.object(d,'evidence_failure',return_value=None):other,_,_,_=h.run_sdk([h.candidate])
        self.assertEqual(result.review,other.review)
        self.assertTrue(v3.valid_saved(result.review))


if __name__=='__main__':unittest.main()
