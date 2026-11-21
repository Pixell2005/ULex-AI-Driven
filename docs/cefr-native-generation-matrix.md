# CEFR A1–C2 pada empat skill — investigasi Generation offline

28 Oktober 2026. Branch `feature/ulex-final-validation`; basis
`6ac604188ee831c8d6af8d4ff966477c27ae4df6`.

**Kesimpulan:** C2 Reading terbukti ditolak Semantic Verifier atas kesesuaian CEFR;
exact reason C2 Listening historis tetap UNKNOWN. Tidak ditemukan coding defect
propagasi CEFR yang dapat dibuktikan pada24 kombinasi. Tidak ada acceptance gate,
model atau level yang dilonggarkan berdasarkan dugaan. Perubahan aplikasi hanya
menutup blind spot diagnostics pada native Listening. Ini **bukan** klaim semua
level telah berhasil dengan GPT-5.5 nyata atau kualitas akademiknya terverifikasi.

## 1. Bukti request C2

### Reading

Request `5a6813a0-fdfc-49cd-bfac-a4b44c2c6bd6`, trace start28 Oktober22:20:40 WIB:
backend-resolved CEFR C2, HTTP422 generation_invalid,4 provider-call starts,
durable_action_found=false dan persistence tidak dicapai.

| Attempt | Generator envelope/JSON/schema | Verifier envelope/JSON | Verdict | First recorded rejection | Failed checks |
|---|---|---|---|---|---|
| 1 | COMPLETE/PASS/PASS | COMPLETE/PASS | UNSUPPORTED | VERIFIER_REJECTED | cefr_suitable, reading_suitable |
| 2 | COMPLETE/PASS/PASS | COMPLETE/PASS | UNSUPPORTED | VERIFIER_REJECTED | cefr_suitable |

Klasifikasi **CONFIRMED: SEMANTIC_VERIFIER_REJECTION**, bukan vocabulary atau
partial-detail gate, bukan JSON/schema failure. Model menilai task belum memenuhi
CEFR yang diminta. Metadata tidak membuktikan apakah judgment itu secara akademik
benar, candidate terlalu sederhana, prompt terlalu ketat, atau source insufficient.
Tidak ada raw candidate/verdict rationale yang boleh diarang dari flags tersebut.

### Listening

Request `0ba25d0c-8b4b-4417-8177-6d1a24d2e39e`, trace start28 Oktober22:23:31 WIB:
backend CEFR C2, HTTP422 generation_invalid,4 call starts pada dua attempts,
per-attempt provider-return flag/status success, tanpa persistence.

Exact predicate/verdict/failed flags **UNKNOWN**. Old native Listening menelan
ValueError/TypeError/KeyError dan semantic rejection melalui continue tanpa reason.
Dengan alur source yang diperiksa,4 starts mengindikasikan2 Generator +2 Verifier;
kedua candidate melewati local script/question validation sebelum Verifier. Ini
inferensi source, bukan per-role historical receipt. Per-attempt returned/success
tidak membuktikan semantic acceptance. Setelah Verifier masih mungkin parsing,
verdict-schema atau negative semantic result; metadata lama tidak membedakannya.

Trace mengidentifikasi material/action dan recovery check, tetapi tidak menyimpan
canonical PDF fingerprint atau prompt asli. Nama material Daily Testing/Chapter2
dan file Maria daily routine berasal dari laporan user. File dengan nama persis
`Materi_Dummy_Unit3_Daily_Routine.pdf` tidak ditemukan dalam pencarian lokal folder
skripsi/project yang dilakukan. Tidak ada Storage download untuk memastikannya.
Fixture baru bertema routine bersifat **sintetis**, bukan salinan PDF private itu.

B1 empat skill sukses serta History terakhir aman adalah bukti manual user. C2
Speaking/Writing belum diuji live; tidak diasumsikan rusak karena Reading/Listening422.

## 2. CEFR propagation dan source of truth

