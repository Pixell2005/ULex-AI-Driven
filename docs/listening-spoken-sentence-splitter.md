# Native Listening sentence splitter — 30 Oktober 2026

Project utama ULex; branch feature/ulex-final-validation.
Baseline HEAD ceeba248281322495c5318028dbf82e21cc87255.
Verdict: FALSE REJECTION REPRODUCED AND FIXED OFFLINE.
Exact subcause kedua request historis tetap UNKNOWN.

## Evidence historis (read-only metadata)

-8862dd39-be6d-4509-a0ee-50497ffa30a7:30 Oktober06:37:41 WIB.
 Dua Generator calls, COMPLETE/parse PASS/schema checkpoint PASS; SCRIPT_INVALID,
 Verifier belum dipanggil dan persistence false. Fine subreason belum direkam.
-71f62bfd-fab7-496d-add5-91a15a3f1a6c:30 Oktober07:39:30 WIB.
 Dua Generator calls, COMPLETE/parse PASS/schema checkpoint PASS;
 SCRIPT_INVALID / SCRIPT_INCOMPLETE_SENTENCE pada kedua attempts, Verifier
 NOT_REACHED dan persistence false.

Keduanya ditemukan dalam safe local traces. Tidak ada raw Generator response
yang dibaca atau tersedia pada metadata itu. Tidak melakukan Supabase/Storage
read atau paid Generation untuk mengambil respons baru. Trace terakhir tidak
membedakan pending-paragraph, punctuation-only, dan trailing text.
Tidak menyamakan fixture sintetis dengan respons historis; tidak mengklaim patch
ini pasti menyelesaikan kedua request atau material yang sama akan lolos Verifier.

## Audit penyebab SCRIPT_INCOMPLETE_SENTENCE

Sebelum patch, listening_spoken._units masih mengimpor listening_source._spans:
-legacy splitter memisahkan pada punctuation dan physical newline;
-satu sentence yang belum selesai diikuti blank paragraph ditolak;
-marked-end piece tanpa _words ditolak, walaupun berisi angka yang sah diucapkan;
-sisa pending/uncaptured trailing text ditolak.

Coverage dan pending checks itu perlu. Defect-nya adalah batas token yang
digunakan dan anggapan bahwa setiap complete utterance harus punya huruf.

### Defect terbukti

1. Kalimat berikut utuh tetapi dipecah menjadi ...No. dan2.:
   The researchers repeated trial No. 2.
   Bagian2. tidak memiliki _words sehingga ditolak. Contoh dengan
   (as noted in trial No. 2). mengalami masalah serupa.
2. Dialogue response9:30. atau2. adalah jawaban lengkap jika pertanyaannya
   menetapkan konteks, tetapi ditolak karena tidak ada kata alfabetis.
   parse_turns menerima text itu dan TTS bisa memprosesnya.
3. Ellipsis bertipe . . . di tengah utterance terpecah menjadi punctuation-only
   pieces. Ini direproduksi pada fixture lengkap, bukan digunakan untuk
   mengisi ending yang hilang.
4. Abbreviations/initials seperti Dr. A. Lee dan J. R. Smith tidak selalu
   menimbulkan error, tetapi legacy split dapat memisahkan title/initial dari
   sentence. Dedicated boundary hints menjaga grouping yang lebih sesuai audio.

Red tests:4 metode dengan17 failed subcases dan6 errors sebelum perubahan.
Errors mencakup valid fixtures yang berhenti sebelum chunk/audio planning.
Ini bukti bug format pada fixture, bukan diagnosis pasti historis.

## Perbaikan minimal

listening_spoken kini memiliki dedicated whole-utterance splitter:
-physical single newline diperlakukan sebagai wrap, bukan automatic unit boundary;
-blank paragraph tetap harus berakhir dengan completed unit;
-terminator punctuation beserta closing quotes/parentheses dipertahankan;
-common title/initial/dotted-abbreviation dan numbered-reference boundary hints
 mencegah pemotongan token seperti No. 2.;
