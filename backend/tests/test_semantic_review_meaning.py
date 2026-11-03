"""Invented public pedagogical fixtures; no provider or historical prose replay."""
import copy
import json
import re
from pathlib import Path
import unittest
from app.services import semantic_review_contract as contract
from app.core import semantic_review_diagnostics as facts
from test_semantic_review_metadata import PASSAGE, rich
import test_semantic_review_observability as observability_tests

PARAPHRASES={
 'main_idea':'The speakers discuss waking up, exercising, breakfast and preparing for class.',
 'vocabulary':'Sarah studies this branch of mathematics at one o\u2019clock.',
 'cause_effect':'Completing the assignment early makes dinner with Sarah possible.',
 'inference':'Repeatedly missing breakfast points to a low priority in Kevin\u2019s routine.',
 'implication':'Repeatedly missing breakfast points to a low priority in Kevin\u2019s routine.',
}

def fixtures():
    result=[]
    for kind,text in PARAPHRASES.items():
        meta=rich('inference' if kind=='implication' else kind)
        meta['question_type']=kind;meta['correct_explanation']=text
        meta['evidence']=contract.provenance(PASSAGE,PASSAGE,kind)
        result.append({'name':'paraphrase/'+kind,'metadata':meta,'passage':PASSAGE,'key':0,'expected':True})
    narrow=copy.deepcopy(result[0]['metadata'])
    narrow['options'][1]['explanation']='Exercise occupies a segment of a conversation that also covers breakfast and class plans.'
    result.append({'name':'narrow/paraphrase','metadata':narrow,'passage':PASSAGE,'key':0,'expected':True})
    narrow=copy.deepcopy(narrow)
    narrow['options'][1]['explanation']='Exercise is discussed; breakfast is not mentioned by this option\u2019s description of the conversation.'
    result.append({'name':'narrow/mentions_fact_then_limits_option','metadata':narrow,'passage':PASSAGE,'key':0,'expected':True})
    infer=copy.deepcopy(result[3]['metadata'])
    infer['correct_explanation']='The passage states Kevin often misses breakfast. That habit points to a low priority for breakfast.'
    result.append({'name':'inference/direct_fact_then_conclusion','metadata':infer,'passage':PASSAGE,'key':0,'expected':True})
    return result

def parity_cases():
    cases=fixtures()
    base=rich('detail')
    for text in ('The correct answer is B.','B is correct.','Your answer is wrong.','Compare the options.','Read the passage.','The stored correct answer is C.','SUPPORTED','The answer is B because B is correct.','Option C matches the stored answer.', 'Internal verifier analysis considers the proposed key.'):
        m=copy.deepcopy(base);m['correct_explanation']=text
        cases.append({'name':'bad/'+str(len(cases)),'metadata':m,'passage':PASSAGE,'key':0,'expected':False})
    for kind in contract.TYPES:
        for status in contract.STATUSES:
            m=copy.deepcopy(base);m['question_type']=kind
            m['correct_explanation']=PARAPHRASES.get(kind,'The sentence identifies the event being asked about in this question.')
            m['options'][1]['assessment']=status
            m['evidence']=contract.provenance(PASSAGE,PASSAGE,kind)
            cases.append({'name':'matrix/'+kind+'/'+status,'metadata':m,'passage':PASSAGE,'key':0,'expected':status in contract.ALLOWED[kind] and status!='SUPPORTED'})
    mutations=[('missing_correct',lambda m:m.pop('correct_explanation')),('blank',lambda m:m.update(correct_explanation=' ')),
      ('overlong',lambda m:m.update(correct_explanation='X'*241)),('padding_overlong',lambda m:m.update(correct_explanation=m['correct_explanation']+' '*241)),
      ('option_long',lambda m:m['options'][1].update(explanation='X'*181)),('duplicate_index',lambda m:m['options'][1].update(option_index=0)),
      ('missing_option',lambda m:m['options'].pop()),('extra_option',lambda m:m['options'].append(copy.deepcopy(m['options'][0]))),
      ('extra_field',lambda m:m.update(provider_body='invalid')),('invalid_type',lambda m:m.update(question_type='invalid')),
      ('unsupported_key',lambda m:m['options'][0].update(assessment='NOT_SUPPORTED')),('duplicate_explanation',lambda m:m['options'][1].update(explanation=m['options'][2]['explanation'])),
      ('bad_hash',lambda m:m['evidence'].update(passage_sha256='0'*64)),('bad_scope',lambda m:m['evidence'].update(scope='passage')),
      ('missing_explanation',lambda m:m['options'][1].pop('explanation')),('invalid_enum',lambda m:m['options'][1].update(assessment='invalid'))]
    for name,mutate in mutations:
        m=copy.deepcopy(base);mutate(m);cases.append({'name':'malformed/'+name,'metadata':m,'passage':PASSAGE,'key':0,'expected':False})
    return cases

