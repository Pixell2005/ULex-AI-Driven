"""Writing v2: closed coaching choices, never model-invented student facts.

The model selects a pedagogical focus. That judgment is not proven by JSON
validation. The server owns developmental wording and optional hypothetical
placeholders; no arbitrary replacement or illustrative story crosses this path.
"""
import re

MODES = ('NO_ISSUE', 'LOCAL_CORRECTION', 'DEVELOPMENTAL_FEEDBACK')
# criterion, issue, guidance, practice tip, optional hypothetical placeholder
DEVELOPMENT = {
    'MISSING_DETAIL': ('content', 'Develop the supporting detail for this task.',
        'Choose one point in your response and add a concrete detail or reason that is true for you. Connect it to the task.',
        'After each main point, ask what relevant detail you can truthfully add.',
        '[Your point] because [a reason that is true for you].'),
    'TASK_COVERAGE': ('content', 'Review the coverage of the task.',
        'Compare your response with each part of the task. Add your own relevant information for any part not yet addressed.',
        'Make a short checklist from the task before revising.', None),
    'IDEA_DEVELOPMENT': ('content', 'Develop the connection between your ideas and the task.',
        'Choose an idea already in your response and explain why it matters for this task. Use your own reasons; do not invent experiences.',
        'Explain one main idea before introducing another.',
        '[Your idea]. This matters because [your explanation].'),
    'ORGANIZATION': ('organization', 'Review the order and connection of your ideas.',
        'Read your response in order. Group related ideas and use a transition only where the relationship between them supports it.',
        'Outline your existing ideas before rearranging them.',
        '[First relevant point]. [Next related point].'),
    'VOCABULARY_REPETITION': ('vocabulary', 'Review repeated wording in your response.',
        'Check the quoted repeated wording. Consider whether a more precise expression fits the same meaning; keep the original if an alternative would change your facts.',
        'Compare possible expressions in context before replacing a repeated word.', None),
}
CLAIMS = ('what_was_good', 'issue', 'correction', 'explanation', 'improved_example', 'practice_tip')
CONTRACT = (
    ' WRITING_FEEDBACK_V2: Return review_version=2. The operation contract governs LOCAL_CORRECTION only; '
    'its v1 nonlocal limitation does not apply to DEVELOPMENTAL_FEEDBACK, which asserts no corrected quotation. '
    'Every criterion uses exactly one feedback_mode: '
    'NO_ISSUE, LOCAL_CORRECTION, DEVELOPMENTAL_FEEDBACK. Preserve four criteria and matching integer scores. '
    'NO_ISSUE means genuinely no identified weakness: issue/correction/improved_example/correction_operation '
    'and development_kind/example_kind must be null; supply honest what_was_good, explanation and practice_tip. '
    'LOCAL_CORRECTION uses the strict WRITING_OPERATION_V1 operation, exact original quotation, reconstructed '
    'correction and matching example/explanation. development_kind/example_kind are null. '
    'DEVELOPMENTAL_FEEDBACK identifies a genuine nonlocal weakness, NEVER a disguised local grammar edit. '
    'Select development_kind from MISSING_DETAIL, TASK_COVERAGE, IDEA_DEVELOPMENT (content only), '
    'ORGANIZATION (organization only), VOCABULARY_REPETITION (vocabulary only; quote an actually repeated '
    'content word). Grammar cannot use developmental feedback. For this mode, what_was_good, issue, correction, '
    'explanation, improved_example, practice_tip and correction_operation MUST ALL be JSON null: the server '
    'renders the selected issue and actionable guidance, not arbitrary model-authored claims or corrections. '
    'evidence_from_student_answer may be an exact <=250-character answer substring; use null for missing '
    'information rather than inventing a quotation. example_kind is null or PLACEHOLDER; PLACEHOLDER requests '
    'only a server-owned hypothetical template, not actual Student facts. Never output guidance, hypothetical_example '
    'or any extra row fields. Select a focus relevant to the task and actual answer; never invent a weakness, '
    'person, activity, experience or factual replacement. Never relabel a genuine weakness as NO_ISSUE. '
    'improved_version MUST be null in v2; local corrections already carry their exact validated examples. '
)


