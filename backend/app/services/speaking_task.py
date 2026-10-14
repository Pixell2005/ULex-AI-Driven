"""Material-first task modes and exact, conditional assessment stimuli."""
import re
from app.services import speaking_source as source
from app.core import generation_diagnostics as diagnostics

MODES=('PERSONAL_DESCRIPTION','PERSONAL_REFLECTION','CONTEXT_EXPLANATION','CONTEXT_PERSONAL_COMPARISON',
    'OPINION','SCENARIO_ROLEPLAY','PROBLEM_SOLVING','ORAL_SUMMARY','DIALOGUE_RESPONSE')
FORMS=('SELF_CONTAINED','CONTEXT_GROUNDED')
REQUIRED={'CONTEXT_EXPLANATION','CONTEXT_PERSONAL_COMPARISON','ORAL_SUMMARY','DIALOGUE_RESPONSE'}
MAX_CONTEXT=1200


def _reject(category,message,field=None,reason=None):
    if reason:diagnostics.speaking_observe('task_facts',context_id_set_reason=reason)
    diagnostics.speaking_observe('rejection_detail',category=category,field=field)
    raise ValueError(message)


def _observe_ids(catalog,ids,primary):
    # Observation cannot add a validation gate, even for malformed input.
    try:
        if not isinstance(ids,list):return
        known=all(type(i) is str and i in catalog for i in ids)
        positions=[list(catalog).index(i) for i in ids] if known else []
        diagnostics.speaking_observe('task_facts',context_id_count=len(ids),context_ids_known=known,
            context_ids_unique=len(set(ids))==len(ids) if all(type(i) is str for i in ids) else False,
            primary_evidence_included=primary in ids,
            context_ids_ordered=bool(positions) and positions==sorted(positions) and len(set(positions))==len(positions),
            context_anchor_gap_present=bool(positions) and any(b-a>1 for a,b in zip(positions,positions[1:])),
            context_ids_adjacent=bool(positions) and positions==list(range(positions[0],positions[0]+len(ids))))
    except Exception:
        pass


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
    diagnostics.speaking_observe('task_facts',stage='CONTEXT_IDS')
    _observe_ids(catalog,ids,primary)
    if not isinstance(ids,list):
        _reject('CONTEXT_ID_SET_INVALID','Invalid Speaking context references.','context_evidence_ids','WRONG_TYPE')
    if not 1<=len(ids)<=4:
        _reject('CONTEXT_ID_SET_INVALID','Invalid Speaking context references.','context_evidence_ids','COUNT_INVALID')
    if any(type(i) is not str for i in ids):
        _reject('CONTEXT_ID_SET_INVALID','Invalid Speaking context references.','context_evidence_ids','MEMBER_TYPE_INVALID')
    if any(i not in catalog for i in ids):
        _reject('CONTEXT_ID_SET_INVALID','Invalid Speaking context references.','context_evidence_ids','UNKNOWN_ID')
    if len(set(ids))!=len(ids):
        _reject('CONTEXT_ID_SET_INVALID','Invalid Speaking context references.','context_evidence_ids','DUPLICATE')
    if primary not in ids:
        _reject('CONTEXT_PRIMARY_EVIDENCE_MISSING','Invalid Speaking context references.','context_evidence_ids')
    positions=[list(catalog).index(i) for i in ids]
    if positions!=sorted(positions):
        _reject('CONTEXT_IDS_OUT_OF_ORDER','Invalid Speaking context references.','context_evidence_ids')
    diagnostics.speaking_observe('task_facts',stage='CONTEXT_BUILD',antecedent_expansion_used=False)
    start=catalog[ids[0]]['start'];end=catalog[ids[-1]]['end']
    # Complete exact sentences before a pronoun/dialogue reference can introduce
    # its speaker/person. No normalized/fuzzy membership or provider prose.
    if re.match(r'(?:she|he|they|her|his|their)\b|[A-Z][A-Za-z -]{0,30}:',material[start:end],re.I):
        prior=list(re.finditer(r'\S.*?[.!?](?:[\"\u201d\u2019])?(?=\s|$)',material[:start],re.S))
        if prior:
            start=prior[max(0,len(prior)-2)].start()
            diagnostics.speaking_observe('task_facts',antecedent_expansion_used=True)
    stimulus=material[start:end]
    diagnostics.speaking_observe('task_facts',context_length_bucket='EMPTY' if not stimulus else 'OVER_LIMIT' if len(stimulus)>MAX_CONTEXT else 'WITHIN_LIMIT')
    if len(stimulus)>MAX_CONTEXT:_reject('CONTEXT_TOO_LONG','Invalid Speaking context.')
    artifact=any(source._ARTIFACT.search(line.strip()) or
        re.match(r'^(?:model answer|expected answer|teacher.only|teacher note)',line.strip(),re.I) for line in stimulus.splitlines())
    diagnostics.speaking_observe('task_facts',artifact_detected=bool(artifact))
    if artifact:_reject('CONTEXT_SOURCE_ARTIFACT','Invalid Speaking context.')
    if not re.search(r'[.!?][\"\u201d\u2019]?$',stimulus):_reject('CONTEXT_CONSTRUCTION_FAILED','Invalid Speaking context.')
    return stimulus


