# Generation singleflight lintas worker — implementasi lokal

30 Oktober 2026 · `feature/ulex-final-validation` · HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

**IMPLEMENTED OFFLINE; BELUM AKTIF LIVE.** Perlu review/persetujuan Migration 012 dan rollout seluruh worker. `GENERATION_SINGLE_FLIGHT_ENABLED=False` dan Hybrid tetap OFF. Tidak menghubungi Supabase/OpenAI live, restart, commit atau push.

## Masalah dan solusi

Temuan acceptance dikonfirmasi di source: route melakukan authorized action recovery sebelum Generation, tetapi advisory lock lama baru berlaku ketika `persist_generated_practice` dijalankan. Dua worker dapat melihat action belum selesai lalu sama-sama membayar provider. Lock Speaking process-local dan promise frontend tidak menyelesaikan race lintas worker.

Solusi: **claim PostgreSQL persisten + lease 120 detik + token acak backend + fencing counter**, sebelum history/download/Generation. Transaksi RPC pendek memakai advisory lock action yang sama dan row locking; tidak menahan koneksi/transaksi selama GPT berjalan. Identity berasal dari JWT terverifikasi dan CEFR profile, bukan browser. Class, material, skill, level dan SHA-256 locator diikat ke action serta diperiksa ulang saat claim, renew, provider permission dan persistence.

Sebelum memanggil Generator, backend mencatat **irreversible provider reservation**. Ini izin write-ahead, bukan bukti provider benar-benar menerima request. Setelah reservation, action tidak pernah otomatis dialihkan kepada worker lain. Worker duplikat mendapat 409 BUSY atau recovery-required tanpa provider calls. Action berbeda, termasuk Student berbeda, tetap independen.

Fencing diperiksa di RPC persistence baru. Migration memindahkan **body persistence yang sudah deployed** ke schema private, bukan menyalin ulang SQL 008 sehingga review validation terbaru tidak tertimpa. Wrapper baru memanggil body itu dan menandai completed dalam satu transaksi. RPC lama hanya dapat mengembalikan hasil yang sudah committed; unclaimed writes ditolak. Claims disimpan sebagai UUID/context snapshots tanpa FK penghalang: tidak memblokir penghapusan unused Material, tetapi tombstone tetap mencegah reuse action setelah Material dihapus.

Schema `ulex_generation_private` tidak diberi akses browser/service-role langsung. Public coordination RPC hanya EXECUTE untuk service_role, `SECURITY DEFINER`, `search_path=''`; backend tetap memverifikasi JWT/authorization. Tidak ada token/fence dalam provider packet, respons browser atau diagnostics. UI hanya menerima kode/pesan aman yang di-allowlist, bukan exception database.

## Kegagalan dan recovery

| Keadaan | Perilaku |
|---|---|
| Duplikat ketika owner aktif | 409 `generation_in_progress`, Retry-After 10; nol provider calls pada duplikat |
| Completed / acknowledgement persistence hilang | Authorized recovery mengembalikan safe result yang sama; tidak Generate ulang |
| Cancel/failure sebelum reservation | Cleanup membuat claim available; crash tanpa cleanup dapat direclaim setelah expiry dengan fence baru |
| Worker lama mencoba lanjut setelah takeover | Token/fence lama ditolak sebelum izin provider dan sebelum persistence |
| Cancel/crash/transport timeout sesudah reservation | Terminal recovery-required; tidak auto-replay GPT pada action tersebut |
| Definitive 422 sesudah reservation | Failed terminal; retry action yang sama tidak menjalankan provider lagi |
| Heartbeat gagal / akses dicabut | Work dibatalkan dan fail closed; cleanup boleh dilakukan meski akses sudah dicabut, tetapi tidak memberi izin work/results |
| Lease expired ketika verified result owner asli selesai | Owner/token asli boleh commit setelah reauthorization; reserved action tidak pernah diambil alih worker lain |
| DB tidak tersedia / migration hilang ketika flag ON | 503 sebelum work; tidak fallback ke jalur tanpa claim |

