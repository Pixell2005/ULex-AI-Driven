"""Current-production observations for the proposed unified Writing contract.

Passing OBSERVATION tests reproduce OPEN acceptance gaps; they do not close
those gaps or treat mocked semantic labels as truth. No proposed validator or
historical source is substituted for the active implementation. All content is
synthetic. Provider/storage transports must be mocked or blocked by the runner.
"""
import copy
import json
import unittest
from unittest.mock import patch
from app.services import openai_service as service, learning_review as review
from app.services import writing_development as development
from app.services.exercise_design import LEVELS, parse_exercise
from generalization_fixtures import DOMAINS, writing_case
from test_generalization_writing_v2 import fake

TOPICS=('environment','academic_subjects','business_communication')
RELEVANCE_CASES=('relevant','partial','unrelated','paraphrase','shared_vocabulary_other_topic','foreign_material','uncertain')
LABELS={'relevant':'ON_TOPIC','partial':'PARTIALLY_ON_TOPIC','unrelated':'OFF_TOPIC',
        'paraphrase':'ON_TOPIC','shared_vocabulary_other_topic':'OFF_TOPIC',
        'foreign_material':'OFF_TOPIC','uncertain':'UNCERTAIN'}
CLAIMS={
    'activity':'You completed a swimming competition.',
    'person':'You described a conversation with Elena.',
    'place':'You explained your visit to Lisbon.',
    'time':'You wrote that the lesson began at midnight.',
    'experience':'You described winning an international award.',
    'relationship':'You explained that the teacher asked the client to supervise the students.',
}
CLAIM_FIELDS=('feedback','strengths','improvements','what_was_good','issue','explanation','practice_tip')


def answer_for(domain,case):
    if case=='relevant':return writing_case(domain,'NO_ISSUE')[1]
    if case=='partial':return 'I have a main idea about this subject. I have not yet explained a relevant reason or developed the response further.'
    if case=='paraphrase':
        return {
            'environment':'Our neighbors turn vegetable scraps into compost. It feeds the plants, so less kitchen waste needs disposal and the soil benefits.',
            'academic_subjects':'Our group records what happens during an experiment. We describe the steps and use our observations to support a carefully limited conclusion.',
            'business_communication':'Our team sends the customer a clear message. It explains the purpose, requests the next action politely, and helps everyone understand what happens next.',
        }[domain]
    if case=='shared_vocabulary_other_topic':
        return 'My report explains the final basketball game. The team practiced carefully, scored several points, and celebrated together after winning the match.'
    if case=='foreign_material':
        return 'The worker opens the box and checks the contents. Each assembly step follows the previous one so another person can repeat the procedure safely.'
    if case=='uncertain':return 'I would do that in the same way. It matters to me because of what happened before, although I have not explained those details.'
    return 'I play basketball with my friends. We enjoy the game and talk together after practice in our free time every week.'


class RelevanceObservations(unittest.IsolatedAsyncioTestCase):pass


def relevance_case(level,index,case):
    async def check(self):
        domain=TOPICS[index%len(TOPICS)]
        question,_,data=writing_case(domain,'NO_ISSUE')
        answer=answer_for(domain,case)
        # Proposed fields have NO current contract. Even OFF_TOPIC/UNCERTAIN
        # are ignored; accurate quote membership does not establish relevance.
        data['task_assessment']={'relevance':LABELS[case],'requirements':[]}
        data['criteria_reviews'][0]['evidence_from_student_answer']=answer.split('. ')[0]+('.' if '. ' in answer else '')
        client,call=fake(data)
        with patch.object(service,'_get_client',return_value=client):
            result=await service.evaluate_writing(question,answer,level)
        self.assertEqual(call.await_count,1)
        self.assertEqual(result.score,70)
        self.assertTrue(all(r['feedback_mode']=='NO_ISSUE' for r in result.review['criteria_reviews']))
        self.assertNotIn('task_assessment',result.review)
        payload=json.loads(call.await_args.kwargs['messages'][1]['content'])
        self.assertEqual(set(payload),{'question','student_answer'})
        self.assertEqual(payload,dict(question=question,student_answer=answer))
        self.assertIn('CEFR '+level,call.await_args.kwargs['messages'][0]['content'])
    return check


