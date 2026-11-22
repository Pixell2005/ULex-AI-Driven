"""Bounded, student-scoped generation context and deterministic output guards."""
from app.services.grounding import supported_answer
from app.core import generation_diagnostics as diagnostics
from app.core import deep_generation_diagnostics as deep
from app.services.evidence_units import resolve_row
import re
import uuid
import itertools
from difflib import SequenceMatcher
from dataclasses import dataclass, field

from app.services.supabase_service import supabase_select

LEVELS = {
    'A1': ('Short simple sentences, everyday concrete words, explicit facts; no implied meaning.', ['detail', 'main_idea', 'vocabulary', 'sequence', 'purpose']),
    'A2': ('Simple connected sentences and common vocabulary; explicit sequence and purpose; no advanced inference.', ['detail', 'main_idea', 'vocabulary', 'sequence', 'purpose']),
    'B1': ('Connected everyday text, contextual vocabulary, simple cause/effect and moderate inference.', ['detail', 'main_idea', 'vocabulary', 'cause_effect', 'inference']),
    'B2': ('Complex connected text, plausible distractors, implied meaning and stronger contextual inference.', ['detail', 'main_idea', 'vocabulary', 'purpose', 'inference']),
    'C1': ('Complex nuanced language, subtle distractors, author purpose and evidence-based implications.', ['interpretation', 'main_idea', 'vocabulary', 'purpose', 'implication']),
    'C2': ('Dense nuanced language, subtle distinctions, higher-order interpretation and competing plausible implications.', ['interpretation', 'main_idea', 'vocabulary', 'purpose', 'implication']),
}


def load_recent_context(user_id: str, material_id: str, skill: str, *, level: str | None = None) -> tuple[list[str], list[int]]:
    filters = {'student_id': f'eq.{user_id}', 'material_id': f'eq.{material_id}', 'skill': f'eq.{skill}'}
    sessions = supabase_select('practice_sessions', {**filters, 'select': 'id', 'order': 'created_at.desc,id.desc', 'limit': '8'})
    diagnostics.note(history_sessions=len(sessions))
    questions = []
    if sessions:
        # Only IDs retrieved from the authenticated user's scoped session query.
        ids = ','.join(str(uuid.UUID(row['id'])) for row in sessions)
        rows = supabase_select('exercise_questions', {'session_id': f'in.({ids})', 'select': 'question_text', 'order': 'created_at.desc,question_index.asc', 'limit': '40'})
        questions = [r['question_text'] for r in rows if isinstance(r.get('question_text'), str)]
    # Question history still prevents repeats across levels. Scores only tune
    # difficulty within the verified CEFR when the active route supplies it.
    score_filters = {**filters, 'score': 'not.is.null'}
    if level is not None:
        score_filters['cefr_level_at_session'] = f'eq.{level}'
    completed = supabase_select('practice_sessions', {**score_filters, 'select': 'score', 'order': 'created_at.desc,id.desc', 'limit': '8'})
    scores = [r['score'] for r in completed if type(r.get('score')) is int and 0 <= r['score'] <= 100]
    return questions, scores


def difficulty_band(scores: list[int]) -> str:
    if not scores:
        return 'standard'
    average = sum(scores) / len(scores)
    return 'supported' if average < 50 else 'stretch' if average >= 80 else 'standard'


def normalize(text: str) -> str:
    return ' '.join(re.findall(r'\w+', text.casefold()))


def similarity(a: str, b: str) -> float:
    a, b = normalize(a), normalize(b)
    if a == b:
        return 1.0
    ignored = {'the', 'a', 'an', 'is', 'are', 'of', 'to', 'in', 'and', 'what', 'which', 'does', 'do', 'by', 'that'}
    def tokens(value):
        # Small lexical inflection guard (carried/carries -> carry), not semantic embeddings.
        def stem(word):
            if len(word) > 4 and word.endswith(('ies', 'ied')):
                return word[:-3] + 'y'
            return word
        return {stem(word) for word in value.split() if word not in ignored}
    x, y = tokens(a), tokens(b)
    overlap = len(x & y) / len(x | y) if x | y else 0
    return max(SequenceMatcher(None, a, b).ratio(), overlap)


@dataclass
class ExerciseQuestion:
    question: str
    options: list[str]
    correct_index: int
    question_type: str
    difficulty: str
    evidence: dict[str, str]
    review_metadata: dict | None = None


@dataclass
class ExerciseData:
    question: str
    instruction: str
    options: list[str] | None
    correct_index: int | None
    passage: str | None
    script: str | None
    questions: list[ExerciseQuestion] = field(default_factory=list)


