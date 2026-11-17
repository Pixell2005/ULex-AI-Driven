"""ULex task-design guidance, not a deterministic CEFR classifier.

Both provider roles receive the same per-level contract. No acceptance heuristic,
lexical blacklist, extra provider call, stored field or new question type.
Operational guidance informed by CEFR; not an official calibrated item scale.
"""
LEVEL_DEMAND = {
    'A1': (
        'Recognize short, concrete explicit information and familiar meanings. Use direct, unambiguous relationships; do not require implied argument or hidden motives.',
        'Test a familiar word or phrase in its immediate concrete context; distractors may be accessible but must still relate to the question.'),
    'A2': (
        'Connect clearly stated everyday information, simple order and purpose across nearby sentences. Keep instructions and alternatives accessible, without advanced inference.',
        'Distinguish common contextual senses using a nearby sentence, rather than an unrelated dictionary definition.'),
    'B1': (
        'Connect main points with supporting details, explicit reasons and cautious straightforward inference in connected familiar contexts.',
        'Use contextual paraphrase and ordinary polysemy; require the intended sense rather than simple matching of a repeated word.'),
    'B2': (
        'Relate information across the context, distinguish a claim from its support, and interpret a supported viewpoint or implication with plausible competing readings.',
        'Distinguish plausible senses or paraphrases using the larger context and the role of the expression in a claim.'),
    'C1': (
        'Interpret implicit stance, qualification, rhetorical purpose and relationships across the context where supported. Synthesize a position and its limits rather than merely retrieve isolated facts.',
        'Probe a context-sensitive nuance, connotation, collocation or the expression\'s rhetorical role. A familiar word can be appropriate when these distinctions require careful reading.'),
    'C2': (
        'Discriminate closely competing interpretations through precise scope, stance, qualifications or rhetorical effects. Integrate evidence and critically evaluate what a claim warrants, including assumptions only when licensed by the context.',
        'Probe fine contextual differences in commitment, register, connotation or rhetorical function. An isolated easy synonym, technical term or rare word alone does not establish C2 demand.'),
}
LISTENING_B2_DEMAND = (
    ' Judge the five questions as a set. A set answerable entirely by matching isolated facts or repeated wording '
    'is too easy for B2, even if some questions are labelled as inference. B2 demand can come from following a line '
    'of reasoning or interpreting a viewpoint and its qualifications. For example, ask why a speaker recommends '
    'further testing despite a favourable result when the audio explains a limitation. Clear language, familiar '
    'topics and explicit signposts can carry that demand. Individual questions about details can belong in a B2 set.'
)
SKILL_DEMAND = {
    'reading': 'Assess comprehension of the exact visible passage. At advanced levels, use the relationships and distinctions actually supported by that passage; five easy retrieval items do not become advanced by labelling them C2.',
    'listening': 'Assess understanding of the script that is actually spoken. Advanced challenge can involve supported stance, linked arguments and qualifications; never require private speaker labels, visual layout or PDF-only facts.',
    'speaking': 'Assess the expected productive response, not complicated instruction wording. Progress from concrete description to supported explanation, developed comparison and nuanced synthesis/evaluation. Keep a solo transcript-assessable response within the existing recording limit; no acoustic grading.',
    'writing': 'Assess the expected written response, not complicated instruction wording. Progress from simple connected information to developed reasoning, organized argument and precise synthesis/evaluation where the source permits. Preserve existing word policy and visible requirements.',
}
PRODUCTIVE_VOCABULARY = {
    'A1': 'Elicit familiar concrete words in a short description; do not require abstract terminology.',
    'A2': 'Elicit common expressions that connect simple everyday information.',
    'B1': 'Elicit material-appropriate paraphrase and enough lexical range to explain familiar reasons.',
    'B2': 'Elicit precise choices for developed explanation and viewpoint; sophistication must serve meaning.',
    'C1': 'Elicit flexible, context-appropriate language for nuanced stance and supported synthesis.',
    'C2': 'Elicit precise control of fine meaning, qualification and appropriate register; rare vocabulary is not a compulsory achievement.',
}
WRITING_DEMAND = {
    'A1': 'Elicit short, simple written statements that convey concrete information about a familiar subject.',
    'A2': 'Elicit a series of simple sentences that link everyday details, events or preferences with basic connectors.',
    'B1': 'Elicit a straightforward connected text that develops familiar main points with relevant details or reasons.',
    'B2': 'Elicit a clear, developed explanation or position. Require the writer to connect relevant details to reasons, '
          'support a conclusion, or weigh plausible alternatives where the source permits. Listing isolated facts is insufficient.',
    'C1': 'Elicit a well-structured treatment of a complex subject, developing and qualifying a position with relevant support '
          'and a conclusion suited to the purpose and audience.',
    'C2': 'Elicit a precisely organized treatment of a complex subject that integrates evidence, handles fine distinctions '
          'and qualifications, and uses a register appropriate to the reader and purpose.',
}
DISTRACTORS = (
    'Use plausible source-related alternatives representing a defensible-looking misreading of scope, relationship, contextual sense or stance, but exactly one answer must survive close analysis. '
    'Avoid irrelevant options, gratuitous absolutes, conspicuously weak grammar, unique word overlap or an obviously longer/more qualified key as giveaways. '
    'Comparable form and specificity help fairness; exact equal lengths are not required. Words such as always and only are not banned: an absolute is legitimate when its scope is the actual supported distinction. '
    'Vary answer positions without a fixed pattern, without changing the intended answer. Never repair a key to achieve a position distribution.'
)
SOURCE_FIT = (
    'Judge language and reasoning together across the task set, not its CEFR label, text length, jargon, topic prestige or a mandatory reasoning-step count. '
    'An everyday topic may support nuance; a technical topic may still yield an elementary question. '
    'Choose demands the source and student-visible context genuinely sustain. Do not invent ambiguity, motives, causes or missing arguments to make a task harder. '
    'No genre, reasoning category, hard-word quota or fixed high-order question count is mandatory beyond the existing question-type contract. '
    'If source-supported tasks cannot meet the requested level, retain unsupported/uncertain rejection; never silently downgrade the level.'
)


