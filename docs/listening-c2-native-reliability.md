# Native Listening C2 reliability — 30 Oktober 2026

Root `D:\daniel\Semester 7\Skripsi 2\ULex`, branch `feature/ulex-final-validation`, HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

## Bukti request terbaru

Safe local trace untuk `8e7eff11-b5d0-4fc1-af49-2f63bde7d0a8` mengonfirmasi:

| Attempt | Generator / schema | Local / Verifier | Hasil |
|---|---|---|---|
| 1 | COMPLETE, parse PASS, schema PASS | Script lolos; Verifier COMPLETE/parse PASS | UNSUPPORTED, failed checks `cefr_suitable`, `distractors_distinct` |
| 2 | COMPLETE, parse PASS, schema PASS | `EVIDENCE_NOT_IN_SCRIPT` | Verifier NOT_REACHED |

Total tiga provider calls; persistence false. HTTP 422 `generation_invalid` dilaporkan operator. Hanya metadata allowlisted dibaca/disalin; tidak mengambil PDF atau raw response privat. **Exact content-level cause tetap UNKNOWN**: tidak ada bukti untuk menentukan opsi mana yang ekuivalen, mengapa level dinilai tidak cocok, atau karakter/kata apa yang berbeda pada evidence historis. Patch tidak diklaim menyelesaikan request/material tersebut secara pasti.

## Audit dan defect yang terbukti

Active route: `routes/ai.py` → `listening_native.generate` → native PDF Generator → strict JSON/top-level schema → `canonical_candidate(..., 'script')` → local script/questions/evidence/keys → mandatory Semantic Verifier dengan PDF bytes sama → encode → existing atomic persistence.

Generator dan Verifier sudah menerima CEFR pedagogy yang sama. C2 menuntut nuanced scope/stance/qualification dan competing interpretations yang didukung sumber; distractor harus plausible tetapi hanya satu jawaban defensible. Tidak ditemukan kontradiksi kontrak yang membuktikan penolakan Verifier historis salah. Lima tipe pertanyaan tetap wajib; vocabulary/main idea/purpose dapat menilai konteks/nuansa, tetapi label C2 atau kata teknis tidak membuat soal otomatis advanced.

**False rejection whitespace direproduksi:** `generation_format.exact_evidence` hanya menggabungkan ASCII space/tab/CR/LF. Kutipan dengan NBSP (`U+00A0`), figure space, narrow no-break space dan Unicode horizontal space separators lain gagal dipetakan ke script yang hanya berbeda separator. Native route menolak sebelum Verifier, walaupun seluruh kata/punctuation sama. Defect ini independen dari private response historis.

## Perubahan minimum

1. `generation_format.py`: tambahkan fixed Unicode Zs space separators pada whitespace-only span mapper. Hasilnya selalu **substring asli script**, bukan kutipan hasil normalisasi yang disimpan. Script/passage tidak direwrite; tidak menambah/menghapus/mengganti kata, angka, case atau punctuation. Zero-width characters, soft hyphen, BOM, control characters lain, paraphrase dan noncontiguous evidence tidak difold. Panjang/schema/evidence membership tetap diperiksa. Helper bersama ini juga dipakai Reading, sehingga native Reading regression disertakan.
2. `listening_native.py`: satu checklist instruksi yang sama untuk kedua role. Bandingkan keempat opsi **berdasarkan makna**, bukan sekadar wording; dua supported paraphrases bukan distractor berbeda. Close interpretations sah hanya ketika setiap non-key dapat dieliminasi dari script. Evidence harus satu contiguous substring **script final**, maksimal 600 karakter; bukan PDF/draft lama, bukan gabungan fragmen, bukan quote dengan punctuation tambahan. Semua evidence diperiksa ulang setelah edit script.

Perubahan prompt adalah klarifikasi operasional, **bukan perbaikan semantic classifier yang terbukti**. Efeknya terhadap kualitas respons GPT belum diukur. Tidak ada keyword gate, semantic regex baru, perubahan acceptance flags atau automatic SUPPORTED. Penolakan source yang tidak memadai dan level yang tidak cocok tetap wajib.

## Red/green dan negative controls

