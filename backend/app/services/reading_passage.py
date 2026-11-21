"""Server-owned contiguous Reading passage and passage-local evidence catalog."""
from dataclasses import dataclass
import hashlib
import json
from app.core import generation_diagnostics as diag
from app.services.evidence_units import evidence_units, resolve_row
from app.services.reading_reference_contract import MAX_EVIDENCE_UNITS, reference_limits

MAX_PASSAGE = 3000


@dataclass(frozen=True)
class ReadingPassage:
    text: str
    start: int
    end: int
    catalog: tuple
    source_unit_count: int


def _spans(text,prefix,*,max_units=120):
    spans=[];cursor=0
    for unit in evidence_units(text,prefix,max_units=max_units):
        start=text.find(unit['text'],cursor)
        if start<0:raise diag.invalid('Cannot locate exact evidence unit','INVALID_STRUCTURE')
        end=start+len(unit['text']);cursor=end
        spans.append({**unit,'start':start,'end':end})
    return spans


def select_reading_passage(source,level,*,action_id=None,material_id=None):
    source=source[:12000]
    # Selection scans the complete bounded window, rather than accidentally
    # restricting new actions to the old provider catalog's first 120 units.
    spans=_spans(source,'S',max_units=12000)
    if not spans:raise diag.invalid('Empty Reading source','INVALID_STRUCTURE')
    from app.services.reading_suitability import candidate_windows
    candidates,count,rejected,excluded=candidate_windows(source,spans,MAX_PASSAGE)
    if not candidates:
        diag.passage_selection(candidate_window_count=count,suitable_window_count=0,
            selected_passage_suitable=False,passage_selection_reason='NO_SUITABLE_CONTENT',
            passage_rejection_reason_counts=rejected,excluded_source_unit_reason_counts=excluded)
        raise diag.invalid('Reading material unavailable','READING_PASSAGE_NOT_SUITABLE')
    best=max(candidate.score for candidate in candidates)
    preferred=[candidate for candidate in candidates if candidate.score>=best-2]
    longer=[candidate for candidate in preferred if candidate.end-candidate.start>=MAX_PASSAGE//2]
    if longer:preferred=longer
    if len(source)<=MAX_PASSAGE:
        longest=max(candidate.end-candidate.start for candidate in preferred)
        preferred=[candidate for candidate in preferred if candidate.end-candidate.start==longest]
    scope=json.dumps([str(action_id or ''),str(material_id or ''),'reading',level,source],separators=(',',':'),ensure_ascii=False)
    index=int.from_bytes(hashlib.sha256(scope.encode('utf-8')).digest()[:8],'big')%len(preferred)
    chosen=preferred[index];start,end=chosen.start,chosen.end
    diag.passage_selection(candidate_window_count=count,suitable_window_count=len(candidates),
        selected_passage_suitable=True,passage_selection_reason='SCORED_SUITABLE_CONTENT',
        selected_window_score_bucket='HIGH' if chosen.score>=75 else 'MEDIUM' if chosen.score>=55 else 'LOW',
        instruction_density_bucket='NONE' if chosen.instruction_density==0 else 'LOW' if chosen.instruction_density<=.2 else 'HIGH',
        prose_density_bucket='HIGH' if chosen.prose_density>=.8 else 'MEDIUM' if chosen.prose_density>=.5 else 'LOW',
        content_type=chosen.content_type,blueprint_support_bucket=chosen.blueprint_support,
        passage_rejection_reason_counts=rejected,excluded_source_unit_reason_counts=excluded)
    passage=source[start:end]
    catalog=tuple(_spans(passage,'R'))
    return ReadingPassage(passage,start,end,catalog,len(spans))


def passage_catalog(selection):
    """Only these IDs/texts are sent to the provider; offsets stay backend-only."""
    return [{'id':unit['id'],'text':unit['text']} for unit in selection.catalog]


def note_selection(selection):
    diag.references(reading_passage_server_selected=True,provider_selects_passage=False,
        source_unit_count_available=selection.source_unit_count,
        passage_source_unit_count=len(selection.catalog),passage_unit_count=len(selection.catalog),
        passage_character_count=len(selection.text))


def resolve_reading_row(row,selection,material=None,*,semantic_scope=False):
    """Resolve local references independently; never alter the selected text."""
    evidence=row.get('evidence')
    if not isinstance(evidence,dict):
        reason='REFERENCE_MISSING' if evidence is None else 'REFERENCE_MALFORMED'
        diag.reference_result(reason,reference_count=0)
        diag.references(candidate_evidence_reference_failure_count=1,candidate_reference_failures=1)
        raise diag.invalid('Invalid Reading evidence','INVALID_REFERENCE')
    if 'evidence_ids' not in evidence:
        if not any(key in evidence for key in ('source_id','source_quote')):
            diag.reference_result('REFERENCE_MISSING',reference_count=0)
            diag.references(candidate_evidence_reference_failure_count=1,candidate_reference_failures=1)
            raise diag.invalid('Missing Reading evidence reference','INVALID_REFERENCE')
        # Safe compatibility for old fixtures/quote responses. Even legacy S/P
        # references resolve against ONLY this displayed passage, not all source.
        result=resolve_row(row,selection.text,selection.text)
        from app.services.exercise_design import normalize
        quote=result.get('evidence',{}).get('source_quote')
        if isinstance(quote,str) and normalize(quote) not in normalize(selection.text):
            diag.references(candidate_evidence_reference_failure_count=1)
            category='EVIDENCE_NOT_IN_SOURCE' if normalize(quote) not in normalize(material or selection.text) else 'EVIDENCE_NOT_IN_PASSAGE'
            raise diag.invalid('Legacy source outside Reading passage',category)
        return result
    diag.references(evidence_id_path_used=True)
    ids=evidence['evidence_ids'];catalog={unit['id']:unit for unit in selection.catalog}
    values=ids if isinstance(ids,list) else []
    valid=sum(type(value) is str and value in catalog for value in values)
    diag.references(candidate_evidence_reference_count=len(values),candidate_evidence_reference_valid_count=valid)
    minimum,maximum=reference_limits(row.get('question_type'))
    facts={'reference_count':len(values),'multi_unit_allowed_for_type':maximum>1,
           'duplicate_reference_flag':len({v for v in values if isinstance(v,str)})!=len(values) if all(isinstance(v,str) for v in values) else False,
           'explicit_quote_present':any(key in evidence for key in ('source_quote','passage_quote'))}
    def fail(reason):
        diag.reference_result(reason,**facts)
        raise diag.invalid('Invalid Reading evidence reference','INVALID_REFERENCE')
    try:
        if not isinstance(ids,list) or any(type(value) is not str or not value.strip() for value in ids):fail('REFERENCE_MALFORMED')
        if not minimum<=len(ids)<=MAX_EVIDENCE_UNITS:fail('REFERENCE_CARDINALITY_INVALID')
        if any(value not in catalog for value in ids):fail('REFERENCE_UNKNOWN')
        if len(set(ids))!=len(ids):fail('REFERENCE_DUPLICATE')
        ordered=sorted((catalog[value] for value in ids),key=lambda unit:unit['start'])
        positions=[selection.catalog.index(unit) for unit in ordered]
        from app.core import deep_generation_diagnostics as deep
        deep.reading_references(selection,positions)
        facts['adjacent_reference_flag']=len(ids)==1 or positions[1]==positions[0]+1
        if len(ids)>1:
            diag.references(candidate_multi_unit_reference_count=1)
            if len(ids)>maximum:fail('REFERENCE_TYPE_NOT_ALLOWED')
            if not facts['adjacent_reference_flag']:
                # Verifier gets server-owned contiguous context, never a union
                # of distant endpoints. Main idea uses the bounded passage.
                local=(row.get('question_type') in ('cause_effect','inference')
                       and positions[1]-positions[0]<=2
                       and ordered[-1]['end']-ordered[0]['start']<=1600)
                if not semantic_scope or not (row.get('question_type')=='main_idea' or local):
                    fail('REFERENCE_NON_ADJACENT')
        quote=selection.text[ordered[0]['start']:ordered[-1]['end']]
        # This contiguous span is exact in both source and displayed passage.
        from app.services.exercise_design import normalize
        if facts['explicit_quote_present']:
            facts['explicit_quote_consistent']=all(isinstance(evidence[key],str) and normalize(evidence[key])==normalize(quote)
                                                   for key in ('source_quote','passage_quote') if key in evidence)
            if not facts['explicit_quote_consistent']:fail('REFERENCE_EXPLICIT_QUOTE_CONFLICT')
        diag.reference_result(**facts)
        checked={'source_quote':quote,'passage_quote':quote}
        if 'answer_support' in evidence:checked['answer_support']=evidence['answer_support']
        return {**row,'evidence':checked}
    except ValueError:
        diag.references(candidate_evidence_reference_failure_count=1,candidate_reference_failures=1)
        raise
