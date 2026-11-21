"""Four-file observability allowance; current diagnostics tests compare behavior."""
import hashlib
import json
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
FILES={'backend/app/core/generation_diagnostics.py','backend/app/services/speaking_source.py',
    'backend/app/services/speaking_generation.py','backend/app/services/speaking_semantics.py'}
def original(name):
    raw=subprocess.check_output(['git','cat-file','blob','18a9e04cce89dd7807f6f2bfd31a451bc5aa8b0f:'+name],cwd=ROOT)
    files=json.loads((ROOT/'docs/speaking-s5-diagnostics-baseline.json').read_text(encoding='utf-8-sig'))['files']
    digest=next(v for k,v in files.items() if k.replace('\\','/')==name)
    lf=raw.replace(b'\r\n',b'\n')
    for value in [raw,lf,lf.replace(b'\n',b'\r\n'),lf.rstrip(b'\r\n')+b'\r\n']:
        if hashlib.sha256(value).hexdigest().upper()==digest:return value
    raise AssertionError(name)
def before_s5(name,data):
    from speaking_transcription_test_support import before_media
    data=before_media(name,data)
    return original(name) if name in FILES else data
