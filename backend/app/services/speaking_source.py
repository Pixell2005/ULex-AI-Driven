"""Speaking-only bounded evidence snapshots in the existing private action record."""
import json
import re
from app.services.supabase_service import supabase_select
from app.core import generation_diagnostics as diagnostics

PREFIX = '_ulex_speaking_source_v1:'
FIELDS = {'version','level','task','instruction','quote','context','quote_start','quote_end','expected_response_context'}

CATALOG_ITEMS = 24
CATALOG_ITEM_CHARS = 800
CATALOG_TOTAL_CHARS = 4000
_ARTIFACT = re.compile(r'(?:https?://|www\.|copyright|all rights reserved)|^(?:page\s*\d|references?\b|bibliography\b|glossary\b|learning objectives?\b|instructions?\b|exercise\s*\d|answer key\b|student name\b|course code\b|choose the\b|fill in\b|submit your\b|repeat after\b)', re.I)
_SPEAKER = re.compile(r'^([A-Z][A-Za-z -]{0,30}):\s+')


def evidence_catalog(source):
    """Bounded exact spans; never rewrite, join unrelated units or repair text.

    Complete labelled turns require two distinct labels in the block. Prose
    retains PDF line wraps inside contiguous sentences; artifact/label lines
    break a prose run. No omitted line can be bridged into evidence.
    """
    if not isinstance(source,str) or len(source)>4000:
        raise ValueError('No suitable Speaking evidence was found.')
    lines=list(re.finditer(r'[^\n]+',source))
    labels={m.group(1) for line in lines if (m:=_SPEAKER.match(line.group().strip()))}
    dialogue_cue=any(_SPEAKER.match(line.group().strip()) and
        re.search(r'\b(?:i|you|we|my|your|our|please|thanks|hello|hi)\b|\?',line.group().split(':',1)[1],re.I)
        for line in lines)
    runs=[];prose_start=None;prose_end=None
    for line in lines:
        raw=line.group(); stripped=raw.strip()
        speaker=_SPEAKER.match(stripped)
        if speaker or _ARTIFACT.search(stripped):
            if prose_start is not None:runs.append((prose_start,prose_end,False));prose_start=None
            if speaker and len(labels)>=2 and dialogue_cue and not _ARTIFACT.search(stripped):
                runs.append((line.start()+len(raw)-len(raw.lstrip()),line.end()-len(raw)+len(raw.rstrip()),True))
        else:
            if prose_start is None:prose_start=line.start()
            prose_end=line.end()
    if prose_start is not None:runs.append((prose_start,prose_end,False))
    catalog={};total=0
    for run_start,run_end,dialogue in runs:
        raw=source[run_start:run_end]
        spans=[(run_start,run_end)] if dialogue else [(run_start+m.start(),run_start+m.end())
            for m in re.finditer(r'\S.*?[.!?](?:[\"\u201d\u2019])?(?=\s|$)',raw,re.S)]
        for start,end in spans:
            while start<end and source[start].isspace():start+=1
            quote=source[start:end]
            speaker=_SPEAKER.match(quote) if dialogue else None
            content=quote[speaker.end():] if speaker else quote
            words=re.findall(r'[A-Za-z]+',content)
            if (len(words)<5 or len(quote)>CATALOG_ITEM_CHARS or _ARTIFACT.search(quote)
                or not re.search(r'[.!?][\"\u201d\u2019]?$',quote)
                or not set(w.lower() for w in words)&{'the','a','an','is','are','was','were','to','of','and','in','for','with','can','has','have','i','you','we','she','he','they','it','my','your','this'}):continue
            if len(catalog)>=CATALOG_ITEMS or total+len(quote)>CATALOG_TOTAL_CHARS:break
            catalog[f'E{len(catalog)+1}']={'quote':quote,'start':start,'end':end}
            total+=len(quote)
    diagnostics.speaking_observe('catalog',count=len(catalog))
    if not catalog:
        diagnostics.speaking_observe('source_failure',category='SOURCE_UNUSABLE')
        raise ValueError('No suitable Speaking evidence was found.')
    return catalog


