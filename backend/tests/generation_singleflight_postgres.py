"""Disposable PostgreSQL ONLY, never connects to an existing database/service.

Creates a new cluster in .local-tests, starts/stops only that cluster, preserves
all logs/data. Uses installed binaries; no dependency installation or AI calls.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import uuid

ROOT=Path(__file__).resolve().parents[2]
OWNER='11111111-1111-4111-8111-111111111111'
OTHER='11111111-1111-4111-8111-111111111112'
MATERIAL='22222222-2222-4222-8222-222222222222'
CLASS='44444444-4444-4444-8444-444444444444'
LOCATOR='private/lesson.pdf'
TEACHER='11111111-1111-4111-8111-111111111119'


def literal(value):
    if value is None:return 'NULL'
    if type(value) is bool:return 'true' if value else 'false'
    if type(value) is int:return str(value)
    if type(value) in (dict,list):value=json.dumps(value)
    return "'"+str(value).replace("'","''")+"'"


class Database:
    def __init__(self,binpath):
        self.bin=Path(binpath);self.out=ROOT/'.local-tests'/('singleflight-pg-'+uuid.uuid4().hex[:10])
        self.out.mkdir(parents=True);assert self.out.resolve().is_relative_to(ROOT.resolve())
        with socket.socket() as s:s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
        self.env={k:v for k,v in os.environ.items() if not k.startswith('PG')};self.env['PGCLIENTENCODING']='UTF8'
        self.flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
        self.started=False

    def run(self,exe,*args,input=None,check=True):
        if exe=='pg_ctl':
            with (self.out/'control.log').open('a',encoding='utf-8') as log:
                p=subprocess.run([str(self.bin/exe),*map(str,args)],stdout=log,stderr=log,env=self.env,creationflags=self.flags,timeout=65)
        else:
            p=subprocess.run([str(self.bin/exe),*map(str,args)],input=input,text=True,encoding='utf-8',capture_output=True,env=self.env,creationflags=self.flags,timeout=45)
        if check and p.returncode:raise AssertionError(getattr(p,'stderr',None) or 'Offline postgres command failed; see isolated logs.')
        return p

    def sql(self,text,ok=True):
        return self.run('psql','-X','-w','-q','-A','-t','-v','ON_ERROR_STOP=1','-h','127.0.0.1','-p',self.port,
                        '-U','ulex_offline','-d','postgres',input=text,check=ok)

    def rpc(self,name,params,role='service_role'):
        args=','.join(k+'=>'+literal(v) for k,v in params.items())
        p=self.sql(f'SET ROLE {role}; SELECT public.{name}({args});')
        value=p.stdout.strip()
        return json.loads(value) if value else None

    def setup(self):
        self.run('initdb','-D',self.out/'data','-U','ulex_offline','-A','trust','--encoding=UTF8','--locale=C')
        self.run('pg_ctl','-D',self.out/'data','-l',self.out/'postgres.log','-o',f'-h 127.0.0.1 -p {self.port} -c shared_buffers=16MB -c max_connections=20','-w','start');self.started=True
        self.sql("CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS; CREATE SCHEMA auth; CREATE TABLE auth.users(id uuid PRIMARY KEY); CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$; GRANT USAGE ON SCHEMA auth,public TO anon,authenticated,service_role;")
        for name in ('001_initial_schema.sql','002_rls_security.sql'):
            self.sql((ROOT/'supabase/migrations'/name).read_text(encoding='utf-8'))
        self.sql("CREATE SCHEMA storage; CREATE TABLE storage.buckets(id text PRIMARY KEY,public boolean); CREATE TABLE storage.objects(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),bucket_id text,name text); ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY; INSERT INTO storage.buckets VALUES('materials',false);")
        for name in ('004_phase16e2a_storage_and_rls.sql','005_phase16e2b_consistency.sql','006_critical_reliability.sql','007_material_delete_reconciliation.sql','008_reading_semantic_review.sql','009_semantic_review_meaning_validation.sql'):
            self.sql((ROOT/'supabase/migrations'/name).read_text(encoding='utf-8'))
        self.sql('GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;')
        for owner in (OWNER,OTHER):
            self.sql(f"INSERT INTO auth.users VALUES('{owner}'); INSERT INTO public.profiles(id,name,email,role,status,cefr_level) VALUES('{owner}','Offline student','{owner}@offline.invalid','student','Active','B1');")
        self.sql(f"INSERT INTO auth.users VALUES('{TEACHER}'); INSERT INTO public.profiles(id,name,email,role,status) VALUES('{TEACHER}','Offline teacher','teacher@offline.invalid','teacher','Active'); INSERT INTO public.classes(id,name,teacher_id) VALUES('{CLASS}','Offline class','{TEACHER}'); INSERT INTO public.class_students(class_id,student_id) VALUES('{CLASS}','{OWNER}'),('{CLASS}','{OTHER}'); INSERT INTO public.chapters(id,number,title,sort_order) VALUES('{CLASS}',1,'Offline',1); INSERT INTO public.materials(id,chapter_id,class_id,title,file_name,file_url,added_by) VALUES('{MATERIAL}','{CLASS}','{CLASS}','Offline source','fixture.pdf','{LOCATOR}','{TEACHER}');")
        for name in ('010_dynamic_class_chapters.sql','011_delete_empty_class_chapter.sql'):
            self.sql((ROOT/'supabase/migrations'/name).read_text(encoding='utf-8'))
        self.core_before=self.sql("SELECT md5(prosrc) FROM pg_proc WHERE oid='public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)'::regprocedure;").stdout.strip()
        migration=(ROOT/'supabase/migrations/012_generation_singleflight.sql').read_text(encoding='utf-8')
        # Old deployed RPC ACLs can be healthy while NEW functions inherit an
        # unsafe default grant through a parent role. Migration must fail closed.
        self.sql('CREATE ROLE singleflight_browser_parent; GRANT singleflight_browser_parent TO authenticated; ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO singleflight_browser_parent;')
        blocked=self.sql(migration,ok=False)
        self.inherited_acl_blocked=(blocked.returncode!=0 and 'Inherited browser RPC privilege remains' in blocked.stderr
            and self.sql("SELECT to_regnamespace('ulex_generation_private') IS NULL AND to_regprocedure('public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)') IS NOT NULL;").stdout.strip()=='t')
        assert self.inherited_acl_blocked,'Unsafe inherited default grant must abort migration atomically'
        self.sql('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE EXECUTE ON FUNCTIONS FROM singleflight_browser_parent; REVOKE singleflight_browser_parent FROM authenticated;')
        self.sql(migration)

    def stop(self):
        if self.started:self.run('pg_ctl','-D',self.out/'data','-m','fast','-w','stop');self.started=False


def context(action=None,owner=OWNER):
    return {'p_action':action or str(uuid.uuid4()),'p_owner':owner,'p_material':MATERIAL,'p_skill':'listening','p_level':'B1',
            'p_class':CLASS,'p_locator_hash':hashlib.sha256(LOCATOR.encode()).hexdigest()}


def check_database(db):
    passed=[]
    def check(name,value):assert value,name;passed.append(name);print('PASS '+name,flush=True)
    def acquire(c,token=None):
        t=token or str(uuid.uuid4());return t,db.rpc('claim_practice_generation',{**c,'p_token':t})
    def touch(c,t,f,reserve=True):return db.rpc('touch_practice_generation',{**c,'p_token':t,'p_fence':f,'p_reserve_provider':reserve})
    def expire(c):db.sql(f"UPDATE ulex_generation_private.claims SET lease_until=clock_timestamp()-interval '1 second' WHERE action_id='{c['p_action']}';")
    def finish(c,t,f,outcome='uncertain'):
        return db.rpc('finish_practice_generation',{**{k:v for k,v in c.items() if k not in ('p_class','p_locator_hash')},'p_token':t,'p_fence':f,'p_outcome':outcome})
    def persist(c,t,f,bad=False):
        qs=[{'question':f'Offline question {i}','options':['Correct','Wrong one','Wrong two','Wrong three'],'correct_index':0} for i in range(5)]
        if bad:qs[0]['correct_index']=9
        return {**c,'p_token':t,'p_fence':f,'p_instruction':'Listen and answer.','p_questions':qs,'p_passage':'Offline fixture script.'}
    def denied(name,params,role='service_role'):
        args=','.join(k+'=>'+literal(v) for k,v in params.items());return db.sql(f'SET ROLE {role}; SELECT public.{name}({args});',ok=False).returncode!=0
    check('inherited browser default EXECUTE aborts migration atomically',db.inherited_acl_blocked)
    check('deployed persistence body preserved exactly',db.core_before==db.sql("SELECT md5(prosrc) FROM pg_proc WHERE oid='ulex_generation_private.persist_core(uuid,uuid,uuid,text,text,text,jsonb,text)'::regprocedure;").stdout.strip())
    c=context()
    with concurrent.futures.ThreadPoolExecutor(2) as pool:r=list(pool.map(lambda _:acquire(c),range(2)))
    check('independent DB connections: same action one ACQUIRED one BUSY',sorted(x[1]['status'] for x in r)==['ACQUIRED','BUSY'])
    t,a=next(x for x in r if x[1]['status']=='ACQUIRED');f=a['fence']
    check('other Student cannot reuse action',denied('claim_practice_generation',{**c,'p_owner':OTHER,'p_token':str(uuid.uuid4())}))
    check('CEFR mismatch rejected',denied('claim_practice_generation',{**context(),'p_level':'C2','p_token':str(uuid.uuid4())}))
    check('Class binding mismatch rejected',denied('claim_practice_generation',{**context(),'p_class':str(uuid.uuid4()),'p_token':str(uuid.uuid4())}))
    check('locator mismatch rejected',denied('claim_practice_generation',{**context(),'p_locator_hash':'0'*64,'p_token':str(uuid.uuid4())}))
    check('anon RPC forbidden',denied('claim_practice_generation',{**context(),'p_token':str(uuid.uuid4())},'anon'))
    check('authenticated RPC forbidden',denied('claim_practice_generation',{**context(),'p_token':str(uuid.uuid4())},'authenticated'))
    for role in ('anon','authenticated','service_role'):
        check(role+' cannot read private claims',db.sql(f'SET ROLE {role}; SELECT * FROM ulex_generation_private.claims;',ok=False).returncode!=0)
        check(role+' cannot invoke private core',db.sql(f"SET ROLE {role}; SELECT ulex_generation_private.persist_core(NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL);",ok=False).returncode!=0)
    check('lost acquire acknowledgement safely repeats before provider',acquire(c,t)[1]['fence']==f)
    expire(c);t2,a2=acquire(c)
    check('expired pre-provider claim increments fence',a2['status']=='ACQUIRED' and a2['fence']==f+1)
    check('zombie old worker cannot reserve provider',touch(c,t,f)['status']=='LOST')
    check('new fenced owner may reserve',touch(c,t2,a2['fence'])['status']=='STARTED')
    check('stale owner cannot persist',denied('persist_claimed_practice',persist(c,t,f)))
    expire(c)
    check('expired reserved action never replays paid work',acquire(c)[1]['status']=='RECOVERY_REQUIRED')
    check('expired owner cannot renew provider permission',touch(c,t2,a2['fence'],False)['status']=='LOST')
    saved=db.rpc('persist_claimed_practice',persist(c,t2,a2['fence']))
    check('original verified owner can finish after expiry',saved['success'] is True)
    check('completed action recovers without new claim',acquire(c)[1]['response']==saved)
    c=context();t,a=acquire(c);finish(c,t,a['fence'])
    check('cancel before provider is reclaimable',acquire(c)[1]['status']=='ACQUIRED')
    c=context();t,a=acquire(c);touch(c,t,a['fence']);finish(c,t,a['fence'])
    check('cancel or timeout after reservation is terminal-safe',acquire(c)[1]['status']=='RECOVERY_REQUIRED')
    c=context();t,a=acquire(c);touch(c,t,a['fence']);finish(c,t,a['fence'],'failed')
    check('definitive rejection cannot replay provider',acquire(c)[1]['status']=='FAILED')
    c=context();t,a=acquire(c);touch(c,t,a['fence'])
    check('bad claim token cannot release owner',finish(c,str(uuid.uuid4()),a['fence'])['status']=='LOST')
    check('invalid generated data aborts transaction',denied('persist_claimed_practice',persist(c,t,a['fence'],True)))
    check('failed transaction leaves no action/session',db.sql(f"SELECT NOT EXISTS(SELECT 1 FROM public.practice_generation_actions WHERE action_id='{c['p_action']}');").stdout.strip()=='t')
    with concurrent.futures.ThreadPoolExecutor(2) as pool:results=list(pool.map(lambda _:db.rpc('persist_claimed_practice',persist(c,t,a['fence'])),range(2)))
    check('concurrent commits return one durable session',results[0]['session_id']==results[1]['session_id'])
    packet=persist(context(),str(uuid.uuid4()),1);packet={k:v for k,v in packet.items() if k not in ('p_class','p_locator_hash','p_token','p_fence')}
    check('old unclaimed persistence cannot bypass claim',denied('persist_generated_practice',packet))
    with concurrent.futures.ThreadPoolExecutor(2) as pool:r=list(pool.map(lambda owner:acquire(context(owner=owner))[1]['status'],(OWNER,OTHER)))
    check('different actions and Students proceed independently',r==['ACQUIRED','ACQUIRED'])
    c=context();t,a=acquire(c)
    db.sql(f"UPDATE public.profiles SET status='Needs Attention' WHERE id='{OWNER}';")
    check('revoked account cannot start provider',denied('touch_practice_generation',{**c,'p_token':t,'p_fence':a['fence'],'p_reserve_provider':True}))
    check('revoked owner can still safely clean up claim',finish(c,t,a['fence'])['status']=='FINISHED')
    db.sql(f"UPDATE public.profiles SET status='Active' WHERE id='{OWNER}';")
    disposable=str(uuid.uuid4());c=context();c['p_material']=disposable
    db.sql(f"INSERT INTO public.materials(id,chapter_id,class_id,title,file_name,file_url,added_by) VALUES('{disposable}','{CLASS}','{CLASS}','Unused fixture','unused.pdf','{LOCATOR}','{TEACHER}');")
    t,a=acquire(c)
    check('claim ledger does not block deleting an unused material',db.sql(f"DELETE FROM public.materials WHERE id='{disposable}';",ok=False).returncode==0)
    check('deleted material action remains fenced against context reuse',denied('claim_practice_generation',{**c,'p_material':MATERIAL,'p_token':str(uuid.uuid4())}))
    return passed


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--pg-bin',default='C:/Program Files/PostgreSQL/18/bin');args=parser.parse_args()
    db=Database(args.pg_bin)
    try:
        db.setup();passed=check_database(db)
        (db.out/'result.json').write_text(json.dumps({'checks':len(passed),'passed':passed},indent=2))
        print('POSTGRES PASS',len(passed),str(db.out),flush=True)
        # Deny real HTTP BEFORE importing the app/harness. Only our disposable
        # psql adapter and SDK MockTransport are allowed by connected tests.
        import sys,importlib
        os.environ.update(APP_ENV='test',GENERATION_DEEP_DIAGNOSTICS='false',GENERATION_DIAGNOSTICS='true',
            GENERATION_SINGLE_FLIGHT_ENABLED='false',LISTENING_HYBRID_PILOT='false',
            OPENAI_API_KEY='offline-placeholder',SUPABASE_URL='https://offline.invalid',SUPABASE_SERVICE_ROLE_KEY='offline-placeholder')
        sys.path[:0]=[str(ROOT/'backend'),str(ROOT/'backend/tests')]
        import httpx
        def deny(*args,**kwargs):raise AssertionError('LIVE_HTTP_FORBIDDEN')
        httpx.HTTPTransport.handle_request=deny;httpx.AsyncHTTPTransport.handle_async_request=deny
        for name in ('generation_diagnostics','evaluation_diagnostics','deep_generation_diagnostics','outbound_transport_diagnostics','speaking_lifecycle_diagnostics','transcription_diagnostics','listening_tts_diagnostics'):
            module=importlib.import_module('app.core.'+name);module.OUTPUT=db.out/(name+'.jsonl')
        from test_generation_singleflight import run_connected
        run_connected(db)
        rollback=(ROOT/'docs/generation-singleflight-rollback.sql').read_text(encoding='utf-8')
        assert db.sql(rollback,ok=False).returncode!=0,'Unresolved claims must block rollback'
        # Synthetic operator resolution ONLY: all local test workers have joined;
        # no real provider exists. Never do this automatically in production.
        db.sql("UPDATE ulex_generation_private.claims SET state=CASE WHEN provider_reserved THEN 'failed' ELSE 'available' END WHERE state IN ('running','uncertain');")
        count_before=db.sql('SELECT count(*) FROM ulex_generation_private.claims;').stdout.strip()
        db.sql(rollback)
        assert db.sql("SELECT md5(prosrc) FROM pg_proc WHERE oid='public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)'::regprocedure;").stdout.strip()==db.core_before
        assert db.sql('SELECT count(*) FROM ulex_generation_private.claims;').stdout.strip()==count_before
        (db.out/'rollback-result.json').write_text(json.dumps({'checks':3,'blocked_unresolved':True,'body_restored':True,'claims_preserved':True}))
        print('ROLLBACK PASS 3 (disposable database only)',flush=True)
    finally:db.stop()
