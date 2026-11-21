"""Exact native Speaking source delta for comparisons only, never execution."""
import base64,hashlib,json,zlib,difflib,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DELTA=json.loads(Path(__file__).with_name('speaking_native_preservation.json').read_text())

def sha(data):return hashlib.sha256(data).hexdigest()

def before_native(name,data):
    from speaking_pilot_preservation_support import before_pilot
    data=before_pilot(name,data)
    row=DELTA['changes'].get(name.replace('\\','/'))
    if not row or sha(data)!=row['new']:return data
    old=zlib.decompress(base64.b64decode(row['before_zlib']))
    assert sha(old)==row['old']
    return old

def digest_before_native(name,digest):
    from speaking_pilot_preservation_support import digest_before_pilot
    digest=digest_before_pilot(name,digest)
    row=DELTA['changes'].get(name.replace('\\','/'))
    return (row['old'].upper() if digest.isupper() else row['old']) if row and digest.lower()==row['new'] else digest

def inventory_before_native(values):
    from speaking_pilot_preservation_support import inventory_before_pilot
    values=inventory_before_pilot(values)
    return {n:digest_before_native(n,h) for n,h in values.items()
        if not(n in DELTA['added'] and h.lower()==DELTA['added'][n])}

def verify():
    diff=''
    for name,row in DELTA['changes'].items():
        data=(ROOT/name).read_bytes();assert sha(data)==row['new'],name
        old=before_native(name,data);assert sha(old)==row['old'],name
        diff+=''.join(difflib.unified_diff(old.decode().splitlines(True),data.decode().splitlines(True),fromfile='before/'+name,tofile='after/'+name))
    assert sha(diff.encode())==DELTA['diff_sha256']
    for name,digest in DELTA['added'].items():assert sha((ROOT/name).read_bytes())==digest,name

def request_before_native(packet):
    """Reverse reviewed wire-only changes for old differential assertions.

    New SDK/wire tests inspect the real packets without this transformation.
    Unknown values remain visible (or fail assertions), never get overwritten.
    """
    if type(packet) is list:return [request_before_native(p) for p in packet]
    result=copy.deepcopy(packet)
    if result.get('model')=='gpt-5.5':
        assert result.pop('store') is False
        assert result.pop('extra_body')=={'reasoning_effort':'low'}
        result['model']='gpt-4o-mini'
        result['max_tokens']=result.pop('max_completion_tokens')
        result['temperature']=.3 if result['max_tokens']in (2800,4000) else 0
        if result['max_tokens']==4000:result['max_tokens']=2800
    # Exact primary-policy replacement, independently pinned by verify().
    message=result['messages'][0]
    current=('Assess four transcript-observable criteria independently; overall is calculated by server. Do not certify CEFR or pronunciation. '
        'Judge the COMPLETE transcript only against the task, visible context/instruction, CEFR and rubric. Never use unseen PDF facts or a private expected answer as obligations. '
        'For compound requirements, distinguish a supplied idea from an unsupported source claim; do not describe an idea as absent when it is present. '
        'Use short, natural, simple English feedback for all ages. Give specific supported strengths, reasons and a concrete next practice step. ')
    message['content']=message['content'].replace(current,'Assess four criteria independently; overall is calculated by server. Do not certify CEFR. ',1)
    fmt=result.get('response_format',{}).get('json_schema',{})
    if fmt.get('name')=='ulex_speaking_assessment_v1':
        from app.services.speaking_semantics import evaluation_response_format
        assert result['response_format']==evaluation_response_format()
        result['response_format']={'type':'json_object'}
    return result
