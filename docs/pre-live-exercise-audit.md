# ULex — final stabilization dan kesiapan controlled live test

30 Oktober 2026. Root: `D:\daniel\Semester 7\Skripsi 2\ULex`.
Branch: `feature/ulex-final-validation`. HEAD: `ceeba248281322495c5318028dbf82e21cc87255`.

**Verdict: READY FOR CONTROLLED LIVE TEST untuk perubahan source yang telah diuji offline.** Ini menggantikan verdict audit sebelumnya: dua blocker format telah diperbaiki dan invariant kritis telah lolos. Bukan full-regression sign-off, bukti loaded worker, bukti database live, atau jaminan mutu GPT A1–C2. Paid operation tetap memerlukan otorisasi tersendiri dan runtime preflight di bawah. Tidak ada operasi live dalam tugas ini.

## 1. Defect Writing: objek pembahasan bukan panjang jawaban

Sebelum: native `writing_pdf.candidate()` memanggil `writing_policy.bind_task()`. Regex `_COUNT` mencocokkan frasa `two words` di mana pun dalam objective/requirements, sehingga `Compare the meanings of two words used in the passage.` ditolak sebelum mandatory Verifier. Dua Generator calls habis tanpa review/persistence. Ini defect yang direproduksi, bukan diagnosis respons historis privat.

Sesudah:

- Native candidate tidak lagi memakai lexical `_COUNT`. Server tetap membangun instruction dan `word_policy` sendiri; proposed task/PDF tidak memasok policy yang dapat menggantinya.
- Verifier PDF yang memang sudah wajib kini mempunyai boolean **`word_policy_compatible`**, required pada strict schema. `require_supported()` mewajibkan boolean tersebut true bersama seluruh existing flags, SUPPORTED verdict/reason, dan setiap requirement supported.
- Kontrak review dari `writing_policy.NATIVE_POLICY_REVIEW` membedakan jumlah objek (`compare two words`, `give three examples`, `discuss five factors`) dari panjang respons (`Write exactly two words`, `Answer in no more than 10 words`, implicit cap atau instruksi menimpa target server).
- Konflik ditolak; ambiguitas harus UNCERTAIN/false. Flag hilang, string, null atau false tidak dapat mencapai persistence. Field true tidak dapat menimpa verdict UNSUPPORTED/UNCERTAIN atau failed grounding/CEFR flags.
- Tidak menambah regex pengecualian, provider call, retry, token budget atau model fallback. Pemeriksaan memakai existing mandatory Verifier call.
- `_COUNT` masih dipertahankan untuk helper **legacy text generation**, yang tidak dipanggil empat cabang Generation HTTP aktif. Legacy saved tasks tidak divalidasi ulang dengan flag baru. Tidak memperkenalkan tuntutan baru pada jawaban Student lama.

Contoh sebelum/sesudah: `Compare the meanings of two words used in the passage.` sebelumnya local 422; sekarang mencapai mandatory review dan dapat lolos **jika** review memastikan support/level/policy. `Write exactly two words.` harus ditolak oleh review karena task-embedded length rule, bukan dijadikan word policy baru.

Batas bukti: negative fixtures memakai oracle semantik eksplisit false/UNCERTAIN. Tes membuktikan schema, prompt, fail-closed control flow dan otoritas policy; bukan bukti GPT selalu menafsirkan instruksi panjang dengan benar. Semantic false acceptance/rejection tetap risiko model dan harus dilihat pada controlled live review.

## 2. Defect Listening: colon narasi bukan seluruhnya label

Sebelum: `listening_audio.SUSPECT` memperlakukan hampir semua prefix alfabetik sampai 40 karakter sebelum colon di awal baris sebagai speaker. Narasi berikut ditolak untuk LF maupun CRLF:

> The trial is limited.
> Its evidential scope remains individual: the account concerns one learner.

Sesudah: potential labels mengikuti bentuk nama/identifier 1–3 token, selaras dengan batas label yang memang didukung `LABEL`; bentuk malformed casing, underscore, period dan numeric identifier tetap dicurigai. Marker `Speaker` invalid dan nama title-case lebih dari tiga bagian tetap ditolak. Klausa prosa lengkap yang lebih panjang tidak otomatis dianggap speaker hanya karena mempunyai colon. Mixed format dengan prose sebelum valid label, inline labels, empty turn atau label malformed masih ditolak.

