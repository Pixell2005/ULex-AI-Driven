"""Safe, fixed feedback for exercise generation failures."""

GENERATION_FAILURE_MESSAGES = {
    'CEFR_TOO_EASY': 'The draft was too easy for your current level. Start a new practice or ask your teacher for suitable material.',
    'CEFR_TOO_HARD': 'The draft was too difficult for your current level. Start a new practice or ask your teacher for suitable material.',
    'CEFR_MISMATCH': 'The draft did not match your current level. Start a new practice or ask your teacher to check the material.',
    'EVIDENCE_NOT_IN_PASSAGE': 'A Reading answer could not be supported by the displayed passage. Please start a new practice.',
    'SCRIPT_INCOMPLETE_SENTENCE': 'The Listening script ended before it was complete. Please start a new practice.',
    'SCRIPT_DIALOGUE_FORMAT': 'The Listening dialogue could not be prepared for audio. Please start a new practice.',
    'QUESTION_REPAIR_FAILED': 'The replacement questions could not be verified. Please start a new practice.',
}


class GenerationRejected(ValueError):
    def __init__(self, reason_code):
        self.reason_code = reason_code
        super().__init__(GENERATION_FAILURE_MESSAGES[reason_code])
