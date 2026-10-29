"""Authored synthetic lessons and illustrative CEFR adaptations, never private PDFs.

These are transport/contract oracles, not a model or expert CEFR assessment.
"""
LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')
SOURCES = {
    'routine': 'Lina takes the bus to university. She arrives early and reads in the library before class. After class she takes the bus home. Her routine gives her time to read before class. This account describes one student, not all students.',
    'pilot': 'The university compared a flexible bus timetable with a fixed timetable in a test. Participation was voluntary. Students using the flexible timetable reported less waiting time. The report does not establish causation or represent every student. It recommends another test before adopting the change.',
}
TEXTS = {
 'routine': {
  'A1': 'Lina goes to university by bus. She gets there early. She reads in the library before class. She takes the bus home after class. This is one student and her routine.',
  'A2': 'Lina takes the bus to university and arrives early. She uses the time before class to read in the library. After class, she takes the bus home. Her routine gives her time for reading. The account describes one student.',
  'B1': 'Lina travels to university by bus and arrives early. Because she arrives before class, she can spend that time reading in the library. She returns home by bus after class. This routine links travel with an opportunity to read. It describes her experience rather than every student.',
  'B2': 'By arriving early on the bus, Lina creates an interval for reading in the university library before class. Her return journey by bus takes place after class. The account connects her travel arrangements with time available for reading. It describes an individual routine rather than a pattern established for all students.',
  'C1': 'Lina arrives early at university by bus, using the interval before class to read in the library. Her return journey follows class and also uses the bus. The account illustrates how one travel routine accommodates reading. It supplies an individual account, not evidence that the arrangement is equally available to every student.',
  'C2': 'Lina arrives early at university by bus, allocating the interval before class to reading in the library. Her return journey, again by bus, follows class. The account therefore links a particular travel arrangement to an opportunity for reading. Its evidential scope remains individual: the described routine does not establish that all students can arrange their time in the same way.',
 },
 'pilot': {
  'A1': 'The university tried a new bus plan in a test. Some students chose to join. They said they waited less. This does not prove the plan caused the change. The report asks for another test.',
  'A2': 'The university ran a test of a flexible bus timetable against a fixed timetable. Students chose whether to join. The students using the new plan said they waited less. The report does not prove the plan caused this change. It asks for another test before a decision.',
  'B1': 'In a test, the university compared flexible and fixed bus timetables. Participation was voluntary, and students using the flexible plan reported less waiting time. This result does not establish that the timetable caused the change. It also cannot represent every student. The report recommends another test before adopting the plan.',
  'B2': 'The university conducted a test comparing flexible and fixed bus timetables. Students who chose to participate and used the flexible plan reported shorter waits. The report distinguishes this observation from proof that the plan caused the difference. Its findings cannot be generalized to every student. Another test is recommended before adoption.',
  'C1': 'A university test compared flexible and fixed bus timetables, with participation remaining voluntary. Students using the flexible option reported shorter waits. The report treats this observation cautiously, neither establishing causation nor claiming that the participants represent every student. It recommends further testing before institutional adoption.',
  'C2': 'A university test compared flexible and fixed bus timetables under voluntary participation. Although users of the flexible option reported shorter waits, the report separates that observation from a causal claim. It likewise withholds any claim that participants represent every student. The recommendation for another test makes adoption conditional on further investigation rather than treating the initial report as conclusive.',
 },
}
CHALLENGE = {
 'A1': ('Describe the stated routine or test in short simple sentences.', 'Identify two explicit facts from the context.'),
 'A2': ('Explain the account in simple connected sentences.', 'Give the stated order and one concrete connection.'),
 'B1': ('Explain how the stated events connect, with reasons and examples from the context.', 'Distinguish the stated observation from an unsupported general claim.'),
 'B2': ('Discuss the supported interpretation and its limits in a developed comparison.', 'Contrast what the context establishes with one conclusion it cannot establish.'),
 'C1': ('Synthesize the account and evaluate the scope of its evidence with nuanced reasoning.', 'Organize a precise account of the supported connection and the limits of generalization.'),
 'C2': ('Critically evaluate the distinction between an individual observation and a general claim.', 'Develop a precise, nuanced synthesis of what is established and what remains unestablished, without inventing facts.'),
}
QA = {
 'routine': {
  'detail': ('How does Lina travel to university?', 'She takes the bus.'),
  'main_idea': ('What is the main focus of the account?', 'One student combines bus travel, class and reading time.'),
  'vocabulary': ('What does early indicate about her arrival?', 'She arrives before the class begins.'),
  'sequence': ('Which activity occurs before her class?', 'She reads in the library.'),
  'purpose': ('Why does the account mention her early arrival?', 'It explains when she has time to read before class.'),
  'cause_effect': ('What makes the reading interval available in this account?', 'Her arrival before class leaves time for reading.'),
  'inference': ('Which cautious conclusion about her morning is supported?', 'Her travel schedule allows an opportunity to read.'),
  'interpretation': ('How should the link between travel and study be interpreted?', 'A specific travel routine accommodates reading before class.'),
  'implication': ('What limit applies to generalizing from this account?', 'One described routine does not establish a pattern for every student.'),
 },
 'pilot': {
  'detail': ('How were participants involved in the test?', 'They chose whether to participate.'),
  'main_idea': ('What is the central position of the report?', 'Shorter reported waits need further testing before adoption.'),
  'vocabulary': ('What does test mean in this account?', 'A trial comparing bus timetable arrangements.'),
  'sequence': ('What does the report recommend before adoption?', 'Another test should take place.'),
  'purpose': ('Why does the report distinguish observation from causation?', 'A reported difference does not itself prove its cause.'),
  'cause_effect': ('What conclusion about the cause of shorter waits is justified?', 'The report does not establish a causal effect of the plan.'),
  'inference': ('Which cautious inference about adoption follows?', 'The initial observations alone are not treated as conclusive.'),
  'interpretation': ('How does the report treat the waiting-time observation?', 'It acknowledges the observation while limiting the claims it supports.'),
  'implication': ('What does conditional adoption imply here?', 'Further investigation is required before a final decision.'),
 },
}


def questions(topic, level, kinds):
    """One authored item per allowed blueprint type, rotated synthetic key positions."""
    text = TEXTS[topic][level]
    rows = []
    for i, kind in enumerate(kinds):
        question, correct = QA[topic][kind]
        wrong = ['The account proves the same outcome for every student.',
                 'No travel or study arrangement is described.',
                 'The account states that every student is required to follow the plan.']
        options = wrong[:]; key = i % 4; options.insert(key, correct)
        cue = {'main_idea': 'Overall, ', 'vocabulary': 'In this context, ',
               'cause_effect': 'The causal evidence indicates that ', 'inference': 'The stated clues suggest that ',
               'implication': 'The stated clues suggest that '}.get(kind, 'The visible account establishes that ')
        explanation = cue + correct[0].lower() + correct[1:]
        rows.append({'id': f'Q{i+1}', 'type': kind, 'question': question, 'options': options,
                     'correct_index': key, 'evidence': text, 'explanation': explanation,
                     'option_explanations': [
                         ('The visible account supports this statement: ' if j == key else 'The visible account does not establish this statement: ') + option
                         for j, option in enumerate(options)]})
    return rows
