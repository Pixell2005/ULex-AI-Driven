"""Bounded, student-scoped generation context and deterministic output guards."""
import re
import uuid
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


def load_recent_context(user_id: str, material_id: str, skill: str) -> tuple[list[str], list[int]]:
    filters = {'student_id': f'eq.{user_id}', 'material_id': f'eq.{material_id}', 'skill': f'eq.{skill}'}
    sessions = supabase_select('practice_sessions', {**filters, 'select': 'id', 'order': 'created_at.desc,id.desc', 'limit': '8'})
    questions = []
    if sessions:
        # Only IDs retrieved from the authenticated user's scoped session query.
        ids = ','.join(str(uuid.UUID(row['id'])) for row in sessions)
        rows = supabase_select('exercise_questions', {'session_id': f'in.({ids})', 'select': 'question_text', 'order': 'created_at.desc,question_index.asc', 'limit': '40'})
        questions = [r['question_text'] for r in rows if isinstance(r.get('question_text'), str)]
    completed = supabase_select('practice_sessions', {**filters, 'score': 'not.is.null', 'select': 'score', 'order': 'created_at.desc,id.desc', 'limit': '8'})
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


@dataclass
class ExerciseData:
    question: str
    instruction: str
    options: list[str] | None
    correct_index: int | None
    passage: str | None
    script: str | None
    questions: list[ExerciseQuestion] = field(default_factory=list)


def parse_exercise(data: dict, skill: str, level: str, material: str, band: str) -> ExerciseData:
    def text(value, maximum=3000):
        if not isinstance(value, str) or not normalize(value) or len(value) > maximum:
            raise ValueError('Generated exercise has invalid text fields.')
        return value.strip()
    if not isinstance(data, dict):
        raise ValueError('Exercise response must be an object.')
    instruction = text(data.get('instruction'), 500)
    if skill in ('writing', 'speaking'):
        prompt = text(data.get('question'))
        quote = text(data.get('source_quote'))
        if normalize(quote) not in normalize(material):
            raise ValueError('Prompt source evidence is unsupported.')
        return ExerciseData(prompt, instruction, None, None, None, None)
    passage = text(data.get('passage' if skill == 'reading' else 'script'))
    rows = data.get('questions')
    if not isinstance(rows, list) or len(rows) != 5:
        raise ValueError('Objective practice must contain exactly five questions.')
    questions = []
    blueprint = LEVELS[level][1]
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or type(row.get('question_index')) is not int or row['question_index'] != i:
            raise ValueError('Question indexes must be consecutive 0..4.')
        question = text(row.get('question'), 1000)
        options = row.get('options')
        if not isinstance(options, list) or len(options) != 4:
            raise ValueError('Each question needs four options.')
        options = [text(option, 500) for option in options]
        if len({normalize(option) for option in options}) != 4:
            raise ValueError('Options must be distinct.')
        key = row.get('correct_index')
        if type(key) is not int or not 0 <= key < 4:
            raise ValueError('Invalid generated answer key.')
        if row.get('question_type') != blueprint[i] or row.get('difficulty') != band:
            raise ValueError('Generated questions do not follow the CEFR blueprint.')
        evidence = row.get('evidence')
        if not isinstance(evidence, dict):
            raise ValueError('Missing internal answer evidence.')
        source, support = text(evidence.get('source_quote')), text(evidence.get('passage_quote'))
        if normalize(source) not in normalize(material) or normalize(support) not in normalize(passage):
            raise ValueError('Generated answer evidence is unsupported.')
        if any(similarity(question, previous.question) >= .82 for previous in questions):
            raise ValueError('Question set repeats a question.')
        questions.append(ExerciseQuestion(question, options, key, blueprint[i], band, {'source_quote': source, 'passage_quote': support}))
    return ExerciseData('', instruction, None, None, passage if skill == 'reading' else None, passage if skill == 'listening' else None, questions)