def prepare_evidence(data,source,level,catalog):
    """Only server catalog text can become new generation provenance."""
    diagnostics.speaking_observe('prepare_start')
    if not isinstance(data,dict) or set(data)!={'question','instruction','evidence_id','expected_response_context'}:
        diagnostics.speaking_observe('rejection_detail',category='SCHEMA_FIELD_SET_INVALID')
        raise ValueError('Invalid Speaking task or evidence.')
    identifier=data['evidence_id']
    valid=type(identifier) is str and identifier in catalog
    diagnostics.speaking_observe('evidence',valid=valid)
    if not valid:
        diagnostics.speaking_observe('rejection_detail',category='EVIDENCE_ID_INVALID',field='evidence_id')
        raise ValueError('Invalid Speaking evidence reference.')
    item=catalog[identifier];quote=item['quote'];start=item['start'];end=item['end']
    if (type(start) is not int or type(end) is not int or not 0<=start<end<=len(source)
        or source[start:end]!=quote or not 0<len(quote)<=CATALOG_ITEM_CHARS):
        raise ValueError('Invalid Speaking evidence reference.')
    # Reuse the existing productive/English checks without any quote matching.
    task=text(data['question'],1000,field='question');instruction=text(data['instruction'],500,field='instruction')
    expected=text(data['expected_response_context'],400,field='expected_response_context')
    productive(task,instruction)
    left=max(0,start-350);right=min(len(source),end+350)
    result={'version':1,'level':level,'task':task,'instruction':instruction,'quote':quote,
        'context':source[left:right],'quote_start':start-left,'quote_end':end-left,'expected_response_context':expected}
    validate(result,task,level)
    diagnostics.speaking_observe('evidence',valid=True,length=len(quote),index=list(catalog).index(identifier)+1)
    diagnostics.speaking_observe('prepare_valid')
    return result


def usable_source(text):
    diagnostics.speaking_observe('source_start',outer_length=len(text) if isinstance(text,str) else 0)
    # Keep contiguous natural paragraphs; an excluded unit breaks the excerpt.
    blocks=[]; current=[]
    for unit in re.split(r'\n+',text[:12000]):
        unit=unit.strip()
        artifact=re.search(r'^(?:page\s*\d+|copyright|all rights reserved|https?://|www\.|student name|course code|learning objectives|instructions?:|exercise\s*\d|answer key|choose the|fill in|submit your|repeat after)',unit,re.I)
        words=re.findall(r'[A-Za-z]+',unit)
        if artifact or len(words)<5:
            if current:blocks.append('\n'.join(current));current=[]
        elif sum(map(len,current))+len(unit)+len(current)<=4000:
            current.append(unit)
        else:
            if current:blocks.append('\n'.join(current))
            current=[unit] if len(unit)<=4000 else []
    if current:blocks.append('\n'.join(current))
    candidates=[block for block in blocks if len(re.findall(r'[A-Za-z]+',block))>=12]
    if not candidates:
        diagnostics.speaking_observe('source_failure',category='SOURCE_UNUSABLE')
        raise ValueError('No suitable Speaking source was found.')
    source=max(candidates,key=len)
    words=re.findall(r'[A-Za-z]+',source.lower())
    if not set(words)&{'the','a','an','is','are','was','were','to','of','and','in','for','with','can','has','have'}:
        diagnostics.speaking_observe('source_failure',category='SOURCE_UNUSABLE')
        raise ValueError('No suitable English Speaking source was found.')
    if sum(w in {'saya','kami','mereka','adalah','untuk','dengan','tidak'} for w in words)>=3:
        diagnostics.speaking_observe('source_failure',category='SOURCE_UNUSABLE')
        raise ValueError('No suitable English Speaking source was found.')
    diagnostics.speaking_observe('source_result',block_length=len(source),eligible_count=len(candidates))
    return source


def text(value,limit,*,field=None):
    category = ('TEXT_TYPE_INVALID' if not isinstance(value,str) else 'TEXT_EMPTY' if not value.strip()
        else 'TEXT_LENGTH_INVALID' if len(value)>limit else 'TEXT_CONTROL_INVALID' if any(ord(c)<32 and c not in '\n\t' for c in value) else None)
    if category:
        diagnostics.speaking_observe('rejection_detail',category=category,field=field)
        raise ValueError('Invalid Speaking task or evidence.')
    return value.strip()


def prepare(data,source,level):
    """Legacy/internal quote contract; new generation uses prepare_evidence."""
    diagnostics.speaking_observe('prepare_start')
    if not isinstance(data,dict) or set(data)!={'question','instruction','source_quote','expected_response_context'}:
        diagnostics.speaking_observe('rejection_detail',category='SCHEMA_FIELD_SET_INVALID')
        raise ValueError('Invalid Speaking task or evidence.')
    task=text(data['question'],1000,field='question'); instruction=text(data['instruction'],500,field='instruction')
    quote=text(data['source_quote'],800,field='source_quote'); expected=text(data['expected_response_context'],400,field='expected_response_context')
    occurrences=source.count(quote)
    diagnostics.speaking_observe('quote',quote_occurrence='ZERO' if occurrences==0 else 'ONE' if occurrences==1 else 'MULTIPLE')
    if occurrences!=1:
        diagnostics.speaking_observe('rejection_detail',category='QUOTE_NOT_FOUND' if occurrences==0 else 'QUOTE_NOT_UNIQUE',field='source_quote')
        raise ValueError('Speaking evidence is not an exact unique source excerpt.')
    productive(task,instruction)
    start=source.index(quote);end=start+len(quote)
    left=max(0,start-350);right=min(len(source),end+350)
    diagnostics.speaking_observe('prepare_valid')
    return {'version':1,'level':level,'task':task,'instruction':instruction,'quote':quote,
        'context':source[left:right],'quote_start':start-left,'quote_end':end-left,
        'expected_response_context':expected}