for level in LEVELS:
    for index,case in enumerate(RELEVANCE_CASES):
        setattr(RelevanceObservations,'test_observation_'+level+'_'+case,relevance_case(level,index,case))


class ClaimObservations(unittest.IsolatedAsyncioTestCase):pass


def claim_case(index,kind,field):
    async def check(self):
        domain=TOPICS[index%len(TOPICS)];level=list(LEVELS)[index%len(LEVELS)]
        question,answer,data=writing_case(domain,'LOCAL_CORRECTION' if field=='issue' else 'NO_ISSUE')
        claim=CLAIMS[kind]
        if field in ('feedback','strengths','improvements'):
            data[field]=[claim] if field!='feedback' else claim
        else:
            row=data['criteria_reviews'][1 if field=='issue' else 0]
            row[field]=claim
        client,call=fake(data)
        with patch.object(service,'_get_client',return_value=client):
            result=await service.evaluate_writing(question,answer,level)
        self.assertEqual(call.await_count,1)
        if field in ('feedback','strengths','improvements'):
            self.assertEqual(getattr(result,field),data[field])
        else:self.assertEqual(result.review['criteria_reviews'][1 if field=='issue' else 0][field],claim)
        self.assertIsNotNone(review.stored_review(result.review))
    return check


for index,(kind,_) in enumerate(CLAIMS.items()):
    for field in CLAIM_FIELDS:
        setattr(ClaimObservations,'test_observation_'+kind+'_'+field,claim_case(index,kind,field))


class RequirementObservations(unittest.IsolatedAsyncioTestCase):pass


def requirement_case(level,index,status):
    async def check(self):
        domain=TOPICS[index%len(TOPICS)]
        question='Explain two possible plans for '+DOMAINS[domain]['topic']+'. Give a reason for each and identify a limitation.'
        _,_,data=writing_case(domain,'NO_ISSUE')
        answer={
            'present':'One plan is to discuss ideas together because collaboration helps. Another is to work independently because concentration helps. Both need time, which limits them.',
            'absent':'One plan is to discuss ideas together. I would choose this plan because I can learn from other people and explain my own ideas.',
            'paraphrase':'We could exchange suggestions as a group to learn from one another, or work alone to focus. Each option needs more time than we have.',
            'ambiguous':'I would choose the first option and explain it further. Another possibility also seems useful, but it depends on the situation and what happens.',
            'contradictory_model':'I have one plan. I would discuss the topic with other people because shared ideas help me understand the lesson and think more carefully.',
        }[status]
        # The current parser neither binds these IDs to a saved task nor checks
        # their model-supplied statuses against NO_ISSUE. This is the open gap.
        data['task_assessment']={'relevance':'ON_TOPIC','requirements':[
            {'id':'R1','status':'FULFILLED','evidence':answer},
            {'id':'R2','status':'MISSING' if status=='contradictory_model' else 'FULFILLED','evidence':None}]}
        client,call=fake(data)
        with patch.object(service,'_get_client',return_value=client):
            result=await service.evaluate_writing(question,answer,level)
        self.assertEqual(call.await_count,1)
        self.assertNotIn('task_assessment',result.review)
        self.assertTrue(all(r['issue'] is None for r in result.review['criteria_reviews']))
    return check


for level in LEVELS:
    for index,status in enumerate(('present','absent','paraphrase','ambiguous','contradictory_model')):
        setattr(RequirementObservations,'test_observation_'+level+'_'+status,requirement_case(level,index,status))


