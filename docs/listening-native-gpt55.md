# Listening MVP native PDF / GPT-5.5 — laporan offline

Tanggal: 26 Oktober 2026 (Asia/Jakarta).

Pembaruan bukti manual dari user sebelum checkpoint Listening: audio AI 1:18 berhasil diputar, lima soal dikerjakan dan di-submit, hasil 60% (3/5), penjelasan sesuai transcript, perubahan pilihan sebelum submit disengaja, serta History dikonfirmasi aman. Agent tidak mengulang real calls tersebut. Kualitas lintas materi dan Teacher academic validation tetap pending.

**Verdict: LISTENING MVP OFFLINE COMPLETE.** Live GPT/TTS, akurasi audio nyata,
validasi akademik lintas materi dan Teacher validation tetap pending. Tidak ada
klaim kualitas suara atau kemampuan semantik model dari verdict sintetis.

## Git dan checkpoint Speaking

Sebelum tugas: branch `feature/speaking-completion`, HEAD
`0040d27be80533ad1029b5623a6c993089a35e19`, staging kosong. Ada 48 tracked
modifications dan 14 file Speaking baru yang dipilih untuk commit; banyak
artefak historis/untracked lain tetap dipertahankan di luar staging.

Satu local commit dibuat setelah pemeriksaan manifest dan staged diff:
`8f2109cc1031a66153a390f8a3215f4be2befc6d` —
`feat: complete native PDF GPT-5.5 speaking exercise`.
62 file tercantum lengkap pada lampiran; tidak ada credential, runtime log,
diagnostics, ledger, backup, PDF/audio privat atau artefak Codex eksternal.
Satu blank line EOF existing pada test Speaking dipertahankan. Tidak ada push.

Branch baru `feature/listening-native-gpt55` berasal tepat dari commit itu.
HEAD tetap commit Speaking tersebut; perubahan Listening belum di-stage/commit.
Writing checkpoint tetap ancestor. Tidak ada reset, clean, stash atau rewrite.

Manual Speaking Generation/Recording dan Evaluation 78%, koreksi relevan serta
History aman adalah bukti manual yang dilaporkan user. Tugas ini tidak mengulang
operasi tersebut. Pronunciation dan acoustic fluency tidak dinilai; Teacher dan
academic robustness tetap menunggu Final Testing.

## Audit dan pemakaian ulang

| Komponen existing | Klasifikasi awal | Hasil tugas |
|---|---|---|
| Student Chapter/Material/CEFR dan auth | IMPLEMENTED AND VERIFIED secara offline | Dipakai ulang |
| Listening Generation dari ekstraksi teks PDF lokal | IMPLEMENTED BUT REQUIRES MIGRATION | Active HTTP path diganti native PDF |
| Generator/verifier Listening memakai model generik | IMPLEMENTED BUT REQUIRES MIGRATION | Role settings khusus GPT-5.5 |
| Script selector/verifier legacy | IMPLEMENTED AND VERIFIED untuk kontrak lama | Tetap tersedia; bukan active native generator |
| TTS narrator/dialogue, voices, bounded retry/concurrency | IMPLEMENTED AND VERIFIED secara offline | Dipakai ulang |
| MP3 framing, decode/resample/encode, MIME/length/duration | IMPLEMENTED AND VERIFIED secara offline | Dipakai ulang dan diuji lagi |
| Script/question/audio receipt binding native | INCOMPLETE | Diimplementasikan |
| Lima MCQ, grading objektif, conditional completion | IMPLEMENTED AND VERIFIED secara offline | Dipakai ulang dengan native binding checks |
| Playback/play/pause/replay | IMPLEMENTED AND VERIFIED secara offline | Error playback kini menutup submission |
| Native task/explanations pada Result/History | INCOMPLETE | Proyeksi dan renderer terhubung |
| Browser live, GPT-5.5, TTS, Supabase deployment | PENDING LIVE VERIFICATION | Tidak dijalankan |

Tidak ditemukan proposal lengkap di repository. Perbandingan terhadap dokumen
proposal penuh tetap pending. Reading tidak dikembangkan; shared renderer hanya
ditambah cabang native Listening dan perilaku existing diuji melalui regression.

## Native PDF, model dan verifier

Backend mengotorisasi material serta membaca CEFR authoritative sebelum mengambil
PDF dari Storage privat. Helper native existing memvalidasi signature `%PDF-`,
ekstensi dan batas 20 MiB. Tidak ada public Storage download, upload model file,
atau fallback ke ekstraksi lesson text pada active Listening HTTP path.

