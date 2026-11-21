# Evaluation feedback — skill dan hasil nyata

Project utama ULex, branch feature/ulex-final-validation.
Baseline HEAD: ceeba248281322495c5318028dbf82e21cc87255.
Status: OFFLINE VERIFIED; loaded worker/live retest belum diverifikasi.
Tidak ada OpenAI/Supabase live, migration, restart, commit, merge atau push.

## Akar masalah dan perubahan

| Skill/boundary | Asal fields dan defect | Perbaikan |
|---|---|---|
| Reading/Listening | routes/evaluate.py _score_objective membuat seluruh feedback deterministik. correct_count >0 langsung menghasilkan Good comprehension.; improvements selalu gabungan passage/audio. Bukan hasil model atau Semantic Verifier. score_breakdown hanya comprehension, dihitung dari key tersimpan. | Helper outcome-aware: hanya akui soal yang benar, sebut soal terlewat dan strategi sesuai tipe pada task kanonik. Reading hanya passage/evidence. Skor/formula/breakdown tidak berubah. |
| Saved objective records | GET Review dan recovery POST mengembalikan template lama yang tersimpan. Frontend punya analisis outcome sendiri, sehingga tampilannya bisa berbeda dari field backend lama. | Proyeksi baca mengganti HANYA dua template lama yang persis diketahui. Gunakan outcome yang sudah diverifikasi dan harus cocok dengan skor. Tidak menulis ulang database; record lain tetap. Bila outcome tidak tersedia/tidak cocok, tidak membuat klaim per soal. |
| Listening UI | questionFeedback menambahkan replay hanya karena ada transcript; ListeningSavedContext tidak memeriksa audio_review_available sebelum menawarkan tombol. | Replay bergantung capability native yang valid. Transcript tanpa audio cukup ditinjau sebagai teks; tidak menawarkan prepare/replay jika flag false. Render/membuka History tidak membuat audio. |
| Reading UI fallback | Ketika review tidak tersedia, improvements/feedback lama bisa mengandung instruksi audio. | Saring template yang dikenal salah konteks dan media Listening pada Reading. Feedback historis lain yang aman tetap dibaca; strengths historis yang tampil diberi label Saved feedback. Jangan menebak kelemahan dari skor saja. |
| Writing UI v3 lama | What went well mengambil evidence_from_student_answer sebagai kutipan telanjang, termasuk fragment yang dipakai untuk issue/correction; bukan penjelasan pencapaian. | Tampilkan what_was_good dengan nama criterion, hanya untuk criterion tanpa issue dan memenuhi existing ambang presentasi60. Tidak mengubah score/rubric atau menafsir ulang correction. v4/v5 tetap memakai proyeksi masing-masing. |
| Speaking | speaking_feedback.evaluate menghasilkan fields model; parser dan Semantic Verifier memeriksa transcript/criteria/claims. Overall dihitung dari empat criteria; speaking_saved_review memastikan binding. Tidak ditemukan penggunaan helper Reading/Listening. | Dipertahankan, diuji low/medium/high dan verifier negatif; tidak menambah template atau mengklaim pronunciation/acoustic fluency. |
| Writing backend | Native v5 writing_ai_first.fields memproyeksikan strength/guidance dari setiap criterion tervalidasi; total/breakdown server dari rubric. Versi sebelumnya lewat saved_fields/projection sesuai versi. | Dipertahankan dan diuji low/medium/high. Tidak mengubah assessment criteria, bobot atau judgment model. |

Semua inferensi question type backend berasal task yang terikat. Tipe legacy yang
tidak diketahui tidak ditebak dari wording. Guidance adalah strategi latihan,
bukan klaim tentang proses pikir/alasan Student memilih distractor.
Tidak menyimpulkan mastery CEFR dari lima jawaban; level/task binding tetap.
Feedback sederhana untuk C2 tidak menurunkan standar assessment C2.

## Contoh 20% — satu jawaban benar

Sebelum:
- strengths: Good comprehension.
- improvements: Review the passage or replay the audio and focus on the question details.

Sesudah, fixture Reading C2:
- feedback: Reading: 1 of 5 correct in this practice. Review Questions 2, 3, 4, 5 next.
- strengths: You answered Question 1 correctly.
- improvements misalnya: Question 2 (Main idea): Read the relevant passage again
  and compare the evidence with each option. Consider the whole context rather
  than one supporting detail.
- Tipe lain mendapat strategi Vocabulary/Purpose/Implication sesuai soal yang
  salah, bukan kelemahan yang ditebak.
- Listening dapat menyarankan replay audio DAN transcript hanya ketika fitur
  tersebut tersedia. Legacy tanpa audio memakai transcript jika ada, atau
  saran untuk latihan Listening berikutnya jika tidak ada context tersimpan.
- 0%: tidak ada performance strength yang direkayasa.
- 100%: tidak ada fabricated improvement; UI menyebut Next practice.

Writing/Speaking: feedback tetap berisi observation, issue yang terbukti,
evidence dan guidance criterion aktual. Overall rendah tidak otomatis menghapus
keberhasilan criterion tertentu. Skor tinggi tidak memaksa pujian tanpa evidence.