# Language scaffolding derived from exercise_design.LEVELS and the evaluator's
# simple/concrete versus nuanced language expectations. These are suggestions,
# not new CEFR grading criteria, required facts or word-count bands. The original
# DEVELOPMENT wording remains valid for every previously saved v2 review.
LEVEL_GUIDANCE = {
    'MISSING_DETAIL': {
        'A1': 'Choose one point in your response. Add one short sentence with a concrete detail that is true for you.',
        'A2': 'Choose one point in your response and connect a simple, relevant detail to it using common words. Keep the detail true for you.',
        'B1': 'Support one point in your response with a relevant detail or a simple cause and effect explanation. Use information that is true for you.',
        'B2': 'Connect a supporting detail to your point and explain the relationship clearly, using a more complex sentence where it helps. Keep your facts unchanged.',
        'C1': 'Select a detail that supports the purpose of your point and explain its implications with suitable qualification. Use only information you can support.',
        'C2': 'Distinguish the precise implication supported by your detail from another possible interpretation. Qualify the claim without introducing unsupported facts.',
    },
    'TASK_COVERAGE': {
        'A1': 'Read each part of the task. Use short, simple sentences to add your own information for a part you have not answered.',
        'A2': 'Check each part of the task and connect simple sentences to answer any missing part with your own relevant information.',
        'B1': 'Compare each part of the task with your connected response. Add a relevant explanation for any part not yet addressed.',
        'B2': 'Review how the connected parts of your response address the task. Develop any missing part and make its relationship to your main point clear.',
        'C1': 'Review the purpose and qualifications requested by the task. Address any missing part while distinguishing your evidence from its implications.',
        'C2': 'Check the distinctions and interpretations requested by the task. Address any missing part precisely without claiming more than your information supports.',
    },
    'IDEA_DEVELOPMENT': {
        'A1': 'Choose an idea already in your response. Add a short sentence about it using simple, concrete words and your own information.',
        'A2': 'Choose an idea already in your response. Connect it to a simple explanation using common words and your own information.',
        'B1': 'Explain why an idea already in your response matters for this task. Connect it to your own reason or a simple cause and effect relationship.',
        'B2': 'Develop the relationship between an existing idea and your explanation. Use connected, more complex language where it clarifies your meaning without changing your facts.',
        'C1': 'Explain the implications of an idea already in your response for the purpose of this task. Qualify the interpretation where your evidence is limited.',
        'C2': 'Develop the subtle distinction between your existing idea and a competing interpretation. Explain which implication your own information supports and why.',
    },
    'ORGANIZATION': {
        'A1': 'Put your short sentences in a clear order. Keep sentences about the same concrete point together.',
        'A2': 'Put related sentences together in a simple sequence. Use a common connecting word only when it fits their relationship.',
        'B1': 'Group related ideas and connect your points and reasons in a clear sequence. Use cause and effect links only when they fit your meaning.',
        'B2': 'Arrange connected ideas so that their relationships are clear across simple and complex sentences. Choose transitions that reflect those relationships.',
        'C1': 'Organize your points around the purpose of the response. Make transitions between claims, qualifications and supported implications explicit.',
        'C2': 'Organize competing interpretations and subtle distinctions so the reader can follow your reasoning. Use precise transitions without implying unsupported relationships.',
    },
    'VOCABULARY_REPETITION': {
        'A1': 'Look at the repeated word in the quotation. Keep it if it expresses your meaning clearly; try another simple word only if the meaning stays the same.',
        'A2': 'Check the repeated wording in its sentence. Consider a common alternative only if it connects naturally and preserves your meaning.',
        'B1': 'Compare the repeated wording with an alternative in context. Choose a more precise everyday expression only if it preserves your facts and intended meaning.',
        'B2': 'Review whether repeated wording obscures a relationship between ideas. Consider a precise contextual alternative without changing the meaning or your facts.',
        'C1': 'Check the nuance and purpose of the repeated wording. Use a contextual alternative only if its connotations preserve the supported meaning.',
        'C2': 'Compare the subtle distinctions conveyed by the repeated wording and possible alternatives. Retain repetition when variation would alter the implication or your facts.',
    },
}


def guidance_for(kind, level=None):
    """Unknown/absent level preserves the original reader/parser contract."""
    return LEVEL_GUIDANCE[kind].get(level, DEVELOPMENT[kind][2])


