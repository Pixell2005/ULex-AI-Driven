"""Explicit local opt-in only. No logging, HTTP output or automatic upload.

Candidate excerpts are sensitive. Never accept request/profile/provider objects
into the output schema. All public hooks fail closed without changing behavior.
"""
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
import json
import re
import uuid

OUTPUT = Path(__file__).resolve().parents[2] / '.diagnostics' / 'private'
MAX_CANDIDATES = 30
MAX_BYTES = 262144
MAX_STRING = 3000
MAX_ITEMS = 40
_current = ContextVar('deep_generation_capture', default=None)


def harmless(fn):
    @wraps(fn)
    def safe(*args, **kwargs):
        try:return fn(*args, **kwargs)
        except Exception:return None  # Never stringify or log private exceptions.
    return safe


class Capture:
    def __init__(self, request_id):
        self.data = {'request_id':str(uuid.UUID(request_id)), 'rejected_candidates':[],
                     'truncated':False, 'limits':{'candidates':MAX_CANDIDATES,'bytes':MAX_BYTES,'string':MAX_STRING,'items':MAX_ITEMS}}
        self.attempt = 0
        self.passages = {}
        self.candidate = None
        self.excluded = set()
        self.parts = set()
        self.lock = OUTPUT / '.capture.lock'

    def exclude(self, values):
        for value in values:
            if isinstance(value,str) and value:
                self.excluded.add(value)
                self.parts.update(re.findall(r'\w+',value.casefold()))

    def text(self, value, limit=MAX_STRING):
        if not isinstance(value,str):return None
        if len(value)>limit:self.data['truncated']=True
        value=value[:limit]
        patterns=[r'https?://[^\s<>"\']+',r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',
                  r'\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b',
                  r'\beyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b',
                  r'\b(?:sk-|sb_secret_|sb_publishable_)[A-Za-z0-9_-]+\b',
                  r'\bbearer\s+\S+',
                  r'\b(?:password|refresh[_ -]?token|cookies?|authorization|apikey|api[_ -]?key)\s*[:=]\s*[^\n]*']
        for pattern in patterns:
            if '@' in pattern and '@' not in value:continue
            for match in re.finditer(pattern,value,re.I):self.parts.update(re.findall(r'\w+',match.group().casefold()))
            value=re.sub(pattern,'[REDACTED]',value,flags=re.I)
        for secret in sorted(self.excluded,key=len,reverse=True):
            value=re.sub(re.escape(secret),'[REDACTED]',value,flags=re.I)
        for part in sorted(self.parts,key=len,reverse=True):
            value=re.sub(r'\b'+re.escape(part)+r'\b','[REDACTED]',value,flags=re.I)
        return value

    def clean(self,value,depth=0):
        if depth>7:return None
        if isinstance(value,str):return self.text(value)
        if value is None or type(value) in (bool,int):return value
        if isinstance(value,(list,tuple,set)):
            if len(value)>MAX_ITEMS:self.data['truncated']=True
            items=sorted(value) if isinstance(value,set) else value
            return [self.clean(item,depth+1) for item in list(items)[:MAX_ITEMS]]
        if isinstance(value,dict):return {key:self.clean(item,depth+1) for key,item in value.items()}
        return None


@harmless
def start(request_id):
    from app.core.config import settings
    if not (settings.GENERATION_DIAGNOSTICS and settings.GENERATION_DEEP_DIAGNOSTICS
            and settings.APP_ENV.strip().lower() in ('development','test')):return None
    capture=Capture(request_id)
    OUTPUT.mkdir(parents=True,exist_ok=True)
    # Non-blocking cross-process lock: concurrent requests simply skip capture.
    # A stale lock after process termination is removed manually, never guessed.
    with capture.lock.open('x',encoding='utf-8') as handle:handle.write(capture.data['request_id'])
    capture.exclude([settings.OPENAI_API_KEY,settings.SUPABASE_SERVICE_ROLE_KEY])
    return _current.set(capture)


@harmless
def finish(token):
    if token is None:return
    capture=_current.get()
    try:
        if capture:
            payload=json.dumps(capture.data,ensure_ascii=True,separators=(',',':')).encode('utf-8')
            if len(payload)<=MAX_BYTES:
                # Exclusive creation; never overwrite a prior capture.
                with (OUTPUT/f"{capture.data['request_id']}.json").open('xb') as handle:handle.write(payload)
    finally:
        _current.reset(token)
        if capture:capture.lock.unlink(missing_ok=True)


