# Investigasi Native Listening script termination — 30 Oktober 2026

Root `D:\daniel\Semester 7\Skripsi 2\ULex`, branch `feature/ulex-final-validation`, HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

**Akar masalah request berulang: UNKNOWN.** Ada defect parser yang direproduksi dan diperbaiki, tetapi tanpa raw candidate tidak dapat diatribusikan ke request terbaru. Tidak memberikan verdict READY dari synthetic tests.

## Bukti request yang tersedia

Safe local trace `557e0562-f3c5-406b-93c9-278a2d0f7d6e` cocok dengan laporan operator:

- Dua calls, keduanya Generator COMPLETE, JSON parse PASS dan top-level schema marker PASS.
- Kedua attempts: `SCRIPT_INVALID` → `SCRIPT_INCOMPLETE_SENTENCE` → `TRAILING_UNTERMINATED_TEXT`.
- Kedua Verifier NOT_REACHED; persistence false. HTTP 422 `generation_invalid` dilaporkan operator.
- Metadata lama tidak memiliki panjang script, kategori ending atau raw candidate. Tidak membaca raw response/PDF privat dan tidak mengambil data dari Supabase.

COMPLETE/JSON PASS tidak membuktikan bahwa isi string script lengkap secara bahasa. Schema marker ini juga bukan bukti semua local question/evidence checks telah tercapai, karena script ditolak lebih dahulu. Tidak ada metadata provider-incomplete yang tercatat, sehingga ordinary explicitly reported token-budget exhaustion tidak terbukti pada request ini. Tetap tidak dapat mengecualikan model menghasilkan fragment di dalam JSON yang lengkap atau false rejection parser.

## Audit jalur dan batas

1. Route memilih private canonical PDF bytes, kemudian `listening_native.generate()` meminta satu complete structured candidate: objective, script, lima questions, empat options, keys, evidence dan explanations.
2. Responses payload: model gpt-5.5, strict JSON schema, `store=false`, `truncation=disabled`, reasoning low; Generator `max_output_tokens=7000`, Verifier 3000; SDK retries 0, Generation maksimal empat provider calls. Tidak mengubah konfigurasi ini.
3. `request()` memeriksa `status=completed`, `error=None`, `incomplete_details=None`, lalu menuntut tepat satu output text dan strict JSON parse. Explicit incomplete envelope ditolak sebagai service failure sebelum script parsing; mocked regression membedakannya dari complete JSON dengan truncated script.
4. `canonical_candidate()` hanya memetakan evidence whitespace ke exact source span. Script dipertahankan identik. `strict()` JSON parsing tidak memotong string. `text()` dan `listening_spoken.inspect_script()` **menolak** script di atas 3000 karakter; tidak menjalankan `script[:3000]` atau sentence trimming.
5. `_units()` mengumpulkan exact source spans; boundary whitespace hanya membatasi spans, bukan menulis ulang snapshot. Pending text pada EOF/paragraph ditolak. `narration_chunks()` menggabungkan adjacent spans, memeriksa gap hanya whitespace, maksimal enam chunks. Dialogue strips hanya boundary whitespace setiap utterance dan tidak mengubah isi spoken text.
6. Native validation, Verifier, encode/persistence, Audio dan saved Review memakai script yang sama. Tidak ditemukan transformasi internal yang memotong kata atau kalimat terakhir pada jalur aktif yang diperiksa. Artificial sliced fixture memang ditolak, tetapi slice tersebut bukan operasi source aktif.

### Hubungan 3000 karakter, lima soal dan 7000 tokens

3000 adalah maksimum string script, **bukan** target yang harus dipenuhi dan bukan batas keseluruhan JSON. Lima soal juga memerlukan empat opsi, evidence, explanation dan empat option explanations. Jumlah maksimum karakter pada seluruh string fields schema adalah 26.060 sebelum JSON syntax/escaping; semua maxima tidak wajib diisi. Karakter tidak identik dengan provider tokens, dan tidak ada token-usage/length metadata historis untuk menentukan tekanan budget yang sebenarnya. Tidak ada bukti kontradiksi yang membuat setiap candidate valid mustahil muat dalam budget 7000; juga tidak dapat menjamin semua kombinasi panjang maksimum muat.

Hipotesis bahwa model memotong script untuk memenuhi maxLength atau menghabiskan token budget **belum terbukti**. Parameter `truncation=disabled` di payload dan JSON yang lengkap tidak menjadi sertifikat semantic/sentence completeness. Tidak menaikkan token budget untuk menutupi penyebab yang belum diketahui.

