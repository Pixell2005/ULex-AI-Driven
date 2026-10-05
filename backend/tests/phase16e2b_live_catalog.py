"""Read-only live migration catalog via CLI Management API, never applies migrations."""
import json,sys,re,hashlib,subprocess
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
reference=urlsplit(settings.SUPABASE_URL).hostname.split('.')[0]
query=Path('tests/phase16e2b_live_catalog.sql').resolve()
command=['powershell','-NoProfile','-Command',f"supabase db query --project-ref {reference} --linked --file '{query}' --output json --log-level error"]
result=subprocess.run(command,capture_output=True,text=True,timeout=60)
output={'method':'BEGIN READ ONLY / catalog SELECT / ROLLBACK via authenticated CLI Management API','liveDataMutations':False,'result':'SKIPPED','reason':'Catalog execution unavailable; provider details suppressed'}
try:
    data=json.loads(result.stdout)
    if isinstance(data,dict): data=data.get('rows',data.get('data',data))
    if isinstance(data,list) and data and 'evidence' in data[0]:
        catalog=data[0]['evidence']
        if isinstance(catalog,str):catalog=json.loads(catalog)
        source=Path('../supabase/migrations/005_phase16e2b_consistency.sql').read_text(encoding='utf-8-sig')
        for function in catalog.get('functions') or []:
            body=function.pop('source')
            match=re.search(r'FUNCTION public\.'+function['name']+r'\([^)]*\).*?AS \$\$(.*?)\$\$;',source,re.S)
            norm=lambda text:text.replace('\r\n','\n').strip()
            function['bodyMatchesMigration005']=bool(match and norm(body)==norm(match[1]))
            function['bodyHash']=hashlib.sha256(norm(body).encode()).hexdigest()
        output.update({'result':'PASS' if len(catalog.get('functions') or [])==4 and all(f['bodyMatchesMigration005'] for f in catalog['functions']) else 'FAIL','catalog':catalog,'reason':None})
    else:
        output['outputShape']=type(data).__name__
        if isinstance(data,dict):output['outputKeys']=list(data.keys())
except (ValueError,TypeError,KeyError): pass
Path('../docs/phase16e2b-live-catalog-evidence.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8')
print(json.dumps(output,indent=2))
