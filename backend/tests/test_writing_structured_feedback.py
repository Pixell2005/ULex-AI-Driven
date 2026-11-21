"""Offline contract tests. Model self-checks are not semantic-oracle evidence."""
import copy
import unittest
from unittest.mock import patch
from app.services import writing_ai_first as ai, writing_structured_feedback as sf
from app.services import writing_task as task, writing_coverage_evidence as ev
from test_writing_ai_first import candidate, GOOD, basis
from test_writing_typed_contract import matches
from writing_structured_test_support import packet


def example(n=1, level='B1', category='GRAMMAR', answer=None):
    answer = answer or ('He go to school. ' * max(n, 1) + GOOD)
    env, cat, old = candidate(answer, level, issue=False)
    data = packet(old, cat)
    if n:
        criterion = sf.CATEGORIES[category]
        r = data['criteria'][criterion]
        r.update(score=70, finding='ISSUE_IDENTIFIED', focus=ai.FOCUSES[criterion][0], strength=None,
                 guidance='Check these exact expressions.', performance_basis=basis(criterion, env, 'OBSERVED_ISSUE'))
        data['correction_report']['strength_evidence'][criterion] = None
        contexts = [s for s in cat.spans if s.text == 'He go to school.']
        data['correction_report']['items'] = [dict(category=category, kind='ERROR', evidence_id=s.id,
            occurrence=0, original='He go', suggestion='He goes', explanation='Use goes with the third-person singular subject.', priority='HIGH')
            for s in contexts[:n]]
        assert len(data['correction_report']['items']) == n
    return env, cat, data, answer


def resolve(parts):
    env, cat, data, answer = parts
    return sf.resolve(data, cat, answer, task.public(env))


def session(env, review):
    return dict(id='synthetic-session', student_id=env['owner_id'], material_id=env['material_id'], skill='writing',
                cefr_level_at_session=env['level'], writing_text=review['answer_text'].strip(), answers={})