-spaced ellipsis/quoted attribution dapat tetap satu utterance;
-substantive content berarti kata ATAU angka ASCII, bukan sekadar tanda baca;
-semua spans merupakan exact slices. Hanya whitespace boleh menjadi gap;
-tidak ada skip source pieces, silent600-unit truncation, rewrite punctuation,
 penambahan titik, penggantian angka atau rekonstruksi ending.

Slot tetap <=3000 karakter. Tidak menambah unbounded parsing/provider work.
Hints abbreviation hanya menentukan boundary: bukan keyword wajib, dictionary
bahasa/semantic classifier, atau acceptance gate atas makna.

Minimum sentence-count dan pemeriksaan bahasa yang ada tetap berlaku. Abbreviation
tidak boleh menjadi bukti beberapa kalimat lengkap pada dedicated splitter;
single actual sentence dengan title/initial diuji tetap SCRIPT_SENTENCE_COUNT.
Ini bisa membuat saved script lama yang hanya lolos akibat inflated abbreviation
count gagal validasi struktural ketika dibaca ulang. Tidak ada data live yang
diperiksa/backfill; tidak mengklaim byte-compatibility acceptance untuk data yang
sebelumnya diterima lewat bug. Sesi lama yang memenuhi kontrak tetap diuji.

Legacy listening_source.py/_spans, selector, _complete_runs/_language_ok,
parse_turns, listening_audio, narration grouping/pacing/caps TIDAK diubah.
narration_chunks sudah memakai whole spoken units dari patch sebelumnya,
sehingga perbaikan berlaku konsisten pada Generation dan Audio.

Instruksi Generator tidak berubah: complete spoken utterances dan contextual
short replies memang sudah diizinkan. Parser kini sesuai instruksi itu.
Tidak menambah prompt repair, call/retry/token limit atau fallback model.

## Contoh sebelum/sesudah (teks TIDAK diubah)

### Narration, sebelumnya ditolak

> The researchers repeated trial No. 2.
>
> Leaves use sunlight to make food. Roots take water from soil. The report keeps its claims provisional because the trial was small.

Sebelum:No. /2. -> incomplete sentence.
Sesudah:kalimat pertama tetap satu span, next paragraph tetap dipertahankan.

### Dialogue, sebelumnya ditolak

> Mary: Leaves use sunlight to make food. When does our class review the report?
> Tom: 9:30.
> Mary: We will explain how roots take water from the soil before the class ends.

Sebelum:9:30. -> marked-end unit without words.
Sesudah:9:30. merupakan numeric utterance dalam format audio yang valid.
Tidak mengubahnya menjadi kata, menambah penjelasan, atau mengarang waktu baru.

Kalimat terpotong seperti The report suggests tanpa terminator, unfinished text
sebelum blank paragraph, bare punctuation, dan time reply9:30 tanpa final
punctuation tetap ditolak.

## Observability

Parent local_validation_rejection_code tetap SCRIPT_INVALID.
script_validation_reason tetap SCRIPT_INCOMPLETE_SENTENCE.
Field baru script_parser_reason allowlisted:
- PENDING_AT_PARAGRAPH
- PUNCTUATION_ONLY_UNIT
- TRAILING_UNTERMINATED_TEXT

Unknown/private values ditolak. Safe enum dapat diteruskan dalam
previous_rejection attempt berikutnya yang sudah ada. Tidak merekam script,
PDF, raw model output, offsets, word/token snippets atau credentials.
Error bahasa/metadata/label tetap memakai existing subreason yang sesuai.
Tidak menambahkan parser detail ke trace historis secara retroaktif.

## Verifikasi

-98 native/matrix/regression tests PASS.
-156 audio/source runtime tests PASS (sebagian test baru overlap antar-suite).
-648 skenario pada24/24 kombinasi skill/CEFR OFFLINE PASS.
-Narration dan dialogue padaA1,A2,B1,B2,C1,C2.
-Fixtures:academic multi-paragraph, numeric/quoted short replies, rhetorical
 question, quotes/attribution, apostrophes, initials, abbreviation, parentheses,
 ellipsis tengah utterance, PDF line wrapping, EOF/paragraph cutoff.
