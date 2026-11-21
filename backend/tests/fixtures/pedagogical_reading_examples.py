"""Authored illustrations, not captured private PDF output or calibrated items."""
SOURCE = (
    "The trial report describes the revised timetable as 'validated for internal planning'. "
    "Volunteers reported shorter waits, but independent travel records were not collected and participants chose whether to join. "
    "The authors recommend using the pilot to plan a larger trial, not adopting the timetable across the network. "
    "A committee member calls this an endorsement; the authors reply that their recommendation concerns the next investigation, not the eventual service."
)

# Correct positions deliberately vary; these are semantic teaching examples,
# not a runtime key pattern or a rule banning particular words.
EXAMPLES = {
    'A1': ('detail', 'What did the volunteers report?',
        ['Shorter waits.', 'More frequent buses.', 'Lower travel costs.', 'Longer routes.'], 0,
        'Find the explicit reported observation.'),
    'A2': ('purpose', 'What do the authors want the pilot to help them plan?',
        ['A new fare system.', 'An expansion of the service.', 'A larger trial.', 'A recruitment timetable.'], 2,
        'Connect a clearly stated action with its purpose; use a simple adapted passage.'),
    'B1': ('inference', 'Why is the report not yet a recommendation to adopt the timetable?',
        ['The volunteers did not use the timetable.', 'The authors want further investigation before a service decision.',
         'The committee has already chosen a different service.', 'The pilot recorded longer waits than expected.'], 1,
        'Connect the stated observation with the requested next step.'),
    'B2': ('inference', 'Which interpretation best captures the distinction in the authors\' reply?',
        ['The next trial is intended to implement a decision the committee has reached.',
         'The lack of independent records makes the reports evidence against changing the timetable.',
         'Voluntary participation makes the reported reduction sufficient grounds for selecting the service.',
         'The pilot informs further investigation without settling whether the timetable should be adopted.'], 3,
        'Relate the reply to an earlier recommendation rather than retrieve one fact.'),
    'C1': ('purpose', "What does 'for internal planning' chiefly do in the report's argument?",
        ['It limits the use the authors endorse without denying the reported benefit.',
         'It postpones publication while keeping service adoption as the intended decision.',
         'It presents the volunteers\' reports as equivalent to independent travel records.',
         'It shifts responsibility for judging the trial from the authors to the committee.'], 0,
        'Interpret a qualifier\'s rhetorical function across the report, with plausible scope errors.'),
    'C2': ('vocabulary', "Which paraphrase best preserves the commitment expressed by 'validated' in this report?",
        ['The timetable is justified for selection, while the extent of its expansion remains open.',
         'The reported improvement warrants confidence in the service, while independent records are needed to confirm the extent of its benefits.',
         'The pilot warrants planning another investigation, while the merits of service adoption remain open.',
         'The trial establishes how volunteers travel, while its implications for waiting times remain open.'], 2,
        'Discriminate closely related commitments by integrating the qualifier, evidence limits and authors\' reply. A short familiar expression carries the challenge.'),
}

BEFORE = {
    'C1': ('What does validated mean?', ['Checked.', 'Always perfect.', 'Only imaginary.', 'Unrelated.'], 0),
    'C2': ('What does validated mean?', ['Checked.', 'Always perfect.', 'Only imaginary.', 'Unrelated.'], 0),
}
