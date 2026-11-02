# Migration 012 — final deployment preflight

30 Oktober 2026 · worktree `ULex` · branch `feature/ulex-final-validation` · HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

**Verdict: prerequisite schema COMPATIBLE berdasarkan evidence operator; blocker kode lokal sudah diperbaiki. Layak untuk deployment terkontrol setelah gate operasional di bawah dipenuhi. Belum diterapkan/aktif live.** Tidak menjalankan migration, Supabase project API/SQL, restart, paid API, commit atau push. Hybrid tetap OFF.

## 1. Perbandingan evidence production dengan source

| Evidence Supabase dari operator | Kesesuaian Migration 012 |
|---|---|
| Signature, SECURITY DEFINER, owner/permission tiga RPC lama sesuai; definisi diperiksa | Wrapper tetap memakai `assert_generation_access` dan `recover_generated_practice`. Body persistence deployed dipindah dengan ALTER, bukan ditimpa salinan SQL lama |
| Private schema belum ada, SHA-256 tersedia | Sesuai prerequisite schema baru dan locator hashing |
| Persistence overload 1, dependencies 0 | Sesuai guard awal sebelum pemindahan fungsi |
| `materials.id/class_id/file_url/deletion_state` sesuai | Sesuai composite row/context check; canonical locator di-hash UTF-8 dengan SHA-256 |
| Lima Materials, seluruhnya active, locator tidak kosong | Tidak ada konflik data yang dilaporkan; migration tidak mengubah/memindahkan Materials atau Storage objects |

Perbandingan memakai konfirmasi operator, bukan klaim saya mengunduh sendiri definisi production. Tidak ada indikasi incompatibility tambahan dalam evidence yang diberikan. Default ACL/inherited roles untuk object **baru** tidak terbukti hanya dari ACL tiga RPC lama; migration sekarang memeriksa effective privileges dan abort atomik bila unsafe.

## 2. Blocker lokal yang diperbaiki