Tidak mengubah `parse_turns()` turn slicing, source script, numbers, punctuation, voice assignment, turn/chunk limits, narration grouping, TTS provider/retry behavior atau codec. Tidak mengubah legacy PDF selector. Narasi contoh diterima tanpa rewrite; Verifier, snapshot, Evaluation, saved Review dan History menggunakan string yang sama. Speech mock pada **codec MP3 lokal nyata** menerima exact narration chunks untuk LF/CRLF.

Ambiguitas residual disengaja: short prefix yang juga menyerupai nama/label, misalnya `He said:`, tetap fail-closed. Local parser tidak dapat memastikan maksud setiap prefix bahasa alami. Ini kontrak format, bukan daftar kata semantik; Generator sudah diminta tidak membuat narration headings dan memakai label dialog eksplisit. Grounding/coherence/CEFR tetap wajib diperiksa Verifier, bukan disimpulkan dari colon/grammar heuristics.

## 3. Red/green evidence

Evidence baru: `.local-tests/final-stabilization/`.

| Pemeriksaan | Sebelum | Sesudah |
|---|---|---|
| Writing/Listening boundary suite awal | 5 methods; 32 failure entries dan 1 error (`red.log`) | 5 methods PASS (`green.log`) |
| Native Storage diagnostic stage | Red: context tidak tersedia pada stage native (`diagnostic-red.log`) | Context aman tersedia; wrong operation/stage tetap tidak ditrace |
| Final focused suite | Baseline audit: 31 methods / 696 scenarios | **40 methods PASS**, termasuk **696 matrix scenarios** (`focused-complete.log`) |
| Critical invariants terisolasi | Run awal 114 methods: 58 failure entries, 3 errors | **107 targeted invariant tests PASS** (`critical-invariants.log`); dua legacy Generation fixture failures dari subset 114 tetap dicatat pada broad result |

Additional fixtures: narration/dialogue, initials/abbreviation, numeric replies, punctuation, LF/CRLF, incomplete text, malformed/ambiguous labels, bare controls, wrong key, absent evidence, unsupported/uncertain verdict, source insufficiency, privacy allowlists, immutable scores, lost acknowledgement, action recovery dan transaction failure tanpa REST compensation. Recovered action tidak mengunduh PDF atau memanggil provider kembali. Server word minimum/recommendations dan score weights tetap.

## 4. Triase critical baseline

| Kegagalan | Akar masalah yang terbukti | Perubahan / bukti |
|---|---|---|
| `test_four_skill_reliability.EvaluationMatrix` objective failures | Helper `test_phase16f1_generation.RouteTests.evaluate()` mengembalikan session untuk **semua** `get_one` calls, termasuk canonical action lookup. PATCH mock hanya mengembalikan id dan tidak menyimpan result; Listening melakukan durable reload sehingga mendapat score None dan 409. Reading dapat melihat fake action tanpa `safe_response` dan menolak binding. | Fixture sekarang table-aware: legacy session tidak mempunyai native action; PATCH memakai filter CAS dan menyimpan payload untuk reload. Expected score/status **tidak berubah**. Seluruh 100 EvaluationMatrix cases PASS. |
| Deep diagnostics `window_start` KeyError | Route fixture masih memock text extraction/chat; route sekarang native PDF, sehingga text-window fields bukan kontraknya. | Uji parity route memakai native Reading harness dan mandatory review, supported serta unsupported. Deep diagnostics on/off menghasilkan status/body/provider packets/persistence identik. Legacy selector tests tetap ada. Tidak mengarang window offsets native. |
| Phase16F.1 `score` KeyError | Efek fixture session/action dan non-durable PATCH di atas; response penolakan tidak memiliki score. | Table-aware durable fixture menyelesaikannya. `test_all_wrong_is_zero` PASS dengan score **0**, bukan mengubah expected score. |
| Replay/score pada `test_reliability_audit` | Mock satu row dipakai untuk session dan generation action, sehingga ditolak sebelum grading. | Pisahkan tabel; mock commit menghormati CAS. First score 0, same-answer retry identik 200, different-answer retry 409, satu write. Tidak ada production score/replay bypass. |
| Tambahan tiga completion security cases | Pola fake action yang sama pada `test_critical_reliability.CompletionTests`. | Table-aware read. Zero/hundred immutable, competing submission dan lost PATCH acknowledgement kembali PASS. |

Production Evaluation tidak perlu diubah untuk memperbaiki kasus-kasus ini. Owner checks, canonical binding, immutable completion, matching-input recovery dan CAS tetap diperlukan; menurunkan binding check agar fixture lama diterima akan menjadi regresi keamanan.

## 5. Defect observability tambahan yang terbukti

