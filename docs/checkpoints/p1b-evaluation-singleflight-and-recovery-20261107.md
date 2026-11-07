# ULex P1B — Evaluation singleflight dan recovery

Checkpoint lokal pada `feature/exercise-feedback-improvement`, dengan parent `e7ded71230f08dec08fc4096574c032ae466114f` (P1A). Seluruh delapan checkpoint Writing, Speaking, Reading dan Listening menjadi ancestor. Migration 014 berstatus **DRAFT / NOT DEPLOYED**. Bukti checkpoint berasal dari pengujian offline.

## Masalah dan perbaikan

Sebelum P1B, dua request Writing atau Speaking dapat menjalankan provider secara paralel sebelum salah satunya memenangkan CAS penyimpanan. Kehilangan acknowledgement juga dapat mendorong retry saat hasil atau biaya request sebelumnya belum diketahui.

Koordinator PostgreSQL menyimpan claim per session dengan token internal, fence monotonik, lease 120 detik dan heartbeat 30 detik. Kedua POST produktif memakai P1A untuk memeriksa Student aktif dan owner. Claim, touch sebelum setiap dispatch dan completion memeriksa konteks otoritatif. Score, feedback, review dan sidecar masuk dalam satu transaksi bersama status completed. Reading dan Listening tetap memakai grading deterministik.

Writing dan Speaking menampilkan BUSY, UNCERTAIN, COMPLETED, RETRY_REQUIRED dan AVAILABLE dalam alur Exercise. Check Status memakai GET tanpa panggilan provider. Respons BUSY memakai `Retry-After` yang diekspos pada origin CORS existing, dengan fallback lima detik. Retry memerlukan tindakan Student dan tiket yang diterbitkan server, dikonsumsi atomik, serta terikat session dan owner. Jika penyimpanan belum pasti, tidak ada POST otomatis. Result dan History membaca hasil yang tersimpan. Draft Writing tetap tersedia di tab yang sama selama recovery. Completed, logout dan pergantian akun membersihkan draft yang relevan. Tiket retry, receipt dan transcript Speaking tidak disimpan di penyimpanan tab.

Speaking resume mengirim UUID receipt yang dipasangkan dengan transcript yang telah dikonfirmasi. Backend memeriksa receipt yang sama terhadap saved transcript dan meneruskannya ke jalur Evaluation biasa. Claim dan dispatch mengikat receipt serta hash transcript. Completion juga memeriksa lifecycle. Receipt lama ditolak dengan HTTP 409 sebelum dispatch. Receipt yang berubah setelah dispatch tetap mencegah commit atau panggilan verifier berikutnya.

## Bukti pengujian offline

| Pemeriksaan | Hasil |
| --- | --- |
| Frontend penuh | 1.530 PASS, 5 FAIL, 0 SKIP, 81 file. Kelima ID dan kategori kegagalan cocok dengan snapshot parent. Dua merupakan pin source Final Stabilization dan tiga ekspektasi feedback Writing lama. Enam kegagalan yang ditemukan pada tahap UI P1B sudah terselesaikan. |
| Backend luas, pilihan suite P1A yang sama | 467 PASS, 26 FAIL baseline, 4 SKIP, 497 total. ID PASS, FAIL dan SKIP dibandingkan dengan runner luas P1A. Empat kegagalan tambahan pada putaran pertama berasal dari fixture Writing SDK tanpa mock RPC. Fixture kini memeriksa urutan claim, touch per panggilan dan complete atau finish. |
| Backend terarah | 124 PASS, 3 FAIL preservation, 0 SKIP. Ketiga ID preservation juga gagal pada snapshot parent. Penyebabnya pin inventory, pin file di luar cakupan S1, serta pin atau perbandingan source bersama dari fase lama. Pin dan tes tetap berlaku. |
| P1A dan Generation | 99/99 request otorisasi dan 696 skenario CEFR × skill. Matriks otorisasi cocok dengan Tahap 1 P1B. |
| PostgreSQL/ASGI | 34 kelompok PASS pada PostgreSQL 18.3 disposable. Dua kasus tambahan PASS untuk acknowledgement claim yang hilang, termasuk kedaluwarsa tanpa reservasi, takeover ke fence 2 dan penolakan touch/finish dari fence lama. Guard migration juga lulus pada cluster tambahan. Kedua cluster diverifikasi dan dihentikan. |
| Tipe, build dan browser | TypeScript noEmit, Vite build, Chrome desktop 1280 px dan mobile 390 px PASS. Browser memakai data sintetis, jaringan eksternal diblokir, dan build memberi peringatan ukuran chunk. |

