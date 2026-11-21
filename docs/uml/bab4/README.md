# Bab 4 — 20 Activity dan 20 Sequence Diagram ULex

Dokumentasi source pada branch `feature/ulex-final-validation`, checkpoint
`6ac604188ee831c8d6af8d4ff966477c27ae4df6`, 28 Oktober 2026.
Tepat satu pasangan Activity/Sequence untuk setiap UC01–UC20; Use Case Diagram dan
Word asli tidak diubah. IMPLEMENTED berarti alur use case utama ditemukan di source,
bukan sertifikasi live/akademik atau klaim semua error paths bebas bug.

## Acuan Bab 4 dan perbedaan penomoran

File bernama tepat `bab_4.docx` tidak ditemukan pada pencarian lokal project dan
folder skripsi yang diperiksa. Dua dokumen relevan dibaca secara read-only:

- `D:/daniel/Semester 7/Skripsi 2/Bab/bab_4_hari_pertama_penciptaan_dunia.docx`:
  Tabel17, skenario UC01–UC20, subbab4.3/4.4 dan gambar Use Case14 ditinjau.
- `D:/daniel/Semester 7/Skripsi 2/BAB Try n Error/BAB_4_ULex_Analisis_dan_Perancangan_20UC.docx`:
  tabel/skenario dan penomoran20 UC dibandingkan.

Nama, urutan dan aktor20 UC pada kedua tabel sesuai baseline user. Parenthetical
include/extend bukan nama UC baru: UC01 include UC02; UC05–08 include UC04;
UC13 extend UC12; UC15 include UC16. Relasi tetap acuan cakupan; implementasi UC13
ditandai PARTIAL. Tidak membuat ulang/mengubah Use Case Diagram.

Dua varian `BAB_4_ULex_Analisis_dan_Perancangan_Final.docx` dan `Final (1).docx`
masih menjelaskan14 UC dengan nomor berbeda (misalnya Listening UC04, Speaking UC05,
Reading UC06). Penomoran lama itu **tidak dipakai**; output ini selalu baseline20 UC.
Isi gambar varian14 UC tidak diasumsikan benar dari teksnya.

## Notasi agar diagram ringkas dan tetap benar

Activity memakai swimlane aktor/Sistem, start/stop dan maksimal satu decision utama.
Sequence memakai sedikit participant dan main flow; error/retry internal diringkas.
Alur exercise membutuhkan pesan lebih banyak karena Generation, penyimpanan, TTS/STT
dan grading tidak boleh tertukar; Speaking paling panjang untuk alasan tersebut. Loop dua peran pada Generation berarti Generator kemudian Verifier, bukan diagram retry.

Semua panah solid pemanggilan memakai operasi aktual dengan tanda kurung. Panah
putus-putus adalah return data/hasil, bukan fungsi baru. Nama Component() pada
pembukaan halaman berarti React merender component itu setelah user bernavigasi,
bukan browser memanggil service fiktif. `navigate()` adalah hook React Router;
`getPublicUrl()` adalah SDK Storage yang membentuk locator secara lokal.

Panah FE→FastAPI memakai nama handler Python aktual yang didispatch oleh route HTTP,
bukan remote Python invocation. Wrapper frontend dijelaskan pada traceability dan
note. Panah backend→Supabase dengan nama helper (`supabase_update_one()`,
`supabase_insert()`, `account_write()`, `supabase_create_signed_url()`) mewakili
request HTTP yang dilakukan helper backend tersebut; bukan PostgreSQL function
dengan nama helper. `persist_generated_practice()`/`review_level_recommendation()`
adalah SQL RPC aktual. `from().select()/insert()/update()`, `rpc()`, `upload()` dan
`inviteUserByEmail()` adalah metode SDK Supabase; `fetch()` adalah browser API.
`post()` adalah generic OpenAI SDK request ke Responses, sedangkan
`speech.create()`/`transcriptions.create()` adalah metode SDK audio. Evaluation Writing/Speaking memakai `completions.create()` (Chat Completions), sedangkan Generation memakai Responses native PDF. Role GPT yang relevan tetap gpt-5.5; dedicated Listening TTS gpt-4o-mini-tts dan Speaking STT gpt-transcribe, berdasarkan defaults/role resolver source (bukan verifikasi runtime/.env).

Auth/profile/enrollment gates tetap prasyarat backend; tidak semua query permission
digambar. RLS diterapkan database, bukan hanya filter UI. Tidak semua request React
melewati FastAPI: Login, registrasi, query kelas/profil/analitik, rekomendasi Teacher
dan beberapa Admin updates memakai Supabase langsung; persetujuan registrasi memakai
Edge Function. URI/parameter disingkat tanpa token, private object path atau data Student.

## Cakupan dan lokasi

