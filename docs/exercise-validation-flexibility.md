# Exercise validation — perbaikan terukur, offline

29 Oktober 2026. Project utama ULex, branch feature/ulex-final-validation.
Baseline HEAD: ceeba248281322495c5318028dbf82e21cc87255.
Tidak ada restart, commit, perubahan .env/model, provider live atau Supabase live.

## Temuan dan batas bukti

| Skill/boundary | Aturan dan evidence | Klasifikasi | Tindakan |
|---|---|---|---|
| Reading | Native validate masih memaksa overall/main, because, suggest/infer/may/likely sesudah SUPPORTED; shared review contract dan SQL 009 tidak memaksanya. Fixture plant C2 SUPPORTED ditolak sebelum patch, diterima sesudah. | PROVEN FALSE REJECTION (reproduksi sintetis); konsisten dengan reason historis TYPE_STYLE_GATE yang diberikan operator | Hapus TYPE_STYLE_GATE dan INFERENCE_STYLE_GATE. Status/type, satu key SUPPORTED, review/provenance tetap diperiksa. |
| Reading | Frasa 'The passage says ...; this suggests ...' membedakan fakta eksplisit dan kesimpulan, tetapi regex menolak setiap 'passage says'. | PROVEN FALSE REJECTION pada fixture sintetis, bukan bukti isi request privat | Makna dan kehati-hatian inferensi tetap tanggung jawab Semantic Verifier. |
| Reading/Listening | Kutipan identik kecuali spasi/baris ditolak sebagai absent evidence. Red/green test membuktikan representasi, bukan penambahan fakta. | PROVEN FALSE REJECTION pada fixture sintetis | Normalisasi hanya output Generator baru; temukan kembali span ASLI yang kontigu dan kirim candidate kanonik yang sama ke Verifier/persistence. |
| Reading/Listening | Evidence sungguh hilang, key salah, options ambigu/duplikat, PDF tidak mendukung atau CEFR salah. | PROVEN VALID REJECTION pada oracle sintetis; REQUIRED integrity | Tetap fail-closed. Tidak menebak kata, sinonim, angka, tanda baca, negasi atau fakta. |
| Listening | Lima tipe wajib, empat kalimat pada prompt, batas script/turn/English. Dapat membatasi source tertentu. | RISK/HYPOTHESIS; bukan penyebab historis yang terbukti | Blueprint tidak dihapus. Lima soal dan variasi skill tetap. Diagnostics allowlisted dipertahankan. |
| Speaking/Writing | Regex nomor daftar menggunakan whitespace opsional sehingga '1.5 litres ...' dianggap nomor daftar. | PROVEN FALSE REJECTION struktural (bukan pengesahan fakta 1.5 litres terhadap PDF) | Wajib whitespace setelah penanda daftar; angka desimal tidak diubah. Verifier tetap menolak kuantitas yang tidak didukung. |
| Speaking/Writing | Daftar berurutan 1., 2. atau 1), 2) berisi requirement yang sama ditolak karena markup. Server sudah memberi nomor pada display. | PROVEN formatting-only rejection pada fixture | Hapus hanya penanda lengkap 1..N sebelum rendering/Verifier; daftar campur/tidak berurutan tidak ditebak. |
| Semua skill | Generator menerima descriptor CEFR, Verifier R/L/W hanya label; Speaking descriptor ada dalam prompt Generator. | PROVEN packet asymmetry; dampak terhadap judgment historis masih HYPOTHESIS | Verifier sekarang menerima descriptor yang sama dengan Generator skill tersebut. Tidak menyamakan kompleksitas instruksi Speaking dengan kompleksitas respons C2. |
| Reading shared review | SQL/Python mensyaratkan explanation >=25 karakter, schema sebelumnya min1, prompt hanya menyebut maksimum; prompt inferensi masih meminta keyword favorit. | PROVEN contract inconsistency, bukan root cause historis yang terkonfirmasi | Schema/prompt mengiklankan batas 25 yang SUDAH berlaku; prompt inferensi meminta dukungan dan uncertainty, tanpa kata wajib. Batas dan privacy/generic guards tidak dilonggarkan. |
| Reading/Listening retry | Attempt berikutnya sebelumnya mengulang packet tanpa sebab penolakan. | PROVEN lack of feedback; bukan bukti bahwa feedback menjamin sukses | Kirim hanya code dan failed-check enums yang sudah di-allowlist ke attempt berikutnya. Tidak menyertakan raw error/candidate/verdict rationale atau menambah retry. |
| Speaking/Writing native | Mode/context enums, requirements, visible context, source fingerprint, solo recording, word policy, mandatory semantic booleans. | REQUIRED academic/integrity validation; tidak ditemukan false rejection wording lain yang terbukti | Pertahankan. Semua six-level policies tetap berbeda. |
| Legacy extraction/selection | Source/evidence IDs, offsets/hash, contiguous spans, lexical source/language filters pada jalur lama. Active native PDF tidak melewati text extraction/selector itu (fixture melarang pemanggilannya). | Provenance REQUIRED; heuristik bahasa/lexical lama RISK, bukan penyebab native historis | Tidak mengubah reader legacy atau merusak History. |
| Evaluation/feedback | Transcript/source binding, exact evidence fragments, typed correction status/nullability dan verifier, grading key deterministik. | REQUIRED integrity; broad lexical/privacy/generic filters berpotensi overmatch tetapi kebijakan/kontrak SQL tidak diubah berdasarkan dugaan | Native evaluation/review dan focused feedback tests tetap berjalan. Tidak melonggarkan penerimaan feedback/claim kualitas. |

