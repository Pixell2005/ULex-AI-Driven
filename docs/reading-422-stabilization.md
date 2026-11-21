# Reading generation validation dan diagnostics — finalisasi

Tanggal: 28 Oktober 2026. Branch: `feature/ulex-final-validation`.
Basis checkpoint Reading: `ddb8dddba554434c02e15665b678f4b16e311210`.

## Masalah dan perilaku akhir

Reading Generation dapat mengembalikan HTTP422 generation_invalid setelah
Verifier menerima candidate karena validator native masih menerapkan lexical
explanation-style gates lama. Dua restriction yang terbukti menolak penjelasan
valid telah dihapus: vocabulary keyword gate dan partial-detail explanation gate.
Penghapusan tidak mengubah semantic acceptance requirements.

Safe diagnostics Reading kini membedakan Generator/provider envelope, JSON parse,
schema, local validation dan Semantic Verifier per attempt/role. Existing generation
trace mendapat subrecord `reading_native`; tidak ada logger atau private capture baru.

Source tetap memakai canonical native PDF input_file yang sama untuk Generator dan
Verifier, model GPT-5.5, SDK retries0, maksimal dua attempts/empat provider calls.
Tidak ada local PDF lesson-text extraction, model fallback, atau tambahan retry.

## Validation dan security yang dipertahankan

- Verifier harus SUPPORTED dan seluruh grounding/accuracy/answerability/key checks
  serta flags per-question harus lolos. UNSUPPORTED/UNCERTAIN tetap fail-closed.
- Exact evidence substring mengacu visible passage. Canonical task/source/result
  binding, question/options/key requirements dan sole-supported answer tetap berlaku.
- Shared semantic_review_contract tetap memeriksa required fields, bounded concise
  explanations, prohibited/generic content, provenance dan type/status compatibility.
  PARTIAL_OR_TOO_NARROW hanya boleh untuk main_idea.
- Gate tipe lain tidak dihapus. Score MCQ tetap deterministik tanpa GPT evaluation.
- Failed Generation tidak mencapai persistence; duplicate/lost-ACK dan Result/History
  memakai existing canonical mechanisms. Patch bukan jaminan semua model output valid.

## Diagnostics yang disimpan

Subrecord `reading_native` berisi version, total_provider_calls, persistence_reached,
maksimal dua attempts dan model_role terakhir (generation/verifier). Setiap attempt
mencatat call-start booleans, envelope/parse statuses kedua role, schema status,
local_validation_rejection_code, verdict/failed-check categories dan accepted.

Envelope COMPLETE/INCOMPLETE/ERROR/INVALID/REFUSED terpisah dari JSON PASS/FAIL.
Schema status menandai field-set check dan known structural rejection, bukan bukti
academic correctness. Rejection reasons hanya allowlisted constants, termasuk
JSON_INVALID, GENERATOR_SCHEMA_INVALID, VERIFIER_SCHEMA_INVALID,
EVIDENCE_NOT_IN_PASSAGE, KEY_OR_OPTIONS_INVALID, DUPLICATE_OPTIONS dan
SEMANTIC_REVIEW_*; reason lama tetap dikenal untuk interpretasi captures/test legacy.
First rejection per attempt tidak ditimpa generic catch. Unknown exception menjadi
UNKNOWN_VALIDATION/TYPE_ERROR/MISSING_FIELD, tanpa str/repr exception.

Tidak ada passage/questions/answer keys, raw output, PDF/base64, Student identity/
answer, credentials atau private Storage path dalam subrecord baru. Existing parent
trace metadata policy tetap berlaku. Observer dan sink failures tidak mengubah
acceptance, response status, persistence decisions atau provider call schedule.
Diagnostics mengikuti existing GENERATION_DIAGNOSTICS development/test gate; .env
serta konfigurasi logging tidak diubah.

## Deployment compatibility dan batas bukti

Operator melaporkan pemeriksaan read-only actual deployed valid_semantic_review,
persist_generated_practice, exercise_questions_semantic_review_valid CHECK dan
ketiadaan non-internal trigger tambahan. Deployed validator tidak mempunyai
lexical vocabulary/partial-detail restriction tersebut, tetapi type/status
compatibility tetap berlaku. Bukti ini mendukung kedua perubahan spesifik;
**bukan klaim seluruh migration009/deployment/RLS telah diverifikasi**.
Agent tidak mengakses Supabase atau menjalankan SQL/migration.