| UC | Nama | Aktor | Activity | Sequence | Status | Referensi source code | Catatan / gap |
|---|---|---|---|---|---|---|---|
| UC01 | Registrasi Akun | Student (calon peserta) | [Activity](activity/UC01_Registrasi_Akun.puml) | [Sequence](sequence/UC01_Registrasi_Akun.puml) | IMPLEMENTED | `frontend/src/pages/auth/Register.tsx`; traceability di bawah | Registrasi membuat row Pending, bukan langsung akun Auth aktif. Akun dibuat saat persetujuan UC15. UC02 terintegrasi dalam form yang sama. |
| UC02 | Mengunggah Bukti Pembayaran | Student (calon peserta) | [Activity](activity/UC02_Mengunggah_Bukti_Pembayaran.puml) | [Sequence](sequence/UC02_Mengunggah_Bukti_Pembayaran.puml) | IMPLEMENTED | `frontend/src/pages/auth/Register.tsx`; traceability di bawah | Unggah terjadi pada handleSubmit(), bukan ketika preview dibuat. Tidak ada halaman re-upload bukti terpisah setelah registrasi. |
| UC03 | Login | User (Student, Teacher, Admin) | [Activity](activity/UC03_Login.puml) | [Sequence](sequence/UC03_Login.puml) | IMPLEMENTED | `frontend/src/pages/auth/Login.tsx`; traceability di bawah | Alur utama tersedia. |
| UC04 | Memilih Materi Pembelajaran | Student | [Activity](activity/UC04_Memilih_Materi_Pembelajaran.puml) | [Sequence](sequence/UC04_Memilih_Materi_Pembelajaran.puml) | IMPLEMENTED | `frontend/src/pages/student/ChooseChapter.tsx`; traceability di bawah | Component() menandai mount halaman oleh React setelah navigasi; bukan API publik. Enrollment dan RLS membatasi materi. |
| UC05 | Mengerjakan Latihan Listening | Student | [Activity](activity/UC05_Mengerjakan_Latihan_Listening.puml) | [Sequence](sequence/UC05_Mengerjakan_Latihan_Listening.puml) | IMPLEMENTED | `frontend/src/pages/student/GeneratePractice.tsx`; traceability di bawah | TTS model dedicated; MCQ tidak dinilai GPT. Playback toggleAudio() memakai HTMLMediaElement.play(). Audio direspons backend, tidak disimpan sebagai file permanen. |
| UC06 | Mengerjakan Latihan Speaking | Student | [Activity](activity/UC06_Mengerjakan_Latihan_Speaking.puml) | [Sequence](sequence/UC06_Mengerjakan_Latihan_Speaking.puml) | IMPLEMENTED | `frontend/src/pages/student/GeneratePractice.tsx`; traceability di bawah | Rekaman transient. Transkrip/receipt disimpan server sebelum Evaluation; bukan skor pronunciation/accent menyeluruh. Diagram ini lebih panjang agar STT dan AI Evaluation tidak tertukar. |
| UC07 | Mengerjakan Latihan Reading | Student | [Activity](activity/UC07_Mengerjakan_Latihan_Reading.puml) | [Sequence](sequence/UC07_Mengerjakan_Latihan_Reading.puml) | IMPLEMENTED | `frontend/src/pages/student/GeneratePractice.tsx`; traceability di bawah | Tidak ada microphone/STT/TTS. Passage adalah MODEL_PARAPHRASE; evidence terikat passage terlihat. MCQ grading deterministik, bukan GPT Evaluation. |
| UC08 | Mengerjakan Latihan Writing | Student | [Activity](activity/UC08_Mengerjakan_Latihan_Writing.puml) | [Sequence](sequence/UC08_Mengerjakan_Latihan_Writing.puml) | IMPLEMENTED | `frontend/src/pages/student/GeneratePractice.tsx`; traceability di bawah | Writing memakai jawaban teks dan AI assessment; bukan alur lima MCQ. Assessment memakai Chat Completions GPT-5.5; rincian retry internal disingkat. |
| UC09 | Melihat Hasil, Riwayat, dan Progres Latihan | Student | [Activity](activity/UC09_Melihat_Hasil_Riwayat_dan_Progres_Latihan.puml) | [Sequence](sequence/UC09_Melihat_Hasil_Riwayat_dan_Progres_Latihan.puml) | IMPLEMENTED | `frontend/src/pages/student/History.tsx`; traceability di bawah | History/Result review berasal dari saved backend projection, tidak melakukan Generation ulang. Weekly grouping lintas tahun masih known issue; diagram tidak mengklaim bug analytics sudah diperbaiki. |
| UC10 | Mengunggah Materi PDF | Teacher | [Activity](activity/UC10_Mengunggah_Materi_PDF.puml) | [Sequence](sequence/UC10_Mengunggah_Materi_PDF.puml) | IMPLEMENTED | `frontend/src/pages/teacher/AddMaterial.tsx`; traceability di bawah | Tidak ada extraction pipeline/status ready/failed hasil ekstraksi pada upload aktif. Private object dan metadata adalah dua operasi dengan existing compensation jika insert gagal. |
| UC11 | Melihat Daftar Student dalam Kelas | Teacher | [Activity](activity/UC11_Melihat_Daftar_Student_dalam_Kelas.puml) | [Sequence](sequence/UC11_Melihat_Daftar_Student_dalam_Kelas.puml) | IMPLEMENTED | `frontend/src/pages/teacher/Students.tsx`; traceability di bawah | Query Supabase langsung dari React dengan teacher/class filters; RLS tetap batas akses, bukan FastAPI perantara untuk semua SELECT. |
| UC12 | Memantau Progres dan Analitik Student | Teacher | [Activity](activity/UC12_Memantau_Progres_dan_Analitik_Student.puml) | [Sequence](sequence/UC12_Memantau_Progres_dan_Analitik_Student.puml) | IMPLEMENTED | `frontend/src/pages/teacher/StudentAnalytics.tsx`; traceability di bawah | averageScore() diimpor dengan alias avg. Query error/weekly grouping adalah known issues terpisah; source presence bukan bukti live correctness. |
| UC13 | Melihat Riwayat Latihan Student per Keterampilan | Teacher | [Activity](activity/UC13_Melihat_Riwayat_Latihan_Student_per_Keterampilan.puml) | [Sequence](sequence/UC13_Melihat_Riwayat_Latihan_Student_per_Keterampilan.puml) | PARTIAL | `frontend/src/pages/teacher/StudentAnalytics.tsx`; traceability di bawah | Extend UC12 hanya berupa recent sessions. Tidak ada full history filter per skill atau Teacher answer-review detail. Jangan menggambar get_session_review() milik owner Student sebagai akses Teacher. |
| UC14 | Memberikan Rekomendasi Perubahan Level Student | Teacher | [Activity](activity/UC14_Memberikan_Rekomendasi_Perubahan_Level_Student.puml) | [Sequence](sequence/UC14_Memberikan_Rekomendasi_Perubahan_Level_Student.puml) | IMPLEMENTED | `frontend/src/pages/teacher/LevelRecommendation.tsx`; traceability di bawah | Teacher merekomendasikan, bukan langsung mengubah CEFR Student. load() juga memeriksa classes/class_students/profiles; disingkat pada diagram. |
| UC15 | Verifikasi Registrasi Student | Admin | [Activity](activity/UC15_Verifikasi_Registrasi_Student.puml) | [Sequence](sequence/UC15_Verifikasi_Registrasi_Student.puml) | IMPLEMENTED | `frontend/src/pages/admin/RegistrationDetail.tsx`; traceability di bawah | fetch() adalah browser API dengan method POST pada source. Dua RPC dan Auth invite bukan satu transaksi lintas Auth/DB; existing reconciliation dipakai. Jalur penolakan memakai handleReject() dan update() langsung dari React; disingkat di sequence happy path. |
| UC16 | Memeriksa Bukti Pembayaran | Admin | [Activity](activity/UC16_Memeriksa_Bukti_Pembayaran.puml) | [Sequence](sequence/UC16_Memeriksa_Bukti_Pembayaran.puml) | IMPLEMENTED | `frontend/src/pages/admin/RegistrationDetail.tsx`; traceability di bawah | Pemeriksaan visual tidak otomatis menyatakan pembayaran valid atau mengubah status. Keputusan persetujuan pada UC15. getPublicUrl() registrasi bukan akses download publik. |
| UC17 | Mengelola Akun Pengguna | Admin | [Activity](activity/UC17_Mengelola_Akun_Pengguna.puml) | [Sequence](sequence/UC17_Mengelola_Akun_Pengguna.puml) | PARTIAL | `frontend/src/components/admin/AccountManagement.tsx`; traceability di bawah | Main flow adalah edit profil. Aktivasi/nonaktif/reset tersedia lewat set_account_status()/account_password_reset(); Teacher creation memakai create-teacher Edge Function. Student baru melalui UC15. Email read-only; tidak ditemukan audit log umum seperti skenario lama. Tidak menggambar delete fisik. |
| UC18 | Mengelola Kelas dan Level Pembelajaran | Admin | [Activity](activity/UC18_Mengelola_Kelas_dan_Level_Pembelajaran.puml) | [Sequence](sequence/UC18_Mengelola_Kelas_dan_Level_Pembelajaran.puml) | PARTIAL | `frontend/src/pages/admin/Classes.tsx`; traceability di bawah | Classes create/edit dan teacher assignment tersedia; Levels read-only. Tidak ada CRUD level, editor urutan/aturan prompt atau relasi classes.level seperti skenario lama. CEFR ada pada profiles, bukan level kelas. |
| UC19 | Menempatkan Student dan Teacher ke Kelas | Admin | [Activity](activity/UC19_Menempatkan_Student_dan_Teacher_ke_Kelas.puml) | [Sequence](sequence/UC19_Menempatkan_Student_dan_Teacher_ke_Kelas.puml) | PARTIAL | `frontend/src/components/admin/AccountManagement.tsx`; traceability di bawah | Student memakai class_students lewat backend; Teacher adalah classes.teacher_id melalui SDK langsung. Tidak ada notifikasi/audit umum yang dijanjikan skenario lama. Kapasitas adalah nilai classes.capacity, bukan selalu hardcode20. |
| UC20 | Memperbarui Level Student | Admin | [Activity](activity/UC20_Memperbarui_Level_Student.puml) | [Sequence](sequence/UC20_Memperbarui_Level_Student.puml) | PARTIAL | `frontend/src/pages/admin/RecommendationReview.tsx`; traceability di bawah | Alur rekomendasi diimplementasikan; initial level via set_initial_level() hanya jika null. Tidak ada direct override bebas untuk level yang sudah ada, alasan penolakan tersimpan/notifikasi seperti skenario lama. Tidak ada automatic AI promotion. |

