"""Offline suite with bounded task-specific outputs and test-only defaults."""
from unittest.mock import patch
patch('httpx.HTTPTransport.handle_request',side_effect=AssertionError('Offline external HTTP forbidden')).start()
patch('httpx.AsyncHTTPTransport.handle_async_request',side_effect=AssertionError('Offline external HTTP forbidden')).start()
from pathlib import Path
import sys,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.core import outbound_transport_diagnostics,generation_diagnostics,transcription_diagnostics,evaluation_diagnostics,speaking_lifecycle_diagnostics
from app.core.config import settings
for name in ('OPENAI_TTS_VOICE','LISTENING_NARRATOR_VOICE','LISTENING_TTS_SPEED',
             'LISTENING_TTS_MODEL','LISTENING_TTS_EXPRESSIVE','LISTENING_DIALOGUE_VOICES',
             'LISTENING_TTS_DELIVERY_INSTRUCTIONS'):
    setattr(settings,name,type(settings).model_fields[name].default)
pattern=sys.argv[1] if len(sys.argv)>1 else 'test*.py'
label=sys.argv[2] if len(sys.argv)>2 else ('focused' if pattern!='test*.py' else 'full')
generation_diagnostics.OUTPUT=ROOT/f'backend/.diagnostics/final-stabilization-{label}-generation.jsonl'
transcription_diagnostics.OUTPUT=ROOT/f'backend/.diagnostics/final-stabilization-{label}-transcription.jsonl'
evaluation_diagnostics.OUTPUT=ROOT/f'backend/.diagnostics/final-stabilization-{label}-evaluation.jsonl'
speaking_lifecycle_diagnostics.OUTPUT=ROOT/f'backend/.diagnostics/final-stabilization-{label}-lifecycle.jsonl'
outbound_transport_diagnostics.OUTPUT=ROOT/f'backend/.diagnostics/final-stabilization-{label}-transport.jsonl'
original=Path.write_text
def redirected(self,*args,**kwargs):
    if self.parent==ROOT/'docs':self=self.with_name('final-stabilization-suite-'+self.name)
    return original(self,*args,**kwargs)
Path.write_text=redirected
def flatten(suite):
    for item in suite:
        if isinstance(item,unittest.TestSuite):yield from flatten(item)
        else:yield item
if pattern=='@security':
    suite=unittest.TestSuite(test for test in flatten(unittest.defaultTestLoader.discover('tests')) if any(term in test.id().lower() for term in ['security','auth']))
    assert suite.countTestCases()>0
elif pattern=='@writing':
    suite=unittest.TestSuite(test for test in flatten(unittest.defaultTestLoader.discover('tests')) if 'writing' in test.id().lower())
    assert suite.countTestCases()>0
elif pattern=='@speaking':
    suite=unittest.TestSuite([unittest.defaultTestLoader.discover('tests',pattern='test_speaking*.py'),
        unittest.defaultTestLoader.discover('tests',pattern='test_practice_leave.py')])
else:suite=unittest.defaultTestLoader.discover('tests',pattern=pattern)
result=unittest.TextTestRunner(verbosity=1).run(suite)
sys.exit(not result.wasSuccessful())





