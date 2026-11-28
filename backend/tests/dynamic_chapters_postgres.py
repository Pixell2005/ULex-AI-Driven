"""Real PostgreSQL offline integration tests. Never connects to an existing database.

Creates a new synthetic cluster under this worktree's .local-tests, using installed
PostgreSQL binaries (no install). Starts/stops only that cluster, not ULex servers.
Run: python backend/tests/dynamic_chapters_postgres.py --pg-bin <PostgreSQL/bin>
"""
import argparse, concurrent.futures, json, os, socket, subprocess, uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('--pg-bin',required=True)
args=parser.parse_args();BIN=Path(args.pg_bin)
OUT=ROOT/'.local-tests'/('pg-'+uuid.uuid4().hex[:10]);OUT.mkdir(parents=True)
assert OUT.resolve().is_relative_to(ROOT.resolve())
with socket.socket() as s:s.bind(('127.0.0.1',0));PORT=s.getsockname()[1]
ENV={k:v for k,v in os.environ.items() if not k.startswith('PG')}
ENV['PGCLIENTENCODING']='UTF8'
FLAGS=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
def run(exe,*args,input=None,check=True):
    # Windows postmaster can retain inherited pipe handles after pg_ctl exits.
    # File redirection avoids communicate() waiting for the server lifetime.
    if exe == 'pg_ctl':
        with (OUT/'pg-ctl.log').open('a',encoding='utf-8') as log:
            p=subprocess.run([str(BIN/exe),*map(str,args)],stdout=log,stderr=log,
                             env=ENV,creationflags=FLAGS,timeout=65)
        if check and p.returncode:raise AssertionError((OUT/'pg-ctl.log').read_text())
        return p
    p=subprocess.run([str(BIN/exe),*map(str,args)],input=input,text=True,encoding='utf-8',
                     capture_output=True,env=ENV,creationflags=FLAGS)
    if check and p.returncode:raise AssertionError(p.stderr or p.stdout)
    return p
def sql(text,ok=True):
    return run('psql','-X','-w','-q','-A','-t','-v','ON_ERROR_STOP=1','-h','127.0.0.1','-p',PORT,
               '-U','ulex_offline','-d','postgres',input=text,check=ok)
def uid(n):return f'10000000-0000-0000-0000-{n:012d}'
def cls(n):return f'20000000-0000-0000-0000-{n:012d}'
def ch(n):return f'30000000-0000-0000-0000-{n:012d}'
def mat(n):return f'40000000-0000-0000-0000-{n:012d}'
def as_user(n,text):return f"SET ROLE authenticated; SET request.jwt.claim.sub='{uid(n)}'; "+text
def rows(n,class_id=None):
    arg=f"'{class_id}'" if class_id else 'NULL'
    value=sql(as_user(n,f"SELECT coalesce(json_agg(x),'[]') FROM public.list_class_chapters({arg}) x;")).stdout.strip()
    return json.loads(value)
passed=[]
def test(name,condition):
    assert condition,name;passed.append(name);print('PASS '+name,flush=True)