Native PDF fetch berjalan pada trace stage `MATERIAL_LOCATOR`, sementara `outbound_transport_diagnostics._context()` sebelumnya mengizinkan Storage span hanya pada legacy stage `PDF_EXTRACTION`. Akibatnya, Storage failure native dapat kehilangan safe transport record. Baseline test `test_actual_storage_route_correlates_listening_pdf_failure_without_status_conversion` juga mereproduksi event count 0 alih-alih 1.

Perbaikan minimum: untuk operation **SUPABASE_STORAGE_DOWNLOAD** saja, izinkan dua existing stages tersebut dan laporkan actual stage. Operation span tetap membuktikan adanya Storage I/O. Metadata operation, unrelated stages, role/skill scope, request-ID validation, environment/config gate dan field allowlist tetap berlaku. Tidak menyimpan locator, URL, PDF, raw response, exception text atau credential. Tidak mengubah HTTP status/error handling. Red test dan existing transport suite membuktikan correction; tidak mengklaim keberhasilan historical live request.

## 6. Final broad regression dan perbandingan

Baseline pembanding adalah hasil lengkap audit sebelumnya `.local-tests/pre-live-audit/after-result.json`; snapshot awal tugas memastikan source sesuai state tersebut sebelum perubahan. Critical red run baru juga direkam. Final complete result ada pada `after-complete-result.json`; tidak ada filter untuk menghapus failing Exercise tests.

| Pemeriksaan | Baseline audit | Final stabilization |
|---|---|---|
| Backend method executions | 3.435 | **3.444** |
| Backend failure entries, termasuk subtests | 371 | **191** |
| Unique failed method IDs | 302 | **131** |
| Error entries/methods | 3 | **0** |
| New failure/error IDs dibanding baseline | — | **0 / 0** |
| Resolved failure IDs / error IDs | — | **180 / 3** |
| Skipped backend tests | 0 | 0 |
| CEFR matrix | 696 scenarios, 24 combinations PASS | **696 scenarios, 24 combinations PASS** |
| Frontend | 1.299/1.301 PASS | **1.299/1.301 PASS**, dua failure hash lama yang sama |
| TypeScript / Vite | PASS | **PASS / PASS**, existing bundle-size warning |

`testsRun` menghitung executions, termasuk imported TestCase yang ditemukan ulang oleh unittest; unique failing method IDs dan subtest entries berbeda satuan. Jangan memperoleh jumlah PASS methods dengan sekadar mengurangi executions dengan unique failed IDs. Tabel memperjelas satuan ini dibanding wording ringkasan audit lama.

Final focused juga mencakup feedback Reading/Listening pada 0/20/40/60/80/100 dan productive rubric low/medium/high, Generation → Validation → Verifier → mocked atomic persistence, saved Review/History dan actual local codec dengan mocked speech. Broad run mencakup STT/lifecycle, multi-owner/session binding, native Evaluation/Review, recovery, retry/cancellation dan privacy controls. Frontend Result/History tests tetap dijalankan. Empat Admin/Dynamic Chapters modules di luar cakupan Exercise tidak dijalankan; seluruh 159 Exercise/security/reliability modules yang tersedia dimasukkan. Tidak ada real service test.

### Sisa baseline failures: tetap FAIL, tidak disembunyikan

Inventory per test ID dan evidence kelompok: `.local-tests/final-stabilization/triage.json`. Tracebacks penuh ada di final result/log.

| Kelompok | Failure entries | Klasifikasi dan dampak |
|---|---:|---|
| Legacy HTTP / native boundary fixtures | 99 | Fixture memock extraction/chat, legacy payload atau recovery contract; active HTTP route sekarang memakai native PDF + Responses. Beberapa berhenti pada transport guard atau contract sebelum business assertion. Outdated fixture coverage; non-blocker untuk satu current-native controlled retest karena current-native success/failure/recovery controls terpisah PASS. Tetap blocker untuk full regression sign-off. |
| Preservation hashes, inventory dan obsolete reconstruction | 80 | Mengharapkan source/allowlist lama, 9 migrations tanpa 010/011, atau anchor lexical gate yang telah dihapus. Tidak diganti hash-nya dan tidak dihapus. Non-blocker scoped live; test maintenance debt tetap terbuka. |
| Session/action/durable reload fixture lain | 10 | Constant `get_one` row meniru action/session atau PATCH tidak durable, pola yang sama dengan critical repro. Belum dimigrasikan semua; tidak menjadi alasan melemahkan production binding. Current-native equivalents dan corrected critical invariants PASS. |
| Feedback lama mengharapkan blank string | 1 | Safe neutral message untuk detail Writing yang tidak dapat diverifikasi menggantikan blank; score 0 dan absent detailed review tetap. Expected presentation usang. |
| Sequential requirement numbering | 1 | Test lama mengharapkan `1. Explain plants.` ditolak, sedangkan approved formatting layer sekarang menghapus numbering sequential sebelum review. Unknown fields/malformed lists tidak dibuat sah. |

