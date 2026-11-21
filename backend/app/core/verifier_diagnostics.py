"""Harmless enum/count-only Reading verifier observability. No provider I/O."""
from app.core import generation_diagnostics as diag
from app.core.deep_generation_diagnostics import harmless
from app.services.semantic_review_contract import FAILURES as REVIEW_FAILURES
from app.core import semantic_review_diagnostics as review_diag

SUBSTAGES=frozenset('VERIFIER_REQUEST_START VERIFIER_TRANSPORT_RETURN VERIFIER_ENVELOPE VERIFIER_FINISH_REASON VERIFIER_JSON_PARSE VERIFIER_SCHEMA_PARSE VERIFIER_RESULT_COUNT VERIFIER_RESULT_INDEX VERIFIER_RESULT_FIELDS VERIFIER_RESULT_RELATIONSHIPS VERIFIER_COMPLETE'.split())
FAILURES=frozenset('VERIFIER_HTTP_ERROR VERIFIER_TIMEOUT VERIFIER_CONNECTION_ERROR VERIFIER_REFUSAL VERIFIER_INCOMPLETE VERIFIER_CONTENT_FILTERED VERIFIER_EMPTY_CONTENT VERIFIER_INVALID_JSON VERIFIER_DUPLICATE_JSON_FIELD VERIFIER_SCHEMA_INVALID VERIFIER_RESULT_COUNT_MISMATCH VERIFIER_DUPLICATE_INDEX VERIFIER_MISSING_INDEX VERIFIER_UNKNOWN_INDEX VERIFIER_INVALID_VERDICT VERIFIER_INVALID_UNIQUE_ANSWER VERIFIER_INVALID_SUPPORTED_OPTION VERIFIER_INVALID_REASON_CODE VERIFIER_REASON_VERDICT_MISMATCH VERIFIER_REASON_TYPE_MISMATCH VERIFIER_LOCAL_PARSER_ERROR VERIFIER_UNKNOWN_INTERNAL_ERROR VERIFIER_RESPONSE_TOO_LARGE VERIFIER_NEGATIVE_RESULT_RELATIONSHIP'.split())
SDK_CLASSES=frozenset('APITimeoutError APIConnectionError APIStatusError BadRequestError AuthenticationError PermissionDeniedError NotFoundError ConflictError UnprocessableEntityError RateLimitError InternalServerError APIError TimeoutError OTHER'.split())
FAILURES = FAILURES | REVIEW_FAILURES
FAILURES = FAILURES | {'VERIFIER_INVALID_TYPE_COMPATIBILITY'}
FINISH_REASONS=frozenset('stop length content_filter tool_calls function_call missing other'.split())
REJECTIONS=frozenset('WRONG_PROPOSED_KEY UNIQUENESS_FAILURE SEMANTIC_CONTRADICTED SEMANTIC_UNCERTAIN LITERAL_FACTUAL_VETO'.split())
REJECTIONS = REJECTIONS | {'SEMANTIC_TYPE_INCOMPATIBLE'}
REJECTIONS = REJECTIONS | REVIEW_FAILURES | {'VERIFIER_REASON_VERDICT_MISMATCH','VERIFIER_REASON_TYPE_MISMATCH','VERIFIER_NEGATIVE_RESULT_RELATIONSHIP'}


def _record():
    trace=diag._current.get()
    return trace.data.setdefault('semantic_verifier',{}) if trace else None


@harmless
def note(**fields):
    record=_record()
    if record is None:return
    bools={'verifier_request_started','verifier_transport_returned','verifier_refusal_present','verifier_content_present','semantic_review_metadata_expected'}
    limits={'verifier_elapsed_ms':180000,'verifier_content_length':100000,
            'verifier_prompt_tokens':1000000,'verifier_completion_tokens':1000000,'verifier_total_tokens':2000000,
            'expected_result_count':20,'returned_result_count':1000,'semantic_review_metadata_valid_count':20,'semantic_review_metadata_invalid_count':20,
            'candidate_count_accepted':20,'candidate_count_rejected':20}
    for key,value in fields.items():
        if key in bools and type(value) is bool:record[key]=value
        elif key in limits and type(value) is int:record[key]=max(0,min(limits[key],value))
        elif key=='verifier_http_status_class' and value in ('2xx','3xx','4xx','5xx','unknown'):record[key]=value
        elif key=='verifier_sdk_exception_class' and value in SDK_CLASSES:record[key]=value
        elif key=='verifier_finish_reason' and value in FINISH_REASONS:record[key]=value


@harmless
def substage(value):
    record=_record()
    if record is not None and value in SUBSTAGES:
        record['verifier_substage']=value
        path=record.setdefault('verifier_substages',[])
        if len(path)<128:path.append(value)


@harmless
def started():
    trace=diag._current.get()
    if trace:trace.data['provider_call_count']+=1
    note(verifier_request_started=True,verifier_transport_returned=False,semantic_review_metadata_expected=True,
         semantic_review_metadata_valid_count=0,semantic_review_metadata_invalid_count=0)
    substage('VERIFIER_REQUEST_START')


