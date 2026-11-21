# P1C Reading V2 dan kompatibilitas Legacy V1

**Checkpoint lokal. NO-GO untuk deployment.** Basis `7d1454431ff916b41afefdad19fdffedcdf9e6f2` pada `feature/exercise-feedback-improvement`. Target akses panelis Selasa, 10 November 2026 tidak mengubah syarat verifikasi.

## Perubahan kontrak

SQL 009 menolak `provider`, `token`, dan `verifier` sebagai substring, walaupun validator Python mengizinkan istilah itu dalam penjelasan yang sah. Metadata semacam ini mencapai tahap simpan melalui Migration 012 lalu gagal tanpa membuat sesi. Arah sebaliknya juga terjadi. Metadata V1 yang sudah disimpan oleh SQL 009 kadang tidak bisa dibaca oleh Python yang lebih ketat.

- Generation Reading baru hanya menulis metadata versi integer `2` setelah Semantic Verifier dan validasi server. Writer tidak memakai fallback V1. Draft SQL menambahkan cabang V2 ke validator CHECK existing dan mewajibkan V2 untuk insert Reading baru di `ulex_generation_private.persist_core`. RPC, Singleflight, CHECK, ACL, RLS, dan prosedur recovery tetap sama. SQL draft sengaja diblokir dengan `NONDEPLOYABLE` dan tetap berada di `docs/proposals`.
- Reader V1 hanya melayani metadata tersimpan. Kunci, struktur, scope, hash passage, dan offset tetap diperiksa. Snapshot native juga harus cocok dengan action, pemilik, materi, kelas, chapter, level, soal, serta binding jawaban dan skor. Metadata SQL NULL tetap memakai jalur legacy tersendiri. Pembaca menyaring penjelasan yang cocok dengan pola disclosure dari tampilan publik tanpa mengubah review tersimpan atau digest binding.
- Final review menemukan tiga bypass berbasis whitespace pada contoh sintetis. Python dan SQL sekarang memeriksa pola disclosure terstruktur pada teks asli dan salinan deteksi dengan whitespace yang dipetakan ke spasi. V1 historis masih diterima oleh CHECK. Proyeksi publik menyembunyikan field yang terdeteksi. Teks asli, skor, jawaban, evidence, dan metadata tetap utuh.

## Regresi offline

| Pemeriksaan | Hasil |
| --- | --- |
| PostgreSQL 18.3 disposable, harness `verify_reading.py` | 295 pemeriksaan PASS. Termasuk CHECK, ACL/RLS, RPC 012, persist/recovery, UPDATE historis tanpa perubahan isi, penolakan evidence rusak dan mixed rollout. Identitas cluster diverifikasi sebelum DDL, lalu cluster dihentikan. PostgreSQL 17 lokal tidak bisa membuat cluster karena `share/postgres.bki` tidak tersedia. Parity versi production belum terverifikasi. |
| 45 mismatch yang diketahui | Tujuh istilah biasa lolos kedua writer, delapan fixture batas identifier ditolak kedua writer, dan 30 fixture yang hanya lolos SQL 009 tetap bisa dibaca sebagai V1. Semua 115 keputusan SQL historis tetap sama, dengan satu perubahan yang disengaja untuk menerima versi integer V2 pada fixture yang valid. |
| Korpus baru | 292 kasus termasuk variasi Unicode dan disclosure. Empat input versi V1 historis hanya diterima cabang CHECK lama dan ditolak jalur tulis baru. Satu batas leksikal JSONB tetap ada. PostgreSQL mengubah `2e0` menjadi `2`, sedangkan Python menolak float. Writer resmi membentuk integer dan ACL melarang browser memanggil RPC persistence. |
| Reading native dan historis | 24/24 Generation A1–C2 tersimpan melalui RPC 012. Skor Evaluation kontrol 0, 20, 40, 60, 80, dan 100. Recovery tidak memanggil provider lagi. Ada 71 fixture legacy, termasuk NULL, serta dua snapshot native V1. Fixture historis lulus UPDATE tanpa mengubah hash row maupun binding. |
| Backend terarah | 52 PASS. Termasuk `test_reading_review_backward_compatibility`, `test_reading_native_pdf`, `test_reading_evidence_anchor`, `test_reading_v1_parity_candidate`, kontrak metadata/meaning, perilaku worker lama dan otorisasi owner. |
| Backend luas dan matriks Generation | 467 PASS, 26 FAIL baseline, 4 SKIP baseline dari 497 tes. ID fail, error, dan skip sama seperti audit sebelum checkpoint. Seluruh 696 skenario Generation PASS dan hasil matriks sama. |
| P1A dan P1B | 99 request otorisasi P1A dengan hasil identik ke baseline. 34 kelompok pemeriksaan P1B di PostgreSQL/ASGI, termasuk dua worker, fencing, receipt, CAS, recovery, dan rollback. |
| Frontend Result/History | 105 PASS dari delapan file. Reading/Listening evidence, Writing/Speaking corrections, isolasi identitas History, dan status Evaluation. Tidak ada perubahan dependency, TypeScript, atau frontend bundle dalam kandidat ini. |

