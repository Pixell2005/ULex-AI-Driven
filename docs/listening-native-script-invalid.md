# Native Listening SCRIPT_INVALID — 30 Oktober 2026

Project utama ULex, branch feature/ulex-final-validation.
Baseline HEAD ceeba248281322495c5318028dbf82e21cc87255.
Verdict: OFFLINE FIX VERIFIED; historical exact subcause UNKNOWN.

## Bukti historis yang benar-benar tersedia

Request8862dd39-be6d-4509-a0ee-50497ffa30a7, material
5ada9381-7d7c-4b69-88c6-c45e9d33fd04. Operator melaporkan HTTP422 generation_invalid.
Existing local safe trace ditemukan pada2026-10-30 06:37:41 WIB
(2026-10-29T23:37:41.834167Z), actual CEFR C2:
-2 provider calls total, dua Generator COMPLETE/parse PASS/schema marker PASS.
-Kedua attempts: SCRIPT_INVALID; Verifier belum dipanggil; persistence false.
-Teks Generator/PDF tidak tersedia dalam trace ini. Tidak melakukan download PDF
 atau query Supabase untuk merekonstruksinya.

Trace schema PASS adalah checkpoint top-level candidate; local question/evidence
checks sesudah script belum tentu tercapai. Tidak mengklaim semua isi candidate
historis valid. Jenis kegagalan bahasa/paragraph/punctuation/label spesifik
tidak bisa dipastikan dari kode agregat SCRIPT_INVALID.

## Jalur native yang diperiksa

Authorized canonical PDF bytes -> GPT-5.5 native input_file -> strict JSON ->
top-level schema -> canonical_candidate(candidate, script) -> local native
snapshot/script -> questions/evidence/keys -> Semantic Verifier dengan PDF bytes
yang sama -> encode -> existing atomic persistence.

canonical_candidate hanya menyesuaikan quote evidence melalui exact span mapping;
script tidak diubah, dipotong atau dirapikan. Test menjaga string dan input dict.

Sebelum patch, listening_native.validate memanggil listening_source.validate_script.
Itu memakai heuristic source/excerpt selection, bukan validator khusus whole spoken
script. Audio juga mengulangnya melalui narration_chunks dan endpoint TTS.
Perbaikan harus mencakup ketiga titik; memperbaiki Generation saja akan memindahkan
error ke Audio/History.

## Semua kelompok kondisi SCRIPT_INVALID lama

| Predicate | Kondisi penolakan | Penilaian |
|---|---|---|
| Type/length | Bukan string, panjang di luar60..3000 pada validate_script | Required bounds; native text dapat menolak lebih awal sebagai CONTENT_INVALID |
| _language_ok whole | ASCII letters <90%; words <16; English function signals <3 atau <12%; foreign signal >=8%; atau foreign>=2 dan >=English | Heuristic language suitability, bukan grammar/CEFR certification; dipertahankan |
| _complete_runs | Paragraph terpisah tidak lolos linked_paragraph berdasarkan lexical overlap pada opening subject | PROVEN false rejection untuk whole narration yang koheren |
| _piece_safe/_artifact/reference_ranges | Metadata/list/reference, exercise imperatives, unlabelled question, nonterminal fragment atau language exclusion memecah/membuang pieces | Source extraction perlu konservatif; tidak semua aturan cocok untuk spoken script utuh |
| SPEAKER mismatch | listening_source.SPEAKER lebih sempit daripada listening_audio.LABEL, terutama apostrophe/multi-part labels; blank lines juga memecah dialogue runs | PROVEN false rejection untuk label yang sah pada parser audio |
| Completeness | Runs bukan tepat1, terminal_count<2, leading/trailing content tidak tercakup | Coverage/completeness wajib; implementasi lama juga salah menolak punctuation/paragraph valid |
| _independent | Awal lowercase/REFERENTIAL seperti This/That/He/She | This lesson/report + noun phrase bisa self-contained; PROVEN false rejection pada fixture |
| parse_turns | Ambiguous/empty/inline labels, >24turns, text bound | Required audio-format contract; dipertahankan. Error tahap ini sebelumnya tidak selalu terpetakan SCRIPT_INVALID |
| narration_chunks | >6 paragraphs/chunks atau source discontinuity | Required TTS planning bound; sekarang kegagalan native mendapat subreason jelas |

