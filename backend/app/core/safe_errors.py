"""HTTP diagnostics never become normal UI text. Log types/categories only."""
import logging
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from app.core.generation_failures import GENERATION_FAILURE_MESSAGES

GENERATION_COORDINATION_MESSAGES = {
    'generation_coordination_unavailable': 'Practice coordination could not be confirmed. Check History, then retry this same practice.',
    'generation_in_progress': 'This exercise is already being prepared. Wait, then retry this same practice.',
    'generation_recovery_required': 'This attempt cannot safely generate again. Check History, or return to Practice and explicitly start a new exercise.',
    'speaking_generation_recovery_required': 'Speaking generation needs recovery. Check History for a saved result or contact support before starting another attempt.',
    'speaking_generation_pending': 'An unfinished Speaking practice exists. Choose Resume or Start New.',
    'generation_claim_lost': 'This attempt stopped because its ownership could not be confirmed. Check History before retrying.',
    'generation_deadline': 'This attempt stopped at its time limit. Check History; this attempt will not generate again automatically.',
}

EVALUATION_COORDINATION_MESSAGES = {
    'evaluation_in_progress': 'This practice is being evaluated. Check its status before submitting again.',
    'evaluation_recovery_required': 'Evaluation could not be confirmed. Check the saved result or evaluation status before retrying.',
    'evaluation_retry_required': 'Check evaluation status to retry this practice explicitly.',
    'evaluation_coordination_unavailable': 'Evaluation coordination is unavailable. Check the saved result before retrying.',
    'evaluation_context_changed': 'This practice changed. Reload before evaluating it.',
    'speaking_feedback_retryable': 'Speaking feedback could not be verified. Your transcript is saved. Check evaluation status to retry.',
}

ALLOWED = frozenset(GENERATION_COORDINATION_MESSAGES.values()) | frozenset(EVALUATION_COORDINATION_MESSAGES.values()) | frozenset(GENERATION_FAILURE_MESSAGES.values()) | frozenset({
    'AI provider actions are disabled in Full Staging.',
    'Writing assessment could not be completed reliably. Please retry.',
    'Recording is empty. Please record again.',
    'This recording format is not supported.',
    'Recording media is invalid or incomplete. Please record again.',
    'Recording is too short. Record at least 2 seconds.',
    'Recording exceeds the 120-second limit.',
    'No usable English was detected. Please record your answer in English.',
    'Invalid Speaking identifier.',
    'Speaking is available to the Student owner only.',
    'This session is not a Speaking practice.',
    'Speaking transcript state is unavailable. Start a new practice.',
    'Transcribe your recording before evaluating Speaking.',
    'Speaking transcript changed. Reload before retrying.',
    'Speaking answer does not match the saved transcript.',
    'Speaking is busy. Please retry shortly.',
    'Could not load Speaking transcript.',
    'Completed Speaking transcripts cannot be replaced.',
    'Speaking transcription request conflicts with saved audio.',
    'Speaking audio is too large.',
    'Speaking transcription is temporarily unavailable.',
    'Speaking transcript could not be validated.',
    'Could not confirm the saved Speaking transcript. Retry the same recording.',
    "No speech was detected. Please record your answer again.",
    'A Student identifier cannot be cleared.',
    'Access denied: Admin role required.',
    'Access denied: account is not active.',
    'Access denied: admin only.',
    'Access denied: could not verify session ownership.',
    'Access denied: this practice session does not belong to you.',
    'Access denied: unrecognised user role.',
    'Access denied: user profile not found.',
    'Access denied: you are not enrolled in the class for this material.',
    'Access denied: you do not have permission to access this material.',
    'Account change was not confirmed. Reload before retrying.',
    'Account changed or was not saved. Reload before retrying.',
    'Account identity could not be confirmed. Contact system support.',
    'Account not found.',
    'Account role does not match this action.',
    'Active Teacher role required.',
    'An active profile is required.',
    'Answer every question exactly once using its question index.',
    'Authorization header is missing. Provide: Authorization: Bearer <token>',
    'Class not found.',
    'Could not confirm your saved practice. Retry this same practice action.',
    'Could not confirm your saved result. Retry the same submission.',
    'Could not load account.',
    'Could not load class.',
    'Could not load completed review.',
    'Could not load personalized practice context.',
    'Could not load this material. Please retry.',
    'Could not prepare a valid exercise from this material. Start a new practice or ask your teacher to check the material.',
    'Could not prepare your practice. Retry this practice action.',
    'Could not request a password reset. Please try again later.',
    'Could not retrieve stored exercise questions.',
    'Detailed review is available to the Student owner only.',
    'Enrollment changed or was not removed. Reload before retrying.',
    'Enrollment was not confirmed. Reload before retrying.',
    'Exercise generation is temporarily unavailable. Please retry.',
    'Generated question set is invalid; please try again.',
    'Invalid Storage locator.',
    'Invalid or expired access token.',
    'Invalid session ID.',
    'Listening audio could not be generated.',
    'Listening audio source is invalid.',
    'Listening audio source is unavailable.',
    'Malformed answer payload or duplicate question index.',
    'Material cleanup could not be confirmed. Reload before retrying.',
    'Material cleanup is pending. Reload and retry cleanup; this material is unavailable for practice.',
    'Material object ownership does not match.',
    'Material upload could not be completed.',
    'Maximum PDF size is 20 MB.',
    'NIM is only editable for Students.',
    'No audio file was uploaded.',
    'No exercise questions found for this session.',
    'No payment proof uploaded for this registration.',
    'No speaking prompt found for this session. Cannot evaluate without context.',
    'Not found.',
    'Only Active classes can receive new enrollments.',
    'Only the uploading Teacher may delete this material.',
    'Password reset is unavailable from this application origin.',
    'Please upload a PDF file.',
    'Practice completion could not be confirmed. Please retry.',
    'Practice context changed. Start a new practice.',
    'Practice session changed or disappeared; evaluation was not saved.',
    'Practice session not found.',
    'Review is unavailable until evaluation is completed.',
    'Review not confirmed. Reload persisted data before retrying.',
    'Registration already changed or has an existing approval attempt. Reload before retrying.',
    'Registration rejection could not be confirmed. Reload before retrying.',
    'Restore the class before uploading materials.',
    'Restore the chapter before uploading materials.',
    'Restore this material before deleting it.',
    'Rotate this legacy material before deletion.',
    'Selections must be valid integer option indexes.',
    'Speaking transcript cannot be empty. Please transcribe your recording first.',
    'Storage cleanup completed, but metadata deletion was not confirmed. Reload and retry if the material remains.',
    'Stored exercise question set is inconsistent.',
    'Stored objective question is invalid.',
    'Supabase Auth response did not contain a user ID.',
    'Supabase Auth returned an unexpected response format.',
    'Supabase Auth service timed out. Please try again.',
    'That identifier or enrollment is already in use. Reload before retrying.',
    'The account or class changed. Reload before retrying.',
    'The change is not allowed; the class may be full. Reload before retrying.',
    'This Student already has a level. Use Recommendation review for level changes.',
    'This registration has no rejection email to send.',
    'This class is archived. Choose another material.',
    'This chapter is archived. Choose another material.',
    'This material is archived. Choose another material.',
    'This material could not be read. Please ask your teacher to check it.',
    'This material has no readable text. Please choose another material or contact your teacher.',
    'This material is pending cleanup and is unavailable for practice.',
    'This material is used in practice history. Archive it instead.',
    'This practice action is unavailable for your account.',
    'This practice is already completed with a different submission. Start a new practice to try again.',
    'This practice session does not belong to you.',
    'This session is not a Listening practice.',
    'Title is required.',
    'Unknown chapter.',
    'Writing answer cannot be empty.',
    'You do not teach this class.',
    'Your CEFR level must be assigned before practice.',
    'material_id must be a valid UUID.',
    'registration_id must be a valid UUID.',
    'session_id must be a valid UUID.',
})

