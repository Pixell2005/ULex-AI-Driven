"""Synthetic tasks only: transport/guard proof is not semantic model validation."""
import copy
import json
import unittest
from unittest.mock import patch
from app.services import writing_task as task, writing_pdf as pdf, writing_ai_first as ai
from test_writing_native_pdf import route, CANDIDATE, PDF, IDENT, supported, synthetic_pdf
import test_writing_ai_first as fixtures

# Fictional teaching material, NOT a reconstruction of the unavailable real PDF.
CONTEXT = ('Sarah usually walks to class after breakfast. Kevin often misses breakfast because he gets up late. '
           'Kevin feels tired because he sleeps late. The conversation suggests an earlier bedtime.')
COMPARISON_PDF = synthetic_pdf(CONTEXT)
COMPARISON = dict(category='SOURCE_DEPENDENT', context=CONTEXT,
    objective='Compare Sarah and Kevin using the passage.', requirements=[
        'Describe Sarah’s morning sequence.', 'Explain Kevin’s routine and why he feels tired.',
        'Use two frequency adverbs.', 'Give a clear suggestion using an idea from the passage.'],
    source_summary=CONTEXT)


class AnswerabilityTests(unittest.TestCase):
    def test_complete_supported_passage_persisted_and_public(self):
        response,_,calls,saved,_=route(candidate=COMPARISON,pdf=COMPARISON_PDF)
        self.assertEqual((response.status_code,len(calls),len(saved)),(200,2,1))
        env=task.decode(saved[0].args[1]['p_instruction'])
        self.assertEqual(task.decode(task.encode(env)),env)
        self.assertEqual(response.json()['writing_task']['context'],CONTEXT)
        packet=json.loads(calls[1]['input'][0]['content'][1]['text'])
        self.assertEqual(packet['student_visible_task'],task.public(env))
        self.assertNotIn('owner_id',packet['student_visible_task'])

    def test_missing_conversation_rejected_locally_before_verifier_or_persistence(self):
        for context in (None,'',' '):
            response,_,calls,saved,_=route(candidate={**COMPARISON,'context':context},pdf=COMPARISON_PDF)
            self.assertEqual((response.status_code,len(calls),len(saved)),(422,2,0))

    def test_grounding_pass_does_not_bypass_independent_student_view_checks(self):
        # Mock judgments explicitly encode each failure. These do not prove an AI will detect it.
        for flag,reason in [('context_complete','CONTEXT_INCOMPLETE'),('context_supported','CONTEXT_UNSUPPORTED'),
                            ('student_answerable','STUDENT_UNANSWERABLE'),('category_correct','CATEGORY_INVALID')]:
            v=supported(4);v[flag]=False;v['reason']=reason
            response,_,calls,saved,_=route(candidate=COMPARISON,verdict=v,pdf=COMPARISON_PDF)
            self.assertEqual((response.status_code,len(calls),len(saved)),(422,2,0))

    def test_each_requirement_student_answerability_is_mandatory(self):
        for i in range(4):
            v=supported(4);v['requirements'][i]['student_answerable']=False
            response,_,calls,saved,_=route(candidate=COMPARISON,verdict=v,pdf=COMPARISON_PDF)
            self.assertEqual((response.status_code,len(calls),len(saved)),(422,2,0))

    def test_supported_pdf_but_missing_fact_unseen_table_or_contradiction_rejected(self):
        cases=[(CONTEXT.split('Kevin feels')[0],'CONTEXT_INCOMPLETE'),
               ('Read Table 9 in the original PDF.','STUDENT_UNANSWERABLE'),
               ('Kevin is never tired.','CONTEXT_UNSUPPORTED')]
        for context,reason in cases:
            v=supported(4);v.update(verdict='UNSUPPORTED',reason=reason,student_answerable=False)
            response,_,_,saved,_=route(candidate={**COMPARISON,'context':context},verdict=v,pdf=COMPARISON_PDF)
            self.assertEqual((response.status_code,len(saved)),(422,0))

    def test_misclassified_source_dependency_rejected_by_semantic_verifier(self):
        v=supported(4);v.update(category_correct=False,student_answerable=False,reason='CATEGORY_INVALID')
        response,_,_,saved,_=route(candidate={**COMPARISON,'category':'SELF_CONTAINED','context':None},verdict=v,pdf=COMPARISON_PDF)
        self.assertEqual((response.status_code,len(saved)),(422,0))

    def test_self_contained_personal_hypothetical_all_levels_and_counts(self):
        for level in ('A1','A2','B1','B2','C1','C2'):
            for count in range(1,5):
                c=dict(category='SELF_CONTAINED',context=None,objective='Describe your own or an imagined garden.',
                       requirements=[f'Give your idea about garden activity {i+1}.' for i in range(count)],source_summary=CANDIDATE['source_summary'])
                response,_,calls,saved,_=route(level=level,candidate=c)
                self.assertEqual((response.status_code,len(calls),len(saved)),(200,2,1))
                self.assertIsNone(response.json()['writing_task']['context'])

    def test_uncertain_malformed_missing_and_non_boolean_never_persist(self):
        changes=[{'verdict':'UNCERTAIN','reason':'UNCERTAIN'},{'context_supported':1},
                 {'student_answerable':None},{'requirements':[]},{'context_complete':'true'}]
        for change in changes:
            response,_,_,saved,_=route(verdict={**supported(),**change})
            self.assertEqual((response.status_code,len(saved)),(422,0))
        v=supported();del v['student_answerable']
        self.assertEqual(route(verdict=v)[0].status_code,422)

    def test_unicode_plain_context_exact_round_trip_and_limits(self):
        c={**CANDIDATE,'context':'École — 水 🌿\nSame. Same.'}
        env=pdf.candidate(c,PDF,'B1',IDENT)
        self.assertEqual(task.public(task.decode(task.encode(env)))['context'],c['context'])
        for context in ('x'*5001,12,{},True):
            with self.assertRaises(ValueError):pdf.candidate({**c,'context':context},PDF,'B1',IDENT)

    def test_no_duplicate_numbering_unknown_fields_or_prefix_confusion(self):
        for c in ({**CANDIDATE,'requirements':['1. Explain plants.']},{**CANDIDATE,'private':'no'}):
            with self.assertRaises(ValueError):pdf.candidate(c,PDF,'B1',IDENT)
        env=pdf.candidate(CANDIDATE,PDF,'B1',IDENT)
        with self.assertRaises(ValueError):task.decode(task.PDF_PREFIX+task.encode(env).split(':',1)[1])

    def test_historical_v1_v2_no_context_backfill_or_private_facts_to_evaluator(self):
        import test_writing_v3 as old
        v1=old.envelope();v2=pdf.candidate(CANDIDATE,PDF,'B1',IDENT)
        v2.pop('context');v2.pop('category');v2['version']=2
        for env in (v1,v2):
            self.assertEqual(task.decode(task.encode(env)),env)
            self.assertEqual(task.public(env)['version'],1)
            self.assertNotIn('context',task.public(env))
            self.assertIsNone(pdf.evaluation_context(env))

    def test_visible_only_evaluation_packet_and_full_answer(self):
        env=pdf.candidate({**CANDIDATE,'source_summary':'PRIVATE_HIDDEN_SENTINEL'},PDF,'B1',IDENT)
        # Existing actual SDK mock evaluator accepts an independently constructed assessment.
        with patch.object(fixtures.fixture,'envelope',return_value=env):
            result,calls,_=fixtures.SDKTests().run_case()
        self.assertTrue(ai.valid_saved(result.review));self.assertEqual(len(calls),1)
        packet=json.loads(calls[0]['messages'][1]['content'])
        self.assertEqual(packet['task'],task.public(env))
        self.assertEqual(packet['source_evidence'],CANDIDATE['context'])
        self.assertEqual(packet['student_answer'],fixtures.GOOD)
        self.assertNotIn('PRIVATE_HIDDEN_SENTINEL',json.dumps(calls))
        self.assertEqual(result.review['task']['context'],CANDIDATE['context'])

    def test_fairness_guidance_no_score_repair_or_new_grammar_gate(self):
        prompt=ai.contract('B1')
        for phrase in ('student-visible task','clear suggestion can be present','MATERIAL_UNCERTAINTY','hidden grading obligations'):
            self.assertIn(phrase,prompt)
        result,calls,_=fixtures.SDKTests().run_case()
        self.assertEqual(result.review['ai_assessment']['score'],85)
        self.assertEqual(len(calls),1)

    def test_context_is_binding_sensitive_not_just_display_metadata(self):
        env=pdf.candidate(CANDIDATE,PDF,'B1',IDENT);changed=copy.deepcopy(env)
        changed['context']='A different visible teaching passage.'
        self.assertNotEqual(task.public(env),task.public(changed))
        # Existing saved-review equality check compares this complete public task.
        from app.services import writing_saved_review
        import inspect
        self.assertIn('task.public(',inspect.getsource(writing_saved_review))

    def test_compound_suggestion_partial_coverage_preserves_ai_scores_and_reason(self):
        answer=('I suggest an earlier breakfast for Kevin. This is a clear suggestion, but it is not one of the '
                'ideas in the supplied passage. Sarah walks to class after breakfast and Kevin gets up late.')
        env=pdf.candidate(COMPARISON,COMPARISON_PDF,'B1',IDENT)
        _,cat,data=fixtures.candidate(answer=answer,envelope=env)
        data['coverage'][-1]['status']='PARTIALLY_FULFILLED'
        content=data['criteria']['content']
        content.update(score=55,finding='ISSUE_IDENTIFIED',focus='TASK_COVERAGE',strength=None,
            performance_basis=dict(code='CONTENT_OBSERVED_ISSUE',task_anchor='R4',
                observation='A clear breakfast suggestion is present, but the passage supports an earlier bedtime.',
                task_relation='The requirement Give a clear suggestion using an idea from the passage. needs both a suggestion and visible source support.'),
            guidance='Keep a clear suggestion, and connect it to the earlier bedtime in the passage.')
        content['performance_basis']['code']=next(code for code,rule in ai.PERFORMANCE_POLICY['codes'].items()
            if rule['criterion']=='content' and rule['kind']=='OBSERVED_ISSUE')
        review=ai.resolve(data,cat,answer,task.public(env))
        self.assertEqual(review['ai_assessment']['coverage'][-1]['status'],'PARTIALLY_FULFILLED')
        self.assertEqual(review['ai_assessment']['score_breakdown']['content'],55)
        self.assertEqual(review['ai_assessment']['score'],78)
        self.assertIn('suggestion is present',review['ai_assessment']['criteria']['content']['performance_basis']['observation'])

    def test_exact_delta_and_unknown_source_edit_controls(self):
        import hashlib
        from pathlib import Path
        import writing_answerability_preservation_support as support
        root=Path(__file__).resolve().parents[2];support.verify(root)
        for name,pins in support.PINS.items():
            data=(root/name).read_bytes()
            self.assertEqual(hashlib.sha256(support.before_answerability(name,data)).hexdigest(),pins[0])
            self.assertEqual(support.before_answerability(name,data+b'\nUNKNOWN'),data+b'\nUNKNOWN')
            original=Path.read_bytes
            def altered(p):return data+b'\nUNKNOWN' if p==root/name else original(p)
            with patch.object(Path,'read_bytes',altered),self.assertRaises(AssertionError):support.verify(root)
        for name in support.ADDED:
            self.assertEqual(support.inventory_before_answerability({name:'0'*64}),{name:'0'*64})