class MeaningContractTests(unittest.TestCase):
    def test_varied_semantic_paraphrases_and_selected_why_are_accepted(self):
        for fixture in fixtures():
            with self.subTest(name=fixture['name']):
                m=fixture['metadata'];contract.stored(m,PASSAGE,0)
                for selected in (0,1,2,3):
                    review=contract.student_review(m,PASSAGE,0,selected)
                    self.assertEqual(review['explanation'],m['correct_explanation'])
                    self.assertEqual(review['selected_explanation'],None if selected==0 else m['options'][selected]['explanation'])
        self.assertIsNone(re.search(r'overall|whole|main|together|several|throughout|central',PARAPHRASES['main_idea'],re.I))
        self.assertIsNone(re.search(r'context|sentence|phrase|used|means|refers|meaning',PARAPHRASES['vocabulary'],re.I))
        self.assertIsNone(re.search(r'because|leads?|results?|therefore|if |when |caus|so |condition',PARAPHRASES['cause_effect'],re.I))
        self.assertIsNone(re.search(r'suggest|infer|clue|\bmay\b|likely',PARAPHRASES['inference'],re.I))

    def test_all_shared_python_sql_cases_have_expected_python_outcomes(self):
        for f in parity_cases():
            with self.subTest(name=f['name']):
                try:contract.stored(f['metadata'],f['passage'],f['key']);accepted=True
                except contract.ReviewContractError:accepted=False
                self.assertEqual(accepted,f['expected'])

    def test_retired_rules_are_not_active_observations(self):
        helper=observability_tests.ReviewObservabilityTests()
        for f in fixtures():
            m=f['metadata'];error,normal,row=helper.run_case(m['question_type'],{'correct_answer_explanation':m['correct_explanation'],'option_assessments':m['options']})
            self.assertIsNone(error);self.assertEqual(row['review_validation_result'],'PASS')
            self.assertNotIn('semantic_review_failing_style_rule',normal)
        self.assertEqual(facts.ACTIVE_STYLE_RULES,{'GENERAL_EXPLANATION_INVALID'})

    def test_matrix_schema_prompt_and_generic_guards_preserved(self):
        r=Path(__file__).resolve().parents[2]
        original={};exec(json.loads((r/'docs/reading-semantic-review-meaning-baseline.json').read_text())['original_contract_source'],original)
        self.assertEqual(contract.ALLOWED,original['ALLOWED'])
        expected_prompt=original['INSTRUCTIONS'].replace('Correct explanation <= 240','Correct explanation 25-240').replace('Each option explanation <= 180','Each option explanation 25-180').replace(
            "INFERENCE/IMPLICATION: name supporting clues, use 'suggests', 'may' or 'can be inferred';\nnever present the inferred conclusion as directly stated. Explain insufficient clues",
            'INFERENCE/IMPLICATION: identify the support and express appropriate uncertainty;\nno particular keyword is required. Never present the inferred conclusion as directly stated. Explain insufficient clues')
        self.assertEqual(contract.INSTRUCTIONS,expected_prompt)
        expected_fields=original['fields']()
        expected_fields['correct_answer_explanation']['minLength']=25
        expected_fields['option_assessments']['items']['properties']['explanation']['minLength']=25
        self.assertEqual(contract.fields(),expected_fields)
        import ast
        before=ast.parse(json.loads((r/'docs/reading-semantic-review-meaning-baseline.json').read_text())['original_contract_source'])
        after=ast.parse((r/'backend/app/services/semantic_review_contract.py').read_text())
        a=next(n for n in before.body if isinstance(n,ast.FunctionDef) and n.name=='explanation')
        b=next(n for n in after.body if isinstance(n,ast.FunctionDef) and n.name=='explanation')
        # Narrow V1 changes the prohibited-text gate only. Keep missing/length
        # checks, generic explanation rules and original return byte-equivalent.
        self.assertEqual([ast.dump(n) for n in a.body[:2]], [ast.dump(n) for n in b.body[:2]])
        self.assertEqual([ast.dump(n) for n in a.body[3:]], [ast.dump(n) for n in b.body[4:]])

if __name__=='__main__':unittest.main()