Tidak ada akses database live atau panggilan berbayar. Seluruh provider dimock. Output audit lokal ada di `.local-tests/p1c-reading-final-checkpoint-20261108/`. Hasil PostgreSQL disposable dan korpus sintetis tidak menjamin kelengkapan seluruh bentuk metadata production atau mendeteksi semua paraphrase disclosure. Kebijakan Unicode V2 dipasangkan dengan Unicode 15.1.0. Dua metadata versi berbeda tidak boleh dicampur dalam snapshot Reading yang sama.

<details>
<summary>ID tes baseline yang masih gagal atau dilewati</summary>

26 FAIL yang sama dengan audit baseline. Assertions tetap aktif.

```text
test_validator_remaining_contracts.RemainingContractTests.test_v1_paired_source_patch_and_historical_migrations_pinned
test_listening_audio.PreservationTests.test_l3_scope_preserves_reading_generation_scoring_storage_and_migrations
test_listening_segment_reuse.PreservationTests.test_raw_production_scope_and_integrity_parser_timeouts_unchanged
test_semantic_review_metadata.RichGenerationRouteTests.test_generation_keeps_metadata_server_side_in_atomic_rpc_only
test_semantic_review_metadata.RichGenerationRouteTests.test_missing_metadata_never_reaches_persistence_or_fake_review
test_semantic_review_metadata.RichReviewRouteTests.test_completed_owner_receives_whitelisted_selected_why
test_reading_v1_proposal_contracts.ReadingV1ProposalTests.test_v1_paired_source_patch_and_historical_migrations_pinned
test_reading_v1_preservation.ReadingV1PreservationTests.test_all_checkpoint_pins_and_negative_mutations
test_speaking_feedback_schema.SchemaTests.test_identity_scope_unchanged_and_no_unrelated_production_changes
test_phase16f2_review.RouteTests.test_failed_persistence_returns_no_review
test_phase16f2_review.RouteTests.test_historical_missing_answers_no_fabricated_review
test_phase16f2_review.RouteTests.test_productive_feedback_persisted_recovered_and_client_metadata_ignored
test_phase16f2_review.RouteTests.test_reading_evaluation_60_persisted_before_review_no_stored_keys
test_writing_feedback_generalization.MatrixTests.test_preservation_only_recognizes_the_exact_approved_delta
test_writing_feedback_safeguards.SafeguardTests.test_exact_preservation_delta_does_not_hide_unapproved_changes
test_writing_feedback_experience.FeedbackContractTests.test_only_exact_reviewed_delta_is_normalized_for_historical_comparisons
test_speaking_feedback_contract.PreservationTests.test_only_feedback_contract_and_evaluation_metadata_changed
test_speaking_feedback_verdict_diagnostics.PreservationTests.test_exact_production_scope_and_diagnostics_function_preservation
test_speaking_feedback_verdict_diagnostics.PreservationTests.test_semantics_whole_ast_identical_after_removing_exact_observation
test_speaking_feedback_verifier.PreservationTests.test_only_verifier_boundary_files_changed
test_speaking_pending.PreservationTests.test_only_recovery_routes_and_speaking_ui_changed
test_speaking_transcript_faithfulness.PreservationTests.test_entire_semantic_module_unchanged_except_explicit_role_contract
test_speaking_transcript_faithfulness.PreservationTests.test_exact_scope_score_calibration_other_functions_constants_and_identity_frozen
test_writing_ai_first.PreservationTests.test_exact_delta_pins_and_unknown_edits_fail_closed
test_writing_ai_first_policy.PreservationTests.test_policy_delta_is_exact_and_unknown_changes_are_not_normalized
test_writing_native_pdf.NativePreservationTests.test_approved_exact_delta_and_unknown_edits
```

