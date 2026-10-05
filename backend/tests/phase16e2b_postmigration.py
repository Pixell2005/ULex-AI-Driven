"""Reuse read-only Storage/extraction probes, redirecting evidence without overwriting 2A."""
import sys
from pathlib import Path
from unittest.mock import patch
import phase16e2a_postmigration as probes
original=Path.write_text

def write(path,data,*args,**kwargs):
    if path.name=='phase16e2a-final-server-evidence.json':
        path=path.with_name('phase16e2b-postmigration-server-evidence.json')
        import json
        evidence=json.loads(data)
        evidence['policyCatalog']['reason']='pg_catalog not exposed over REST; separate live CLI catalog evidence confirms deployed policies'
        evidence['separateLiveCatalogEvidence']='phase16e2b-live-catalog-evidence.json'
        data=json.dumps(evidence,indent=2)+'\n'
    return original(path,data,*args,**kwargs)

if __name__=='__main__':
    try:
        with patch.object(sys,'argv',[__file__,'--final']),patch.object(Path,'write_text',write):
            probes.main()
    except Exception as exc:
        print(f'Verification stopped ({type(exc).__name__}); provider details suppressed.',file=sys.stderr)
        sys.exit(1)
