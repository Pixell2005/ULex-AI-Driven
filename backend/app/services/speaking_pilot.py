"""Bounded, authorized read-only pilot proofs. No generation or lifecycle writes.

Only the existing canonical replacement pointer is eligible; an abandoned
ancestor is never recovered. Proofs are fresh HTTP observations, not bearer
capabilities: the adapter must fetch them again using the Student JWT.
"""
import hashlib
import time
import uuid

from fastapi import HTTPException
from app.core.authorization import MATERIAL_ACCESS_COLUMNS, _get_profile, require_material_access, require_open_material
from app.services.supabase_service import supabase_get_one, supabase_select, extract_storage_path
from app.services import speaking_lifecycle as lifecycle
from app.services import speaking_source as source

TTL_SECONDS = 30
ACTION_COLUMNS = 'action_id,owner_id,material_id,session_id,skill,cefr_level,safe_response'
SESSION_COLUMNS = 'id,student_id,material_id,skill,cefr_level_at_session,score,question_count,writing_text,answers'


def reject(status=409):
    raise HTTPException(status, 'Speaking pilot context could not be verified.')


def identifier(value):
    if type(value) is not str:
        reject()
    try:
        if str(uuid.UUID(value)) != value:
            reject()
    except ValueError:
        reject()
    return value


def context(user, material_id):
    """JWT dependency runs first; authorize before action/Storage reads."""
    owner = identifier(user.user_id)
    profile = _get_profile(owner)
    if profile.get('id') != owner or profile.get('role') != 'student':
        reject(403)
    material = supabase_get_one('materials', {'id': material_id},
        MATERIAL_ACCESS_COLUMNS)
    if not material or material.get('id') != material_id:
        reject(404)
    require_material_access(user, material)
    require_open_material(material)
    if material.get('deletion_state') != 'active':
        reject()
    classroom = identifier(material.get('class_id'))
    chapter = identifier(material.get('chapter_id'))
    cls = supabase_get_one('classes', {'id': classroom}, 'id')
    chap = supabase_get_one('chapters', {'id': chapter}, 'id')
    level = supabase_get_one('profiles', {'id': owner}, 'id,cefr_level')
    if (not cls or cls.get('id') != classroom or not chap or chap.get('id') != chapter
            or not level or level.get('id') != owner or level.get('cefr_level') != 'B1'):
        reject(403)
    return {'owner': owner, 'classroom': classroom, 'chapter': chapter,
        'material': material_id, 'level': 'B1'}, material


def eligible(identity, expected_action):
    owner, material = identity['owner'], identity['material']
    # Bounded existence check; no retirement, action creation, or recovery.
    pending = supabase_select('practice_sessions', {'student_id': 'eq.'+owner,
        'material_id': 'eq.'+material, 'skill': 'eq.speaking', 'score': 'is.null',
        'or': f'({lifecycle.FILTER}.is.null,{lifecycle.FILTER}.neq.ABANDONED)',
        'select': 'id', 'limit': '1'})
    if pending:
        reject()
    rows = supabase_select('practice_sessions', {'student_id': 'eq.'+owner,
        'material_id': 'eq.'+material, 'skill': 'eq.speaking',
        'select': 'student_id,material_id,skill,score,lifecycle:answers->'+lifecycle.KEY,
        'order': 'created_at.desc,id.desc', 'limit': '1'})
    if len(rows) != 1:
        reject()
    row = rows[0]
    marker = row.get('lifecycle')
    if (row.get('student_id') != owner or row.get('material_id') != material
            or row.get('skill') != 'speaking' or row.get('score') is not None
            or type(marker) is not dict or type(marker.get('version')) is not int
            or marker['version'] != 1 or marker.get('state') != 'ABANDONED'):
        reject()
    action = identifier(marker.get('replacement_action'))
    if expected_action is not None and action != expected_action:
        reject()
    if supabase_select('practice_generation_actions', {'action_id': 'eq.'+action,
            'select': 'action_id', 'limit': '1'}):
        reject()
    return action


def fingerprint(material):
    """Canonical authorized locator only. Never return/save PDF or Storage path."""
    from app.services.speaking_pdf import fetch
    if type(material.get('file_url')) is not str:
        reject()
    path = extract_storage_path(material.get('file_url'), 'materials')
    parts = path.split('/')
    # Retain canonical legacy flat locators; structured objects must match the
    # material's class/uploader convention used by the existing upload route.
    if len(parts) != 1:
        if (len(parts) != 3 or parts[:2] != [material['class_id'], material.get('added_by')]
                or not parts[2].endswith('.pdf')):
            reject()
        identifier(parts[2][:-4])
    content = fetch(path)
    try:
        return {'pdf_bytes_sha256': hashlib.sha256(content).hexdigest(),
            'pdf_byte_count': len(content)}
    finally:
        del content