Klasifikasi fixture menerangkan mismatch test terhadap kontrak saat ini; bukan klaim bahwa setiap kemungkinan jalur legacy/model live sudah sehat. Exact earliest failure pada setiap subcase legacy tidak direka dari status 500. Tidak ada **UNKNOWN pada empat kelompok critical yang diminta**. Luasnya legacy test debt tetap harus dibereskan untuk rilis penuh; audit ini tidak mengklaim full suite PASS.

Dua temporary preservation failures tambahan sempat muncul setelah perubahan SUSPECT. Adapter test baru membalik **hanya exact reviewed source fragment** ke bytes sebelumnya, lalu tetap memakai approved digest lama. Hash normalisasi cocok persis dengan snapshot awal tugas; tidak ada rebaseline hash. Negative test mengubah sample rate dan tetap ditolak. Dua failures tersebut tidak ada pada final run. Historical evidence/hash files tidak diubah.

## 7. Status 24 kombinasi dan batas kualitas

| CEFR | Reading | Listening | Speaking | Writing |
|---|---|---|---|---|
| A1 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| A2 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| B1 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| B2 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| C1 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| C2 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |

696 synthetic contract scenarios memakai dua source fixtures: per level Reading/Listening 30, Speaking/Writing 28. PDF bytes yang sama mencapai kedua role; actual profile level mengalahkan stale browser B1; required schema/flags, wrong key, ambiguity, unsupported inference, insufficient source, absent evidence, binding dan provider budget diuji. Matriks membuktikan control flow dengan oracle mock, bukan CEFR accuracy respons GPT.

CEFR pedagogy tetap sama untuk Generator/Verifier: A1–A2 concrete/explicit meaning, B1 relationships/reasons, B2 viewpoints/linked interpretation, C1 nuance/stance/rhetoric, C2 scope/commitment/register/evidential limits yang didukung materi. Tidak ada C2 auto-acceptance, silent downgrade atau vocabulary keyword gate baru. Source sederhana tetap boleh ditolak jika tidak mendukung tuntutan level. Tidak menganggap fixture sintetis sebagai isi private Daily Testing PDF.

## 8. Grounding, skor dan compatibility yang dipertahankan

- Semua skill memakai native canonical PDF pada active HTTP generation. Tidak ada fallback local text extraction. Legacy helpers/readers tetap untuk kontrak lama.
- Reading/Listening lima MCQ, empat opsi, key dan exact visible/audible evidence tetap. Semantic Verifier fail-closed, source grounding, CEFR, uniqueness dan provenance tidak dihapus.
- SDK retries 0; Reading/Listening/Speaking Generation maksimal 4 provider calls, Writing maksimal 3. Model roles gpt-5.5 dan output-token budgets tidak diubah. Objective grading tidak memanggil GPT.
- Speaking authoritative STT receipt/media/action/lifecycle dan transcript-based rubric tetap; tidak mengklaim acoustic pronunciation assessment. Writing score aggregation/word minimum/recommended ranges tetap. Tidak mengubah bobot atau answer key.
- Result/History public shapes tidak berubah. Flag Writing baru hanya ephemeral provider review, bukan field database/public response/saved task. Saved tasks lama tidak perlu diubah agar mempunyai flag itu.
- CRLF patch sebelumnya tetap; text/evidence/snapshot hashes tidak dinormalisasi diam-diam. Tidak mengubah Reading/Speaking implementation, feedback implementation, frontend, SQL, Dynamic Chapters/Admin/UML atau historical artifacts pada tugas ini.

## 9. Exact files tugas stabilization ini

Production:

1. `backend/app/services/writing_policy.py` — shared native policy-review instruction; legacy helper diberi scope jelas.
2. `backend/app/services/writing_pdf.py` — mandatory semantic word-policy flag; hentikan lexical gate pada native candidate.
3. `backend/app/services/listening_audio.py` — bounded potential label shapes; narration clause colon tidak otomatis label.
4. `backend/app/core/outbound_transport_diagnostics.py` — safe native Storage stage mapping.

Tests/support:

