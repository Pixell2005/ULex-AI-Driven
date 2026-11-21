# ULex — rekomendasi redesign Generation dan Validation

Tanggal: 30 Oktober 2026. Branch `feature/ulex-final-validation`, HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

**Rekomendasi: arsitektur hybrid berdasarkan skill, dengan Generation bertahap untuk Listening terlebih dahulu: script dibekukan → lima soal dibuat terhadap script tersebut → Semantic Verifier akhir terhadap PDF dan seluruh paket.** Ini rancangan untuk implementasi dan pengukuran berikutnya, bukan perubahan runtime atau verdict READY.

## 1. Dasar scope dan batas bukti

Proposal yang dibaca: `D:\daniel\Summer\Proposal_Skripsi 1_PENGEMBANGAN ULex AI-DRIVEN LEARNING MANAGEMENT SYSTEM PADA UPT BAHASA UNKLAB DENGAN METODE DSRM.docx`.

Bagian 1.5, uraian empat keterampilan pada Bab 2, dan metode pengujian mendukung latihan adaptif berdasarkan materi/level, TTS Listening, transkripsi Speaking, feedback, History, dan pengujian fungsional melalui DSRM/Evolutionary Prototyping. **Sesuai koreksi operator, pernyataan Student mengunggah PDF di Bab 1 tidak menjadi acuan. Teacher mengunggah PDF; Student mengakses materi melalui enrollment Class.** Level diperbarui Admin berdasarkan rekomendasi Teacher, bukan diturunkan otomatis oleh Generator.

Proposal tidak menetapkan pipeline harus satu call. Pemisahan internal Generation tetap sesuai fungsi penelitian. Istilah CEFR A1–C2 tidak ditemukan pada teks paragraf proposal yang diekstrak; enam level tersebut merupakan kontrak aplikasi dan kebutuhan operator, bukan kutipan proposal. Batas pengujian penelitian satu Class/maksimal 20 Student tidak menjadi alasan menghapus fitur multi-Class yang sudah ada. Keberhasilan pengujian fungsional juga bukan bukti peningkatan hasil belajar.

Proposal menyebut fallback model, tetapi kontrak implementasi yang diperiksa mengharuskan GPT-5.5. Redesign ini mempertahankan kontrak implementasi tersebut; angka kapasitas model dalam proposal tidak diperlakukan sebagai bukti budget runtime.

Pemeriksaan listener lokal saat audit: **0 listener ditemukan pada 8000/8001**. Tidak ada server yang dinyalakan. Karena itu, audit memverifikasi source route yang akan dijalankan, bukan membuktikan modul tertentu sedang loaded di worker. Tidak membaca `.env`, private PDF, raw respons, atau menghubungi layanan eksternal.

Sumber lokal utama:

- `backend/app/routes/ai.py`: dispatch dan persistence jalur native.
- `backend/app/services/{listening_native,listening_spoken,listening_source,listening_narration,listening_audio,generation_format}.py`.
- `backend/app/services/{reading_native,semantic_review_contract,speaking_pdf,writing_pdf,writing_task,writing_policy,generation_pedagogy,exercise_design}.py`.
- `docs/listening-metadata-diagnostics-implementation.md`, `docs/listening-script-termination-investigation.md`, `docs/listening-c2-native-reliability.md`, dan laporan pedagogi/feedback sebelumnya.

## 2. Temuan sistemik: terbukti, risiko, UNKNOWN

