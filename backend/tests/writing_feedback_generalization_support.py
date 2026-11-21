"""Authored synthetic controls, NOT a model or an independent semantic grader."""
import copy
import hashlib
from app.services import writing_task as task, writing_policy, writing_ai_first as ai

LEVELS=('A1','A2','B1','B2','C1','C2')
STYLES=('good','partial','weak','off_topic','short','long','complex','many_errors','no_errors','vocabulary_choice')
DOMAINS={
 'travel':dict(topic='a train trip', sentences=[
  'Yesterday, we took the early train to Lake Alder.',
  'The train was cheaper than driving, and we could read during the journey.',
  'We returned before sunset because the last train left at six.'],
  objective='Explain the trip and the reasons for the travel choices.',
  requirements=['Describe the journey.','Explain why the train was chosen.','Explain the return time.'],
  errors=[('we took','we take','Use the past form took for a finished event yesterday.')]),
 'procedure':dict(topic='planting seeds',sentences=[
  'Put a small seed in each pot.',
  'Add water slowly so the soil stays damp, but do not flood the pots.',
  'Place the pots near a window and check the soil each morning.'],
  objective='Explain how to plant seeds and why the steps matter.',
  requirements=['Describe the planting step.','Explain careful watering.','Describe the daily check.'],
  errors=[('a small seed','small seed','Use a before one small seed.'),('the pots near','the pots to near','Use near to show the position; do not add to before near.')]),
 'science':dict(topic='two walking paths',sentences=[
  'The shaded path is cooler because trees block direct sunlight.',
  'The open path is shorter, but it has less shade.',
  'On a hot day, a walker may choose the shaded path to stay cool.'],
  objective='Compare the two paths and explain a choice for a hot day.',
  requirements=['Explain the effect of shade.','Compare the shorter route.','Explain a choice for hot weather.'],
  errors=[('The shaded path','The path shaded','Put shaded before the noun path.'),('trees block','trees blocks','Use block with the plural subject trees.')]),
 'workplace':dict(topic='a team report',sentences=[
  'Please send the report to our team by Friday.',
  'Our team can review the figures before the meeting.',
  'If a figure is missing, please explain the gap so we can ask for help.'],
  objective='Write a clear message about sending and checking the report.',
  requirements=['State the deadline.','Explain the review step.','Explain what to do about missing figures.'],
  errors=[('to our team','at our team','Use to for the receiver of something you send.'),('can review','can reviews','After can, use the base verb review.')]),
}

def case(level,domain,style):
    d=DOMAINS[domain];source=' '.join(d['sentences']);simple=domain in ('travel','procedure')
    req=['Explain the key steps and reasons in the excerpt.'] if simple else d['requirements']
    # Alternate one-/three-requirement tasks without inventing CEFR rules.
    env=dict(version=1,action_id='10000000-0000-4000-8000-000000000001',owner_id='10000000-0000-4000-8000-000000000002',
        material_id='10000000-0000-4000-8000-'+f'{list(DOMAINS).index(domain)+10:012d}',level=level,task_type='OPEN_RESPONSE',
        objective=d['objective'],requirements=[dict(id=f'R{i+1}',text=text,kind='SEMANTIC') for i,text in enumerate(req)],
        instruction=writing_policy.instruction(level),word_policy={'minimum_submit':20,'recommended':writing_policy.POLICY['recommended'][level]},
        source=dict(sha256=hashlib.sha256(source.encode()).hexdigest(),quote=source,start=0,end=len(source)))
    env['question']=task.render(env['objective'],env['requirements']);task.validate(env)
    answer=source;errors=[]
    if style=='partial':answer=d['sentences'][0]+' This first point matters, but I have not explained the other details or reasons in this response.'
    if style=='weak':answer=(d['sentences'][0]+' ')*4
    if style=='off_topic':answer='My aquarium has two fish. I feed them every morning and clean their tank on Saturday. Their bright colours make the room feel cheerful.'
    if style=='short':
        answer=' '.join((d['sentences'][0]+' I can explain this part in simple words but other points need more detail for the reader.').split()[:20])
    if style=='long':answer=(source+' ')*6
    if style=='complex':answer=source+' Although another choice might work in different conditions, these reasons explain the choice described here without making it the only possible option.'
    if style=='many_errors':
        for correct,wrong,why in d['errors']:
            answer=answer.replace(correct,wrong);errors.append((wrong,correct,why))
    if style=='no_errors':answer=source+' These details help the reader understand the plan and its reasons.'
    if style=='vocabulary_choice':
        answer=source+' The explanation is very information.'
        errors=[('very information','very informative','Use the adjective informative to describe an explanation; information is a noun.')]
    assert writing_policy.word_count(answer)>=20
    return dict(id=f'{level}-{domain}-{style}',level=level,domain=domain,style=style,task_complexity='single_requirement' if simple else 'multi_requirement',
                envelope=env,answer=answer,errors=errors)