## Defect parser yang terbukti

`_END` sebelumnya menggabungkan terminator ASCII dengan daftar penutup terbatas: ASCII quotes, right smart quotes, `)` dan `]`. Kalimat lengkap yang memakai penutup lain, misalnya:

> The reviewer said, «The next trial is necessary.»

memiliki titik yang sah sebelum `»`, tetapi matcher berakhir di titik dan melihat karakter berikut bukan whitespace. Match dilewati; tail sampai EOF dianggap `TRAILING_UNTERMINATED_TEXT`. Kegagalan juga direproduksi pada `›`, closing Japanese quotes dan full-width brackets, baik narration maupun dialogue. Ini gap **keluarga closing punctuation**, bukan bukti specific private response memakai salah satu glyph tersebut.

Perbaikan: kenali penutup melalui Unicode general categories **Pe/Pf**, ditambah ASCII quote yang tidak diklasifikasikan sebagai closing category. Terminator `.`, `!`, `?` yang sudah ada tetap wajib; penutup hanya diperluas sampai akhir span. Tidak menambahkan titik, menghapus fragment, mengganti punctuation atau mengubah script. Existing abbreviation/initial/decimal/numeric reply, quoted attribution dan spaced ellipsis behavior diregresi.

## Kontrak Generator dan observability

Prompt lama eksplisit meminta terminal punctuation untuk dialogue turns, sementara narration hanya diminta complete natural English. Prompt kini menegaskan terminal punctuation untuk narration sentences **dan** dialogue turns. Prompt juga menegaskan ceiling bukan target, memilih script ringkas sesuai sumber/CEFR, menyediakan ruang untuk lima soal/JSON, dan tidak memotong kalimat atau menambah unsupported filler demi panjang. Ini alignment kontrak format/budget, bukan klaim terbukti bahwa prompt lama menyebabkan request historis gagal. Tidak menambahkan minimum panjang, cap lebih kecil, silent level downgrade atau provider retry.

Dua field diagnostik baru, hanya enum allowlisted per attempt:

- `script_length_bucket`: NOT_TEXT, BELOW_1000, FROM_1000_TO_1999, FROM_2000_TO_2799, NEAR_LIMIT_2800_2999, AT_LIMIT_3000, OVER_LIMIT.
- `script_ending_category`: NOT_TEXT, EMPTY, ASCII_TERMINATOR, TERMINATOR_WITH_CLOSERS, OTHER_PUNCTUATION, WORD_OR_NUMBER, OTHER.

Shape diamati setelah top-level candidate schema dan sebelum canonicalization/validation. Tidak menyimpan exact length, character/glyph, words, snippets, PDF, raw response, offsets atau credentials. Arbitrary values diabaikan, observability failure tidak mengubah acceptance. Existing reason/subreason tetap dipertahankan; field baru tidak ditambahkan secara retroaktif ke trace lama atau dijadikan acceptance gate.

Bucket near-limit + WORD_OR_NUMBER kelak dapat menunjukkan kondisi yang perlu diperiksa, tetapi **tidak** membuktikan truncation. Complete sentence tanpa punctuation dan fragment yang benar-benar terpotong bisa mempunyai shape yang sama; grammar tidak bisa dipulihkan dari enum ini.

## Reproduksi dan hasil

Evidence baru: `.local-tests/listening-termination/`; denied real HTTP transports sebelum import, provider/database mocks dan codec lokal saja. Tidak mengulang broad baseline/front-end build karena public/UI contract tidak berubah.