Historical request 8ffe138e-1f54-4c65-82c1-594c639d16ba:
reason codes/tahap berasal dari operator. Tidak membaca raw private candidate.
Attempt 2 TYPE_STYLE_GATE cocok dengan predicate yang dihapus.
Attempt 1 EVIDENCE_NOT_IN_PASSAGE tetap UNKNOWN apakah benar-benar absent
atau beda whitespace; normalisasi sintetis tidak membuktikan sebab request itu.
Rejection PDF accuracy, CEFR dan Listening historis lain tidak diklaim selesai.

## Pengujian

- Sebelum patch: 5 metode reproduksi gagal (5 failed subcases +1 error;
  dua subkasus evidence R/L). Source HEAD diverifikasi dengan hash baseline lalu
  dieksekusi hanya dalam memori; file aplikasi tidak di-rollback untuk reproduksi.
- Sesudah patch: 146 tes focused PASS.
- Matrix suite: 13 metode PASS, termasuk 648 skenario ASGI/SDK mock pada
  24 kombinasi dan dua source PDF sintetis (routine dan experimental).
- Fokus native: Generation, Evaluation/review replay, History projection,
  owner/level/action/material binding, PDF bytes sama untuk kedua role,
  model gpt-5.5, SDK retries0 dan budget <=4 R/L/S, <=3 Writing.
- Semua posisi key A/B/C/D diuji sampai skor100 dan review tetap terikat.
  Tidak menambahkan pengacakan runtime: kecenderungan model selalu A belum
  dibuktikan sebagai defect validator; distribusi live tidak dijanjikan.
- Negative cases: malformed schema, unsupported facts/source, absent evidence,
  wrong key, ambiguous answers, wrong CEFR, invalid profile/action, UNCERTAIN,
  modified saved snapshot, keyword-rich invalid output, fabricated correction.
- Normalisasi menolak perubahan kata, angka, negasi, case, punctuation, token
  hilang, ellipsis dan penggabungan nonkontigu. Saved snapshot tidak dinormalisasi.
- 9 metode legacy diperiksa terpisah: 32 kegagalan subkasus fixture route/hash
  lama muncul IDENTIK pada baseline dan source patched. Ini bukan suite bersih:
  legacy fixtures masih perlu migrasi ke native PDF; immutable snapshot tests
  lama tidak menjadi kontrak semua pengembangan berikutnya. Assertion tidak
  dinonaktifkan/diubah untuk menyembunyikan kegagalan.
- Tidak ada frontend baru pada tugas ini, sehingga build frontend tidak diulang.
- HTTP transport nyata ditolak oleh runner; database/provider memakai mocks.
  Local asyncio socketpair diperbolehkan. Tidak ada SQL live atau paid calls.

| CEFR | Reading | Listening | Speaking | Writing |
|---|---|---|---|---|
| A1 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| A2 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| B1 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| B2 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| C1 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| C2 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |

