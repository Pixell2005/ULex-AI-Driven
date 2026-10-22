"""Offline-only suites; isolate generated evidence from canonical/manual logs."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

patch('httpx.HTTPTransport.handle_request', side_effect=AssertionError('External HTTP forbidden')).start()
patch('httpx.AsyncHTTPTransport.handle_async_request', side_effect=AssertionError('External HTTP forbidden')).start()
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
from app.core import generation_diagnostics, evaluation_diagnostics, transcription_diagnostics
from app.core import outbound_transport_diagnostics, speaking_lifecycle_diagnostics
from app.core.config import settings

for name in ('OPENAI_TTS_VOICE', 'LISTENING_NARRATOR_VOICE', 'LISTENING_TTS_SPEED',
             'LISTENING_TTS_MODEL', 'LISTENING_TTS_EXPRESSIVE', 'LISTENING_DIALOGUE_VOICES',
             'LISTENING_TTS_DELIVERY_INSTRUCTIONS'):
    setattr(settings, name, type(settings).model_fields[name].default)
for module in (generation_diagnostics, evaluation_diagnostics, transcription_diagnostics,
               outbound_transport_diagnostics, speaking_lifecycle_diagnostics):
    module.OUTPUT = ROOT / 'backend/.diagnostics' / ('writing-targeted-' + module.OUTPUT.name)
original = Path.write_text


def redirected(self, *args, **kwargs):
    if self.parent == ROOT / 'docs':
        self = ROOT / 'backend/.diagnostics' / ('writing-targeted-' + self.name)
    return original(self, *args, **kwargs)


Path.write_text = redirected
pattern = sys.argv[1] if len(sys.argv) > 1 else 'test*.py'
suite = unittest.defaultTestLoader.discover(str(ROOT / 'backend/tests'),
    pattern='test*.py' if pattern == '@writing' else pattern)
if pattern == '@writing':
    def flatten(items):
        for item in items:
            if isinstance(item, unittest.TestSuite):
                yield from flatten(item)
            else:
                yield item
    suite = unittest.TestSuite(test for test in flatten(suite) if 'writing' in test.id().lower())
result = unittest.TextTestRunner(verbosity=1).run(suite)
sys.exit(not result.wasSuccessful())
