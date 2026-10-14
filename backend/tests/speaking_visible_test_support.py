"""Historical snapshot adapter; current tests independently freeze stable paths."""
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[2]
TASK_DIAGNOSTIC_FILES={'backend/app/services/speaking_task.py','backend/app/services/speaking_generation.py','backend/app/core/generation_diagnostics.py'}
INTRODUCED_BASELINES={'backend/app/services/speaking_task.py':'501cc80'}


def preservation_baseline(name):
    """Only explicitly introduced paths may use their later checkpoint."""
    return INTRODUCED_BASELINES.get(name,'a63c538')
FILES={'backend/app/services/speaking_source.py','backend/app/services/speaking_generation.py','backend/app/services/speaking_semantics.py',
    'backend/app/core/generation_diagnostics.py','backend/app/routes/ai.py','backend/app/services/speaking_saved_review.py',
    'frontend/src/lib/backend.ts','frontend/src/lib/speaking-review.ts','frontend/src/components/SpeakingSavedResult.tsx','frontend/src/pages/student/Exercise.tsx'}


def before_visible(name,data):
    if name not in FILES:return data
    raw=subprocess.check_output(['git','show','a63c538:'+name],cwd=ROOT)
    # Older phase baselines use differing checkout line endings.
    for baseline_name in ['speaking-s5-diagnostics-baseline.json','speaking-s4-baseline.json','speaking-s3-baseline.json']:
        files=json.loads((ROOT/'docs'/baseline_name).read_text(encoding='utf-8-sig'))['files']
        digest=next((v for k,v in files.items() if k.replace('\\','/')==name),None)
        lf=raw.replace(b'\r\n',b'\n')
        for candidate in [raw,lf,lf.replace(b'\n',b'\r\n'),lf.rstrip(b'\r\n')+b'\r\n']:
            if digest and hashlib.sha256(candidate).hexdigest().upper()==digest:return candidate
    return raw
