# Reading native PDF / GPT-5.5 — laporan implementasi offline

Tanggal: 26 Oktober 2026, Asia/Jakarta.

**Verdict: READING MVP OFFLINE COMPLETE**, untuk kontrak lima MCQ dan cakupan
offline terpilih yang dijelaskan di bawah. Belum merupakan bukti kualitas akademik
GPT-5.5 nyata, deployment Supabase, browser live atau Teacher validation.

## 1. Git sebelum pekerjaan dan Listening checkpoint

State aktual awal: `feature/listening-native-gpt55`, HEAD
`8f2109cc1031a66153a390f8a3215f4be2befc6d`, staging kosong. Ada 11 modified tracked
files dan enam file baru Listening. Seluruh 17 file cocok dengan manifest offline
terakhir sebelum dokumentasi diperbarui; tidak ditemukan perubahan source ambigu.

Bukti manual dari user dicatat: audio AI 1:18 dimainkan, lima soal dikerjakan,
submission menghasilkan 60% (3/5), penjelasan sesuai transcript, perubahan pilihan
disengaja, History aman. Agent tidak mengulang real calls tersebut. Teacher dan
kualitas TTS lintas materi tetap pending. Encoding/newline dokumentasi dinormalkan
ke UTF-8/LF tanpa mengubah perilaku source.

Satu local commit Listening dibuat dengan exact 17-file staging dan pemeriksaan
staged diff/secret patterns:

`12bdd7e93f82c4d74a230db5103d7f10ef610a9c`

`feat: complete native PDF GPT-5.5 listening exercise`

Tidak ada push, reset, stash, clean atau history rewrite. Branch baru
`feature/reading-native-gpt55` berasal langsung dari commit Listening tersebut.
HEAD tetap commit tersebut dan staging kosong; Reading belum di-commit.
Writing `0040d27be80533ad1029b5623a6c993089a35e19` dan Speaking checkpoint tetap ancestor.
Exact committed files terdapat pada lampiran.

## 2. Audit Reading dan komponen yang dipakai ulang

| Komponen | Kondisi awal | Hasil |
|---|---|---|
| Chapter/Material access, active profile, authoritative CEFR | Sudah diimplementasikan | Dipakai ulang |
| PDF text extraction dan server-selected excerpt | Perlu migrasi pada active Generation | Diganti native PDF |
| Generic model/Chat generator | Perlu migrasi | Reading role-specific GPT-5.5 Responses |
| Lima MCQ dan trusted keys | Sudah diimplementasikan | Dipertahankan |
| Semantic public explanations/evidence contract | Sudah diimplementasikan | Dipakai ulang, termasuk batas/status per tipe |
| ReadingWorkspace dan CSS responsif | Sudah diimplementasikan | Dipakai ulang tanpa redesign |
| Selection, Next/Previous, one-submit, same-action recovery | Sudah diimplementasikan | Dipakai ulang dan diuji |
| Deterministic objective scoring | Sudah diimplementasikan | Dipertahankan |
| Transactional generation RPC / conditional completion | Sudah diimplementasikan | Dipakai ulang |
| Canonical native PDF/task/result binding | Belum tersedia | Diimplementasikan |
| Saved passage/task pada Result dan History | Perlu integrasi native | Diimplementasikan melalui proyeksi yang sama |
| Real model/PDF accuracy, deployed schema/RLS, Teacher | Pending live | Tidak dijalankan |

Modul Reading legacy tetap tersedia untuk kontrak/helper historis dan test library.
Jalur HTTP Generation aktif tidak kembali ke selector/extractor lama.

## 3. Native PDF dan konfigurasi model

Backend mengotorisasi material dan membaca CEFR dari profile sebelum mengambil
canonical PDF melalui Storage privat. Existing locator dikonversi ke object path;
tidak ada public Storage URL yang di-fetch. Signature, ekstensi, batas 20 MiB,
byte count dan SHA-256 memakai native PDF helper yang sudah tersedia.

Generator dan verifier menerima byte PDF identik sebagai `input_file.file_data`
data URI melalui `/responses`. SDK existing 1.57.4 memakai generic typed POST;
tidak ada dependency upgrade. Actual SDK MockTransport memeriksa wire JSON,
strict JSON schema, `store=false`, reasoning low dan output parsing.

Role settings `READING_GENERATION_MODEL`, `READING_VERIFIER_MODEL`, dan
`READING_EVALUATION_MODEL` default/wajib `gpt-5.5`. `OPENAI_MODEL` tidak memilih
role Reading. Override tidak kompatibel gagal tertutup; tidak ada model fallback.
Evaluation role tersedia untuk konfigurasi eksplisit, tetapi tidak dipanggil oleh
MCQ MVP. Tidak ditambahkan open-ended response yang membutuhkan semantic grading.

