"""Inactive V1 draft parity and V3 alternatives; synthetic, never live services."""
import copy, hashlib, importlib.util, json, os, re, unittest
from pathlib import Path
from unittest.mock import patch
from app.services import semantic_review_contract as current_review
from app.services import listening_source as source, listening_spoken as spoken
from test_reading_native_pdf import Harness as ReadingHarness
from test_listening_native_pdf import Harness as ListeningHarness

ROOT=Path(__file__).resolve().parents[2]
DRAFT=ROOT/'docs/proposals/reading-review-text-v2.py'
SQL=ROOT/'docs/proposals/reading-review-text-v2.draft.sql'
CORPUS=json.loads((ROOT/'backend/tests/fixtures/validator_remaining_language_corpus.json').read_text(encoding='utf-8'))
spec=importlib.util.spec_from_file_location('reading_review_v2_review_draft',DRAFT)
draft=importlib.util.module_from_spec(spec);spec.loader.exec_module(draft)

def alternative(text, *, whole=False, kind='current'):
    if kind=='current':return source._language_ok(text,whole=whole)
    letters=[c for c in text if c.isalpha()]
    if not letters or sum(c.isascii() for c in letters)/len(letters)<.90:return False
    words=source._words(text); english=sum(w in source.ENGLISH for w in words)
    foreign=sum(w in source.FOREIGN and w not in source.ENGLISH for w in words)
    if foreign>=2 and foreign>=english:return False
    if not whole:return bool(words) and foreign/len(words)<.20
    if len(words)<source.MIN_WORDS or foreign/len(words)>=.08:return False
    if kind=='ratio_06_experiment':return english>=3 and english/len(words)>=.06
    if kind=='count_only_experiment':return english>=3
    if kind=='delegate_language_experiment':return True
    raise AssertionError(kind)

def benchmark():
    results={}
    for kind in ('current','ratio_06_experiment','count_only_experiment','delegate_language_experiment'):
        decisions=[]
        for row in CORPUS:
            with patch.object(spoken,'_language_ok',side_effect=lambda text,whole=False:alternative(text,whole=whole,kind=kind)):
                try:spoken.validate_generated_script(row['text']);accepted=True;reason=None
                except spoken.ScriptInvalid as error:accepted=False;reason=error.script_reason
            decisions.append({'id':row['id'],'kind':row['kind'],'level':row['level'],
                'accepted_structurally':accepted,'expected_format':row['expected_format'],'reason':reason})
        results[kind]={'true_positive':[r['id'] for r in decisions if r['expected_format'] and r['accepted_structurally']],
                       'false_rejection':[r['id'] for r in decisions if r['expected_format'] and not r['accepted_structurally']],
                       'false_acceptance':[r['id'] for r in decisions if not r['expected_format'] and r['accepted_structurally']],
                       'decisions':decisions}
    return results

class RemainingContractTests(unittest.TestCase):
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
        import validator_hardening_preservation_support as preservation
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
                self.assertIsNone(h.row);self.assertLessEqual(len(h.calls),4)

    def test_v3_corpus_comparison_rejects_unsafe_minimal_alternatives(self):
        self.assertEqual(len(CORPUS),40)
        self.assertEqual({r['level'] for r in CORPUS},set(('A1','A2','B1','B2','C1','C2')))
        results=benchmark();baseline=results['current']
        self.assertTrue(baseline['false_rejection'])
        safe=[]
        for name,result in results.items():
            if name=='current':continue
            new_acceptance=set(result['false_acceptance'])-set(baseline['false_acceptance'])
            if len(result['true_positive'])>len(baseline['true_positive']) and not new_acceptance:safe.append(name)
        self.assertEqual(safe,[],'A new candidate needs independent review, not automatic activation')
        path=os.environ.get('ULEX_VALIDATOR_LANGUAGE_REPORT')
        if path:Path(path).write_text(json.dumps(results,indent=2),encoding='utf-8')

    def test_v3_whitespace_properties_do_not_rewrite_scripts(self):
        for row in CORPUS:
            if row['kind']!='english':continue
            outcomes=[]
            for separator in (' ','  ','\t','\u00a0','\r\n'):
                text=row['text'].replace(' ',separator);before=text
                # This property is about V3 language measurement. A physical
                # line containing only "class" has a separate artifact gate.
                accepted=source._language_ok(text,whole=True)
                self.assertEqual(text,before);outcomes.append(accepted)
            self.assertEqual(len(set(outcomes)),1,row['id'])

    def test_word_per_line_artifact_gate_is_distinct_from_language_heuristic(self):
        text=next(r['text'] for r in CORPUS if r['id']=='A1_english_1').replace(' ','\r\n')
        self.assertTrue(source._language_ok(text,whole=True))
        with self.assertRaises(spoken.ScriptInvalid) as caught:spoken.validate_generated_script(text)
        self.assertEqual(caught.exception.script_reason,'SCRIPT_METADATA_OR_LIST')
        # Scope separation: do not change markup safety to improve V3 counts.

    def test_v3_boundary_and_property_nonce_family_exposes_ratio_only_gap(self):
        for count in range(26,61):
            text='The '+' '.join('zorbplex' for _ in range(count))+' is zarg and quux. Blorf fizz zarg quux.'
            self.assertFalse(source._language_ok(text,whole=True))
            self.assertTrue(alternative(text,whole=True,kind='count_only_experiment'))
        for text in ('', 'x'*59, ('word '*601).strip(), 'The report states that\n\nThe class studies the report.'):
            with self.subTest(text_length=len(text)),self.assertRaises(spoken.ScriptInvalid):spoken.validate_generated_script(text)

    def test_v3_relaxation_can_cost_more_without_proving_language(self):
        gibberish=next(r['text'] for r in CORPUS if r['id']=='nonce_0')
        counts=[]
        for relax in (False,True):
            with ListeningHarness('C2') as h:
                h.data['script']=gibberish
                for q in h.data['questions']:q['evidence']=gibberish[:100]
                h.decision.update(verdict='UNSUPPORTED',script_factual=False)
                if relax:
                    with patch.object(spoken,'_language_ok',side_effect=lambda text,whole=False:alternative(text,whole=whole,kind='count_only_experiment')):
                        response=h.generate()
                else:response=h.generate()
                self.assertEqual(response.status_code,422);self.assertIsNone(h.row);counts.append(len(h.calls))
        self.assertEqual(counts,[2,4])
