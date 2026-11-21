"""Metadata/hash-only final inventory. Never reads environment or private logs."""
from pathlib import Path
import collections
import difflib
import hashlib
import json
import subprocess
ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/'docs'
before=json.loads((DOCS/'final-stabilization-baseline.json').read_text(encoding='utf-8'))
now={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
     for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*')
     if p.is_file() and '__pycache__' not in p.parts}
changes={n:('deleted' if n not in now else 'modified' if n in before else 'added')
         for n in sorted(set(before)|set(now)) if before.get(n)!=now.get(n)}
approved=json.loads((DOCS/'final-stabilization-approved-hashes.json').read_text(encoding='utf-8'))
assert {n:now.get(n) for n in changes}==approved
evidence={'baseline_production_files':len(before),'current_production_files':len(now),
          'byte_identical':sum(now.get(n)==digest for n,digest in before.items()),'changes':changes,
          'migrations_unchanged':all(now.get(n)==h for n,h in before.items() if n.startswith('supabase/')),
          'all_other_production_byte_identical':all(now.get(n)==h for n,h in before.items() if n not in changes)}
(DOCS/'final-stabilization-preservation.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
patch=[]
for name in [*changes,'.gitignore']:
    original=(DOCS/('final-stabilization-before-'+name.replace('/','__')+'.txt')).read_text(encoding='utf-8')
    current=(ROOT/name).read_text(encoding='utf-8') if (ROOT/name).exists() else ''
    patch.extend(difflib.unified_diff(original.splitlines(True),current.splitlines(True),
                                    fromfile='before/'+name,tofile='after/'+name))
(DOCS/'final-stabilization-production.patch').write_text(''.join(patch),encoding='utf-8')
status=subprocess.check_output(['git','status','--short','--untracked-files=all'],cwd=ROOT,text=True)
(DOCS/'final-stabilization-git-status-after.txt').write_text(status,encoding='utf-8')
categories=collections.defaultdict(list)
for line in status.splitlines():
    name=line[3:];path=Path(name)
    if (path.name.startswith('.env') and path.name!='.env.example') or path.suffix=='.env':
        category='E_never_stage_environment'
    elif name.startswith(('backend/app/','frontend/src/','supabase/')) or name=='.gitignore':
        category='A_production_review'
    elif name.startswith('backend/tests/') or name.startswith('frontend/tests/') and not any(x in path.name for x in ['-live.','-audit.html','-audit.ts']):
        category='B_tests_review'
    elif name.startswith('docs/') and (path.suffix=='.md' or any(x in path.name for x in ['baseline','before-','approved-hashes','expected','allowlist','preservation']) or path.name.startswith('final-stabilization-')):
        category='C_durable_docs_and_required_evidence_review'
    else:
        category='D_local_generated_or_operator_artifact_review'
    categories[category].append(name)
(DOCS/'final-stabilization-stage-classification.json').write_text(json.dumps(dict(categories),indent=2)+'\n',encoding='utf-8')
tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT,text=True).split('\0')
assert not [n for n in tracked if n and (Path(n).name.startswith('.env') and Path(n).name!='.env.example' or Path(n).suffix=='.env')]
staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=ROOT,text=True).splitlines()
assert not staged
print(json.dumps({'production':evidence,'visible_status_count':len(status.splitlines()),
                  'stage_category_counts':{k:len(v) for k,v in categories.items()},'staged_paths':len(staged)}))