Evidence baru: `.local-tests/listening-c2-reliability/`. Real HTTP transports diblokir sebelum import; seluruh database/provider boundaries memakai mock. Diagnostics test diarahkan ke folder baru sejak awal.

- Red awal: enam test methods, **39 failure entries**. Ini mencakup whitespace false rejection dan prompt-delivery assertions untuk checklist baru. Negative semantic/evidence controls sudah PASS sebelum patch; tidak diklaim sebagai defect baru yang diselesaikan.
- Green awal: enam methods PASS. Setelah tambahan native negative controls dan nuanced-option positive oracle, **final focused regression 147 tests PASS**, tanpa failure/error/skips.
- **696 scenarios / 24 kombinasi skill × CEFR OFFLINE PASS**; native Reading/Speaking/Writing, Validation Flexibility, Pedagogy, Evaluation Feedback, final stabilization, spoken boundaries, Audio/TTS mocks/local codec dan saved Review/History ikut diperiksa.
- Unicode spacing diuji dua arah, seluruh fixed Zs set dan ASCII wraps. Native Listening A1–C2 menerima evidence whitespace-only setelah exact source mapping; final script dan saved transcript tetap identik, grading 100 dan saved GET Review identik dengan Evaluation pada fixture.
- Paraphrase, perubahan 12→13, penghilangan negasi, case/punctuation berbeda, potongan terpisah, zero-width/BOM/soft hyphen dan whitespace yang menyisip ke dalam angka tetap tidak menjadi exact evidence. Native negative cases berhenti dengan dua Generator calls, tanpa Verifier/persistence.
- Synthetic near-equivalent options (`does not demonstrate a causal effect` / `does not establish causation`) disertai oracle negative `distractors_distinct/no_ambiguity` tetap ditolak. Shallow C2 retrieval disertai oracle negative `cefr_suitable` tetap ditolak. Unsupported PDF dan UNCERTAIN juga ditolak. Empat calls maksimum pada dua reviewed attempts.
- Synthetic close-but-distinguishable scope/causation options dengan independent test oracle SUPPORTED tidak terkena local similarity/keyword veto. Ini **bukan** hasil model/human CEFR calibration.
- Synthetic reproduction bentuk trace live tetap menghasilkan rejection tiga calls yang sama: Verifier negative attempt 1, absent evidence attempt 2, no persistence. Tidak memaksa fixture invalid menjadi PASS.

## Preservation dan risiko residual

Exact files tugas ini: `backend/app/services/generation_format.py`, `backend/app/services/listening_native.py`, `backend/tests/test_listening_c2_reliability.py` (baru), dan laporan ini. Seluruh source lain, report audit sebelumnya, historical diagnostics/ledgers/backups dan Git/index dipertahankan. Tidak mengulang broad audit/backend legacy baseline/frontend build karena tidak ada public/UI contract atau unrelated source change; hasil 147 tests adalah focused regression, bukan klaim seluruh broad suite bersih.

Model gpt-5.5, SDK retries 0, Generation call cap 4, output-token limits, five-question/type/key contract, provenance, Semantic Verifier dan Evaluation/Audio/Result/History implementation tidak diubah. Checklist menambah instruksi input, bukan menambah provider calls atau output-token budget. Tidak perlu database migration. Tidak restart server, melakukan Supabase live operations, paid API, commit/push/merge atau menghapus untracked files.

Tidak ada semantic false acceptance yang terbukti diperbaiki. Mock negative verdict membuktikan fail-closed control flow; mock positive verdict tidak membuktikan judgment GPT benar. Kata/angka/punctuation yang berbeda tetap harus diperbaiki oleh Generator dalam budget yang ada, bukan disulap mapper menjadi exact evidence. Materi yang tidak cukup untuk C2 tetap dapat dan harus ditolak.

**Layak mempertimbangkan satu controlled live retest setelah operator memastikan source terbaru loaded, Student/material/action sah, diagnostics aktif dan budget/otorisasi paid tersedia.** Bukan alasan mengulang Generation beruntun pada PDF yang sama: jika gagal, baca earliest safe reason dahulu. Belum ada bukti offline bahwa perubahan prompt meningkatkan semantic acceptance rate atau bahwa private PDF mendukung C2. Tugas berhenti tanpa operasi live.
