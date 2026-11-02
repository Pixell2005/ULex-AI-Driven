# Listening Hybrid Generation — pilot default OFF

30 Oktober 2026 · `feature/ulex-final-validation` · HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

## Scope dan runtime

Proposal ULex pada path yang diberikan operator telah diperiksa kembali (756 paragraf). Sesuai koreksi operator: **Teacher mengunggah PDF, Student mengakses melalui enrollment Class**. Pipeline internal bertahap tetap mendukung scope empat skill, latihan berdasarkan materi/level, TTS, feedback dan History; mock tests bukan evaluasi dampak belajar.

Route aktual di source adalah `app/routes/ai.py` → `listening_native.generate()`, bukan legacy `listening_generation.py`. Pilot diseleksi hanya oleh setting backend `LISTENING_HYBRID_PILOT: bool = False`; request Student tidak dapat mengaktifkannya. Tidak mengubah `.env` atau mengaktifkan pilot.

Pemeriksaan proses dengan izin OS menunjukkan listener 8000/PID 16788 dan 8001/PID 28892, keduanya tanpa `--reload`. Pembacaan sandbox sebelumnya tidak cukup untuk menyimpulkan server mati. Server tidak dihentikan/restart; source di disk **bukan** loaded-worker attestation. Perubahan ini belum dimuat/diuji live.

## Implementasi

1. Existing route tetap melakukan authorization materi/enrollment, authoritative CEFR dan action recovery sebelum Generation. Pilot memvalidasi PDF, model dan identity sebelum provider work.
2. **G script** menerima canonical PDF, level dan pedagogical policy; hanya menghasilkan objective/script. Validator spoken dan planner audio yang sama memeriksa struktur sebelum script dibekukan dalam immutable, request-local `FrozenScript`.
3. Backend membuat catalog token-span dengan ID ber-scope UUID request, menunjuk exact offsets script. Label speaker tidak masuk catalog audible. Catalog hanya dikirim secara privat ke G soal; tidak masuk diagnostics, snapshot, public response atau database.
4. **G soal** menerima frozen script/catalog tanpa PDF, menghasilkan lima MCQ dan reference start/end. Backend menolak ID asing, reversed ranges, label-crossing, extra fields, atau span >600 karakter. Kutipan dirender langsung dari original substring, tanpa paraphrase, penambahan tanda baca, join bagian terpisah, atau perubahan fakta.
5. Paket final melewati seluruh validator question/key/evidence/provenance, kemudian **V akhir** menerima PDF yang sama dan seluruh exact candidate. Semua existing global/per-question checks wajib true dan verdict harus SUPPORTED. Literal span membership bukan bukti dukungan semantik; UNCERTAIN/UNSUPPORTED tetap veto.
6. Hanya hasil final dikembalikan ke existing atomic `persist_generated_practice`. Draft tidak disimpan. Existing native V1 snapshot/DTO, score, answer keys, audio receipts dan saved Review/History tetap dipakai.

### Blueprint dan format

Pilot mempertahankan lima soal dan allowed types per CEFR, tetapi tidak memaksa tepat satu dari masing-masing lima tipe. Pengulangan tipe boleh bila menguji hubungan berbeda yang didukung sumber; G dan V menerima kebijakan variasi/kesulitan yang sama. Lima retrieval dangkal tetap tidak memenuhi C2. Jalur lama masih mewajibkan one-of-each pada generation validation.

Codec saved snapshot menerima lima soal dengan tipe yang diizinkan tanpa coverage quota. Ini perubahan kompatibilitas minimum agar exercise pilot tetap dapat direview/dinilai setelah pilot OFF. Jumlah, distinct question text, schema, keys, evidence, ownership/action/source binding dan canonical saved-action checks tetap ketat. SQL lokal yang diperiksa tidak memberlakukan set lima tipe Listening; tidak ada inspeksi atau klaim kompatibilitas baru terhadap database live.

Audit format menggunakan narration/dialogue, initials/abbreviation, numeric replies, quotations, parentheses, rhetorical questions, wrapping, CRLF dan punctuation fixtures yang sudah ada. Tidak ditemukan defect parser baru yang membenarkan pelonggaran. Parser audio/English-signal, minimum panjang, pending-text rejection, terminal punctuation dan chunk limits dipertahankan. Prompt pilot diselaraskan dengan minimum dua complete spoken units yang benar-benar diperiksa validator, menggantikan tuntutan empat kalimat pada prompt lama khusus jalur pilot. Shared pedagogy dipakai tanpa gloss legacy C2 “dense” sebagai tuntutan tambahan.