class StructuredTests(unittest.TestCase):
    def test_counts_all_six_levels_and_schema_local_parity(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            for n in (0,1,5,10,20):
                with self.subTest(level=level, n=n):
                    parts=example(n,level);env,cat,data,answer=parts
                    self.assertTrue(matches(sf.provider_schema(task.public(env), cat), data))
                    review, side=resolve(parts)
                    self.assertTrue(ai.valid_saved(review));self.assertEqual(len(side['items']),n)
                    self.assertEqual(review['ai_assessment']['score'], ai.rubric.total(review['ai_assessment']['score_breakdown']))
                    self.assertEqual(side['legacy_projection']['grammar_examples'],min(n,8))
                    self.assertEqual(side['legacy_projection']['partial'],n>8)
                    bound=sf.bind(side,review,session(env,review));sf.validate(bound,review,session(env,review))
                    for r in bound['items']:self.assertEqual(answer[r['start']:r['end']],r['original'])

    def test_category_examples_and_multiple_mixed_language_occurrences(self):
        cases=[('GRAMMAR','He go','He goes'),('VOCABULARY','make homework','do homework'),
               ('SPELLING','studnet','student'),('MIXED_LANGUAGE','karena saya belajar','because I study'),
               ('PUNCTUATION','Hello,,','Hello,')]
        for category,original,suggestion in cases:
            answer=(original+' and '+original+'. ')+GOOD
            env,cat,old=candidate(answer)
            data=packet(old,cat);name=sf.CATEGORIES[category]
            r=data['criteria'][name];r.update(score=70,finding='ISSUE_IDENTIFIED',focus=ai.FOCUSES[name][0],
                strength=None,guidance='Revise the selected expression.',performance_basis=basis(name,env,'OBSERVED_ISSUE'))
            data['correction_report']['strength_evidence'][name]=None
            context=next(s for s in cat.spans if s.text.count(original)==2)
            data['correction_report']['items']=[dict(category=category,kind='ERROR',evidence_id=context.id,occurrence=i,
                original=original,suggestion=suggestion,explanation='Use the task-appropriate English expression in this context.',priority='MEDIUM') for i in (0,1)]
            review,side=sf.resolve(data,cat,answer,task.public(env))
            self.assertEqual(len(side['items']),2);self.assertNotEqual(side['items'][0]['start'],side['items'][1]['start'])
            self.assertEqual(review['answer_text'],answer)

    def test_overlap_and_multiple_categories_same_span_are_not_lost(self):
        env,cat,data,answer=example()
        first=data['correction_report']['items'][0]
        data['correction_report']['items'] += [dict(first,original='He go to school',suggestion='He goes to school'),
            dict(first,explanation='Check the verb ending in this repeated subject–verb pattern.')]
        data['criteria']['vocabulary'].update(score=70,finding='ISSUE_IDENTIFIED',focus='WORD_CHOICE',strength=None,
            guidance='Check the phrase in context.',performance_basis=basis('vocabulary',env,'OBSERVED_ISSUE'))
        data['correction_report']['strength_evidence']['vocabulary']=None
        data['correction_report']['items'].append(dict(first,category='VOCABULARY',suggestion='He attends',explanation='A separate word-choice suggestion in the same span.'))
        review,side=sf.resolve(data,cat,answer,task.public(env))
        self.assertEqual(len(side['items']),4)
        self.assertTrue(side['legacy_projection']['partial'])
        self.assertEqual(len(review['ai_assessment']['criteria']['grammar']['corrections']),2)
        data['correction_report']['items'].append(copy.deepcopy(first))
        with self.assertRaises(ai.InvalidAssessment):sf.resolve(data,cat,answer,task.public(env))

    def test_unicode_crlf_outer_space_and_combining_mark(self):
        answer=' \r\n😀 Cafe\u0301 He go to school.\r\n'+GOOD+' \t'
        env,cat,old=candidate(answer,issue=True);data=packet(old,cat)
        context=next(s for s in cat.spans if 'He go to school.' in s.text)
        data['correction_report']['items']=[dict(category='GRAMMAR',kind='ERROR',evidence_id=context.id,occurrence=0,
            original='He go',suggestion='He goes',explanation='Use third-person singular agreement.',priority='HIGH')]
        review,side=sf.resolve(data,cat,answer,task.public(env));item=side['items'][0]
        self.assertEqual(item['start'],answer.index('He go'));self.assertEqual(review['answer_text'],answer)
        self.assertNotEqual(item['start'],len(answer[:item['start']].encode('utf-16-le'))//2)

    def test_improvement_is_not_error_and_task_gaps_stay_coverage(self):
        env,cat,data,answer=example(0)
        context=cat.spans[0]
        data['correction_report']['items']=[dict(category='VOCABULARY',kind='IMPROVEMENT',evidence_id=context.id,occurrence=0,
            original='school',suggestion='my school',explanation='Optional specificity, if that is the intended meaning.',priority='LOW')]
        review,side=sf.resolve(data,cat,answer,task.public(env))
        self.assertEqual(side['items'][0]['kind'],'IMPROVEMENT')
        self.assertEqual(review['ai_assessment']['criteria']['vocabulary']['finding'],'NO_ISSUE')
        data['correction_report']['items'][0]['category']='TASK_REQUIREMENT'
        with self.assertRaises(ai.InvalidAssessment):sf.resolve(data,cat,answer,task.public(env))

    def test_explicit_partial_no_silent_overflow_and_provider_legacy_bounds(self):
        env,cat,data,answer=example(20)
        data['correction_report'].update(status='PARTIAL',limitation='OUTPUT_LIMIT')
        _,side=sf.resolve(data,cat,answer,task.public(env));self.assertEqual(side['coverage']['status'],'PARTIAL')
        data['correction_report']['items'].append(copy.deepcopy(data['correction_report']['items'][0]))
        self.assertFalse(matches(sf.provider_schema(task.public(env),cat),data))
        with self.assertRaises(ai.InvalidAssessment):sf.resolve(data,cat,answer,task.public(env))
        schema=ai.schema(task.public(env),cat)
        self.assertEqual(schema['properties']['criteria']['properties']['grammar']['anyOf'][-1]['properties']['corrections']['maxItems'],8)

    def test_self_check_negatives_fail_closed_not_a_semantic_oracle(self):
        # These fixtures assert the model DISCLOSES a failed check; this is not detection by Python.
        for name in sf.CHECKS:
            parts=example();parts[2]['correction_report']['checks'][name]=False
            with self.assertRaises(ai.InvalidAssessment):resolve(parts)
        parts=example();parts[2]['criteria']['grammar']['finding']='NO_ISSUE'
        with self.assertRaises(ai.InvalidAssessment):resolve(parts)
        # A lying model can still propose a fact change. Preserve this limitation as a test.
        env,cat,data,answer=example()
        data['correction_report']['items'][0].update(original='school',suggestion='hospital')
        _,side=sf.resolve(data,cat,answer,task.public(env))
        self.assertEqual(side['semantic_status'],'MODEL_SELF_CHECK_ONLY')

    def test_exact_quotes_unknown_ids_ranges_and_forged_sidecar(self):
        mutations=[lambda d:d['correction_report']['items'][0].update(original='fabricated'),
            lambda d:d['correction_report']['items'][0].update(evidence_id='foreign'),
            lambda d:d['correction_report']['items'][0].update(occurrence=True),
            lambda d:d['correction_report']['items'][0].update(occurrence=22),
            lambda d:d['correction_report']['items'][0].update(suggestion='x'*161),
            lambda d:d['correction_report'].update(status='PARTIAL',limitation=None),
            lambda d:d['correction_report']['strength_evidence'].update(content=None)]
        for mutate in mutations:
            parts=example();mutate(parts[2])
            with self.assertRaises(ai.InvalidAssessment):resolve(parts)
        env,cat,data,answer=example();review,side=resolve((env,cat,data,answer));row=session(env,review)
        bound=sf.bind(side,review,row)
        for field in ('session_id','owner_id','material_id','action_id','level','answer_sha256','review_sha256'):
            bad=copy.deepcopy(bound);bad['binding'][field]='foreign'
            row['answers']={sf.KEY:bad}
            self.assertIsNone(sf.projection(row,review)['writing_corrections'])
        for field,value in (('start',True),('start',9999),('original','other'),('suggestion','x'*161)):
            bad=copy.deepcopy(bound);bad['items'][0][field]=value
            with self.assertRaises(ai.InvalidAssessment):sf.validate(bad,review,row)
        row['answers']={};self.assertEqual(sf.projection(row,review),{})
        bad=copy.deepcopy(bound);bad['items'][0]['suggestion']='He walked'
        with self.assertRaises(ai.InvalidAssessment):sf.validate(bad,review,row)

    def test_contextual_names_loanwords_and_quotations_do_not_force_mixed_language_errors(self):
        answer=('Niña and Élodie study at Universitas Klabat. They discuss the term "gotong royong" as a quotation in the lesson. '+GOOD)
        env,cat,old=candidate(answer);data=packet(old,cat)
        review,side=sf.resolve(data,cat,answer,task.public(env))
        self.assertEqual(side['items'],[]);self.assertEqual(review['answer_text'],answer)

    def test_prompt_preserves_level_policies_and_no_fake_semantic_claim(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            prompt=sf.contract(level)
            self.assertIn('EACH occurrence',prompt);self.assertIn('not independent semantic verification',prompt)
            self.assertNotIn('up to 8 useful',prompt)
            self.assertNotIn('corrected_text',prompt)
            self.assertNotIn('correction_unavailable_reason',prompt)
            self.assertIn('equal 25%',prompt)
            self.assertIn(ai.rubric.POLICY['levels'][level]['grammar'],prompt)


if __name__ == '__main__':unittest.main()