started=False
try:
    run('initdb','-D',OUT/'data','-U','ulex_offline','-A','trust','--encoding=UTF8','--locale=C')
    run('pg_ctl','-D',OUT/'data','-l',OUT/'postgres.log','-o',f'-h 127.0.0.1 -p {PORT}','-w','start')
    started=True
    sql("CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS; CREATE SCHEMA auth; CREATE TABLE auth.users(id uuid PRIMARY KEY); CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$ SELECT nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$; GRANT USAGE ON SCHEMA auth,public TO authenticated,anon,service_role;")
    for name in ('001_initial_schema.sql','002_rls_security.sql'):
        sql((ROOT/'supabase/migrations'/name).read_text(encoding='utf-8'))
    # Local Storage catalog adapter only; no Storage API or external objects.
    sql("CREATE SCHEMA storage; CREATE TABLE storage.buckets(id text PRIMARY KEY,public boolean); CREATE TABLE storage.objects(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),bucket_id text,name text); ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY; INSERT INTO storage.buckets VALUES('materials',false); INSERT INTO storage.objects(bucket_id,name) VALUES('materials','fixture/old.pdf');")
    for name in ('004_phase16e2a_storage_and_rls.sql','005_phase16e2b_consistency.sql',
                 '006_critical_reliability.sql','007_material_delete_reconciliation.sql'):
        sql((ROOT/'supabase/migrations'/name).read_text(encoding='utf-8'))
    sql("GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;")
    for n,role in ((1,'teacher'),(2,'teacher'),(3,'student'),(4,'student'),(5,'admin'),(6,'teacher')):
        sql(f"INSERT INTO auth.users VALUES('{uid(n)}'); INSERT INTO public.profiles(id,name,email,role,status) VALUES('{uid(n)}','Fixture {n}','fixture{n}@offline.invalid','{role}','{'Needs Attention' if n==6 else 'Active'}');")
    for n,teacher in ((1,1),(2,2)):
        sql(f"INSERT INTO public.classes(id,name,teacher_id) VALUES('{cls(n)}','Class fixture {n}','{uid(teacher)}');")
    sql(f"INSERT INTO public.class_students(class_id,student_id) VALUES('{cls(1)}','{uid(3)}'),('{cls(2)}','{uid(4)}');")
    for n in (1,2,3):sql(f"INSERT INTO public.chapters(id,number,title,sort_order) VALUES('{ch(n)}','{n}','Legacy {n}',{n});")
    for n,c,k,t in ((1,1,1,1),(2,1,2,1),(3,2,1,2)):
        sql(f"INSERT INTO public.materials(id,chapter_id,class_id,title,file_name,file_url,added_by) VALUES('{mat(n)}','{ch(k)}','{cls(c)}','{'Daily Testing' if n==2 else 'Material Test'}','fixture.pdf','{c}/fixture-{n}.pdf','{uid(t)}');")
    sql(f"INSERT INTO public.practice_sessions(id,student_id,material_id,skill,score) VALUES('50000000-0000-0000-0000-000000000001','{uid(3)}','{mat(1)}','reading',60);")
    sql("INSERT INTO public.exercise_questions(session_id,skill,question_index,question_text) VALUES('50000000-0000-0000-0000-000000000001','reading',0,'Offline historical question');")
    snapshot=lambda:sql("SELECT json_build_object('chapters',(SELECT json_agg(c ORDER BY id) FROM public.chapters c),'materials',(SELECT json_agg(m ORDER BY id) FROM public.materials m),'sessions',(SELECT json_agg(s ORDER BY id) FROM public.practice_sessions s),'questions',(SELECT json_agg(q ORDER BY id) FROM public.exercise_questions q),'objects',(SELECT json_agg(o ORDER BY id) FROM storage.objects o));").stdout
    sql(f"UPDATE public.classes SET name='Class Test' WHERE id='{cls(1)}';")
    before=snapshot()
    fingerprint_sql=(ROOT/'docs/dynamic-chapters-preservation-fingerprints.sql').read_text(encoding='utf-8-sig')
    fingerprint_before=sql(fingerprint_sql).stdout
    baseline_pairs=sql("SELECT json_agg(p ORDER BY class_id,chapter_id) FROM (SELECT DISTINCT class_id,chapter_id FROM public.materials) p;").stdout
    # Deliberately reproduce broad deployed ACL/default-grant/policy risks.
    sql("GRANT ALL ON public.chapters TO PUBLIC,anon,authenticated; GRANT INSERT(id),UPDATE(title),REFERENCES(id),SELECT(title) ON public.chapters TO anon,authenticated; ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO PUBLIC,anon,authenticated; CREATE POLICY chapters_extra_global ON public.chapters FOR SELECT TO authenticated USING(true);")
    migration=(ROOT/'supabase/migrations/010_dynamic_class_chapters.sql').read_text(encoding='utf-8')
    sql("CREATE ROLE chapter_danger_parent; GRANT TRUNCATE ON public.chapters TO chapter_danger_parent; GRANT chapter_danger_parent TO authenticated;")
    failed=sql(migration,ok=False)
    test('inherited dangerous ACL blocks migration atomically',failed.returncode!=0 and 'Inherited browser table privilege remains' in failed.stderr and sql("SELECT to_regclass('public.class_chapters') IS NULL AND NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname='ulex_chapter_private');").stdout.strip()=='t' and snapshot()==before)
    sql("REVOKE TRUNCATE ON public.chapters FROM chapter_danger_parent;")
    sql(migration)
    test('before/after preservation SQL confirms exact original rows and Storage metadata',sql(fingerprint_sql).stdout==fingerprint_before)
    postcheck=(ROOT/'docs/dynamic-chapters-postmigration-check.sql').read_text(encoding='utf-8-sig')
    test('read-only postmigration SQL executes on hardened schema',sql(postcheck).returncode==0)
    test('ALL three original Class-Chapter pairs preserved exactly',sql("SELECT json_agg(p ORDER BY class_id,chapter_id) FROM (SELECT class_id,chapter_id FROM public.class_chapters) p;").stdout==baseline_pairs)
    for role in ('anon','authenticated'):
        for table in ('chapters','class_chapters'):
            rights=['INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER','MAINTAIN']
            test(role+' has no dangerous table privilege on '+table,all(sql(f"SELECT has_table_privilege('{role}','public.{table}','{right}');").stdout.strip()=='f' for right in rights))
            test(role+' has no mutating/reference column grants on '+table,all(sql(f"SELECT has_any_column_privilege('{role}','public.{table}','{right}');").stdout.strip()=='f' for right in ('INSERT','UPDATE','REFERENCES')))
    test('authenticated keeps SELECT while anon has no chapter SELECT',sql("SELECT has_table_privilege('authenticated','public.chapters','SELECT') AND has_table_privilege('authenticated','public.class_chapters','SELECT') AND NOT has_any_column_privilege('anon','public.chapters','SELECT') AND NOT has_any_column_privilege('anon','public.class_chapters','SELECT');").stdout.strip()=='t')
    test('private helper absent from public API namespace',sql("SELECT to_regprocedure('public.can_access_chapter_class(uuid)') IS NULL AND to_regprocedure('ulex_chapter_private.can_access_chapter_class(uuid)') IS NOT NULL;").stdout.strip()=='t')
    test('browser cannot create private schema objects',sql("SELECT NOT has_schema_privilege('anon','ulex_chapter_private','CREATE') AND NOT has_schema_privilege('authenticated','ulex_chapter_private','CREATE');").stdout.strip()=='t')
    test('new routines have empty pinned search_path',sql("SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE ((n.nspname='public' AND p.proname IN ('list_class_chapters','create_class_chapter')) OR (n.nspname='ulex_chapter_private' AND p.proname='can_access_chapter_class')) AND array_to_string(p.proconfig,',')='search_path=\"\"';").stdout.strip()=='3')
    test('extra global permissive policy cannot expose foreign mapping',rows(3,cls(2))==[])
    test('shared UUID exposes only enrolled association',sql(as_user(3,f"SELECT count(*) FROM public.class_chapters WHERE class_id='{cls(2)}' AND chapter_id='{ch(1)}';")).stdout.strip()=='0' and rows(3,cls(1))[0]['material_count']==1)
    test('anon cannot invoke private helper',sql(f"SET ROLE anon; SELECT ulex_chapter_private.can_access_chapter_class('{cls(1)}');",ok=False).returncode!=0)
    test('browser material writes remain blocked by actual 004',sql(as_user(1,f"INSERT INTO public.materials(chapter_id,class_id,title,file_name,file_url,added_by) VALUES('{ch(1)}','{cls(1)}','Forbidden browser upload','x.pdf','offline.pdf','{uid(1)}');"),ok=False).returncode!=0)
    # Fake objects cannot shadow fully qualified tables or pg_catalog builtins.
    sql("CREATE FUNCTION public.btrim(text) RETURNS text LANGUAGE sql AS $$ SELECT 'SHADOWED'::text $$;")

    test('migration preserves chapters/materials/sessions/questions/Storage metadata exactly',snapshot()==before)
    test('legacy Class Test maps only chapters 1/2; unused global chapter not added', [r['id'] for r in rows(1,cls(1))]==[ch(1),ch(2)])
    test('shared legacy chapter remains accessible in both original Classes', [r['id'] for r in rows(2,cls(2))]==[ch(1)])
    sql(as_user(5,f"INSERT INTO public.classes(id,name,teacher_id) VALUES('{cls(3)}','New Class','{uid(1)}');"))
    test('Admin creates new Class with ZERO chapters', rows(1,cls(3))==[])
    for title in ('First','Second'):
        sql(as_user(1,f"SELECT public.create_class_chapter('{cls(3)}','{title}');"))
    test('Teacher creates first and second with consistent ordering',[r['sort_order'] for r in rows(1,cls(3))]==[1,2])
    test('empty chapters have zero materials', all(r['material_count']==0 for r in rows(1,cls(3))))
    # Separate psql sessions: exercises actual row locks, not an in-memory mutex.
    def create(i):return sql(as_user(1,f"SELECT public.create_class_chapter('{cls(3)}','Concurrent {i}');")).stdout
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:created=list(pool.map(create,range(8)))
    test('8 concurrent sessions have no duplicate IDs or ordering',len(set(created))==8 and [r['sort_order'] for r in rows(1,cls(3))]==list(range(1,11)))
    test('Class supports MORE THAN SIX persisted chapters',len(rows(1,cls(3)))==10)
    # A concurrent deactivation must wait for the SHARE profile lock, then fail on
    # a short lock_timeout rather than altering authorization mid-transaction.
    import time
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        holder=pool.submit(sql,as_user(1,f"BEGIN; SELECT public.create_class_chapter('{cls(3)}','Profile lock task'); SELECT pg_sleep(2); COMMIT;"))
        locked=False
        for _ in range(80):
            if sql(f"SELECT count(*) FROM pg_locks WHERE relation='public.profiles'::regclass AND mode='RowShareLock' AND granted;").stdout.strip()!='0':
                locked=True;break
            time.sleep(.025)
        assert locked,'test holder did not acquire profile lock'
        blocked=sql(f"SET lock_timeout='150ms'; UPDATE public.profiles SET status='Needs Attention' WHERE id='{uid(1)}';",ok=False)
        test('Teacher profile stays Active during atomic creation',blocked.returncode!=0 and 'lock timeout' in blocked.stderr)
        holder.result()

    sql(as_user(2,f"SET search_path=public,pg_catalog; CREATE TEMP TABLE chapters(id uuid,number text,title text,sort_order integer); SELECT public.create_class_chapter('{cls(2)}','  Foreign only  ');"))
    test('definer ignores hostile caller search_path and temp table',sql("SELECT count(*) FROM public.chapters WHERE title='Foreign only';").stdout.strip()=='1')
    test('extra global policy cannot expose foreign-only Chapter UUID',sql(as_user(3,"SELECT count(*) FROM public.chapters WHERE title='Foreign only';")).stdout.strip()=='0')

    for actor,label in ((2,'other Teacher'),(3,'Student'),(5,'Admin'),(6,'inactive Teacher')):
        failure=sql(as_user(actor,f"SELECT public.create_class_chapter('{cls(3)}','Forbidden');"),ok=False)
        test(label+' cannot create chapter in assigned Teacher Class',failure.returncode!=0)
    test('Student sees only enrolled Class chapters',[r['id'] for r in rows(3)]==[ch(1),ch(2)])
    test('Teacher cannot list another Teacher Class',rows(2,cls(1))==[])
    test('Student cannot list foreign Class',rows(3,cls(2))==[])
    test('direct global chapter SELECT is scoped by RLS',sql(as_user(3,'SELECT count(*) FROM public.chapters;')).stdout.strip()=='2')
    for actor in (1,3):
        test(f'actor {actor} cannot bypass RPC via direct chapter insert',sql(as_user(actor,"INSERT INTO public.chapters(number,title,sort_order) VALUES('99','Forbidden',99);"),ok=False).returncode!=0)
        test(f'actor {actor} cannot insert arbitrary Class mapping',sql(as_user(actor,f"INSERT INTO public.class_chapters VALUES('{cls(3)}','{ch(3)}',99);"),ok=False).returncode!=0)
    first_id=rows(1,cls(3))[0]['id']
    failure=sql(f"SET ROLE service_role; INSERT INTO public.materials(chapter_id,class_id,title,file_name,file_url,added_by) VALUES('{first_id}','{cls(1)}','Wrong Class','x.pdf','offline.pdf','{uid(1)}');",ok=False)
    test('database rejects material/chapter Class mismatch despite valid Teacher ownership',failure.returncode!=0 and 'materials_class_chapter_fk' in failure.stderr)
    sql(f"SET ROLE service_role; INSERT INTO public.materials(chapter_id,class_id,title,file_name,file_url,added_by) VALUES('{ch(1)}','{cls(1)}','Second PDF','two.pdf','offline-two.pdf','{uid(1)}');")
    test('multiple PDFs in one chapter counted accurately',rows(3,cls(1))[0]['material_count']==2)
    test('Student material SELECT excludes other Class',sql(as_user(3,f"SELECT count(*) FROM public.materials WHERE class_id='{cls(2)}';")).stdout.strip()=='0')
    sql(f"INSERT INTO public.class_students(class_id,student_id) VALUES('{cls(3)}','{uid(3)}');")
    test('Student sees newly created chapters after enrollment',[r['id'] for r in rows(3,cls(3))]==[r['id'] for r in rows(1,cls(3))])
    test('anonymous cannot call list/create RPC',sql(f"SET ROLE anon; SELECT public.list_class_chapters('{cls(3)}');",ok=False).returncode!=0 and sql(f"SET ROLE anon; SELECT public.create_class_chapter('{cls(3)}','x');",ok=False).returncode!=0)
    for title in ("''","repeat('a',201)",'NULL'):
        test('invalid title '+title+' rejected',sql(as_user(1,f"SELECT public.create_class_chapter('{cls(3)}',{title});"),ok=False).returncode!=0)
    # 011 removes only empty associations; fixtures are disposable, never live.
    sql((ROOT/'supabase/migrations/011_delete_empty_class_chapter.sql').read_text(encoding='utf-8'))
    for actor,label in ((2,'foreign Teacher'),(3,'Student'),(5,'Admin'),(6,'inactive Teacher')):
        test(label+' cannot delete chapter association',sql(as_user(actor,f"SELECT public.delete_class_chapter('{cls(3)}','{rows(1,cls(3))[0]['id']}');"),ok=False).returncode!=0)
    test('anon cannot execute delete RPC',sql(f"SET ROLE anon; SELECT public.delete_class_chapter('{cls(1)}','{ch(1)}');",ok=False).returncode!=0)
    pre_delete=snapshot()
    test('nonempty historical Chapter cannot be deleted',sql(as_user(1,f"SELECT public.delete_class_chapter('{cls(1)}','{ch(1)}');"),ok=False).returncode!=0 and snapshot()==pre_delete)
    # The second Class keeps the shared Chapter/material when an empty association is removed.
    sql(f"INSERT INTO public.class_chapters VALUES('{cls(3)}','{ch(1)}',99);")
    sql(as_user(1,f"SELECT public.delete_class_chapter('{cls(3)}','{ch(1)}');"))
    test('empty shared mapping deletion preserves all original canonical rows/materials/History/Storage',snapshot()==pre_delete and len(rows(2,cls(2)))>=1)
    empty_id=rows(1,cls(3))[0]['id']
    canonical_before=sql(f"SELECT count(*) FROM public.chapters WHERE id='{empty_id}';").stdout
    sql(as_user(1,f"SELECT public.delete_class_chapter('{cls(3)}','{empty_id}');"))
    test('valid empty chapter disappears only from its Class mapping',all(row['id']!=empty_id for row in rows(1,cls(3))) and sql(f"SELECT count(*) FROM public.chapters WHERE id='{empty_id}';").stdout==canonical_before and snapshot()==pre_delete)
    test('second deletion fails honestly without touching other data',sql(as_user(1,f"SELECT public.delete_class_chapter('{cls(3)}','{empty_id}');"),ok=False).returncode!=0 and snapshot()==pre_delete)
    # Pending material is also a blocker, even though active-only count RPC hides it.
    pending_id=rows(1,cls(3))[0]['id']
    sql(f"INSERT INTO public.materials(chapter_id,class_id,title,file_name,file_url,added_by,deletion_state) VALUES('{pending_id}','{cls(3)}','Pending fixture','x.pdf','offline-pending.pdf','{uid(1)}','pending_delete');")
    test('pending-delete material blocks chapter removal in database',sql(as_user(1,f"SELECT public.delete_class_chapter('{cls(3)}','{pending_id}');"),ok=False).returncode!=0)
    test('delete RPC uses empty search_path',sql("SELECT array_to_string(proconfig,',') FROM pg_proc WHERE oid='public.delete_class_chapter(uuid,uuid)'::regprocedure;").stdout.strip()=='search_path=""')

    for name in ('008_reading_semantic_review.sql', '009_semantic_review_meaning_validation.sql',
                 '012_generation_singleflight.sql', '013_optional_class_approval.sql'):
        path = ROOT / 'supabase/migrations' / name
        sql(path.read_text(encoding='utf-8-sig'))
    evaluation_sql = (ROOT / 'supabase/migrations/014_evaluation_singleflight.sql').read_text(encoding='utf-8')
    sql("SET ulex.evaluation_singleflight_apply = 'reviewed';\n" + evaluation_sql)
    sql((ROOT / 'supabase/migrations/015_class_and_material_lifecycle.sql').read_text(encoding='utf-8'))

    def manage_class(actor, class_id, action, ok=True):
        return sql(as_user(actor, f"SELECT public.manage_class_lifecycle('{class_id}','{action}');"), ok=ok)

    def archive_material(actor, material_id, archived, ok=True):
        return sql(as_user(actor, f"SELECT public.set_material_archived('{material_id}',{str(archived).lower()});"), ok=ok)

    def new_practice(material_id, ok=True):
        return sql(f"SET ROLE service_role; INSERT INTO public.practice_sessions(student_id,material_id,skill) "
                   f"VALUES('{uid(3)}','{material_id}','reading');", ok=ok)

    empty_class = cls(4)
    sql(as_user(5, f"INSERT INTO public.classes(id,name,teacher_id) VALUES('{empty_class}','Created by mistake','{uid(1)}');"))
    test('teacher cannot delete an empty class', manage_class(1, empty_class, 'delete', ok=False).returncode != 0)
    test('admin can still edit class fields', sql(as_user(5, f"UPDATE public.classes SET name='Edited' WHERE id='{empty_class}' RETURNING name;")).stdout.strip() == 'Edited')
    test('admin cannot skip lifecycle checks via direct status update',
         sql(as_user(5, f"UPDATE public.classes SET status='Archived' WHERE id='{empty_class}';"), ok=False).returncode != 0)
    test('admin can delete a new class with only a teacher assignment',
         manage_class(5, empty_class, 'delete').stdout.strip() == empty_class
         and sql(f"SELECT count(*) FROM public.classes WHERE id='{empty_class}';").stdout.strip() == '0')
    test('admin cannot delete a class with students, materials or chapters',
         manage_class(5, cls(1), 'delete', ok=False).returncode != 0)
    registration_class = cls(5)
    sql(f"INSERT INTO public.classes(id,name,teacher_id) VALUES('{registration_class}','Registration only','{uid(1)}');"
        f"INSERT INTO public.registrations(name,email,nim,assigned_class_id) "
        f"VALUES('Fixture applicant','applicant@offline.invalid','00005','{registration_class}');")
    test('registration alone blocks class deletion and retains assignment',
         manage_class(5, registration_class, 'delete', ok=False).returncode != 0
         and sql(f"SELECT count(*) FROM public.registrations WHERE assigned_class_id='{registration_class}';").stdout.strip() == '1')

    history = "id='50000000-0000-0000-0000-000000000001'"
    original_session = sql(f"SELECT to_jsonb(s) FROM public.practice_sessions s WHERE {history};").stdout
    original_questions = sql("SELECT json_agg(q) FROM public.exercise_questions q;").stdout
    original_storage = sql("SELECT json_agg(o) FROM storage.objects o;").stdout
    test('other teacher cannot archive used material', archive_material(2, mat(1), True, ok=False).returncode != 0)
    test('an assigned teacher can archive used material', archive_material(1, mat(1), True).stdout.strip() == mat(1))
    test('archived material is excluded from practice counts yet keeps its history title',
         rows(3, cls(1))[0]['material_count'] == 1
         and sql(as_user(3, f"SELECT title FROM public.materials WHERE id='{mat(1)}';")).stdout.strip() == 'Material Test')
    test('archived material rejects new practice', new_practice(mat(1), ok=False).returncode != 0)
    test('archived material cannot enter pending deletion',
         sql(f"SET ROLE service_role; UPDATE public.materials SET deletion_state='pending_delete' WHERE id='{mat(1)}';",
             ok=False).returncode != 0)
    test('restore makes the material available again',
         archive_material(1, mat(1), False).stdout.strip() == mat(1) and rows(3, cls(1))[0]['material_count'] == 2)

    test('admin can archive a class with data', manage_class(5, cls(1), 'archive').stdout.strip() == cls(1))
    test('class archive blocks practice and new content',
         rows(3, cls(1)) == [] and new_practice(mat(1), ok=False).returncode != 0
         and sql(as_user(1, f"SELECT public.create_class_chapter('{cls(1)}','Forbidden');"), ok=False).returncode != 0
         and sql(f"SET ROLE service_role; INSERT INTO public.materials(chapter_id,class_id,title,file_name,file_url,added_by) "
                 f"VALUES('{ch(1)}','{cls(1)}','Unavailable','test.pdf','offline-archived.pdf','{uid(1)}');",
                 ok=False).returncode != 0)
    test('class archive blocks new enrollment',
         sql(f"INSERT INTO public.class_students(class_id,student_id) VALUES('{cls(1)}','{uid(4)}');", ok=False).returncode != 0)
    test('class archive preserves its enrollment, material locator, questions, storage and saved result',
         sql(f"SELECT to_jsonb(s) FROM public.practice_sessions s WHERE {history};").stdout == original_session
         and sql("SELECT json_agg(q) FROM public.exercise_questions q;").stdout == original_questions
         and sql("SELECT json_agg(o) FROM storage.objects o;").stdout == original_storage
         and sql(f"SELECT file_url FROM public.materials WHERE id='{mat(1)}';").stdout.strip() == '1/fixture-1.pdf'
         and sql(f"SELECT count(*) FROM public.class_students WHERE class_id='{cls(1)}';").stdout.strip() == '1')
    test('restore reopens the class for practice',
         manage_class(5, cls(1), 'restore').stdout.strip() == cls(1)
         and len(rows(3, cls(1))) == 2 and new_practice(mat(1)).returncode == 0)

    sql((ROOT / 'supabase/migrations/016_class_chapter_archiving.sql').read_text(encoding='utf-8'))

    def archive_chapter(actor, class_id, chapter_id, archived, ok=True):
        action = f"SELECT public.set_class_chapter_archived('{class_id}','{chapter_id}',{str(archived).lower()});"
        return sql(as_user(actor, action), ok=ok)

    def get_chapter_archive(class_id, chapter_id):
        return sql(f"SELECT archived_at FROM public.class_chapters "
                   f"WHERE class_id='{class_id}' AND chapter_id='{chapter_id}';").stdout.strip()

    test('only an assigned active teacher can archive a chapter',
         all(archive_chapter(actor, cls(1), ch(1), True, ok=False).returncode != 0
             for actor in (2, 3, 5, 6)))
    test('direct browser update cannot bypass archive authorization',
         sql(as_user(1, f"UPDATE public.class_chapters SET archived_at=now() "
                        f"WHERE class_id='{cls(1)}' AND chapter_id='{ch(1)}';"), ok=False).returncode != 0)
    previously_archived = sql(f"SELECT id FROM public.materials WHERE title='Second PDF' AND class_id='{cls(1)}';").stdout.strip()
    archive_material(1, previously_archived, True)
    sql(f"INSERT INTO public.materials(id,chapter_id,class_id,title,file_name,file_url,added_by) "
        f"VALUES('{mat(4)}','{ch(1)}','{cls(1)}','Another active PDF','active.pdf','fixture-active.pdf','{uid(1)}');"
        f"UPDATE public.profiles SET cefr_level='B1' WHERE id='{uid(3)}';")
    before_archive = snapshot()
    test('teacher can archive an occupied chapter without changing its material or practice records',
         archive_chapter(1, cls(1), ch(1), True).stdout.strip() == ch(1) and snapshot() == before_archive)
    archive_timestamp = get_chapter_archive(cls(1), ch(1))
    test('retrying chapter archive keeps the original timestamp',
         bool(archive_timestamp) and archive_chapter(1, cls(1), ch(1), True).returncode == 0
         and get_chapter_archive(cls(1), ch(1)) == archive_timestamp)
    test('student practice hides the archived association while another class can use the shared chapter',
         [r['id'] for r in rows(3, cls(1))] == [ch(2)]
         and get_chapter_archive(cls(2), ch(1)) == ''
         and any(r['id'] == ch(1) and r['material_count'] == 1 for r in rows(4, cls(2))))
    listing = f"SELECT archived_at IS NOT NULL FROM public.list_teacher_class_chapters('{cls(1)}') WHERE id='{ch(1)}';"
    test('assigned teacher can see archive status while student and other teacher cannot use the management list',
         sql(as_user(1, listing)).stdout.strip() == 't'
         and all(sql(as_user(actor, listing)).stdout.strip() == '' for actor in (2, 3)))
    test('all materials in an archived chapter reject new practice',
         all('Chapter is unavailable' in new_practice(material_id, ok=False).stderr for material_id in (mat(1), mat(4))))
    test('generation availability rejects an archived chapter before reserving provider work',
         'Chapter is unavailable' in sql(
             f"SET ROLE service_role; SELECT public.assert_generation_access('{uid(3)}','{mat(1)}','reading','B1');",
             ok=False,
         ).stderr)
    test('archived chapter rejects uploads and still protects its materials from chapter deletion',
         'Chapter is unavailable' in sql(
             f"SET ROLE service_role; INSERT INTO public.materials(chapter_id,class_id,title,file_name,file_url,added_by) "
             f"VALUES('{ch(1)}','{cls(1)}','Late upload','test.pdf','offline-late.pdf','{uid(1)}');", ok=False,
         ).stderr
         and sql(as_user(1, f"SELECT public.delete_class_chapter('{cls(1)}','{ch(1)}');"), ok=False).returncode != 0)
    test('chapter archive retains the title visible from student history',
         sql(as_user(3, f"SELECT title FROM public.materials WHERE id='{mat(1)}';")).stdout.strip() == 'Material Test'
         and sql(f"SELECT to_jsonb(s) FROM public.practice_sessions s WHERE {history};").stdout == original_session)
    test('restoring chapter reopens previously active materials and keeps individual archives',
         archive_chapter(1, cls(1), ch(1), False).stdout.strip() == ch(1)
         and rows(3, cls(1))[0]['material_count'] == 2
         and new_practice(mat(1)).returncode == 0
         and new_practice(previously_archived, ok=False).returncode != 0)

    result={'pass':True,'tests_passed':len(passed),'delete_migration_011_tested':True,'tests':passed,'database':'temporary local PostgreSQL, synthetic fixtures only','schema_fixture':'actual 001/002/004/005/006/007 + synthetic Storage catalog; actual hardened 010; hostile ACL/default grants/policy fixture','concurrency_sessions':8,'private_helper_schema':'ulex_chapter_private','postmigration_sql_executed_offline':True,'preservation_fingerprints_equal':True,'live_supabase_operations':0}
    (ROOT/'.local-tests/postgres-result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('POSTGRES_PASS '+str(len(passed)),flush=True)
finally:
    if started:
        run('pg_ctl','-D',OUT/'data','-m','fast','-w','stop')
        print('OWN_TEMPORARY_CLUSTER_STOPPED',flush=True)