1. **Speaking completed-recovery bypass.** Guard `COMPLETED` semula langsung mengembalikan safe response dan melewati `lifecycle.before_generation()`. Red test mereproduksi superseded Speaking dikembalikan 200, serta lookup failure diabaikan. Jalur shortcut kini menjalankan pemeriksaan Student Speaking yang sama: superseded 409, lookup unavailable 502 aman, tanpa provider tambahan. Tidak mengubah layanan/prompt/scoring Speaking.
2. **Inherited default EXECUTE.** Synthetic parent role + default grants dapat memberi authenticated akses RPC baru walau direct REVOKE sudah dilakukan. Migration sekarang memeriksa lima public RPC touched: anon/authenticated harus tidak punya effective EXECUTE, service_role harus punya. Private schema USAGE/CREATE untuk ketiga role harus tidak ada. Kondisi unsafe membatalkan seluruh transaksi, bukan mencabut privilege parent role secara spekulatif. Ini defect reproduksi lokal, **bukan tuduhan ACL production operator salah**.
3. **Schema-cache cutover.** Forward dan rollback SQL kini mengirim `NOTIFY pgrst, 'reload schema'` sebelum COMMIT; signal baru efektif setelah commit sukses. Verifikasi acknowledgement/resolution tetap perlu dilakukan sebelum traffic dibuka. Mekanisme ini mengikuti [panduan Supabase](https://supabase.com/kb/troubleshooting/refresh-postgrest-schema). Keberhasilan SQL saja tidak membuktikan PostgREST sudah mengenali semua RPC baru.

## 3. Gate deployment — urutan wajib, belum dieksekusi

- [ ] Setujui **file terbaru**, termasuk tiga koreksi di atas. Simpan definisi, owner, ACL, proconfig dan hash `prosrc` persistence asli di tempat aman. Operator pelaksana harus memiliki ownership/DDL permission yang diperlukan; execute-only service key bukan pengganti migration owner.
- [ ] Freeze artefak working tree yang benar. Perubahan belum committed, sehingga deploy HEAD saja tidak cukup. Manifest delapan file Singleflight yang direview ada di `.local-tests/generation-singleflight-preflight/release-manifest.json`; itu manifest target, bukan bukti seluruh aplikasi/worker sudah loaded.
- [ ] Inventarisasi semua worker/host/preview/job yang memakai database ini. Listener lokal yang ditemukan hanya 8000/PID **20228**, tanpa reload; ini bukan bukti tidak ada caller lain. Tidak ada loaded-worker attestation baru.
- [ ] Tutup penerimaan Generation pada semua caller dan **drain request lama sampai outcome diketahui**. Schema claims yang masih kosong/belum ada bukan bukti provider idle. Jangan replay action lama yang outcome-nya belum terkonfirmasi selama cutover; reservations baru tidak melindungi panggilan legacy secara retroaktif. Bila drain/outcome tidak dapat dipastikan, **STOP deployment**.
- [ ] Dengan traffic tetap tertutup, operator menerapkan Migration 012 yang direview dalam transaksi. Jika prerequisite/ACL guard gagal, biarkan rollback transaksi; jangan menghapus guard atau mengganti privilege secara acak agar PASS. Jangan menjalankan rollback file untuk migration yang belum pernah committed.
- [ ] Verifikasi metadata/ACL/core-body preservation di bawah dan reload schema PostgREST. Private schema tidak boleh ditambahkan ke exposed Data API schemas. Periksa schema-cache acknowledgement atau OpenAPI GET melalui tooling operator yang sah, tanpa membagikan key/JWT dan tanpa menjalankan claim/touch/persist RPC sebagai smoke test.
- [ ] Load artefak reviewed ke **semua** backend worker pada maintenance window berizin. Set `GENERATION_SINGLE_FLIGHT_ENABLED=true`, `LISTENING_HYBRID_PILOT=false`. Verifikasi loaded source dan effective flags, bukan hanya disk hash/health 200. Tidak ada perubahan environment/restart pada tugas preflight ini.
- [ ] Pastikan tidak ada mixed-worker/flag/version, lalu lakukan smoke **read-only** Exercise/History yang sudah tersimpan. Jangan Generate/Evaluate/STT/TTS, menekan audio synthesis, atau membuat action test. Hasil baru/duplicate-provider live test memerlukan izin terpisah.
- [ ] Buka traffic hanya setelah seluruh gate terpenuhi. Jangan membersihkan ledger/tombstone untuk menghilangkan error atau mengaktifkan fallback lama.

### Matriks kompatibilitas operasional

| Database | Singleflight backend | Status |
|---|---|---|
| Sebelum 012 | OFF | Baseline lama berjalan; duplicate-provider risk lama masih ada |
| Sebelum 012 | ON | RPC belum tersedia: fail closed sebelum provider |
| Setelah 012 | OFF / worker lama | **DILARANG:** provider bisa dipanggil lalu persistence lama menolak |
| Setelah 012 | ON di seluruh worker | Target deployment |
| Setelah 012 | Mixed workers/flags | **DILARANG:** DB fencing tidak menghentikan HTTP provider dari kode lama |

## 4. Pemeriksaan metadata sesudah migration — SELECT-only

Jalankan bagian ini **hanya setelah migration committed**, lewat SQL Editor operator berhak. Jangan menampilkan isi claims, token, Student identity, answers, atau PDF. Simpan hash `prosrc` sebelum migration dengan query ekuivalen pada fungsi public lama; bandingkan dengan `persist_core` sesudahnya, bukan hash keseluruhan `pg_get_functiondef` yang nama/schemanya memang berubah.

```sql
SELECT n.nspname,p.oid::regprocedure,p.prosecdef,
       pg_get_userbyid(p.proowner) AS owner,p.proconfig,
       has_function_privilege('anon',p.oid,'EXECUTE') AS anon_exec,
       has_function_privilege('authenticated',p.oid,'EXECUTE') AS authenticated_exec,
       has_function_privilege('service_role',p.oid,'EXECUTE') AS service_exec,
       encode(sha256(convert_to(p.prosrc,'UTF8')),'hex') AS body_sha256
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE (n.nspname='public' AND p.proname IN
 ('assert_generation_access','recover_generated_practice','persist_generated_practice',
  'claim_practice_generation','touch_practice_generation','finish_practice_generation','persist_claimed_practice'))
 OR (n.nspname='ulex_generation_private' AND p.proname='persist_core');

SELECT r,has_schema_privilege(r,'ulex_generation_private','USAGE') AS usage,
       has_schema_privilege(r,'ulex_generation_private','CREATE') AS create_priv
FROM unnest(ARRAY['anon','authenticated','service_role']) AS roles(r);
SELECT relrowsecurity FROM pg_class
WHERE oid='ulex_generation_private.claims'::regclass;
SELECT state,provider_reserved,count(*)
FROM ulex_generation_private.claims GROUP BY state,provider_reserved;
SELECT count(*) AS total_materials,
       count(*) FILTER (WHERE deletion_state='active') AS active_materials,
       count(*) FILTER (WHERE file_url IS NULL OR btrim(file_url)='') AS blank_locators
FROM public.materials;
SELECT (SELECT count(*) FROM public.practice_sessions) AS sessions,
       (SELECT count(*) FROM public.exercise_questions) AS questions,
       (SELECT count(*) FROM public.practice_generation_actions) AS completed_actions;
```

Ekspektasi: tujuh public RPC tercantum, masing-masing sesuai signature; public backend RPC service=true dan browser=false; private core tidak directly executable oleh ketiga role; private schema USAGE/CREATE=false, claims RLS=true. Claims harus kosong sebelum traffic baru. Materials tetap **5/5 active/0 blank** bila tidak ada write lain, serta counts sessions/questions/completed-actions sesuai snapshot sebelum maintenance. Counts adalah smoke, bukan bukti byte-identical seluruh History. Hash body core harus sama dengan backup.

## 5. Rollback aman

- [ ] Tutup Generation dan drain semua worker lebih dahulu. Jangan menonaktifkan flag saja sementara database masih 012; itu dapat membayar provider lalu gagal persistence.
- [ ] Bila forward SQL gagal sebelum commit, tangani aborted transaction dengan prosedur SQL operator; jangan menjalankan rollback 012 yang mengasumsikan schema/core sudah dipindahkan.
- [ ] Bila 012 sudah committed, cek aggregate state claims. **Running/uncertain memblokir rollback**. TTL lewat tidak membuktikan provider sudah berhenti atau tidak ditagih. Investigasi/resolve oleh operator berizin; jangan otomatis reset reservation/state atau purge token/ledger.
- [ ] Setelah benar-benar aman, operator menjalankan `docs/generation-singleflight-rollback.sql`. Script menolak unresolved claims, mempertahankan ledger, memulihkan body persistence asli dan mengirim cache reload. Tidak memakai DROP CASCADE atau menghapus History/Materials.
- [ ] Bandingkan kembali body hash, owner/ACL/proconfig dengan backup, pastikan PostgREST cache cocok, lalu load semua worker dengan flag OFF sebelum membuka baseline lama. Flag ON setelah rollback akan fail closed; mixed version tetap tidak boleh dibuka.
- [ ] Sadari rollback mengembalikan vulnerability duplicate-provider baseline. Private schema/ledger sengaja tetap ada; jangan rerun 012 atau drop schema untuk memaksa reinstall. Jika diperlukan, siapkan forward migration review baru.

## 6. Exercise, History dan evidence offline

Migration tidak menulis ulang sessions/questions/actions lama, score, answers, review, Materials atau Storage locator. Codec dan atomic persistence body dipertahankan; recovery legacy completed tetap tersedia, dengan lifecycle Speaking dipulihkan. Provider models/budgets, Semantic Verifier dan Hybrid OFF tidak berubah. Uncertain provider outcome tetap terminal-safe, bukan exactly-once billing/completion guarantee.

Tes baru dijalankan serial dengan network-deny/provider mocks; PostgreSQL hanya cluster disposable:

- **Red Speaking: 2 failures → green 19 recovery/Speaking tests PASS.**
- **Inherited ACL negative → migration abort atomik**; final **37 PostgreSQL checks PASS**.
- **7 HTTP/coordinator integration tests PASS**, termasuk duplicate joint/Hybrid, multi-Student, timeout/cancellation dan ACK recovery.
- **3 rollback checks PASS**; **37 Listening/metadata/feedback compatibility tests PASS**.

Total ini tidak mencakup pemeriksaan Supabase project otomatis atau PostgREST production cache acknowledgement. Public documentation diperiksa untuk cache reload; tidak ada project endpoint yang dihubungi.

File lokal berubah pada preflight ini: `backend/app/routes/ai.py`, `supabase/migrations/012_generation_singleflight.sql`, `docs/generation-singleflight-rollback.sql`, `backend/tests/generation_singleflight_postgres.py`. Baru: `backend/tests/test_singleflight_deployment_preflight.py` dan laporan ini. File native exercise, frontend, `.env`, model settings, Git/index dan historical diagnostics tetap dipertahankan. Current worker tidak direstart.
