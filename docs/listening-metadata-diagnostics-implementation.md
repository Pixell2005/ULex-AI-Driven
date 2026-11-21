# Native Listening — Tahap A metadata-only diagnostics

30 Oktober 2026. Root `D:\daniel\Semester 7\Skripsi 2\ULex`, branch `feature/ulex-final-validation`, HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

**Tahap A diimplementasikan dan diverifikasi offline. Ini perbaikan observability, bukan verdict READY FOR LIVE TEST atau bukti kualitas GPT.** Konten respons historis `557e0562-f3c5-406b-93c9-278a2d0f7d6e` dan `8e7eff11-b5d0-4fc1-af49-2f63bde7d0a8` tetap UNKNOWN; instrumentation baru tidak merekonstruksi respons yang tidak disimpan.

## 1. Confirmed diagnostic defects yang diperbaiki

- Envelope completion tercatat sebelumnya, tetapi provider usage dan incomplete reason dibuang dari observability sebelum wrapper selesai. Sekarang metadata diproyeksikan ketika response dict tersedia, termasuk sebelum incomplete-envelope early exit.
- Root stage dapat tetap `PROVIDER_CALL` ketika script/evidence/Verifier menolak. Sekarang stage pertama gagal dan stage terakhir tercapai dicatat secara Listening-specific, dan root stage dimajukan ke boundary yang benar.
- Top-level field set PASS berpotensi dibaca sebagai full validation PASS. V2 mempunyai `top_level_fields_status`, `local_validation_status`, `verifier_contract_status`; marker lama tetap tersedia dengan `schema_validation_scope=LEGACY_MARKER_NOT_FULL_VALIDATION`.
- Evidence rejection sebelumnya tidak mempunyai ordinal atau hasil raw/canonical membership. V2 merekam fakta mapping Q1–Q5 tanpa quote/offset/hash.
- Verifier global failure flags dipertahankan; false per-question booleans yang benar-benar tersedia kini diproyeksikan terpisah. Tidak ada inferred per-question blame dari global `cefr_suitable` atau `distractors_distinct`.
- Sink kini memproyeksikan ulang **hanya Listening namespace** melalui allowlist untuk mencegah arbitrary nested fields ikut diserialisasi.

Tidak ada parser rules, evidence normalization, semantic checks, prompt, provider payload, model atau persistence rules yang dilonggarkan untuk membuat tes PASS.

## 2. Provider call metadata

Setiap call mempunyai server request UUID, attempt 1–2, role generation/verifier, ordinal 1–4, configured max output tokens dari payload aktual, reported completion status, independently checked envelope/parse statuses, incomplete reason category dan output-text length bucket.

Usage projection mencakup input/output/total tokens dan optional output-details reasoning tokens. Container validity dan masing-masing scalar dibedakan:

| State | Makna |
|---|---|
| ABSENT | Field atau parent path tidak dikembalikan |
| NULL | Field/parent eksplisit null |
| INVALID | Salah tipe, bool, negatif atau melewati diagnostic count bound |
| ZERO | Provider melaporkan exact integer 0 |
| VALID | Exact integer positif dalam diagnostic bound |

Numeric diagnostic bound adalah 0–1.000.000, **bukan** perubahan provider token limit. Invalid value tidak disimpan atau diam-diam diclamp. Reasoning count tidak dijumlahkan dengan output count untuk mengarang alokasi baru. Absent usage tidak diubah menjadi nol. Optional fields tidak dianggap dijamin tersedia dari provider.

Incomplete reason `max_output_tokens` diproyeksikan sebagai MAX_OUTPUT_TOKENS, `content_filter` sebagai CONTENT_FILTER; unknown string menjadi OTHER tanpa original value, absent/null/invalid tetap terpisah. Tidak menyimpan reasoning items, prompt, message, raw response, error body atau exception text.

Output-text state dan bucket tersedia juga ketika response incomplete atau JSON nantinya invalid, jika text dapat diamati. Inspection output dibatasi 16 items × 16 content parts; overflow ditandai. Pada valid single-text envelope, bucket dihitung dari text yang benar-benar diparse. Ini panjang karakter, bukan token count atau semantic completeness.

## 3. Stage, evidence dan Verifier

