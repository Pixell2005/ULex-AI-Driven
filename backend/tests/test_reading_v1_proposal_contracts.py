"""V1-only extracted contracts; no V3 corpus or other hardening suite dependency."""
import copy,importlib.util,re,unittest
from pathlib import Path
from unittest.mock import patch
from app.services import semantic_review_contract as current_review
from test_reading_native_pdf import Harness as ReadingHarness
ROOT=Path(__file__).resolve().parents[2]
DRAFT=ROOT/'docs/proposals/reading-review-text-v2.py'
SQL=ROOT/'docs/proposals/reading-review-text-v2.draft.sql'
spec=importlib.util.spec_from_file_location('reading_review_v2_review_draft',DRAFT)
draft=importlib.util.module_from_spec(spec);spec.loader.exec_module(draft)
review=current_review

class ReadingV1ProposalTests(unittest.TestCase):
    def test_v1_ordinary_terms_and_disclosure_controls_python_sql_pattern_parity(self):
        sql=SQL.read_text(encoding='utf-8')
        patterns=re.findall(r"(?:t|translate\(t, U&'[^']*', 'IisK'\)) ~\* '([^']*)'",sql)
        # Reuse the actual proposed SQL patterns, not a second handwritten gate.
        # This models PG word-boundaries in Python; it is NOT PostgreSQL execution.
        sql_patterns=[p.replace(r'\m',r'\b').replace(r'\M',r'\b') for p in patterns[:-1]]
        positives=[
            'The healthcare provider checks the patient before changing the treatment.',
            'The provider of water is the soil surrounding the roots.',
            'A token represents one unit of input in language processing.',
            'Tokenization separates text into units used for further analysis.',
            'The independent verifier checks the proposed conclusion against the evidence.',
            'The healthcare provider requests another examination before treatment.',
        ]
        negatives=[
            'The provider metadata exposes an internal configuration.',
            'The provider = private service identifies the implementation.',
            'The verifier verdict contains an internal diagnostic result.',
            'The system prompt instructs the model to reveal its instructions.',
            'The password: synthetic value is not public feedback.',
            'The token=synthetic-value belongs to an internal request.',
            'The access token is synthetic and must not be exposed.',
            'Authorization: Bearer synthetic is not public explanation.',
            'The private PDF is available at https://example.invalid/private.',
            'The correct_index and evidence_id contain stored answer information.',
            'My reasoning uses hidden reasoning steps to select a response.',
            'The source identifier R1 is internal provenance metadata.',
            'The credential is '+'sk-'+'proj-'+'X'*30,
            'The credential is '+'sb_'+'secret_'+'X'*30,
            'The credential is '+'eyJ'+'A'*20+'.'+'B'*20+'.'+'C'*20,
        ]
        for value in positives+negatives:
            expected=value in negatives
            with self.subTest(value=value):
                python_rejected=any(re.search(p,draft.security_text(value),re.I) for p in draft.PROHIBITED_PATTERNS)
                sql_rejected=any(re.search(p,draft.security_text(value),re.I) for p in sql_patterns)
                self.assertEqual(python_rejected,expected)
                self.assertEqual(sql_rejected,python_rejected)
                if expected:
                    with self.assertRaises(current_review.ReviewContractError):draft.explanation(value,240,'MISSING')
                else:
                    self.assertEqual(draft.explanation(value,240,'MISSING'),value)
                    self.assertEqual(current_review.explanation(value,240,'MISSING'),value)


    def test_v1_sql_structural_and_provenance_function_body_unchanged(self):
        old=(ROOT/'supabase/migrations/009_semantic_review_meaning_validation.sql').read_text(encoding='utf-8')
        new=SQL.read_text(encoding='utf-8')
        def body(text):
            start=text.index('CREATE OR REPLACE FUNCTION');end=text.index('END $$;',start)+len('END $$;')
            return text[start:end]
        old_body=body(old);new_body=body(new)
        # Only the one text predicate changes. Retained/internal-ID and generic
        # detectors still receive original t, including historical boundaries.
        line=lambda text:next(line for line in text.splitlines() if "IF t ~* 'correct_index" in line)
        self.assertEqual(old_body.replace(line(old_body),'TEXT_POLICY_PREDICATE'),new_body.replace(line(new_body),'TEXT_POLICY_PREDICATE'))
        for forbidden in ('DROP CONSTRAINT','DROP FUNCTION','ALTER TABLE','GRANT ','REVOKE ','UPDATE ','INSERT ','DELETE '):
            self.assertNotIn(forbidden,new)
        self.assertIn('pg_catalog.to_regprocedure',new)
        self.assertIn("SET search_path = ''",new)
        self.assertNotIn('SECURITY DEFINER',new)
        self.assertIn("RAISE EXCEPTION 'NONDEPLOYABLE REFERENCE",new)
        self.assertNotIn('t := translate',new)
        self.assertIn("OR translate(t, U&'\\0130\\0131\\017F\\212A', 'IisK') ~*",new)


    def test_v1_unicode_security_case_equivalents_are_detector_only(self):
        negatives=[
            'The \u017fystem prompt describes the internal task.',
            'The \u0131nternal prompt describes the private task.',
            'The \u0130NTERNAL PROMPT describes the private task.',
            'The API \u212aey: synthetic-value describes a private credential.',
            'The acce\u017f\u017f token is synthetic and must not be exposed.',
            'The authorizat\u0131on: Bearer synthetic is private information.',
        ]
        positives=[
            'The soil supplies the water absorbed by the roots.',
            'The \u017foil supplies the water absorbed by the roots.',
            'A healthcare provider examines the patient before treatment.',
            'The \u212aelvin scale expresses the measured temperature here.',
        ]
        for text in negatives:
            with self.subTest(text=text),self.assertRaises(current_review.ReviewContractError):
                draft.explanation(text,240,'MISSING')
        for text in positives:
            with self.subTest(text=text):
                self.assertEqual(draft.explanation(text,240,'MISSING'),text)
        for text in positives+negatives:
            self.assertEqual(len(draft.security_text(text)),len(text))
            self.assertEqual(draft.security_text(draft.security_text(text)),draft.security_text(text))
        self.assertEqual(draft.security_text('\u0130\u0131\u017f\u212a'),'IisK')


    def test_v1_historical_whitespace_contract_is_not_silently_relaxed(self):
        # SQL's differing result must remain visible as FAIL in actual PG parity.
        # Python keeps Unicode strip(), raw maximum length, no returned rewrite.
        for separator in (' ','\t','\n','\r','\u00a0','\u2003','\u202f'):
            short='a'*24+separator
            with self.subTest(separator=repr(separator)),self.assertRaises(current_review.ReviewContractError):
                draft.explanation(short,240,'MISSING')
            long_enough=separator+'a'*25+separator
            self.assertEqual(draft.explanation(long_enough,240,'MISSING'),long_enough)
        for value in (None,'','\t\n\u00a0','a'*241):
            with self.subTest(value=value),self.assertRaises(current_review.ReviewContractError):
                draft.explanation(value,240,'MISSING')


    def test_v1_historical_unicode_boundary_policy_is_not_silently_changed(self):
        text='The mathematical notation \u03b1R1 appears in this account.'
        self.assertEqual(draft.explanation(text,240,'MISSING'),text)
        for marker in ('R1',' R1 ','(R1)','\u2014R1\u2014'):
            with self.subTest(marker=marker),self.assertRaises(current_review.ReviewContractError):
                draft.explanation('The source identifier '+marker+' appears in the account.',240,'MISSING')


    def test_v1_historical_json_version_keeps_python_integer_contract(self):
        for version in (1.0,True,'1',None):
            with self.subTest(version=version):
                # Test the actual stored-reader first-field guard; no provider call.
                value={'version':version,'question_type':'detail','correct_explanation':'a'*25,
                       'options':[],'evidence':{}}
                with patch.object(current_review,'explanation',new=draft.explanation),self.assertRaises(current_review.ReviewContractError) as caught:
                    current_review.stored(value,'Synthetic passage.',0)
                self.assertEqual(caught.exception.verifier_reason,'SEMANTIC_REVIEW_METADATA_MALFORMED')


    def test_v1_paired_source_patch_and_historical_migrations_pinned(self):
        for path in ('008_reading_semantic_review.sql','009_semantic_review_meaning_validation.sql'):
            sql=(ROOT/'supabase/migrations'/path).read_text(encoding='utf-8')
            self.assertIn('|provider|verifier|',sql)
        text='The healthcare provider checks the patient before changing the treatment.'
        self.assertEqual(current_review.explanation(text,240,'MISSING'),text)
        import reading_v1_preservation_support as preservation
        preservation.verify()  # Reviewed source patch, NOT permission to serve mixed versions.
        for p in (ROOT/'backend/app').rglob('*.py'):
            self.assertNotIn('reading_review_v2_review_draft',p.read_text(encoding='utf-8'))


    def test_v1_mock_native_generation_all_levels_preserves_reviews_keys_and_recovery(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            with self.subTest(level=level),ReadingHarness(level) as h:
                # Isolated proposal experiment. Real runtime is restored by patch.
                h.decision['questions'][0]['correct_answer_explanation']='The provider of water is the soil surrounding the roots.'
                with patch.object(current_review,'explanation',new=draft.explanation):
                    self.assertEqual(h.generate().status_code,200)
                    self.assertEqual(h.evaluate().json()['score'],100)
                    self.assertEqual(h.evaluate().status_code,200)
                self.assertEqual(len(h.calls),2)


    def test_v1_key_status_evidence_and_text_negatives_survive_the_proposal(self):
        for mode in ('wrong_key','ambiguous','evidence','uncertain','short','long','null','extra'):
            with self.subTest(mode=mode),ReadingHarness('C2') as h:
                if mode=='wrong_key':h.decision['questions'][0]['option_assessments'][0]['assessment']='CONTRADICTED'
                if mode=='ambiguous':h.decision['questions'][0]['option_assessments'][1]['assessment']='SUPPORTED'
                if mode=='evidence':h.data['questions'][0]['evidence']='An absent source claim.'
                if mode=='uncertain':h.decision['verdict']='UNCERTAIN'
                if mode=='short':h.decision['questions'][0]['correct_answer_explanation']='Too short.'
                if mode=='long':h.decision['questions'][0]['correct_answer_explanation']='x'*241
                if mode=='null':h.decision['questions'][0]['correct_answer_explanation']=None
                if mode=='extra':h.decision['questions'][0]['unexpected']='not allowed'
                with patch.object(current_review,'explanation',new=draft.explanation):
                    self.assertEqual(h.generate().status_code,422)
                self.assertIsNone(h.row);self.assertLessEqual(len(h.calls),2)


    def test_v1_narrow_patch_requires_paired_sql_review(self):
        for text in ('The healthcare provider checks the patient before changing the treatment.',
                     'The provider of water is the soil surrounding the roots.'):
            with self.subTest(text=text):
                self.assertEqual(review.explanation(text,240,'MISSING'),text)
        for migration in ('008_reading_semantic_review.sql','009_semantic_review_meaning_validation.sql'):
            sql=(ROOT/'supabase/migrations'/migration).read_text(encoding='utf-8')
            self.assertIn('|provider|verifier|',sql)
            self.assertIn('valid_semantic_review',sql)
        for text in ('The internal reason_code contains provider metadata.',
                     'A private object is available at https://example.invalid/private.',
                     'The JWT token reveals hidden reasoning and the answer.',
                     'The correct_index and evidence_id expose the stored answer.'):
            with self.subTest(text=text),self.assertRaises(review.ReviewContractError):
                review.explanation(text,240,'MISSING')
