"""Synthetic SDK fixture builder, never a production fallback."""
import copy

def internal_wire(data, codes, cat):
    import test_writing_v4 as h
    legacy=h.wire(data,codes,cat)
    def select(text, sentence=False):
        if text is None:return None
        matches=[s for s in cat.spans if s.text==text] if sentence else [s for s in cat.spans if text in s.text]
        if not matches:raise AssertionError('Synthetic quote has no offered span')
        return matches[0].id
    rows={}
    for row in data['criteria']:
        r=copy.deepcopy(row);name=r.pop('criterion');quote=r.pop('observation')
        op=r['operation']
        r['evidence_id']=select(op['original'],True) if op else select(quote) or cat.spans[0].id
        if op:
            op.pop('original');op.pop('occurrence')
        rows[name]=r
    return {'transport_version':1,'criteria':rows,'coverage':legacy['coverage'],
            'relevance':{'status':data['relevance']['status'],'evidence_id':select(data['relevance']['evidence'])}}