Empat SKIP yang sama dari `test_generation_singleflight.ConnectedTests` pada suite luas. Harness PostgreSQL terisolasi tetap menguji persistence dan recovery secara terpisah.

```text
test_definitive_failure_does_not_generate_again_on_same_action
test_distinct_actions_same_or_different_students_proceed_in_parallel
test_duplicate_request_across_independent_rpc_connections_never_calls_provider
test_lost_persistence_ack_recovers_without_provider_replay
```

</details>

## Checklist GO/NO-GO staging dan deployment

| Gate | Syarat GO |
| --- | --- |
| Otorisasi dan versi database | Persetujuan terpisah untuk staging atau production dan SQL versi yang akan diterapkan. Cocokkan versi/encoding/locale PostgreSQL, body validator/core, definisi CHECK, signatures dan ACL RPC, RLS dan schema cache. Gunakan SQL SELECT-only dari audit sebelumnya sebagai daftar pemeriksaan. Hasil katalog tidak membuktikan versi Python worker. |
| Isolasi rollout | Tutup Reading Generation sebelum mengganti worker atau SQL. Drain semua worker lama dan pastikan request in-flight sudah selesai atau fenced. Siapkan backup yang dapat dipulihkan serta pembaca yang mengerti V1 dan V2. Terapkan SQL yang disetujui dan backend V2 sebagai satu rollout terkoordinasi. |
| Attestasi backend | Cocokkan build immutable dengan proses yang melayani trafik. Pastikan seluruh worker memakai writer, reader, pola disclosure, serta versi Unicode yang sesuai dan Generation Singleflight aktif. Backend V2 tidak boleh diaktifkan dengan SQL 009 lama. Campuran ini direproduksi offline menghasilkan 502 setelah dua panggilan mock tanpa commit. Mengulang action yang sama tidak memulai panggilan baru. |
| Readback dan akses | Buktikan V1 non-NULL, legacy NULL, dan V2 dapat dibaca oleh worker yang benar. Cocokkan skor, jawaban, provenance, evidence dan status History. Periksa RPC di bawah peran backend yang benar serta penolakan akses untuk browser/non-owner. |
| Membuka Generation | Buka kembali hanya setelah semua gate lulus, termasuk persistence/recovery staging dengan konfigurasi yang akan dipakai. Jika salah satu gagal atau belum terverifikasi, pertahankan NO-GO dan tutup Generation. |
| Rollback | Pertahankan semua data V1 dan V2. Setelah V2 tersimpan, backend/SQL lama bisa menolak readback atau UPDATE. Jangan otomatis menurunkan versi atau menghapus baris. Tutup Generation dan pertahankan reader yang mengerti V2 sambil memakai perbaikan maju atau rollback yang telah diuji tanpa kehilangan hasil. |