V2 mencatat RESPONSE_ENVELOPE, JSON_PARSE, TOP_LEVEL_FIELDS, SCRIPT_CONTENT, SCRIPT_FORMAT, QUESTIONS, EVIDENCE, KEY, BLUEPRINT, VERIFIER_CONTRACT, VERIFIER_VERDICT, SNAPSHOT_ENCODE dan PERSISTENCE. PROVIDER_CALL tetap ada untuk call in-flight/failure; SNAPSHOT_FIELDS dan CANONICAL_BINDING membedakan kesalahan envelope/identity/source dari script-format failure.

Setiap attempt mempunyai `first_failed_stage`, `last_reached_stage`, `terminal_outcome` dan bounded first-occurrence stage history. Detail urutan call/role disimpan pada call records, sehingga stage history tidak perlu mengulang setiap question transition. `REJECTED`, `ERROR`, `CANCELLED`, `ACCEPTED` merupakan outcome **candidate attempt**; ACCEPTED bukan bukti database commit. Root persistence reached/succeeded dan HTTP result tetap terpisah.

Stage observers di `validate()` hanya aktif pada generation validation scope. Revalidation untuk encode/saved reads tidak menimpa stage generation dengan per-question transitions. Urutan checks, exceptions/messages dan acceptance conditions tetap sama. Cancellation tetap diteruskan, client cleanup tetap dilakukan, dan middleware context reset diuji juga saat sink gagal.

Evidence per item hanya menyimpan:

- Server-derived ordinal Q1–Q5, bukan untrusted free-form ID.
- Raw exact membership dan canonical exact membership bila input valid.
- RAW_EXACT / WHITESPACE_ONLY_MAPPED / NO_CONTIGUOUS_MATCH / INVALID_INPUT / OVER_LIMIT.
- Failure stage EVIDENCE hanya jika validator benar-benar gagal di boundary tersebut.

Script equality sebelum/sesudah canonicalization merupakan boolean, tanpa content hash. Existing length bucket, ending category dan parser rejection/subreason tetap. Tidak ada quote, question/options/key, script, character offsets, PDF atau provider response yang disimpan oleh observer.

Verifier envelope/JSON statuses, explicit contract PASS/FAIL, verdict dan existing failed global flags tersedia. Per-question failed list hanya berasal dari actual false `supported`/`audible_answer` setelah contract valid. Empty list dengan global failure tetap mungkin dan tidak berarti semua item telah dinilai baik secara akademis.

## 4. Versioning, bounds dan non-interference

- Listening record baru `version=2`; legacy fields tetap dipertahankan. Projection menerima record v1; historical files tidak dimigrasi atau ditulis ulang. Reader perlu mengenali v2 dan tidak menganggap absent v2 fields pada v1 sebagai zero/PASS.
- Maksimal dua attempts, empat call records, lima evidence/per-question entries dan 24 distinct stage events per attempt. Observer overflow tidak menambah business calls.
- Final Listening metadata projection ditargetkan maksimal **16.384 bytes compact JSON**. Unknown fields/type/category dibuang. Jika perlu, optional stage history dibuang dengan overflow marker; bila masih terlalu besar, minimal bounded record mempertahankan overflow/count/persistence facts. Provider/script content tidak pernah menjadi fallback overflow payload.
- Final projection tidak merefactor/filter ulang diagnostics skill lain. Root tambahan stage names hanya dipakai hook Listening pada source yang diperiksa.
- Observer entry points menangkap instrumentation exceptions tanpa mencatat private errors. Sink/projector failure tidak mengubah HTTP response, provider calls atau result. Diagnostics disabled tidak mengubah business packets/persisted result.
- Tidak ada RAM private capture, endpoint, inspection UI, new config flag atau `.env` change. Existing deep diagnostics tidak diaktifkan. Test process memakai isolated synthetic settings dan deep diagnostics false; ini tidak mengubah konfigurasi server.

Existing rotation/writer policy tidak diubah: 64 KiB handler dengan tiga backups, bukan TTL atau bukti multi-process safe rotation. Concurrency di worker melalui ContextVars diuji; beberapa process yang merotasi sink sama tetap memerlukan kebijakan operasional terpisah. Sink unavailable dapat berarti metadata tidak tersimpan; jangan menyimpulkan nol calls dari trace yang hilang.

## 5. Before/after — ilustrasi sintetis, bukan trace historis

Sebelum, local failure bisa terlihat seperti berikut pada metadata lama:

```json
{"final_stage":"PROVIDER_CALL","listening_native":{"version":1,"total_provider_calls":2,"attempts":[{"attempt":1,"schema_validation_status":"PASS","local_validation_rejection_code":"SCRIPT_INVALID","script_parser_reason":"TRAILING_UNTERMINATED_TEXT"}]}}
```

