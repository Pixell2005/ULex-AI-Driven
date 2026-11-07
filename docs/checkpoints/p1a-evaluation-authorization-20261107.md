# Checkpoint P1A — Otorisasi Evaluation dan audio sesi

P1A membatasi POST Evaluation dan POST TTS per sesi kepada Student aktif pemilik sesi. Pengecualian Admin pada helper lama pernah memungkinkan write skor lintas owner, proyeksi context atau sidecar, dan sintesis audio. Helper lama, GET Review, serta TTS generik tetap tersedia dengan kontrak sebelumnya.

Backend mengambil identitas minimum sesi sebelum guard. Role dan status berasal dari profil server. Lookup detail, filter CAS dan pemulihan hasil mengikat ID sesi ke ID aktor terautentikasi. Readback dengan owner berbeda berhenti sebelum proyeksi. Binding receipt dan transcript, lifecycle Speaking, serta filter penyimpanan yang sudah ada tetap berlaku.

## Bukti offline

- Matriks ASGI yang sama mencakup 99 request. Seluruh 32 hasil owner cocok dengan baseline. Seluruh 67 request lain berakhir 403 tanpa provider, percobaan write atau perubahan row. Kontrol tambahan menguji Student inactive serta Admin dan Teacher yang ID-nya cocok dengan owner fixture.
- Tiga write skor Admin dan satu panggilan evaluator tiruan hilang dari reproduksi pending. Pemulihan lintas owner berhenti sebelum proyeksi. Kasus TTS Admin pending dan completed menghasilkan nol sintesis dan nol write, tanpa MP3.
- Enam tes P1A lulus. Kasus perubahan owner sebelum lookup, CAS, dan readback memakai database tiruan. Dua event loop menguji request Admin saat CAS owner berlangsung. Recovery owner dengan jawaban sama tetap memakai hasil tersimpan.
- Suite backend sebelumnya diulang dengan 467 PASS, 26 FAIL historis unik dengan ID dan traceback identik, serta 4 SKIP yang memerlukan PostgreSQL disposable. Dengan enam tes P1A yang terpisah, totalnya 473 PASS dari 503 tes. Matriks Generation 696 skenario merupakan bagian dari suite backend, dengan provider tiruan.
- Frontend lulus 433 tes pada 26 file, termasuk kompatibilitas saved Result dan History serta navigasi evidence tanpa TTS tambahan. TypeScript `--noEmit` dan build Vite lulus pada salinan terisolasi dengan konfigurasi sintetis. Vite memberi peringatan ukuran chunk.

Tes baru di `test_evaluation_owner_authorization`

- `OwnerAuthorizationTests.test_evaluation_denies_before_reading_answers_or_questions`
- `OwnerAuthorizationTests.test_session_audio_denies_before_script_synthesis_or_receipt`
- `OwnerAuthorizationTests.test_owner_change_before_detail_lookup_cannot_reach_evaluation`
- `OwnerAuthorizationTests.test_recovery_checks_readback_owner_before_projection`
- `OwnerRaceTests.test_owner_change_before_cas_and_lost_ack_cannot_return_other_owner_result`
- `OwnerRaceTests.test_second_event_loop_cannot_submit_as_admin_while_owner_writes`

## Batas verifikasi

Parent checkpoint adalah `e07c0eb1f84465d6e7cc4b84dc8017a195533600`. Perubahan source terbatas pada dua guard authorization, dua fungsi Evaluation, handler audio per sesi dan guard Speaking. Perubahan tes mencakup enam tes di atas dan satu fixture lookup TTS. Generation, grading, validator V1–V5, model, retry, provider budget, Registration, dan Approval berada di luar perubahan.

Status profil diperiksa saat request. Revokasi setelah provider mulai tidak membatalkan biaya yang telah timbul. TTS completed menggunakan snapshot sesi yang diotorisasi sebelum sintesis. Biaya ganda dari dua request owner sah tetap menjadi scope P1B. Bukti ini berasal dari pengujian offline dan belum mencakup runtime atau RLS production.