### Calls, budget dan failure policy

GPT-5.5 tetap untuk semua role; SDK retries 0. Satu provider client/request, cleanup pada sukses, error dan cancellation. Tidak ada fallback ke joint atau model lain ketika pilot gagal.

| Kondisi | Joint lama | Hybrid pilot |
|---|---:|---:|
| Valid pada first pass | 2 calls | 3 calls |
| Script lokal invalid pada kedua kesempatan | 2, ditolak | 2, ditolak |
| Soal/opsi lokal invalid berulang | 2, ditolak | 3, ditolak |
| Veto semantik pada fixture yang sama | 4, ditolak | 3, ditolak tanpa repair |
| Satu script repair lokal, lalu valid | Tergantung candidate penuh | 4 |
| Satu question repair lokal, lalu valid | Tergantung candidate penuh | 4 |

Hanya satu local repair total yang dapat dipakai sambil menyisakan slot V. Setelah script retry, soal yang invalid langsung berhenti. Setelah V menolak, tidak ada slot cukup untuk repair + V, sehingga STOP. Tidak pernah melebihi empat calls atau menerima repair tanpa V.

Output ceilings pilot: script **2000**, soal **5000**, V **3000**. Normal summed ceilings tetap **10000**, sama dengan satu Generator 7000 + V 3000 lama; maksimum pilot dengan local repair **15000**, di bawah maksimum dua candidate joint **20000**. Ceilings bukan actual token usage atau jaminan harga: tiga calls dan catalog input menambah overhead, meski jumlah maksimum output normal sama. Biaya aktual per accepted exercise dan kecukupan budget script C2 belum terbukti live; tidak menaikkan tokens otomatis jika gagal.

Diagnostics v2 menambahkan hanya allowlisted call phase `SCRIPT`, `QUESTIONS`, `FINAL_VERIFIER`, pengenalan ceilings baru, dan `EVIDENCE_REFERENCE_INVALID`. Existing call ordinals, two-attempt bound dan empat-call bound tetap. Phase membedakan tahap hybrid; attempt 2 menunjukkan pemakaian local repair, bukan kewajiban merombak seluruh candidate. Shape/sink/observer failure tidak menjadi keputusan acceptance. Tidak ada raw script/PDF/model response/reference catalog yang dicatat.

## Bukti pengujian offline

Semua real HTTP transports diblokir sebelum import app; provider memakai `httpx.MockTransport`, Supabase memakai fixture. Writes diagnostics/test artifacts diarahkan ke `.local-tests/listening-hybrid/`, bukan file historis.

- Red bersih sebelum implementasi: 9 methods, 26 error entries karena flag/helper belum tersedia. Run red awal yang tersendat setelah setup gagal dihentikan hanya pada PID runner tugas ini; log dipertahankan.
- Regresi backend utama: **185 methods**, 183 PASS, dua `MemoryError` pada boundary 20 MB Writing. Kedua method tersebut kemudian **PASS** dalam proses terpisah. Bukan satu run 185/185 bersih. Run sebelumnya juga mencatat satu salah field DTO pada test concurrency; fixture diperbaiki menjadi `ExerciseData.script`.
- Matrix existing: **696 scenarios, seluruh 24 kombinasi skill × CEFR OFFLINE PASS**, termasuk source/evidence/key/binding negatives. Ini contract/control-flow evidence, bukan sertifikasi CEFR.
- Perbandingan tambahan memakai candidate dan veto identik membuktikan tabel calls di atas. A1–C2 diuji pada dua materi sintetis (`routine`, `pilot`) sebagai narration/dialogue: **24 pasangan / 48 flow executions** old/hybrid, paket final identik untuk setiap pasangan. Material sintetis tidak mewakili private PDF operator.
- Positif/negatif pilot meliputi scoped spans, immutable script, invalid reference/schema, wrong key type, unsupported/uncertain/CEFR/distractor/key/grounding veto, provider incomplete di tiap tahap, local retry budget, enrollment/status/role denial sebelum calls, owner isolation, concurrent requests, cancellation cleanup dan diagnostic failure parity.
- Audio menggunakan codec MP3 lokal nyata dan mocked speech. Exact spoken script, mandatory audio receipt, Evaluation, saved Review/History dan pembacaan setelah pilot OFF diuji; tidak ada tambahan Generation saat membaca saved result.
- Final focused pilot: **17 methods PASS**, termasuk non-interference shape observer, diagnostic reference/Verifier-schema/veto, dan assertion authorization HTTP 403 yang nyata. Evidence: `hybrid-final-result.json` dan `hybrid-final-reviewed.log`. Pengulangan `green-final` yang tidak menghasilkan final result tidak dihitung PASS. Metadata legacy 14 methods termasuk dalam regresi backend di atas; tidak mengklaim satu run baru seluruh 187 methods bersih.