| Status | Temuan dan konsekuensi |
|---|---|
| Terbukti dari source | Empat skill memakai canonical PDF native; route aktif tidak memilih legacy text selector. Otorisasi materi mendahului download/Generation; hanya paket final valid yang mencapai persistence. |
| Terbukti dari source | Listening membuat script, lima soal, empat opsi per soal, evidence, keys dan explanations sekaligus. Penolakan lokal atau Verifier mengulang seluruh candidate, bukan mempertahankan bagian yang sudah valid. |
| Terbukti dari kontrak | Listening mewajibkan satu soal untuk masing-masing lima tipe pada setiap level; Reading menerima lima soal dari tipe yang diizinkan tanpa kewajiban satu-per-tipe. Ini perbedaan kebijakan, bukan bukti bahwa blueprint menyebabkan request historis gagal. |
| Terbukti oleh reproduksi terdahulu | Legacy splitting, closing punctuation tertentu, dan evidence whitespace pernah menolak format valid. Perbaikan dedicated splitter/Unicode closers/whitespace mapping telah tersedia. Ini tidak mengidentifikasi isi candidate historis. |
| Risiko desain | Model harus menyelaraskan script yang sedang ditulis dengan kutipan evidence serta lima tipe sekaligus. Revisi internal script dapat meninggalkan kutipan tidak cocok; tekanan panjang dapat bersaing dengan kualitas soal. Mekanisme ini masuk akal, tetapi belum terbukti sebagai penyebab tiap request. |
| Risiko kebijakan | `LEVELS` menyebut C2 “Dense nuanced language”, sementara pedagogy menegaskan teks pendek/topik sederhana dapat mendukung nuansa. Generator/Verifier menerima keduanya. Potensi salah tafsir kepadatan sebagai syarat mutlak perlu diselaraskan, bukan diasumsikan penyebab kegagalan. |
| UNKNOWN | Apakah ending historis merupakan fragment buatan model, kalimat lengkap tanpa punctuation, glyph tak didukung, atau kegagalan parsing lain. Tidak ada candidate privat yang diperiksa. |

Request `557e0562-f3c5-406b-93c9-278a2d0f7d6e`: dua Generator calls, COMPLETE/JSON PASS, keduanya `SCRIPT_INVALID / SCRIPT_INCOMPLETE_SENTENCE / TRAILING_UNTERMINATED_TEXT`; Verifier tidak tercapai, persistence false. COMPLETE hanya memastikan envelope respons, bukan kelengkapan bahasa di dalam string. Marker schema lama juga bukan bukti semua validasi lokal telah dilalui.

Request `8e7eff11-b5d0-4fc1-af49-2f63bde7d0a8`: tiga calls; attempt pertama ditolak Verifier pada `cefr_suitable` dan `distractors_distinct`; kedua gagal `EVIDENCE_NOT_IN_SCRIPT` sebelum Verifier. Tahap penolakan terbukti, tetapi ketepatan keputusan semantik dan penyebab ketidakcocokan kutipan tidak dapat ditentukan dari flags saja.

Script maksimal 3.000 karakter, Generator Listening 7.000 output tokens, Verifier 3.000; SDK retries 0 dan total maksimal empat calls. Tidak ditemukan internal slicing script untuk memenuhi 3.000 karakter. `canonical_candidate()` mempertahankan script, hanya memetakan evidence whitespace ke substring asli. Karakter bukan token; tanpa usage historis tidak terbukti budget habis atau maxLength menyebabkan pemotongan. Prompt saat ini sudah menegaskan ceiling bukan target dan semua kalimat harus selesai.

Diagnostics metadata v2 telah diimplementasikan: stage terpisah, kategori ending/panjang, usage bertipe, evidence mapping, dan flags Verifier. Belum ada bukti worker memuatnya atau trace live v2 baru yang menjelaskan kasus berulang. `WORD_OR_NUMBER` tidak membedakan kalimat lengkap tanpa titik dari fragment; `NO_MATCH` tidak menjelaskan asal kutipan salah. Metadata bukan pengganti penilaian candidate.

## 3. Perbandingan arsitektur

Hitungan berikut hanya provider calls Generation/verification, tidak termasuk TTS, STT, atau Evaluation.

| Pilihan | Alur normal | Calls normal | Keuntungan | Biaya/risiko |
|---|---|---:|---|---|
| Saat ini, joint | G(script+soal) → V(final) | 2 | Sederhana; dua pemeriksaan PDF; kontrak persistence sudah berjalan | Dua attempts dapat mencapai 4; kegagalan kecil merombak seluruh paket; evidence perlu disalin model |
| Dua tahap dengan verifikasi setiap tahap | G(script) → V(script) → G(soal) → V(final) | 4 | Menolak script tidak grounded sebelum membayar pembuatan soal | Menghabiskan cap 4 tanpa ruang retry; PDF perlu diperiksa pada dua verifikasi; menambah latency |
| **Hybrid yang dipilih** | G(script) → local/audio validation → freeze → G(soal) → V(final PDF+paket) | **3** | Memisahkan pekerjaan; script tak dapat berubah saat soal dibuat; satu veto semantik final | Bertambah satu text call normal; script salah secara semantik baru diketahui di akhir; retry harus dibatasi |

