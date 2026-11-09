# ULex — Bootstrap database kosong untuk ulex-staging

Acuan `69d271c9a97aa26ef039c62b93ee4ed6e05ae2af` pada `feature/exercise-feedback-improvement`. Operator melaporkan proyek `ulex-staging` di Singapore masih kosong dan Healthy. Identitas, schema, grants, dan konfigurasi hosted belum diverifikasi. Paket ini berstatus **review offline**. Eksekusi remote memerlukan persetujuan tersendiri.

## Artefak dan prasyarat

- Gunakan file asli di [migrations](../supabase/migrations) untuk 001–012, menurut urutan di bawah. Cocokkan [manifest review](staging-bootstrap-manifest.tsv) dengan file yang akan digunakan. Hash dihitung dari teks UTF-8 dengan line ending LF. Manifest mencakup 001–013 historis, renderer 013, dan containment. Fase 014–016 serta proposal isolasi sesi, Reject dan registrasi memerlukan manifest dan persetujuan sendiri. Gunakan [preflight staging](staging-preflight.md) untuk katalog, grants, agregat, dan pin rutin SQL. Simpan hash dan jumlah tanpa baris data.
- [Renderer 013](proposals/staging-bootstrap-013.py) membaca source historis dengan SHA-256 yang dipin. Ia mengganti tepat satu origin, menolak origin existing, dan menambah guard disposable. Mode `--fixture` memakai origin sintetis. Mode `--project-ref <ref-staging-terverifikasi>` membuat salinan **NONDEPLOYABLE** untuk review origin hosted. Output berupa teks UTF-8 dan tidak membuka koneksi. Setelah persetujuan terpisah, buat salinan eksekusi yang terikat ke project ref yang disetujui dan catat hashnya. Pertahankan source 013 dan guard paket review.
- [Containment dan ACL bootstrap](proposals/staging-bootstrap-access.review.sql) juga **NONDEPLOYABLE**. Dipasang setelah 002 dan sebelum 003 dalam rehearsal. Ia menutup direct browser DML registrasi dan Storage untuk dua bucket, mempertahankan antrean baca Admin, dan memberi grants server yang dibutuhkan source. Nama policy tidak cocok dengan pola cleanup 003. Tombol Reject yang melakukan PATCH langsung tetap tertutup pada fase ini. Approval 013 tetap memakai RPC yang memeriksa Admin. Proposal security registrasi yang lebih luas, termasuk mekanisme Reject dan pembukaan intake, menunggu review terpisah.
- Proyek hosted menyediakan `auth.users`, `auth.uid()`, `storage.objects`, `storage.buckets`, `storage.foldername(text)`, role `anon`, `authenticated` dan `service_role`. Metadata 013 memerlukan `auth.users.email`, `raw_user_meta_data` dan `storage.objects.metadata`. Pastikan role pelaksana berwenang membaca metadata, membuat policy, dan mengelola grant yang disebut. Periksa privileges aktual dan inherited grants. Role browser tidak boleh mewarisi owner, superuser, BYPASSRLS atau service role.
- Rehearsal PostgreSQL memakai stand-in schema dan role managed. Tidak ada Auth server, Storage API atau bytes PDF, Edge gateway, PostgREST cache, SMTP, maupun issuer JWT hosted di fixture. PG17.6 lokal dan hasil SQL hanya menjadi bukti database offline.

## Pemeriksaan target sebelum eksekusi