Sesudah, selected fields dari pola sintetis yang sama lebih eksplisit:

```json
{"final_stage":"SCRIPT_FORMAT","listening_native":{"version":2,"total_provider_calls":2,"attempts":[{"attempt":1,"schema_validation_scope":"LEGACY_MARKER_NOT_FULL_VALIDATION","top_level_fields_status":"PASS","local_validation_status":"FAIL","first_failed_stage":"SCRIPT_FORMAT","last_reached_stage":"SCRIPT_FORMAT","terminal_outcome":"REJECTED","local_validation_rejection_code":"SCRIPT_INVALID","script_parser_reason":"TRAILING_UNTERMINATED_TEXT"}],"calls":[{"request_id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","attempt":1,"role":"generation","ordinal":1,"configured_max_output_tokens":7000,"completion_status":"COMPLETE","usage":{"output_tokens":{"state":"ABSENT"}}}]}}
```

Contoh di atas disingkat untuk keterbacaan; second attempt/call tidak ditampilkan, bukan hilang dari actual record. State token usage yang lain misalnya `{"state":"ZERO","value":0}` versus `{"state":"INVALID"}`; keduanya berbeda dari ABSENT. Explicit provider exhaustion mencatat incomplete reason MAX_OUTPUT_TOKENS pada call, sedangkan completed JSON dengan incomplete script tetap menjadi SCRIPT_FORMAT rejection.

Contoh mapping sintetis:

```json
{"ordinal":"Q1","raw_exact":false,"canonical_exact":true,"mapping":"WHITESPACE_ONLY_MAPPED","failure_stage":null}
```

Untuk pola tiga-call, attempt 1 dapat mempunyai VERIFIER_VERDICT rejection dengan global failed checks dan empty per-question list; attempt 2 mempunyai EVIDENCE rejection/NO_CONTIGUOUS_MATCH. Tidak menambahkan diagnosis FACT_CHANGED atau soal tertentu dari global flags.

## 6. Red/green dan relevant regression

Evidence baru: `.local-tests/listening-metadata/`. Real synchronous/asynchronous HTTP transports diblokir sebelum import. Provider calls memakai SDK MockTransport; database/storage boundaries dimock. Historical report-writing tests dialihkan ke folder evidence baru. Tidak ada live OpenAI/Supabase/Storage/Auth operation.

| Pemeriksaan | Hasil |
|---|---|
| Existing relevant baseline | 165 executions PASS; termasuk sembilan termination tests yang terpilih dua kali pada baseline runner. Unique selected pre-existing suite 156 executions |
| Red metadata tests | 7 methods: 9 failure entries, 4 errors untuk field/version/module/stage yang belum ada |
| Green awal | 7 methods PASS |
| Final backend relevant regression | **170 executions PASS**: 156 pre-existing tests + 14 metadata/privacy/concurrency/cancellation tests; 0 failure/error/skip |
| CEFR matrix di dalam backend suite | **696 scenarios / 24 kombinasi OFFLINE PASS** |
| Focused frontend Result/History/review/scores | **220 tests PASS**, 10 files, 0 failure/skip |
| Source scope check | Exact before hash Native Listening pulih setelah hanya metadata hooks/imports dibalik di memori |
| Whitespace diff check | PASS; existing auto-CRLF warnings bukan diff errors |

Scope backend meliputi Listening A1–C2, native Reading/Speaking/Writing, mandatory semantic veto, source/evidence/key/binding negatives, CRLF/colon/Unicode whitespace/closing punctuation, actual local audio codec dengan mocked speech, Evaluation/saved Review/History dan feedback. Frontend suites meliputi dynamic/critical Result, Evaluation Feedback, scores, semantic review dan Writing/history trust/binding. Tidak mengulang broad legacy baseline atau mengklaim semua test repository bersih; baseline failures sebelumnya tidak dinyatakan terselesaikan oleh instrumentasi ini.

Final tests mencakup dua-call SCRIPT_INVALID dan tiga-call Verifier→evidence failure, completed JSON/incomplete script versus provider incomplete/max-output reason, usage absent/null/zero/bool/negative/float/extreme, per-item false flags versus global flags, exact/whitespace mapping, invalid-no-persistence, 4-call cap, strict sink projection/forced small-cap overflow, unknown reason/content suppression, observer/projector/sink failures, disabled/enabled provider packet/result/persistence parity, concurrent two-Student service contexts dan middleware cancellation cleanup. Existing authenticated native ownership/session/action tests tetap ikut regression.