“Hybrid” berarti Listening menggunakan tahapan tersebut; Speaking/Writing tetap G(task) → V(task), karena tidak membuat lima soal terhadap script. Reading baru dimigrasikan ke passage-freeze bila evaluasi terukur menunjukkan manfaat. Menyamakan semua skill menjadi empat tahap akan menambah biaya tanpa bukti kebutuhan.

Tidak mengasumsikan tiga calls berarti biaya naik tepat 50%. Biaya bergantung input/output/reasoning yang ditagihkan dan pemrosesan PDF. Hybrid dapat mempertahankan dua attachment PDF per alur normal—G script dan V final—sementara G soal memakai script saja. Output G script lebih kecil, tetapi ada input/output tambahan pada G soal. Besarnya penghematan retry dan biaya per exercise diterima masih UNKNOWN. Ukur biaya seluruh attempts, latency, dan penolakan yang benar; HTTP 200 saja bukan ukuran kualitas.

## 4. Kontrak hybrid Listening yang disarankan

1. **Authorize dan bind** owner/action/material/CEFR dari backend seperti sekarang; ambil canonical PDF melalui jalur yang sama. PDF tetap untrusted lesson data, bukan instruksi.
2. **G script** menghasilkan spoken context lengkap sesuai source/level dan schema terpisah. Target panjang memiliki ruang di bawah ceiling, bukan kewajiban mendekati 3.000. Jangan menambah fakta demi memenuhi target. Local validation memakai parser yang sama dengan audio planner.
3. **Freeze exact script** dalam memori request. Tidak menambah titik, memangkas tail, atau memperbaiki klaim. Buat katalog span internal dari script yang telah lolos format; ini bukan local extraction PDF dan bukan pengesahan grounding.
4. **G soal** menerima exact frozen script, level dan tipe yang diizinkan. Tidak boleh mengubah script atau mengambil jawaban dari fakta PDF yang tidak terdengar. Tetap lima soal, empat opsi dan satu key.
5. **Evidence references**: model memilih referensi span server, lalu server merender kutipan exact dari script. Unknown/out-of-range/noncontiguous references ditolak. Reference valid belum membuktikan dukungan jawaban; V tetap menilai makna. Desain span/subspan harus dapat memenuhi cap evidence dan Unicode secara lossless; jangan sekadar memperpanjang cap atau menerima satu kalimat panjang secara otomatis.
6. **V final wajib** membaca canonical PDF yang sama serta exact script dan seluruh soal/penjelasan. Grounding, coherent English, audible answerability, CEFR, unique key dan distractor tetap fail-closed. Hanya seluruh paket SUPPORTED yang dapat masuk atomic persistence; audio dibuat dari script final yang sama.

Cap usulan tetap **empat calls**, model/retries/budget token tidak dinaikkan diam-diam. Kebijakan retry harus eksplisit:

- G script lokal gagal: satu retry script; jika lolos, G soal + V memakai calls ketiga/keempat.
- Script lolos, G soal lokal gagal: satu retry soal terhadap script yang sama; V memakai call keempat.
- V final menolak setelah tiga calls: **STOP**. Satu call tersisa tidak cukup untuk repair + verifikasi ulang. Tidak boleh menerima hasil repair tanpa V atau otomatis menambah budget.
- Jika gagal semantic script/source-fit, jangan mencoba memperbaikinya hanya dengan mengganti opsi. Kembalikan kategori penolakan aman; Teacher dapat meninjau kesesuaian materi, tanpa downgrade CEFR otomatis.

Tahap awal tetap request-local. Jangan menyimpan draft unverified sebagai Practice Session/History atau menggunakan ulang lintas Student/Class. Jika kelak resumable draft diperlukan, butuh desain terpisah untuk authorization, material-version/CEFR/prompt/validator binding, expiry, idempotency dan RLS sebelum persistence tambahan.

## 5. Validasi adaptif: apa yang tetap ketat

Pisahkan tiga lapisan: **kontrak keamanan/data**, **kelayakan format modality**, dan **mutu semantik/pedagogi**. Fleksibilitas format tidak boleh mengubah fakta, key atau skor.