MIN_SENTENCES4/MIN_FACTS3 dan RELATION keyword di _adequate dipakai source selector,
BUKAN gate native validate_script. Tidak mengklaim kurang kata because/can
menyebabkan kasus historis ini.

## Reproduksi sebelum/sesudah, seluruhnya sintetis

18 subkasus gagal sebelum patch:12 kombinasi A1–C2 pada narration/dialogue dan
6 variasi format. Satu variasi smart quotes sudah diterima sebelumnya sebagai
positive control.

Contoh paragraf valid yang sebelumnya ditolak:

> Leaves use sunlight to make food. The green parts support growth.
>
> Underground roots absorb moisture from soil. A plant receives water through them before it reaches the leaves.

Paragraf kedua koheren tetapi opening-nya tidak memakai kata subject yang sama.
Contoh dialogue memakai O'Neil dan Mary-Jane dengan blank lines, sah menurut
parse_turns. Contoh lain: pertanyaan retoris pada narration, This lesson sebagai
noun phrase pembuka, Read the report sebagai spoken instruction, dan tanda
penutup parenthesis sesudah punctuation. Bukan isi respons GPT historis.

## Perbaikan minimum dan pembagian tanggung jawab

1. Tambah listening_spoken: validator whole-script tanpa skip/rewrite content.
   Gunakan grammar speaker dari parse_turns; seluruh ujaran diperiksa lengkap.
   Narasi direncanakan dari exact spans, bukan lexical paragraph linkage.
2. listening_native memakai whole-script validator baru. Prompt menegaskan
   opening self-contained, format label yang sesuai audio, utterance bertanda
   baca, serta <=6 natural paragraphs dan <=24turns yang sudah dibatasi audio.
   Genuine rhetorical/conversation questions dan contextual short replies sah.
3. narration_chunks memakai exact units baru; grouping, cap6, word order,
  250ms sentence pause/550ms paragraph pause tetap. Tidak ada text rewrite.
4. TTS native memakai validator baru setelah canonical task/owner binding.
   TTS legacy tetap melalui listening_source.validate_script.
5. listening_source.py, _complete_runs, _language_ok, _independent dan
   selector legacy TIDAK diubah. Source extraction tetap tidak menjahit
   metadata, lists atau unrelated source units.
6. Verifier tetap wajib, kini diingatkan menilai coherent spoken English,
   resolved referents dan worksheet/fragment artifacts. Itu penilaian semantik,
   bukan keyword/template veto. PDF grounding, visibility, sole key, CEFR
   dan existing pedagogy policy tetap.

Tidak ada perlakuan C2 khusus. Policy format sama untuk enam level; tuntutan
akademik tetap berasal CEFR/pedagogy dan source yang didukung.

## Observability baru

Parent local_validation_rejection_code tetap SCRIPT_INVALID. Field tambahan
script_validation_reason hanya menerima enum:
- SCRIPT_TYPE / SCRIPT_LENGTH / SCRIPT_CONTROL_CHARACTER
- SCRIPT_WORD_COUNT / SCRIPT_NON_ENGLISH / SCRIPT_ENGLISH_SIGNAL_LOW
- SCRIPT_METADATA_OR_LIST / SCRIPT_DIALOGUE_FORMAT
- SCRIPT_INCOMPLETE_SENTENCE / SCRIPT_SENTENCE_COUNT / SCRIPT_PARAGRAPH_LIMIT

Field defaultnull; arbitrary text/exception ditolak. Subreason yang sama dapat
dikirim sebagai safe previous_rejection ke attempt berikutnya yang sudah ada.
Tidak ada PDF/script/questions/raw response/credentials dalam field baru.
Schema PASS tetap dibedakan dari local script rejection; Verifier NOT_REACHED
dan persistence false tetap terlihat. Observer failure tidak mengubah acceptance.

Ini tidak menambahkan subreason secara retroaktif ke request historis. Error
sebelum validator baru seperti content control/schema tetap mengikuti reason lama.

## Pengujian akhir