def prepare(data,material,level,catalog):
    diagnostics.speaking_observe('prepare_start')
    fields={'question','instruction','evidence_id','expected_response_context','task_mode','context_requirement','context_evidence_ids'}
    if not isinstance(data,dict) or set(data)!=fields:
        diagnostics.speaking_observe('rejection_detail',category='SCHEMA_FIELD_SET_INVALID')
        raise ValueError('Invalid Speaking task contract.')
    mode=data['task_mode'];form=data['context_requirement']
    diagnostics.speaking_observe('task_facts',stage='CONTRACT_ENUMS')
    if type(mode) is not str or mode not in MODES:_reject('TASK_MODE_INVALID','Invalid Speaking task mode.','task_mode')
    diagnostics.speaking_observe('task_facts',task_mode=mode)
    if type(form) is not str or form not in FORMS:_reject('CONTEXT_REQUIREMENT_INVALID','Invalid Speaking task mode.','context_requirement')
    diagnostics.speaking_observe('task_facts',context_requirement=form)
    evidence=source.prepare_evidence({k:data[k] for k in fields if k not in {'task_mode','context_requirement','context_evidence_ids'}},material,level,catalog)
    diagnostics.speaking_observe('task_start',stage='MODE_CONTEXT')
    try:
        return _prepare_context(data,material,level,catalog,evidence,mode,form)
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):
        diagnostics.speaking_observe('task_failure')
        raise


def _prepare_context(data,material,level,catalog,evidence,mode,form):
    diagnostics.speaking_observe('task_facts',context_auto_promoted=False)
    _observe_ids(catalog,data['context_evidence_ids'],data['evidence_id'])
    if form=='SELF_CONTAINED':
        if mode in REQUIRED:_reject('MODE_CONTEXT_MISMATCH','Speaking context is required.','task_mode')
        if data['context_evidence_ids']!=[]:_reject('CONTEXT_ID_SET_INVALID','Speaking context is required.','context_evidence_ids','SELF_NOT_EMPTY')
        diagnostics.speaking_observe('task_facts',stage='SELF_DEPENDENCY')
        task=evidence['task']
        # Obvious hidden references fail locally; semantic student-view checking
        # additionally covers implied facts, pronouns and incomplete comparisons.
        names=set(re.findall(r'\b([A-Z][a-z]{2,})\s+(?:wakes|studies|goes|does|lives|works|eats|says|asks|left|leaves|arrives|arrived|went)\b',material))
        if any(re.search(r'\b'+re.escape(name)+r'\b',task) for name in names) or re.search(r'\b(?:mentioned|this passage|the story|the dialogue|this lesson)\b',task,re.I):
            # Canonicalize only the form; never rewrite the provider's task or
            # infer missing facts. The verifier must judge this exact public view.
            form='CONTEXT_GROUNDED'
            diagnostics.speaking_observe('task_facts',context_auto_promoted=True,context_requirement=form)
            public=visible_context(material,catalog,[data['evidence_id']],data['evidence_id'])
        else:public=None
    else:public=visible_context(material,catalog,data['context_evidence_ids'],data['evidence_id'])
    result={**evidence,'version':2,'task_mode':mode,'context_requirement':form,'public_context':public}
    diagnostics.speaking_observe('task_facts',stage='SNAPSHOT_V2',snapshot_v2_reached=True)
    try:source.validate(result,evidence['task'],level)
    except ValueError:
        diagnostics.speaking_observe('rejection_detail',category='SNAPSHOT_V2_INVALID')
        raise
    diagnostics.speaking_observe('task_facts',snapshot_v2_valid=True)
    diagnostics.speaking_observe('task_valid',stage='TASK_VALID')
    return result


def grading_source(snapshot):
    if snapshot and snapshot.get('version')==2:
        return {'student_visible_context':snapshot['public_context'],'task':snapshot['task'],'instruction':snapshot['instruction'],
            'task_mode':snapshot['task_mode'],'context_requirement':snapshot['context_requirement']}
    return snapshot
