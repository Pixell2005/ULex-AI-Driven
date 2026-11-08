# P1B — Checkpoint hardening keamanan Migration 014

Migration 014 tetap kandidat lokal. Pemeriksaan ini memakai PostgreSQL disposable dan respons provider mock. Aktivasi staging dan production memerlukan otorisasi serta verifikasi target terpisah.

## Akar masalah dan cakupan

Guard awal hanya memeriksa prasyarat, objek ledger baru dan ACL RPC. Pada fixture dengan grant `UPDATE(score)` untuk `authenticated` dan policy UPDATE owner, SQL lama dapat dipasang. Student kemudian menulis skor 100 pada sesinya dan status Evaluation mengembalikan `COMPLETED` saat ledger masih kosong. Fixture sengaja diberi drift. Katalog staging dan production belum diperiksa.

Guard tambahan berjalan di dalam transaksi sebelum DDL. Guard mewajibkan RLS di `practice_sessions` dan `exercise_questions`. Kedua role browser, `anon` dan `authenticated`, harus bebas dari privilege efektif `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE` dan `TRIGGER`. Pemeriksaan kolom mencakup `INSERT` dan `UPDATE`, sehingga mencakup skor, jawaban, review dan field binding. Fungsi katalog PostgreSQL menghitung privilege dari `PUBLIC` dan role turunan. Guard menolak grant tulis efektif meskipun policy RLS saat itu membatasi operasi. Drift menghentikan transaksi tanpa membuat schema Evaluation atau mengubah ACL sumber.

Baseline sehat mempertahankan SELECT owner dan ACL serta policy sebelumnya. Migration memberi `service_role` EXECUTE pada lima RPC runtime dan menjaga tabel klaim, helper private serta rekonsiliasi di luar akses langsung role API. Fungsi RPC dan recovery tetap identik. Skor, rubric, batas provider, retry dan History tetap memakai kontrak sebelumnya.

Guard adalah pemeriksaan pada saat apply. Grant baru, role membership, policy RLS, profil yang dapat diubah, RPC tambahan, atau perluasan Data API sesudah apply dapat mengubah batas keamanan. SQL katalog di bawah mendeteksi perubahan pada objek yang diaudit. Simpan hasil awal target dan bandingkan hasil berikutnya. Audit policy aktual dan fungsi `SECURITY DEFINER` baru yang dapat dipanggil browser secara terpisah, termasuk isi, owner, akses dan otorisasi internalnya. Pemeriksaan ini juga memerlukan verifikasi schema exposure dan role `SET` pada target.

## Bukti offline

| Pemeriksaan | Hasil |
| --- | --- |
| Reproduksi SQL lama | 2 pemeriksaan PASS. Browser menulis skor sintetis dan status mengembalikan `COMPLETED` tanpa claim. |
| Guard dan baseline baru | 17 pemeriksaan PASS. Sembilan konfigurasi drift ditolak secara atomik, termasuk grant kolom skor dan `PUBLIC` pada jawaban atau review, role turunan, TRUNCATE, DELETE, TRIGGER dan RLS nonaktif. Delapan pemeriksaan baseline mencakup ACL serta policy yang identik, owner SELECT, pemisahan Student, penolakan perubahan skor/jawaban/review/profil, larangan baca kunci dan penolakan RPC langsung. |
| PostgreSQL/ASGI | 39 kelompok PASS dengan PostgreSQL 18.3 disposable UTF8 locale `C`. Signature, fingerprint dan akses fungsi cocok dengan fixture review sebelumnya. Seluruh cluster disposable dihentikan. PostgreSQL 17 belum diverifikasi. |
| Monitoring pasca-apply | 5 pemeriksaan PASS. Checklist mendeteksi grant `PUBLIC` pada jawaban, hak tulis role/status, EXECUTE RPC browser, serta policy SELECT lintas owner yang sengaja ditambahkan. Rollback mengembalikan katalog fixture. |
| P1A, P1C dan Listening | 99 request otorisasi P1A identik dengan baseline. 18 tes backward compatibility Reading, evidence anchor dan Listening safety gate PASS. |
| Generation | 696 skenario dari empat skill identik dengan baseline. |
| Backend luas | 467 PASS, 26 FAIL historis, 4 SKIP historis, 0 error. Seluruh ID dan hasil sama dengan baseline 497 tes. |
| Frontend terarah | 174 PASS dalam 13 file recovery, receipt, feedback tersimpan dan History. Lima FAIL historis suite penuh berada di luar subset ini. |