@harmless
def exclude_auth(user_data,access_token):
    capture=_current.get()
    if not capture:return
    metadata=user_data.get('user_metadata') or {}
    values=[user_data.get('id'),user_data.get('email'),access_token]
    if isinstance(metadata,dict):
        values.extend(metadata.get(key) for key in ('name','full_name','display_name','first_name','last_name'))
    # Redaction-only in memory; identity and token values never enter data/file.
    capture.exclude(values)


@harmless
def attempt(number):
    capture=_current.get()
    if capture and type(number) is int and 1<=number<=3:capture.attempt=number


@harmless
def provider_passage(value):
    capture=_current.get()
    if capture:capture.passages[capture.attempt]=capture.text(value)


@harmless
def begin_candidate(row,passage,blueprint):
    capture=_current.get()
    if not capture:return
    capture.candidate=None
    capture.side=None
    if len(capture.data['rejected_candidates'])>=MAX_CANDIDATES:
        capture.data['truncated']=True;return
    row=row if isinstance(row,dict) else {}
    evidence=row.get('evidence');evidence=evidence if isinstance(evidence,dict) else {}
    original_options=row.get('options')
    options=original_options[:4] if isinstance(original_options,list) else []
    key=row.get('correct_index')
    capture.candidate={'attempt':capture.attempt,'blueprint':list(blueprint),
        'question_type':capture.text(row.get('question_type'),40),
        'option_count':min(1000,len(original_options)) if isinstance(original_options,list) else None,
        'options_array':isinstance(original_options,list),
        'question':capture.text(row.get('question'),1000),
        'options':[capture.text(option,500) for option in options],
        'correct_index':key if type(key) is int and 0<=key<4 else None,
        'correct_option':capture.text(options[key],500) if type(key) is int and 0<=key<len(options) else None,
        'source_quote':capture.text(evidence.get('source_quote')),
        'passage_quote':capture.text(evidence.get('passage_quote')),
        'answer_support':capture.text(evidence.get('answer_support'),500),
        'generated_passage':capture.passages.get(capture.attempt,capture.text(passage)),
        'displayed_passage':capture.text(passage),
        'primary_category':None,'secondary_category':None,'decision_path':[],
        'source':None,'passage':None,'membership':None}
    # Preview normalized excerpts even if membership/structure fails before the
    # validator runs. Actual side observations replace these previews later.
    from app.services.answer_grounding import representation
    q=row.get('question');a=options[key] if type(key) is int and 0<=key<len(options) else None
    if isinstance(q,str) and isinstance(a,str):
        for side,quote in [('source',evidence.get('source_quote')),('passage',evidence.get('passage_quote'))]:
            if isinstance(quote,str):
                capture.candidate[side]=capture.clean(representation(q[:1000],a[:500],quote[:3000],''))


@harmless
def end_candidate():
    capture=_current.get()
    if capture:capture.candidate=None


@harmless
def reference_result(facts):
    capture=_current.get()
    if capture and capture.candidate is not None:
        capture.candidate['reference_facts']=facts
        if 'subreason' in facts:capture.candidate['secondary_category']=facts['subreason']


@harmless
def reading_references(selection, positions):
    """Private positions only, observed before adjacency/type rejection.

    Paragraph identity is unavailable in the current catalog: line breaks are
    not promoted to guessed paragraph semantics. No extra passage copy or IDs.
    """
    capture=_current.get()
    if not capture or capture.candidate is None:return
    if not isinstance(positions,list) or not 1<=len(positions)<=2:return
    if any(type(p) is not int or not 0<=p<len(selection.catalog) for p in positions):return
    ordered=sorted(positions);low,high=ordered[0],ordered[-1]
    capture.candidate['reference_provenance']={
        'selected_catalog_positions':ordered,'reference_count':len(ordered),
        'minimum_position':low,'maximum_position':high,
        'index_distance':high-low,'intervening_unit_count':max(0,high-low-1),
        'contiguous_span_character_count':min(3000,selection.catalog[high]['end']-selection.catalog[low]['start']),
        'paragraph_provenance_available':False,'same_paragraph':None,
        'same_or_adjacent_paragraph':None,'paragraph_distance':None}