def row_mode(item, answer, level=None):
    """Return a complete developmental row, or validate local/no-issue mode."""
    fields = {'criterion', 'score', *CLAIMS, 'evidence_from_student_answer',
              'correction_operation', 'feedback_mode', 'development_kind', 'example_kind'}
    if set(item) != fields or item.get('feedback_mode') not in MODES:
        raise ValueError('Invalid Writing feedback mode/schema.')
    mode = item['feedback_mode']
    if mode != 'DEVELOPMENTAL_FEEDBACK':
        if item['development_kind'] is not None or item['example_kind'] is not None:
            raise ValueError('Invalid Writing feedback mode/schema.')
        if (mode == 'NO_ISSUE') != (item['issue'] is None):
            raise ValueError('Invalid Writing feedback mode/schema.')
        return None
    kind = item['development_kind']
    if not isinstance(kind, str) or kind not in DEVELOPMENT or DEVELOPMENT[kind][0] != item['criterion']:
        raise ValueError('Invalid Writing developmental focus.')
    if any(item[key] is not None for key in (*CLAIMS, 'correction_operation')):
        raise ValueError('Developmental feedback cannot contain a factual correction or arbitrary claims.')
    evidence = item['evidence_from_student_answer']
    if evidence is not None and (not isinstance(evidence, str) or not evidence.strip() or len(evidence) > 250 or evidence not in answer):
        raise ValueError('Feedback quote is not an exact short student fragment.')
    if kind == 'VOCABULARY_REPETITION':
        words = re.findall(r"[a-z]+(?:'[a-z]+)?", answer.lower())
        evidence_words = re.findall(r"[a-z]+(?:'[a-z]+)?", (evidence or '').lower())
        if not any(len(word) >= 4 and words.count(word) >= 2 for word in evidence_words):
            raise ValueError('Repeated vocabulary requires exact repeated answer evidence.')
    example_kind = item['example_kind']
    if example_kind not in (None, 'PLACEHOLDER'):
        raise ValueError('Invalid Writing hypothetical example.')
    _, issue, guidance, tip, example = DEVELOPMENT[kind]
    guidance = guidance_for(kind, level)
    if example_kind and example is None:
        raise ValueError('This Writing focus has no hypothetical example.')
    return {'criterion': item['criterion'], 'score': item['score'], 'feedback_mode': mode,
            'development_kind': kind, 'what_was_good': 'Your submitted response is available for revision.',
            'issue': issue, 'evidence_from_student_answer': evidence, 'correction': None,
            'explanation': guidance, 'guidance': guidance, 'practice_tip': tip,
            'improved_example': None, 'hypothetical_example': example if example_kind else None}


def valid_saved(value):
    """Validate the v2 JSON envelope without reinterpreting historical v1 data."""
    from app.services.learning_review import CRITERIA
    def text(v): return isinstance(v, str) and bool(v.strip()) and len(v) <= 1500
    def nullable(v): return v is None or text(v)
    def score(v): return type(v) is int and 0 <= v <= 100
    if (type(value.get('version')) is not int or value['version'] != 2 or value.get('skill') != 'writing' or 'question_reviews' in value or
            value.get('basis') != 'Submitted writing text' or value.get('improved_version') is not None or
            not text(value.get('task_reference')) or type(value.get('answer_word_count')) is not int or
            not 1 <= value['answer_word_count'] <= 20000):
        return False
    rows = value.get('criteria_reviews')
    if not isinstance(rows, list) or len(rows) != 4:
        return False
    names = []
    for row in rows:
        if not isinstance(row, dict) or row.get('criterion') not in CRITERIA or not score(row.get('score')):
            return False
        names.append(row['criterion'])
        if (not all(text(row.get(k)) for k in ('what_was_good', 'explanation', 'practice_tip')) or
                not all(k in row and nullable(row[k]) for k in ('issue', 'evidence_from_student_answer', 'correction', 'improved_example', 'guidance', 'hypothetical_example')) or
                (row['evidence_from_student_answer'] is not None and len(row['evidence_from_student_answer']) > 250)):
            return False
        mode = row.get('feedback_mode')
        if mode == 'DEVELOPMENTAL_FEEDBACK':
            kind = row.get('development_kind')
            if not isinstance(kind, str) or kind not in DEVELOPMENT:
                return False
            criterion, issue, guidance, tip, example = DEVELOPMENT[kind]
            accepted_guidance = (guidance, *LEVEL_GUIDANCE[kind].values())
            if (criterion != row['criterion'] or row['issue'] != issue or row['guidance'] not in accepted_guidance or
                    row['explanation'] != row['guidance'] or row['practice_tip'] != tip or
                    row['what_was_good'] != 'Your submitted response is available for revision.' or
                    row['correction'] is not None or row['improved_example'] is not None or
                    row['hypothetical_example'] not in (None, example)):
                return False
        elif mode in ('NO_ISSUE', 'LOCAL_CORRECTION'):
            if row.get('development_kind') is not None or row['guidance'] is not None or row['hypothetical_example'] is not None:
                return False
            if mode == 'NO_ISSUE':
                if row['issue'] is not None or row['correction'] is not None or row['improved_example'] is not None:
                    return False
            elif not all(text(row[k]) for k in ('issue', 'evidence_from_student_answer', 'correction', 'improved_example')):
                return False
        else:
            return False
    return len(set(names)) == 4
