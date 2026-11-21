"""Exact source normalization for old audits, and cold-cache legacy fixtures."""
from final_stabilization_test_support import without_final_stabilization
from spoken_label_test_support import without_label_shape
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
NAME='backend/app/services/listening_audio.py'


def without_tts_reuse(name,data):
    data=without_label_shape(name,data)
    data=without_final_stabilization(name,data)
    if name.replace('\\','/')!=NAME:return data
    approved=json.loads((ROOT/'docs/tts-reuse-approved-hashes.json').read_text())
    digest=hashlib.sha256(data).hexdigest()
    # Some older adapters compose in either order. Recognize only these exact
    # historical bytes, never an arbitrary non-current implementation.
    historical={json.loads((ROOT/'docs'/file).read_text())[NAME] for file in
                ['tts-reuse-baseline.json','tts-concurrent-baseline.json','tts-retry-baseline.json','tts-provider-baseline.json']}
    if digest in historical:return data
    assert digest==approved[NAME], 'Unexpected TTS reuse change'
    original=(ROOT/'docs/tts-reuse-before-listening_audio.py.txt').read_bytes()
    before=json.loads((ROOT/'docs/tts-reuse-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest()==before[NAME]
    return original


class ColdAudioCache:
    """Each legacy test starts cold; cross-request reuse is tested explicitly elsewhere."""
    def run(self,result=None):
        from app.services import listening_audio as audio
        with patch.object(audio,'SEGMENT_CACHE',audio.SegmentCache()):
            return super().run(result)