@harmless
def retained_types(number, kinds):
    capture=_current.get()
    if not capture or type(number) is not int or not 1<=number<=3:return
    allowed={'detail','main_idea','vocabulary','cause_effect','inference',
             'sequence','purpose','interpretation','implication'}
    checked=list(dict.fromkeys(kind for kind in kinds if isinstance(kind,str) and kind in allowed))[:5]
    progress=capture.data.setdefault('attempt_progress',[])
    existing=next((item for item in progress if item['number']==number),None)
    if existing is None:
        existing={'number':number};progress.append(existing)
    existing['retained_blueprint_types_after_attempt']=checked


@harmless
def grounding_provenance(record):
    """Derive counts from existing private projections; never affect validation.

    Known morphology means equivalence already implemented by tokens(), not
    arbitrary suffix stripping or a new synonym/semantic rule.
    """
    from app.services.answer_grounding import facts, tokens, ALIASES
    from app.services.exercise_design import normalize
    answer=record.get('correct_option') or '';quote=record.get('source_quote') or ''
    passage=record.get('displayed_passage') or '';projection=record.get('source') or {}
    anchors=facts(answer)
    clauses=projection.get('clauses') or []
    supports=[set(c.get('anchors') or [])|set(c.get('resolved_names') or []) for c in clauses]
    # Mirror the failing check's best single-clause overlap, not a union of facts.
    best=max(supports,key=lambda support:len(anchors & support),default=set())
    missing=anchors-best
    raw_missing=set(normalize(answer).split())-set(normalize(quote).split())
    # Only an already-known alias with a simple inflection surface qualifies;
    # semantic aliases (e.g. different lexical roots) do not count as morphology.
    cited_words=set(normalize(quote).split())
    def simple_form(word,root):
        return word in {root,root+'s',root+'es',root+'ed',root+'ing',
                        root[:-1]+'ies' if root.endswith('y') else root,
                        root[:-1]+'ied' if root.endswith('y') else root,
                        root[:-1]+'ing' if root.endswith('e') else root}
    variants={word for word in raw_missing if word in ALIASES and simple_form(word,ALIASES[word])
              and any(ALIASES.get(cited,cited)==ALIASES[word] and simple_form(cited,ALIASES[word]) for cited in cited_words)}
    variant_anchors=set().union(*(facts(word) for word in variants))
    record['grounding_provenance']={
        'normalized_answer_anchor_count':min(1000,len(anchors)),
        'supported_anchor_count':min(1000,len(anchors & best)),
        'missing_anchor_count':min(1000,len(missing)),
        'all_missing_anchors_elsewhere_in_display':bool(missing) and missing<=facts(passage),
        'all_missing_anchors_known_morphology_in_cited_span':bool(missing) and missing<=variant_anchors,
        'known_normalization_variant_count':min(1000,len(variants)),
        'missing_anchor_scope':'best_single_cited_clause',
        'question_type':record.get('question_type') if record.get('question_type') in
            ('detail','main_idea','vocabulary','cause_effect','inference','sequence','purpose','interpretation','implication') else None,
        'primary_category':'ANSWER_NOT_SUPPORTED',
        'secondary_category':record.get('secondary_category') if record.get('secondary_category') in
            ('ANSWER_ENTITY_MISMATCH','ANSWER_NUMBER_MISMATCH','ANSWER_POLARITY_MISMATCH','ANSWER_ANCHOR_MISSING','ANSWER_LEXICAL_SUPPORT_LOW') else None}


@harmless
def resolved_evidence(evidence):
    """Private opt-in capture of resolved excerpts, never the complete source."""
    capture=_current.get()
    if capture and capture.candidate is not None and isinstance(evidence,dict):
        for key in ('source_quote','passage_quote','answer_support'):
            if key in evidence:capture.candidate[key]=capture.text(evidence[key],500 if key=='answer_support' else MAX_STRING)


@harmless
def observe(side,producer):
    capture=_current.get()
    if capture and capture.candidate is not None:
        capture.side=side
        capture.candidate[side]=capture.clean(producer())
        capture.candidate[side]['visited']=True


@harmless
def matching(clauses):
    capture=_current.get()
    if capture and capture.candidate is not None and getattr(capture,'side',None):
        capture.candidate[capture.side]['matching_clauses']=capture.clean(clauses)


@harmless
def step(code,clause=None):
    capture=_current.get()
    if capture and capture.candidate is not None:
        capture.candidate['decision_path'].append({'side':getattr(capture,'side',None),'step':code})
        if clause is not None:
            capture.candidate[capture.side]['selected_clause']=capture.text(clause() if callable(clause) else clause)