Kontrak diperiksa terhadap official documentation:
[file inputs](https://developers.openai.com/api/docs/guides/file-inputs),
[structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs),
dan [GPT-5.5](https://developers.openai.com/api/docs/models/gpt-5.5).
Dokumentasi/model request yang valid tidak membuktikan akses akun live.

Active Generation tidak memanggil local extraction atau source-window selection.
AST checks dan test yang menjadikan extractor sebagai forbidden sentinel membuktikan
jalur ini secara offline. Pypdf hanya digunakan untuk membuat fixture PDF sintetis.
Tidak ada silent text fallback, real upload atau raw PDF/base64 logging.

## 4. CEFR, passage, question types, grounding dan answerability

Authoritative A1–C2 memakai aturan level existing dan history difficulty band.
Prompt menyesuaikan panjang passage, vocabulary, syntax dan reasoning; tidak ada
hardcode B1, age-based difficulty atau chapter locking baru. Batas passage existing
3000 karakter dipertahankan; tidak ditambahkan word-count grading policy.

Generator diarahkan mempertahankan isi/makna passage PDF yang sudah cocok; bila
perlu, membuat instructional paraphrase yang setia. Seluruh native passage diberi
label konservatif **MODEL_PARAPHRASE**, bukan klaim direct quotation/page citation.
Fingerprint membuktikan identitas file, bukan kebenaran semantik.

Format tetap lima distinct questions Q1–Q5, empat distinct options dan satu integer
key per soal. Allowed types mengikuti level existing: detail, main idea, vocabulary,
sequence, purpose, cause/effect, inference, interpretation atau implication.
Tidak dipaksakan satu soal untuk setiap kategori; konten menentukan distribusi.

Verifier independen menerima PDF yang sama dan candidate passage/questions.
Ia memeriksa source support, passage accuracy, actual visible answerability,
unique keys/distractors, clarity, CEFR, Reading suitability, duplicate meaning dan
pedagogical explanations. Semua flags harus benar dan verdict SUPPORTED; setiap
question ID dan boolean diverifikasi. UNSUPPORTED/UNCERTAIN/malformed/missing verdict
atau evidence yang hanya ada dalam PDF privat ditolak sebelum persistence.

Evidence wajib exact substring passage yang terlihat Student. Public explanations
dan option assessments memakai `semantic_review_contract`, termasuk sole-supported
key, status matrix, bounded concise explanations dan server-calculated passage
offset/hash. Predicate tekstual tambahan migration 008 diperiksa sebelum RPC.
Tidak ada fabricated Student quotation atau private chain-of-thought yang ditampilkan.
Synthetic accepted verdict bukan bukti model akan selalu benar.

## 5. Evaluation, persistence dan keamanan

Private envelope `ULEX_READING_NATIVE_V1:` disimpan dalam instruction di protected
generation action. Envelope mengikat owner, classroom, chapter, material, action,
CEFR, PDF fingerprint/size, objective, visible passage, questions/keys dan reviews.
Existing RPC menyimpan plain visible passage dan semantic metadata dalam schema 008.
Tidak diperlukan migration baru; tidak ada migration dijalankan.

Public Generation projection menghapus envelope/kunci/explanations privat dan
mengirim passage, opsi, instruksi serta paraphrase label. Recovery menggunakan
canonical saved response dan memeriksa identity yang sama.

Evaluation tetap deterministic comparison terhadap trusted server-side keys dengan
formula existing lima soal. Benar/salah dan zero score dipertahankan; tidak ada GPT
call untuk membandingkan opsi dan tidak ada rubric Writing/Speaking baru.

Native evaluation memeriksa canonical action, owner/session/material/class/chapter,
CEFR, passage, seluruh question/key/metadata. Result binding mengikat task hash,
actual validated selections, projected review hash dan score. Conditional update
`score IS NULL` mencegah completed overwrite; duplicate/different submissions dan
lost-ACK ditangani tanpa regrade/provider call. Corrupt/missing/native-to-Listening
snapshot atau binding ditolak; existing score tidak ditulis ulang.

Historical Reading tanpa native envelope tetap memakai objective review lama;
tidak diberikan provenance native secara retroaktif. Listening snapshot prefix
tidak boleh diperlakukan sebagai Reading. Dedicated Writing/Speaking/Listening,
STT/TTS dan pilot authorization source tidak diubah.

## 6. Student UI, Result dan History

Existing ReadingWorkspace tetap menampilkan passage utuh, numbering, empat opsi,
Next/Previous, preserved selections, disabled incomplete submit dan accessible
focus/scroll regions. CSS responsive desktop/container/mobile tetap sama.
Paraphrase label ditambahkan tanpa redesign.

Submit guard mencegah dispatch duplikat. Failure tetap mempertahankan passage dan
pilihan untuk retry; same-action remount menggunakan recovery yang sudah tersedia.
Hanya task yang dipulihkan, tidak ada janji autosave unsubmitted choices pada full
browser refresh di luar lifecycle existing.

Result dan owner History GET memproyeksikan saved score/review/context yang sama.
Passage/objective/CEFR tersimpan tampil melalui komponen bersama, diikuti answer
review, correct/incorrect explanation, evidence, strengths/priorities dan next
learning goal. Tidak ada provider call pada GET dan tidak ada TTS/STT pada Reading.

## 7. Verifikasi offline dan batas cakupan

| Check | Hasil |
|---|---|
| Selected backend regression | **307 tests PASS**, real network attempts **0** |
| Native Reading ASGI/SDK tests | **16 methods**, beberapa matrix/all-level subtests, PASS dalam suite tersebut |
| Frontend Reading/wire/layout + tiga skill regression | **232 tests PASS**, 12 files |
| Connected offline E2E | Actual ASGI→SDK MockTransport→mock Storage/DB→conditional result→History; public fixtures direplay pada React/router dan authenticated API helper tests |
| Writing/Speaking/Listening native flows | PASS dalam selected regression |
| TypeScript noEmit / production build | PASS; bundle-size warning existing tetap informasional |
| Python compilation / UTF-8 / secret-pattern / diff whitespace | PASS |

Cakupan meliputi same PDF bytes, A1–C2, flexible question types, hidden-source
rejection, schema/verdict/option failures, provider timeout/refusal/incomplete
output, per-request call accounting, owner isolation, class/chapter/key/passage
tampering, zero score, duplicate/lost-ACK, saved binding, historical records,
privacy, UI navigation/errors/recovery dan Reading tanpa audio.

Parent serta subprocess legacy selector test memakai synthetic settings dan real
HTTP/socket denial. Windows asyncio socketpair diizinkan hanya untuk pembentukan
local socketpair. Test diagnostics diarahkan ke artefak baru; frontend preload
menolak real fetch/HTTP serta melindungi output historis.

Eksplorasi awal suite lebih luas menemukan fixture HTTP lama yang masih meminta
jalur extraction/Chat dan budget lama tiga calls. Request tak termock diblokir
sebelum jaringan, bukan diteruskan ke layanan nyata. Final selected suite secara
eksplisit menggantikan delapan method HTTP legacy tersebut dengan native ASGI tests,
dan tidak mengambil 13 method dari class yang hanya ter-import oleh module lain.
Test library legacy yang masih relevan tetap dijalankan. Daftar tepat terdapat
pada external `reading-test-selection.json`; test files historis tidak diubah.
**Tidak ada klaim full unfiltered repository test suite PASS.** Jika runner lama
tetap dipakai untuk discovery keseluruhan, fixture HTTP yang superseded perlu
dimigrasikan/ditandai terpisah pada tahap pemeliharaan suite.

## 8. Budgets, preservation, runtime dan langkah berikutnya

Reading Generation+verifier: maksimum **4 provider calls per request** (dua attempts,
masing-masing maksimal generator+verifier), SDK retries **0**. Transport terminal
failure tidak di-retry; schema/verdict rejection hanya memakai bounded attempt
berikutnya. MCQ Evaluation/History GET: **0 provider calls**. Tidak ada model fallback,
cross-Student generation reuse atau cost dashboard. Tidak ada klaim exactly-once
provider dispatch lintas worker. Semua live budget memerlukan izin terpisah.

Fresh hash comparison PASS: 484 historical diagnostics, 25 historical ledgers dan
encrypted backup identik. Tidak ada preexisting file hilang. Dedicated service
bytes Writing/Speaking/Listening serta TTS/pilot routes tetap sama. Perubahan shared
hanya integrasi Reading; Listening checkpoint dan legitimate unrelated work aman.

Tidak ada real OpenAI, Supabase/Storage access, DB write/migration, paid pilot,
deployment, push atau service restart oleh agent. Observasi OS terakhir tidak
menemukan listener pada 8000/8443 atau proses ULex terkait; layanan tidak dinyalakan.
Tidak ada fresh active-worker attestation. Native Reading belum dibuktikan live.

Minimum next step: user review perubahan Reading, kemudian otorisasi aktivasi local
server/fresh attestation serta bounded real Reading pilot secara terpisah. Periksa
effective roles, deployed schema/RLS, actual passage quality dan Result/History,
lalu Teacher academic validation lintas materi. Reading commit menunggu user review.

**STOP — implementasi dan verifikasi offline; Reading belum di-commit.**

## 9. Exact file manifests

Semua jalur di lampiran relatif terhadap `D:/daniel/Semester 7/Skripsi 2/ULex`.

### Listening: exact 17 committed files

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

### Reading: exact 14 uncommitted files

```text
backend/app/core/config.py
backend/app/routes/ai.py
backend/app/routes/evaluate.py
backend/app/services/reading_native.py
backend/tests/test_reading_native_pdf.py
docs/reading-native-gpt55.md
frontend/src/components/ReadingSavedContext.tsx
frontend/src/components/ResultExperience.tsx
frontend/src/lib/backend.ts
frontend/src/pages/student/Exercise.tsx
frontend/src/pages/student/PracticeDetail.tsx
frontend/tests/reading-native-fixtures.json
frontend/tests/reading-native-wire.test.tsx
frontend/tests/reading-native.test.tsx
```