Local008 masih mempunyai keyword predicates, sedangkan local009 menghapusnya.
`reading-008-009-readonly-inspection.sql` disimpan sebagai prosedur catalog SELECT
untuk inspection berotorisasi; bukan migration dan tidak dijalankan oleh agent.
`reading-vocabulary-009.proposed.patch` dipertahankan sebagai historical proposal
untuk exact-scope/before-after regression. Patch vocabulary tersebut sudah aktif
pada source akhir; nama file ini bukan petunjuk bahwa fix masih pending.

## Bukti kegagalan dan verifikasi

Penyebab tiga request historis sebelum diagnostics tetap **UNKNOWN**. Request
fee63785-3395-4f4d-83a4-04aa8681f3bf menunjukkan dua boundary berbeda: Attempt1
UNSUPPORTED dengan passage_accurate/pdf_support gagal; Attempt2 SUPPORTED lalu
PARTIAL_DETAIL_STYLE_GATE. Penolakan source/PDF accuracy Attempt1 tetap legitimate
dan tidak dinyatakan terselesaikan oleh patch lexical. Raw output asli tidak disimpan
atau dipakai sebagai academic correctness proof.

Focused offline regression final: **33 tests PASS**, actual ASGI dan SDK MockTransport,
synthetic PDF/DB/Storage; **0 real network attempts**. Cakupan: valid vocabulary dan
partial-detail before/after, invalid explanations/schema/JSON/refusal/incomplete,
wrong/ambiguous keys/options, hidden evidence, UNSUPPORTED/UNCERTAIN, status matrix,
no invalid persistence, max4 calls, distinct attempt reasons, privacy, diagnostics
failure/disabled parity, owner/canonical tampering, Result/History dan zero score.
Synthetic verifier verdicts tidak membuktikan AI nyata akan selalu benar.
Python compilation/UTF8, whitespace dan staged secret-pattern checks PASS.
Tidak ada full suite atau frontend regression rerun karena source frontend tidak berubah.

Manual evidence dari user: Reading Generation HTTP200, Evaluation HTTP200,
**60% (3/5)**, review Q1-Q5 sesuai visible passage. User kemudian mengonfirmasi
**History terbaru sudah diperiksa dan aman**, serta mengizinkan commit. Agent tidak
mengulang Generation atau membaca private session/Storage untuk verifikasi ini.
Teacher validation/cross-material academic robustness belum dinyatakan selesai.

## Exact commit scope

```text
backend/app/core/reading_generation_diagnostics.py
backend/app/routes/ai.py
backend/app/services/reading_native.py
backend/tests/test_reading_generation_diagnostics.py
backend/tests/test_reading_partial_detail_gate.py
docs/reading-008-009-readonly-inspection.sql
docs/reading-422-stabilization.md
docs/reading-vocabulary-009.proposed.patch
```

Shared routes/ai.py hanya menambahkan Reading-specific persistence observation.
Tidak ada dedicated Writing/Speaking/Listening, frontend, model config atau migration
change. Unrelated untracked work, historical diagnostics/ledgers dan backups tidak
masuk commit. Staging memakai exact manifest, bukan git add menyeluruh.

## Follow-up berikutnya — tidak diperbaiki pada commit ini

1. Reading/Listening correct-answer positions terkadang semuanya A (laporan user).
2. Feedback Reading masih menyebut replay the audio (laporan user).
3. Weekly analytics menggabungkan bucket minggu lintas tahun.
4. Teacher Analytics query errors dapat tersamar sebagai data kosong.
5. Delapan legacy HTTP fixtures perlu dimigrasikan; 307 selected backend tests
   terdahulu bukan full unfiltered suite PASS.

## Preservation dan safety

Fresh baseline/final hashes disimpan pada external evidence folder
`reading-422-finalization-20261028-01` di workspace artefak Codex. Seluruh existing
source selain update dokumen final ini serta 484 historical diagnostics,
25 ledgers dan encrypted backup dipertahankan. Git/index berubah hanya untuk
exact staging dan satu local commit yang diotorisasi, tanpa push/history rewrite.

Tidak ada provider/OpenAI call, Supabase/Auth/Storage live operation, Generation,
DB mutation/migration, service restart atau deployment oleh agent. Local commit
message: `fix: stabilize reading generation validation and diagnostics`.
STOP setelah safe commit dan laporan.
