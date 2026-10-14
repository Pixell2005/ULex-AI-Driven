"""Material-first task modes and exact, conditional assessment stimuli."""
import re
from app.services import speaking_source as source
from app.core import generation_diagnostics as diagnostics

MODES=('PERSONAL_DESCRIPTION','PERSONAL_REFLECTION','CONTEXT_EXPLANATION','CONTEXT_PERSONAL_COMPARISON',
    'OPINION','SCENARIO_ROLEPLAY','PROBLEM_SOLVING','ORAL_SUMMARY','DIALOGUE_RESPONSE')
FORMS=('SELF_CONTAINED','CONTEXT_GROUNDED')
REQUIRED={'CONTEXT_EXPLANATION','CONTEXT_PERSONAL_COMPARISON','ORAL_SUMMARY','DIALOGUE_RESPONSE'}
MAX_CONTEXT=1200


def classify(task):
    task=task.lower()
    for pattern,mode in [(r'\b(?:summarize|summary)\b','ORAL_SUMMARY'),(r'\bcompare\b','CONTEXT_PERSONAL_COMPARISON'),
        (r'\b(?:respond|reply|dialogue)\b','DIALOGUE_RESPONSE'),(r'\b(?:imagine|role.play|act as)\b','SCENARIO_ROLEPLAY'),
        (r'\b(?:advice|suggest|solve)\b','PROBLEM_SOLVING'),(r'\b(?:opinion|think|most useful|most important)\b','OPINION'),
        (r'\b(?:improve|change|reflect)\b','PERSONAL_REFLECTION'),(r'\b(?:your|own)\b','PERSONAL_DESCRIPTION')]:
        if re.search(pattern,task):return mode
    return 'CONTEXT_EXPLANATION'


def variety_cost(task,mode,recent):
    # Only already-loaded bounded question history; no provider classification.
    pattern=lambda text:tuple(re.findall(r'[a-z]+',text.lower())[:2])
    return sum(4 for old in recent[:5] if classify(old)==mode)+sum(2 for old in recent[:5] if pattern(old)==pattern(task))


def visible_context(material,catalog,ids,primary):
    if (not isinstance(ids,list) or not 1<=len(ids)<=4 or any(type(i) is not str or i not in catalog for i in ids)
        or len(set(ids))!=len(ids) or primary not in ids):raise ValueError('Invalid Speaking context references.')
    positions=[list(catalog).index(i) for i in ids]
    if positions!=list(range(positions[0],positions[0]+len(ids))):raise ValueError('Invalid Speaking context references.')
    start=catalog[ids[0]]['start'];end=catalog[ids[-1]]['end']
    # Complete exact sentences before a pronoun/dialogue reference can introduce
    # its speaker/person. No normalized/fuzzy membership or provider prose.
    if re.match(r'(?:she|he|they|her|his|their)\b|[A-Z][A-Za-z -]{0,30}:',material[start:end],re.I):
        prior=list(re.finditer(r'\S.*?[.!?](?:[\"\u201d\u2019])?(?=\s|$)',material[:start],re.S))
        if prior:start=prior[max(0,len(prior)-2)].start()
    stimulus=material[start:end]
    if len(stimulus)>MAX_CONTEXT or any(source._ARTIFACT.search(line.strip()) or
        re.match(r'^(?:model answer|expected answer|teacher.only|teacher note)',line.strip(),re.I) for line in stimulus.splitlines()):
        raise ValueError('Invalid Speaking context.')
    if not re.search(r'[.!?][\"\u201d\u2019]?$',stimulus):raise ValueError('Invalid Speaking context.')
    return stimulus


def prepare(data,material,level,catalog):
    diagnostics.speaking_observe('prepare_start')
    fields={'question','instruction','evidence_id','expected_response_context','task_mode','context_requirement','context_evidence_ids'}
    if not isinstance(data,dict) or set(data)!=fields:
        diagnostics.speaking_observe('rejection_detail',category='SCHEMA_FIELD_SET_INVALID')
        raise ValueError('Invalid Speaking task contract.')
    mode=data['task_mode'];form=data['context_requirement']
    if type(mode) is not str or mode not in MODES or type(form) is not str or form not in FORMS:raise ValueError('Invalid Speaking task mode.')
    evidence=source.prepare_evidence({k:data[k] for k in fields if k not in {'task_mode','context_requirement','context_evidence_ids'}},material,level,catalog)
    if form=='SELF_CONTAINED':
        if mode in REQUIRED or data['context_evidence_ids']!=[]:raise ValueError('Speaking context is required.')
        task=evidence['task']
        # Obvious hidden references fail locally; semantic student-view checking
        # additionally covers implied facts, pronouns and incomplete comparisons.
        names=set(re.findall(r'\b([A-Z][a-z]{2,})\s+(?:wakes|studies|goes|does|lives|works|eats|says|asks|left|leaves|arrives|arrived|went)\b',material))
        if any(re.search(r'\b'+re.escape(name)+r'\b',task) for name in names) or re.search(r'\b(?:mentioned|this passage|the story|the dialogue|this lesson)\b',task,re.I):
            raise ValueError('Speaking task requires visible source context.')
        public=None
    else:public=visible_context(material,catalog,data['context_evidence_ids'],data['evidence_id'])
    result={**evidence,'version':2,'task_mode':mode,'context_requirement':form,'public_context':public}
    source.validate(result,evidence['task'],level)
    return result


def grading_source(snapshot):
    if snapshot and snapshot.get('version')==2:
        return {'student_visible_context':snapshot['public_context'],'task':snapshot['task'],'instruction':snapshot['instruction'],
            'task_mode':snapshot['task_mode'],'context_requirement':snapshot['context_requirement']}
    return snapshot