def candidate_pool(data: dict, skill: str, level: str, material: str, band: str, requested_types: list[str] | None = None, *, reading_selection=None) -> tuple[str, str, list[ExerciseQuestion]]:
    """Validate each pool member with the existing hard guards. Invalid members
    do not erase unrelated good work. Final five still pass parse_exercise.
    """
    if not isinstance(data, dict):
        raise diagnostics.invalid('Invalid candidate pool', 'INVALID_STRUCTURE')
    passage = data.get('passage' if skill == 'reading' else 'script')
    instruction = data.get('instruction')
    rows = data.get('questions')
    diagnostics.counts(candidate_count_returned=len(rows) if isinstance(rows, list) else 0)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10:
        raise diagnostics.invalid('Invalid candidate count', 'INVALID_QUESTION_COUNT')
    good = []
    parsed_count = 0
    for i, row in enumerate(rows):
        deep.begin_candidate(row,passage,LEVELS[level][1])
        if not isinstance(row, dict) or type(row.get('question_index')) is not int or row['question_index'] != i:
            diagnostics.reject('INVALID_STRUCTURE')
            continue
        kind = row.get('question_type')
        if kind not in LEVELS[level][1] or requested_types is not None and kind not in requested_types:
            diagnostics.reject('BLUEPRINT_MISMATCH')
            continue
        # A single-candidate validator shares parse_exercise's text/key/evidence
        # guards. Inter-question diversity is checked during final selection.
        try:
            if reading_selection is not None:
                from app.services.reading_contract import validate_candidate
                validate_candidate(row, band)
                from app.services.reading_passage import resolve_reading_row
                row=resolve_reading_row(row,reading_selection,material)
            else:
                row=resolve_row(row,material,passage)
            deep.resolved_evidence(row.get('evidence'))
            question = _parse_question(row, kind, material, passage, band)
            parsed_count += 1
            diagnostics.counts(candidate_count_parsed=parsed_count)
            if not any(normalize(q.question) == normalize(question.question) for q in good):
                good.append(question)
            else:
                diagnostics.reject('DUPLICATE_WITHIN_SET')
        except (ValueError, TypeError, KeyError) as exc:
            diagnostics.rejected_exception(exc)
            continue
    deep.end_candidate()
    if not isinstance(instruction, str) or not normalize(instruction) or len(instruction)>500:
        raise diagnostics.invalid('Invalid instructions', 'INVALID_STRUCTURE')
    return instruction.strip(), passage, good


def history_penalty(question: str, recent: list[str]) -> float:
    # Ordered history: first practice has strongest preference, older records
    # gradually relax. All penalties remain preferences, never hard invalidity.
    return max((similarity(question, old) * (3 if i < 5 else 1 if i < 20 else .5)
                for i, old in enumerate(recent[:40])), default=0)


def select_candidates(candidates: list[ExerciseQuestion], level: str, recent: list[str]) -> list[ExerciseQuestion] | None:
    groups = [[q for q in candidates if q.question_type == kind] for kind in LEVELS[level][1]]
    if any(not group for group in groups):
        diagnostics.reject('BLUEPRINT_MISMATCH', scope='selection')
        return None
    penalties = {id(q):history_penalty(q.question,recent) for q in candidates}
    conflicts = {frozenset((id(a),id(b))) for i,a in enumerate(candidates) for b in candidates[i+1:]
                 if similarity(a.question,b.question)>=.82}
    best = None; cost = float('inf')
    for choices in itertools.product(*groups):
        if any(frozenset((id(a),id(b))) in conflicts for i,a in enumerate(choices) for b in choices[i+1:]):
            continue
        penalty = sum(penalties[id(q)] for q in choices)
        if penalty < cost:
            best, cost = list(choices), penalty
    if best is None:
        diagnostics.reject('DUPLICATE_WITHIN_SET', scope='selection')
    return best


def _parse_question(row: dict, kind: str, material: str, passage: str, band: str, *, mechanical_only=False) -> ExerciseQuestion:
    def text(value, maximum=3000):
        if not isinstance(value,str) or not normalize(value) or len(value)>maximum:
            raise diagnostics.invalid('Invalid candidate text', 'INVALID_STRUCTURE')
        return value.strip()
    passage = text(passage)
    question = text(row.get('question'),1000)
    options = row.get('options')
    if not isinstance(options,list) or len(options)!=4:
        raise diagnostics.invalid('Invalid options', 'INVALID_OPTIONS')
    options = [text(option,500) for option in options]
    if len({normalize(option) for option in options})!=4:
        raise diagnostics.invalid('Duplicate options', 'INVALID_OPTIONS')
    key = row.get('correct_index')
    if type(key) is not int or not 0<=key<4 or row.get('difficulty')!=band:
        raise diagnostics.invalid('Invalid key/difficulty', 'INVALID_CORRECT_INDEX' if type(key) is not int or not 0<=key<4 else 'DIFFICULTY_MISMATCH')
    evidence = row.get('evidence')
    if not isinstance(evidence,dict):
        raise diagnostics.invalid('Missing evidence', 'INVALID_STRUCTURE')
    source, support = text(evidence.get('source_quote')), text(evidence.get('passage_quote'))
    deep.membership(lambda: {'source_quote_in_source':normalize(source) in normalize(material),
                             'passage_quote_in_displayed_passage':normalize(support) in normalize(passage)})
    if normalize(source) not in normalize(material) or normalize(support) not in normalize(passage):
        raise diagnostics.invalid('Unsupported evidence', 'EVIDENCE_NOT_IN_SOURCE' if normalize(source) not in normalize(material) else 'EVIDENCE_NOT_IN_PASSAGE')
    if not mechanical_only:
        supported_answer(question, options[key], source, support, passage, material)
        _vocabulary_target(question, passage, kind)
    checked = {'source_quote':source,'passage_quote':support}
    if 'answer_support' in evidence:
        checked['answer_support'] = text(evidence['answer_support'],500)
    return ExerciseQuestion(question,options,key,kind,band,checked)


