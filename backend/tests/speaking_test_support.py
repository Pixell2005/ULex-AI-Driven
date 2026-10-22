"""Invented server-established STT state for legitimate Speaking test fixtures."""
from app.services import speaking_state as speaking

RECEIPT = '55555555-5555-4555-8555-555555555555'
REQUEST = '66666666-6666-4666-8666-666666666666'

S1_FILES = frozenset({'backend/app/routes/transcribe.py','backend/app/routes/evaluate.py',
    'backend/app/services/openai_service.py','backend/app/services/learning_review.py',
    'backend/app/core/safe_errors.py','frontend/src/lib/backend.ts','frontend/src/pages/student/Exercise.tsx'})

def before_speaking_s1(name, data):
    """Historical phase hashes refer to pre-S1 files; S1 independently freezes
    all unaffected files/functions/skill blocks and tests the new authority.
    No historical semantic or functional expectation is changed here.
    """
    from speaking_s2_test_support import before_s2
    data=before_s2(name,data)
    if name not in S1_FILES: return data
    import hashlib, json, subprocess
    from pathlib import Path
    root=Path(__file__).resolve().parents[2]
    baseline=json.loads((root/'docs/speaking-s1-baseline.json').read_text(encoding='utf-8-sig'))
    original=subprocess.check_output(['git','cat-file','blob',baseline['head']+':'+name],cwd=root)
    if hashlib.sha256(original).hexdigest().upper()!=baseline['files'][name]:
        original=original.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
    assert hashlib.sha256(original).hexdigest().upper()==baseline['files'][name]
    return original

def without_speaking_score(node):
    from writing_diag_test_support import without_writing_observation
    node=without_writing_observation(node)
    from speaking_s2_test_support import without_s2_stt
    node=without_s2_stt(node)
    if node.name != 'evaluate_speaking': return node
    import ast, copy
    expected=ast.parse('''async def evaluate_speaking(question: str, transcript: str, level: str) -> EvaluationResult:
    result = await _evaluate_productive(question, transcript, level, True)
    result.score = (sum(result.score_breakdown.values()) + 2) // 4
    return result
''').body[0]
    assert ast.dump(node,include_attributes=False)==ast.dump(expected,include_attributes=False)
    node=copy.deepcopy(node)
    node.body=[ast.parse('async def f():\n return await _evaluate_productive(question, transcript, level, True)').body[0].body[0]]
    return node

def established(row, text):
    return {**row, 'writing_text': text, 'answers': {
        speaking.KEY: {'receipt': RECEIPT, 'request_id': REQUEST, 'version': 1,
                       'provider': 'whisper-1', 'audio_sha256': 'a' * 64,
                       'text_sha256': speaking.digest(text)}}}
