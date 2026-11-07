"""Narrow V1 policy, cross-reader compatibility and safe forward draft contracts."""
import ast,copy,json,re,unittest
from pathlib import Path
from unittest.mock import patch
from app.services import semantic_review_contract as contract
from app.services.learning_review import objective_review
from test_reading_native_pdf import Harness,SESSION
from test_semantic_review_metadata import rich,PASSAGE

ROOT=Path(__file__).resolve().parents[2]

def old_explanation():
    # Checked-in historical fixture, not ignored local artifacts or Git checkout.
    source=json.loads((ROOT/'docs/reading-semantic-review-meaning-baseline.json').read_text(encoding='utf-8'))['original_contract_source']
    node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='explanation')
    ns={'re':re,'fail':contract.fail}
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<historical-explanation>','exec'),ns)
    return ns['explanation']

class NarrowCompatibilityTests(unittest.TestCase):
    def test_colon_definitions_are_ordinary_terms_not_configuration_assignments(self):
        for text in (
            'Water provider: the local utility that delivers clean water.',
            'A model: a simplified representation of a real-world system.',
            'The student uses a token: a symbol representing one point.',
        ):
            with self.subTest(text=text):
                self.assertEqual(contract.explanation(text,240,'MISSING'),text)

    def test_retained_sql_predicate_is_exact_historical_pattern_minus_bare_terms(self):
        sql=(ROOT/'docs/proposals/reading-review-text-v2.forward.non-deployable.sql').read_text(encoding='utf-8')
        old=re.search(r'old_predicate text := \$old\$(.*?)\$old\$;',sql).group(1)
        new=re.search(r'new_predicate text := \$new\$(.*?)\$new\$;',sql).group(1)
        historical=old.replace('|provider|verifier|','|').replace('|token|','|')
        self.assertEqual(new.split(' OR translate',1)[0],historical)
        reference=(ROOT/'docs/proposals/reading-review-text-v2.draft.sql').read_text(encoding='utf-8')
        self.assertIn(historical,reference)
        self.assertNotIn(r'step \d+',reference)
        aggregate=(ROOT/'docs/proposals/reading-review-text-v2.preflight.sql').read_text(encoding='utf-8')
        self.assertNotIn(r'step \d+',aggregate)

    def test_colon_definitions_do_not_waive_independent_disclosure_checks(self):
        for text in (
            'The runtime model: a simplified representation of a real-world system.',
            'Internal provider: the local utility that delivers clean water.',
            'The provider: the backend service used by this application.',
            'A model: a runtime configuration for this request.',
            'A token: a private session credential for access.',
            'A model: a description of the system prompt.',
            'A model: a representation containing correct_index values.',
            'A model: a representation revealing evidence_id values.',
            'A token: a symbol carrying Authorization: Bearer synthetic.',
            'Water provider: the local utility; token=synthetic-value.',
            'The model: the hidden reasoning behind this answer.',
            'The token: a symbol with '+'sk-proj-'+'X'*30+'.',
            'The token: a symbol with '+'sb_secret_'+'X'*30+'.',
            'The token: a symbol with '+'eyJ'+'A'*20+'.'+'B'*20+'.'+'C'*20,
        ):
            with self.subTest(text=text),self.assertRaises(contract.ReviewContractError):
                contract.explanation(text,240,'MISSING')

    def test_ambiguous_colon_values_remain_fail_closed(self):
        for text in (
            'The provider: OpenAI identifies the service used here.',
            'The model: gpt-5.5 identifies the service used here.',
            'The token: abcdef0123456789abcdef0123456789 is assigned here.',
            'The model = a simplified representation of the physical system.',
            'The token=synthetic-value belongs to an internal request.',
            'The model:a simplified representation of the physical system.',
            'A model: a representation.',  # Too short/ambiguous, not a confident definition.
            'A token: a symbol representing one point',  # Unterminated definition.
            'A token: a symbol representing one point. A second value follows.',
        ):
            with self.subTest(text=text),self.assertRaises(contract.ReviewContractError):
                contract.explanation(text,240,'MISSING')

    def test_definition_format_boundaries_preserve_original_text(self):
        for text in (
            'A verifier: a person checking a conclusion.',
            'A model:\tan abstract account of a physical system.',
            'A token: the symbol shown in the exercise.  ',
        ):
            with self.subTest(text=text):
                self.assertEqual(contract.explanation(text,240,'MISSING'),text)

    def test_definition_format_acceptance_never_overrides_semantic_verifier(self):
        for verdict in ('UNSUPPORTED','UNCERTAIN'):
            with self.subTest(verdict=verdict),Harness('C2') as h:
                h.decision['questions'][0]['correct_answer_explanation']='A model: a simplified representation of a real-world system.'
                h.decision['verdict']=verdict
                self.assertEqual(h.generate().status_code,422)
                self.assertIsNone(h.row);self.assertEqual(len(h.calls),4)

    def test_ordinary_terms_change_only_the_bare_term_rejection(self):
        for text in (
            'The healthcare provider checks the patient before changing the treatment.',
            'The provider of water is the soil surrounding the roots.',
            'A token represents one unit of input in language processing.',
            'Tokenization separates text into units used for further analysis.',
            'The independent verifier checks the proposed conclusion against the evidence.',
            'The healthcare provider requests another examination before treatment.',
        ):
            with self.subTest(text=text):
                self.assertEqual(contract.explanation(text,240,'MISSING'),text)
                with self.assertRaises(contract.ReviewContractError):old_explanation()(text,240,'MISSING')

    def test_disclosure_negatives_including_unicode_and_internal_reasoning(self):
        for cue in ('provider metadata','verifier verdict','model = private-service',
                    'system prompt','developer instructions','internal model reasoning',
                    'internal verifier analysis','password: invented-value','token=synthetic',
                    'access token is synthetic','Authorization: Bearer synthetic',
                    '\u017fystem prompt','\u0131nternal prompt','API \u212aey: invented',
                    'correct_index','evidence_id','reason_code','source R1',
                    'hidden reasoning','https://example.invalid/private',
                    'sk-proj-'+'X'*30,'sb_secret_'+'X'*30,
                    'eyJ'+'A'*20+'.'+'B'*20+'.'+'C'*20):
            with self.subTest(cue=cue),self.assertRaises(contract.ReviewContractError):
                contract.explanation('The '+cue+' describes private implementation details.',240,'MISSING')

    def test_historical_generic_trim_id_and_return_rules_unchanged(self):
        source=json.loads((ROOT/'docs/reading-semantic-review-meaning-baseline.json').read_text())['original_contract_source']
        old=ast.parse(source);node=next(n for n in old.body if isinstance(n,ast.FunctionDef) and n.name=='explanation')
        pattern=ast.literal_eval(node.body[2].test.args[0])
        self.assertEqual(contract._REVIEW_RETAINED_PATTERN,pattern.replace('|provider|verifier|','|').replace('|token|','|'))
        for text in ('a'*24+'\t','a'*24+'\u00a0','a'*24+'\n','The source R1 is internal provenance metadata.'):
            with self.subTest(text=text),self.assertRaises(contract.ReviewContractError):contract.explanation(text,240,'MISSING')
        text='The mathematical notation \u03b1R1 appears in this account.'
        self.assertEqual(contract.explanation(text,240,'MISSING'),text)
        m=rich('detail');m['version']=1.0
        with self.assertRaises(contract.ReviewContractError):contract.stored(m,PASSAGE,0)

    def test_shared_policy_roundtrip_all_levels_evaluation_history_and_recovery(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            with self.subTest(level=level),Harness(level) as h:
                text=(
                    'Water provider: the local utility that delivers clean water.',
                    'A model: a simplified representation of a real-world system.',
                    'The student uses a token: a symbol representing one point.',
                )[('A1','A2','B1','B2','C1','C2').index(level)%3]
                h.decision['questions'][0]['correct_answer_explanation']=text
                generated=h.generate();self.assertEqual(generated.status_code,200)
                self.assertEqual(h.generate().json(),generated.json())
                h.lost_ack=True;result=h.evaluate();self.assertEqual(result.status_code,200)
                self.assertEqual(result.json()['score'],100)
                self.assertEqual(h.evaluate().json(),result.json())
                self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).json(),result.json())
                self.assertEqual(h.rows[0]['review_metadata']['correct_explanation'],text)
                self.assertEqual(len(h.calls),2);self.assertEqual(h.writes,1)

    def test_old_worker_with_new_policy_saved_snapshot_fails_without_rewriting(self):
        with Harness('C2') as h:
            h.decision['questions'][0]['correct_answer_explanation']='The provider of water is the soil surrounding the roots.'
            self.assertEqual(h.generate().status_code,200);self.assertEqual(h.evaluate().status_code,200)
            snapshot=copy.deepcopy(h.row)
            # An old worker called the strict V1 reader for the entire snapshot.
            # Swapping only the V1 text predicate would leave the new V2 reader active.
            with patch.object(contract,'explanation',new=old_explanation()), \
                 patch.object(contract,'saved',side_effect=lambda value, passage, key, **_: contract.stored(value, passage, key)):
                self.assertEqual(h.browser.get('/api/ai/review/'+SESSION).status_code,502)
                self.assertEqual(h.generate().status_code,502)
            self.assertEqual(h.row,snapshot);self.assertEqual(len(h.calls),2)

    def test_legacy_null_review_and_provenance_are_preserved(self):
        row={'question_index':0,'question_text':'Which resource supports plants?',
             'options':['Water','Stones','Clouds','Sand'],'correct_index':0,
             'reading_passage':'Water supports plants.','review_metadata':None}
        before=copy.deepcopy(row)
        result=objective_review([row],{'0':0},'reading')
        self.assertTrue(result['question_reviews'][0]['legacy_review']);self.assertEqual(row,before)
        m=rich('detail');before=copy.deepcopy(m)
        self.assertIs(contract.stored(m,PASSAGE,0),m);self.assertEqual(m,before)

    def test_forward_draft_is_non_deployable_and_replaces_one_predicate_only(self):
        sql=(ROOT/'docs/proposals/reading-review-text-v2.forward.non-deployable.sql').read_text(encoding='utf-8')
        self.assertIn("RAISE EXCEPTION 'NONDEPLOYABLE DRAFT",sql)
        self.assertIn("5cf359d57116be7bd8b7141cbff051b4",sql)
        self.assertIn('EXECUTE pg_catalog.replace(definition,old_predicate,new_predicate)',sql)
        for forbidden in ('DROP FUNCTION','ALTER TABLE','GRANT ','REVOKE ','INSERT ','DELETE ','UPDATE '):
            self.assertNotIn(forbidden,sql)
        for attribute in ('proowner','proacl','prosecdef','provolatile','proconfig','prorettype','proargtypes'):
            self.assertIn('prior.'+attribute,sql);self.assertIn('after_proc.'+attribute,sql)
