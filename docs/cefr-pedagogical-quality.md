# Kualitas pedagogis Generation CEFR — 30 Oktober 2026

Project utama ULex, branch feature/ulex-final-validation.
Baseline HEAD ceeba248281322495c5318028dbf82e21cc87255.
Status: OFFLINE CONTRACT/REGRESSION PASS; REAL MODEL QUALITY NOT VERIFIED.

## Temuan audit

1. Descriptor lama sudah berbeda A1–C2 dan actual profile level telah diteruskan
   dengan benar. Tidak ditemukan propagation defect baru atau alasan mengubah model.
2. Reading C2 menekankan dense/nuanced language, tetapi native prompt belum
   menjabarkan perbedaan antara sinonim mudah dan contextual lexical nuance,
   scope/stance, rhetorical purpose, atau kritik atas dukungan suatu klaim.
3. Distractor diwajibkan distinct/invalid, namun arahan eksplisit untuk menghindari
   giveaway melalui ekstremitas, panjang opsi, repetisi wording atau ketidakrelevanan
   belum memadai. Ini celah kontrak prompt yang terbukti dari source, bukan bukti
   bahwa semua soal dengan always/only salah atau seluruh C2 live tidak valid.
4. Matriks lama membuktikan transport/kontrak. Fixture QA menggunakan pertanyaan
   yang sama pada beberapa level, dengan distractor generik seperti klaim tentang
   every student. PASS-nya tidak pernah mengukur kesulitan semantik.
5. Native Reading sudah fleksibel dalam distribusi tipe; Listening mengharuskan
   satu soal setiap tipe. Keduanya tetap lima soal, types tidak diubah.
6. Speaking membedakan instruksi sederhana dari tuntutan respons yang lebih maju,
   memiliki mode/context dan rekaman solo. Writing memiliki requirements/context
   dan word policy. Tidak ditemukan defect rubric/word policy atau kebutuhan
   menambah tugas/syarat akustik/pengetahuan luar.
7. Komponen Evaluation/Review/History dan feedback tidak menjadi tempat untuk
   menebak tingkat sulit dari panjang teks, label CEFR atau skor Student.