@harmless
def review_valid():
    record=_record()
    if record is not None:
        record['semantic_review_metadata_valid_count']=min(20,record.get('semantic_review_metadata_valid_count',0)+1)


@harmless
def review_result(index, kind, error=None):
    """Whitelist fixed facts; never serialize the exception or its message."""
    from app.core import deep_generation_diagnostics as deep
    facts=getattr(error,'review_structure',None) if error is not None else None
    facts=facts if isinstance(facts,dict) else {}
    safe={'failing_candidate_index':index if type(index) is int and 0<=index<20 else None,
          'failing_question_type':kind if type(kind) is str and kind in review_diag.TYPES else None,
          'failing_option_index':facts.get('option_index') if type(facts.get('option_index')) is int and 0<=facts['option_index']<4 else None,
          'failing_option_assessment':facts.get('assessment') if type(facts.get('assessment')) is str and facts['assessment'] in review_diag.STATUSES else None,
          'failing_style_check':facts.get('style_rule') if type(facts.get('style_rule')) is str and facts['style_rule'] in review_diag.RULES else None,
          'failing_relationship':facts.get('relationship') if type(facts.get('relationship')) is str and facts['relationship'] in review_diag.RELATIONSHIPS else 'UNKNOWN_RELATIONSHIP_FAILURE',
          'failure_subreason':facts.get('subreason') if type(facts.get('subreason')) is str and facts['subreason'] in review_diag.SUBREASONS else 'SEMANTIC_REVIEW_UNKNOWN_RELATIONSHIP_FAILURE',
          'validation_order':[s for s in facts.get('validation_order',[])[:64] if type(s) is str and s in review_diag.GATES] if isinstance(facts.get('validation_order'),list) else []}
    if error is not None:
        record=_record()
        if record is not None and 'semantic_review_failure_subreason' not in record:
            record.update(semantic_review_failure_subreason=safe['failure_subreason'],
                semantic_review_failing_question_type=safe['failing_question_type'],
                semantic_review_failing_assessment_enum=safe['failing_option_assessment'],
                semantic_review_failing_style_rule=safe['failing_style_check'])
    deep.review_result(index, error is None, safe)


@harmless
def failure(reason):
    record=_record()
    if record is not None:
        record['verifier_failure_reason']=reason if reason in FAILURES else 'VERIFIER_UNKNOWN_INTERNAL_ERROR'
        if reason in REVIEW_FAILURES:record['semantic_review_failure_reason']=reason


@harmless
def rejected(reason,index=None,kind=None):
    record=_record()
    if record is not None and reason in REJECTIONS:
        counts=record.setdefault('candidate_rejection_counts',{})
        counts[reason]=min(20,counts.get(reason,0)+1)
        record.setdefault('first_candidate_failure',reason)
    if reason in REJECTIONS and type(index) is int and 0<=index<20:
        from app.core import deep_generation_diagnostics as deep
        deep.candidate_rejection(index,reason)


@harmless
def candidate_failure(reason,review=False,index=None,kind=None):
    """A mapped row failed closed; this is not a failed verifier transport/batch."""
    rejected(reason,index,kind)
    record=_record()
    if record is not None and review:
        record['semantic_review_metadata_invalid_count']=min(20,record.get('semantic_review_metadata_invalid_count',0)+1)
        record.setdefault('semantic_review_failure_reason',reason if reason in REVIEW_FAILURES else 'SEMANTIC_REVIEW_METADATA_MALFORMED')


@harmless
def history(checked,triggered,pending,complete):
    trace=diag._current.get()
    if not trace or trace.attempt is None:return
    # null before measurement, false after an actual comparison; no question text.
    trace.attempt.update(history_variety_checked=bool(checked),
        history_variety_triggered=bool(triggered) if checked else None,
        pending_candidate_count_before_history_check=max(0,min(20,pending)),
        complete_blueprint_before_history_check=bool(complete) if checked else None,
        history_comparison_count=max(0,min(800,trace.attempt.get('history_comparison_count',0))))


@harmless
def finish(elapsed_ms):
    from app.core import deep_generation_diagnostics as deep
    note(verifier_elapsed_ms=elapsed_ms)
    record=_record()
    if record is not None:deep.verifier_metadata(record)


@harmless
def usage(response):
    value=getattr(response,'usage',None)
    note(verifier_prompt_tokens=getattr(value,'prompt_tokens',None),
        verifier_completion_tokens=getattr(value,'completion_tokens',None),
        verifier_total_tokens=getattr(value,'total_tokens',None))


@harmless
def _history_comparison():
    trace=diag._current.get()
    if trace and trace.attempt is not None:
        trace.attempt['history_comparison_count']=min(800,trace.attempt.get('history_comparison_count',0)+1)


def history_comparison(result):
    # Observe an already computed predicate, returning that exact boolean even
    # if diagnostics fail. No source/history text is passed to this helper.
    _history_comparison()
    return result