import test_writing_saved_review as saved_fixtures


class ContextBindingTests(saved_fixtures.SavedReviewTests):
    def make_context(self,label):
        sid,env=self.make(label,complete=False)
        env=pdf.candidate(dict(category='SOURCE_DEPENDENT',context='Students study in the morning and read in the evening.',
            objective=env['objective'],requirements=[r['text'] for r in env['requirements']],
            source_summary='PRIVATE_TECHNICAL_SUMMARY'),PDF,'B1',
            {key:env[key] for key in ('owner_id','material_id','action_id')})
        self.envs[env['action_id']]=env
        self.actions[sid][0]['safe_response']['instruction']=task.encode(env)
        return sid,env

    async def test_context_survives_conditional_write_get_completed_post_without_regrading(self):
        sid,env=self.make_context('visible-context')
        p=await self.post(sid);self.assertEqual(p.status_code,200,p.text)
        self.assertEqual(p.json()['review']['task'],task.public(env))
        for result in (await self.get(sid),await self.post(sid)):
            self.assertEqual(result.json()['review'],p.json()['review'])
        self.assertEqual((self.provider_calls,self.writes),(1,1))

    async def test_context_tamper_suppresses_details_without_overwriting_score(self):
        sid,env=self.make_context('context-tamper');p=await self.post(sid)
        score=p.json()['score'];env=copy.deepcopy(env);env['context']='A different passage.'
        self.actions[sid][0]['safe_response']['instruction']=task.encode(env)
        for result in (await self.get(sid),await self.post(sid)):
            self.basic(result,score)
        self.assertEqual((self.provider_calls,self.writes),(1,1))

    async def test_new_context_concurrent_winner_does_not_overwrite(self):
        import asyncio
        for different in (False,True):
            sid,env=self.make_context('context-race'+str(different));before=self.writes
            results=await asyncio.gather(self.post(sid),self.post(sid,fixtures.GOOD+(' Another final idea.' if different else '')))
            self.assertEqual(sorted(r.status_code for r in results),[200,409] if different else [200,200])
            self.assertEqual(self.writes-before,1)
            for response in results:
                if response.status_code==200:self.assertEqual(response.json()['review']['task'],task.public(env))
            self.assertEqual((await self.get(sid)).json()['review']['task'],task.public(env))

    async def test_new_context_lost_ack_recovers_same_snapshot_without_regrading(self):
        self.write_mode='ack_lost';sid,env=self.make_context('context-lost-ack')
        p=await self.post(sid);self.assertEqual(p.status_code,200,p.text)
        self.assertEqual(p.json()['review']['task'],task.public(env))
        recovered=await self.post(sid)
        self.assertEqual(recovered.json()['review'],p.json()['review'])
        self.assertEqual((self.provider_calls,self.writes),(1,1))