Heartbeat setiap 20 detik, async request deadline 600 detik, cleanup best-effort maksimal await 12 detik. Cancellation suatu HTTP await tidak membatalkan transaksi DB yang terlanjur dikirim; token/state checks mengamankan race cleanup/start/persist. Blocking I/O/noncooperative code bukan jaminan hard wall-clock deadline.

**Batas jaminan:** tidak mengklaim exactly-once completion/billing pada layanan eksternal. Setelah crash di antara reservation, pengiriman HTTP dan acknowledgement, tidak ada bukti aman untuk memutuskan bahwa GPT belum dipanggil. TTL saja akan mengulang biaya. Karena itu recovery-required adalah status terminal yang jelas, bukan lock BUSY tanpa batas: periksa History atau secara eksplisit mulai action baru. Reservation yang sebenarnya belum dipakai juga bisa berakhir konservatif demikian. Tidak ada automatic Start New atau retry provider tambahan.

Provider budgets, GPT-5.5, prompts, Semantic Verifier, kualitas, lima MCQ, score, Evaluation/Result/History tetap. Empat calls adalah budget pipeline existing; claim/heartbeat adalah RPC database, bukan call OpenAI. Mekanisme ini berlaku pada route Generation semua skill, baik joint maupun Hybrid. Ini bukan quota per Student/material dan tidak mengganti kontrak pending-session Speaking untuk action berbeda.

## Bukti offline

Cluster PostgreSQL 18 baru dibuat di `.local-tests/singleflight-pg-*`, port loopback acak, menggunakan data sintetis/migrations lokal; setiap cluster dihentikan dalam `finally`. Tidak menggunakan database existing atau Supabase. Real HTTP diblokir; SDK provider memakai MockTransport. Bukti utama: `.local-tests/generation-singleflight/`; `postgres-sha256-final.log` menunjuk cluster final beserta hasil SQL, HTTP dan rollback-nya.

| Pemeriksaan final | Hasil |
|---|---:|
| PostgreSQL, koneksi/proses psql independen | **36 checks PASS** |
| ASGI + coordinator + PostgreSQL nyata + mock provider | **7 tests PASS** |
| Rollback pada database disposable | **3 checks PASS** |
| Existing matrix/saved/audio/Hybrid compatibility, guard OFF | **86 test executions PASS** |
| CEFR matrix di dalam regression | **696 scenarios / 24 kombinasi OFFLINE PASS** |
| UI errors, Result, Review, History dan feedback | **98 tests PASS** |
| TypeScript `--noEmit` | **PASS** |

SQL mencakup satu ACQUIRED/satu BUSY pada action sama, independent actions/Students, owner/CEFR/Class/locator mismatch, anon/authenticated denial, private-table/core denial, expiry/fencing, irreversible reservation, revoked access, failed transaction dan satu durable session pada concurrent commits. Body persistence sebelum/sesudah pemindahan tetap sama. Rollback menolak unresolved claims, mengembalikan body semula, dan mempertahankan claims.

ASGI membuktikan duplikat saat joint **dan** Hybrid masih in-flight tidak menambah SDK calls: total tetap 2 atau 3, bukan 4 atau 6. Different-action/multi-Student requests bisa mencapai provider secara paralel. Lost commit ACK recover tanpa biaya baru; definitive failure tidak auto-Generate lagi. Cancellation sebelum/sesudah permission, heartbeat loss, deadline dan missing RPC diuji. Ini bukan load test backend multiworker production atau bukti kualitas GPT nyata.

Perbaikan yang ditunjukkan red/green: FK claims semula memblokir unused-material deletion; sekarang dihapus tanpa menghapus action tombstone. Sanitizer awal menyembunyikan kode BUSY/terminal sebagai generic string; static allowlist sekarang mempertahankan pesan aman. Run awal fixture Teacher belum lengkap, discovery `.test.ts` tidak sesuai pola repository, dan heap TypeScript 256 MB terlalu kecil; semuanya diperbaiki pada fixture/runner, log gagal dipertahankan. Final tests serial; TypeScript memakai heap 512 MB. Tidak mengubah `.env`/dependency.

## Migration dan aktivasi yang memerlukan persetujuan

