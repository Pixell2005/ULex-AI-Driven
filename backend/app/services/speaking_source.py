"""Speaking-only bounded evidence snapshots in the existing private action record."""
import json
import re
import hashlib
from app.services.supabase_service import supabase_select
from app.core import generation_diagnostics as diagnostics
from app.services.speaking_viability import COMMUNICATIVE

PREFIX = '_ulex_speaking_source_v1:'
NATIVE_PREFIX = '_ulex_speaking_source_v3:'
FIELDS = {'version','level','task','instruction','quote','context','quote_start','quote_end','expected_response_context'}


def binding_token(snapshot):
    return {'action_id':snapshot['action_id'],
        'snapshot_sha256':hashlib.sha256(json.dumps(snapshot,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()}


class BoundSource(dict):
    """Only public fields serialize to the assessor; authority stays server-side."""
    def __init__(self, public, snapshot):
        super().__init__(public)
        self.binding_token=binding_token(snapshot)

CATALOG_ITEMS = 24
CATALOG_ITEM_CHARS = 800
CATALOG_TOTAL_CHARS = 4000
_ARTIFACT = re.compile(r'(?:https?://|www\.|copyright|all rights reserved)|^(?:page\s*\d|references?\b|bibliography\b|glossary\b|learning objectives?\b|instructions?\b|exercise\s*\d|answer key\b|student name\b|course code\b|choose the\b|fill in\b|submit your\b|repeat after\b)', re.I)
_SPEAKER = re.compile(r'^([A-Z][A-Za-z -]{0,30}):\s+')


def evidence_catalog(source,*,observe=True):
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
            minimum=4 if COMMUNICATIVE.match(content.strip()) else 5
            if (len(words)<minimum or len(quote)>CATALOG_ITEM_CHARS or _ARTIFACT.search(quote)
                or not re.search(r'[.!?][\"\u201d\u2019]?$',quote)
                or not set(w.lower() for w in words)&{'the','a','an','is','are','was','were','to','of','and','in','for','with','can','has','have','i','you','we','she','he','they','it','my','your','this'}):continue
            if len(catalog)>=CATALOG_ITEMS or total+len(quote)>CATALOG_TOTAL_CHARS:break
            catalog[f'E{len(catalog)+1}']={'quote':quote,'start':start,'end':end}
            total+=len(quote)
    if observe:diagnostics.speaking_observe('catalog',count=len(catalog))
    if not catalog:
        if observe:diagnostics.speaking_observe('source_failure',category='SOURCE_UNUSABLE')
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


SOURCE_KINDS=('SPEAKING_PRACTICE','DIALOGUE','NARRATIVE','GRAMMAR_COMMUNICATIVE','VOCABULARY_COMMUNICATIVE','OTHER_USABLE')
SOURCE_PRIORITY=dict(zip(SOURCE_KINDS,(100,95,90,85,85,80)))
MAX_MATERIAL_CHARS=48000
MAX_SOURCE_BLOCKS=64
_HISTORY_STOP=set('the and this that with from your own what which when where how why explain describe discuss give opinion compare would could should about into their there have does usually'.split())
_RECALL=re.compile(r'\b(?:third.person|singular|plural|conjugat\w*|inflect\w*|suffix|grammar rule|tense rule)\b',re.I)
_PRIVATE_ARTIFACT=re.compile(r'^(?:model answer|expected answer|teacher.only|teacher note|testing notice|test notice|header|footer)\b',re.I)


def _section_kind(line):
    if len(line)>90 or re.search(r'[.!?]$',line) or _SPEAKER.match(line):return None
    if re.search(r'\b(?:speaking|oral|discussion|conversation)\b',line,re.I):return 'SPEAKING_PRACTICE'
    if re.search(r'\b(?:dialogue|listening)\b',line,re.I):return 'DIALOGUE'
    if re.search(r'\b(?:reading|narrative|story|passage)\b',line,re.I):return 'NARRATIVE'
    if re.search(r'\b(?:grammar|language focus)\b',line,re.I):return 'GRAMMAR_COMMUNICATIVE'
    if re.search(r'\b(?:vocabulary|word study)\b',line,re.I):return 'VOCABULARY_COMMUNICATIVE'
    return None


def _source_units(text):
    """Keep exact positions, splitting oversized PDF lines at sentence ends only."""
    for line in re.finditer(r'[^\n]+(?:\n|$)|\n',text):
        raw=line.group()
        if len(raw)<=4000 or _ARTIFACT.search(raw.strip()) or _PRIVATE_ARTIFACT.search(raw.strip()):
            yield line.start(),line.end(),raw
        else:
            for sentence in re.finditer(r'\S.*?[.!?](?:[\"\u201d\u2019])?(?=\s|$)',raw,re.S):
                yield line.start()+sentence.start(),line.start()+sentence.end(),sentence.group()


def source_candidates(material):
    """Bounded exact regions; headings classify but never become source evidence."""
    text=material[:MAX_MATERIAL_CHARS];blocks=[];start=None;end=None;kind='OTHER_USABLE'
    def flush():
        nonlocal start,end
        if start is None:return
        block=text[start:end]
        words=re.findall(r'[A-Za-z]+',block.lower())
        communicative=bool(re.search(r'(?im)^\s*(?:describe|discuss|tell|talk|share|imagine|reflect)\b',block))
        minimum=4 if communicative else 12
        if (len(block)<=4000 and len(words)>=minimum and
            set(words)&{'the','a','an','is','are','was','were','to','of','and','in','for','with','can','has','have','i','you','we','my','your','our','he','she','they','it','this'} and
            sum(w in {'saya','kami','mereka','adalah','untuk','dengan','tidak'} for w in words)<3 and
            not _RECALL.search(block)):
            try:catalog=evidence_catalog(block,observe=False)
            except ValueError:catalog={}
            if catalog:
                complete=list(re.finditer(r'\S.*?[.!?](?:[\"\u201d\u2019])?(?=\s|$)',block,re.S))
                region_start=start
                # Keep complete introducers even if they are not catalog anchors;
                # dropping them would destroy later pronoun/character context.
                block=block[:complete[-1].end()]
                if len(re.findall(r'[A-Za-z]+',block))<minimum:
                    start=None;end=None;return
                try:evidence_catalog(block,observe=False)
                except ValueError:
                    start=None;end=None;return
                category=kind
                labels={m.group(1) for line in block.splitlines() if (m:=_SPEAKER.match(line.strip()))}
                if len(labels)>=2:category='DIALOGUE'
                elif re.search(r'(?m)^\s*(?:\d+[.)]\s*|[-*]\s*)?(?:describe|discuss|compare|tell|talk|ask|answer|give|explain|share|imagine|suggest|reflect)\b',block,re.I):category='SPEAKING_PRACTICE'
                elif category in ('GRAMMAR_COMMUNICATIVE','VOCABULARY_COMMUNICATIVE') and not re.search(r'\b(?:i|you|we|my|your|our|he|she|they)\b',block,re.I):
                    start=None;end=None;return
                elif category=='OTHER_USABLE' and len(catalog)>=2:category='NARRATIVE'
                blocks.append({'text':block,'kind':category,'start':region_start})
        start=None;end=None
    for unit_start,unit_end,raw in _source_units(text):
        line=raw.strip()
        if not line:
            flush()
            continue
        heading=_section_kind(line)
        artifact=_ARTIFACT.search(line) or _PRIVATE_ARTIFACT.search(line) or _RECALL.search(line)
        # Short PDF-wrapped prose is not a heading merely because punctuation
        # occurs on the following line. Keep its original intervening newlines.
        generic_heading=(len(line)<=90 and len(re.findall(r'[A-Za-z]+',line))<=8
            and not re.search(r'[.!?]$',line) and not _SPEAKER.match(line)
            and not re.search(r'\b(?:the|a|an|is|are|was|were|to|of|and|in|for|with|can|has|have|i|you|we|my|your|our|he|she|they|it|this)\b',line,re.I))
        if heading or artifact or generic_heading or re.match(r'^(?:write|complete|translate|memorize|define)\b',line,re.I):
            flush()
            if heading:kind=heading
            elif generic_heading and re.match(r'^(?:unit|chapter|part|writing)\b',line,re.I):kind='OTHER_USABLE'
            if len(blocks)>=MAX_SOURCE_BLOCKS:break
            continue
        if start is not None and unit_end-start>4000:flush()
        if len(raw)>4000:continue
        if start is None:start=unit_start+len(raw)-len(raw.lstrip())
        end=unit_end-len(raw)+len(raw.rstrip())
    if len(blocks)<MAX_SOURCE_BLOCKS:flush()
    return blocks[:MAX_SOURCE_BLOCKS]


def _source_history_hits(block,recent):
    tokens={w for w in re.findall(r'[a-z]{3,}',block.lower()) if w not in _HISTORY_STOP}
    names={w.lower() for w in re.findall(r'\b[A-Z][a-z]{2,}\b',block) if w.lower() not in _HISTORY_STOP|{'students','student','learners','the','this','they','describe','compare','explain','give','tell','share','imagine','she','usually'}}
    hits=0
    for question in recent[:40]:
        if not isinstance(question,str):continue
        query={w for w in re.findall(r'[a-z]{3,}',question[:1000].lower()) if w not in _HISTORY_STOP}
        shared=tokens&query
        if names&query or len(shared)>=2 and len(shared)/max(1,min(len(tokens),len(query)))>=.35:hits+=1
    return hits


def ranked_speaking_sources(material,recent,desired_mode=None):
    from app.services.speaking_viability import compatible_modes
    candidates=source_candidates(material)
    viable=[]
    for row in candidates:
        modes=compatible_modes(row['text'],evidence_catalog(row['text'],observe=False))
        if modes and (desired_mode is None or desired_mode in modes):viable.append(row)
    return sorted(viable,key=lambda row:(_source_history_hits(row['text'],recent),-SOURCE_PRIORITY[row['kind']],row['start']))


def select_speaking_source(material,recent,desired_mode=None):
    diagnostics.speaking_observe('source_start',outer_length=len(material))
    candidates=ranked_speaking_sources(material,recent,desired_mode)
    if not candidates:
        diagnostics.speaking_observe('source_failure',category='SOURCE_UNUSABLE')
        raise ValueError('No suitable English Speaking source was found.')
    selected=candidates[0]
    diagnostics.speaking_observe('source_result',block_length=len(selected['text']),eligible_count=len(candidates))
    diagnostics.speaking_observe('source_choice',kind=selected['kind'],count=len(candidates),history_count=min(40,len(recent)))
    return selected['text'],selected['kind']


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
    if version==3:
        from app.services.speaking_pdf import validate_snapshot
        return validate_snapshot(value,task,level)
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
    result=(NATIVE_PREFIX if value['version']==3 else PREFIX)+json.dumps(value,ensure_ascii=False,separators=(',',':'))
    if len(result)>6500:raise ValueError('Saved Speaking evidence is unavailable.')
    return result


def decode(instruction,task,level):
    if not isinstance(instruction,str):return None
    prefix=next((p for p in (PREFIX,NATIVE_PREFIX) if instruction.startswith(p)),None)
    if prefix is None:
        if instruction.startswith('_ulex_speaking_source_'):raise ValueError('Unsupported Speaking source version.')
        return None
    if len(instruction)>6500:raise ValueError('Saved Speaking evidence is unavailable.')
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Saved Speaking evidence is unavailable.')
            result[key]=value
        return result
    try:
        value=validate(json.loads(instruction[len(prefix):],object_pairs_hook=pairs),task,level)
        if (prefix==NATIVE_PREFIX)!=(value['version']==3):raise ValueError('Speaking prefix mismatch.')
        return value
    except (ValueError,TypeError,KeyError):raise ValueError('Saved Speaking evidence is unavailable.') from None


def public_response(response):
    if response.get('skill')!='speaking':return response
    evidence=decode(response.get('instruction'),response.get('question'),response.get('level'))
    if not evidence:return response
    if evidence['version']==3 and evidence['material_id']!=response.get('material_id'):raise ValueError('Speaking material mismatch.')
    result={**response,'instruction':evidence['instruction']}
    result.pop('speaking_context',None)
    if evidence.get('version') in (2,3) and evidence['public_context'] is not None:
        result['speaking_context']={'text':evidence['public_context'],**({'kind':'MODEL_PARAPHRASE'} if evidence['version']==3 else {})}
    return result


def load(session,task,level):
    rows=supabase_select('practice_generation_actions',{'session_id':f"eq.{session['id']}",
        'owner_id':f"eq.{session['student_id']}",'skill':'eq.speaking',
        'select':'action_id,owner_id,session_id,material_id,skill,cefr_level,safe_response','limit':'2'})
    if not rows:return None  # Legacy sessions: no source-factual claim authority.
    if len(rows)!=1:raise ValueError('Saved Speaking evidence is unavailable.')
    row=rows[0];response=row.get('safe_response')
    if (str(row.get('owner_id'))!=str(session['student_id']) or str(row.get('session_id'))!=str(session['id'])
        or row.get('skill')!='speaking' or row.get('cefr_level')!=level or not isinstance(response,dict)
        or response.get('skill')!='speaking' or response.get('session_id')!=str(session['id']) or response.get('question')!=task or response.get('level')!=level):
        raise ValueError('Saved Speaking evidence is unavailable.')
    from app.services.speaking_task import grading_source
    snapshot=decode(response.get('instruction'),task,level)
    if snapshot and snapshot['version']==3:
        if (snapshot['owner_id']!=str(session['student_id']) or snapshot['material_id']!=str(session.get('material_id'))
            or response.get('material_id')!=session.get('material_id') or row.get('material_id')!=session.get('material_id')
            or row.get('action_id')!=snapshot['action_id']):
            raise ValueError('Speaking material/owner binding mismatch.')
    public=grading_source(snapshot)
    return BoundSource(public,snapshot) if snapshot and snapshot['version']==3 else public
