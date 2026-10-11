"""Backend-only stable evidence IDs; exact excerpts, no fuzzy citation repair."""
import re
from app.core import generation_diagnostics as diag


def evidence_units(text,prefix='S',*,max_units=120):
    """Bounded, ordered, exact source slices. Never include text outside window."""
    max_units=max(1,min(12000,max_units))
    result=[]
    for match in re.finditer(r'.+?(?:[.!?](?=\s|$)|\n+|$)',text[:12000],re.S):
        value=match.group().strip()
        while value:
            end=len(value) if len(value)<=800 else value.rfind(' ',0,800)
            if end<=0:end=min(800,len(value))
            piece=value[:end].strip();value=value[end:].strip()
            if piece:result.append({'id':f'{prefix}{len(result)+1}','text':piece})
            if len(result)>=max_units:return result
    return result


def candidate_budget(kinds):
    count=len(kinds)
    return {kind:10//count+(index<10%count) for index,kind in enumerate(kinds)} if count else {}


def _reference_stats(values,catalog,prefix):
    valid=sum(type(value) is str and value in catalog for value in values)
    diag.references(**{f'{prefix}_ids_returned_count':len(values),
                       f'{prefix}_ids_valid_count':valid,
                       f'{prefix}_ids_unknown_count':len(values)-valid})


def _shared_failure(reason,category='EVIDENCE_NOT_IN_SOURCE'):
    diag.references(shared_passage_reference_failure=True,shared_passage_reference_reason=reason)
    return diag.invalid('Invalid shared passage reference',category)


def resolve_passage(data,material,skill,authoritative=None):
    """Select source sentences for a verbatim passage in the reference contract.
    Legacy text-only outputs retain all existing strict validation gates.
    """
    catalog={u['id']:u['text'] for u in evidence_units(material)}
    diag.references(source_unit_count_available=len(catalog),source_ids_requested_count=min(8,len(catalog)) if authoritative is None else 0)
    if not isinstance(data,dict):return data
    key='passage' if skill=='reading' else 'script'
    if authoritative is not None:
        diag.references(passage_unit_count=len(evidence_units(authoritative,'P')))
        return {**data,key:authoritative}
    if 'passage_source_ids' not in data:
        # Legacy text remains supported, but missing selectors cannot silently
        # turn an ID-contract response into a missing/unsafe passage.
        if not isinstance(data.get(key),str) or not data[key].strip():
            raise _shared_failure('missing')
        diag.references(legacy_quote_path_used=True,passage_unit_count=len(evidence_units(data[key],'P')))
        return data
    diag.references(evidence_id_path_used=True)
    ids=data['passage_source_ids']
    if not isinstance(ids,list):
        diag.references(malformed_reference_count=1)
        raise _shared_failure('malformed')
    _reference_stats(ids,catalog,'source')
    if not 1<=len(ids)<=8 or any(type(i) is not str for i in ids):
        diag.references(malformed_reference_count=1)
        raise _shared_failure('malformed')
    if any(i not in catalog for i in ids):raise _shared_failure('unknown')
    if len(set(ids))!=len(ids):raise _shared_failure('duplicate','INVALID_STRUCTURE')
    # Preserve source order: a passage cannot move an antecedent behind its pronoun.
    ordered=sorted(ids,key=lambda i:int(i[1:]))
    passage='\n'.join(catalog[i] for i in ordered)
    if len(passage)>3000:raise _shared_failure('too_long','INVALID_STRUCTURE')
    diag.references(passage_unit_count=len(evidence_units(passage,'P')))
    return {**data,key:passage}


def resolve_row(row,material,passage):
    try:
        return _resolve_row(row,material,passage)
    except ValueError:
        diag.references(candidate_reference_failures=1)
        raise


def _resolve_row(row,material,passage):
    """Resolve each member independently; a bad ID must not erase good rows."""
    evidence=row.get('evidence')
    if not isinstance(evidence,dict):return row
    if 'source_id' not in evidence and 'passage_id' not in evidence:
        diag.references(legacy_quote_path_used=True)
        return row
    diag.references(evidence_id_path_used=True)
    source={u['id']:u['text'] for u in evidence_units(material)}
    displayed={u['id']:u['text'] for u in evidence_units(passage,'P')} if isinstance(passage,str) else {}
    sid,pid=evidence.get('source_id'),evidence.get('passage_id')
    if type(sid) is not str or 'passage_id' in evidence and type(pid) is not str:
        diag.references(malformed_reference_count=1)
    _reference_stats([sid],source,'source')
    if 'passage_id' in evidence:_reference_stats([pid],displayed,'passage')
    if type(sid) is not str or sid not in source:raise diag.invalid('Invalid source evidence reference','EVIDENCE_NOT_IN_SOURCE')
    from app.services.exercise_design import normalize
    if 'passage_id' in evidence:
        if type(pid) is not str or pid not in displayed:raise diag.invalid('Invalid passage evidence reference','EVIDENCE_NOT_IN_PASSAGE')
        support=displayed[pid]
    else:
        # Initial generation has no pre-existing P catalog. Its selected source
        # unit is also the displayed evidence, only if exact membership holds.
        # Never guess/repair a supplied invalid P ID.
        if not isinstance(passage,str) or normalize(source[sid]) not in normalize(passage):
            raise diag.invalid('Source unit absent from displayed passage','EVIDENCE_NOT_IN_PASSAGE')
        support=source[sid]
        diag.references(derived_passage_reference_count=1)
    # If both forms are supplied, reject conflicting quotes; IDs cannot mask
    # invented explicit evidence. Resolved output never exports the internal IDs.
    for key,value in [('source_quote',source[sid]),('passage_quote',support)]:
        if key in evidence and (not isinstance(evidence[key],str) or normalize(evidence[key])!=normalize(value)):
            raise diag.invalid('Conflicting evidence reference','EVIDENCE_NOT_IN_SOURCE' if key=='source_quote' else 'EVIDENCE_NOT_IN_PASSAGE')
    checked={'source_quote':source[sid],'passage_quote':support}
    if 'answer_support' in evidence:checked['answer_support']=evidence['answer_support']
    return {**row,'evidence':checked}