| Fixture / kondisi | Hasil yang dipertahankan |
|---|---|
| Complete sentence dengan supported ASCII/smart quotes | PASS sebelum/sesudah; exact source spans |
| Complete sentence dengan Unicode Pe/Pf closers setelah `. ! ?` | Sebelum false rejection; sesudah PASS tanpa rewrite |
| Truly cut clause `The next trial will establish whether` | Ditolak, trailing unterminated |
| Grammatically complete fixture `The next trial begins tomorrow` tanpa terminator | Tetap ditolak sesuai kontrak format; bukan otomatis dianggap truncation |
| Final Unicode ellipsis / semicolon / colon | Tetap konservatif ditolak; tidak diasumsikan selesai dan tidak diberi titik otomatis |
| Text fragment dengan closing quote tetapi tanpa terminator | Tetap ditolak |
| Fragment yang diberi titik namun tidak lengkap secara makna | Local formatting dapat lolos; negative mandatory semantic oracle tetap menolak. Punctuation bukan grammar certificate |
| 600 / 1800 / 2800 / 2999 / 3000 karakter complete fixtures | Exact canonicalization/JSON roundtrip; spans dan semua kata terjaga |
| 3001 karakter | Ditolak sebagai SCRIPT_LENGTH, bukan dipotong |
| Tepat 3000 dengan quoted complete ending / incomplete tail | Complete diterima; cut tail ditolak sebelum Verifier pada semua enam level |
| Artificial internal slicing | Fixture ditolak; tidak ditemukan slicing itu di production path |
| API incomplete envelope vs completed JSON dengan incomplete script | Service failure sebelum parser vs local SCRIPT_INVALID; keduanya tidak persist |

Exact-boundary fixtures memakai report sintetis beserta deliberate whitespace padding untuk menguji character limit. Ini **bukan** contoh mutu/kealamian C2. Full candidates memiliki objective, lima soal dengan blueprint per level, empat opsi, evidence dan key. Mock Verifier SUPPORTED hanya menguji flow; bukan bukti grammar, CEFR atau grounding model benar.

- Red awal: **7 test methods**, 12 failure entries dan 17 errors. Mencakup false rejection family closers, blocked native/audio flow dan missing shape metadata. Existing valid/cutoff boundary controls dijalankan juga; tidak semuanya gagal sebelum patch.
- Green awal: **7 methods PASS**. Setelah tambahan metadata boundary/semantic veto dan exact-3000 native cases, **final focused regression 156 tests PASS**, nol failure/error/skip.
- **696 scenarios / 24 kombinasi skill × CEFR OFFLINE PASS**; Listening narration/dialogue pada A1–C2, valid/invalid endings, inherited abbreviation/numeric reply/CRLF/colon/Unicode evidence whitespace regressions.
- Audio dengan **actual local MP3 encode/decode dan mocked speech provider** menerima planned chunks/turns persis, termasuk Unicode closers. Saved Evaluation/Review/History transcript identik; no change to keys atau scoring.
- PDF/CEFR/evidence/ambiguity negative verdicts tetap veto. Native success dua calls; local incomplete dua Generator-only attempts; semantic failure maksimal empat calls. No extra budget/retry.

## Exact files dan preservation

1. `backend/app/services/listening_spoken.py` — Unicode closing family, bounded shape classifier; terminal/pending checks tetap.
2. `backend/app/services/listening_native.py` — format/length guidance dan optional safe shape observation.
3. `backend/app/core/listening_generation_diagnostics.py` — dua bounded enum fields/events.
4. `backend/tests/test_listening_script_termination.py` — full candidate/length/ending/native/audio/diagnostic regressions, baru.
5. `docs/listening-script-termination-investigation.md` — laporan ini, baru.

Tidak mengubah `listening_narration.py`, `generation_format.py`, legacy PDF selector, models/configuration/token limits, database/public snapshot schema, Evaluation/Result/History implementation, atau source skill lain. Tidak perlu migration. Branch/HEAD/index dan existing files di luar scope dibandingkan terhadap before snapshot; historical diagnostics/ledgers/backups tidak ditulis ulang. Tidak restart, commit/push/merge, Supabase live operations, paid API atau penghapusan untracked files.

## Kesimpulan dan yang belum bisa dibuktikan

**Defect parser family closers terbukti; akar masalah exact request terbaru dan penyebab berulang tetap UNKNOWN.** Tidak ada bukti internal string truncation, dan tidak ada bukti bahwa failure terjadi tepat pada limit. Metadata historis cukup menentukan stage/reason/call count, tetapi tidak membedakan seluruh model-generated incomplete text dan parser false rejection.

Tidak menyarankan retry beruntun atau menyatakan READY dari mock PASS. Backend belum direstart atau di-attest memuat perubahan ini. Tanpa raw candidate yang diperlakukan secara privat, metadata shape baru pada kejadian berikutnya, atau evaluasi GPT/live yang diotorisasi terpisah, tidak dapat menetapkan karakter akhir sebenarnya, completeness makna, tekanan token budget aktual, maupun kualitas C2/kelayakan private PDF. Tugas berhenti pada source fixes dan offline evidence ini.
