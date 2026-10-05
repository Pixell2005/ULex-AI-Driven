"""Inspect each deployed bundle independently; expose hashes/version metadata only."""
import json, subprocess, tempfile, sys, hashlib, re
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'))
from app.core.config import settings
reference=urlsplit(settings.SUPABASE_URL).hostname.split('.')[0]
results=[]
norm=lambda s:s.replace('\r\n','\n').strip()
with tempfile.TemporaryDirectory(prefix='ulex-16e2b-deployed-source-') as directory:
    listing=subprocess.run(['powershell','-NoProfile','-Command',f'supabase functions list --project-ref {reference} --output json --log-level error'],cwd=directory,capture_output=True,text=True,timeout=60)
    try:
        versions=json.loads(listing.stdout)
        if isinstance(versions,dict):versions=versions.get('functions',[])
    except ValueError:versions=[]
    for name in ('approve-registration','create-teacher'):
        target=Path(directory)/name;target.mkdir()
        process=subprocess.run(['powershell','-NoProfile','-Command',f'supabase functions download {name} --project-ref {reference} --use-api --log-level error'],cwd=target,capture_output=True,text=True,timeout=60)
        files=list(target.rglob('*.ts'))
        sources={p:p.read_text(encoding='utf-8-sig') for p in files}
        entry=next((s for p,s in sources.items() if p.name=='index.ts' and p.parent.name==name),'')
        all_source='\n'.join(sources.values())
        fingerprints=[]
        expected=[f'{name}/index.ts','_shared/auth-users.ts']+(['_shared/registration-approval.ts'] if name=='approve-registration' else [])
        for suffix in expected:
            file=next((p for p in files if p.as_posix().endswith(suffix)),None)
            local=ROOT/'supabase/functions'/suffix
            content=norm(sources[file]) if file else ''
            fingerprints.append({'file':suffix,'present':file is not None,'hash':hashlib.sha256(content.encode()).hexdigest() if file else None,'matchesLocal':bool(file and content==norm(local.read_text(encoding='utf-8-sig')))})
        metadata=next((v for v in versions if v.get('slug',v.get('name'))==name),{})
        pagination=bool(re.search(r'listUsers\(\{\s*page,\s*perPage:\s*100\s*\}\)',all_source) and 'page++' in all_source)
        results.append({'function':name,'downloadStatus':'PASS' if process.returncode==0 and entry else 'SKIPPED','deployedVersion':metadata.get('version'),'deployedStatus':metadata.get('status'),'updatedAt':metadata.get('updated_at'),'files':fingerprints,'paginatedLookupReferenced':'findAuthUser' in all_source,'paginationLoopVerified':pagination,'beginRPCReferenced':'begin_registration_approval' in all_source,'completeRPCReferenced':'complete_registration_approval' in all_source,'legacyFirstPageLookupPresent':bool(re.search(r'admin\.listUsers\(\s*\)',all_source)),'allExpectedFilesMatchLocal':all(f['matchesLocal'] for f in fingerprints)})
output={'method':'independent read-only deployed bundle downloads and function metadata via authenticated CLI; exact normalized local-source comparison','results':results,'deploymentPerformedByAgent':False,'result':'PASS' if all(r['downloadStatus']=='PASS' and r['allExpectedFilesMatchLocal'] and r['paginationLoopVerified'] and not r['legacyFirstPageLookupPresent'] for r in results) and results[0]['beginRPCReferenced'] and results[0]['completeRPCReferenced'] else 'FAIL'}
(ROOT/'docs/phase16e2b-deployed-source-evidence.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8')
print(json.dumps(output,indent=2))