| Skill | Tetap ketat | Kandidat penyelarasan yang memerlukan bukti/test |
|---|---|---|
| Reading | Lima MCQ, key tunggal, visible passage evidence, shared review status/type/provenance, PDF grounding dan mandatory V | Pertahankan penghapusan lexical explanation gates; variasi bahasa dinilai semantik. Jangan menyatukan parser Reading dengan parser audio |
| Listening | Script utuh dan audio-plannable; exact audible evidence; lima MCQ; source facts, CEFR, key/distractors oleh V | Tinjau kewajiban satu-per-tipe menjadi pemilihan lima dari allowed types menurut sumber. Heuristik English-signal/ASCII dan ambiguity label pendek dapat false-reject; ukur sebelum mengubahnya |
| Speaking | Visible context lengkap, solo transcript-assessable task, requirement support, ownership/action/STT receipt; V fail-closed | Kesulitan pada respons yang diminta, bukan instruksi rumit; jangan mengklaim grading pronunciation/intonation dari transcript |
| Writing | Source-dependent context lengkap atau genuine self-contained task; rubric, requirement support, word-policy compatibility dan V | Pertahankan server word policy; panjang rekomendasi bukan aturan menghukum otomatis. Jangan menghidupkan kembali regex keyword/word-count semantik |

Listening saat ini mensyaratkan ASCII `.?!` dengan penutup yang didukung, menolak pending text, membatasi enam paragraph/chunks dan memakai heuristik bahasa. Ada perbedaan prompt “4 or more sentences” dengan minimum parser dua unit; V diminta memeriksa kelengkapan tetapi tidak ada sertifikat deterministik empat kalimat. Ini ketidakselarasan kontrak yang perlu diputuskan secara sadar: jumlah unit harus mengikuti kebutuhan audio/materi, bukan disamakan dengan mutu CEFR. Jangan menaikkan minimum menjadi empat sebagai solusi historical tail failure.

Kalimat lengkap tanpa terminal punctuation tetap gagal format saat ini. Punctuation saja tidak membuktikan grammar; fragment bertitik tetap harus ditolak V. Dukungan punctuation tambahan hanya melalui fixture parser/audio yang menjaga seluruh teks. Tidak menggunakan daftar kata terlarang, regex makna, atau batas English-signal sebagai satu-satunya penentu kualitas akademik.

| CEFR | Tuntutan yang dipertahankan pada receptive/productive tasks |
|---|---|
| A1 | Fakta konkret eksplisit; deskripsi pendek, relasi langsung; tanpa motif tersembunyi |
| A2 | Urutan/tujuan eksplisit, hubungan sehari-hari sederhana; respons saling terhubung |
| B1 | Main point/support, alasan dan inferensi langsung; penjelasan beralasan |
| B2 | Klaim versus dukungan, viewpoint dan implikasi terdukung; perbandingan/argumen berkembang |
| C1 | Stance, qualification, rhetorical purpose, sintesis dan batas posisi yang disediakan sumber |
| C2 | Perbedaan scope/commitment/register, competing interpretations dan evaluasi warranted claims; bukan sekadar istilah langka |

Kebijakan level yang sama diberikan ke G dan V. Supported/standard/stretch dari skor sebelumnya hanya menyesuaikan dukungan dalam level, bukan mengubah CEFR otoritatif. Daily routines tidak otomatis terlalu mudah; tetapi lima retrieval sederhana juga tidak menjadi C2 karena label. Jika PDF tidak menyediakan perbedaan makna atau hubungan yang memadai, penolakan material-level mismatch adalah hasil yang benar. Jangan mewajibkan semua sumber mengandung argumentasi akademik, dan jangan mengarang implikasi.

Distractor harus plausible namun jelas salah berdasarkan konteks; near-synonyms yang sama-sama defensible tetap ditolak. Hindari giveaway panjang, overlap, opsi tidak relevan dan absolutes gratuitous melalui prompt/review, bukan larangan kata `always`/`only`. Distribusi posisi jawaban bukan alasan mengubah key.

## 6. Dampak kompatibilitas dan rencana bertahap

