"""Current production functions, invented records and mocked SDK/DB only."""
import copy
import unittest
from unittest.mock import patch
from app.services import speaking_feedback as feedback
from app.services.speaking_saved_review import public_review
from app.services.learning_review import REVIEW_KEY
from app.services.speaking_state import KEY
import test_speaking_s3 as fixtures
import test_speaking_s4 as saved
import test_speaking_evaluation_422 as routes


class AudioClaimTests(unittest.TestCase):
    def test_content_topics_are_not_voice_assessments_in_any_feedback_field(self):
        topics=['Your plan explains the delivery of books clearly.',
                'You explain the pace of plant growth clearly.',
                'You explain how pitch affects a musical instrument.',
                'You describe the volume of water in the tank.',
                'The delivery of supplies takes two days.',
                'The story describes the timing of the harvest.']
        for text in topics:
            for field in ('feedback','strengths','improvements','improved_version','explanation'):
                data=fixtures.feedback()
                if field in ('strengths','improvements'):data[field]=[text]
                elif field=='explanation':data['criteria_reviews'][0][field]=text
                else:data[field]=text
                with self.subTest(text=text,field=field):
                    self.assertIsNotNone(feedback.parse(data,fixtures.TRANSCRIPT))

    def test_unsupported_acoustic_observations_still_reject(self):
        for text in ['Your pronunciation is clear.','Your pitch is appropriate.',
                     'Your speaking rate is steady.','Your delivery is smooth.',
                     'Your pauses are natural.','Your vocal confidence is good.',
                     'You sound confident.','Speak more slowly.',
                     'Improve your pacing.','Your voice volume is low.',
                     'Your waveform is smooth.','Your articulation is excellent.']:
            data=fixtures.feedback();data['feedback']=text
            with self.subTest(text=text),self.assertRaisesRegex(ValueError,'audio assessment'):
                feedback.parse(data,fixtures.TRANSCRIPT)