def productive(task,instruction):
    joined=task+' '+instruction
    if re.search(r'\b(?:pilih|jelaskan|jawablah|ceritakan|bagaimana|menurut|dengan|adalah)\b',joined,re.I):
        diagnostics.speaking_observe('rejection_detail',category='LOCAL_NON_ENGLISH')
        raise ValueError('Speaking task must be English.')
    if re.search(r'\b(?:multiple choice|true or false|fill.in.the.blank|one.word|repeat (?:this|the|exact)|choose (?:a|the) (?:correct|option|answer))\b|_{3,}',joined,re.I):
        diagnostics.speaking_observe('rejection_detail',category='LOCAL_NOT_PRODUCTIVE')
        raise ValueError('Speaking task must require a productive response.')
    if re.match(r'^(?:is|are|do|does|did|can|will|would|has|have)\b',task,re.I) and not re.search(r'\b(?:explain|describe|reason|why|example|discuss)\b',joined,re.I):
        diagnostics.speaking_observe('rejection_detail',category='LOCAL_YES_NO_ONLY')
        raise ValueError('Speaking task cannot be yes/no only.')


def validate(value,task,level):
    from app.services.speaking_task import MODES,FORMS,MAX_CONTEXT,REQUIRED
    version=value.get('version') if isinstance(value,dict) else None
    expected=FIELDS|{'task_mode','context_requirement','public_context'} if version==2 else FIELDS
    if not isinstance(value,dict) or set(value)!=expected or type(version) is not int or version not in (1,2) or value['level']!=level or value['task']!=task:
        raise ValueError('Saved Speaking evidence is unavailable.')
    for key,limit in [('task',1000),('instruction',500),('quote',800),('context',1600),('expected_response_context',400)]:text(value[key],limit)
    a,b=value['quote_start'],value['quote_end']
    if type(a) is not int or type(b) is not int or not 0<=a<b<=len(value['context']) or value['context'][a:b]!=value['quote']:
        raise ValueError('Saved Speaking evidence is unavailable.')
    if version==2:
        if value['task_mode'] not in MODES or value['context_requirement'] not in FORMS:raise ValueError('Saved Speaking task is unavailable.')
        public=value['public_context']
        if value['context_requirement']=='SELF_CONTAINED':
            if public is not None or value['task_mode'] in REQUIRED:raise ValueError('Saved Speaking task is unavailable.')
        elif not isinstance(public,str) or not public.strip() or len(public)>MAX_CONTEXT or value['quote'] not in public:
            raise ValueError('Saved Speaking task is unavailable.')
    return value


def encode(value):
    validate(value,value['task'],value['level'])
    result=PREFIX+json.dumps(value,ensure_ascii=False,separators=(',',':'))
    if len(result)>6500:raise ValueError('Saved Speaking evidence is unavailable.')
    return result


def decode(instruction,task,level):
    if not isinstance(instruction,str) or not instruction.startswith(PREFIX):return None
    if len(instruction)>6500:raise ValueError('Saved Speaking evidence is unavailable.')
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Saved Speaking evidence is unavailable.')
            result[key]=value
        return result
    try:return validate(json.loads(instruction[len(PREFIX):],object_pairs_hook=pairs),task,level)
    except (ValueError,TypeError,KeyError):raise ValueError('Saved Speaking evidence is unavailable.') from None


def public_response(response):
    if response.get('skill')!='speaking':return response
    evidence=decode(response.get('instruction'),response.get('question'),response.get('level'))
    if not evidence:return response
    result={**response,'instruction':evidence['instruction']}
    result.pop('speaking_context',None)
    if evidence.get('version')==2 and evidence['public_context'] is not None:result['speaking_context']={'text':evidence['public_context']}
    return result


def load(session,task,level):
    rows=supabase_select('practice_generation_actions',{'session_id':f"eq.{session['id']}",
        'owner_id':f"eq.{session['student_id']}",'skill':'eq.speaking',
        'select':'owner_id,session_id,skill,cefr_level,safe_response','limit':'2'})
    if not rows:return None  # Legacy sessions: no source-factual claim authority.
    if len(rows)!=1:raise ValueError('Saved Speaking evidence is unavailable.')
    row=rows[0];response=row.get('safe_response')
    if (str(row.get('owner_id'))!=str(session['student_id']) or str(row.get('session_id'))!=str(session['id'])
        or row.get('skill')!='speaking' or row.get('cefr_level')!=level or not isinstance(response,dict)
        or response.get('skill')!='speaking' or response.get('session_id')!=str(session['id']) or response.get('question')!=task or response.get('level')!=level):
        raise ValueError('Saved Speaking evidence is unavailable.')
    from app.services.speaking_task import grading_source
    return grading_source(decode(response.get('instruction'),task,level))
