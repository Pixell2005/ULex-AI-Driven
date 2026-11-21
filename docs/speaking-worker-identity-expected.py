"""Offline expected loaded-code identity; no provider/database/session access."""
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend/tests'))
from speaking_runtime_identity_test_support import runtime_identity
print(json.dumps(runtime_identity(), sort_keys=True))
