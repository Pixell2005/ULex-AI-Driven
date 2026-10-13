"""Read-only, owner-gated Speaking context. Never loads private action evidence."""
from fastapi import HTTPException
from app.services.speaking_state import state
from app.services.supabase_service import supabase_get_one


def bounded(value,maximum):
    return value if isinstance(value,str) and value.strip() and len(value)<=maximum else None


def public_review(review):
    if not review or 'criteria_reviews' not in review:return None
    fields=('criterion','score','what_was_good','issue','evidence_from_student_answer',
        'correction','explanation','improved_example','practice_tip')
    return {'version':1,'basis':review['basis'],'improved_version':review.get('improved_version'),
        'criteria_reviews':[{key:row.get(key) for key in fields} for row in review['criteria_reviews']]}


def context(row,read=supabase_get_one):
    prompt=None; title=None
    try:
        question=read('exercise_questions',{'session_id':str(row['id']),'question_index':'0'},'question_text')
        if question:prompt=bounded(question.get('question_text'),3000)
    except (ValueError,RuntimeError):pass  # Basic saved result remains usable.
    if row.get('material_id'):
        try:
            material=read('materials',{'id':str(row['material_id'])},'title')
            if material:title=bounded(material.get('title'),500)
        except (ValueError,RuntimeError):pass
    transcript=bounded(row.get('writing_text'),10000)
    origin='legacy' if transcript else 'unavailable'
    if transcript:
        try:
            if state(row):origin='server'
        except HTTPException:pass  # No retroactive receipt certification.
    seconds=row.get('duration_seconds')
    return {'version':1,'prompt':prompt,'transcript':transcript,'transcript_origin':origin,
        'level':row.get('cefr_level_at_session') if row.get('cefr_level_at_session') in ('A1','A2','B1','B2','C1','C2') else None,
        'material_title':title,'created_at':bounded(row.get('created_at'),100),
        'practice_seconds':seconds if type(seconds) is int and 0<=seconds<=86400 else None}