-Generation -> Validation -> Verifier menerima string identik. canonical_candidate
 tidak mengubah script. Native Evaluation100, Review dan History menyimpan/
 menampilkan transcript yang sama; answer keys tidak diubah.
-Actual local MP3 encode/decode dengan speech provider AsyncMock: planned speech
 inputs persis source turn/chunks, termasuk9:30.; tidak ada kata/tanda baca hilang.
-Old pacing/codec/voice/segment cache/concurrency/existing transient retry dan
 timeout regressions tetap PASS.
-Negative fixtures:missing punctuation, pending paragraph, punctuation-only,
 malformed dialogue, worksheet/metadata, unsupported PDF/evidence/key,
 incorrect CEFR, hidden obligations dan negative Semantic Verifier.
-Unit-only format PASS bukan pengesahan grammar/coherence. Verifier tetap
 menangani grounding, completeness makna, context, CEFR dan sole answer.
-GPT-5.5 unchanged, SDK retries0, Generation max4 calls, existing output-token
 budgets unchanged. No real provider, STT/TTS, Evaluation atau Supabase calls.
-Semua HTTP transports nyata diblokir; codecs lokal dan data/provider mocks.
 Diagnostics diarahkan ke .local-tests/listening-sentence-splitter sejak awal.
-Frontend/schema public tidak diubah; tidak mengulang build frontend.

Tiga known legacy checks dari laporan sebelumnya tetap dipisah oleh runner:
dua snapshot/freeze hashes historis dan satu HTTP extraction fixture yang sudah
obsolete. Ketiganya telah dibuktikan gagal identik pada baseline tugas sebelumnya;
tidak diubah atau diulang sebagai audit baru. Daftar eksplisit ada di
audio-result.json. Tidak mengklaim entire legacy suite sudah bersih.

## Risiko residual

-Exact historical cause tetap UNKNOWN, walaupun class false rejection terbukti.
-Initial/abbreviation boundary hints bukan NLP sempurna. Unknown abbreviation
 tidak otomatis ditolak, tetapi grouping/pause bisa berbeda; belum diuji dengan
 pronunciation GPT/TTS nyata. Input teks/punctuation terbukti tidak direwrite.
-Terminal punctuation bukan bukti kelengkapan grammar atau argumen; semantic
 cutoff yang diberi titik atau fakta yang hilang tetap tanggung jawab Verifier.
-English heuristics/proper-name/diacritic conservatism dari patch sebelumnya
 tidak diubah. Negative model flags tetap fail-closed, bukan classifier sempurna.
-No raw response/PDF privat, no live DB inspection, no proof material historis
 akan memenuhi kualitas C2 setelah format lolos.

## Exact files tugas ini

1. backend/app/services/listening_spoken.py
2. backend/app/core/listening_generation_diagnostics.py
3. backend/app/services/listening_native.py
4. backend/tests/test_listening_sentence_boundaries.py (baru)
5. docs/listening-spoken-sentence-splitter.md (laporan ini, baru)

Source selector/audio/narration, Validation Flexibility, CEFR Pedagogy, Evaluation
Feedback, Reading/Speaking/Writing, frontend, migrations, Admin/Dynamic Chapters/
UML dan file lain dipertahankan terhadap baseline aktual. HEAD/index tetap.

Evidence baru ignored:.local-tests/listening-sentence-splitter/before.json,
historical-safe.json, probe.json, red-tests.log, green-tests.log,
native-final.log, audio-final.log, native-result.json, audio-result.json,
matrix.json dan verification.json.

## Penerapan

Tidak perlu migration/database change; saved envelope fields/version, provenance,
key/review bindings tetap. Tidak menjalankan paid calls, restart, commit/push/
merge atau menghapus file untracked. Backend worker harus memuat kode baru;
restart manual diperlukan jika worker masih source lama. Tidak dilakukan oleh
agent. Satu live retest memerlukan otorisasi paid operations terpisah; bukan
syarat untuk menyimpulkan hasil regression offline ini.