ALLOWED_CODES = frozenset(GENERATION_COORDINATION_MESSAGES) | frozenset(EVALUATION_COORDINATION_MESSAGES) | frozenset(['generation_invalid', 'generation_unavailable', 'material_insufficient', 'material_unavailable', 'material_unreadable', 'practice_unavailable', 'practice_unconfirmed', 'staging_feature_disabled'])

def message_for(status):
    if status in (401, 403): return "You do not have permission to access this resource."
    if status == 404: return "This item is no longer available."
    if status < 429: return "Please check the information and try again."
    return "We couldn't complete this right now. Please try again."

async def http_error(request: Request, exc: HTTPException):
    from app.core import generation_diagnostics as diagnostics
    diagnostics.error(exc.detail.get('code') if isinstance(exc.detail, dict) else 'http_rejected')
    detail = exc.detail
    message = detail.get('message') if isinstance(detail, dict) else detail
    if not isinstance(message, str) or message not in ALLOWED:
        logging.getLogger('ulex').warning('Request rejected status=%s category=%s', exc.status_code, type(exc).__name__)
        detail = message_for(exc.status_code)
    elif isinstance(detail, dict):
        code = detail.get('code')
        reason = detail.get('reason_code')
        detail = {'message': message}
        if isinstance(code, str) and code in ALLOWED_CODES:
            detail['code'] = code
        if code == 'generation_invalid' and type(reason) is str and GENERATION_FAILURE_MESSAGES.get(reason) == message:
            detail['reason_code'] = reason
            diagnostics.note(generation_failure_reason=reason)
    return JSONResponse(status_code=exc.status_code, content={'detail': detail}, headers=exc.headers)

async def validation_error(request: Request, exc: RequestValidationError):
    from app.core import generation_diagnostics as diagnostics
    diagnostics.stage('REQUEST_VALIDATION')
    diagnostics.error('request_validation')
    if isinstance(exc.body, dict):
        diagnostics.note(action_id=exc.body.get('action_id'), material_id=exc.body.get('material_id'),
                         skill=exc.body.get('skill'), cefr=exc.body.get('level'))
    return JSONResponse(status_code=422, content={'detail': message_for(422)})
