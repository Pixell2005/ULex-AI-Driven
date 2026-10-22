"""Invented public-like domains for offline contract tests; no private materials."""
DOMAINS = {
 'daily_routines': dict(source='Students plan a morning routine before school. A routine can include breakfast, travel and study. Each activity has a reason and a place in the schedule.', topic='morning routines', word='routine', original='I go campus every morning.', corrected='I go to campus every morning.', kind='DESTINATION_TO', old='', new='to ', start=5),
 'past_events': dict(source='The family prepared dinner after a community event. They shared memories of the event and described what happened earlier that day. Clear time expressions can organize a past account.', topic='a past community event', word='event', original='They did cooked dinner.', corrected='They did cook dinner.', kind='AUXILIARY_BASE', old='cooked', new='cook'),
 'descriptive_writing': dict(source='A local garden has quiet paths and colorful flowers. Visitors describe the garden through its shape, color and atmosphere. Specific observations help readers imagine a place.', topic='describing a garden', word='garden', original='She study local gardens every day.', corrected='She studies local gardens every day.', kind='PRESENT_AGREEMENT', old='study', new='studies'),
 'environment': dict(source='Community members care for a garden and protect the soil. Compost can help plants grow while reducing food waste. Members explain their choices with concrete reasons.', topic='protecting a community garden', word='garden', original='They works daily in the garden.', corrected='They work daily in the garden.', kind='PRESENT_AGREEMENT', old='works', new='work'),
 'academic_subjects': dict(source='A science class compares observations in a report. Students describe a method and explain what their observations support. A conclusion should stay connected to the evidence.', topic='a science class report', word='report', original='The class start early every day.', corrected='The class starts early every day.', kind='PRESENT_AGREEMENT', old='start', new='starts'),
 'business_communication': dict(source='An office team prepares a report for a client. A useful message states its purpose and the action requested. Polite direct language helps the reader understand the next step.', topic='a business report', word='report', original='I write report.', corrected='I write a report.', kind='SINGULAR_ARTICLE', old='', new='a ', start=8),
 'procedures': dict(source='A worker opens a box and checks the contents before assembly. The procedure lists each action in order. Clear instructions help another person repeat the steps safely.', topic='a checking procedure', word='procedure', original='You can opens the box.', corrected='You can open the box.', kind='AUXILIARY_BASE', old='opens', new='open'),
}
FOCUSES=('MISSING_DETAIL','TASK_COVERAGE','IDEA_DEVELOPMENT','ORGANIZATION','VOCABULARY_REPETITION')


def writing_case(domain,mode,focus=None):
    from app.services.learning_review import CRITERIA
    from app.services.writing_development import CLAIMS,DEVELOPMENT
    d=DOMAINS[domain]
    sentence=d['original'] if mode=='LOCAL_CORRECTION' else d['corrected']
    answer=sentence+' I review the '+d['word']+'. I discuss the '+d['word']+' and give my own reasons.'
    question='Write about '+d['topic']+' and explain one relevant reason using your own information.'
    rows=[dict(criterion=c,score=70,what_was_good='The response is understandable.',issue=None,
       evidence_from_student_answer=None,correction=None,explanation='Keep expressing your own ideas.',
       improved_example=None,practice_tip='Read your response against the task.',correction_operation=None,
       feedback_mode='NO_ISSUE',development_kind=None,example_kind=None) for c in CRITERIA]
    if mode=='LOCAL_CORRECTION':
        start=d.get('start',d['original'].find(d['old']));end=start+len(d['old'])
        rows[1].update(issue='A supported local grammar error.',evidence_from_student_answer=d['original'],
           correction=d['corrected'],improved_example=d['corrected'],
           explanation='Use '+d['new']+' for subject agreement, base auxiliary, destination or article.',
           feedback_mode=mode,correction_operation=dict(original=d['original'],occurrence=0,start=start,end=end,replacement=d['new'],kind=d['kind']))
    if mode=='DEVELOPMENTAL_FEEDBACK':
        row=next(r for r in rows if r['criterion']==DEVELOPMENT[focus][0]);row.update({k:None for k in CLAIMS})
        row.update(feedback_mode=mode,development_kind=focus,
           evidence_from_student_answer=d['word'] if focus=='VOCABULARY_REPETITION' else None)
    return question,answer,dict(review_version=2,score=70,feedback='Review the criterion feedback.',strengths=['An understandable response.'],
       improvements=['Revise against the task.'],score_breakdown={c:70 for c in CRITERIA},criteria_reviews=rows,improved_version=None)

# Categories C, I, J complete the ten-material matrix. No production special cases.
DOMAINS.update({
 'grammar_lessons': dict(source='A class practices language through complete examples. Students compare statements about their own habits. They explain the meaning before discussing a useful language pattern.',topic='language practice examples',word='practice',original='We studies English every day.',corrected='We study English every day.',kind='PRESENT_AGREEMENT',old='studies',new='study'),
 'dialogue_roleplay': dict(source='Lena: Why are we meeting before the workshop begins?\nOmar: We have to prepare the notes because careful preparation reduces mistakes.\nLena: The quiet room has very little noise, so we can discuss the plan.\nOmar: We review the notes before we start work together.\nLena: The room stays closed until nine and visitors wait outside.\nOmar: Written notes help us remember the important information.',topic='preparing a workshop through dialogue',word='workshop',original='We can speaks during the workshop.',corrected='We can speak during the workshop.',kind='AUXILIARY_BASE',old='speaks',new='speak'),
 'mixed_lists_tables': dict(source='A study group prepares a workshop plan. Members discuss the purpose of each activity and record their decisions. They explain why careful preparation supports the group.',topic='a workshop plan with a schedule',word='workshop',original='They writes daily.',corrected='They write daily.',kind='PRESENT_AGREEMENT',old='writes',new='write'),
})
SUPPORT=' Participants keep written notes to remember important information. They review the notes because careful preparation reduces mistakes. They work in a quiet room with very little noise. They review notes before starting work. The room stays closed until nine and visitors wait outside.'

def material_source(domain):
 d=DOMAINS[domain]
 if domain=='dialogue_roleplay':return d['source']
 text=d['source']+SUPPORT
 if domain=='grammar_lessons':return 'Grammar\n'+text
 if domain=='mixed_lists_tables':return text+'\n\nSchedule\nTime | Activity\n09:00 | Discussion\n10:00 | Review\n- Bring notes\n- Check the plan'
 return text
