# Final Offline Acceptance — Hybrid Listening

30 Oktober 2026 · `feature/ulex-final-validation` · HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

**Verdict: OFFLINE ACCEPTED WITH CONDITIONS untuk pilot terkontrol; belum menggantikan joint Generation sebagai default. Pilot tetap OFF.** Kualitas GPT live dan biaya per accepted exercise belum terbukti.

## Dasar pemeriksaan

Dibaca: `docs/listening-hybrid-pilot.md`, implementasi route/native/hybrid, codec/audio/Evaluation/Result/History, dan proposal ULex pada `D:\daniel\Summer\Proposal_Skripsi 1_PENGEMBANGAN ULex AI-DRIVEN LEARNING MANAGEMENT SYSTEM PADA UPT BAHASA UNKLAB DENGAN METODE DSRM.docx` (756 paragraf). Proposal mendukung **Teacher upload PDF → Student memilih materi melalui Class**, empat skill dan pengujian fungsional; pernyataan Student upload PDF tidak menjadi acuan. Offline functional PASS bukan bukti efektivitas belajar atau kalibrasi CEFR.

Runtime aktual saat preflight: backend 8000/PID **20228**, tanpa `--reload`; tidak ditemukan listener 8001. PID laporan sebelumnya tidak digunakan sebagai bukti. Tidak ada restart atau pemanggilan endpoint. Source dispatch aktif adalah `ai.py → listening_native.generate() → listening_hybrid.generate()` bila gate ON, bukan legacy text selector. Loaded-code/environment worker belum diattestasi. Default source FALSE; key pilot tidak ada pada `backend/.env`, root `.env` tidak ada, dan inspection process tidak memasang override. Tidak mengubah konfigurasi.

## Defect yang direproduksi dan diperbaiki

**Writer/reader snapshot tidak simetris.** Field individual dapat lolos validation, tetapi JSON escaping menghasilkan snapshot **35.810 karakter**: `encode()` sebelumnya menerimanya, sedangkan `decode()` menolak di atas 30.000. ASGI mock sebelumnya mengembalikan 200 dan mencapai persistence untuk candidate tersebut. Fixture ini sengaja menguji escaping boundary, bukan contoh soal berkualitas atau rekonstruksi respons historis.

Perbaikan minimum:

- Tambahkan shared `MAX_SNAPSHOT_CHARS=30000` pada encoder/decoder; batas pembaca tidak diperbesar dan format V1 tidak diubah.
- Hybrid meng-encode exact final representation **sebelum V**. Paket terlalu besar boleh memakai satu question repair sesuai budget; kegagalan berikutnya berhenti tanpa V/persistence. String yang telah diperiksa digunakan setelah V menyetujui paket yang sama.
- Reason aman `SNAPSHOT_SIZE_INVALID`, stage `SNAPSHOT_ENCODE`. Red tambahan membuktikan local status semula `NOT_REACHED`; kini kegagalan encoding ditandai `FAIL`.
- Joint lama juga tidak dapat menyimpan snapshot yang tidak dapat dibaca. Pada oversized fixture ia memakai empat calls lalu menolak; Hybrid memakai tiga calls tanpa V. Valid saved snapshots tetap roundtrip identik, termasuk saat gate OFF.

Tidak ada bukti defect ini menyebabkan request Listening historis. Keberadaan oversized snapshots lama belum diperiksa; tidak ada rewrite History/data lama.

## End-to-end acceptance

| Tahap | Temuan/bukti offline |
|---|---|
| Teacher PDF → Student Class | Source alur Teacher dan authorization diperiksa; mocked canonical Storage download sesudah role/status/enrollment validation. Upload/live RLS tidak diuji atau diubah |
| Script → freeze | Spoken validator dan actual audio planner menjaga exact script; incomplete/invalid labels/control characters tetap ditolak |
| Lima soal → evidence | Scoped backend IDs menghasilkan satu substring asli; cross-scope, reversed, extra fields, skipped fragments, label-crossing dan span >600 ditolak |
| Semantic V | PDF yang sama dan seluruh final candidate diperiksa. SUPPORTED wajib bersama seluruh global/per-item booleans true; UNCERTAIN/UNSUPPORTED/malformed verdict tetap veto |
| Persistence | Existing atomic RPC tetap; mock aborted transaction tidak memicu REST-write fallback. Lost acknowledgement dipulihkan lewat action yang sama tanpa Generation baru. Ini bukan verifikasi transaksi/RLS Supabase live |
| Audio → Evaluation | Actual local MP3 codec dengan mocked speech; script/receipt/owner/task binding, complete selections dan deterministic score dipertahankan |
| Result → History | ASGI saved Review/Evaluation serta UI Result/Review/History/feedback PASS; adaptive types tetap terbaca setelah pilot OFF |

Tidak ada draft session yang disimpan sebelum V; tidak ada perubahan key, score, rubric, final DTO, SQL atau model.

## Batas validasi dan kualitas

Exact evidence **tidak membuktikan makna**. Negative fixtures A1–C2 memakai kutipan literal yang tidak mendukung key, key salah, opsi sinonim/ambigu, dan script yang kehilangan informasi jawaban. Semuanya mencapai V dan ditolak menurut explicit mock verdict, tanpa persistence. Ini membuktikan veto dipatuhi, bukan bahwa GPT nyata selalu mengenali kesalahan tersebut.

Kebijakan enam level tetap berbeda: A1/A2 eksplisit-konkret; B1 alasan/inferensi langsung; B2 hubungan klaim/dukungan; C1 stance/qualification/sintesis; C2 scope/commitment dan competing interpretations yang dilisensikan sumber. Topik sederhana tidak otomatis gagal C2, tetapi label C2 atau jargon juga tidak membuktikan kesulitan. Source yang tidak memadai harus ditolak; tidak ada silent downgrade.

