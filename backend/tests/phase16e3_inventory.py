import json,sys
from pathlib import Path
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.services.supabase_service import _headers
p=Path('../frontend/tests/.phase16e2a-targets.json')
try:
 data=json.loads(p.read_text(encoding='utf-8'))
 definitions={'profiles':('profiles','id,role'),'sessions':('practice_sessions','id,student_id,score'),'registrations':('registrations','id,status'),'recommendations':('level_recommendations','id,student_id,teacher_id'),'materialRows':('materials','id,class_id,chapter_id'),'chapters':('chapters','id')}
 with httpx.Client(timeout=30) as client:
  for name,(table,columns) in definitions.items():
   response=client.get(f'{settings.SUPABASE_URL}/rest/v1/{table}',headers=_headers(),params={'select':columns,'limit':1000});response.raise_for_status();data[name]=response.json()
 p.write_text(json.dumps(data),encoding='utf-8')
 print(json.dumps({'result':'PASS','inventoryCounts':{k:len(data[k]) for k in definitions},'credentialsExported':False,'databaseWrites':False}))
except Exception as exc:
 print(json.dumps({'result':'FAIL','errorType':type(exc).__name__,'details':'Provider contents suppressed'}));sys.exit(1)