class ExistingBoundaries(unittest.IsolatedAsyncioTestCase):
    async def test_generation_discards_writing_source_provenance(self):
        for level in LEVELS:
            domain=TOPICS[list(LEVELS).index(level)%len(TOPICS)]
            source=DOMAINS[domain]['source']
            task,_,_=writing_case(domain,'NO_ISSUE')
            client,call=fake(dict(question=task,instruction='Write in English.',source_quote=source))
            with patch.object(service,'_get_client',return_value=client):
                result=await service.generate_exercise(source,level,'writing')
            self.assertEqual(call.await_count,1)
            self.assertEqual(result.question,task)
            self.assertFalse(hasattr(result,'writing_contract'))
            self.assertFalse(hasattr(result,'source_quote'))

    def test_known_quote_does_not_bind_task_to_its_meaning(self):
        source=DOMAINS['environment']['source']
        result=parse_exercise(dict(question='Describe a basketball final.',instruction='Respond in English.',source_quote=source),'writing','B1',source,'standard')
        self.assertEqual(result.question,'Describe a basketball final.')

    def test_authoritative_quote_and_local_reconstruction_boundaries(self):
        for domain in TOPICS:
            question,answer,data=writing_case(domain,'LOCAL_CORRECTION')
            parsed=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)
            self.assertEqual(parsed['criteria_reviews'][1]['correction'],DOMAINS[domain]['corrected'])
            for field in ('evidence_from_student_answer','correction','improved_example'):
                bad=copy.deepcopy(data);bad['criteria_reviews'][1][field]='I visited Lisbon with Elena at midnight.'
                with self.assertRaises(ValueError):review.parse_corrective_feedback(bad,answer,False,structured_writing=True,writing_question=question)

    def test_false_explanation_can_accompany_valid_operation(self):
        question,answer,data=writing_case('daily_routines','LOCAL_CORRECTION')
        data['criteria_reviews'][1]['explanation']+=' You won an international award.'
        parsed=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)
        self.assertIn('international award',parsed['criteria_reviews'][1]['explanation'])

    def test_server_owned_development_and_labelled_hypothetical_preserved(self):
        for level in LEVELS:
            question,answer,data=writing_case('environment','DEVELOPMENTAL_FEEDBACK','IDEA_DEVELOPMENT')
            data['criteria_reviews'][0]['example_kind']='PLACEHOLDER'
            parsed=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question,writing_level=level)
            row=parsed['criteria_reviews'][0]
            self.assertEqual(row['guidance'],development.guidance_for('IDEA_DEVELOPMENT',level))
            self.assertIsNotNone(row['hypothetical_example']);self.assertIsNone(row['correction'])
            self.assertIsNotNone(review.stored_review(parsed))

    def test_v1_and_v2_saved_readers_are_preserved(self):
        from test_phase16f2_review import feedback,ANSWER
        v1=review.parse_corrective_feedback(feedback(),ANSWER,False,structured_writing=True)
        question,answer,data=writing_case('environment','NO_ISSUE')
        v2=review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)
        for saved in (v1,v2):
            frozen=json.dumps(saved,sort_keys=True)
            self.assertIsNotNone(review.stored_review(saved))
            self.assertEqual(json.dumps(saved,sort_keys=True),frozen)

    def test_uncertainty_is_not_an_existing_v2_feedback_mode(self):
        question,answer,data=writing_case('environment','NO_ISSUE')
        data['criteria_reviews'][0]['feedback_mode']='UNCERTAIN'
        with self.assertRaises(ValueError):review.parse_corrective_feedback(data,answer,False,structured_writing=True,writing_question=question)

    def test_invalid_schema_exhausts_two_attempts_without_completion(self):
        import test_writing_diagnostics as harness
        from test_writing_development import developmental
        fixture=harness.RouteTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        data=developmental();data['criteria_reviews'][0]['feedback_mode']='UNCERTAIN'
        response,_,update,call=fixture.run_case([data,data])
        self.assertEqual(response.status_code,422);self.assertEqual(call.await_count,2)
        update.assert_not_called()

    async def test_first_invalid_second_valid_keeps_budget_and_contract(self):
        from types import SimpleNamespace as NS
        from unittest.mock import AsyncMock
        question,answer,data=writing_case('business_communication','NO_ISSUE')
        bad=copy.deepcopy(data);bad['score']='70'
        replies=[NS(choices=[NS(message=NS(content=json.dumps(item)))]) for item in (bad,data)]
        create=AsyncMock(side_effect=replies)
        with patch.object(service,'_get_client',return_value=NS(chat=NS(completions=NS(create=create)))) as setup:
            result=await service.evaluate_writing(question,answer,'C1')
        self.assertEqual(create.await_count,2);self.assertEqual(result.score,70)
        self.assertEqual(setup.call_args.kwargs,dict(max_retries=0,timeout=60.0))
        for request in create.await_args_list:self.assertEqual(request.kwargs['max_completion_tokens'],8000)

    def test_objective_minimum_and_no_completed_write_preserved(self):
        import test_generalization_remediation as prior
        prior.PolicyTests().test_submit_minimum_and_advisory_boundaries_use_authorized_route()


if __name__=='__main__':unittest.main()
