"""Synthetic RPC and provider fixtures for Generation."""
from contextlib import asynccontextmanager, contextmanager
from types import SimpleNamespace
from unittest.mock import patch


@contextmanager
def synthetic_claim(persist):
    """Supply an acquired claim for tests that isolate model/transport behavior."""
    from app.core.config import settings

    async def reserve():
        pass

    async def save(packet):
        return persist('persist_generated_practice', packet)

    @asynccontextmanager
    async def guard(context, material):
        yield SimpleNamespace(response=None, start_provider=reserve, persist=save)

    with patch.object(settings, 'GENERATION_SINGLE_FLIGHT_ENABLED', True), \
         patch('app.services.generation_singleflight.guard', new=guard):
        yield


def safe_rpc(name, params):
    if name == 'recover_generated_practice':
        return None
    objective = params['p_skill'] in ('reading','listening')
    return {'success': True, 'session_id': '33333333-3333-4333-8333-333333333333',
        'material_id':params['p_material'], 'level':params['p_level'], 'skill':params['p_skill'],
        'instruction':'Listen to the audio and answer all five questions.' if params['p_skill']=='listening' else params['p_instruction'],
        'question':'' if objective else params['p_questions'][0]['question'], 'options':None,
        'passage':params['p_passage'] if params['p_skill']=='reading' else None,'script':None,
        'questions':[{'question_index':i,'question':q['question'],'options':q['options']} for i,q in enumerate(params['p_questions'])] if objective else []}


def semantic_transport(create):
    """SDK fixture for invented legacy TRANSPORT tests, not semantic accuracy.

    Explicit fixture verdicts are used only for the garden Reading transport
    fixtures. New semantic tests provide independent positive/negative verdicts.
    Never use this helper with private captures or real-provider accuracy claims.
    """
    import json
    from types import SimpleNamespace as NS
    from unittest.mock import AsyncMock
    async def dispatch(**kwargs):
        # Explicit positive wire for synthetic legacy Writing transport cases.
        # Negative grounding controls live in test_writing_generation_grounding.
        from writing_grounding_test_support import is_verifier, verifier_wire
        if is_verifier(kwargs):
            return NS(choices=[NS(finish_reason='stop',message=NS(content=json.dumps(verifier_wire(kwargs))))])
        fmt=kwargs.get('response_format',{}).get('json_schema',{})
        if fmt.get('name')!='ulex_reading_semantic_verdicts':
            return await create(**kwargs)
        candidates=json.loads(kwargs['messages'][1]['content'])['candidates']
        rows=[]
        for row in candidates:
            kind=row['question_type']
            # Explicit adversarial transport fixture markers, not a validator.
            rejected=row['options'][row['proposed_correct_index']] in ('Unsupported rocket','An unsupported rocket','PRIVATE_UNSUPPORTED_ANSWER')
            reason={'vocabulary':'SUPPORTED_CONTEXTUAL_DEFINITION','main_idea':'SUPPORTED_MAIN_IDEA',
                    'cause_effect':'SUPPORTED_CAUSAL_RELATION','inference':'SUPPORTED_CONSERVATIVE_INFERENCE',
                    'implication':'SUPPORTED_CONSERVATIVE_INFERENCE'}.get(kind,'SUPPORTED_PARAPHRASE')
            rows.append({'candidate_index':row['candidate_index'],
                'semantic_verdict':'CONTRADICTED' if rejected else 'SUPPORTED',
                'unique_answer':not rejected,'supported_option_index':None if rejected else row['proposed_correct_index'],
                'type_compatible':True,
                'reason_code':'INSUFFICIENT_SUPPORT' if rejected else reason,
                **review_wire(kind,row['proposed_correct_index'],not rejected)})
        return NS(choices=[NS(message=NS(content=json.dumps({'results':rows})))])
    return AsyncMock(side_effect=dispatch)


def before_listening_l3_frontend(data):
    """Reverse only the exact authorized Listening audio edits for historical hashes.

    Any other edit, including Reading UI, still fails the original whole-file hash.
    """
    from speaking_test_support import before_speaking_s1
    data = before_speaking_s1('frontend/src/pages/student/Exercise.tsx',data)
    text = data.decode('utf-8').replace('\r\n', '\n')
    edits = [
        ('import { evaluateExercise, transcribeAudio, type ExerciseResponse, type EvaluateResponse } from "../../lib/backend";\nimport { audioForSession } from "../../lib/listening-audio";',
         'import { evaluateExercise, transcribeAudio, generateSessionAudio, type ExerciseResponse, type EvaluateResponse } from "../../lib/backend";'),
        ('const blob = await audioForSession(user?.id ?? "", data.session_id);', 'const blob = await generateSessionAudio(data.session_id);'),
        ('            setAudioUrl(url);', '            // Revoke the previous objectURL if one exists.\n            setAudioUrl((prev) => {\n              if (prev) URL.revokeObjectURL(prev);\n              return url;\n            });'),
        ('  // Release the actual current Blob on replacement and unmount.', '  // ── Revoke objectURL on unmount to prevent memory leaks ──────────────────────'),
        ('  }, [audioUrl]);', '  // We only want to run cleanup on unmount — not every time audioUrl changes\n  // (the setter callback already handles intermediate revocations).\n  // eslint-disable-next-line react-hooks/exhaustive-deps\n  }, []);'),
    ]
    for new, old in edits:
        assert text.count(new) == 1, 'Unexpected Listening audio change'
        text = text.replace(new, old)
    return text.replace('\n', '\r\n').encode('utf-8')


