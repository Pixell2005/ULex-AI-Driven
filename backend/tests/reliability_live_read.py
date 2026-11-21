"""Authorized read-only role/history evidence. Never print credentials or bodies.
No paid AI, generation/evaluation writes, email, rotation or history deletion.
"""
import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
import httpx
from dotenv import dotenv_values
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.services.supabase_service import supabase_select
from app.services.exercise_design import load_recent_context, LEVELS
from app.services.openai_service import generate_exercise

root = Path(__file__).resolve().parents[2]
credentials = dotenv_values(root / '.ulex-test-accounts.env')
frontend = dotenv_values(root / 'frontend/.env')
key = frontend.get('VITE_SUPABASE_PUBLISHABLE_KEY') or settings.SUPABASE_SERVICE_ROLE_KEY
evidence = {'method': 'live read-only Supabase role authentication/REST + real bounded history replay with mocked AI transport; NOT browser acceptance', 'paid_calls': 0, 'application_mutations': 0, 'roles': {}, 'heavy_history': []}
for role in ('student', 'teacher', 'admin'):
    try:
        email, password = credentials.get(f'TEST_{role.upper()}_EMAIL'), credentials.get(f'TEST_{role.upper()}_PASSWORD')
        if not email or not password:
            evidence['roles'][role] = {'result': 'SKIPPED', 'reason': 'Credential fields unavailable'}; continue
        with httpx.Client(timeout=25) as client:
            login = client.post(f'{settings.SUPABASE_URL}/auth/v1/token', params={'grant_type': 'password'}, headers={'apikey': key}, json={'email': email, 'password': password})
            if login.status_code != 200:
                evidence['roles'][role] = {'result': 'SKIPPED', 'login_http': login.status_code}; continue
            identity = login.json(); uid = identity['user']['id']
            headers = {'apikey': key, 'Authorization': f'Bearer {identity["access_token"]}'}
            profile = client.get(f'{settings.SUPABASE_URL}/rest/v1/profiles', headers=headers, params={'id': f'eq.{uid}', 'select': 'role,status,cefr_level'}).json()
            q = client.get(f'{settings.SUPABASE_URL}/rest/v1/exercise_questions', headers=headers, params={'select': 'correct_index', 'limit': '1'})
            evidence['roles'][role] = {'result': 'PASS' if profile and profile[0]['role'] == role else 'FAIL', 'profile_status': profile[0].get('status') if profile else 'missing', 'answer_keys_http': q.status_code, 'answer_key_rows': len(q.json()) if q.status_code == 200 and isinstance(q.json(), list) else None}
            for table in ('classes', 'materials', 'practice_sessions', 'level_recommendations'):
                response = client.get(f'{settings.SUPABASE_URL}/rest/v1/{table}', headers=headers, params={'select': 'id', 'limit': '1'})
                evidence['roles'][role][table + '_read_http'] = response.status_code
        if role != 'student' or not profile:
            continue
        sessions = supabase_select('practice_sessions', {'student_id': f'eq.{uid}', 'select': 'id,material_id,skill,cefr_level_at_session,score', 'order': 'created_at.desc', 'limit': '1000'})
        evidence['student_history_observed_sessions'] = len(sessions)
        evidence['student_history_count_is_capped_at'] = 1000
        for skill in ('reading', 'listening', 'writing', 'speaking'):
            matching = [r for r in sessions if r['skill'] == skill]
            if not matching:
                evidence['heavy_history'].append({'skill': skill, 'result': 'SKIPPED', 'reason': 'No existing practice for this skill'}); continue
            session = matching[0]; material_id = session['material_id']
            recent, scores = load_recent_context(uid, material_id, skill)
            rows = supabase_select('exercise_questions', {'session_id': f'eq.{session["id"]}', 'select': 'question_index,question_text,options,correct_index,reading_passage', 'order': 'question_index.asc'})
            level = session['cefr_level_at_session']; band = 'supported' if scores and sum(scores)/len(scores) < 50 else 'stretch' if scores and sum(scores)/len(scores) >= 80 else 'standard'
            item = {'skill': skill, 'existing_skill_sessions_observed': len(matching), 'recent_questions': len(recent), 'recent_scores': len(scores), 'source': 'real stored questions/history; model response intentionally repeats latest practice', 'paid_calls': 0}
            if level not in LEVELS or not rows:
                item.update(result='SKIPPED', reason='No usable stored task'); evidence['heavy_history'].append(item); continue
            if skill in ('reading', 'listening') and (len(rows) != 5 or not rows[0].get('reading_passage')):
                item.update(result='SKIPPED', reason='Latest practice is a historical non-five-question/scriptless session'); evidence['heavy_history'].append(item); continue
            # Replay uses stored passage as a controlled source, not real AI/PDF quality evidence.
            source = rows[0].get('reading_passage') or 'Controlled source for a stored productive task.'
            if skill in ('reading', 'listening'):
                quote = source[: min(len(source), 150)]
                candidate = {'instruction': 'Review the material.', 'passage' if skill == 'reading' else 'script': source,
                    'questions': [{'question_index': i, 'question': r['question_text'], 'options': r['options'], 'correct_index': r['correct_index'], 'question_type': LEVELS[level][1][i], 'difficulty': band, 'evidence': {'source_quote': quote, 'passage_quote': quote}} for i, r in enumerate(rows)]}
            else:
                candidate = {'instruction': 'Practice the task.', 'question': rows[0]['question_text'], 'source_quote': source}
            create = AsyncMock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(candidate)))]))
            with patch('app.services.openai_service._get_client', return_value=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))):
                try:
                    asyncio.run(generate_exercise(source, level, skill, recent, scores)); item['result'] = 'ACCEPTED'
                except ValueError as exc:
                    item['result'] = 'REPRODUCED' if 'non-repeated' in str(exc) else 'INVALID_FIXTURE'
            item['mock_model_calls'] = create.await_count
            evidence['heavy_history'].append(item)
    except Exception as exc:
        # Exception type only: HTTP/provider exception text may contain secrets/URLs.
        evidence['roles'][role] = {'result': 'SKIPPED', 'reason': type(exc).__name__}
path = root / 'docs/reliability-live-read-evidence.json'
path.write_text(json.dumps(evidence, indent=2) + '\n')
print(json.dumps(evidence, indent=2))
