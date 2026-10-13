"""Narrow S2 allowances for historical phase snapshots; current S2 guards
freeze actual S1 authority/scoring and all unrelated skill production paths.
"""
import ast
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[2]
S2_FILES=frozenset({'backend/app/core/config.py','backend/.env.example',
    'backend/app/routes/transcribe.py','backend/app/services/speaking_state.py',
    'backend/app/services/openai_service.py','backend/app/core/safe_errors.py',
    'frontend/src/pages/student/Exercise.tsx','frontend/src/lib/backend.ts'})

def original(name):
    baseline=json.loads((ROOT/'docs/speaking-s2-baseline.json').read_text(encoding='utf-8-sig'))
    raw=subprocess.check_output(['git','cat-file','blob',baseline['head']+':'+name],cwd=ROOT)
    digest=baseline['files'].get(name)
    if digest:
        lf=raw.replace(b'\r\n',b'\n')
        candidates=[raw,lf.replace(b'\n',b'\r\n'),lf.rstrip(b'\r\n')+b'\r\n']
        raw=next((value for value in candidates if hashlib.sha256(value).hexdigest().upper()==digest),raw)
        assert hashlib.sha256(raw).hexdigest().upper()==digest,name
    return raw

def before_s2(name,data):
    from speaking_s3_test_support import before_s3
    data=before_s3(name,data)
    return original(name) if name in S2_FILES else data

def without_s2_stt(node):
    from speaking_s3_test_support import function_before_s3
    node=function_before_s3(node)
    if node.name!='transcribe_audio':return node
    expected=ast.parse('''async def transcribe_audio(audio_bytes: bytes, filename: str, content_type: str) -> str:
    """Speaking completed-file wrapper; model/language/media policy lives together."""
    from app.services.speaking_stt import transcribe
    return await transcribe(audio_bytes, filename, content_type)
''').body[0]
    assert ast.dump(node,include_attributes=False)==ast.dump(expected,include_attributes=False)
    return next(n for n in ast.parse(original('backend/app/services/openai_service.py').decode('utf-8')).body if isinstance(n,ast.AsyncFunctionDef) and n.name=='transcribe_audio')