## Function traceability per Sequence Diagram

Setiap label solid-arrow ditemukan pada declaration/call site source di bawah.
Nomor baris mengacu source checkpoint saat dokumentasi dibuat, bukan runtime proof.
Helper REST backend dan SQL RPC dibedakan pada penjelasan notasi di atas.
Nama `evaluate_ai_first()` pada note UC08 adalah alias import `evaluate()` Writing.

### UC01 — Registrasi Akun

- `handleSubmit()` — [frontend/src/pages/auth/Register.tsx:50](../../../frontend/src/pages/auth/Register.tsx#L50) (aplikasi / handler / RPC).
- `upload()` — [frontend/src/pages/auth/Register.tsx:62](../../../frontend/src/pages/auth/Register.tsx#L62) (SDK/API).
- `getPublicUrl()` — [frontend/src/pages/auth/Register.tsx:74](../../../frontend/src/pages/auth/Register.tsx#L74) (SDK/API).
- `from()` — [frontend/src/pages/auth/Register.tsx:61](../../../frontend/src/pages/auth/Register.tsx#L61) (SDK/API).
- `insert()` — [frontend/src/pages/auth/Register.tsx:78](../../../frontend/src/pages/auth/Register.tsx#L78) (SDK/API).

Source pendukung: `frontend/src/pages/auth/Register.tsx`.

### UC02 — Mengunggah Bukti Pembayaran

- `handleFile()` — [frontend/src/pages/auth/Register.tsx:28](../../../frontend/src/pages/auth/Register.tsx#L28) (aplikasi / handler / RPC).
- `handleSubmit()` — [frontend/src/pages/auth/Register.tsx:50](../../../frontend/src/pages/auth/Register.tsx#L50) (aplikasi / handler / RPC).
- `upload()` — [frontend/src/pages/auth/Register.tsx:62](../../../frontend/src/pages/auth/Register.tsx#L62) (SDK/API).
- `getPublicUrl()` — [frontend/src/pages/auth/Register.tsx:74](../../../frontend/src/pages/auth/Register.tsx#L74) (SDK/API).
- `from()` — [frontend/src/pages/auth/Register.tsx:61](../../../frontend/src/pages/auth/Register.tsx#L61) (SDK/API).
- `insert()` — [frontend/src/pages/auth/Register.tsx:78](../../../frontend/src/pages/auth/Register.tsx#L78) (SDK/API).

Source pendukung: `frontend/src/pages/auth/Register.tsx`.

### UC03 — Login

- `handleSubmit()` — [frontend/src/pages/auth/Login.tsx:17](../../../frontend/src/pages/auth/Login.tsx#L17) (aplikasi / handler / RPC).
- `signInWithPassword()` — [frontend/src/pages/auth/Login.tsx:29](../../../frontend/src/pages/auth/Login.tsx#L29) (SDK/API).
- `from()` — [frontend/src/pages/auth/Login.tsx:46](../../../frontend/src/pages/auth/Login.tsx#L46) (SDK/API).
- `select()` — [frontend/src/pages/auth/Login.tsx:47](../../../frontend/src/pages/auth/Login.tsx#L47) (SDK/API).
- `maybeSingle()` — [frontend/src/pages/auth/Login.tsx:49](../../../frontend/src/pages/auth/Login.tsx#L49) (SDK/API).
- `navigate()` — [frontend/src/pages/auth/Login.tsx:85](../../../frontend/src/pages/auth/Login.tsx#L85) (aplikasi / handler / RPC).
- `signOut()` — [frontend/src/pages/auth/Login.tsx:53](../../../frontend/src/pages/auth/Login.tsx#L53) (SDK/API).

Source pendukung: `frontend/src/pages/auth/Login.tsx`, `frontend/src/context/AppContext.tsx`, `frontend/src/components/auth/RequireRole.tsx`.

### UC04 — Memilih Materi Pembelajaran

- `ChooseChapter()` — [frontend/src/pages/student/ChooseChapter.tsx:19](../../../frontend/src/pages/student/ChooseChapter.tsx#L19) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/student/ChooseChapter.tsx:36](../../../frontend/src/pages/student/ChooseChapter.tsx#L36) (SDK/API).
- `select()` — [frontend/src/pages/student/ChooseChapter.tsx:37](../../../frontend/src/pages/student/ChooseChapter.tsx#L37) (SDK/API).
- `ChooseMaterial()` — [frontend/src/pages/student/ChooseMaterial.tsx:35](../../../frontend/src/pages/student/ChooseMaterial.tsx#L35) (aplikasi / handler / RPC).
- `navigate()` — [frontend/src/pages/student/ChooseChapter.tsx:122](../../../frontend/src/pages/student/ChooseChapter.tsx#L122) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/student/ChooseChapter.tsx`, `frontend/src/pages/student/ChooseMaterial.tsx`, `frontend/src/pages/student/MaterialDetail.tsx`.

### UC05 — Mengerjakan Latihan Listening

- `startExercise()` — [frontend/src/pages/student/GeneratePractice.tsx:29](../../../frontend/src/pages/student/GeneratePractice.tsx#L29) (aplikasi / handler / RPC).
- `generate_exercise_endpoint()` — [backend/app/routes/ai.py:150](../../../backend/app/routes/ai.py#L150) (aplikasi / handler / RPC).
- `post()` — [backend/app/routes/ai.py:59](../../../backend/app/routes/ai.py#L59) (SDK/API).
- `persist_generated_practice()` — [supabase/migrations/008_reading_semantic_review.sql:62](../../../supabase/migrations/008_reading_semantic_review.sql#L62) (aplikasi / handler / RPC).
- `session_audio()` — [backend/app/routes/tts.py:30](../../../backend/app/routes/tts.py#L30) (aplikasi / handler / RPC).
- `speech.create()` — [backend/app/services/listening_audio.py:265](../../../backend/app/services/listening_audio.py#L265) (SDK/API).
- `toggleAudio()` — [frontend/src/pages/student/Exercise.tsx:490](../../../frontend/src/pages/student/Exercise.tsx#L490) (aplikasi / handler / RPC).
- `handleSubmit()` — [frontend/src/pages/student/Exercise.tsx:256](../../../frontend/src/pages/student/Exercise.tsx#L256) (aplikasi / handler / RPC).
- `evaluate_session()` — [backend/app/routes/evaluate.py:159](../../../backend/app/routes/evaluate.py#L159) (aplikasi / handler / RPC).
- `_score_objective()` — [backend/app/routes/evaluate.py:67](../../../backend/app/routes/evaluate.py#L67) (aplikasi / handler / RPC).
- `supabase_update_one()` — [backend/app/routes/tts.py:70](../../../backend/app/routes/tts.py#L70) (aplikasi / handler / RPC).
- `generateExercise()` — [frontend/src/lib/backend.ts:207](../../../frontend/src/lib/backend.ts#L207) (aplikasi / handler / RPC).
- `evaluateExercise()` — [frontend/src/lib/backend.ts:303](../../../frontend/src/lib/backend.ts#L303) (aplikasi / handler / RPC).
- `generateForAction()` — [frontend/src/lib/practice-generation.ts:6](../../../frontend/src/lib/practice-generation.ts#L6) (aplikasi / handler / RPC).
- `fetch()` — [backend/app/services/listening_native.py:58](../../../backend/app/services/listening_native.py#L58) (SDK/API).
- `audioForSession()` — [frontend/src/lib/listening-audio.ts:6](../../../frontend/src/lib/listening-audio.ts#L6) (aplikasi / handler / RPC).
- `generateSessionAudio()` — [frontend/src/lib/backend.ts:378](../../../frontend/src/lib/backend.ts#L378) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/student/GeneratePractice.tsx`, `frontend/src/pages/student/Exercise.tsx`, `frontend/src/lib/backend.ts`, `frontend/src/lib/listening-audio.ts`, `backend/app/routes/ai.py`, `backend/app/services/listening_native.py`, `backend/app/routes/tts.py`, `backend/app/services/listening_audio.py`, `backend/app/routes/evaluate.py`, `backend/app/services/exercise_design.py`, `backend/app/services/supabase_service.py`, `supabase/migrations/008_reading_semantic_review.sql`.

### UC06 — Mengerjakan Latihan Speaking

- `startExercise()` — [frontend/src/pages/student/GeneratePractice.tsx:29](../../../frontend/src/pages/student/GeneratePractice.tsx#L29) (aplikasi / handler / RPC).
- `generate_exercise_endpoint()` — [backend/app/routes/ai.py:150](../../../backend/app/routes/ai.py#L150) (aplikasi / handler / RPC).
- `post()` — [backend/app/routes/ai.py:59](../../../backend/app/routes/ai.py#L59) (SDK/API).
- `persist_generated_practice()` — [supabase/migrations/008_reading_semantic_review.sql:62](../../../supabase/migrations/008_reading_semantic_review.sql#L62) (aplikasi / handler / RPC).
- `startRecording()` — [frontend/src/pages/student/Exercise.tsx:237](../../../frontend/src/pages/student/Exercise.tsx#L237) (aplikasi / handler / RPC).
- `stopRecording()` — [frontend/src/pages/student/Exercise.tsx:245](../../../frontend/src/pages/student/Exercise.tsx#L245) (aplikasi / handler / RPC).
- `handleTranscribe()` — [frontend/src/pages/student/Exercise.tsx:107](../../../frontend/src/pages/student/Exercise.tsx#L107) (aplikasi / handler / RPC).
- `transcribe_audio_endpoint()` — [backend/app/routes/transcribe.py:33](../../../backend/app/routes/transcribe.py#L33) (aplikasi / handler / RPC).
- `transcriptions.create()` — [backend/app/services/speaking_stt.py:69](../../../backend/app/services/speaking_stt.py#L69) (SDK/API).
- `supabase_update_one()` — [backend/app/routes/transcribe.py:76](../../../backend/app/routes/transcribe.py#L76) (aplikasi / handler / RPC).
- `handleSubmit()` — [frontend/src/pages/student/Exercise.tsx:256](../../../frontend/src/pages/student/Exercise.tsx#L256) (aplikasi / handler / RPC).
- `evaluate_session()` — [backend/app/routes/evaluate.py:159](../../../backend/app/routes/evaluate.py#L159) (aplikasi / handler / RPC).
- `completions.create()` — [backend/app/services/openai_service.py:72](../../../backend/app/services/openai_service.py#L72) (SDK/API).
- `generateExercise()` — [frontend/src/lib/backend.ts:207](../../../frontend/src/lib/backend.ts#L207) (aplikasi / handler / RPC).
- `evaluateExercise()` — [frontend/src/lib/backend.ts:303](../../../frontend/src/lib/backend.ts#L303) (aplikasi / handler / RPC).
- `generateForAction()` — [frontend/src/lib/practice-generation.ts:6](../../../frontend/src/lib/practice-generation.ts#L6) (aplikasi / handler / RPC).
- `fetch()` — [backend/app/services/writing_pdf.py:54](../../../backend/app/services/writing_pdf.py#L54) (SDK/API).
- `transcribeAudio()` — [frontend/src/lib/backend.ts:339](../../../frontend/src/lib/backend.ts#L339) (aplikasi / handler / RPC).
- `evaluate_speaking()` — [backend/app/services/openai_service.py:693](../../../backend/app/services/openai_service.py#L693) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/student/GeneratePractice.tsx`, `frontend/src/pages/student/Exercise.tsx`, `frontend/src/lib/backend.ts`, `frontend/src/lib/speaking-recorder.ts`, `backend/app/routes/ai.py`, `backend/app/services/speaking_pdf.py`, `backend/app/routes/transcribe.py`, `backend/app/services/speaking_stt.py`, `backend/app/routes/evaluate.py`, `backend/app/services/openai_service.py`, `backend/app/services/speaking_feedback.py`, `backend/app/services/supabase_service.py`, `supabase/migrations/008_reading_semantic_review.sql`, `backend/app/services/speaking_models.py`, `backend/app/services/speaking_semantics.py`.

### UC07 — Mengerjakan Latihan Reading

- `startExercise()` — [frontend/src/pages/student/GeneratePractice.tsx:29](../../../frontend/src/pages/student/GeneratePractice.tsx#L29) (aplikasi / handler / RPC).
- `generate_exercise_endpoint()` — [backend/app/routes/ai.py:150](../../../backend/app/routes/ai.py#L150) (aplikasi / handler / RPC).
- `post()` — [backend/app/routes/ai.py:59](../../../backend/app/routes/ai.py#L59) (SDK/API).
- `persist_generated_practice()` — [supabase/migrations/008_reading_semantic_review.sql:62](../../../supabase/migrations/008_reading_semantic_review.sql#L62) (aplikasi / handler / RPC).
- `handleSubmit()` — [frontend/src/pages/student/Exercise.tsx:256](../../../frontend/src/pages/student/Exercise.tsx#L256) (aplikasi / handler / RPC).
- `evaluate_session()` — [backend/app/routes/evaluate.py:159](../../../backend/app/routes/evaluate.py#L159) (aplikasi / handler / RPC).
- `_score_objective()` — [backend/app/routes/evaluate.py:67](../../../backend/app/routes/evaluate.py#L67) (aplikasi / handler / RPC).
- `supabase_update_one()` — [backend/app/routes/evaluate.py:398](../../../backend/app/routes/evaluate.py#L398) (aplikasi / handler / RPC).
- `generateExercise()` — [frontend/src/lib/backend.ts:207](../../../frontend/src/lib/backend.ts#L207) (aplikasi / handler / RPC).
- `evaluateExercise()` — [frontend/src/lib/backend.ts:303](../../../frontend/src/lib/backend.ts#L303) (aplikasi / handler / RPC).
- `generateForAction()` — [frontend/src/lib/practice-generation.ts:6](../../../frontend/src/lib/practice-generation.ts#L6) (aplikasi / handler / RPC).
- `fetch()` — [backend/app/services/reading_native.py:48](../../../backend/app/services/reading_native.py#L48) (SDK/API).

Source pendukung: `frontend/src/pages/student/GeneratePractice.tsx`, `frontend/src/pages/student/Exercise.tsx`, `frontend/src/lib/backend.ts`, `backend/app/routes/ai.py`, `backend/app/services/reading_native.py`, `backend/app/routes/evaluate.py`, `backend/app/services/exercise_design.py`, `backend/app/services/supabase_service.py`, `supabase/migrations/008_reading_semantic_review.sql`.

### UC08 — Mengerjakan Latihan Writing

- `startExercise()` — [frontend/src/pages/student/GeneratePractice.tsx:29](../../../frontend/src/pages/student/GeneratePractice.tsx#L29) (aplikasi / handler / RPC).
- `generate_exercise_endpoint()` — [backend/app/routes/ai.py:150](../../../backend/app/routes/ai.py#L150) (aplikasi / handler / RPC).
- `post()` — [backend/app/routes/ai.py:59](../../../backend/app/routes/ai.py#L59) (SDK/API).
- `persist_generated_practice()` — [supabase/migrations/008_reading_semantic_review.sql:62](../../../supabase/migrations/008_reading_semantic_review.sql#L62) (aplikasi / handler / RPC).
- `handleSubmit()` — [frontend/src/pages/student/Exercise.tsx:256](../../../frontend/src/pages/student/Exercise.tsx#L256) (aplikasi / handler / RPC).
- `evaluate_session()` — [backend/app/routes/evaluate.py:159](../../../backend/app/routes/evaluate.py#L159) (aplikasi / handler / RPC).
- `completions.create()` — [backend/app/services/writing_models.py:53](../../../backend/app/services/writing_models.py#L53) (SDK/API).
- `supabase_update_one()` — [backend/app/routes/evaluate.py:398](../../../backend/app/routes/evaluate.py#L398) (aplikasi / handler / RPC).
- `generateExercise()` — [frontend/src/lib/backend.ts:207](../../../frontend/src/lib/backend.ts#L207) (aplikasi / handler / RPC).
- `evaluateExercise()` — [frontend/src/lib/backend.ts:303](../../../frontend/src/lib/backend.ts#L303) (aplikasi / handler / RPC).
- `generateForAction()` — [frontend/src/lib/practice-generation.ts:6](../../../frontend/src/lib/practice-generation.ts#L6) (aplikasi / handler / RPC).
- `fetch()` — [backend/app/services/writing_pdf.py:54](../../../backend/app/services/writing_pdf.py#L54) (SDK/API).
- `load()` — [backend/app/services/writing_task.py:179](../../../backend/app/services/writing_task.py#L179) (aplikasi / handler / RPC).
- `evaluate()` — [backend/app/services/writing_ai_first.py:615](../../../backend/app/services/writing_ai_first.py#L615) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/student/GeneratePractice.tsx`, `frontend/src/pages/student/Exercise.tsx`, `frontend/src/lib/backend.ts`, `backend/app/routes/ai.py`, `backend/app/services/writing_pdf.py`, `backend/app/routes/evaluate.py`, `backend/app/services/writing_ai_first.py`, `backend/app/services/writing_task.py`, `backend/app/services/supabase_service.py`, `supabase/migrations/008_reading_semantic_review.sql`, `backend/app/services/writing_models.py`.

### UC09 — Melihat Hasil, Riwayat, dan Progres Latihan

- `History()` — [frontend/src/pages/student/History.tsx:44](../../../frontend/src/pages/student/History.tsx#L44) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/student/History.tsx:68](../../../frontend/src/pages/student/History.tsx#L68) (SDK/API).
- `select()` — [frontend/src/pages/student/History.tsx:69](../../../frontend/src/pages/student/History.tsx#L69) (SDK/API).
- `PracticeDetail()` — [frontend/src/pages/student/PracticeDetail.tsx:66](../../../frontend/src/pages/student/PracticeDetail.tsx#L66) (aplikasi / handler / RPC).
- `get_session_review()` — [backend/app/routes/evaluate.py:472](../../../backend/app/routes/evaluate.py#L472) (aplikasi / handler / RPC).
- `supabase_get_one()` — [backend/app/routes/evaluate.py:198](../../../backend/app/routes/evaluate.py#L198) (aplikasi / handler / RPC).
- `Progress()` — [frontend/src/pages/student/Progress.tsx:107](../../../frontend/src/pages/student/Progress.tsx#L107) (aplikasi / handler / RPC).
- `computeProgress()` — [frontend/src/pages/student/Progress.tsx:47](../../../frontend/src/pages/student/Progress.tsx#L47) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/student/History.tsx`, `frontend/src/pages/student/PracticeDetail.tsx`, `frontend/src/pages/student/Progress.tsx`, `frontend/src/pages/student/Result.tsx`, `frontend/src/lib/backend.ts`, `backend/app/routes/evaluate.py`, `backend/app/services/supabase_service.py`.

### UC10 — Mengunggah Materi PDF

- `handleUpload()` — [frontend/src/pages/teacher/AddMaterial.tsx:86](../../../frontend/src/pages/teacher/AddMaterial.tsx#L86) (aplikasi / handler / RPC).
- `upload_material()` — [backend/app/routes/materials.py:89](../../../backend/app/routes/materials.py#L89) (aplikasi / handler / RPC).
- `supabase_upload_object()` — [backend/app/routes/materials.py:106](../../../backend/app/routes/materials.py#L106) (aplikasi / handler / RPC).
- `supabase_insert()` — [backend/app/routes/materials.py:108](../../../backend/app/routes/materials.py#L108) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/teacher/AddMaterial.tsx`, `frontend/src/lib/backend.ts`, `backend/app/routes/materials.py`, `backend/app/services/supabase_service.py`.

### UC11 — Melihat Daftar Student dalam Kelas

- `TeacherStudents()` — [frontend/src/pages/teacher/Students.tsx:42](../../../frontend/src/pages/teacher/Students.tsx#L42) (aplikasi / handler / RPC).
- `loadData()` — [frontend/src/pages/teacher/Students.tsx:153](../../../frontend/src/pages/teacher/Students.tsx#L153) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/teacher/Students.tsx:73](../../../frontend/src/pages/teacher/Students.tsx#L73) (SDK/API).
- `select()` — [frontend/src/pages/teacher/Students.tsx:74](../../../frontend/src/pages/teacher/Students.tsx#L74) (SDK/API).

Source pendukung: `frontend/src/pages/teacher/Students.tsx`.

### UC12 — Memantau Progres dan Analitik Student

- `StudentAnalytics()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:44](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L44) (aplikasi / handler / RPC).
- `load()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:57](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L57) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:63](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L63) (SDK/API).
- `select()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:64](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L64) (SDK/API).
- `averageScore()` — [frontend/src/lib/scores.ts:2](../../../frontend/src/lib/scores.ts#L2) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/teacher/StudentAnalytics.tsx`, `frontend/src/lib/scores.ts`.

### UC13 — Melihat Riwayat Latihan Student per Keterampilan

- `StudentAnalytics()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:44](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L44) (aplikasi / handler / RPC).
- `load()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:57](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L57) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:63](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L63) (SDK/API).
- `select()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:64](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L64) (SDK/API).
- `slice()` — [frontend/src/pages/teacher/StudentAnalytics.tsx:36](../../../frontend/src/pages/teacher/StudentAnalytics.tsx#L36) (SDK/API).

Source pendukung: `frontend/src/pages/teacher/StudentAnalytics.tsx`, `frontend/src/routes.tsx`.

### UC14 — Memberikan Rekomendasi Perubahan Level Student

- `LevelRecommendation()` — [frontend/src/pages/teacher/LevelRecommendation.tsx:28](../../../frontend/src/pages/teacher/LevelRecommendation.tsx#L28) (aplikasi / handler / RPC).
- `load()` — [frontend/src/pages/teacher/LevelRecommendation.tsx:53](../../../frontend/src/pages/teacher/LevelRecommendation.tsx#L53) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/teacher/LevelRecommendation.tsx:59](../../../frontend/src/pages/teacher/LevelRecommendation.tsx#L59) (SDK/API).
- `select()` — [frontend/src/pages/teacher/LevelRecommendation.tsx:60](../../../frontend/src/pages/teacher/LevelRecommendation.tsx#L60) (SDK/API).
- `handleSubmit()` — [frontend/src/pages/teacher/LevelRecommendation.tsx:137](../../../frontend/src/pages/teacher/LevelRecommendation.tsx#L137) (aplikasi / handler / RPC).
- `insert()` — [frontend/src/pages/teacher/LevelRecommendation.tsx:143](../../../frontend/src/pages/teacher/LevelRecommendation.tsx#L143) (SDK/API).

Source pendukung: `frontend/src/pages/teacher/LevelRecommendation.tsx`.

### UC15 — Verifikasi Registrasi Student

- `handleApprove()` — [frontend/src/pages/admin/RegistrationDetail.tsx:159](../../../frontend/src/pages/admin/RegistrationDetail.tsx#L159) (aplikasi / handler / RPC).
- `fetch()` — [frontend/src/pages/admin/RegistrationDetail.tsx:181](../../../frontend/src/pages/admin/RegistrationDetail.tsx#L181) (SDK/API).
- `rpc()` — [supabase/functions/_shared/registration-approval.ts:11](../../../supabase/functions/_shared/registration-approval.ts#L11) (SDK/API).
- `inviteUserByEmail()` — [supabase/functions/_shared/registration-approval.ts:14](../../../supabase/functions/_shared/registration-approval.ts#L14) (SDK/API).

Source pendukung: `frontend/src/pages/admin/RegistrationDetail.tsx`, `supabase/functions/approve-registration/index.ts`, `supabase/functions/_shared/registration-approval.ts`, `supabase/migrations/005_phase16e2b_consistency.sql`.

### UC16 — Memeriksa Bukti Pembayaran

- `RegistrationDetail()` — [frontend/src/pages/admin/RegistrationDetail.tsx:54](../../../frontend/src/pages/admin/RegistrationDetail.tsx#L54) (aplikasi / handler / RPC).
- `get_payment_proof_url()` — [backend/app/routes/storage.py:33](../../../backend/app/routes/storage.py#L33) (aplikasi / handler / RPC).
- `supabase_create_signed_url()` — [backend/app/routes/storage.py:85](../../../backend/app/routes/storage.py#L85) (aplikasi / handler / RPC).
- `getPaymentProofUrl()` — [frontend/src/lib/backend.ts:423](../../../frontend/src/lib/backend.ts#L423) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/admin/RegistrationDetail.tsx`, `frontend/src/lib/backend.ts`, `backend/app/routes/storage.py`, `backend/app/services/supabase_service.py`.

### UC17 — Mengelola Akun Pengguna

- `run()` — [frontend/src/components/admin/AccountManagement.tsx:56](../../../frontend/src/components/admin/AccountManagement.tsx#L56) (aplikasi / handler / RPC).
- `edit_account()` — [backend/app/routes/admin.py:72](../../../backend/app/routes/admin.py#L72) (aplikasi / handler / RPC).
- `account_target()` — [backend/app/routes/admin.py:53](../../../backend/app/routes/admin.py#L53) (aplikasi / handler / RPC).
- `account_write()` — [backend/app/routes/admin.py:79](../../../backend/app/routes/admin.py#L79) (aplikasi / handler / RPC).
- `confirm_account()` — [backend/app/routes/admin.py:65](../../../backend/app/routes/admin.py#L65) (aplikasi / handler / RPC).
- `editAdminAccount()` — [frontend/src/lib/backend.ts:281](../../../frontend/src/lib/backend.ts#L281) (aplikasi / handler / RPC).
- `set_account_status()` — [backend/app/routes/admin.py:92](../../../backend/app/routes/admin.py#L92) (aplikasi / handler / RPC).
- `account_password_reset()` — [backend/app/routes/admin.py:99](../../../backend/app/routes/admin.py#L99) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/components/admin/AccountManagement.tsx`, `frontend/src/lib/backend.ts`, `frontend/src/pages/admin/Teachers.tsx`, `backend/app/routes/admin.py`, `backend/app/services/account_management.py`.

### UC18 — Mengelola Kelas dan Level Pembelajaran

- `handleCreate()` — [frontend/src/pages/admin/Classes.tsx:310](../../../frontend/src/pages/admin/Classes.tsx#L310) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/admin/Classes.tsx:27](../../../frontend/src/pages/admin/Classes.tsx#L27) (SDK/API).
- `insert()` — [frontend/src/pages/admin/Classes.tsx:316](../../../frontend/src/pages/admin/Classes.tsx#L316) (SDK/API).
- `Levels()` — [frontend/src/pages/admin/Levels.tsx:16](../../../frontend/src/pages/admin/Levels.tsx#L16) (aplikasi / handler / RPC).
- `loadAdminLevels()` — [frontend/src/lib/admin-data.ts:108](../../../frontend/src/lib/admin-data.ts#L108) (aplikasi / handler / RPC).
- `select()` — [frontend/src/pages/admin/Classes.tsx:28](../../../frontend/src/pages/admin/Classes.tsx#L28) (SDK/API).

Source pendukung: `frontend/src/pages/admin/Classes.tsx`, `frontend/src/pages/admin/Levels.tsx`, `frontend/src/lib/admin-data.ts`.

### UC19 — Menempatkan Student dan Teacher ke Kelas

- `run()` — [frontend/src/components/admin/AccountManagement.tsx:56](../../../frontend/src/components/admin/AccountManagement.tsx#L56) (aplikasi / handler / RPC).
- `add_account_class()` — [backend/app/routes/admin.py:123](../../../backend/app/routes/admin.py#L123) (aplikasi / handler / RPC).
- `account_write()` — [backend/app/routes/admin.py:79](../../../backend/app/routes/admin.py#L79) (aplikasi / handler / RPC).
- `saveTeacher()` — [frontend/src/pages/admin/Classes.tsx:100](../../../frontend/src/pages/admin/Classes.tsx#L100) (aplikasi / handler / RPC).
- `from()` — [frontend/src/pages/admin/Classes.tsx:27](../../../frontend/src/pages/admin/Classes.tsx#L27) (SDK/API).
- `update()` — [frontend/src/pages/admin/Classes.tsx:88](../../../frontend/src/pages/admin/Classes.tsx#L88) (SDK/API).
- `changeStudentEnrollment()` — [frontend/src/lib/backend.ts:293](../../../frontend/src/lib/backend.ts#L293) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/components/admin/AccountManagement.tsx`, `frontend/src/pages/admin/Classes.tsx`, `frontend/src/lib/backend.ts`, `backend/app/routes/admin.py`, `backend/app/services/account_management.py`, `supabase/migrations/005_phase16e2b_consistency.sql`.

### UC20 — Memperbarui Level Student

- `review()` — [frontend/src/pages/admin/RecommendationReview.tsx:25](../../../frontend/src/pages/admin/RecommendationReview.tsx#L25) (aplikasi / handler / RPC).
- `review_recommendation()` — [backend/app/routes/admin.py:149](../../../backend/app/routes/admin.py#L149) (aplikasi / handler / RPC).
- `review_level_recommendation()` — [supabase/migrations/005_phase16e2b_consistency.sql:5](../../../supabase/migrations/005_phase16e2b_consistency.sql#L5) (aplikasi / handler / RPC).
- `reviewLevelRecommendation()` — [frontend/src/lib/backend.ts:429](../../../frontend/src/lib/backend.ts#L429) (aplikasi / handler / RPC).
- `set_initial_level()` — [backend/app/routes/admin.py:83](../../../backend/app/routes/admin.py#L83) (aplikasi / handler / RPC).

Source pendukung: `frontend/src/pages/admin/RecommendationReview.tsx`, `frontend/src/lib/backend.ts`, `backend/app/routes/admin.py`, `supabase/migrations/005_phase16e2b_consistency.sql`.

### Route HTTP yang diringkas oleh label handler

- `generate_exercise_endpoint()` — POST `/api/ai/exercise`.
- `evaluate_session()` — POST `/api/ai/evaluate`.
- `get_session_review()` — GET `/api/ai/review/{session_id}`.
- `transcribe_audio_endpoint()` — POST `/api/ai/transcribe`.
- `session_audio()` — POST `/api/ai/tts/session/{session_id}`.
- `upload_material()` — POST `/api/materials`.
- `get_payment_proof_url()` — GET `/api/storage/proof/{registration_id}`.
- `edit_account()` — PATCH `/api/admin/accounts/{role}/{target_id}`.
- `add_account_class()` — PUT `/api/admin/accounts/student/{target_id}/classes/{class_id}`.
- `review_recommendation()` — POST `/api/admin/recommendations/{recommendation_id}/review`.
- Approve-registration Edge — POST `/functions/v1/approve-registration`; handler anonim Deno.serve,
  sehingga panah memakai actual browser `fetch()` dan actual SDK `rpc()/inviteUserByEmail()`.

## Koreksi terhadap naskah lama dan batas implementasi

1. Reading tidak menggunakan perekaman/Whisper/STT/TTS. Dua dokumen20 UC yang
   diperiksa sudah menyebut objective Reading; contoh kesalahan copy Speaking pada
   varian lain tidak digeneralisasi sebagai isi semua dokumen. Speaking memakai
   STT aktual `gpt-transcribe`, bukan menganggap istilah Whisper lama sebagai nama
   model aktif. Evaluasi transkrip tidak menilai pronunciation/accent menyeluruh.
2. Naskah lama menyatakan frontend tidak pernah mengakses database langsung.
   Source sekarang menggunakan Supabase SDK dan Edge Functions langsung di banyak
   fitur; diagram baru mengikuti komunikasi tersebut.
3. Upload PDF lama menggambarkan ekstraksi, pembersihan teks dan status ready/failed.
   Upload sekarang menyimpan PDF privat dan metadata; active Generation memakai
   native PDF file input Generator/Verifier, tanpa local lesson-text extraction.
4. Tidak menggambar automatic fallback ke model lain. Bounded retry/rejection ada,
   tetapi tidak dirinci untuk menyederhanakan alur.
5. Reading/Listening lima MCQ dinilai deterministik. Writing/Speaking menggunakan
   AI assessment sesuai task/jawaban server; saved History tidak melakukan regrade.
6. UC13 PARTIAL: recent5 sessions menampilkan label skill/tanggal/skor. Belum ada
   filter full history per skill atau Teacher answer-review detail.
7. UC17 PARTIAL terhadap skenario yang menjanjikan audit log umum. Operasi profil,
   status, reset dan create Teacher tersedia, tetapi tidak mengarang delete fisik
   atau generic audit log. Student provisioning adalah UC15.
8. UC18 PARTIAL: create/edit class tersedia, katalog CEFR read-only. Tidak ada CRUD
   level/prompt-rule editor atau class-level binding yang dijanjikan skenario lama.
9. UC19 PARTIAL: student enrollment dan teacher assignment tersedia melalui jalur
   berbeda. Tidak ada notification/audit umum; kapasitas bersumber classes.capacity.
10. UC20 PARTIAL: perubahan existing CEFR melalui recommendation review transactional;
    initial-level assignment hanya saat null. Direct override bebas, persisted reject
    reason, class-level matching dan notification lama tidak digambar sebagai tersedia.
11. Known issues answer position A, feedback Reading menyebut audio, weekly analytics
    lintas tahun dan error Analytics tidak diperbaiki pada tugas dokumentasi ini.
    Tidak ada klaim teacher/academic validation atau Supabase deployment verification.

## Validasi dan preview

Tepat20 Activity +20 Sequence =40 `.puml`, satu pasangan setiap UC01–UC20.
Pemeriksaan statis meliputi unique IDs, title, start/end, swimlanes, balanced
decision/group blocks, operation parentheses, function/source traceability dan
scope masing-masing skill. Tidak ada include/resource URL eksternal dalam PlantUML.

Java, PlantUML dan Graphviz `dot` tidak ditemukan pada PATH environment yang diperiksa.
Tidak ada dependency diinstal atau external renderer dipanggil. **Sintaks belum
diverifikasi oleh PlantUML renderer; visual rendering belum diverifikasi.**
Pemeriksaan struktural bukan pengganti parser/visual QA. Preview PNG: **0**.
Setelah renderer lokal tersedia, render seluruh activity/sequence ke masing-masing
`preview/activity/` dan `preview/sequence/`, lalu periksa ukuran/font sebelum Word.

Verdict: **UML COMPLETE — RENDER NOT VERIFIED**.

## Urutan penyisipan Bab 4

Pertahankan Use Case Diagram. Pada subbab Activity masukkan UC01–UC20 berurutan,
kemudian pada subbab Sequence masukkan UC01–UC20 dengan nama UC identik. Jika memakai
nomor gambar dua dokumen20 UC, Activity mengikuti15–34 dan Sequence35–54; sesuaikan
caption Word terhadap dokumen final, jangan menimpa Use Case atau menyamarkan PARTIAL.

Source React/FastAPI/SQL/config, Word asli, Git/index, historical artifacts dan
backup tidak dimodifikasi. Tidak ada app startup, live Supabase/Auth/Storage,
OpenAI call, Evaluation, Generation, migration, restart atau commit/push.

### Batas pemeriksaan preservation

Hash source aplikasi, seluruh existing repository files, empat dokumen Word asli,
branch/HEAD/staging/index,25 ledger dan encrypted backup identik baseline. Tepat41
file dokumentasi baru ditambahkan. Namun beberapa file log runtime mempunyai hash
berbeda pada pemeriksaan akhir. Agent tidak menulis log tersebut dan tidak menjalankan
aplikasi/request/test suite; penyebab perubahan konkuren tidak ditentukan pada tugas
UML ini. Karena itu **byte-identical preservation seluruh484 diagnostics tidak dapat
diklaim**. Tidak ada pengembalian/overwrite log untuk menyamakan hash.