@harmless
def failure(reason,category):
    capture=_current.get()
    if capture and capture.candidate is not None:
        capture.candidate['secondary_category']=reason
        step(category)


@harmless
def membership(producer):
    capture=_current.get()
    if capture and capture.candidate is not None:capture.candidate['membership']=producer()


@harmless
def rejected(category):
    capture=_current.get()
    if not capture or capture.candidate is None:return
    record=capture.candidate;capture.candidate=None
    record['primary_category']=category
    if category=='ANSWER_NOT_SUPPORTED':grounding_provenance(record)
    # Re-clean after all fields/normalizations have discovered sensitive spans.
    record=capture.clean(record)
    proposed={**capture.data,'rejected_candidates':capture.data['rejected_candidates']+[record]}
    if len(json.dumps(proposed,ensure_ascii=True,separators=(',',':')).encode('utf-8'))<=MAX_BYTES-256:
        capture.data['rejected_candidates'].append(record)
    else:capture.data['truncated']=True


@harmless
def semantic_batch(request, results=None, question_types=None):
    """Opt-in private bounded context for a future controlled acceptance.

    Caller supplies only the dedicated minimal verifier payload and parsed enum
    contract. Never pass SDK envelopes, credentials or free-form provider bodies.
    Existing environment gates, cleaning and aggregate byte cap still apply.
    """
    capture=_current.get()
    if not capture:return
    field='semantic_verifier_input' if results is None else 'semantic_verifier_output'
    value=capture.clean(request if results is None else verifier_structure(results,question_types))
    proposed={**capture.data,field:value}
    if len(json.dumps(proposed,ensure_ascii=True,separators=(',',':')).encode('utf-8'))<=MAX_BYTES-256:
        capture.data[field]=value
    else:capture.data['truncated']=True


@harmless
def verifier_structure(data, question_types=None):
    """Fixed structural fields only, including invalid parsed output. No bodies."""
    from app.services.reading_semantics import VERDICTS, REASONS
    from app.services import semantic_review_contract as contract
    from app.core import semantic_review_diagnostics as review_diag
    root=isinstance(data,dict)
    rows=data.get('results') if root else None
    required={'candidate_index','semantic_verdict','unique_answer','type_compatible','supported_option_index','reason_code','correct_answer_explanation','option_assessments'}
    result={'root_is_object':root,'results_present':root and 'results' in data,
        'extra_root_field_count':min(1000,len(set(data)-{'results'})) if root else 0,
        'results_is_array':isinstance(rows,list),'result_count':min(1000,len(rows)) if isinstance(rows,list) else None,
        'results':[]}
    for row in (rows[:20] if isinstance(rows,list) else []):
        if not isinstance(row,dict):result['results'].append({'row_is_object':False});continue
        value={'row_is_object':True,'required_fields_present':sorted(required & set(row)),
               'extra_field_count':min(1000,len(set(row)-required))}
        for key,allowed in [('semantic_verdict',VERDICTS),('reason_code',REASONS)]:
            item=row.get(key)
            value[key]=item if type(item) is str and item in allowed else None
        item=row.get('unique_answer');value['unique_answer']=item if type(item) is bool else None
        item=row.get('type_compatible');value['type_compatible']=item if type(item) is bool else None
        for key in ('candidate_index','supported_option_index'):
            item=row.get(key)
            value[key]=item if type(item) is int and 0<=item<=1000 else None
        index=value['candidate_index']
        kind=question_types[index] if isinstance(question_types,list) and type(index) is int and 0<=index<len(question_types) else None
        value['authoritative_question_type']=kind if type(kind) is str and kind in contract.TYPES else None
        value.update({'correct_'+k:v for k,v in review_diag.text_shape(row.get('correct_answer_explanation'),contract.CORRECT_LIMIT).items()})
        options=row.get('option_assessments')
        value['option_assessments_is_array']=isinstance(options,list)
        value['option_assessment_count']=min(1000,len(options)) if isinstance(options,list) else None
        value['option_assessments']=[]
        for option in options[:4] if isinstance(options,list) else []:
            option=option if isinstance(option,dict) else {}
            idx=option.get('option_index');status=option.get('assessment')
            value['option_assessments'].append({'option_index':idx if type(idx) is int and 0<=idx<4 else None,
                'assessment_enum':status if type(status) is str and status in contract.STATUSES else None,
                **review_diag.text_shape(option.get('explanation'),contract.OPTION_LIMIT)})
        result['results'].append(value)
    return result