Pemeriksaan UI tambahan sempat mengalami kendala resource: run empat file menghasilkan 56 assertions PASS tetapi worker keluar (1 unhandled error); pengulangan satu thread tidak menghasilkan final result. Keduanya bukan run PASS. Setelah dijalankan **satu file per proses**, heap 256 MB dan satu worker, **92 tests PASS**: History identity 23, dynamic Result 36, Review 11, Evaluation feedback 22. Evidence JSON masing-masing `*-ui-result.json`; tidak mengubah frontend source. Run codec/comparison yang sempat gagal load DLL karena paging juga dipertahankan; perbandingan lolos setelah dijalankan sendiri.

## Exact files dan preservation

Diubah pada tugas ini:

1. `backend/app/core/config.py` — flag pilot default OFF.
2. `backend/app/services/listening_native.py` — dispatch opt-in, stage-aware request builder, saved-codec allowed-type compatibility; legacy generation quota tetap.
3. `backend/app/services/listening_hybrid.py` — baru: frozen spans, stage schemas/prompts, bounded orchestration dan mandatory V.
4. `backend/app/core/listening_metadata.py` — allowlisted phase/output ceilings.
5. `backend/app/core/listening_generation_diagnostics.py` — safe reference/phase rejection mapping.
6. `backend/tests/test_listening_hybrid.py` — baru: comparative, security, budget, audio/history dan isolation regressions.
7. `docs/listening-hybrid-pilot.md` — laporan ini.

Snapshot preservation source menunjukkan hanya empat file pre-existing di atas berubah; helper/test/report baru. Reading/Speaking/Writing, frontend, SQL, dokumen redesign, dan pekerjaan uncommitted lain tidak diubah. HEAD/index tetap.

Diagnostics berjumlah 1.313. Pemeriksaan awal/intermediate cocok dengan digest sebelumnya, tetapi pemeriksaan terakhir berbeda pada **empat log aktif**: `generation.jsonl`, `evaluation.jsonl`, `transcription.jsonl`, dan `speaking_lifecycle.jsonl`. Perbandingan nama/hash terhadap snapshot metadata sebelumnya menunjukkan **1.309 file lainnya tidak berubah**. Worker tetap aktif; audit ini tidak menentukan pihak pemicu perubahan log tersebut dan tidak membaca payload privat untuk mengatribusikannya. Jangan mengklaim seluruh diagnostics byte-identical atau mengembalikan log aktif ke snapshot. Runner tugas ini mengarahkan output ke folder test terisolasi; tidak melakukan restore/edit/delete pada diagnostics historis. Tidak ada migration, Supabase live, paid API, restart, commit/push atau penghapusan historical artifacts oleh tugas ini.

## Rekomendasi dan risiko tersisa

**Layak dilanjutkan sebagai pilot offline, tetap default OFF. Belum READY untuk rollout atau klaim kualitas GPT live.** Hybrid menghilangkan kebutuhan model menyalin kutipan dan mencegah script drift saat soal dibuat, tetapi tidak membuktikan evidence relevan, soal C2 memadai atau distractor unik tanpa V/human review. Final V tetap dapat salah menerima/menolak; source sederhana tetap bisa tidak mendukung C2. Token budgets baru perlu diukur, bukan diasumsikan cukup.

Tidak memerlukan migration untuk bentuk final yang dipertahankan. Tidak ada perubahan deployed database. Langkah berikutnya: review pilot contract/hasil offline, lalu minta otorisasi terpisah sebelum aktivasi environment/manual code load dan satu evaluasi live terkontrol. Aktivasi berikutnya memakai `LISTENING_HYBRID_PILOT=true` hanya melalui environment backend yang diotorisasi, bukan frontend; OFF memilih joint lagi tanpa merusak saved pilot History. Jangan melakukan paid probe hanya untuk menguji flag/logger. Penyebab exact historical request tetap UNKNOWN tanpa bukti candidate yang memadai.