def policy(skill, level):
    demand, vocabulary = LEVEL_DEMAND[level]
    if skill == 'writing':
        demand = WRITING_DEMAND[level]
    elif skill == 'listening' and level == 'B2':
        demand += LISTENING_B2_DEMAND
    return {'version': 1, 'skill': skill, 'level': level, 'cognitive_demand': demand,
            'vocabulary_demand': vocabulary if skill in ('reading', 'listening') else PRODUCTIVE_VOCABULARY[level],
            'skill_demand': SKILL_DEMAND[skill],
            'source_fit': SOURCE_FIT,
            **({'option_design': DISTRACTORS} if skill in ('reading', 'listening') else {})}


def instructions(skill, *, verifier=False):
    common = (' Apply the supplied pedagogy contract together with the CEFR level_rule. '
              'It specifies semantic task quality, not required English keywords, fixed wording or a lexical ban. ')
    if not verifier:
        return common + 'Review the task demands before returning the existing strict schema. Never add unsupported facts to meet a difficulty target.' + (
            ' Review alternatives for accidental answer cues.' if skill in ('reading', 'listening') else '')
    flags = {'reading': 'cefr_suitable, reading_suitable, distractors_valid and unique_keys',
             'listening': 'cefr_suitable, distractors_distinct and no_ambiguity',
             'speaking': 'cefr_suitable, speaking_suitable and student_answerable',
             'writing': 'cefr_suitable and student_answerable'}[skill]
    option_check = (' A plausible distractor must be clearly wrong under the visible evidence; a subtle option must not create a second defensible key.'
                    if skill in ('reading', 'listening') else '')
    return common + ('Independently judge the actual task, not a claim that it is advanced. '
        'Use the existing checks (' + flags + ') to report genuine difficulty/quality failures. '
        'Do not reject solely for an absolute word, a short passage, accessible wording or a simple topic. '
        'Retain fail-closed UNSUPPORTED/UNCERTAIN for insufficient support or unsuitable level. Return only existing verdict fields; no new rationale or deliberation fields.') + option_check