SDK 1.57.4 memakai generic `client.post('/responses', ...)` yang sudah tersedia.
`input_file.file_data` membawa byte PDF sebagai data URI, disertai strict JSON
schema, `store=false`, reasoning low dan explicit output limit. Actual SDK
MockTransport membuktikan generator dan verifier menerima byte PDF identik.
Test melarang pemanggilan extractor lokal; pypdf hanya membuat fixture sintetis.

Kontrak mengikuti [official file inputs](https://developers.openai.com/api/docs/guides/file-inputs)
dan [GPT-5.5](https://developers.openai.com/api/docs/models/gpt-5.5).
Kecocokan request offline tidak membuktikan akses model pada akun nyata.

Role settings: `LISTENING_GENERATION_MODEL`, `LISTENING_VERIFIER_MODEL`,
`LISTENING_EVALUATION_MODEL`, semuanya default dan wajib `gpt-5.5`.
`OPENAI_MODEL` tidak memilih role ini; override tidak kompatibel gagal tertutup,
tanpa model fallback. Evaluation AI belum dipanggil karena format MVP berupa MCQ
objektif. Open-ended semantic answers tidak ditambahkan diam-diam dan belum didukung.

Generator menghasilkan objective, script, lima question IDs, empat opsi per
question, key, exact script evidence, penjelasan key dan tiap opsi. A1–C2 memakai
blueprint existing lima tipe pertanyaan, aturan bahasa CEFR dan difficulty band
existing. Instruksi ke model/TTS membawa level; tidak ada hardcode B1 atau aturan
berdasarkan usia. Durasi audio tetap dibatasi pipeline existing maksimum 300 detik.

Verifier menerima PDF yang sama dan candidate final secara independen. Ia wajib
menyetujui factual support, script, CEFR, tiap key, penjelasan opsi, distractor,
ambiguity dan answerability dari script yang benar-benar dikirim ke TTS.
Semua flags harus boolean benar, IDs tepat dan verdict SUPPORTED. UNSUPPORTED,
UNCERTAIN, malformed output atau hidden-PDF-only evidence tidak boleh persist.
Hash hanya membuktikan identity; semantic entailment tetap penilaian model.

## Persistence, audio dan keamanan

Snapshot `ULEX_LISTENING_NATIVE_V1:` disimpan dalam `exercise_questions.reading_passage`
yang sudah privat/service-only pada schema existing. Isinya owner/material/action,
level, PDF fingerprint/size, objective, final script, questions/keys/explanations.
Existing transaction RPC tetap menyimpan lima questions dan safe action response.
Response Student tidak memuat transcript, private envelope, key atau explanations
sebelum submission. Tidak perlu migration baru; tidak ada migration live dijalankan.

POST audio mengotorisasi active user dan session owner, memeriksa lima rows,
canonical action/safe response dan script binding sebelum provider. Dedicated
TTS existing default `gpt-4o-mini-tts` tetap digunakan; GPT-5.5 bukan speech endpoint.
Model, voice, MP3 dan instructions sesuai
[official TTS documentation](https://developers.openai.com/api/docs/guides/text-to-speech).
Legacy `tts-1`/`tts-1-hd` hanya kompatibel bila dipilih eksplisit dengan delivery
yang valid; tidak ada automatic fallback. Effective live overrides belum diperiksa.

Narration memakai paling banyak enam contiguous chunks; dialogue sampai 24 turns.
Chunk gaps harus whitespace sehingga kata tidak hilang. Script labels dialogue
tidak dibacakan. Payload TTS dari script final diuji melalui actual SDK mock dan
codec MP3, termasuk receipt setelah render sukses. Ini tidak membuktikan exact
waveform/text fidelity atau pengucapan model nyata.

Audio hanya di memory/private Blob URL, tidak di public Storage. Receipt dalam
session answers mengikat session/owner, task/script hash, hash dan byte count
audio yang berhasil divalidasi. Tidak ada receipt pada render gagal. Evaluasi
native menolak receipt hilang/palsu, task berubah atau downgrade ke plain script.
Audio POST tidak dapat menimpa completed result; History GET tidak menghasilkan audio.
User dapat meminta review audio melalui tindakan POST eksplisit setelah completion.
Remount dapat melakukan rendering ulang; tidak ada klaim exactly-once TTS global.

UI menyembunyikan transcript sebelum submission, menyediakan play/pause/replay
tanpa limit baru, loading/error dan AI voice disclosure. Audio gagal atau media
playback error menonaktifkan submit. Blob URL dibersihkan saat navigasi; respons
audio review yang terlambat setelah unmount tidak ditahan.

Evaluasi membandingkan selections lengkap terhadap trusted keys secara
deterministik dengan bobot existing 1/5 per soal. Zero score dipertahankan.
Ownership, canonical action, question identity, CEFR dan audio receipt diperiksa.
Conditional update `score IS NULL` mencegah overwrite; duplikasi dan lost-ACK
memulihkan submission sama tanpa provider/regrade. Tidak ada rubric Writing atau
Speaking yang dipakai untuk Listening.

Fresh Result, recovered POST dan owner History GET memproyeksikan snapshot tersimpan
yang sama. Kunci, transcript, evidence dan penjelasan baru tersedia setelah selesai.
Result dan History memakai presentation yang sama, termasuk task objective/CEFR,
score, focus, strengths/priorities, next practice goal, option explanations dan
optional transcript/review audio. Tidak ada provider call pada GET.

## Budget operasi — belum menjadi otorisasi live

| Operasi | Ceiling | Retry/control |
|---|---:|---|
| Native Generation + PDF verifier | 4 GPT calls | Dua candidate attempts, masing-masing maksimal generator+verifier; SDK retry 0 |
| MCQ Evaluation dan History GET | 0 GPT calls | Deterministik dari saved binding |
| Narration TTS | 7 speech calls | Maksimal 6 chunks + satu retry READ_TIMEOUT global existing |
| Dialogue TTS | 25 speech calls | Maksimal 24 turns + satu retry READ_TIMEOUT global existing; concurrency 2 |

Ceiling Generation native berbeda dari legacy text path. Budget live tersebut
memerlukan persetujuan terpisah sebelum pilot. TTS timeout operasi existing 180
detik, per-call 60 detik; cache dapat mengurangi dispatch tetapi bukan jaminan.
Guard eksternal, historical pins, budgets Writing/Speaking dan ledgers tidak diedit.
Pins lama tidak dipromosikan menjadi otorisasi Listening baru.

## Verifikasi offline

- Backend: **136 tests PASS**, termasuk focused native tests, audio/parser/codec,
  TTS concurrency/retry/segment reuse dan native Writing/Speaking E2E.
- Sesudah pembaruan diagnostics, focused native tests dijalankan ulang.
- Frontend: **208 tests PASS**, 9 files, tanpa failure; mencakup Exercise submission,
  playback/replay/error/cleanup, Result/History, Writing dan Speaking regression.
- Connected offline: real ASGI + SDK MockTransport + mocked Supabase/Storage,
  disertai satu alur real TTS SDK mock→MP3 codec→receipt→completion→History.
  Public response fixture dari ASGI kemudian dipakai React router tests.
  Ini bukan browser-to-live-server E2E atau layanan eksternal nyata.
- TypeScript noEmit, production build, Python in-memory compilation, diff whitespace
  check dan secret-pattern scan PASS. Build warning chunk >500 kB tetap informasional;
  tidak dilakukan polishing atau pemecahan bundle dalam tugas ini.
- Python runner memakai synthetic settings tanpa membaca repository `.env`, menolak
  real HTTP/socket eksternal dan mengalihkan diagnostics ke artefak baru. Windows
  asyncio socketpair lokal diizinkan hanya dalam scope pembentukan socketpair.
  Real network attempts pada backend tests **0**.
- Frontend preload menolak real fetch/HTTP dan melindungi output historis. Initial
  sandbox Vitest EPERM pada temp-cache rename diselesaikan dengan offline execution
  di luar sandbox, tanpa mengubah aplikasi atau mematikan proteksi jaringan test.

Tidak ada real OpenAI, TTS, STT, Supabase SELECT/Storage access, DB write/RPC,
pilot ledger atau deployment yang dilakukan agent pada tugas ini.

## Preservation dan runtime

Hash comparison terhadap fresh baseline sebelum commit membuktikan 484 historical
diagnostics, 25 historical ledgers dan encrypted backup identik. Tidak ada file
preexisting yang hilang; semua perbedaan repository berada pada daftar Listening
yang disetujui. Dedicated Writing/Speaking service bytes dan Speaking pilot endpoints
tetap identik. Unrelated untracked artifacts tidak di-stage atau dihapus.

Observasi OS terakhir: listener backend `127.0.0.1:8000`, PID **27836**;
Vite `0.0.0.0:8443`, PID **1900**. Command backend existing menggunakan `--reload`.
Ini berbeda dari laporan chat sebelumnya. Agent tidak start/stop/restart server
dalam tugas ini. Server autoreload/HMR existing dapat bereaksi pada perubahan
source; tidak ada fresh attestation atas worker aktual atau klaim runtime pins
masih cocok. Tidak ada application HTTP smoke/live calls pada tugas ini.

Langkah minimum berikutnya: review perubahan Listening ini dan otorisasi aktivasi
runtime terkontrol secara terpisah, dengan fresh source attestation/model/audio
settings dan schema/RLS deployment verification. Baru setelah itu bounded live
GPT/TTS/Supabase/browser pilot dan Teacher validation dapat dipertimbangkan.
Reading tetap tahap sesudah Listening; Listening belum di-commit.

**STOP — offline implementation and verification only.**

## Exact file manifests

Daftar di bawah diambil dari commit Speaking dan manifest perubahan Listening;
seluruh jalur relatif terhadap project ULex.

### Speaking — 62 exact committed files

```text
backend/app/core/config.py
backend/app/main.py
backend/app/routes/ai.py
backend/app/routes/evaluate.py
backend/app/routes/speaking_pending.py
backend/app/routes/speaking_pilot.py
backend/app/services/speaking_feedback.py
backend/app/services/speaking_models.py
backend/app/services/speaking_pdf.py
backend/app/services/speaking_pilot.py
backend/app/services/speaking_saved_review.py
backend/app/services/speaking_semantics.py
backend/app/services/speaking_source.py
backend/app/services/speaking_state.py
backend/app/services/speaking_stt.py
backend/app/services/speaking_task.py
backend/tests/speaking_native_legacy_test_support.py
backend/tests/speaking_native_preservation.json
backend/tests/speaking_native_preservation_support.py
backend/tests/speaking_native_test_support.py
backend/tests/speaking_normal_flow_test_support.py
backend/tests/speaking_phase3_test_support.py
backend/tests/speaking_pilot_preservation.json
backend/tests/speaking_pilot_preservation_support.py
backend/tests/test_phase16_security.py
backend/tests/test_speaking_evidence_authority.py
backend/tests/test_speaking_feedback_contract.py
backend/tests/test_speaking_feedback_schema.py
backend/tests/test_speaking_feedback_verdict_diagnostics.py
backend/tests/test_speaking_feedback_verifier.py
backend/tests/test_speaking_invented_error.py
backend/tests/test_speaking_lifecycle.py
backend/tests/test_speaking_native_pdf.py
backend/tests/test_speaking_native_preservation.py
backend/tests/test_speaking_phase1_generation.py
backend/tests/test_speaking_phase3_repair.py
backend/tests/test_speaking_pilot_authorization.py
backend/tests/test_speaking_repeat.py
backend/tests/test_speaking_runtime_identity.py
backend/tests/test_speaking_s1.py
backend/tests/test_speaking_s2.py
backend/tests/test_speaking_s3.py
backend/tests/test_speaking_s5_diagnostics.py
backend/tests/test_speaking_score_calibration.py
backend/tests/test_speaking_score_contract.py
backend/tests/test_speaking_transcript_faithfulness.py
backend/tests/test_speaking_verifier_hardening.py
backend/tests/test_speaking_windows.py
backend/tests/writing_answerability_preservation_support.py
backend/tests/writing_generalization_preservation_support.py
backend/tests/writing_saved_review_preservation_support.py
backend/tests/writing_v3_test_support.py
docs/speaking-native-pdf.md
frontend/src/components/SpeakingSavedResult.tsx
frontend/src/lib/backend.ts
frontend/src/lib/speaking-review.ts
frontend/src/pages/student/Exercise.tsx
frontend/tests/dynamic-result.test.tsx
frontend/tests/final-stabilization.test.tsx
frontend/tests/phase16f2-review.test.tsx
frontend/tests/speaking-s4.test.tsx
frontend/tests/speaking-visible-context.test.tsx
```

### Listening — exact uncommitted source/tests/documentation

```text
backend/app/core/config.py
backend/app/routes/ai.py
backend/app/routes/evaluate.py
backend/app/routes/tts.py
backend/app/services/listening_native.py
backend/tests/test_listening_native_pdf.py
docs/listening-native-gpt55.md
frontend/src/components/LearningReview.tsx
frontend/src/components/ListeningSavedContext.tsx
frontend/src/components/ResultExperience.tsx
frontend/src/lib/backend.ts
frontend/src/lib/resultExperience.ts
frontend/src/lib/review.ts
frontend/src/pages/student/Exercise.tsx
frontend/src/pages/student/PracticeDetail.tsx
frontend/tests/listening-native-fixtures.json
frontend/tests/listening-native.test.tsx
```