### Run yang terputus karena resource

Satu pengulangan backend+frontend bersamaan terputus setelah Node melaporkan **out-of-memory**; backend run itu berhenti dengan partial ERROR entries dan tidak menghasilkan final result baru. Run tersebut tidak dihitung PASS atau disamarkan sebagai code regression yang telah didiagnosis. Tidak menghentikan server/unknown process. Setelah tidak ada test runner tugas ini yang masih aktif, suite backend diulang sendiri (170 PASS), kemudian file frontend yang sama dijalankan satu worker tanpa file parallelism (220 PASS). Log run terputus tetap dipertahankan; hanya hasil sequential yang dipakai sebagai final evidence.

## 7. Security dan preservation

Projection dan sink tests memasukkan synthetic private markers pada arbitrary provider fields, malformed usage/reasons dan unknown nested trace fields. Marker tersebut tidak keluar pada projected/sink JSON. No raw private fixture digunakan. Invalid counts tidak disimpan; unknown enum tidak dipantulkan. Tidak ada reasoning/prompt/message/exception text pada metadata baru. Ini validasi source/test boundaries, bukan klaim audit seluruh third-party telemetry atau OS memory.

Config/models, max output tokens, retry settings dan call schedules tidak diubah. In-memory inverse dari Native Listening mengembalikan **exact baseline SHA-256** setelah hanya instrumentation hooks dihapus: bukti tambahan bahwa guard validation, prompt dan provider payload tetap. No parser/evidence formatter changes. Reading, Speaking, Writing, frontend, SQL, legacy diagnostics/ledgers/backups di luar daftar file berikut dipertahankan terhadap snapshot awal; Git branch/HEAD/index tetap.

## 8. Exact files changed

1. `backend/app/core/listening_metadata.py` — baru: primitive projection, provider states/correlation, stage/evidence/verifier facts, caps/final allowlist.
2. `backend/app/core/listening_generation_diagnostics.py` — bridge compatible legacy events ke v2, overflow marker.
3. `backend/app/core/generation_diagnostics.py` — allowed root stages dan Listening-only final sink projection.
4. `backend/app/services/listening_native.py` — observational hooks pada existing request/validation/Verifier/encode boundaries dan cancellation metadata; keputusan/gates sama.
5. `backend/tests/test_listening_metadata_diagnostics.py` — baru: offline red/green, parity, projection, privacy, concurrency dan cancellation.
6. `docs/listening-metadata-diagnostics-implementation.md` — laporan ini, baru.

Tidak ada migration atau perubahan public API/Result/History DTO. Tidak restart backend/frontend, commit/push/merge, menghapus untracked files atau menulis ulang diagnostics historis. Snapshot/final verification dan isolated test logs ada hanya dalam folder ignored yang disebut di atas.

## 9. Runtime preflight dan residual limitations

Belum ada loaded-worker attestation atau perubahan runtime. Source/tests di disk tidak membuktikan server aktif memakai v2. Sebelum future operation yang diotorisasi, operator perlu memastikan worker/source yang benar, effective diagnostics gate, sink permissions dan reader v2; manual code load/restart bila diperlukan berada di luar tugas ini. Jangan mengaktifkan deep/private diagnostics atau membuat paid Generation sekadar untuk membuktikan logger hidup. Tidak mengubah `.env` otomatis.

V2 membantu membedakan reported token exhaustion, stage yang menolak, observed length/ending, exact membership dan failed Verifier flags. V2 **tidak** membedakan complete grammatical sentence tanpa terminal punctuation dari incomplete fragment hanya dari WORD_OR_NUMBER. Near-limit dan token count bukan bukti model maxLength clipping; COMPLETE JSON bukan semantic completeness. NO_MATCH tidak menjelaskan asal quote yang salah. Global CEFR/distractor flags tidak membuktikan model benar/salah atau menunjukkan soal tertentu. Usage dapat tetap absent dari provider.

Exact causes dua request historis tetap UNKNOWN. Tidak ada private candidate inspection atau rekonstruksi. Keberhasilan 170 backend/220 frontend tests membuktikan instrumentation/control-flow/privacy parity pada synthetic fixtures, bukan kualitas C2 atau READY FOR LIVE TEST.
