"""Authored contrast cases for the synthetic bus timetable PDF."""

TRIAL = 'The university conducted a test comparing flexible and fixed bus timetables.'
WAITS = 'Students who chose to participate and used the flexible plan reported shorter waits.'
CAUSE = 'The report distinguishes this observation from proof that the plan caused the difference.'
SCOPE = 'Its findings cannot be generalized to every student.'
FOLLOW_UP = 'Another test is recommended before adoption.'
PILOT_SCRIPT = ' '.join((TRIAL, WAITS, CAUSE, SCOPE, FOLLOW_UP))

# Each entry supplies the type, question, contiguous evidence and four choices.
# The first choice is the key. Generation shuffles it before review.
TIMETABLES = (
    'detail', 'Which two timetables did the university compare?', TRIAL,
    ('Flexible and fixed timetables.', 'Weekday and weekend timetables.',
     'Term-time and holiday timetables.', 'Morning and evening timetables.'),
)
WAIT_VOCABULARY = (
    'vocabulary', 'What does "waits" mean in the results?', WAITS,
    ('Time spent waiting for a bus.', 'Time spent on the bus.',
     'Time spent walking to the bus stop.', 'Time spent planning the journey.'),
)
B1_ITEMS = (
    TIMETABLES,
    ('main_idea', 'What was the report mainly about?', ' '.join((TRIAL, WAITS)),
     ('A comparison of two bus timetables and the waits students reported.',
      'A comparison of student travel by bus and by train.',
      'A review of how timetable changes affected the length of bus routes.',
      'A survey of when students prefer the first bus to leave.')),
    WAIT_VOCABULARY,
    ('cause_effect', 'What did the report say about the cause of shorter waits?', CAUSE,
     ('The test did not prove the cause.', 'The flexible plan was proven to be the cause.',
      'The fixed timetable was shown to be the cause.', 'Changing when classes started was the cause.')),
    ('inference', 'Was the university ready to adopt the flexible plan?', FOLLOW_UP,
     ('A further test was recommended first.', 'Adoption was recommended without another test.',
      'The report recommended dropping the plan immediately.', 'The plan was already in use across the university.')),
)
B2_ITEMS = (
    ('detail', 'How did students take part in the test?', WAITS,
     ('They chose to participate.', 'They were selected by lottery.',
      'They had to participate for a class.', 'They were chosen by bus drivers.')),
    ('main_idea', 'Which statement best reflects the report\'s position on the flexible timetable?', PILOT_SCRIPT,
     ('The results are encouraging, but they need checking before a decision.',
      'The results justify adopting the flexible timetable for all students.',
      'The reported waits give the university a reason to abandon the plan.',
      'The student reports should be used to decide which timetable to adopt now.')),
    ('vocabulary', 'What is "this observation" in the report?', ' '.join((WAITS, CAUSE)),
     ('The shorter waits described by the volunteers.', 'A confirmed effect of switching timetables.',
      'The recommendation to repeat the trial.', 'The pattern for students across the whole university.')),
    ('purpose', 'Why does the report recommend another test despite the reports of shorter waits?', PILOT_SCRIPT,
     ('To check whether the plan itself explains the reported improvement.',
      'To find out which timetable the first trial compared with the flexible one.',
      'To measure how the plan affected waits after university-wide adoption.',
      'To explain why students on the flexible timetable reported longer waits.')),
    ('inference', 'How would the report respond to a claim that the plan will shorten waits for every student?',
     ' '.join((WAITS, CAUSE, SCOPE)),
     ('The experience of the volunteers does not justify a claim about all students.',
      'The result applies to all students because two timetables were compared.',
      'The result rules out a benefit for students who did not volunteer.',
      'The result determines which students will use the flexible timetable.')),
)
B2_FACT_MATCHING_ITEMS = (
    TIMETABLES,
    ('detail', 'What did students using the flexible plan report?', WAITS,
     ('Shorter waits.', 'Longer waits.', 'Earlier bus departures.', 'Fewer bus trips.')),
    WAIT_VOCABULARY,
    ('purpose', 'What does the report recommend before adoption?', FOLLOW_UP,
     ('Another test.', 'A campus vote.', 'A meeting with drivers.', 'A ticket price change.')),
    ('inference', 'Which group does the report say the findings cannot be generalized to?', SCOPE,
     ('Every student.', 'Bus drivers.', 'University lecturers.', 'Visitors to campus.')),
)


def pilot_questions(level, *, fact_matching=False):
    """Return independent rows so provider mocks can shuffle or mutate them."""
    items = B2_FACT_MATCHING_ITEMS if fact_matching else {'B1': B1_ITEMS, 'B2': B2_ITEMS}[level]
    return [
        {
            'id': f'Q{index}', 'type': kind, 'question': prompt, 'options': list(options),
            'correct_index': 0, 'evidence': evidence, 'explanation': f'The audio supports: {options[0]}',
            'option_explanations': [
                'Supported by the quote.', 'Not supported by the quote.',
                'Not supported by the quote.', 'Not supported by the quote.',
            ],
        }
        for index, (kind, prompt, evidence, options) in enumerate(items, start=1)
    ]