Angka dalam kurung adalah skenario per kombinasi. PASS adalah kontrol alur dan
kontrak dengan oracle sintetis, BUKAN pengesahan kualitas semantik fixture oleh GPT,
bukan 24/24 live success, dan bukan jaminan source sederhana mendukung C2.

## Database dan penerapan

SQL 008 lokal masih berisi gate lama; 009 lokal mengganti validator dan menghapus
gate itu sambil mempertahankan type/status, sole key, batas, hash/scope/offsets.
010/011 mengatur relasi Class–Chapter/delete empty chapter, bukan validasi review.
Tidak mengedit SQL historis, CHECK, RPC, RLS atau grant apa pun.

Tidak membuat migration012 yang duplikatif tanpa bukti drift. Patch Python
kompatibel dengan fungsi bergaya009, BUKAN dengan fungsi008 yang masih memaksa
style. Bukti operator terdahulu untuk vocabulary/partial-detail tidak dianggap
sertifikasi seluruh deployment atau seluruh gate TYPE saat ini.

Sebelum paid Reading retest, operator dapat menjalankan hanya SELECT pada:
docs/generation-validation-deployed-preflight.sql, kemudian membandingkan body
validator + CHECK + persist_generated_practice dengan009. Tidak ada data Student
yang dipilih. Jika gate008 tersisa, STOP; siapkan forward migration terpisah
setelah drift nyata diketahui, jangan mengedit008 atau menjalankannya ulang.
Jika fungsi sudah setara009, tidak perlu migration baru.

Rollback aplikasi: revert hanya delta tugas ini setelah review, bukan reset/clean
atau menimpa worktree. Tidak ada data baru/backfill pada tugas ini sehingga tidak
ada database rollback. Saved payload keys, hashes dan schema version tetap.
Server tidak direstart; loaded-code deployment patch ini BELUM diverifikasi.
Retest live membutuhkan startup/restart manual yang diotorisasi terpisah dan
batas paid calls eksplisit. Tidak ada retest baru pada tugas ini.

## File aplikasi/test/dokumentasi yang berubah pada tugas ini

Source:
- backend/app/services/generation_format.py (baru)
- backend/app/services/reading_native.py
- backend/app/services/listening_native.py
- backend/app/services/speaking_pdf.py
- backend/app/services/writing_pdf.py
- backend/app/services/semantic_review_contract.py
- backend/app/services/reading_semantics.py

Tests:
- backend/tests/test_generation_validation_flexibility.py (baru)
- backend/tests/test_cefr_native_generation_matrix.py
- backend/tests/test_semantic_review_meaning.py
- backend/tests/test_semantic_review_observability.py

Documentation:
- docs/exercise-validation-flexibility.md (laporan ini, baru)
- docs/generation-validation-deployed-preflight.sql (baru; tidak dieksekusi)

Evidence baru di .local-tests/adaptive-validation (ignored):
before.json, red-baseline.log, focused-final.log, matrix-final.log,
matrix/cases.json, focused/result.json, matrix/result.json,
baseline-legacy/result.json, legacy/result.json dan verification.json.
Runner lokal: backend/.venv/Scripts/python.exe -B
.local-tests/adaptive-validation/run.py --focused (atau --matrix).

Catatan preservasi diagnostics: reproduksi awal memakai sink Generation default
dan menambahkan trace sintetis baru ke backend/.diagnostics/generation.jsonl.
Tidak menyunting atau menghapus record historis; arsip rotasi .1–.3 bertanggal
sebelum tugas ini. Byte-identitas file log aktif tidak diklaim. Semua run berikutnya
diarahkan ke folder evidence baru, termasuk Evaluation/transport/lifecycle/STT.
Tidak menghapus trace baru atau menyentuh arsip untuk menyembunyikan kejadian ini.

## Verdict

OFFLINE PATCH READY; LIVE RELIABILITY NOT VERIFIED.
Penerimaan lebih tahan terhadap formatting dan variasi explanation yang terbukti
ditolak secara keliru. Tidak mengklaim seluruh false rejection hilang atau false
acceptance mustahil: semantic correctness tetap bergantung verifier, source dan
kontrak deployed yang harus diperiksa sebelum retest.
