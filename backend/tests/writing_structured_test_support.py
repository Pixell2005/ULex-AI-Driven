"""Adapt synthetic v2 academic fixtures to the v3 provider wire, not saved v5."""
import copy
from app.services import writing_structured_feedback as structured


def packet(old, catalog):
    data = copy.deepcopy(old)
    data['transport_version'] = 3
    items, praise = [], {}
    for name, row in data['criteria'].items():
        for c in row.pop('corrections', []):
            context = next(s for s in catalog.spans if s.id == c['evidence_id'])
            items.append(dict(category='GRAMMAR', kind='ERROR', evidence_id=context.id, occurrence=0,
                original=context.text, suggestion=c['corrected_text'], explanation=c['explanation'], priority='HIGH'))
        row.pop('correction_unavailable_reason', None)
        praise[name] = row.get('evidence_id') if row.get('strength') is not None else None
    data['correction_report'] = dict(status='REVIEWED', limitation=None,
        checks={k: True for k in structured.CHECKS}, strength_evidence=praise, items=items)
    return data