def envelope(identity, action, challenge, kind, pdf):
    now = int(time.time())
    return {'version': 1, 'kind': kind, 'challenge': challenge,
        'issued_at': now, 'expires_at': now+TTL_SECONDS,
        'binding': {**identity, 'action': action, **pdf}}


def preflight(user, material_id, expected_action, challenge):
    identity, material = context(user, material_id)
    action = eligible(identity, expected_action)
    pdf = fingerprint(material)
    # Storage may take time. Recheck eligibility after it, before issuing proof.
    if eligible(identity, action) != action:
        reject()
    return envelope(identity, action, challenge, 'ELIGIBLE', pdf)


def outcome(user, material_id, action_id, challenge):
    identity, material = context(user, material_id)
    actions = supabase_select('practice_generation_actions', {'action_id': 'eq.'+action_id,
        'owner_id': 'eq.'+identity['owner'], 'material_id': 'eq.'+material_id, 'skill': 'eq.speaking',
        'select': ACTION_COLUMNS, 'limit': '2'})
    if not actions:
        # Absence is not proof of no in-flight transaction or no provider call.
        if eligible(identity, action_id) != action_id:
            reject()
        return envelope(identity, action_id, challenge, 'NOT_OBSERVED', {})
    if len(actions) != 1:
        reject()
    action = actions[0]
    if (action.get('owner_id') != identity['owner'] or action.get('material_id') != material_id
            or action.get('action_id') != action_id or action.get('skill') != 'speaking'
            or action.get('cefr_level') != 'B1'):
        reject(403)
    sid = identifier(action.get('session_id'))
    sessions = supabase_select('practice_sessions', {'id': 'eq.'+sid,
        'student_id': 'eq.'+identity['owner'], 'select': SESSION_COLUMNS, 'limit': '2'})
    if len(sessions) != 1:
        reject()
    row = sessions[0]
    if (row.get('id') != sid or row.get('student_id') != identity['owner']
            or row.get('material_id') != material_id or row.get('skill') != 'speaking'
            or row.get('cefr_level_at_session') != 'B1' or row.get('score') is not None
            or 'question_count' not in row or not (row['question_count'] is None
                or type(row['question_count']) is int and row['question_count'] == 1)
            or row.get('writing_text') not in (None, '') or row.get('answers') not in (None, {})):
        reject()
    # Do not read questions from an action's session pointer until its owned,
    # pending, unrecorded session has independently passed authorization.
    questions = supabase_select('exercise_questions', {'session_id': 'eq.'+sid,
        'select': 'session_id,question_index,question_text', 'limit': '2'})
    if len(questions) != 1:
        reject()
    question = questions[0]
    if (question.get('session_id') != sid or type(question.get('question_index')) is not int
            or question['question_index'] != 0):
        reject()
    safe = action.get('safe_response')
    if (type(safe) is not dict or safe.get('success') is not True
            or safe.get('session_id') != sid or safe.get('material_id') != material_id
            or safe.get('skill') != 'speaking' or safe.get('level') != 'B1'
            or safe.get('question') != question.get('question_text')):
        reject()
    snapshot = source.decode(safe.get('instruction'), question.get('question_text'), 'B1')
    if (not snapshot or snapshot['version'] != 3 or snapshot['owner_id'] != identity['owner']
            or snapshot['material_id'] != material_id or snapshot['action_id'] != action_id):
        reject()
    pdf = fingerprint(material)
    if snapshot['source']['sha256'] != pdf['pdf_bytes_sha256'] or snapshot['source']['byte_count'] != pdf['pdf_byte_count']:
        reject()
    from app.routes.ai import ExerciseResponse
    public = ExerciseResponse(**source.public_response(safe)).model_dump()
    # Only fields required for independent existing guard validation, not raw
    # answers/transcripts, arbitrary stored metadata or source bytes/locator.
    clean_safe = {**public, 'instruction': safe['instruction']}
    clean_action = {key: action[key] for key in ACTION_COLUMNS.split(',') if key != 'safe_response'}
    clean_action['safe_response'] = clean_safe
    clean_row = {key: row.get(key) for key in SESSION_COLUMNS.split(',')}
    clean_questions = [{key: question[key] for key in ('session_id', 'question_index', 'question_text')}]
    return {**envelope(identity, action_id, challenge, 'GENERATED', pdf),
        'persistence': {'action': clean_action, 'session': clean_row, 'questions': clean_questions, **pdf}}