Dua worker Writing menghasilkan satu pipeline evaluator dan satu commit. Dua worker Speaking menghasilkan satu evaluator, satu verifier dan satu commit. Contender BUSY dan tab dengan receipt stale tidak memanggil provider. Sesi Student yang berbeda berjalan independen. Tes juga mencakup pergantian owner, role, task dan receipt, lease yang kedaluwarsa, cancellation, kehilangan acknowledgement sebelum dispatch serta sesudah commit, dan hasil yang dibaca kembali tanpa evaluasi baru.

Provider tetap GPT-5.5 dengan SDK retries nol pada jalur yang diuji. Writing tetap maksimal dua attempt dengan 8.000 completion tokens per attempt. Speaking tetap maksimal dua pasangan dengan 4.000 completion tokens evaluator dan 1.600 verifier. Claim dan fence menjaga satu pipeline berotorisasi dan satu hasil durable. Tagihan exactly-once tidak dapat dijamin ketika panggilan upstream sudah diizinkan lalu responsnya hilang atau saat operator mengizinkan retry eksplisit setelah rekonsiliasi.

Bukti audit tersimpan pada folder ignored `.local-tests/p1b-checkpoint-review-20261107/`. Pemeriksaan hash mencakup Migration 012/013, konfigurasi lokal, diagnostics lama dan 394 artefak lama.

## Gate aktivasi dan rollback

Migration 014 menambah tabel klaim di schema private, RLS dan RPC dengan `SECURITY DEFINER` serta `search_path` kosong. RPC runtime diberikan pada `service_role` dengan pemeriksaan effective ACL. Rekonsiliasi hanya untuk operator database dan memerlukan fence yang diharapkan, lease yang sudah berakhir serta konfirmasi worker lama telah didrain. DDL berjalan transaksional dan memerlukan opt-in eksplisit, prerequisite schema dan signature Migration 012. Migration 013 di luar perubahan.

PostgreSQL 17 lokal tidak memiliki `share/postgres.bki`, sehingga integrasi memakai PostgreSQL 18.3. Parity PostgreSQL 17 dan PostgREST production belum diverifikasi. Sebelum aktivasi, verifikasi versi, prerequisite, ACL efektif, schema exposure, dan fungsi RPC pada schema cache. Pertahankan schema ledger private di luar Data API.

Urutan aktivasi yang memerlukan persetujuan terpisah adalah menutup ingress Evaluation produktif, mendrain seluruh worker lama, memeriksa reservasi aktif, menerapkan SQL yang telah direview, memverifikasi schema cache, lalu mengaktifkan backend dan frontend yang memakai kontrak receipt yang sama. Buka ingress setelah smoke yang diizinkan. Worker lama dapat melewati reservasi dan frontend lama masih mengirim resume tanpa body.

Untuk rollback, tutup ingress produktif dan drain worker terlebih dahulu. Pertahankan ledger serta hasil Evaluation yang sudah tersimpan. Jalur baca Result/History tetap dapat dipakai. Rekonsiliasi reservasi yang tidak pasti setelah lease berakhir dan operator mengonfirmasi drain. Penghapusan schema, ledger atau hasil bukan bagian rollback aplikasi.

## File checkpoint

```text
backend/app/core/safe_errors.py
backend/app/main.py
backend/app/routes/evaluate.py
backend/app/routes/speaking_pending.py
backend/app/services/evaluation_singleflight.py
backend/app/services/openai_service.py
backend/app/services/speaking_semantics.py
backend/app/services/speaking_state.py
backend/app/services/writing_ai_first.py
backend/tests/evaluation_singleflight_test_support.py
backend/tests/speaking_native_test_support.py
backend/tests/test_speaking_pending.py
backend/tests/test_speaking_s1.py
backend/tests/test_speaking_structured_routes.py
backend/tests/test_writing_ai_first.py
backend/tests/test_writing_saved_review.py
docs/checkpoints/p1b-evaluation-singleflight-and-recovery-20261107.md
frontend/src/components/EvaluationStatusNotice.tsx
frontend/src/components/PracticeLeaveGuard.tsx
frontend/src/context/AppContext.tsx
frontend/src/lib/backend.ts
frontend/src/lib/errors.ts
frontend/src/lib/evaluation-status.ts
frontend/src/lib/speaking-pending.ts
frontend/src/pages/student/Exercise.tsx
frontend/tests/auth-routes.test.tsx
frontend/tests/evaluation-status-ui.test.tsx
frontend/tests/four-skill-reliability.test.tsx
frontend/tests/generalization-lifecycle.test.tsx
frontend/tests/practice-leave.test.tsx
frontend/tests/speaking-pending-api.test.tsx
frontend/tests/speaking-s1.test.tsx
frontend/tests/writing-targeted-repair.test.tsx
frontend/tests/writing-v3-retry.test.tsx
supabase/migrations/014_evaluation_singleflight.sql
```
