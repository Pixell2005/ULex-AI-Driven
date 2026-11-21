"""Explicit S3 allowances for historical snapshots, paired with actual S3 guards."""
import ast
import hashlib
import json
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
FILES={'backend/app/routes/ai.py','backend/app/routes/evaluate.py','backend/app/services/openai_service.py','backend/app/services/learning_review.py'}
def original(name):
    raw=subprocess.check_output(['git','cat-file','blob','392f5b14d066c6ae4e2dbbdafa402caaef88edfe:'+name],cwd=ROOT)
    baseline=json.loads((ROOT/'docs/speaking-s3-baseline.json').read_text(encoding='utf-8-sig'))
    digest=next((v for k,v in baseline['files'].items() if k.replace('\\','/')==name),None)
    lf=raw.replace(b'\r\n',b'\n')
    for candidate in [raw,lf,lf.replace(b'\n',b'\r\n'),lf.rstrip(b'\r\n')+b'\r\n']:
        if hashlib.sha256(candidate).hexdigest().upper()==digest:return candidate
    raise AssertionError('Checkpoint mismatch: '+name)
def before_s3(name,data):
    from speaking_s4_test_support import before_s4
    data=before_s4(name,data)
    return original(name) if name in FILES else data
def function_before_s3(node):
    if node.name not in {'generate_exercise','evaluate_speaking'}:return node
    return next(n for n in ast.parse(original('backend/app/services/openai_service.py').decode()).body if isinstance(n,ast.AsyncFunctionDef) and n.name==node.name)