5. `backend/tests/test_final_stabilization_boundaries.py` (baru) — red/green, strict flags, all-level colon/word-object cases, saved flow/audio codec, recovery/transaction and diagnostic scope.
6. `backend/tests/test_writing_native_pdf.py` — valid fixture mengikuti new required Verifier field.
7. `backend/tests/test_pre_live_line_endings.py` — dua known-limitation probes menjadi current regression assertions setelah defect terbukti diperbaiki.
8. `backend/tests/test_phase16f1_generation.py` — table-aware legacy Evaluation fixture dan durable CAS commit.
9. `backend/tests/test_reliability_audit.py` — table-aware replay fixture, same/different-answer checks dan satu write.
10. `backend/tests/test_deep_generation_diagnostics.py` — current-native route parity tanpa fabricated text window.
11. `backend/tests/test_critical_reliability.py` — completion fixture tidak meniru canonical action.
12. `backend/tests/tts_reuse_test_support.py` — compose exact reviewed label-shape adapter sebelum approved hash lama.
13. `backend/tests/spoken_label_test_support.py` (baru) — reversible exact fragment, unknown edits tetap ditolak.
14. `docs/pre-live-exercise-audit.md` — laporan ini.

Evidence baru hanya pada ignored `.local-tests/final-stabilization/`, termasuk salinan laporan sebelum update, before snapshot, red/green logs, critical-before/after logs, final results, frontend results, triage dan preservation verification. Branch/HEAD/index tetap; seluruh non-scope existing files dan 1.313 existing diagnostic files dibandingkan terhadap snapshot awal.

## 10. Risiko residual dan runtime preflight minimum

1. Semantic word-policy interpretation, PDF support, unique answer, nuanced distractor dan CEFR quality belum dibuktikan dengan GPT live. Mock flag true bukan bukti makna benar; correlated Generator/Verifier error masih mungkin.
2. Short label-shaped narration prefixes tetap ambigu dan ditolak. Parser heuristics tidak menjamin semua spoken English atau grammar/coherence; complete claims tetap harus direview model.
3. Dedicated sentence splitter sebelumnya bisa membuat saved single-actual-sentence script lama yang lolos karena abbreviation count gagal decode ulang. Prevalensi live **belum diperiksa**; sesi yang memenuhi kontrak diuji, tidak ada backfill/rewrite atau bypass.
4. Runtime worker belum di-attest pada tugas ini. Disk/fresh test process bukan bukti server memakai code baru. Tidak restart server.
5. Tidak perlu database migration untuk perubahan ini. Local SQL 008/009 tidak berubah; operator sebelumnya membuktikan penghilangan lexical gates tertentu, bukan seluruh effective deployed 009. Pastikan deployed persistence/review/RLS compatibility sesuai existing read-only preflight bila evidence belum tersedia. Migration 010/011 tidak dijalankan ulang.

Sebelum paid retest: operator memastikan proses/port yang benar, melakukan restart manual bila worker masih kode lama, lalu loaded-source/config attestation dan GET health. Pastikan schema Verifier Writing terbaru dan diagnostic stage mapping loaded; authentic Student/session/material/action valid; diagnostics allowlisted aktif. Jangan mencetak JWT/PDF/script privat. Tidak perlu full regression ulang bila tidak ada perubahan baru.

Setelah prasyarat dan otorisasi paid test: satu Listening C2 memakai material terotorisasi, berhenti pada earliest rejection dan baca diagnostics sebelum retry; jika berhasil, Audio → Evaluate → Result → History di session yang sama. Lalu satu Writing source-dependent task untuk memeriksa visible requirements/server word policy dan saved result. Speaking satu controlled recording/STT/evaluation hanya dalam budget terpisah; Reading C1/C2 retest terarah bila ada prompt/source change. Tidak memberi izin 24 paid calls dari 24 mock PASS.

Dua exact historical Listening script causes tetap **UNKNOWN** (`8862dd39-be6d-4509-a0ee-50497ffa30a7`, `71f62bfd-fab7-496d-add5-91a15a3f1a6c`): tidak ada raw response untuk menetapkan subcause. Perbaikan format ini tidak menjamin private material yang sama akan lolos Semantic Verifier.

**Status akhir: READY FOR CONTROLLED LIVE TEST, setelah runtime/auth/database prerequisites yang belum dibuktikan dipenuhi. Full regression tetap belum bersih; 191 baseline failure entries terbuka.** Tidak melakukan paid API, Supabase live operation, migration, restart, commit/push/merge atau penghapusan untracked files.