File untuk review: `supabase/migrations/012_generation_singleflight.sql`. Belum dieksekusi live. Sebelum approval deployment, operator perlu memeriksa schema/RPC deployed saat ini dan menyimpan definisi/ACL persistence asli, antara lain SELECT-only:

```sql
SELECT p.oid::regprocedure, p.prosecdef, p.proconfig, p.proacl,
       pg_get_userbyid(p.proowner), pg_get_functiondef(p.oid)
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname='public'
  AND p.proname IN ('assert_generation_access','recover_generated_practice','persist_generated_practice');
SELECT to_regnamespace('ulex_generation_private'), to_regprocedure('pg_catalog.sha256(bytea)');
SELECT d.classid::regclass,d.objid,d.deptype
FROM pg_depend d
WHERE d.refclassid='pg_proc'::regclass
  AND d.refobjid='public.persist_generated_practice(uuid,uuid,uuid,text,text,text,jsonb,text)'::regprocedure;
```

Migration aborts bila prerequisite/overload/dependency/schema version memerlukan review. Kompatibilitas deployed Migration 012 **belum diverifikasi**; tidak menganggap hasil lokal sebagai production evidence.

Urutan rollout berikutnya, setelah izin terpisah:

1. Drain **seluruh** endpoint/worker Generation; pastikan tidak ada request/provider work lama in-flight.
2. Review preflight dan deploy Migration 012 secara manual dengan backup definisi/ACL.
3. Deploy kode ini ke semua worker dan aktifkan `GENERATION_SINGLE_FLIGHT_ENABLED=true` sebelum menerima traffic. Hybrid tetap OFF kecuali ada izin lain.
4. Periksa source loaded/config/RPC privileges dan smoke yang disepakati. Tidak perlu paid probe untuk sekadar memeriksa RPC/flag.

**Mixed old/new workers tidak aman:** worker lama masih bisa memanggil GPT sebelum mencapai persistence yang kini ditolak. DB fencing tidak dapat menghentikan request eksternal dari kode yang belum di-upgrade. Jangan deploy SQL lalu membiarkan worker lama menerima traffic; jangan menonaktifkan guard setelah migration sambil menganggap fallback aman.

Rancangan rollback: `docs/generation-singleflight-rollback.sql`. Harus drain semua worker dan menyelesaikan running/uncertain claims terlebih dahulu; jangan otomatis menandai uncertain sebagai aman. Script menjaga ledger private dan memulihkan body lama, tetapi juga memulihkan vulnerability duplicate provider sebelumnya. Re-application perlu forward migration review baru; tidak drop schema/claims atau memakai CASCADE.

## Exact files dan residual risks

Diubah: `backend/app/core/config.py`, `backend/app/core/safe_errors.py`, `backend/app/core/generation_diagnostics.py`, `backend/app/routes/ai.py`, `frontend/src/lib/errors.ts`.

Baru: `backend/app/services/generation_singleflight.py`, `supabase/migrations/012_generation_singleflight.sql`, `backend/tests/generation_singleflight_postgres.py`, `backend/tests/test_generation_singleflight.py`, `frontend/tests/generation-singleflight-errors.test.tsx`, `docs/generation-singleflight-rollback.sql`, `docs/generation-singleflight.md`.

Runtime yang diperiksa: PID 20228/8000 tanpa reload; tidak diubah atau direstart, loaded-code protection belum dibuktikan/diaktifkan. Migration/core wrapper dan flag adalah blocker aktivasi, bukan pekerjaan live yang sudah selesai. Retensi action tombstones diperlukan: jangan purge sehingga action lama bisa digunakan ulang. Locator hash mendeteksi perubahan locator, bukan versi Storage bytes di key yang sama; existing canonical PDF fingerprint tetap berlaku. DB/service availability dan aggregate RPC overhead perlu dipantau setelah rollout.

Tidak mengubah native Generation/Verifier/model/scoring services, migration lama, atau pekerjaan exercise lain. Final preservation: hanya lima file existing yang tercantum di atas berubah, **1.313 diagnostics byte-identical**, HEAD/index tetap, seluruh cluster test berhenti. Seluruh pekerjaan uncommitted sebelumnya dipertahankan. Tidak ada claim bahwa risiko duplikasi sudah hilang pada server lama yang masih berjalan.
