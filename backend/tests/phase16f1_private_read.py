"""Read-only private PDF acceptance; no AI, database writes or object mutations."""
import json
import sys
from pathlib import Path
from urllib.parse import quote
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from app.services.supabase_service import supabase_select,extract_storage_path
from app.services.pdf_service import extract_from_private_storage

def main():
    results=[]
    rows=supabase_select('materials',{'select':'id,file_url','limit':'1000'})
    for i,row in enumerate(rows):
        path=extract_storage_path(row['file_url'],'materials')
        private=extract_from_private_storage('materials',path)
        with httpx.Client(timeout=30) as client:
            response=client.get(f'{settings.SUPABASE_URL}/storage/v1/object/public/materials/{quote(path,safe="/")}')
        results.append({'targetIndex':i+1,'privateExtraction':'PASS' if private.text.strip() else 'FAIL','pages':private.page_count,'characters':len(private.text),'anonymousActualGetStatus':response.status_code,'anonymousPdfBytes':response.content.startswith(b'%PDF'),'publicHTTPUsedForExtraction':False})
    output={'method':'Read-only real private Storage/PDF parser; anonymous GET separate from extraction; no generated rows or paid AI','results':results}
    target=Path(__file__).resolve().parents[2]/'docs/phase16f1-private-evidence.json'
    target.write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(output,indent=2))
    if any(r['privateExtraction']!='PASS' or r['anonymousPdfBytes'] or r['anonymousActualGetStatus']<400 for r in results):sys.exit(1)
if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(json.dumps({'result':'FAIL','errorType':type(exc).__name__,'providerDetails':'suppressed'}));sys.exit(1)