Allowed-type mix adaptif dipertahankan: lima soal, tanpa kewajiban one-of-each pada pilot. Variasi tuntutan, kesesuaian tipe, nuansa dan distractor tetap memerlukan semantic/human judgement. Pengulangan tipe dan wording yang berbeda bukan sertifikat lima tuntutan berbeda.

Tidak ditemukan false rejection format baru pada fixture narration/dialogue, wrapping/CRLF, quotes, initials, abbreviations, numeric replies dan Unicode closers yang diperiksa. Tidak menambah lexical gate atau melonggarkan parser. Residual restrictions: terminal `.?!`, minimum 16 kata, maksimum enam paragraph/chunks, English function-word/ASCII heuristics, dan evidence satu turn dialog. Heuristik tersebut bukan penentu CEFR/grammar; bisa membatasi variasi valid atau inferensi lintas turn. Tidak diganti berdasarkan dugaan, dan punctuation tidak ditambahkan otomatis untuk menyamarkan fragment.

## Calls, concurrency, cancellation dan biaya

- Normal **3 calls**: G script 2000 output tokens, G soal 5000, V 3000. Summed ceilings **10000**; maksimum dengan satu local repair **15000**. GPT-5.5, SDK retries 0, cap **4 per invocation** tetap. Setelah V veto tidak ada repair tanpa V baru.
- Failure/incomplete provider di tiap tahap, question/schema failure, dua-request isolation dan cancellation pada script/questions/V diuji. Client ditutup; cancellation tidak mengembalikan draft sebagai exercise.
- **Cap bukan per-action global.** Dua service invocation paralel dengan identity/action sama direproduksi menghasilkan enam calls total, masing-masing tiga. Route guard saat ini mengunci Speaking saja; SQL lokal advisory lock berada pada persistence, sesudah provider work. Idempotent persistence tidak menjamin idempotent provider charges. Tidak menambahkan lock process-local sebagai janji perlindungan lintas worker.
- Pada 24 fixture catalogs: script 165–436 karakter, 31–60 entries, catalog JSON **2719–5383 UTF-8 bytes**. Repeated scoped IDs menambah input yang nyata. Ini ukuran serialized catalog, bukan billable token count; script mendekati 3000 karakter dapat membutuhkan lebih banyak input lagi.
- Normal Hybrid dan joint memakai dua PDF attachments; G soal Hybrid tidak menerima PDF. Kesamaan output ceilings tidak menjamin harga sama. Ukur provider input/output usage, PDF/cache treatment, semua failed attempts dan latency per accepted exercise; harga/rasio biaya aktual belum dihitung. Client timeout 90 detik bukan bukti aggregate request deadline.

## Hasil pengujian baru

Real HTTP transports diblokir sebelum import; Supabase/provider fixtures saja. Logs/artifacts baru: `.local-tests/listening-hybrid-acceptance/`. Kelompok dan UI dijalankan **berurutan**, tanpa OOM pada final acceptance.

| Kelompok | Hasil |
|---|---:|
| Acceptance + existing pilot | **27 PASS** |
| Spoken format/boundaries | **28 PASS** |
| CEFR matrix runner | **5 PASS**, **696 scenarios / 24 kombinasi OFFLINE PASS** |
| Saved/native/metadata/audio/feedback | **54 PASS** |
| Total backend executions | **114 PASS**, nol failure/error/skip pada final kelompok |
| UI, satu file per proses | **92 PASS**: History 23, Result 36, Review 11, feedback 22 |

Red codec awal: dua failures dan satu error karena boundary constant belum ada; red status: satu failure `NOT_REACHED != FAIL`. Satu fixture semantic-negative sempat ditolak lebih awal karena di bawah minimum 16 kata; fixture diperbaiki agar menguji V, bukan menurunkan minimum. Log gagal tetap dipertahankan. Existing pilot turut membandingkan 24 pasangan / 48 old-hybrid fixture flows; final contracts identik. Tidak mengulang full-system regression atau mengklaim mock sebagai sertifikasi kualitas GPT.

## File dan preservation

Diubah: `backend/app/services/listening_native.py`, `backend/app/services/listening_hybrid.py`, `backend/app/core/listening_generation_diagnostics.py`, `backend/app/core/listening_metadata.py`.

Baru: `backend/tests/test_listening_hybrid_acceptance.py`, `docs/listening-hybrid-acceptance.md`.

Snapshot acceptance mengonfirmasi Reading/Speaking/Writing, frontend, konfigurasi, SQL, pekerjaan uncommitted sebelumnya, HEAD dan index tetap. **Seluruh 1.313 diagnostics cocok dengan baseline acceptance**, tidak ada file baru di diagnostics historis. Tidak mengedit laporan pilot sebelumnya, menjalankan migration, mengubah data live, paid API, restart, commit atau push. Tidak diperlukan migration untuk patch ini.

## Keputusan berikutnya

Hybrid **layak diajukan untuk satu uji live terkontrol setelah otorisasi terpisah**, dengan satu request in-flight, tanpa automatic retry, review manusia atas grounding/keys/evidence/CEFR/distractors, dan pencatatan usage metadata. Pemeriksaan loaded source/gate juga diperlukan sebelum aktivasi; tidak dilakukan sekarang.

Belum layak menjadi pengganti default: belum ada hasil GPT Hybrid nyata, belum ada pembandingan kualitas/biaya per accepted exercise, dan same-action concurrent work belum dikoalescensikan. Penolakan genuine unsupported material harus tetap dihitung sebagai hasil benar, bukan ditekan demi acceptance rate. **Pilot tetap OFF; tidak ada verdict production READY.**