1. Buka Dashboard proyek baru. Cocokkan **nama `ulex-staging`, organisasi, region Singapore dan project ref** dengan manifest operator. Untuk koneksi eksternal, cocokkan host dan project ref melalui panel Connect staging sebelum memakai credential staging. Nama database seperti `postgres` tidak mengidentifikasi proyek. Jangan salin origin, credential, dump, Auth users, bucket objects, transcript, atau hasil latihan dari proyek existing.
2. Konfirmasi **Data API OFF**, auto-exposure OFF, signup publik tertutup, dan tidak ada ULex Edge Function aktif. Cek Storage policy secara terpisah karena sakelar Data API tidak menutup Storage. Pada koneksi staging read-only yang telah diotorisasi, jalankan C1/C2 dan cek namespace/object berikut. Jika objek ULex sudah ada, hentikan bootstrap kosong dan inventaris fase yang sebenarnya.

   ```sql
   SELECT to_regclass('auth.users') IS NOT NULL AS managed_auth,
          to_regprocedure('auth.uid()') IS NOT NULL AS auth_identity,
          to_regclass('storage.buckets') IS NOT NULL AS managed_buckets,
          to_regclass('storage.objects') IS NOT NULL AS managed_objects,
          to_regprocedure('storage.foldername(text)') IS NOT NULL AS storage_path_helper,
          NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname IN (
              'profiles','cefr_levels','classes','class_students','chapters','class_chapters','materials',
              'registrations','registration_provisioning','practice_sessions','exercise_questions',
              'practice_generation_actions','level_recommendations')
          ) AND NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_namespace
            WHERE nspname IN ('ulex_chapter_private','ulex_generation_private',
              'ulex_evaluation_private','ulex_approval_private')
          ) AS ulex_not_installed;
   ```