class DurableReviewTests(unittest.TestCase):
    setUp=saved.SavedReviewTests.setUp
    read=saved.SavedReviewTests.read
    request=saved.SavedReviewTests.request

    def test_positive_and_issue_quotes_are_exact_and_no_mutation(self):
        original=copy.deepcopy(self.row)
        review=self.row['answers'][REVIEW_KEY]
        review['criteria_reviews'][0]['evidence_from_student_answer']=fixtures.TRANSCRIPT[:35]
        before=copy.deepcopy(self.row)
        self.assertIsNotNone(public_review(review,self.row))
        self.assertEqual(self.row,before)
        issue=copy.deepcopy(review)
        issue['criteria_reviews'][1].update(issue='A language issue.',
            evidence_from_student_answer=fixtures.TRANSCRIPT[:35],
            correction='A suggested revision.',improved_example='An example revision.')
        self.assertIsNotNone(public_review(issue,self.row))
        for index in range(4):
            bad=copy.deepcopy(review)
            bad['criteria_reviews'][index]['evidence_from_student_answer']='Absent invented statement.'
            if index==1:
                bad['criteria_reviews'][index].update(issue='A claimed issue.',correction='A correction.',improved_example='A model example.')
            self.row['answers'][REVIEW_KEY]=bad
            result=self.request();self.assertEqual(result.status_code,200)
            self.assertIsNone(result.json()['review'])
            self.assertEqual(result.json()['score'],85)
        self.assertEqual(original['writing_text'],self.row['writing_text'])

    def test_strict_scores_receipts_and_missing_provenance_keep_basic_result(self):
        original=copy.deepcopy(self.row)
        changes=[lambda r:r.update(score=84),
                 lambda r:r.update(score=True),
                 lambda r:r['score_breakdown'].update(content=89),
                 lambda r:r['score_breakdown'].update(grammar=True),
                 lambda r:r['score_breakdown'].pop('grammar'),
                 lambda r:r['answers'][REVIEW_KEY]['criteria_reviews'][0].update(score=89),
                 lambda r:r['answers'].pop(KEY),
                 lambda r:r['answers'][KEY].update(text_sha256='invalid')]
        for change in changes:
            self.row=copy.deepcopy(original);change(self.row)
            before=copy.deepcopy(self.row)
            with self.subTest(change=changes.index(change)):
                result=self.request();self.assertEqual(result.status_code,502 if type(self.row['score']) is not int else 200)
                if type(self.row['score']) is not int:continue
                self.assertIsNone(result.json()['review'])
                self.assertEqual(self.row,before)

    def test_quote_unicode_offsets_and_250_limit_are_not_normalized(self):
        from speaking_test_support import established
        text='Café — plants grow. '+('a'*251)+'\nCafé — plants grow.'
        row=established(self.row,text)
        review=copy.deepcopy(self.row['answers'][REVIEW_KEY])
        for quote,valid in [('Café — plants grow.',True),('Cafe — plants grow.',False),
                            ('a'*250,True),('a'*251,False),('Café - plants grow.',False)]:
            review['criteria_reviews'][0]['evidence_from_student_answer']=quote
            with self.subTest(valid=valid,characters=len(quote)):
                self.assertEqual(public_review(review,row) is not None,valid)

    def test_get_and_completed_post_recovery_have_identical_public_details(self):
        from app.routes.evaluate import _completed_response,EvaluateRequest
        from test_phase16_security import IDENTITY,SESSION
        from speaking_test_support import RECEIPT
        self.row['answers'][REVIEW_KEY]['unknown_private_metadata']='PRIVATE_SENTINEL'
        self.row['answers'][REVIEW_KEY]['criteria_reviews'][0]['private']='PRIVATE_SENTINEL'
        get=self.request().json()
        with patch('app.routes.evaluate.supabase_get_one',side_effect=self.read),patch('app.services.speaking_state.require_owner'),patch('app.services.openai_service._get_client') as sdk:
            post=_completed_response(self.row,EvaluateRequest(session_id=SESSION,transcription_receipt=RECEIPT),IDENTITY)
        sdk.assert_not_called()
        self.assertEqual(post.review,get['review'])
        self.assertNotIn('PRIVATE_SENTINEL',str(post.model_dump()))
        self.row['answers'][REVIEW_KEY]['criteria_reviews'][0]['evidence_from_student_answer']='Absent quote.'
        with patch('app.routes.evaluate.supabase_get_one',side_effect=self.read),patch('app.services.speaking_state.require_owner'):
            post=_completed_response(self.row,EvaluateRequest(session_id=SESSION,transcription_receipt=RECEIPT),IDENTITY)
        self.assertIsNone(post.review)
        self.assertIsNone(self.request().json()['review'])


class ConfigurationFailureTests(unittest.TestCase):
    def test_client_setup_error_is_safe_502_and_never_persists_or_calls_provider(self):
        fixture=routes.EvaluationTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        before=copy.deepcopy(fixture.fixture.row)
        for error in (ValueError('PRIVATE_CONFIGURATION'),RuntimeError('PRIVATE_CONFIGURATION')):
            with patch('app.services.openai_service._get_client',side_effect=error) as factory:
                result=fixture.run_evaluation()
            self.assertEqual(result.status_code,502)
            self.assertNotIn('PRIVATE_CONFIGURATION',result.text)
            factory.assert_called_once_with(max_retries=0,timeout=60.0)
            fixture.calls.assert_not_called()
            self.assertEqual(fixture.fixture.row,before)
            trace=fixture.traces[-1]
            self.assertEqual(trace['category'],'PROVIDER_UNAVAILABLE')
            self.assertFalse(trace['persistence_reached'])


class ScopeTests(unittest.TestCase):
    def test_exact_delta_and_all_non_speaking_parser_branches_are_unchanged(self):
        import ast
        from speaking_phase3_test_support import ROOT,before_phase3,verify
        verify()
        name='backend/app/services/learning_review.py'
        current=(ROOT/name).read_bytes();old=before_phase3(name,current)
        def without_audio_filter(raw):
            tree=ast.parse(raw)
            parser=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='parse_corrective_feedback')
            nodes=[n for n in parser.body if isinstance(n,ast.If) and isinstance(n.test,ast.Name) and n.test.id=='speaking']
            self.assertEqual(len(nodes),1)
            parser.body.remove(nodes[0])
            return ast.dump(tree,include_attributes=False)
        self.assertEqual(without_audio_filter(current),without_audio_filter(old))


if __name__=='__main__':unittest.main()