def response(control,catalog):
    """Authored SDK reply; score values are controls, not CEFR calibration policy."""
    style=control['style'];d=DOMAINS[control['domain']];env=control['envelope'];key=catalog.spans[0].id
    scores=dict(zip(('content','grammar','vocabulary','organization'),{
      'good':(86,84,82,84),'partial':(58,84,82,80),'weak':(35,80,45,45),'off_topic':(15,85,82,82),
      'short':(60,80,80,80),'long':(85,85,55,55),'complex':(88,86,86,86),'many_errors':(84,50,82,80),'no_errors':(90,92,88,90),
      'vocabulary_choice':(85,70,60,82)}[style]))
    deficient=style in ('partial','weak','off_topic','short')
    rows={}
    for name,score in scores.items():
        issue=(name=='content' and deficient) or (name=='grammar' and style in ('many_errors','vocabulary_choice')) or (name in ('vocabulary','organization') and style in ('weak','long')) or (name=='vocabulary' and style=='vocabulary_choice')
        kind='OBSERVED_ISSUE' if issue else 'DEMONSTRATED_ACHIEVEMENT'
        code=next(k for k,v in ai.PERFORMANCE_POLICY['codes'].items() if v['criterion']==name and v['kind']==kind)
        observation={
          'content':f'You include relevant information about {d["topic"]}.' if not deficient else (f'You describe fish rather than {d["topic"]}.' if style=='off_topic' else f'You give one point about {d["topic"]}, but the explanation is incomplete.'),
          'grammar':'Your sentences use readable word order and clear verb forms.' if not issue else 'Some words are in the wrong form or position in the selected sentences.',
          'vocabulary':f'Your word choices explain {d["topic"]} clearly.' if not issue else 'You repeat the same words and information several times.',
          'organization':'The information follows a clear order for the reader.' if not issue else 'Repeated information interrupts the progress of the explanation.',
        }[name]
        guide={
          'content':f'Write a sentence that answers this task point: {env["requirements"][-1]["text"]} Use information from the material, not an unrelated topic.',
          'grammar':'Practise the corrected words shown below. Write a new sentence with each form, then check the time and meaning.',
          'vocabulary':f'Underline repeated words in your explanation of {d["topic"]}. Keep words that are needed, but remove repeated information.',
          'organization':f'Write each point about {d["topic"]} once. Put the points in the order asked for in the task.',
        }[name] if issue else None
        focus={'content':'RELEVANCE' if style=='off_topic' else 'TASK_COVERAGE','grammar':'GRAMMAR_CONTROL','vocabulary':'REPETITION','organization':'COHESION'}[name] if issue else None
        if name=='vocabulary' and style=='vocabulary_choice':
            observation='You use a noun where an adjective is needed to describe the explanation.'
            guide='Use information for facts, and informative to describe something that explains facts. Write a new sentence with each word.'
            focus='WORD_CHOICE'
        rows[name]=dict(score=score,finding='ISSUE_IDENTIFIED' if issue else 'NO_ISSUE',confidence='SUFFICIENT',focus=focus,evidence_id=key,
          performance_basis=dict(code=code,task_anchor='OBJECTIVE',observation=observation,
            task_relation=f'This {env["level"]} task asks the reader to understand {d["topic"]}; the {name} score reflects the answer provided for that task.'),
          strength=None if issue or style in ('good','off_topic') else observation,guidance=guide,corrections=[],correction_unavailable_reason=None)
    if style in ('many_errors','vocabulary_choice'):
        g=rows['grammar']
        grouped={}
        for wrong,correct,why in control['errors']:
            span=min((s for s in catalog.spans if wrong in s.text),key=lambda s:len(s.text))
            item=grouped.setdefault(span.id,dict(evidence_id=span.id,corrected_text=span.text,explanation=''))
            item['corrected_text']=item['corrected_text'].replace(wrong,correct)
            item['explanation']=(item['explanation']+' '+why).strip()
        g['corrections']=list(grouped.values())
        if style=='vocabulary_choice':
            selected=min((s for s in catalog.spans if control['errors'][0][0] in s.text),key=lambda s:len(s.text)).id
            rows['grammar']['evidence_id']=selected
            rows['vocabulary']['evidence_id']=selected
    status='OFF_TOPIC' if style=='off_topic' else 'PARTIALLY_ON_TOPIC' if deficient else 'ON_TOPIC'
    coverage=[]
    for i,r in enumerate(env['requirements']):
        state='NOT_FULFILLED' if style=='off_topic' or deficient and i>0 else 'PARTIALLY_FULFILLED' if deficient and len(env['requirements'])==1 else 'FULFILLED'
        coverage.append(dict(id=r['id'],status=state,evidence_id=None if state=='NOT_FULFILLED' else key))
    return dict(transport_version=2,relevance=dict(status=status,evidence_id=key),coverage=coverage,criteria=rows)

CASES=[case(level,domain,style) for level in LEVELS for domain in DOMAINS for style in STYLES]