def review_wire(kind, key=0, supported=True):
    """Invented transport metadata only; does not claim semantic model accuracy."""
    correct = {
        'detail': 'The supplied sentence identifies the particular fact asked about in this question.',
        'main_idea': 'Together, the details in the supplied context describe the overall topic of this text.',
        'vocabulary': 'The word is used with this meaning in the surrounding sentence and context.',
        'cause_effect': 'The stated condition leads to the outcome identified in the supplied context.',
        'inference': 'The stated clue suggests this conservative conclusion about the situation.',
        'implication': 'The stated clue suggests this conservative conclusion about the situation.',
    }.get(kind, 'The supplied context identifies the particular relationship asked about in this question.')
    return {'correct_answer_explanation': correct if supported else None,
            'option_assessments': [{'option_index':i,'assessment':'SUPPORTED' if i==key else 'NOT_SUPPORTED',
                'explanation':f'The supplied context establishes this fact for option {i+1}.' if i==key else f'The claim in option {i+1} lacks the required support from the supplied context.'} for i in range(4)] if supported else []}


def attach_review(exercise):
    from app.services.semantic_review_contract import metadata, provenance
    for q in exercise.questions:
        kind=getattr(q,'question_type','detail');q.question_type=kind
        wire=review_wire(kind,q.correct_index)
        context=exercise.passage if kind in ('main_idea','interpretation','implication','purpose') else exercise.passage[:1600]
        q.review_metadata=metadata(q,wire['correct_answer_explanation'],wire['option_assessments'],provenance(exercise.passage,context,kind))
    return exercise


def assert_review_function_preservation(testcase, root, name):
    """Requested metadata extension; all unrelated function ASTs stay unchanged."""
    import ast, hashlib, json
    before=json.loads((root/'docs/reading-semantic-review-baseline.json').read_text(encoding='utf-8'))
    allowed={'backend/app/services/reading_semantics.py':{'response_format','_contract_failure','parse_results','verify','finalize'},
             'backend/app/services/exercise_design.py':set()}
    for node in ast.parse((root/name).read_text(encoding='utf-8')).body:
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name not in allowed.get(name,set()):
            testcase.assertEqual(hashlib.sha256(ast.dump(node,include_attributes=False).encode()).hexdigest(),before['functions'][name][node.name],node.name)


def without_listening_dispatch(node):
    from speaking_test_support import without_speaking_score
    node = without_speaking_score(node)
    """Ignore only L1's exact new dispatch; preserve all previous AST guards."""
    import ast, copy
    if node.name != 'generation_messages': return node
    expected = ast.parse("""if skill == 'listening':
    from app.services.listening_source import listening_generation_messages
    return listening_generation_messages(material_text, level, recent, scores, attempt, requested_types)
""").body[0]
    checked = copy.deepcopy(node)
    assert ast.dump(checked.body[1]) == ast.dump(expected), 'Unexpected Listening dispatch change'
    del checked.body[1]
    return checked


def listening_transport(create):
    """Explicit positive verdicts for invented legacy transport fixtures only.

    This helper is not a semantic implementation or accuracy benchmark. L2
    semantic tests supply their own positive/negative oracle verdicts.
    """
    import json
    from types import SimpleNamespace as NS
    from unittest.mock import AsyncMock
    async def dispatch(**kwargs):
        if kwargs.get('response_format', {}).get('json_schema', {}).get('name') != 'ulex_listening_semantic_verdicts':
            return await create(**kwargs)
        candidates = json.loads(kwargs['messages'][1]['content'])['candidates']
        results = [{'candidate_index': row['candidate_index'], 'semantic_verdict': 'SUPPORTED',
            'unique_answer': True, 'type_compatible': True,
            'supported_option_index': row['proposed_correct_index'], 'reason_code': 'SUPPORTED'}
            for row in candidates]
        return NS(choices=[NS(message=NS(content=json.dumps({'results': results})))])
    return AsyncMock(side_effect=dispatch)