**Evaluation/Result/History:** final snapshot harus tetap memuat script/passage, lima soal, opsi/key, evidence dan review yang sama bentuknya. Deterministic grading Reading/Listening, rubrik Speaking/Writing dan feedback terbaru tidak berubah. TTS receipt/hash harus mengikat exact final script dan session/owner; jangan menghasilkan audio untuk draft. Riwayat lama dibaca apa adanya, tidak dihitung ulang atau diubah levelnya.

**Database:** pipeline request-local dapat dirancang menghasilkan DTO/RPC final yang sekarang, sehingga tidak memerlukan migration secara prinsip. Ini belum bukti kompatibilitas implementasi baru dengan deployed SQL. Field baru tidak boleh disisipkan ke strict snapshot v1 tanpa pembaruan kontrak. Durable drafts atau versi envelope baru membutuhkan review dan kemungkinan migration terpisah; tidak dibutuhkan untuk langkah awal. Migration 010/011 dan fitur Admin/Dynamic Chapters tidak menjadi sasaran redesign.

Tahapan implementasi yang disarankan:

1. **Baseline metadata tanpa paid probe:** pastikan reader v2 dan konfigurasi sink dapat diuji offline; pada operasi berizin berikutnya baru buktikan worker memuat source yang benar. Jangan menyamakan disk hash dengan loaded-code attestation. Gunakan historical traces hanya sejauh field yang tersedia.
2. **Spesifikasi kontrak:** satukan interpretasi descriptor/pedagogy, tetapkan sentence/audio contract dan allowed-type planning. Bandingkan constraint lokal/deployed yang sudah diberikan sebelum mengubah blueprint. Tulis fixtures source sederhana/kompleks, narration/dialogue, semua level, serta expected reason; jangan mengklaim fixture merepresentasikan PDF privat.
3. **Pilot offline Listening request-local:** pisahkan schema/request builder script dan soal, freeze artifact, implementasikan span resolver dan call scheduler eksplisit dalam jalur Listening. Kandidat file: `listening_native.py`, helper typed stage/artifact baru, diagnostics dan focused tests. Pertahankan format final dan jalur legacy history; jangan refactor empat skill sekaligus.
4. **Acceptance tests:** A1–C2 × empat skill, valid/invalid source-fit, cutoff/Unicode/CRLF/colon, evidence number/paraphrase tampering, ambiguous keys/distractors, V UNSUPPORTED/UNCERTAIN, cap empat calls dan no-persistence setiap partial failure. Audio codec/exact-text, Evaluation/Review/History dan authorization negatif tetap wajib. Mock hanya membuktikan control flow, bukan kualitas C2.
5. **Evaluasi semantik terkontrol kemudian:** setelah izin terpisah, gunakan sumber yang sah dan rubrik manusia untuk membandingkan joint/hybrid pada materi/level yang sama. Ukur first-pass validity, rejection yang benar/salah, evidence integrity, biaya per accepted exercise dan latency. Jangan memilih arsitektur karena penerimaan lebih tinggi bila grounding/CEFR memburuk. Jangan mengaktifkan rollout sebelum hasil tersebut tersedia.

## 7. Hasil audit ini dan ketidakpastian tersisa

Laporan metadata terakhir mencatat **170 backend tests PASS**, **696 scenarios/24 kombinasi OFFLINE PASS**, dan **220 frontend tests PASS**. Angka tersebut adalah evidence run sebelumnya, bukan test yang dijalankan ulang untuk dokumen ini; broad legacy suite tidak dinyatakan bersih. Audit ini hanya membaca proposal/source/laporan dan menulis dokumen ini.

Belum terbukti: penyebab exact historical candidates, akurasi keputusan C2 Verifier, probabilitas keberhasilan hybrid, biaya aktual per accepted exercise, source-fit PDF privat, dan kualitas GPT nyata setelah perubahan rancangan. Metadata dapat mempersempit hipotesis tetapi tidak memberikan isi semantik yang hilang. Tidak ada alasan berbukti untuk menghapus Semantic Verifier atau menambah paid retry sekarang.

**Langkah minimum berikutnya:** review dan implementasikan kontrak pilot Listening request-local beserta offline tests pada tahap 2–4, dengan cap dan V akhir yang eksplisit. Belum merekomendasikan paid live test hanya berdasarkan laporan ini. Production code, konfigurasi, server, database, Git/index dan historical diagnostics tidak diubah.