| Boundary | Implementasi yang diperiksa | Hasil |
|---|---|---|
| Update level | review_level_recommendation SQL memperbarui profiles.cefr_level | Source SQL lokal; tidak mengecek deployment/profile live |
| React state | AppContext membaca active profile; Exercise memakai user.level | Tidak hardcode B1. Tidak ada bukti realtime refresh profil setelah Admin update; UI state bisa sementara stale |
| Cache/action key | Exercise key berisi owner/action/material/skill/**level** | Tidak reuse cache lintas level ketika React state sudah berubah |
| Backend | routes/ai.py mengambil Active profile dan actual cefr_level tiap request | Browser body.level bukan otoritas Student. Profil invalid ditolak409, bukan fallback B1 |
| Recovery/persistence | context.p_level berasal dari resolved profile; SQL assert_generation_access/recover_generated_practice membandingkan profile/action level | Action lama dengan level berbeda ditolak, bukan diam-diam di-rebind |
| Generator | Reading/Listening mengirim level+LEVELS[level] rule; Speaking mengirim cefr+CEFR[level]; Writing mengirim cefr+LEVELS rule+word policy |24 positive cases memeriksa payload actual SDK dari ASGI route |
| Verifier | Keempat skill menerima actual level/cefr dan candidate/student-visible task | Verifier Reading/Listening tidak membawa seluruh descriptor LEVELS dalam packet; bergantung named CEFR. Ini risiko interpretasi, bukan defect yang telah terbukti |
| Saved task | Native envelope/session/action level diperiksa pada loading/projection | Matrix menguji penolakan stale saved binding pada setiap skill/level |

Positive matrix sengaja mengirim browser level B1 pada seluruh request, sementara
profile mock berubah A1–C2. Public response dan kedua role packets selalu memakai
actual profile level. Profile invalid/action UUID malformed ditolak sebelum provider.
Mock binding checks bukan bukti deployed DB transactions/RLS; local SQL dibaca saja.

Referensi: `frontend/src/context/AppContext.tsx`, `frontend/src/pages/student/Exercise.tsx`,
`frontend/src/lib/practice-generation.ts`, `backend/app/routes/ai.py`,
`supabase/migrations/006_critical_reliability.sql` dan native saved-task readers.

## 3. Progresi yang memang dikonfigurasi

| CEFR | Reading/Listening rule dan allowed types | Speaking expected response | Writing target kata |
|---|---|---|---|
| A1 | Kalimat pendek/fakta eksplisit; detail, main_idea, vocabulary, sequence, purpose | Deskripsi konkret singkat, tanpa argumen abstrak |20–40 |
| A2 | Kalimat sederhana terhubung, urutan/tujuan eksplisit; types sama A1 | Deskripsi/penjelasan sederhana dengan alasan konkret |40–70 |
| B1 | Teks keseharian terhubung, contextual vocabulary, cause/effect dan moderate inference | Penjelasan, alasan, contoh dan modest comparison |80–120 |
| B2 | Teks kompleks, distractor masuk akal, implied meaning; detail, main_idea, vocabulary, purpose, inference | Developed comparison/discussion dan moderate abstraction |140–190 |
| C1 | Bahasa nuanced, subtle distractors; interpretation, main_idea, vocabulary, purpose, implication | Organized synthesis/evaluation sesuai source |220–260 |
| C2 | Dense nuanced language, higher-order interpretation/implication; types sama C1, kualitas tuntutan lebih tinggi | Precise synthesis/critical evaluation; complex organization jika berguna |260–320 |

Reading mengizinkan distribusi types fleksibel dari allowed set; Listening masih
mewajibkan satu dari setiap lima requested types. Minimum Writing submit20 kata
untuk seluruh level; recommended range bukan batas wajib, maksimum atau score penalty.
Speaking1–4 requirements, task1000/context1200 karakter dan satu rekaman2–120 detik
berlaku untuk semua level. Writing1–4 requirements dan visible context dipertahankan.

Policy progression/transmission sudah diuji, **bukan automatic certification** bahwa
setiap task nyata berada di CEFR tersebut. Topic sederhana bukan larangan otomatis
untuk C1/C2. Challenge bisa berupa phrasing/comprehension/inference yang didukung
atau evaluation terhadap batas evidence; tidak boleh menambahkan fakta, motivasi,
sebab, teori atau perbandingan yang tidak disediakan. Jika source tidak mendukung
task berkualitas pada level diminta, fail-closed tetap benar; tidak downgrade ke B1.

Risiko yang dicatat tanpa speculative patch:
- Five-type Listening blueprint dapat membatasi materi sempit di level mana pun.
  Empat historical calls justru menunjukkan candidate C2 sempat lolos blueprint;
  karena itu tidak boleh dinamai penyebab aktual hanya dari kemungkinan ini.
- Remaining main-idea/cause/inference lexical gates Reading dapat menolak variasi
  explanation. Trace C2 yang ada tidak menunjukkan kegagalan gates tersebut.
- Source sederhana mungkin cukup untuk satu task produktif tetapi tidak lima MCQ
  advanced yang distinct. Character/time bounds juga membatasi elaboration.
- Verifier dapat salah menilai CEFR; flags saja tidak membuktikan false rejection.

## 4. Perubahan minimal yang diterapkan

**PROVEN DEFECT (observability):** Listening tidak mencatat rejection boundary.
Ditambahkan `listening_native` pada existing request trace, maksimal dua attempts,
role, envelope/parse/schema states, fixed rejection enums, verdict/failed flags,
provider-call count, accepted dan persistence-reached. Unknown errors menjadi
UNKNOWN_VALIDATION; tidak stringify exception atau menyimpan private text.

Tidak ada perubahan acceptance predicate/prompt/LEVELS/schema/CEFR mapping. Return
condition accepted() dan provider schedule tetap sama; observer failure tidak
mengubah success maupun rejection. Tidak ada reading diagnostics behavior change.
Source hooks pada native Listening dan Reading-only hook yang sudah ada tetap
terpisah; route tambahan hanya `elif body.skill == listening` untuk persistence.

Model GPT-5.5 semua role dipertahankan. Native PDF bytes yang sama dikirim Generator
dan Verifier, SDK retries0; Reading/Listening/Speaking max4, Writing max3 calls tetap.
Writing/Speaking evaluation contracts, MCQ scoring, authorization dan results tidak diubah.

Status per skill:

| Skill | Status kode / observasi | C2 dan level lain |
|---|---|---|
| Reading | **NO DEFECT FOUND** pada propagation; **RISK ONLY** untuk residual style/prompt ambiguity | C2 Verifier rejection terbukti; academic validity judgment UNKNOWN. Gates umum bisa memengaruhi level lain |
| Listening | **PROVEN DEFECT** pada missing diagnostics; exact historical422 **UNKNOWN** | Observability diperbaiki semua level; tidak ada CEFR-specific acceptance fix yang dibuktikan |
| Speaking | **NO DEFECT FOUND** pada investigated Generation path | Live C2 belum diuji; fail cefr/source/context tetap mungkin, bukan bukti bug |
| Writing | **NO DEFECT FOUND** pada investigated Generation path | Live C2 belum diuji; unsupported requirements/context/CEFR tetap dapat ditolak |

## 5. Offline matrix dan batasnya

**360 parameterized scenarios**,24 level/skill cells, dua synthetic source families
(individual university routine dan voluntary bus-policy pilot yang lebih kompleks).
Setiap cell: valid, unsupported source verdict, CEFR negative verdict, invalid schema,
bad action UUID, invalid profile CEFR dan stale canonical binding. Reading/Listening
juga wrong-key controls. MCQ keys sengaja diputar di fixture; tidak ada answer-position
shuffle implementation baru. Productive skills tidak dipaksa mempunyai MCQ keys.

Fixtures mempunyai level-specific passages/scripts dan productive challenge prompts.
Tests memakai actual ASGI routes + SDK MockTransport, synthetic profile/DB/Storage,
in-memory generated PDFs. Verifier results adalah **explicit synthetic oracles**;
tests tidak mengukur comprehension GPT atau independent expert CEFR calibration.

| Level | Reading | Listening | Speaking | Writing |
|---|---|---|---|---|
| A1 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| A2 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| B1 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| B2 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| C1 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |
| C2 | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS | OFFLINE PASS |

Setiap Reading/Listening cell16 scenarios; setiap Speaking/Writing cell14 scenarios.
Semua24 cell **NOT VERIFIED untuk real-model academic quality/reliability**.
Existing B1 live PASS tetap bukti user; C2 Reading/Listening422 tidak diganti menjadi
live PASS oleh hasil mocked matrix ini.

Matrix suite juga menguji progression policies, distinct all-level descriptors,
Listening diagnostic parse/schema/local rejection, privacy/allowlists/bounds dan
observer failure parity. **82 existing affected tests PASS** (Reading native/new
diagnostics/partial-detail, Listening native, Speaking native, Writing native PDF).
Seluruh run **REAL_NETWORK_ATTEMPTS=0**. Tidak mengulang full historical suite.

Exact files changed:

```text
backend/app/core/listening_generation_diagnostics.py       (new)
backend/app/services/listening_native.py                  (diagnostic hooks only)
backend/app/routes/ai.py                                 (Listening persistence hook only)
backend/tests/fixtures/cefr_native_materials.py            (new synthetic material cases)
backend/tests/test_cefr_native_generation_matrix.py       (new parameterized matrix)
docs/cefr-native-generation-matrix.md                     (new report)
```

## 6. Runtime, missing evidence dan next action

Preflight menemukan backend worker25348 dengan launcher33924, listener127.0.0.1:8000,
tanpa reload. Agent tidak restart/menghentikan proses. Perubahan diagnostics di disk
**belum diattest termuat pada worker tersebut**; offline subprocess bukan proof
loaded runtime. Tidak ada .env change atau UI error-contract change.

Jangan repeat paid Generation sekarang. Review bukti dan existing material secara
akademik terlebih dahulu. Untuk Listening, missing evidence minimum adalah role/
attempt envelope/parse/verdict/failed-check reason yang tidak direkam historical
request. Instrumentasi baru tidak bisa memulihkan data yang tidak disimpan. Jika
safe reason artifact lain sudah ada, gunakan itu; bukan menebak dari422.

Jika kelak operator secara terpisah mengotorisasi pengujian, pastikan idle dan
muat source diagnostics pada backend secara manual terlebih dahulu. Baru satu
bounded request yang disetujui; tidak ada retry berulang/budget increase. Tidak ada
live test diperlukan untuk membuktikan controller offline yang sudah lulus; live
atau expert validation tetap diperlukan sebelum mengklaim actual model reliability
dan kesesuaian akademik A1–C2 pada materi nyata. Itu tidak dilakukan pada tugas ini.

Jika akhirnya material terbukti insufficient, pesan yang disarankan adalah
penjelasan bahwa task belum lolos kesesuaian CEFR/grounding dan tidak ada sesi
disimpan; jangan menjanjikan bahwa pengulangan pasti berhasil. Perubahan public
error code/message memerlukan review frontend compatibility dan tidak diterapkan.

## 7. Preservation dan safety

Tidak ada source Writing/Speaking/Reading, model config, evaluator, migration,
frontend atau UML diubah; shared route hanya Listening diagnostic observation.
Existing uncommitted UML dan seluruh legitimate work dipertahankan. Historical
diagnostics/ledgers/backup diperiksa dengan fresh baseline/final hashes; hasil
disimpan di external `cefr-generation-matrix-20261028-01` (termasuk matrix-cases.json,
matrix-summary.json, safe-c2-evidence.json dan test logs). Tidak ada private source
atau real model response diekspor ke fixtures/report.

Tidak ada OpenAI, Supabase/Auth/Storage live read/write, Generation, live Evaluation/
STT/TTS, migration, model change, restart, commit/push atau destructive Git action
oleh agent. **STOP setelah investigasi, diagnostics fix dan verifikasi offline.**

## 8. Final reliability investigation — 29 October 2026

**No additional demonstrated Generation defect; no application/prompt change.**
This update supplements the earlier investigation, not a claim of live reliability.

### Actual local material, identity limit

A broader read-only search found `C:/Users/ASUS/Downloads/Materi_Dummy_Unit3_Daily_Routine.pdf`:
14,816 bytes, five pages, SHA-256
`590221c64471e83a14816efc6e207b8bfdbc08fc8564060f61663815cccf0960`.
All five pages were visually inspected. The unit explicitly labels itself A2–B1,
teaches simple present/frequency expressions, and contains a routine passage,
schedule dialogue, productive activities and a short-paragraph objective.
This is real local material, not the synthetic routine fixture. **Its identity with
the canonical Storage bytes used in either failed request remains UNVERIFIED**:
matching filename is insufficient and the available failure trace has no PDF hash.
No live Storage lookup was performed. Earlier local-PDF absence in this report
describes the narrower earlier search and is superseded by this finding.

There are genuine conditional/frequency distinctions, stated reasons and limits
on generalization. A grounded task can examine what follows, what remains
conditional, and which broader conclusions the text does not establish. It cannot
invent motives, empirical causal claims or population evidence. The frequency
teaching table is not measured data about the passage's protagonist.
These affordances do **not** establish that five distinct C2 MCQs are supportable.
An A2–B1 header is neither an automatic prohibition on advanced adaptation nor
proof that a generated advanced task succeeds. Topic familiarity alone does not
determine CEFR; adding difficult words alone does not establish C2 either.

The Council of Europe's reading descriptors include critical interpretation,
complex texts and subtle implicit/explicit distinctions at C2. This supports a
distinction between bounded inference on simple material and a demonstrated C2
assessment; it does not impose an abstract academic topic on every exercise.
Reference: https://book.coe.int/en/attachment?id_attachment=1870
Productive C2 also concerns precise shades of meaning and discourse control:
https://www.coe.int/en/web/common-european-framework-reference-languages/table-3-cefr-3.3-common-reference-levels-qualitative-aspects-of-spoken-language-use

### Generator/Verifier comparison

| Level | Actual shared Generator progression (Reading/Listening/Writing) | Speaking Generator progression |
|---|---|---|
| A1 | Short concrete explicit sentences, no implied meaning | Familiar concrete description, few simple sentences |
| A2 | Simple connected language, explicit sequence/purpose, no advanced inference | Connected concrete description and simple reason |
| B1 | Connected text, contextual vocabulary, cause/effect, moderate inference | Connected reasons/examples and modest comparison |
| B2 | Complex connected language, plausible distractors, stronger inference | Developed comparison/discussion, moderate abstraction |
| C1 | Nuanced language, subtle distractors, purpose and supported implications | Organized synthesis/evaluation and nuanced argument |
| C2 | Dense nuanced language, subtle distinctions, higher-order interpretation | Precise nuanced synthesis/critical evaluation |

All four Verifiers receive the actual level identifier and must judge actual CEFR.
They do **not** receive the Generator's complete explicit descriptor or within-level
difficulty band. This is a demonstrated packet asymmetry, **not a demonstrated
contradiction or the proven cause of a rejection**. No prompt instructs a level
downgrade, makes a PDF's curriculum label decisive, or requires invented academic
facts. Shared objective-oriented descriptors in Writing are less skill-specific
than Speaking's response descriptors; their effect on real judgments is unproven.

Reading (`reading_native.py:202–235`) asks for close preservation of meaning and
CEFR adaptation simultaneously. Faithful linguistic adaptation is possible, but
a simple passage may lack enough discriminating evidence for advanced assessment.
The 3000-character limit constrains breadth without logically forbidding nuance.
Reading permits suitable types rather than forcing all five categories. Remaining
main-idea/cause-effect/inference explanation regexes are lexical-style risks;
they did not cause the traced C2 Verifier rejection and were not changed here.

Listening (`listening_native.py:205–232`) requires one question of each level's
five types; `validate` enforces that exact set. A1/A2 purpose must be explicit,
B1 introduces cause/effect/inference, B2 strengthens inference, C1/C2 require
interpretation/purpose/implication. A short source may not sustain all categories,
particularly multiple distinct higher-order questions. This is a **cross-level
constraint risk**, not proof of an implementation defect or historical cause.
The four calls in the recorded Listening request imply both candidates reached
Verifier under the inspected flow; they do not reveal the missing verdict flags.

Speaking (`speaking_pdf.py:149–169`) expressly distinguishes simple instructions
from advanced expected responses. Its solo 2–120-second task can solicit bounded
evaluation, not necessarily a comprehensive C2 proficiency assessment. Writing
(`writing_pdf.py:225–257`) likewise permits explicitly hypothetical/personal
application while requiring substantive source support and complete visible
context. Neither permits invented source facts. No analogous proven prompt
contradiction was found; C1/C2 real-model suitability remains unverified.

### Focused verification and decision

Fresh run: **5 test methods PASS, 360 parameterized scenarios, 24/24 cells OFFLINE
PASS**, including unsupported-source/CEFR verdicts, invalid schema, wrong keys
(objective skills), authorization/profile/binding negatives and diagnostics
privacy/failure parity. Every level retains its distinct descriptor; no difficulty
or acceptance policy was changed. Unsupported/uncertain Verifier decisions remain
fail-closed. All external network attempts: **0**. These are mocked controller and
contract tests, not independent expert or GPT-5.5 academic judgments. The existing
matrix table's 24 cells retain that limitation. No full regression repeated.

New evidence and test artifacts are external in
`C:/Users/ASUS/.codex/visualizations/2026/10/26/01a176bc-2757-7ca0-ac51-b25af7bf42a9/cefr-reliability-final-20261029-01/`.
No production code, tests, model, evidence check, provider-call budget or retry
changed in this follow-up. Only this report is updated.

Reading's observed C2 rejection remains `cefr_suitable` (also `reading_suitable`
on attempt 1). The rejected candidates were not retained in the safe trace, so
false rejection versus inadequate adaptation/source affordance cannot be resolved.
Listening's precise historical rejection remains UNKNOWN; newly implemented
diagnostics are not proven loaded into the active worker and cannot recover past
data. No new runtime attestation or server operation was performed here.

**A paid repeat merely to try again is not justified by these offline results.**
Minimum next evidence: verify canonical PDF identity without treating filename as
proof, then academically review any already-retained candidate locally and safely
if available. Do not enable raw/private response logging. If that evidence is
unavailable and the operator separately authorizes one diagnostic live experiment,
first manually load/attest the existing diagnostics and select material with
defensible target-level affordances. Keep the existing call cap and fail-closed
Verifier; do not silently replace the original source or downgrade the level.
No paid/live request or restart was performed or authorized by this investigation.