def _vocabulary_target(question: str, passage: str, kind: str):
    if kind != 'vocabulary':
        return
    # Check explicitly named targets; retain legacy implicit vocabulary prompts.
    target = re.search(r'''["'“‘]([\w-]+)["'”’]|\bdoes\s+([\w-]+)\s+mean\b''',question,re.I)
    if target:
        word = target.group(1) or target.group(2)
        if not re.search(r'\b'+re.escape(word)+r'\b',passage,re.I):
            raise diagnostics.invalid('Evidence unrelated to question','QUESTION_NOT_RELEVANT')


def parse_exercise(data: dict, skill: str, level: str, material: str, band: str) -> ExerciseData:
    def text(value, maximum=3000):
        if not isinstance(value, str) or not normalize(value) or len(value) > maximum:
            raise diagnostics.invalid('Generated exercise has invalid text fields.', 'INVALID_STRUCTURE')
        return value.strip()
    if not isinstance(data, dict):
        raise diagnostics.invalid('Exercise response must be an object.', 'INVALID_STRUCTURE')
    instruction = text(data.get('instruction'), 500)
    if skill in ('writing', 'speaking'):
        prompt = text(data.get('question'))
        quote = text(data.get('source_quote'))
        if normalize(quote) not in normalize(material):
            raise diagnostics.invalid('Prompt source evidence is unsupported.', 'EVIDENCE_NOT_IN_SOURCE')
        return ExerciseData(prompt, instruction, None, None, None, None)
    passage = text(data.get('passage' if skill == 'reading' else 'script'))
    rows = data.get('questions')
    if not isinstance(rows, list) or len(rows) != 5:
        raise diagnostics.invalid('Objective practice must contain exactly five questions.', 'INVALID_QUESTION_COUNT')
    questions = []
    blueprint = LEVELS[level][1]
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or type(row.get('question_index')) is not int or row['question_index'] != i:
            raise diagnostics.invalid('Question indexes must be consecutive 0..4.', 'INVALID_STRUCTURE')
        question = text(row.get('question'), 1000)
        options = row.get('options')
        if not isinstance(options, list) or len(options) != 4:
            raise diagnostics.invalid('Each question needs four options.', 'INVALID_OPTIONS')
        options = [text(option, 500) for option in options]
        if len({normalize(option) for option in options}) != 4:
            raise diagnostics.invalid('Options must be distinct.', 'INVALID_OPTIONS')
        key = row.get('correct_index')
        if type(key) is not int or not 0 <= key < 4:
            raise diagnostics.invalid('Invalid generated answer key.', 'INVALID_CORRECT_INDEX')
        if row.get('question_type') != blueprint[i] or row.get('difficulty') != band:
            raise diagnostics.invalid('Generated questions do not follow the CEFR blueprint.', 'BLUEPRINT_MISMATCH' if row.get('question_type') != blueprint[i] else 'DIFFICULTY_MISMATCH')
        evidence = row.get('evidence')
        if not isinstance(evidence, dict):
            raise diagnostics.invalid('Missing internal answer evidence.', 'INVALID_STRUCTURE')
        source, support = text(evidence.get('source_quote')), text(evidence.get('passage_quote'))
        if normalize(source) not in normalize(material) or normalize(support) not in normalize(passage):
            raise diagnostics.invalid('Generated answer evidence is unsupported.', 'EVIDENCE_NOT_IN_SOURCE' if normalize(source) not in normalize(material) else 'EVIDENCE_NOT_IN_PASSAGE')
        supported_answer(question, options[key], source, support, passage, material)
        _vocabulary_target(question, passage, blueprint[i])
        if any(similarity(question, previous.question) >= .82 for previous in questions):
            raise diagnostics.invalid('Question set repeats a question.', 'DUPLICATE_WITHIN_SET')
        checked = {'source_quote': source, 'passage_quote': support}
        if 'answer_support' in evidence:
            checked['answer_support'] = text(evidence['answer_support'],500)
        questions.append(ExerciseQuestion(question, options, key, blueprint[i], band, checked))
    return ExerciseData('', instruction, None, None, passage if skill == 'reading' else None, passage if skill == 'listening' else None, questions)
