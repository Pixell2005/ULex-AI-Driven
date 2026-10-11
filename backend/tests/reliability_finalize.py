"""Sanitized audit preservation/source evidence only; no production mutations."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
baseline = json.loads((root / 'docs/reliability-baseline.json').read_text())
changed = [name for name, digest in baseline['protected_sha256'].items()
           if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest]
status = subprocess.check_output(['git', 'status', '--short'], cwd=root, text=True).splitlines()
missing = [line for line in baseline['status'] if line not in status]
branch = subprocess.check_output(['git', 'branch', '--show-current'], cwd=root, text=True).strip()
head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
ignored = subprocess.run(['git', 'check-ignore', '-q', '.ulex-test-accounts.env'], cwd=root).returncode == 0
diff = subprocess.run(['git', 'diff', '--check'], cwd=root, capture_output=True).returncode
evidence = {'branch': branch, 'head': head, 'protected_files_checked': len(baseline['protected_sha256']),
            'changed_protected_files': changed, 'missing_inherited_status_entries': missing,
            'credential_file_ignored': ignored, 'diff_check_exit': diff,
            'new_audit_status_entries': [line for line in status if line not in baseline['status']]}
(root / 'docs/reliability-preservation-evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
sites = []
for base in ('frontend/src', 'backend/app'):
    for path in (root / base).rglob('*'):
        if path.suffix not in ('.tsx', '.ts', '.py'): continue
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if re.search(r'error\.message|err\.message|detail=str\(exc\)|exc\.message|Backend error', line):
                sites.append({'file': path.relative_to(root).as_posix(), 'line': number})
(root / 'docs/reliability-raw-error-sites.json').write_text(json.dumps({'method': 'source matches, not proof every branch renders verbatim', 'sites': sites}, indent=2) + '\n')
assert not changed and not missing and branch == baseline['branch'] and head == baseline['head'] and ignored and diff == 0
print(json.dumps({'preservation': 'PASS', 'source_hashes': len(baseline['protected_sha256']), 'raw_error_sites': len(sites)}))
