"""Permit only the independently checked passive Back UI in older hash audits."""
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
NAME = 'frontend/src/pages/student/GeneratePractice.tsx'


def without_generate_back(name, data):
    if name.replace('\\', '/') != NAME:
        return data
    original = (ROOT / 'docs/generate-back-before-GeneratePractice.tsx.txt').read_bytes()
    baseline = json.loads((ROOT / 'docs/generate-back-baseline.json').read_text())
    assert hashlib.sha256(original).hexdigest() == baseline[NAME]
    text = data.decode('utf-8').replace('\r\n', '\n')
    button = '''        <button
          type="button"
          onClick={() => navigate(-1)}
          className="mb-4 flex items-center gap-1.5 text-sm text-gray-500 hover:text-gray-700"
        >
          <ArrowLeft size={16} /> Back
        </button>
'''
    assert text.count(button) == 1
    assert text.count('{ CheckCircle2, ArrowRight, ArrowLeft }') == 1
    text = text.replace(button, '').replace('{ CheckCircle2, ArrowRight, ArrowLeft }', '{ CheckCircle2, ArrowRight }')
    assert text == original.decode('utf-8').replace('\r\n', '\n'), 'Unexpected GeneratePractice change'
    return original