Pada dua worker yang menilai sesi sama, Writing menjalankan satu evaluator mock. Speaking menjalankan satu evaluator dan satu verifier mock. Setiap sesi menyimpan satu hasil durable. Contender `BUSY`, non-owner dan request dengan receipt stale tidak mencapai provider. Pergantian receipt setelah dispatch mencegah langkah berikutnya atau completion. Sesi Student berbeda berjalan independen.

Crash atau timeout setelah reservasi menahan state `UNCERTAIN`, dengan pengecekan status dari UI tanpa auto-POST. Claim tanpa reservasi dapat diambil alih setelah lease habis. Fence lama ditolak. Tiket retry terikat pada sesi dan owner serta dikonsumsi satu kali. Lost acknowledgement setelah commit membaca kembali hasil tersimpan tanpa provider tambahan. Crash sebelum penyimpanan dapat memerlukan retry eksplisit setelah rekonsiliasi. Biaya panggilan yang telah diterima provider sebelum crash masih mungkin timbul.

## Gate dan rollback

1. Ulangi verifikasi pada PostgreSQL 17 disposable dengan encoding dan locale target. Bandingkan katalog aktual, termasuk fingerprint body Migration 012 `persist_claimed_practice`, definisi, signature, nama argumen, owner, ACL efektif dan `search_path`. Fingerprint `md5(prosrc)` mengacu pada body. Hash `pg_get_functiondef` mengacu pada definisi hasil deparse. Audit setiap mismatch sebelum apply.
2. Verifikasi backup dan restore, termasuk sesi, History dan ledger. Audit ACL sumber, policy SELECT owner, proteksi `profiles.role` dan `profiles.status`, role browser tanpa BYPASSRLS atau hak `SET ROLE` ke role yang lebih kuat, serta schema private di luar Data API.
3. Tutup ingress Evaluation produktif dan Speaking resume, lalu drain seluruh worker dan request in-flight. Worker lama dapat menulis lewat CAS tanpa claim. Gunakan backend dan frontend yang sepakat tentang receipt Speaking, status dan tiket retry. Catat build yang benar-benar dimuat setiap worker.
4. Setelah apply terpisah yang telah disetujui, cocokkan ACL dan fingerprint sembilan fungsi 014. Verifikasi PostgREST mengenali lima RPC dengan argumen yang tepat pada role yang berwenang. Pemeriksaan katalog PostgreSQL perlu dilengkapi verifikasi cache PostgREST. Bila cache stale, lakukan refresh yang disetujui dan verifikasi ulang sebelum membuka ingress.
5. Untuk rollback aplikasi, tutup ingress produktif dan drain worker. Pertahankan hasil dan ledger klaim. Periksa hasil durable sebelum rekonsiliasi kasus tidak pasti. Rekonsiliasi oleh operator setelah lease habis memakai fence yang diharapkan dan konfirmasi drain. Membuka worker lama saat claim aktif atau menghapus ledger menimbulkan risiko duplikasi dan hilangnya jejak recovery.

**Staging tetap NO-GO** sampai PostgreSQL 17, fingerprint 012, ACL/RLS aktual, backup/restore, worker drain, kontrak receipt dan cache PostgREST terbukti pada target.

## Pemeriksaan drift SELECT-only

Jalankan hanya setelah mendapat otorisasi baca target terpisah. Bandingkan metadata dengan baseline target yang disetujui. Untuk role browser, hasil yang diharapkan mencakup RLS aktif, hak tulis `false` pada kedua tabel sumber, akses tulis ke role/status profil `false`, akses schema private `false`, dan EXECUTE lima RPC Evaluation `false`. Akses SELECT owner dan pembatasan lintas Student bergantung pada isi policy. Hasil query ini hanya memuat katalog dan metadata, tanpa baris Student atau History.