@harmless
def review_result(index, valid, facts):
    """Amend structural snapshot only, within the existing opt-in byte cap."""
    capture=_current.get()
    if not capture:return
    from app.core import semantic_review_diagnostics as review_diag
    facts=review_diag.safe_failure(facts)
    output=capture.data.get('semantic_verifier_output',{})
    # Copy before updating; an over-budget observation cannot replace the snapshot.
    import copy
    output=copy.deepcopy(output)
    row=next((r for r in output.get('results',[]) if r.get('candidate_index')==index),None)
    if row is None:return
    if row.get('review_validation_result')=='FAIL':return
    row['review_validation_result']='PASS' if valid else 'FAIL'
    if valid:
        row['correct_explanation_style_check_result']='PASS'
        for option in row['option_assessments']:option['explanation_style_check_result']='PASS'
    else:
        row['first_failure']=facts
        if facts['failing_relationship']=='EXPLANATION_STYLE_INCOMPATIBLE':
            if facts['failing_option_index'] is None:row['correct_explanation_style_check_result']=facts['failing_style_check'] or 'FAIL'
            else:
                for option in row['option_assessments']:
                    if option['option_index']==facts['failing_option_index']:option['explanation_style_check_result']=facts['failing_style_check'] or 'FAIL'
    proposed={**capture.data,'semantic_verifier_output':output}
    if len(json.dumps(proposed,ensure_ascii=True,separators=(',',':')).encode('utf-8'))<=MAX_BYTES-256:
        capture.data['semantic_verifier_output']=output
    else:capture.data['truncated']=True


@harmless
def candidate_rejection(index,reason):
    """One fixed first reason per mapped private row; never exception prose."""
    capture=_current.get()
    if not capture:return
    from app.core import verifier_diagnostics as observe
    if reason not in observe.REJECTIONS:return
    import copy
    output=copy.deepcopy(capture.data.get('semantic_verifier_output',{}))
    row=next((r for r in output.get('results',[]) if r.get('candidate_index')==index),None)
    if row is None:return
    row.setdefault('candidate_rejection_reason',reason)
    proposed={**capture.data,'semantic_verifier_output':output}
    if len(json.dumps(proposed,ensure_ascii=True,separators=(',',':')).encode('utf-8'))<=MAX_BYTES-256:
        capture.data['semantic_verifier_output']=output
    else:capture.data['truncated']=True


@harmless
def verifier_metadata(fields):
    """Private terminal metadata, never raw SDK objects or provider content."""
    from app.core import verifier_diagnostics as observe
    capture=_current.get()
    if not capture or not isinstance(fields,dict):return
    checked={}
    enums={'verifier_failure_reason':observe.FAILURES,'first_candidate_failure':observe.REJECTIONS,'verifier_substage':observe.SUBSTAGES,
           'verifier_finish_reason':observe.FINISH_REASONS,'verifier_sdk_exception_class':observe.SDK_CLASSES,
           'verifier_http_status_class':{'2xx','3xx','4xx','5xx','unknown'}}
    from app.core import semantic_review_diagnostics as review_diag
    enums.update(semantic_review_failure_subreason=review_diag.SUBREASONS,
        semantic_review_failing_question_type=review_diag.TYPES,
        semantic_review_failing_assessment_enum=review_diag.STATUSES,
        semantic_review_failing_style_rule=review_diag.RULES)
    for key,allowed in enums.items():
        value=fields.get(key)
        if type(value) is str and value in allowed:checked[key]=value
    for key in ('verifier_transport_returned','verifier_request_started','verifier_refusal_present','verifier_content_present'):
        if type(fields.get(key)) is bool:checked[key]=fields[key]
    for key,limit in {'verifier_content_length':100000,'verifier_elapsed_ms':180000,
                      'verifier_prompt_tokens':1000000,'verifier_completion_tokens':1000000,'verifier_total_tokens':2000000}.items():
        if type(fields.get(key)) is int:checked[key]=min(limit,max(0,fields[key]))
    proposed={**capture.data,'semantic_verifier_metadata':checked}
    if len(json.dumps(proposed,ensure_ascii=True,separators=(',',':')).encode('utf-8'))<=MAX_BYTES-256:
        capture.data['semantic_verifier_metadata']=checked
    else:capture.data['truncated']=True
