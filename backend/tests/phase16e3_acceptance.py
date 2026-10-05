"""Read-only final acceptance wrappers; preserve earlier phase evidence."""
import runpy,sys,json
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend/tests'))
original=Path.write_text
names={
 'phase16e2b-deployed-source-evidence.json':'phase16e3-deployed-source-evidence.json',
 'phase16e2b-live-catalog-evidence.json':'phase16e3-live-catalog-evidence.json',
 'phase16e2b-postmigration-server-evidence.json':'phase16e3-server-evidence.json',
}
def write(path,data,*args,**kwargs):
 if path.name in names:
  path=path.with_name(names[path.name])
  data=data.replace('phase16e2b-live-catalog-evidence.json','phase16e3-live-catalog-evidence.json')
 return original(path,data,*args,**kwargs)
if __name__=='__main__':
 modes={'source':'phase16e2b_deployed_source.py','catalog':'phase16e2b_live_catalog.py','server':'phase16e2b_postmigration.py'}
 mode=sys.argv[1]
 try:
  with patch.object(Path,'write_text',write):runpy.run_path(str(ROOT/'backend/tests'/modes[mode]),run_name='__main__')
 except Exception as exc:
  print(json.dumps({'mode':mode,'result':'FAIL','errorType':type(exc).__name__,'details':'Provider contents suppressed'}));sys.exit(1)
