"""Raw cleanup scope and privacy boundaries; no private data or external calls."""
import ast
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import patch
from writing_targeted_test_support import historical_targeted
from app.core import deep_generation_diagnostics as deep
from app.core.config import settings

ROOT=Path(__file__).resolve().parents[2]
CHANGED={'backend/app/main.py','backend/app/core/deep_generation_diagnostics.py',
    'backend/app/core/speaking_runtime_identity.py','backend/app/routes/speaking_runtime_identity.py',
    'frontend/src/pages/student/Exercise.tsx','frontend/src/components/LearningReview.tsx'}


class CleanupTests(unittest.TestCase):
    def test_exact_raw_scope_and_approved_hashes(self):
        before=json.loads((ROOT/'docs/final-stabilization-baseline.json').read_text())
        now={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for part in ['backend/app','frontend/src','supabase'] for p in (ROOT/part).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        now=historical_targeted(now)
        changed={name for name in set(before)|set(now) if before.get(name)!=now.get(name)}
        self.assertEqual(changed,CHANGED)
        approved=json.loads((ROOT/'docs/final-stabilization-approved-hashes.json').read_text())
        self.assertEqual({name:now.get(name) for name in changed},approved)
        for name,digest in before.items():
            if name not in CHANGED:self.assertEqual(now[name],digest,name)

    def test_main_only_removes_debug_router_wiring(self):
        old=(ROOT/'docs/final-stabilization-before-backend__app__main.py.txt').read_text()
        hook=('# TEMPORARY loopback-only Speaking code identity. Remove before final commit.\n'
              'from app.routes.speaking_runtime_identity import router as speaking_runtime_identity_router\n'
              'app.include_router(speaking_runtime_identity_router)\n\n')
        self.assertEqual(old.count(hook),1)
        self.assertEqual((ROOT/'backend/app/main.py').read_text(),old.replace(hook,''))

    def test_private_capture_only_test_opt_in_and_no_other_code_changes(self):
        before=(ROOT/'docs/final-stabilization-before-backend__app__core__deep_generation_diagnostics.py.txt').read_text()
        current=(ROOT/'backend/app/core/deep_generation_diagnostics.py').read_text()
        restored=current.replace("== 'test'","in ('development','test')").replace('Synthetic offline-test opt-in only. No logging, HTTP output or upload.',
            'Explicit local opt-in only. No logging, HTTP output or automatic upload.')
        self.assertEqual(ast.dump(ast.parse(restored)),ast.dump(ast.parse(before)))
        with tempfile.TemporaryDirectory() as temporary,patch.object(deep,'OUTPUT',Path(temporary)/'private'), \
             patch.object(settings,'GENERATION_DIAGNOSTICS',True),patch.object(settings,'GENERATION_DEEP_DIAGNOSTICS',True):
            for environment in ['development','production','staging','']:
                with patch.object(settings,'APP_ENV',environment):self.assertIsNone(deep.start(str(uuid.uuid4())))
            self.assertFalse((Path(temporary)/'private').exists())

    def test_all_canonical_migrations_and_no_010(self):
        migrations=sorted(path.name for path in (ROOT/'supabase/migrations').glob('*.sql'))
        self.assertEqual(len(migrations),9)
        self.assertEqual([name[:3] for name in migrations],[f'{n:03d}' for n in range(1,10)])
