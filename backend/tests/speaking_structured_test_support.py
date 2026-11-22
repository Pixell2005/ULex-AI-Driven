"""Synthetic compact evaluator wire; never a semantic correctness oracle."""
import copy
from app.services.speaking_structured_feedback import ASSESSMENT_VERSION, catalog_for
from test_speaking_s3 import feedback


def compact(old, contexts):
    """Adapt only the native test provider's reply to the new strict wire."""
    data=copy.deepcopy(old)
    data['assessment_version'] = ASSESSMENT_VERSION
    data.pop('score')
    data.pop('score_breakdown')
    for row in data['criteria_reviews']:
        for key in ('issue','evidence_from_student_answer','correction','improved_example'):
            row.pop(key)
        row['positive_evidence_id']=contexts[0]['id']
    data['correction_report']={'status':'REVIEWED','limitation':None,
        'strength_evidence':[contexts[0]['id'] for _ in data['strengths']],'items':[]}
    return data


def candidate(transcript, findings=(), catalog=None, scores=(60,50,50,60)):
    catalog=catalog or catalog_for(transcript)
    data=compact(feedback(scores=scores),catalog.offered())
    data.update(feedback='Review the marked transcript excerpts and practise the suggested changes.',
        strengths=[],improvements=['Use the marked changes to practise one clear response.'])
    for row in data['criteria_reviews']:
        row.update(what_was_good='No specific achievement established.',positive_evidence_id=None,
            explanation='Use the transcript and task to review this criterion.',practice_tip='Practise a response to the same task.')
    data['correction_report']['strength_evidence']=[]
    for spec in findings:
        # specs may select a global start; the backend still derives offsets.
        spec=dict(spec);start=spec.pop('start',None);original=spec['original']
        if start is None:start=transcript.index(original)
        context=next(s for s in catalog.spans if s.start<=start and start+len(original)<=s.end)
        occurrence=0;position=context.text.find(original)
        while context.start+position!=start:
            if position<0:raise AssertionError('Synthetic quote not available.')
            occurrence+=1;position=context.text.find(original,position+1)
        data['correction_report']['items'].append(dict(category='GRAMMAR',kind='ERROR',priority='HIGH',
            suggestion='She goes',explanation='Use the third-person singular verb.')|spec|
            dict(context_id=context.id,occurrence=occurrence))
    return data,catalog


def repeated(count):
    transcript=' '.join(f'She go to school on day {i+1}.' for i in range(max(count,1)))
    specs=[];position=0
    for _ in range(count):
        position=transcript.index('She go',position)
        specs.append(dict(original='She go',start=position));position+=6
    return transcript,specs
