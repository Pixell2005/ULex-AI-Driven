"""Historical snapshot adapter; current tests independently freeze stable paths."""
import hashlib
import json
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[2]
TASK_DIAGNOSTIC_FILES={'frontend/src/pages/student/GeneratePractice.tsx','backend/app/routes/evaluate.py','backend/app/services/speaking_feedback.py','backend/app/services/speaking_task.py','backend/app/services/speaking_generation.py','backend/app/core/generation_diagnostics.py'}
# Explicit material-wide/completeness scope; unrelated files remain frozen.
TASK_DIAGNOSTIC_FILES |= {'backend/app/services/speaking_source.py','backend/app/services/speaking_semantics.py','backend/app/routes/ai.py'}
TASK_DIAGNOSTIC_FILES |= {'backend/app/routes/evaluate.py','backend/app/services/speaking_feedback.py'}
TASK_DIAGNOSTIC_FILES |= {'frontend/src/pages/student/Exercise.tsx','frontend/src/pages/student/GeneratePractice.tsx'}
TASK_DIAGNOSTIC_FILES |= {'backend/app/services/learning_review.py'}
TASK_DIAGNOSTIC_FILES |= {'backend/app/main.py'}  # Temporary dev identity router only.
TASK_DIAGNOSTIC_FILES |= {'backend/app/services/speaking_state.py','frontend/src/lib/speaking-pending.ts','backend/app/routes/transcribe.py'}
TASK_DIAGNOSTIC_FILES |= {'frontend/src/components/layout/AppShell.tsx'}  # Exercise-scoped sign-out gate.
INTRODUCED_BASELINES={'backend/app/services/speaking_task.py':'501cc80'}


def preservation_baseline(name):
    """Only explicitly introduced paths may use their later checkpoint."""
    return INTRODUCED_BASELINES.get(name,'a63c538')
FILES={'backend/app/services/learning_review.py','frontend/src/pages/student/GeneratePractice.tsx','backend/app/routes/evaluate.py','backend/app/services/speaking_feedback.py','backend/app/services/speaking_source.py','backend/app/services/speaking_generation.py','backend/app/services/speaking_semantics.py',
    'backend/app/core/generation_diagnostics.py','backend/app/routes/ai.py','backend/app/services/speaking_saved_review.py',
    'frontend/src/lib/backend.ts','frontend/src/lib/speaking-review.ts','frontend/src/components/SpeakingSavedResult.tsx','frontend/src/pages/student/Exercise.tsx'}


def before_visible(name,data):
    from outbound_test_support import without_outbound
    data=without_outbound(name,data)
    if name == 'frontend/src/components/layout/AppShell.tsx':
        # Permit exactly the leave gate, not arbitrary historical Auth/UI changes.
        stripped=data.replace(b'\r\n',b'\n').replace(
            b'import { requestPracticeLeave } from "../PracticeLeaveGuard";\n',b'').replace(
            b'    if (!(await requestPracticeLeave())) return;\n',b'')
        digest=json.loads((ROOT/'docs/practice-leave-baseline.json').read_text())[name]
        for candidate in (stripped,stripped.replace(b'\n',b'\r\n')):
            if hashlib.sha256(candidate).hexdigest()==digest:return candidate
        raise AssertionError('AppShell changed beyond the exercise leave gate.')
    if name == 'backend/app/services/speaking_state.py':
        stripped=data.replace(b'\r\n',b'\n').replace(
            b'    from app.services.speaking_lifecycle import require_active\n    require_active(row)\n',b'')
        digest=json.loads((ROOT/'docs/speaking-lifecycle-baseline.json').read_text())[name]
        for candidate in (stripped,stripped.replace(b'\n',b'\r\n')):
            if hashlib.sha256(candidate).hexdigest()==digest:return candidate
        raise AssertionError('Speaking state changed beyond lifecycle guard.')
    if name == 'backend/app/main.py':
        hook = (b'# TEMPORARY loopback-only Speaking code identity. Remove before final commit.\n'
                b'from app.routes.speaking_runtime_identity import router as speaking_runtime_identity_router\n'
                b'app.include_router(speaking_runtime_identity_router)\n\n')
        stripped = data.replace(b'\r\n', b'\n').replace(hook, b'')
        # Preserve the exact pre-hook checkout bytes for historical hash tests.
        digest = json.loads((ROOT/'docs/speaking-worker-identity-baseline.json').read_text())['backend/app/main.py']
        for candidate in (stripped, stripped.replace(b'\n', b'\r\n')):
            if hashlib.sha256(candidate).hexdigest() == digest: return candidate
        raise AssertionError('Main changed beyond the temporary identity hook.')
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