Acuan akademik: [Council of Europe, CEFR Companion Volume 2020](https://rm.coe.int/cefr-companion-volume-with-new-descriptors-2020/16809ea0d4),
overall reading p.54 dan identifying cues/inference p.60. Deskripsi lanjut
mencakup nuansa dan implicit meaning; pada skala inference, C2 merujuk C1.
Karena itu tidak ada alasan memaksakan jumlah langkah inferensi, kritik akademik,
genre argumentatif atau kosakata teknis pada setiap C2.
Kebijakan berikut adalah operasionalisasi ULex, bukan descriptor resmi baru
atau sertifikasi psikometrik tiap item.

## Kebijakan operasional enam level

| CEFR | Reading | Listening | Speaking | Writing |
|---|---|---|---|---|
| A1 | Fakta eksplisit, kata konkret, hubungan langsung | Informasi pendek yang terdengar jelas | Deskripsi konkret singkat | Informasi konkret dengan kalimat sederhana |
| A2 | Hubungan eksplisit, urutan dan tujuan sederhana | Sambungkan informasi sehari-hari yang dinyatakan jelas | Uraian terhubung sederhana | Penjelasan sederhana dengan hubungan konkret |
| B1 | Main points, alasan, contextual paraphrase dan inferensi sederhana | Hubungkan kejadian dan alasan yang didukung script | Penjelasan dengan alasan/contoh familiar | Uraian terhubung dengan alasan yang relevan |
| B2 | Hubungkan evidence, claim dan viewpoint; competing readings masuk akal | Tafsirkan viewpoint/hubungan informasi dalam script | Perbandingan/penjelasan berkembang | Reasoning dan viewpoint terorganisasi |
| C1 | Stance tersirat, qualification, rhetorical purpose dan cakupan evidence | Stance dan argumen/qualification yang terdengar | Synthesis/evaluation bernuansa sesuai source | Argumentasi/synthesis bernuansa sesuai context |
| C2 | Bedakan interpretasi berdekatan, derajat komitmen, scope dan batas klaim | Bedakan nuansa/commitment dari context lisan yang tersedia | Synthesis/evaluation presisi dalam tuntutan rekaman yang sama | Synthesis/evaluation presisi dengan register/meaning sesuai tugas |

Vocabulary receptive berkembang dari arti konkret hingga nuansa kontekstual,
connotation, scope/commitment dan fungsi retoris. Vocabulary productive meminta
Student menggunakan pilihan kata yang tepat; tidak meminta Speaking/Writing
membuat soal pilihan ganda atau menunjukkan istilah langka.

Topik sehari-hari tidak otomatis terlalu rendah; topik teknis tidak otomatis C2.
Jika PDF tidak mendukung lima item pada level diminta, Verifier tetap boleh/harus
menolak. Tidak menciptakan konflik, motif, asumsi atau fakta untuk memperumitnya.
Konteks sederhana tidak diterima C2 hanya karena dipanjangkan atau diberi jargon.

## Perubahan Generator dan Verifier

Module generation_pedagogy menyediakan satu policy per skill/level, dikirim
identik ke kedua provider roles pada seluruh attempts. Generator diminta meninjau
tuntutan task dan kemungkinan answer cues sebelum mengembalikan schema existing.
Verifier menilai task aktual memakai pemeriksaan yang sudah ada:
- Reading: cefr_suitable, reading_suitable, distractors_valid, unique_keys.
- Listening: cefr_suitable, distractors_distinct, no_ambiguity.
- Speaking: cefr_suitable, speaking_suitable, student_answerable.
- Writing: cefr_suitable, student_answerable.

Semua checks lain tetap. Tidak menambah boolean schema, regex, keyword gate,
mandatory phrase, lexical blacklist, genre/word-count/reasoning quota, retry
atau provider calls. UNSUPPORTED/UNCERTAIN tetap fail-closed.

Distractor diarahkan menjadi plausible misreading atas scope, hubungan,
contextual sense atau stance; tetap satu kunci defensible. Opsi dijaga sebanding
dalam bentuk/granularitas, tanpa memaksa panjang identik. Absolutes sah jika
scope-nya memang membedakan makna dalam source, bukan ditolak berdasarkan kata.
Generator diminta memvariasikan posisi kunci tanpa pola; tidak ada penggantian
kunci, shuffling snapshot sesudah Verifier atau target pola A/B/C/D yang menjadi gate.

Pola posisi/panjang opsi ini adalah guidance semantik, BELUM bukti distribusi
output GPT nyata. Tidak mengklaim kebiasaan semua A telah teratasi secara statistik.

## Contoh perbandingan sintetis, bukan isi PDF privat

Source bersama:

> The trial report describes the revised timetable as 'validated for internal planning'. Volunteers reported shorter waits, but independent travel records were not collected and participants chose whether to join. The authors recommend using the pilot to plan a larger trial, not adopting the timetable across the network. A committee member calls this an endorsement; the authors reply that their recommendation concerns the next investigation, not the eventual service.

| Level | Type | Pertanyaan | Tuntutan yang dirancang penulis fixture |
|---|---|---|---|
| A1 | detail | What did the volunteers report? | Find the explicit reported observation. |
| A2 | purpose | What do the authors want the pilot to help them plan? | Connect a clearly stated action with its purpose; use a simple adapted passage. |
| B1 | inference | Why is the report not yet a recommendation to adopt the timetable? | Connect the stated observation with the requested next step. |
| B2 | inference | Which interpretation best captures the distinction in the authors' reply? | Relate the reply to an earlier recommendation rather than retrieve one fact. |
| C1 | purpose | What does 'for internal planning' chiefly do in the report's argument? | Interpret a qualifier's rhetorical function across the report, with plausible scope errors. |
| C2 | vocabulary | Which paraphrase best preserves the commitment expressed by 'validated' in this report? | Discriminate closely related commitments by integrating the qualifier, evidence limits and authors' reply. A short familiar expression carries the challenge. |

A1/A2 memerlukan adaptasi passage yang lebih sederhana sebelum menjadi exercise
nyata. Tabel ini membandingkan tuntutan pertanyaan, bukan menyatakan source asli
ini sudah menjadi teks A1 atau tiap item telah dikalibrasi sebagai C2.

### C1

Sebelum (contoh buruk sintetis): What does validated mean?

- A. Checked.
- B. Always perfect.
- C. Only imaginary.
- D. Unrelated.

Sesudah: What does 'for internal planning' chiefly do in the report's argument?

- A. It limits the use the authors endorse without denying the reported benefit.
- B. It postpones publication while keeping service adoption as the intended decision.
- C. It presents the volunteers' reports as equivalent to independent travel records.
- D. It shifts responsibility for judging the trial from the authors to the committee.

Kunci: A. Tujuan: Interpret a qualifier's rhetorical function across the report, with plausible scope errors.

### C2

Sebelum (contoh buruk sintetis): What does validated mean?

- A. Checked.
- B. Always perfect.
- C. Only imaginary.
- D. Unrelated.

Sesudah: Which paraphrase best preserves the commitment expressed by 'validated' in this report?

- A. The timetable is justified for selection, while the extent of its expansion remains open.
- B. The reported improvement warrants confidence in the service, while independent records are needed to confirm the extent of its benefits.
- C. The pilot warrants planning another investigation, while the merits of service adoption remain open.
- D. The trial establishes how volunteers travel, while its implications for waiting times remain open.

Kunci: C. Tujuan: Discriminate closely related commitments by integrating the qualifier, evidence limits and authors' reply. A short familiar expression carries the challenge.


Kata validated sendiri tidak menentukan kesulitan. Dalam contoh baru, Student
harus mempertahankan batas komitmen melalui qualifier dan reply penulis.
Contoh C2 memiliki empat paraphrase yang dekat; kunci bukan opsi terpanjang.
Ini analisis penulis fixture, masih perlu review akademik independen.
Tidak mengklaim contoh buruk di atas adalah raw soal yang pernah dihasilkan live.

## Pengujian dan batas klaim

- Red test sebelum patch: packet C2 tidak membawa pedagogy contract.
- Suite akhir: 92 tes PASS, native regression + policy tests + matrix; hasil di
  .local-tests/cefr-pedagogy/final-tests.log dan result.json.
- Matriks648 skenario mencakup24 kombinasi pada dua PDF sintetis (routine/pilot).
  Kedua roles mendapat level aktual, descriptor dan policy skill/level yang sama.
- PDF bytes identik, gpt-5.5, SDK retries0, budget R/L/S <=4, Writing <=3.
- Oracle negatif: distractor buruk, shallow/incorrect CEFR, dua jawaban defensible,
  unsupported evidence/inference, insufficient source, schema salah, UNCERTAIN.
  Semua menahan persistence; alasan quality memakai flag existing.
- Teks dipanjangkan/jargon tidak mengalahkan verdict cefr_suitable=false.
  Absolute dalam opsi dengan scope yang dibenarkan tidak menjadi local veto.
- Semua posisi A/B/C/D tetap diuji sampai deterministic grading100; answer key,
  review metadata, canonical task/result binding, recovery dan legacy History tetap.
- Feedback0/20/40/60/80/100 Reading/Listening dan low/medium/high productive
  ikut regresi; proyeksi baca template lama tetap tidak menulis database.
- Frontend tidak berubah; TypeScript/build tidak diulang tanpa perubahan UI/API.
- Provider/DB seluruhnya mock; HTTP nyata diblokir, diagnostics memakai sink baru.

Yang deterministik terbukti: pengiriman policy, perbedaan policy enam level,
closed schemas/bindings, budget, source bytes, penolakan saat flag negatif,
dan skor/review/history tetap. Oracle mock bukan pendeteksi CEFR.
Yang BELUM terbukti: apakah GPT benar menilai distractor plausible, item betul
C1/C2, variasi posisi, absence of giveaways, atau reliabilitas pada PDF privat.
Contoh dan policy tidak menggantikan validasi ahli atau uji item.

### Hasil matrix (jumlah skenario dalam kurung)

| CEFR | Reading | Listening | Speaking | Writing |
|---|---|---|---|---|
| A1 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| A2 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| B1 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| B2 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| C1 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |
| C2 | OFFLINE PASS (28) | OFFLINE PASS (28) | OFFLINE PASS (26) | OFFLINE PASS (26) |

PASS di sini adalah OFFLINE CONTRACT PASS, bukan kualitas semantik live.

## Risiko residual

- False rejection: Verifier mungkin terlalu ketat menilai context sederhana;
  policy melarang veto berbasis topic/length/absolute dan tidak mewajibkan genre.
- False acceptance: Verifier masih bisa memberi semua flag true pada soal dangkal
  atau ambiguous; tidak ada classifier deterministik yang mengklaim menyelesaikannya.
- Prompt sedikit lebih panjang; biaya/token latency nyata tidak diukur. Jumlah
  calls, retries, model dan output-token limits tetap.
- Official CEFR tidak menentukan semua item C2 harus critical evaluation; ULex
  memakai tuntutan sesuai genre/source, bukan syarat akademik yang dibuat-buat.
- Worker aktif belum di-attest memuat patch ini. Tidak restart atau live retest.

## Exact files tugas ini

Source:
1. backend/app/services/generation_pedagogy.py (baru)
2. backend/app/services/reading_native.py
3. backend/app/services/listening_native.py
4. backend/app/services/speaking_pdf.py
5. backend/app/services/writing_pdf.py

Tests/fixtures:
6. backend/tests/test_generation_pedagogy.py (baru)
7. backend/tests/fixtures/pedagogical_reading_examples.py (baru)
8. backend/tests/test_cefr_native_generation_matrix.py

Documentation:
9. docs/cefr-pedagogical-quality.md (laporan ini, baru)

## Database dan langkah berikutnya

Tidak perlu perubahan database: schema/public payload, stored envelope versions,
question types, review metadata dan persistence contract tidak berubah.
Tidak ada migration/SQL live, data live, model change, restart, commit/push,
hapus untracked, atau penimpaan pekerjaan Validation Flexibility/Feedback,
Dynamic Chapters/Admin/UML/Progress/Branding.

Minimum berikutnya adalah review manual contoh sintetis dan policy. Pengujian
kualitas model pada materi privat memerlukan otorisasi paid calls yang terpisah,
worker yang telah memuat source baru, dan rubric review manusia; tidak dilakukan
atau dijanjikan sukses di tugas offline ini.
