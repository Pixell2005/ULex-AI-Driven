"""Preserve the operator-approved pre-hardening checkpoint, not obsolete scopes.

Manifest derived from 3d22742 Git blobs after review. Only explicitly
reviewed source deltas are legal. Tests never regenerate this manifest and
unknown edits/additions/deletions fail, including in the reviewed touched files.
"""
from pathlib import Path
import ast, hashlib, json

ROOT=Path(__file__).resolve().parents[2]
MANIFEST=Path(__file__).with_name('fixtures')/'validator_hardening_checkpoint.json'

def digest(raw):
    try:return hashlib.sha256(raw.decode('utf-8').replace('\r\n','\n').encode('utf-8')).hexdigest()
    except UnicodeError:return hashlib.sha256(raw).hexdigest()

def inventory(root=ROOT):
    data=json.loads(MANIFEST.read_text(encoding='utf-8'))
    return {p.relative_to(root).as_posix():p.read_bytes() for scope in data['scopes'] for p in (root/scope).rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and '.temp' not in p.parts}

def verify(files=None):
    data=json.loads(MANIFEST.read_text(encoding='utf-8'))
    files=inventory() if files is None else files
    assert set(files)==set(data['baseline']),'Production file inventory changed'
    for name,raw in files.items():
        expected=data['reviewed_changes'].get(name,{}).get('after_sha256',data['baseline'][name])
        assert digest(raw)==expected,'Unreviewed production edit: '+name
    for name,delta in data['reviewed_changes'].items():
        nodes={}
        for node in ast.parse(files[name].decode('utf-8')).body:
            label=getattr(node,'name',None)
            if label is None and isinstance(node,(ast.Assign,ast.AnnAssign)):
                target=node.targets[0] if isinstance(node,ast.Assign) else node.target
                label=target.id if isinstance(target,ast.Name) else None
            if label:nodes[label]=hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest()
        for label,pin in delta['unchanged_members'].items():
            assert nodes.get(label)==pin,'Unrelated function/constant changed: '+name+':'+label
    return data

def assert_checkpoint_preserved(test):
    """Full scope plus mutation controls; never wildcard-ignore reviewed files."""
    files=inventory();data=verify(files)
    for name in data['reviewed_changes']:
        changed={**files,name:files[name]+b'\n# UNAPPROVED_EDIT\n'}
        with test.assertRaises(AssertionError):verify(changed)
    unrelated='backend/app/services/writing_models.py'
    with test.assertRaises(AssertionError):verify({**files,unrelated:files[unrelated]+b'\n# UNAPPROVED_EDIT\n'})
    with test.assertRaises(AssertionError):verify({**files,'backend/app/unapproved.py':b''})
    removed=dict(files);removed.pop(unrelated)
    with test.assertRaises(AssertionError):verify(removed)