3. Di database kosong, verifikasi versi/locale melalui C1, role/default ACL, event trigger, dan objek managed. Pertahankan **Automatically enable RLS** jika aktif. RLS otomatis tidak mencabut grants atau membuat policy ULex. Periksa **Automatically expose new tables and functions** secara terpisah. Simulasi offline memakai event trigger yang hanya mengaktifkan RLS pada tabel `public`. Trigger hosted yang memasang FORCE RLS, mengubah ACL, atau berlaku pada schema berbeda memerlukan review. [Supabase Event Triggers](https://supabase.com/docs/guides/database/postgres/event-triggers) · [Supabase Data API security](https://supabase.com/docs/guides/api/securing-your-api)

   ```sql
   SELECT evtname, evtevent, evtenabled, evttags, evtfoid::regprocedure AS routine
   FROM pg_catalog.pg_event_trigger ORDER BY evtname;

   SELECT pg_get_userbyid(d.defaclrole) AS creator, n.nspname AS schema_name,
          d.defaclobjtype, CASE WHEN a.grantee = 0 THEN 'PUBLIC'
                            ELSE pg_get_userbyid(a.grantee) END AS grantee,
          a.privilege_type, a.is_grantable
   FROM pg_catalog.pg_default_acl d
   LEFT JOIN pg_catalog.pg_namespace n ON n.oid = d.defaclnamespace
   CROSS JOIN LATERAL aclexplode(d.defaclacl) a
   WHERE d.defaclnamespace = 0 OR n.nspname IN ('public','storage')
   ORDER BY 1, 2, 3, 4, 5;
   ```

4. Setelah bootstrap, jalankan C1–C11 dan blok agregat yang memenuhi C2 untuk memastikan tabel, RPC, RLS, ACL, dan pin benar-benar terpasang. Cek policy Storage dan exposure Data API lewat bukti konfigurasi serta smoke test terotorisasi. Perbedaan dari PostgreSQL 17.6 UTF-8 lokal, owner managed, dan default privileges perlu review. Berhenti jika project ref, managed schemas, privilege untuk memasang policy, atau kebersihan Storage tidak terbukti.

## Urutan bootstrap setelah persetujuan

| Fase | Eksekusi pada proyek staging yang sudah dicocokkan | Kriteria lulus |
| --- | --- | --- |
| 0 | Dashboard → Storage. Buat `materials` private dengan PDF hingga 20 MiB, dan `payment-proofs` private dengan JPEG/PNG/WebP hingga 5 MiB. Biarkan kosong. Periksa tidak ada policy Storage browser bawaan yang membuka dua bucket. Pertahankan Data API OFF. | Dua bucket private tersedia. Hosted Storage policy dan ownership sudah diperiksa. Tidak ada objek atau data ULex dari proyek asal. |
| 1 | Jalankan **001** lalu **002**. Untuk file tanpa transaksi eksplisit, bungkus setiap file dalam satu transaksi dan hentikan pada error. | Tabel inti, constraint, enam level CEFR, dan RLS dasar ada. Data API tetap OFF karena 002 mengizinkan direct INSERT registrasi. |
| 2 | Jalankan **salinan containment yang disetujui**, lalu **003** dan **004** secara berurutan. Bungkus 003 dalam satu transaksi. Periksa baseline policy Storage terlebih dahulu karena cleanup 003 memakai pola nama lama. | Guard registrasi dan kedua guard Storage masih terpasang setelah 003/004. Efek browser INSERT/UPDATE/DELETE pada registrasi dan upload/move/delete proof tertutup, termasuk grant kolom dan role turunan. Backend/Edge role tetap bisa mengakses objek yang diperlukan. |
| 3 | Jalankan **005 → 006 → 007**. Setelah 007, tambahkan grant server khusus `GRANT UPDATE (deletion_state) ON public.materials TO service_role` setelah review ACL. | RPC rekomendasi dan provisioning 005, ledger Generation 006, dan cleanup Material 007 terpasang. Grant tambahan dibutuhkan karena kolom tersebut belum ada saat containment dijalankan. |
| 4 | Jalankan **008 → 009 → 010 → 011 → 012**. | CHECK review Reading tervalidasi. Class/Chapter dan FK sesuai. RPC Generation 012 cocok dengan pin fase 012, role browser tidak dapat menjalankan RPC server atau melihat claim maupun answer key. |
| 5 | Jalankan **013 varian staging yang sudah disetujui**. Cocokkan origin persis dengan konfigurasi backend/Edge staging dan ulangi verifikasi dua rutin 005, owner, ACL, serta akses metadata Storage. | Origin staging terpasang, 013 tetap menolak locator asing, dan approval tanpa Class melalui RPC mempertahankan nonce, status pembayaran dan isolasi akun. |
| 6 | Jalankan ulang **C1–C11** dan agregat yang relevan. Periksa seluruh akses melalui tabel, kolom, view, RPC, Storage, ownership, RLS dan schema exposure. | Tidak ada rute langsung yang dapat melewati gate. Jangan buka Data API untuk alur pengguna sebelum isolasi hasil latihan dan kebijakan akses target dinyatakan aman. |

**Fase lanjutan terpisah.** 014 memerlukan 012 dan review opt-in. 015 memerlukan fingerprint asli 012 dan harus diperiksa sebelum 016 membungkus RPC tersebut. Urutan yang diuji tetap **012 → 014 → 015 → 016**. Jangan gunakan discovery otomatis untuk memasang 014 atau kandidat lain. 015, 016, isolasi sesi, dan proposal registrasi tetap **NONDEPLOYABLE**. Intake publik tetap OFF meskipun containment awal lulus.

**Gate untuk membuka Data API.** Perbaikan draft isolasi sesi berada dalam review keamanan terpisah. Guard memeriksa SELECT dan BYPASSRLS untuk `service_role` serta UPDATE efektif pada delapan kolom runtime. Migration 012/014 menulis melalui owner RPC SECURITY DEFINER. FORCE RLS pada tabel sesi atau perubahan owner perlu review agar operasi definer tidak terputus. Pertahankan Data API OFF sampai draft isolasi yang disetujui dan grants/owner target lulus verifikasi.

**Approve dan Reject.** Approval tetap melalui RPC 013 dengan nonce dan pemeriksaan Admin. Reject via PATCH langsung tetap tertutup, termasuk untuk Admin. Proposal terpisah menyiapkan `reject_registration(p_registration_id uuid, p_reason text)`. RPC memeriksa Admin aktif dari sesi, mengunci registrasi dan hanya mengubah Pending tanpa jurnal provisioning. Pengulangan dengan alasan yang sama aman, termasuk setelah respons hilang. Jika provisioning sudah dimulai, kode `23514` dengan detail `REGISTRATION_RECONCILIATION_REQUIRED` mempertahankan kontrak pesan UI. Setelah proposal disetujui dan terpasang, `RegistrationDetail.tsx` perlu mengganti PATCH dengan `supabase.rpc("reject_registration", { p_registration_id: registration.id, p_reason: rejectReason.trim() || null })`, membatasi alasan hingga 500 karakter dan memeriksa status respons. Jangan aktifkan tombol sebelum UI dan RPC yang disetujui tersedia. Proposal Reject tidak mengirim email, mengubah pembayaran atau menghapus bukti.

## Auth, Edge Functions dan konfigurasi aplikasi

1. **Auth staging.** Atur Site URL, redirect `/accept-invite` dan `/reset-password`, dan provider yang disetujui. Buat akun sintetis baru melalui Auth setelah diotorisasi. Gunakan UUID Auth staging yang sama pada `public.profiles`. Seed minimum berisi satu Admin, satu Teacher, dua Student pada scope berbeda, Class/Chapter sintetis dan fixture hasil. Unggah PDF/proof sintetis saja melalui jalur Storage staging yang disetujui. Gunakan inbox uji bila pengiriman email memang bagian pengujian.
2. **Konfigurasi dan akses.** Buat build frontend dengan `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` dan `VITE_BACKEND_URL` staging. Proses backend terpisah memakai `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, dan allowlist CORS staging. Cocokkan project ref sebelum start. Deep diagnostics OFF, `LISTENING_NEW_GENERATION_DISABLED=true`, `LISTENING_HYBRID_PILOT=false`. Singleflight ON hanya setelah RPC 012 dipastikan tersedia. Jangan masukkan OpenAI key untuk smoke test. Ingress Generation, Evaluation, Speaking Start New, STT dan TTS tetap tertutup sampai scope terkait diotorisasi.
3. **Edge Functions.** Setelah review deployment tersendiri, gunakan source `approve-registration` dan `create-teacher` beserta `_shared`. Cocokkan Auth/JWT gateway, `SITE_URL`, dan project-scoped `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` yang digunakan source. Validasi Admin aktif dalam handler tetap wajib. `submit-registration` dapat ditahan dari deployment. Jika nanti dipasang, `REGISTRATION_INTAKE_ENABLED` tetap false sampai kontrol abuse dan idempotency lulus.
4. **Smoke staging berizin.** Mulai dari katalog, build/worker attestation, dan cache. Uji Auth serta akses silang role melalui akun sintetis. Periksa signed URL PDF/proof dan denial direct REST/Storage secara terpisah. Pengujian tulis, undangan, deploy, dan refresh cache memerlukan izin tersendiri. Fixture lokal belum membuktikan transport hosted.

## Stop dan recovery

- **FAIL/BLOCKED** jika target salah, baseline berbeda, satu transaksi gagal, grant berlebih tersisa, policy hilang, atau RPC/pin meleset. Pertahankan Data API, intake dan ingress tulis tertutup. Catat fase terakhir yang committed, error yang sudah disanitasi, serta hash file. Query katalog menentukan apakah commit sebenarnya terjadi jika acknowledgement hilang.
- Rollback transaksi fase yang belum committed. Jangan menjalankan ulang migration non-idempoten atau mereset schema Auth/Storage. Untuk tahap yang committed, buat perbaikan sempit atau mulai dari staging disposable baru setelah izin operator. Pertahankan ledger, fences dan snapshot ketika fixture sudah dibuat. Proyek existing tidak masuk prosedur recovery.
- **PASS offline** berarti kontrak yang sama berhasil pada database disposable. **UNVERIFIED** berarti izin atau bukti target belum tersedia. **PASS target** membutuhkan hasil katalog dan pengujian hosted yang sesuai. Paket ini tidak mengubah status review kandidat menjadi izin eksekusi.

## Bukti rehearsal

**68 pemeriksaan PASS offline** pada PostgreSQL 17.6 Windows, UTF-8, libc `en_US.UTF-8`, dari cluster baru yang identitas dan listener loopback-nya diverifikasi. Lulus urutan 001–013 dengan origin sintetis, simulasi automatic RLS, penolakan akses langsung ke registrasi dan Storage, serta approval tanpa Class dengan nonce Auth sintetis. Rehearsal fase terpisah 014–016 memeriksa fingerprint dan atribut RPC. Draft isolasi menerima grant kolom efektif yang diwarisi dan menolak hak tulis yang kurang, akses browser ke jawaban mentah, `SET ROLE` ke BYPASSRLS, serta FORCE RLS yang tidak diharapkan. Sesi Writing sintetis tersimpan melalui 012, selesai melalui 014, dan tetap terbaca sebagai ringkasan oleh owner. Pada dua koneksi lokal, Reject menunggu lock Approval lalu menolak karena jurnal provisioning sudah ada. Panggilan provider berjumlah nol.

Paket siap untuk pemeriksaan awal target secara read-only setelah izin terpisah. Project ref staging yang sebenarnya belum dipakai untuk merender 013. Grants hosted, transport Auth/Storage, JWT gateway, SMTP, cache, dan hasil staging tetap UNVERIFIED.
