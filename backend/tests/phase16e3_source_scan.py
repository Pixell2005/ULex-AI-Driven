"""Static acceptance scan. Findings print locations/categories, never matched secrets."""
import re,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
files=subprocess.check_output(['git','ls-files'],cwd=ROOT,text=True).splitlines()
patterns={'OpenAI literal':r'\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}', 'Supabase secret literal':r'\bsb_secret_[A-Za-z0-9_-]{18,}', 'literal JWT':r'\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}', 'private key':r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'}
secret_hits=[];production=[];env=[]
for name in files:
 path=ROOT/name
 if path.name.startswith('.env') and path.name!='.env.example':env.append(name)
 if path.suffix not in {'.ts','.tsx','.js','.py','.sql','.json','.md','.toml','.yaml','.yml'}:continue
 try:text=path.read_text(encoding='utf-8-sig')
 except (UnicodeError,OSError):continue
 for category,pattern in patterns.items():
  for m in re.finditer(pattern,text):secret_hits.append({'file':name,'line':text.count('\n',0,m.start())+1,'category':category,'testFixture':('/tests/' in name),'production':name.startswith(('frontend/src/','backend/app/','supabase/functions/'))})
 if name.startswith('frontend/src/'):
  for category,pattern in {'mock import':r'(?:from\s*|import\s*\()[\"\'][^\"\']*mock[^\"\']*[\"\']','browser answer-key query':r'\.from\([\"\']exercise_questions[\"\']\)','unsafe HTML':r'dangerouslySetInnerHTML|\.innerHTML\s*=','public locator API':r'getPublicUrl\(','credential log':r'console\.(?:log|error|warn|debug)\([^\n]*(?:access_token|refresh_token|SERVICE_ROLE_KEY|OPENAI_API_KEY)'}.items():
   for m in re.finditer(pattern,text):production.append({'file':name,'line':text.count('\n',0,m.start())+1,'category':category})
output={'trackedFilesScanned':len(files),'trackedEnvironmentFiles':env,'secretPatternHits':secret_hits,'frontendSourceFindings':production,'valuesPrinted':False}
(ROOT/'docs/phase16e3-source-scan.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8')
print(json.dumps(output,indent=2))
