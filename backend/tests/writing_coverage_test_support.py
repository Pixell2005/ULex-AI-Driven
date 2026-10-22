"""Translate valid legacy *synthetic fixture quotes* to the new mocked wire schema.

Never used by production; never repairs malformed quotes or infers coverage status.
Direct parser tests continue using the durable quote schema unchanged.
"""
import copy
import json


def candidate_for_request(value, request):
    if not isinstance(value, dict) or not isinstance(value.get('coverage'), list):return value
    packet=json.loads(request['messages'][1]['content'])
    if 'coverage_evidence' not in packet:return value
    result=copy.deepcopy(value)
    for row in result['coverage']:
        if not isinstance(row,dict) or set(row)!={'id','status','evidence'}:continue
        quote=row['evidence']
        if quote is None:
            row['evidence_id']=row.pop('evidence')
        elif isinstance(quote,str) and quote.strip() and len(quote)<=250 and quote in packet['student_answer']:
            matches=[s for s in packet['coverage_evidence'] if quote in s['text']]
            if not matches:raise AssertionError('Synthetic fixture quote has no offered representative span')
            row.pop('evidence');row['evidence_id']=matches[0]['id']
        # Invalid old fixture quotations remain malformed provider input. They are
        # rejected, not repaired. Quote predicate specifics belong to parse tests.
    return result