## Pengujian

- Reproduksi backend sebelum patch: seluruh12 subkasus Reading/Listening
  (0,20,40,60,80,100) menunjukkan masalah template.
- Reproduksi frontend awal:11 dari22 kasus baru gagal.
- Akhir:127 tes backend PASS;124 tes frontend pada7 file PASS.
- TypeScript noEmit PASS; Vite build PASS. Existing warning ukuran bundle tetap.
- Native Reading/Listening diuji melalui ASGI + SDK MockTransport; key/skor tetap,
  GET Review dan retry submission sama dengan fresh response, tidak ada duplicate
  completion atau reassessment provider.
- Record yang memuat template lama diuji GET dan recovery: proyeksi benar,
  row fixture byte/value-equivalent, jumlah writes tidak bertambah.
- Helper legacy diuji tanpa type, tanpa audio, dengan/tanpa transcript dan tanpa
  outcome terverifikasi. Tidak mengarang kategori, keberhasilan atau kelemahan.
- Speaking:20/60/90 pada empat criterion yang sama; exact Student evidence,
  parser/verifier negatives dan native evaluation/saved bindings tetap.
- Writing:weak sekitar28, developing60 dan strong85 pada fixture rubric aktual;
  fields strength/guidance/breakdown berasal review tervalidasi. NO_ISSUE,
  issue nullability, performance basis dan stored review tetap.
- Frontend:12 kombinasi Reading/Listening, capability audio true/false,
  legacy Result/History, v3 issue quote, Speaking/Writing20/60/90,
  identity isolation dan passive rendering tidak memanggil fetch/audio.
- Satu test freeze-hash Speaking historis gagal pada config.py yang SUDAH berbeda
  dari baseline historis sebelum tugas ini; config tidak diubah. Tidak mengubah
  test/artefak historis itu. Preservation tugas ini memakai hash awal yang aktual.
- Dua assertion lama pada writing-saved-review-binding mengharapkan raw Writing
  content97% tampil pada Reading/Listening70%. Keduanya juga gagal sebelum patch
  (source baseline dimuat hanya melalui plugin uji). Assertion dikoreksi agar
  criterion salah skill tidak dipresentasikan sebagai breakdown comprehension.
- Test audio lama sekarang menyatakan capability tersedia secara eksplisit;
  keberadaan transcript saja bukan izin/dukungan replay.
- Runner menolak transport HTTP nyata. Diagnostics Generation/Evaluation/media/
  lifecycle/transport diarahkan ke .local-tests/evaluation-feedback sejak awal.
  Tidak mengubah historical diagnostics atau ledger pada tugas ini.

## File berubah

Source:
1. backend/app/routes/evaluate.py
2. backend/app/services/objective_feedback.py (baru)
3. frontend/src/lib/resultExperience.ts
4. frontend/src/components/ResultExperience.tsx
5. frontend/src/components/LearningReview.tsx
6. frontend/src/components/ListeningSavedContext.tsx

Tests:
7. backend/tests/test_evaluation_feedback_context.py (baru)
8. frontend/tests/evaluation-feedback-context.test.tsx (baru)
9. frontend/tests/phase16f2-review.test.tsx
10. frontend/tests/writing-saved-review-binding.test.tsx

Documentation:
11. docs/evaluation-feedback-context.md (laporan ini, baru)

Evidence ignored: .local-tests/evaluation-feedback/before.json,
backend-before-confirmed.log, frontend-before.log, backend-final.log,
frontend-final.log, regression-result.json, typescript-final.log,
build-final.log, examples.json dan verification.json.

## Database, preservasi dan batas bukti

Tidak memerlukan migration. Tetap memakai fields practice_sessions yang sama,
existing review envelopes dan hash/binding. Tidak ada backfill atau perubahan
history/session lama. Proyeksi baca hanya mengganti template objektif lama pada
response; underlying row tetap. Skor, key, CEFR, rubric, Semantic Verifier,
Generation yang baru diperbaiki, Dynamic Chapters/Admin/UML, progress dan logo
dipertahankan terhadap baseline awal tugas ini. HEAD/index tetap.

Tidak restart server. Kode backend baru perlu dimuat oleh worker sebelum pengujian
runtime; hal itu tidak dilakukan otomatis. Setelah startup yang diotorisasi,
operator dapat membuka hasil Reading20% lama dari History melalui GET untuk
memeriksa proyeksi tanpa Generation/Evaluation baru.

Residual: correctness feedback subjektif Speaking/Writing tetap bergantung
judgment model dan verifier yang tersedia, bukan terbukti sempurna oleh mocks.
Tidak melakukan live GPT, live grading, TTS/STT atau query database. Sesi legacy
yang outcome-nya hilang tidak dapat diberi diagnosis spesifik secara jujur.
Jika audio gagal dipersiapkan walaupun capability tersedia, UI tetap menampilkan
error existing dan score/transcript, bukan membuat klaim audio sukses.
