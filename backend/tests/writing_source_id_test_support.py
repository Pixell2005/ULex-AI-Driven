"""Synthetic source-ID fixtures; never used by production or legacy execution."""
import copy
import json
from app.services import writing_task
from app.services.writing_source import build_catalog

OFFERED_ID = '__SELECT_FIRST_OFFERED_SYNTHETIC_ID__'


def offered_candidate(packet, value):
    result = copy.deepcopy(value)
    if isinstance(result, dict) and result.get('source_id') == OFFERED_ID:
        offered = json.loads(packet['messages'][1]['content'])['source_catalog']
        result['source_id'] = offered[0]['source_id']
    return result


def create_fixture(candidate, source, level, identity, **kwargs):
    invocation = object()
    catalog = build_catalog(source, level, identity, invocation=invocation)
    value = copy.deepcopy(candidate)
    if value.get('source_id') == OFFERED_ID:
        value['source_id'] = catalog.excerpts[0].source_id
    return writing_task.create(value, source, level, identity,
        catalog=catalog, invocation=invocation, **kwargs)
