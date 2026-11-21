"""Writing-only durable task envelopes in the existing instruction RPC slot."""
import json
import uuid
from app.services.writing_policy import POLICY, instruction, bind_task
from app.services.supabase_service import supabase_select

PREFIX = '_ulex_writing_task_v1:'
PDF_PREFIX = '_ulex_writing_task_v2:'
VISIBLE_PREFIX = '_ulex_writing_task_v3:'
FIELDS = {'version','action_id','owner_id','material_id','level','task_type','objective',
          'requirements','question','instruction','word_policy','source'}


def text(value, limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError('Invalid Writing task contract.')
    return value


def identifier(value):
    if not isinstance(value,str) or str(uuid.UUID(value))!=value:
        raise ValueError('Invalid Writing task identity.')
    return value


def render(objective, requirements):
    return objective+'\n\nRequirements:\n'+'\n'.join(f'{i+1}. {row["text"]}' for i,row in enumerate(requirements))


def create(candidate, source, level, identity, *, catalog, invocation, observation=None):
    def note(code, **flags):
        # Optional observation cannot change validation or leak input values.
        try:
            if observation is not None:observation.mark(code, **flags)
        except Exception:
            pass
    note('CANDIDATE_FIELDS_INVALID')
    if isinstance(candidate,dict) and set(candidate)=={'objective','requirements'}:
        note('SOURCE_ID_MISSING')
        raise ValueError('Writing source ID is required.')
    if not isinstance(candidate,dict) or set(candidate)!={'objective','requirements','source_id'}:
        raise ValueError('Invalid Writing task candidate.')
    note('OBJECTIVE_INVALID' if isinstance(candidate['objective'],str) else 'OBJECTIVE_TYPE_INVALID')
    objective=text(candidate['objective'],400)
    requirements=candidate['requirements']
    note('REQUIREMENT_COUNT_INVALID' if isinstance(requirements,list) else 'REQUIREMENTS_TYPE_INVALID')
    if not isinstance(requirements,list) or not 1<=len(requirements)<=4:
        raise ValueError('Invalid Writing task requirements.')
    def requirement(row):
        note('REQUIREMENT_INVALID' if isinstance(row,str) else 'REQUIREMENT_TYPE_INVALID')
        return text(row,200)
    requirements=[{'id':f'R{i+1}','text':requirement(row),'kind':'SEMANTIC'} for i,row in enumerate(requirements)]
    note('REQUIREMENTS_DUPLICATE')
    if len({row['text'].casefold() for row in requirements})!=len(requirements):
        raise ValueError('Duplicate Writing requirement.')
    from app.services.writing_source import resolve, SourceCatalogError
    note('SOURCE_ID_INVALID', schema_ok=True)
    try:
        evidence=resolve(catalog,candidate['source_id'],source,level,identity,invocation=invocation)
    except SourceCatalogError as error:
        note(error.code)
        raise
    question=render(objective,requirements)
    note('WORD_POLICY_CONFLICT' if level in POLICY['recommended'] else 'SERVER_CONFIGURATION_INVALID')
    bind_task({'question':question},level)
    note('ENVELOPE_CONSTRUCTION_FAILED')
    result={'version':1,**{key:identifier(identity[key]) for key in ('action_id','owner_id','material_id')},
            'level':level,'task_type':'OPEN_RESPONSE','objective':objective,'requirements':requirements,
            'question':question,'instruction':instruction(level),
            'word_policy':{'minimum_submit':POLICY['minimum_submit'],'recommended':POLICY['recommended'][level]},
            'source':evidence}
    note('ENVELOPE_VALIDATION_FAILED')
    result=validate(result)
    note('ACCEPTED', envelope_ok=True)
    return result


def validate(value):
    if (not isinstance(value,dict) or set(value)!=(FIELDS | {'category','context'} if value.get('version')==3 else FIELDS)
            or type(value['version']) is not int or value['version'] not in (1,2,3)):
        raise ValueError('Invalid Writing task version.')
    if value['version']==3:validate_context(value)
    for key in ('action_id','owner_id','material_id'):identifier(value[key])
    if value['level'] not in POLICY['recommended'] or value['task_type']!='OPEN_RESPONSE':raise ValueError('Invalid Writing task level/type.')
    text(value['objective'],400);text(value['question'],1500);text(value['instruction'],500)
    rows=value['requirements']
    if not isinstance(rows,list) or not 1<=len(rows)<=4:raise ValueError('Invalid Writing task requirements.')
    for i,row in enumerate(rows):
        if not isinstance(row,dict) or set(row)!={'id','text','kind'} or row['id']!=f'R{i+1}' or row['kind']!='SEMANTIC':
            raise ValueError('Invalid Writing task requirement.')
        text(row['text'],200)
    if len({r['text'].casefold() for r in rows})!=len(rows) or value['question']!=render(value['objective'],rows):
        raise ValueError('Writing task display mismatch.')
    policy=value['word_policy']
    if (not isinstance(policy,dict) or set(policy)!={'minimum_submit','recommended'} or type(policy['minimum_submit']) is not int
            or policy['minimum_submit']!=20 or policy['recommended']!=POLICY['recommended'][value['level']]):
        raise ValueError('Invalid Writing word policy.')
    if value['instruction']!=instruction(value['level']):raise ValueError('Invalid Writing instruction.')
    source=value['source']
    if value['version'] in (2,3):
        from app.services.writing_pdf import validate_source
        validate_source(source)
        return value
    if (not isinstance(source,dict) or set(source)!={'sha256','quote','start','end'} or
            not isinstance(source['sha256'],str) or len(source['sha256'])!=64 or any(c not in '0123456789abcdef' for c in source['sha256']) or
            type(source['start']) is not int or type(source['end']) is not int or not 0<=source['start']<source['end']<=12000):
        raise ValueError('Invalid Writing provenance.')
    text(source['quote'],1500)
    if source['end']-source['start']!=len(source['quote']):raise ValueError('Invalid Writing provenance span.')
    return value


def encode(value):
    validate(value)
    result={1:PREFIX,2:PDF_PREFIX,3:VISIBLE_PREFIX}[value['version']]+json.dumps(value,ensure_ascii=False,separators=(',',':'))
    if len(result)>16000:raise ValueError('Writing task envelope exceeds limit.')
    return result


def decode(raw):
    if not isinstance(raw,str):raise ValueError('Writing instruction unavailable.')
    if not raw.startswith('_ulex_writing_task_'):return None
    prefix=next((p for p in (PREFIX,PDF_PREFIX,VISIBLE_PREFIX) if raw.startswith(p)),None)
    if prefix is None or len(raw)>16000:raise ValueError('Unsupported Writing task version.')
    def unique(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Duplicate Writing task field.')
            result[key]=value
        return result
    try:
        value=validate(json.loads(raw[len(prefix):],object_pairs_hook=unique))
        if value['version']!={PREFIX:1,PDF_PREFIX:2,VISIBLE_PREFIX:3}[prefix]:raise ValueError('Writing task prefix mismatch.')
        return value
    except (ValueError,TypeError,KeyError,IndexError,AttributeError):raise ValueError('Invalid saved Writing task contract.') from None


def public(value):
    validate(value)
    return {**{key:value[key] for key in ('action_id','material_id','level','task_type','objective','requirements','word_policy')},
            **({'version':2,'category':value['category'],'context':value['context']} if value['version']==3 else {'version':1})}


def validate_context(value):
    if value.get('category')=='SOURCE_DEPENDENT':text(value.get('context'),5000)
    elif value.get('category')!='SELF_CONTAINED' or value.get('context') is not None:
        raise ValueError('Invalid Writing visible context.')


def validate_public(value):
    if not isinstance(value,dict) or set(value)!=({'version','action_id','material_id','level','task_type','objective','requirements','word_policy'} | ({'category','context'} if value.get('version')==2 else set())):
        raise ValueError('Invalid public Writing task.')
    if type(value['version']) is not int or value['version'] not in (1,2) or value['level'] not in POLICY['recommended'] or value['task_type']!='OPEN_RESPONSE':
        raise ValueError('Invalid public Writing task version/level.')
    if value['version']==2:validate_context(value)
    identifier(value['action_id']);identifier(value['material_id']);text(value['objective'],400)
    rows=value['requirements']
    if not isinstance(rows,list) or not 1<=len(rows)<=4:raise ValueError('Invalid Writing requirements.')
    for i,row in enumerate(rows):
        if not isinstance(row,dict) or set(row)!={'id','text','kind'} or row['id']!=f'R{i+1}' or row['kind']!='SEMANTIC':raise ValueError('Invalid Writing requirement.')
        text(row['text'],200)
    if len({r['text'].casefold() for r in rows})!=len(rows):raise ValueError('Duplicate Writing requirement.')
    text(render(value['objective'],rows),1500)
    policy=value['word_policy']
    if (not isinstance(policy,dict) or set(policy)!={'minimum_submit','recommended'} or type(policy['minimum_submit']) is not int
            or policy['minimum_submit']!=20 or policy['recommended']!=POLICY['recommended'][value['level']]):raise ValueError('Invalid Writing word policy.')
    return value


def public_response(response):
    if response.get('skill')!='writing':return response
    envelope=decode(response.get('instruction'))
    if envelope is None:return response
    if (response.get('question')!=envelope['question'] or response.get('level')!=envelope['level']
            or response.get('material_id')!=envelope['material_id']):raise ValueError('Writing response context mismatch.')
    return {**response,'instruction':envelope['instruction'],'writing_task':public(envelope)}


def load(session, question, level):
    try:
        rows=supabase_select('practice_generation_actions',{
            'session_id':f"eq.{session['id']}",'owner_id':f"eq.{session['student_id']}",'skill':'eq.writing',
            'select':'action_id,owner_id,session_id,material_id,skill,cefr_level,safe_response','limit':'2'})
    except (ValueError,RuntimeError):raise RuntimeError('Saved Writing task could not be loaded reliably. Please retry.') from None
    if not rows:return None  # Pre-envelope pending practice: explicit legacy path.
    if len(rows)!=1:raise ValueError('Writing task action is ambiguous.')
    row=rows[0];response=row.get('safe_response')
    if (str(row.get('owner_id'))!=str(session['student_id']) or str(row.get('session_id'))!=str(session['id'])
            or row.get('skill')!='writing' or row.get('cefr_level')!=level or not isinstance(response,dict)
            or response.get('session_id')!=str(session['id']) or response.get('skill')!='writing'
            or response.get('level')!=level or response.get('question')!=question):
        raise ValueError('Writing task action mismatch.')
    envelope=decode(response.get('instruction'))
    if envelope is None:return None
    if (envelope['owner_id']!=str(session['student_id']) or envelope['action_id']!=str(row.get('action_id'))
            or envelope['material_id']!=str(row.get('material_id')) or envelope['material_id']!=str(session.get('material_id'))
            or envelope['level']!=level or envelope['question']!=question or response.get('material_id')!=envelope['material_id']):
        raise ValueError('Writing task identity mismatch.')
    return envelope


async def generate(source,level,identity,recent=None,scores=None):
    from app.services import openai_service as provider
    from app.services.exercise_design import ExerciseData, LEVELS, difficulty_band, similarity
    from app.services.writing_source import build_catalog, SourceCatalogError
    from app.core import generation_diagnostics as diag
    from app.core.writing_generation_diagnostics import failure as provider_failure
    from app.core.writing_generation_diagnostics import EnvelopeObservation, source_failure, retry_instruction
    for key in ('action_id','owner_id','material_id'):identifier(identity[key])
    invocation=object()
    diag.stage('SOURCE_CATALOG')
    try:
        catalog=build_catalog(source,level,identity,invocation=invocation)
    except SourceCatalogError as error:
        source_failure(error.code)
        raise
    diag.stage('PROVIDER_SETUP')
    try:
        client=provider._get_client(max_retries=0,timeout=45.0)
    except Exception as error:
        provider_failure(error,boundary='CLIENT_SETUP',configured=bool(provider.settings.OPENAI_API_KEY))
        raise RuntimeError('Writing generation is temporarily unavailable.') from None
    system=('Create one English OPEN_RESPONSE Writing task from the authorized source. '
            'Return exactly one JSON object with objective:string (<=400 characters), requirements:1-4 distinct strings (<=200 each), '
            'source_id:one exact opaque ID from the offered source_catalog. Do not generate source_quote, identity, or provenance fields. '
            'Select one excerpt that supports the task; selecting an ID alone does not establish task relevance. '
            'The objective and every requirement will be shown verbatim. '
            'The selected excerpt must contain substantive teaching information, not only a title, byline, headers or publication metadata. '
            'The objective and EVERY material-based requirement must be answerable from that excerpt, not merely share its topic. '
            'A list of stage names permits identifying stages, not explaining their methods or purposes; '
            'request such detail only when the selected excerpt actually explains it. '
            'Use a smaller focused task if the excerpt cannot support four requirements. '
            'Use only source-supported facts, no hidden requirements or invented details. '
            'Personal tasks may explicitly ask the learner for their own information; never assume learner experiences. '
            'Clearly label imagined examples as hypothetical. If asking for a real-world example, state whether to use a case '
            'from the excerpt or an independently justified familiar example; do not require unstated research or specialist knowledge. '
            'Keep terminology, reasoning and scope appropriate to the actual CEFR, with enough context for the learner. '
            'Do not put word-count demands in objective or requirements; the server supplies word policy. '
            'Do not demand fabricated facts to reach a target. CEFR '+level+': '+LEVELS[level][0]+' '+instruction(level))
    recent=recent or [];scores=scores or []
    system+=' Within-level difficulty: '+difficulty_band(scores)+'. Keep the same CEFR; prefer a fresh grounded angle, not an invented fact.'
    messages=[{'role':'system','content':system},{'role':'user','content':json.dumps({'source_catalog':catalog.offered(),
        'recent_questions':[q[:1000] for q in recent[:40]],'recent_scores':scores[:8]},ensure_ascii=False)}]
    # At most two local-generation attempts reserve one of the TOTAL three
    # provider calls for verification. No unverified fallback can be returned.
    calls = 0
    for attempt in range(1,3):
        diag.begin_attempt(attempt);diag.provider(started=True)
        calls += 1
        diag.stage('PROVIDER_CALL')
        try:
            from app.services.writing_models import complete
            response=await complete(client,component='generation',messages=messages,
                response_format={'type':'json_object'},output_tokens=6000)
        except Exception as error:
            # Failures inside the SDK invocation are infrastructure failures,
            # not invalid Teacher source or invalid generated task content.
            provider_failure(error,boundary='SDK_REQUEST')
            raise RuntimeError('Writing generation is temporarily unavailable.') from None
        diag.provider(returned=True,status='success')
        diag.stage('PROVIDER_ENVELOPE')
        observation=EnvelopeObservation()
        try:
            observation.mark('PROVIDER_ENVELOPE_INVALID')
            content=response.choices[0].message.content or '{}'
            observation.mark('JSON_DECODE_FAILED')
            candidate=json.loads(content)
            observation.mark('CANDIDATE_FIELDS_INVALID', json_ok=True)
            envelope=create(candidate,source,level,identity,catalog=catalog,invocation=invocation,observation=observation)
            observation.mark('UNEXPECTED_LOCAL')
            fresh=all(similarity(envelope['question'],old)<.82 for old in recent[:5])
            observation.mark('ACCEPTED')
            observation.record()
            if not fresh and attempt == 1:
                messages.append({'role':'user','content':'Prefer a different grounded angle from recent tasks. Keep the same contract and source authority.'})
                continue
        except (ValueError,TypeError,KeyError,IndexError,AttributeError) as error:
            observation.record()
            if isinstance(error,SourceCatalogError) and error.code=='SOURCE_PROVENANCE_INVALID':
                raise RuntimeError('Writing source provenance could not be validated.') from None
            provider_failure(error,boundary='RESPONSE_PARSE',invalid_response=True)
            messages.append({'role':'user','content':retry_instruction(observation.code)})
            continue
        except Exception:
            observation.mark('UNEXPECTED_LOCAL')
            observation.record()
            raise  # Observe only; preserve the existing exception and no-retry path.
        # Deliberately outside candidate repair catches: UNSUPPORTED, UNCERTAIN,
        # invalid verifier contracts and transport failures stop without retry.
        from app.services.writing_generation_support import verify
        if calls >= 3:
            raise ValueError('Writing verification budget is exhausted.')
        calls += 1
        diag.begin_attempt(calls);diag.provider(started=True)
        diag.stage('SEMANTIC_VERIFIER')
        from app.services.writing_models import model as writing_model
        await verify(client, envelope, writing_model('verifier'))
        result=ExerciseData(envelope['question'],envelope['instruction'],None,None,None,None)
        result.writing_envelope=envelope
        return result
    raise ValueError('Writing task could not be validated.')
