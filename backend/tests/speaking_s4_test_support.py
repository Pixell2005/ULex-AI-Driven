"""Narrow S4 snapshot allowances; actual S4 tests freeze all other production."""
import hashlib
import json
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
FILES={'backend/app/routes/evaluate.py','frontend/src/lib/backend.ts','frontend/src/pages/student/Result.tsx',
    'frontend/src/pages/student/PracticeDetail.tsx','frontend/src/components/ResultExperience.tsx'}
def original(name):
    raw=subprocess.check_output(['git','cat-file','blob','d884e8031194d1aceb7e3b81dc065a6770411aae:'+name],cwd=ROOT)
    files=json.loads((ROOT/'docs/speaking-s4-baseline.json').read_text(encoding='utf-8-sig'))['files']
    digest=next(v for k,v in files.items() if k.replace('\\','/')==name)
    lf=raw.replace(b'\r\n',b'\n')
    for candidate in [raw,lf,lf.replace(b'\n',b'\r\n'),lf.rstrip(b'\r\n')+b'\r\n']:
        if hashlib.sha256(candidate).hexdigest().upper()==digest:return candidate
    raise AssertionError(name)
def before_s4(name,data):
    from speaking_s5_diagnostics_test_support import before_s5
    data=before_s5(name,data)
    return original(name) if name in FILES else data