-91 tests native/matrix/regression PASS.
-149 tests audio/source runtime PASS.
-648 scenario matrix,24/24 skill-level combinations OFFLINE PASS.
-Narration +dialogue padaA1,A2,B1,B2,C1,C2.
-Variasi paragraph/punctuation/question/imperative/labels diteruskan ke Verifier.
-Invalid short/foreign/metadata/list/ambiguous labels/incomplete EOF atau paragraph,
  single sentence dan paragraph overflow ditolak sebelum Verifier.
-Negative semantic PDF support/key/CEFR/audio answerability/unresolved obligations
  dan worksheet verdict masih ditolak; format PASS bukan semantic acceptance.
-Whole script dan span/chunk order persis, tidak ada kata hilang. Native PDF
  fingerprint/evidence/key binding tetap; Evaluation100 dan GET History transcript
  memakai string yang sama. Zero/20/40/60/80/100 feedback juga ikut regresi.
-Codec, sample validation, voice labels, pacing, segment reuse/cache, concurrency,
  existing transient retry, bounded cancellation dan timeout diuji offline.
-Tidak menambah Generation calls:2calls untuk sukses/format-valid,2Generator-only
  untuk dua format failures, maksimal4 jika dua attempts mencapai Verifier.
  SDK retries0; models/output-token limits dan TTS retry logic tidak diubah.
-Frontend/API stored shapes tidak berubah; tidak mengulang frontend build.
-Semua real HTTP transports ditolak; provider/database mocks dan lokal codec saja.
  Diagnostics seluruh runner diarahkan ke folder evidence baru.

Full audio run awal152 tests memiliki3 failures yang terbukti identik pada
source baseline sebelum patch (native source direkonstruksi hanya dalam memori
dan hash diverifikasi). Dua freeze-hash lama dan satu HTTP fixture legacy
mengharapkan extraction route, sekarang gagal material_unreadable sebelum
Generation. File/test historis tidak diubah/dihapus. Ketiganya dicatat di
legacy-baseline-result.json; suite runtime149 dilaporkan terpisah, bukan
mengklaim seluruh legacy suite bersih.

## Risiko tersisa

- Exact historical subcause tetap UNKNOWN, meski keluarga defect format terbukti.
- Whole-script structural PASS bukan grammar/coherence certificate. Single-line
  wraps diizinkan, tetapi unresolved referents/semantically unrelated fragments
  tetap harus ditolak Verifier. PDF/answer grounding tidak dilonggarkan.
- Language heuristics lama masih konservatif; English sangat padat content words,
  banyak proper names/diacritics atau quoted foreign terms bisa terkena false
  rejection. Subreason baru membantu diagnosis, bukan klaim semua English lolos.
- false acceptance oleh judgment model tetap mungkin; synthetic verdicts hanya
  membuktikan fail-closed control flow, bukan kualitas semantic judgment GPT.
- NarrationTTS sekarang menerima whole natural paragraphs; cap6 dipertahankan
  agar tidak menambah maximum segment budget. Existing valid-source pacing
  regression tetap PASS.

## File berubah pada tugas ini

1. backend/app/services/listening_spoken.py (baru)
2. backend/app/services/listening_native.py
3. backend/app/services/listening_narration.py
4. backend/app/routes/tts.py
5. backend/app/core/listening_generation_diagnostics.py
6. backend/tests/test_listening_spoken_contract.py (baru)
7. docs/listening-native-script-invalid.md (laporan ini, baru)

Evidence baru ignored: .local-tests/listening-script-fix/before.json,
historical-safe.json, before-tests.log, native-final.log, audio-final.log,
native-result.json, audio-result.json, matrix.json, legacy-baseline.log,
legacy-baseline-result.json dan verification.json.

## Deployment

Tidak perlu migration atau perubahan database. Stored snapshot version, source
hashes, five-question/answer contracts, History, Feedback, Pedagogy, models,
Reading/Speaking/Writing dan fitur lain dipertahankan. HEAD/index tetap.

Tidak restart server atau melakukan live retest. Worker perlu memuat kode baru;
restart manual diperlukan jika masih memakai source lama. Tidak melakukan paid
Generation/Verifier/TTS/STT/Evaluation. Setelah pemuatan source yang diotorisasi,
langkah aman awal adalah GET health; satu retest berbayar hanya dengan persetujuan
terpisah dan budget yang jelas. Patch tidak menjanjikan material ini pasti lolos
Semantic Verifier atau bahwa HTTP422 historis telah sepenuhnya diselesaikan.