```sql
SELECT pg_catalog.current_setting('server_version') AS server_version,
       pg_catalog.pg_encoding_to_char(d.encoding) AS encoding,
       d.datlocprovider AS locale_provider, d.datcollate AS collation, d.datctype AS ctype,
       d.datcollversion AS recorded_collation_version,
       pg_catalog.pg_database_collation_actual_version(d.oid) AS actual_collation_version,
       pg_catalog.to_regprocedure('pg_catalog.sha256(bytea)') IS NOT NULL AS sha256_available,
       pg_catalog.to_regprocedure('pg_catalog.gen_random_uuid()') IS NOT NULL AS uuid_available
FROM pg_catalog.pg_database AS d WHERE d.datname = pg_catalog.current_database();

-- Expect only the 012 dependency before apply. After an approved apply, check
-- the exact named signatures and body pins below. Compare owner separately.
WITH expected(signature, body_md5, security_definer, service_execute) AS (VALUES
    ('public.persist_claimed_practice(uuid,uuid,uuid,text,text,text,jsonb,text,uuid,text,uuid,bigint)', '076dba3b935c3a54e561c5c9db57197e', true, true),
    ('public.claim_practice_evaluation(uuid,uuid,jsonb,uuid,uuid)', '7a2b0b4a4e0af628072192c3742e826d', true, true),
    ('public.touch_practice_evaluation(uuid,uuid,jsonb,uuid,bigint,boolean)', '08e97dc8124d25aba4ba08ea1b8f2fed', true, true),
    ('public.complete_claimed_evaluation(uuid,uuid,jsonb,uuid,bigint,jsonb)', '2433f9272eebb242778184f8ea0de96f', true, true),
    ('public.finish_practice_evaluation(uuid,uuid,uuid,bigint,boolean)', '75a751034d6c5cd312f739daec42325d', true, true),
    ('public.read_practice_evaluation_status(uuid,uuid)', '97212ee78c1eb423b4179ef8a08e9d79', true, true),
    ('ulex_evaluation_private.digest(text)', '9f0a664c135e9045192d3cbc13a450e8', false, false),
    ('ulex_evaluation_private.active_student(uuid)', '8b6285ffbeb43e10131fca868d2c9d16', false, false),
    ('ulex_evaluation_private.valid_binding(public.practice_sessions,jsonb)', '7adb1d9e6b0f2205c404edfff7a57468', false, false),
    ('ulex_evaluation_private.reconcile(uuid,bigint,boolean)', '38b5ff5acf1be94a338779215dd50bee', true, false)
)
SELECT e.signature, p.oid IS NOT NULL AS present,
       e.body_md5 AS expected_body_md5, pg_catalog.md5(p.prosrc) AS actual_body_md5,
       pg_catalog.md5(pg_catalog.pg_get_functiondef(p.oid)) AS definition_md5,
       pg_catalog.pg_get_userbyid(p.proowner) AS owner,
       (SELECT pg_catalog.count(*) FROM pg_catalog.pg_proc AS sibling
        WHERE sibling.pronamespace=p.pronamespace AND sibling.proname=p.proname) AS overload_count,
       p.proargnames AS arg_names, pg_catalog.pg_get_function_result(p.oid) AS return_type,
       e.security_definer AS expected_security_definer, p.prosecdef AS actual_security_definer,
       p.provolatile AS volatility, p.proconfig AS configuration,
       e.service_execute AS expected_service_execute,
       pg_catalog.has_function_privilege(pg_catalog.to_regrole('service_role')::oid,p.oid,'EXECUTE') AS service_execute,
       pg_catalog.has_function_privilege(pg_catalog.to_regrole('anon')::oid,p.oid,'EXECUTE') AS anon_execute,
       pg_catalog.has_function_privilege(pg_catalog.to_regrole('authenticated')::oid,p.oid,'EXECUTE') AS authenticated_execute,
       EXISTS (SELECT 1 FROM pg_catalog.aclexplode(coalesce(p.proacl, pg_catalog.acldefault('f',p.proowner))) AS acl
               WHERE acl.grantee=0 AND acl.privilege_type='EXECUTE') AS public_execute
FROM expected AS e LEFT JOIN pg_catalog.pg_proc AS p ON p.oid=pg_catalog.to_regprocedure(e.signature)
ORDER BY e.signature;

-- Detect partial apply or a conflicting overload even when the exact signature is absent.
SELECT n.nspname AS schema_name, p.proname, pg_catalog.pg_get_function_identity_arguments(p.oid) AS identity_arguments
FROM pg_catalog.pg_proc AS p JOIN pg_catalog.pg_namespace AS n ON n.oid=p.pronamespace
WHERE n.nspname='ulex_evaluation_private'
   OR (n.nspname='public' AND p.proname IN ('claim_practice_evaluation','touch_practice_evaluation',
       'complete_claimed_evaluation','finish_practice_evaluation','read_practice_evaluation_status','persist_claimed_practice'))
ORDER BY n.nspname,p.proname,identity_arguments;

WITH tables(relation) AS (VALUES ('public.practice_sessions'), ('public.exercise_questions'), ('public.profiles'),
                               ('ulex_evaluation_private.claims')),
roles(name) AS (VALUES ('anon'), ('authenticated'), ('service_role'))
SELECT t.relation, r.name AS api_role, c.oid IS NOT NULL AS present,
       pg_catalog.pg_get_userbyid(c.relowner) AS owner,
       c.relrowsecurity AS rls_enabled, c.relforcerowsecurity AS rls_forced,
       p.rolsuper AS superuser, p.rolbypassrls AS bypass_rls,
       pg_catalog.has_table_privilege(p.oid,c.oid,'SELECT') AS table_select,
       pg_catalog.has_table_privilege(p.oid,c.oid,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER') AS table_write,
       pg_catalog.has_any_column_privilege(p.oid,c.oid,'INSERT,UPDATE') AS column_write
FROM tables AS t CROSS JOIN roles AS r
LEFT JOIN pg_catalog.pg_class AS c ON c.oid=pg_catalog.to_regclass(t.relation)
LEFT JOIN pg_catalog.pg_roles AS p ON p.rolname=r.name
ORDER BY t.relation,r.name;

WITH roles(name) AS (VALUES ('anon'), ('authenticated'), ('service_role'))
SELECT r.name AS api_role, pg_catalog.to_regnamespace('ulex_evaluation_private') IS NOT NULL AS schema_present,
       pg_catalog.has_schema_privilege(pg_catalog.to_regrole(r.name)::oid,
         pg_catalog.to_regnamespace('ulex_evaluation_private')::oid,'USAGE,CREATE') AS private_schema_access,
       pg_catalog.has_column_privilege(pg_catalog.to_regrole(r.name)::oid,
         'public.profiles','role','UPDATE') AS profile_role_update,
       pg_catalog.has_column_privilege(pg_catalog.to_regrole(r.name)::oid,
         'public.profiles','status','UPDATE') AS profile_status_update
FROM roles AS r ORDER BY r.name;

SELECT schemaname, tablename, policyname, permissive, roles, cmd,
       pg_catalog.md5(qual) AS using_md5, pg_catalog.md5(with_check) AS with_check_md5
FROM pg_catalog.pg_policies
WHERE (schemaname='public' AND tablename IN ('practice_sessions','exercise_questions','profiles'))
   OR (schemaname='ulex_evaluation_private' AND tablename='claims')
ORDER BY schemaname,tablename,policyname;

SELECT c.conname, c.contype, c.convalidated, pg_catalog.pg_get_constraintdef(c.oid) AS definition
FROM pg_catalog.pg_constraint AS c
WHERE c.conrelid=pg_catalog.to_regclass('ulex_evaluation_private.claims')
ORDER BY c.conname;
```
