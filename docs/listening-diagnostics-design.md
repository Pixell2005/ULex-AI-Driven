# Native Listening Generation — diagnostic investigation and design

30 Oktober 2026. Project `D:\daniel\Semester 7\Skripsi 2\ULex`, branch `feature/ulex-final-validation`, HEAD `ceeba248281322495c5318028dbf82e21cc87255`.

**Status: desain saja; tidak ada implementasi production atau capture baru yang diaktifkan. Akar masalah isi respons historis tetap UNKNOWN.** Metadata yang lebih baik layak diimplementasikan dan diuji offline sebelum pengujian berbayar berikutnya, tetapi metadata saja tidak dapat memastikan kelengkapan gramatikal atau membenarkan penilaian CEFR model. Laporan ini tidak memberikan READY FOR LIVE TEST.

Seluruh path di bawah relatif terhadap root tersebut. Investigasi membaca tiga laporan yang diminta, source aktual, dan hanya field presence/stage allowlisted pada dua existing safe traces. Tidak membaca raw private captures, PDF, credentials atau raw provider response; tidak memanggil layanan live atau menjalankan ulang regression. Konfigurasi yang dibahas adalah kemampuan/default **source di disk**, bukan attestation effective configuration atau loaded code worker yang sedang berjalan.

## 1. Current diagnostic architecture

### Request dan correlation

`app/core/generation_diagnostics.middleware` membungkus POST `/api/ai/exercise` ketika `GENERATION_DIAGNOSTICS` aktif dan environment development/test. Ia membuat `Trace` dengan server-generated request UUID, menyimpan object itu dalam `ContextVar`, menambahkan `X-ULex-Request-ID` ke response, mencatat HTTP result dan melakukan final emission/reset.

Default source config: `GENERATION_DIAGNOSTICS=True`, `GENERATION_DEEP_DIAGNOSTICS=False`; gating environment tetap berlaku. Request ID merupakan correlation identifier, **bukan** credential atau izin membuka diagnostics. Root metadata juga dapat memuat valid action/material UUID; karena itu log tetap perlu akses filesystem terbatas, bukan dianggap anonim.

`generation.jsonl` memakai rotating handler 65.536 bytes dan tiga backups. Ini size-based rotation, **bukan TTL** dan bukan hard per-record size limit. Thread lock melindungi setup logger di satu process; tidak membuktikan aman untuk beberapa worker yang merotasi file sama. Sink failure mempunyai fixed warning dan tidak dimaksudkan mengubah hasil aplikasi. Root emitter menserialisasi `trace.data`; keamanan terutama bergantung pada caller yang memproyeksikan field dengan benar, bukan recursive final allowlist untuk seluruh nested object.

Source writer tidak menetapkan Windows ACL khusus; effective filesystem permissions tidak di-attest dalam investigasi ini. `.gitignore`, folder bernama private, maupun environment test tidak menjadi kontrol akses atau persetujuan membuka konten.

### Native Listening

`routes/ai.py` mengotorisasi material/profile, menentukan actual CEFR, mencoba action recovery, mengunduh canonical PDF bytes, lalu memanggil `listening_native.generate()`.

Alur setiap attempt:

1. `diag.begin_attempt()` dan Listening `observe('attempt')`.
2. `listening_native.request()` membangun strict Responses payload, lalu `client.post('/responses', cast_to=Dict[str, Any], body=payload)`.
3. **Titik pertama response tersedia:** tepat setelah `await client.post` kembali. Pada titik ini full dictionary tersedia sementara, termasuk optional metadata apa pun yang dikembalikan provider. Wrapper bukan typed Responses resource; ia menggunakan generic SDK post.
4. Envelope status/error/incomplete-details diperiksa; output reasoning item dilewati, tepat satu `output_text` diekstrak dan strict JSON diparse.
5. Top-level field set candidate diperiksa. `script_shape()` menghasilkan length bucket/ending category. `canonical_candidate()` memetakan evidence ke exact source span dan tidak menulis ulang script.
6. `validate()` menjalankan identity/source/content/script, question/evidence/key dan blueprint checks.
7. Mandatory Verifier menerima PDF bytes yang sama dan canonical candidate. `accepted()` memvalidasi verdict contract, global flags, dan per-question booleans sebelum acceptance.
8. Encode/success kembali ke route; route baru mencoba atomic persistence. Invalid candidate tidak membuat practice session.

`listening_generation_diagnostics` memproyeksikan dua attempts, generator/verifier started/envelope/parse statuses, schema marker, first local rejection code, script subreasons, shape enums, verifier verdict/failed checks, accepted dan persistence-reached. `model_role` berubah menjadi role call terakhir; total call count dibatasi empat. Data disimpan pada root trace yang sama, sehingga previous attempt tetap ada saat retry.

### Outbound dan privacy filters

`outbound_transport_diagnostics` mengobservasi dua boundaries Supabase: metadata dan Storage download. Native Storage mengizinkan `MATERIAL_LOCATOR`, selain legacy `PDF_EXTRACTION`. Output hanya category/status-class/timing bucket dan server request ID; observer ini **bukan** Responses/OpenAI token-usage observer. Nilai `attempt=1` pada transport record tidak boleh ditafsirkan sebagai Listening candidate attempt: PDF biasanya diambil sebelum loop Generator.

`listening_native.private_transport()` memakai ContextVar filters untuk HTTP transport loggers dan `writing_models.private_request()` untuk SDK loggers. Filter ini membantu menekan payload logs dalam call terkait; ia tidak membuktikan seluruh third-party telemetry/crash-dump configuration aman. Tidak mengaktifkan logger debug SDK/HTTP sebagai pengganti diagnostics.

### Existing deep diagnostics bukan rekomendasi live

`deep_generation_diagnostics.py` adalah fasilitas lama yang dapat menyimpan redacted candidate excerpts pada `.diagnostics/private/<request-id>.json`. Source gates: metadata diagnostics, deep flag dan `APP_ENV=test`; limits 30 candidates, 262.144 bytes, string 3000, item 40, cross-process capture lock. Finish menulis file eksklusif; ini **disk-backed**, bukan ephemeral RAM dan bukan time-limited private live inspection.

Label environment `test` tidak secara teknis membuktikan semua transports dimock. Jangan mengubah environment ke test atau mengaktifkan deep flag untuk men-debug akun/data live. Native Listening tidak memanggil legacy `deep.begin_candidate/provider_passage` capture hooks. Mengaktifkan fasilitas tersebut tidak menjamin kandidat native yang ditolak tertangkap, dan menambah risiko file privat. Redaction regex juga bukan bukti bahwa teks privat menjadi public-safe. Fasilitas lama tidak diubah/dihapus pada tugas ini.

## 2. Metadata tersedia versus tercatat

| Data | Di source/call boundary | Tercatat sekarang | Keterbatasan |
|---|---|---|---|
| Completion status | Dibaca dari response dict | COMPLETE/INCOMPLETE/ERROR/INVALID/REFUSED | Completed envelope bukan semantic completeness |
| `incomplete_details` | Diperiksa apakah non-null | Hanya kategori agregat | Reason spesifik belum diproyeksikan |
| Provider error | Exception atau error object tersedia sementara | Generic provider/API or envelope code | Status class/transport family Responses belum rinci; body/message tidak boleh dicopy |
| Output/input/total usage | Dapat tersedia **jika** provider menyertakannya dalam dict | Tidak diproyeksikan oleh wrapper | Historical logs tidak dapat merekonstruksi usage yang hilang |
| Reasoning token count/allocation | Conditional pada optional usage details | Tidak tercatat | Jangan infer dari visible text atau meminta/log reasoning content |
| Schema | Server mengetahui schema name/definition yang dikirim | Envelope/parse dan satu schema marker | Tidak ada bukti provider mengembalikan/menjamin full schema hanya dari marker PASS |
| Output text length | `parts[0]` tersedia sebelum JSON parse | Tidak tercatat | Tidak sama dengan script length atau output tokens |
| Script length/ending | `script_shape()` sebelum local validation | Bucket dan category pada source terbaru | Belum ada pada dua trace historis; tidak membuktikan worker terbaru loaded |
| Script identity sebelum/sesudah canonicalization | Kedua string dapat dibandingkan sementara | Tidak ada explicit equality marker | Mapper source saat ini hanya mengubah evidence |
| Evidence mismatch | Original quote dan canonical quote/script tersedia sementara | `EVIDENCE_NOT_IN_SCRIPT` | Tidak menyebut item atau hasil mapping; tidak menunjukkan asal kesalahan |
| Verifier rejection | Global flags dan per-question booleans tersedia | Failed-check categories + verdict | Per-question false booleans diringkas; global CEFR/distractor flag tidak menunjuk soal tertentu |
| Exact semantic reason/model reasoning | Tidak ada dalam verdict schema | Tidak ada | Raw candidate sekalipun tidak menjelaskan internal reasoning model |

Optional usage paths seperti `usage.output_tokens` dan `usage.output_tokens_details.reasoning_tokens` merupakan **input yang perlu divalidasi jika ditemukan**, bukan klaim field wajib tersedia untuk setiap provider response/model. Tidak melakukan API/schema capability probe. Absent, null, invalid type dan reported zero harus dibedakan. Max output tokens yang dikonfigurasi bukan actual usage.

## 3. Information loss points yang terkonfirmasi

1. `request()` tidak mengekstrak usage atau incomplete reason sebelum early envelope rejection. Metadata tersebut tidak ikut return value ke caller dan hilang dari observability saat frame dilepas.
2. Exception provider diganti fixed RuntimeError; ini menjaga privacy tetapi menggabungkan transport/API failure classes. Tidak boleh mengembalikan `str(exc)` untuk mendapatkan detail.
3. Top-level `set(candidate)` menghasilkan schema PASS sebelum script/questions selesai. Beberapa local structure failures kemudian mengubah marker menjadi FAIL. Satu marker mempunyai scope yang kurang jelas; PASS historis tidak berarti entire local schema/business validation PASS.
4. Native wrapper mengatur root stage `PROVIDER_CALL`; local parser/validator dan `accepted()` tidak selalu memajukan stage tersebut. Pada **kedua trace historis yang diperiksa**, root final stage adalah `PROVIDER_CALL`, meskipun nested reasons menunjukkan local rejection atau semantic verdict. Stage root saja dapat menyesatkan.
5. `canonical_candidate()` membuat candidate baru; original evidence whitespace representation tidak diproyeksikan. Setelah mapping, observer hanya melihat canonical quote. Script tetap identik menurut source; belum ada explicit per-attempt identity assertion dalam trace.
6. `validate()` berhenti pada first failure dan exception tidak membawa question ordinal atau stage terstruktur untuk seluruh jenis kesalahan. Subsequent question problems memang belum dinilai; diagnostics tidak boleh mengklaim semuanya PASS.
7. First rejection code dipertahankan, tetapi parser/Verifier substep dan outcome tidak mempunyai complete stage sequence. Generic catch/retry tidak menyimpan semua intermediate facts. Previous-rejection feedback hanya safe enums/check names; bukan history candidate.
8. Wrapper response/parts tidak disimpan setelah return; candidate/value/decision merupakan locals selama loop. Retry mengganti referensi candidate/feedback; final failure hanya menaikkan ValueError. Tidak ada durable rejected-candidate store. Python locals/traceback/GC lifetime tidak identik dengan secure erasure.
9. Successful snapshot masuk existing persistence; rejected candidates tidak. Karena persistence false, query DB bukan cara mengambil kembali raw rejected script.
10. Satu request trace diemit pada middleware finish. Crash/forced termination dapat kehilangan in-flight trace; rotation dapat menghapus record lama. Tidak adanya trace tidak otomatis berarti tidak ada provider call. Cancellation tidak boleh memicu extra capture/call atau mengubah exception flow.

Pemeriksaan hanya field presence pada safe traces menunjukkan kedua request tidak mempunyai script shape fields, provider usage, incomplete reason atau explicit validation-stage field. Root/nested usage juga absent. Ini tidak membuktikan field tersebut absent dari provider response saat itu; hanya membuktikan tidak tersimpan pada trace.

## 4. Perbandingan tiga pendekatan

| Pendekatan | Kekuatan diagnosis tanpa call GPT baru | Risiko / kompleksitas / performa | Kesesuaian |
|---|---|---|---|
| **A. Metadata-only** | Menentukan reported exhaustion, stage, format/length shape, exact membership dan failed flags; dapat menganalisis trace request yang sama | Risiko terendah jika projection ketat; implementasi kecil–sedang; O(script + evidence) dengan limit 3000/600/5, bukan NLP | Pilihan utama untuk instrumentation normal development/test; tidak membuka konten |
| **B. One-shot ephemeral operator inspection** | Exact script/evidence memungkinkan operator mereproduksi parser secara lokal dan membedakan grammatical sentence dari fragment; item review membantu menilai ambiguity | Konten tetap privat walau RAM; access/TTL/concurrency dan debugger risk membuat kompleksitas lebih tinggi; bounded copy hanya setelah explicit arm | Pelengkap opsional untuk root cause berbasis isi; bukan Student/Admin UI dan bukan otomatis |
| **C. Controlled local debugging/artifact** | Offline deterministic replay berulang lebih mudah jika kandidat tersedia melalui jalur yang diotorisasi | Risiko disk/backup/cloud sync/clipboard/dump paling tinggi; perlu consent, ACL, encryption, retention dan cleanup terpisah | Bukan default; pertimbangkan hanya jika A/B tidak cukup dan operator memberi izin spesifik |

**Rekomendasi: A terlebih dahulu, dengan B terpisah dan opt-in per request bila diperlukan. Jangan otomatis mengimplementasikan C atau memakai deep capture lama.** A cukup untuk banyak kegagalan operasional, tetapi tidak menyediakan bukti memadai untuk semua semantic completeness cases. Bila tujuan mutlak adalah menentukan isi kalimat pada kegagalan berikutnya tanpa membayar request kedua, izin dan kesiapan B harus diputuskan **sebelum** request itu. Jika private inspection tidak diizinkan, hasil grammar/semantic root cause tertentu harus tetap UNKNOWN.

Pendekatan C tidak berarti menjalankan Generation lagi: candidate yang telah tersedia dan diotorisasi dapat direplay melalui parser lokal, dengan provider/persistence disabled. Tidak ada cara mengembalikan konten historis yang memang tidak tersimpan; desain baru bukan recovery mechanism untuk dua request lama.

## 5. Recommended metadata-only contract — usulan, belum dibuat

### Correlation dan versioning

Tambahkan diagnostic schema version baru yang eksplisit. Pertahankan reader compatibility untuk version 1 dan absent fields → UNKNOWN/NOT_OBSERVED, bukan zero/PASS. Setiap call record memiliki `(server_request_id, attempt 1..2, role GENERATION/VERIFIER, ordinal 1..4)`; jangan mengandalkan mutable `model_role` terakhir saja. Request/action/material identifiers yang sudah ada cukup; jangan tambah Student name/email/JWT/provider content IDs ke log.

Gunakan server-controlled parser/prompt/schema contract IDs untuk menjelaskan versi kebijakan, bukan hash private script/evidence. ID konstanta di trace tidak membuktikan loaded worker source identity; runtime attestation tetap concern terpisah. Untuk memastikan script tidak berubah, proyeksikan equality boolean di boundary, bukan content hash yang dapat menjadi fingerprint lintas Student atau target dictionary attack.

### Minimal additional projection

- **Provider per call:** configured role/output-token cap; envelope status; allowlisted incomplete reason (contoh known `max_output_tokens` → MAX_OUTPUT_TOKENS, unknown → OTHER tanpa original string); usage presence/validity dan bounded numeric reported counts bila ada. Input/output/total/reasoning harus tersendiri; jangan menjumlah reasoning dengan output jika relationship belum diketahui. Type harus exact int, bukan bool. Out-of-range → INVALID/OVER_RANGE, bukan diam-diam clamp menjadi angka yang tampak sah. Tidak menyimpan reasoning items, messages, error body atau response repr.
- **Text size:** output-text length bucket sebelum parse, script length/ending buckets yang sudah ada. Near-cap ratio atau `budget_near_cap` hanya secondary clue, tidak diberi label exhaustion tanpa provider reason yang mendukung.
- **Scope/schema:** TOP_LEVEL_FIELD_SET_PASS terpisah dari LOCAL_STRUCTURE_PASS, SCRIPT_FORMAT_PASS dan VERIFIER_CONTRACT_PASS. Jangan mengganti seluruh marker lama tanpa version/migration reader plan.
- **Stages:** finite stages seperti RESPONSE_ENVELOPE, JSON_PARSE, TOP_LEVEL_FIELDS, SCRIPT_CONTENT, SCRIPT_FORMAT, QUESTIONS, EVIDENCE, KEY, BLUEPRINT, VERIFIER_CONTRACT, VERIFIER_VERDICT, SNAPSHOT_ENCODE, PERSISTENCE. Simpan first failed stage, last reached stage dan terminal outcome per attempt. Reuse root generic stages bila cocok; Listening detail tetap scoped agar legacy skill lain tidak berubah.
- **Evidence:** server-derived ordinal Q1–Q5, whitelisted type, original/canonical exact-membership booleans dan mapping category. Tidak mencopy untrusted question ID/string, quote, token list, offsets atau original characters.
- **Verifier:** independent envelope/JSON/contract/verdict state, existing global failed flags, dan Q1–Q5 untuk false `supported/audible_answer`. `distractors_distinct=false` global tidak boleh otomatis diatribusikan ke semua soal atau soal tertentu.
- **Observer health:** NOT_OBSERVED/SINK_UNAVAILABLE/DROPPED_OVERSIZE sebagai fixed observer status bila feasible; tidak menyimpulkan business failure dari diagnostics failure. Tidak menambah synchronous network sink.

Event history maksimal 24 finite events per attempt, dua attempts, empat call records dan lima item ordinals. Target envelope metadata Listening maksimal 16 KiB; bila projection melebihi limit, drop optional detail dengan fixed overflow marker. Counter overflow harus terlihat sebagai overflow, bukan menaikkan call budget. Project record lagi pada sink dengan exact field/type allowlist; jangan `json.dumps(response)`, `vars(exception)`, arbitrary nested `trace.data` additions atau raw candidate pada logger.

Tahap A membatasi projection tambahan tersebut pada Listening namespace. Jangan merefactor atau mengubah diagnostics skill lain untuk memasukkan fitur ini; preserve existing root envelope dan compatible readers.

Rotation policy metadata dapat tetap mengikuti existing size-based sink untuk satu writer; multi-process rotation perlu per-worker sink atau single writer sebelum diklaim concurrent-safe. Jangan mengubah server worker configuration dalam implementasi diagnostik. Historical files tidak direwrite/rebaseline; output version baru ditulis hanya untuk future requests yang memang diotorisasi.

## 6. Diagnosis per jenis kegagalan

| Kegagalan | Bukti metadata yang berguna | Yang tidak boleh disimpulkan |
|---|---|---|
| SCRIPT_INCOMPLETE_SENTENCE + trailing tail | Length/ending bucket, completed-unit/tail-presence booleans, first failed stage, parser contract | WORD_OR_NUMBER tidak membedakan complete sentence tanpa titik dari truncated clause; butuh private content untuk grammar |
| Unsupported closing punctuation / parser mismatch | Terminator-under-closer detection dan recognized/unrecognized family category, tanpa glyph/offset | Category bukan bukti bahwa sentence lengkap; parser bug butuh deterministic replay terhadap exact candidate atau synthetic fixture yang relevan |
| Script dekat 3000 | AT_LIMIT/NEAR_LIMIT dan reported usage/incomplete reason | Near limit bukan bukti internal trim atau model maxLength clipping |
| EVIDENCE_NOT_IN_SCRIPT | RAW_EXACT, WHITESPACE_ONLY_MAPPED, NO_CONTIGUOUS_MATCH, INVALID_INPUT atau OVER_LIMIT; before/after membership | NO_MATCH tidak menentukan PDF quote, stale draft, paraphrase, angka salah atau fakta berubah. Jangan menamainya FACT_CHANGED tanpa bukti |
| VERIFIER_REJECTED | Global failed flags, per-item false booleans jika diberikan, contract valid/invalid dan verdict | Flags bukan alasan semantic yang lengkap, bukan bukti Verifier benar/salah, dan bukan pointer ke item bila schema tidak memberikannya |
| Provider exhaustion | INCOMPLETE + allowlisted provider reason MAX_OUTPUT_TOKENS, dengan usage bila tersedia | Completed JSON dengan incomplete script bukan exhaustion yang terbukti; absence usage bukan zero tokens |

Evidence mapping diagnostics harus memakai fungsi yang sama dengan canonicalization saat ini. Bila original bukan exact tetapi canonical exact, laporkan format mapping yang benar-benar dilakukan. Bila tidak match, laporkan membership failure saja; jangan menjalankan fuzzy similarity atau punctuation/number repair untuk mencari acceptance. Any optional further comparison hanya observation, bukan validator bypass.

Metadata tidak dapat memutuskan empat hal ini: kelengkapan makna kalimat; asal perubahan evidence; alasan internal Verifier menganggap CEFR/distractor buruk; validitas fakta terhadap PDF yang tidak diamati. Jangan meminta atau mencatat chain-of-thought. Private operator review adalah independent assessment, bukan rekonstruksi internal reasoning model.

## 7. Optional B — batas akses, ukuran dan lifecycle yang konkret

Seluruh bagian ini **proposal saja**. Tidak ada debug flag, store, endpoint, debugger attach atau private display yang dibuat pada tugas ini.

### Dual opt-in dan akses

1. Dedicated feature flag default OFF, hanya development/test. Jangan reuse `GENERATION_DEEP_DIAGNOSTICS` atau menganggap `APP_ENV=test` berarti synthetic/offline.
2. Operator lokal memberi explicit one-shot arm lease dengan scope, target request/action, selected attempt, worker PID dan TTL. Generic chat authorization untuk desain bukan izin membuka script privat. Request ID saja tidak cukup menjadi capability; jangan arm melalui Student request body, query parameter, ordinary JWT role atau frontend button.
3. Akses hanya melalui operator-owned local debugger/accessor yang tidak membuka HTTP/debug port baru, atau private OS-ACL IPC bila kelak benar-benar diperlukan dan direview. Bukan public API, bukan Teacher/Admin/Student UI. Debugger lokal sendiri mempunyai privilege luas: narrow accessor bukan sandbox terhadap pemilik process; jangan melakukan whole-locals dump.

### Minimal scope dan retention

- SCRIPT_FORMAT: exact script saja, tanpa questions/keys/PDF. EVIDENCE_MISMATCH: exact script dan satu failing evidence/ordinal. ITEM_REVIEW: script plus selected item/question/options/key dan flags **hanya jika** scope disclosure itu diizinkan. Source PDF tidak pernah masuk diagnostic store; grounding review memerlukan akses source sah secara terpisah.
- Maksimal **satu entry per worker**, maksimum **64 KiB serialized selected payload**, TTL **120 detik** memakai monotonic clock. Entry yang terlalu besar tidak dipotong; capture ditolak dengan fixed OVERSIZE metadata. Ini batas serialized payload, bukan janji tepat 64 KiB total Python heap.
- Capture hanya pada selected rejection sebelum candidate diganti/dibuang; bukan setiap success/attempt. Lease dikonsumsi satu kali; request Student lain tidak mengganti atau membaca entry. Tidak ada global `last_candidate` tanpa ownership/correlation key.
- TTL dicek pada setiap read; periodic cleanup membuang references paling lambat lima detik setelah expiry. Jangan arm jika cleanup tidak siap. Single-use operator read, explicit clear, cancellation, shutdown dan consumed lease juga melepas references. Tidak ada cache eviction ke disk atau auto-export.
- Tidak menyimpan SDK response object, request headers, identity/profile objects, raw PDF, base64, history payload, client credentials atau reasoning output. Jika private display mendeteksi credential-like material, blokir display/mark CONTENT_RESTRICTED; regex redaction bukan jaminan bebas secret. Jangan mengubah candidate yang dipakai business validation demi redaction.
- Tidak menulis konten ke terminal/log biasa, clipboard, test evidence, dump file, chat atau persisted diagnostics. Python immutable strings, temporary copies, OS swap/crash dump membuat secure memory erasure absolut tidak dapat dijanjikan; clearing refs hanya best effort. Tidak menambah crash dumps atau automatic persistence.

B tidak memakai Supabase untuk authorize ulang atau membuat session baru. Operator lease dan app business authorization adalah dua hal berbeda; app validation/persistence tetap berjalan normal tanpa menunggu operator. Capture harus nonblocking, bounded dan observational. Viewer failure/timeout tidak memengaruhi score, key, validation verdict, call schedule atau HTTP result.

### C bila kelak diizinkan secara terpisah

Disk/private-content display memerlukan izin spesifik mengenai konten, pemilik, lokasi, akses, retention dan cleanup. Gitignore saja bukan security; normal project docs/log/temp/cloud-synced directory tidak cocok untuk private artifact. Encryption/ACL dan offline replay harness perlu review terpisah. Tidak mendesain automatic export dari B ke C, dan tidak mengubah historical captures/backup yang sudah ada.

## 8. Exact integration points — untuk implementasi mendatang

| File / fungsi | Hook yang diusulkan | Batas scope |
|---|---|---|
| `backend/app/services/listening_native.py::request` | Project envelope/reason/usage/text-size tepat setelah provider return, sebelum early exits; call role/ordinal attribution | Tidak menyimpan response, mengubah SDK arguments, retry atau output tokens |
| `listening_native.py::generate` | Stage boundaries, original-vs-canonical script equality, explicit terminal outcome; optional armed rejection hook sebelum continue/raise | Jangan mencapture stale `value` dari attempt sebelumnya; hanya current candidate/attempt |
| `listening_native.py::validate` | Non-interfering stage/first-failing item observations | Urutan validasi dan pesan/acceptance tetap; first failure bukan seluruh-candidate verdict |
| `listening_native.py::accepted` | Separate contract status dan per-question false booleans yang tersedia | Tidak menambah free-text rationale, mengarang item attribution atau auto-SUPPORTED |
| `backend/app/services/listening_spoken.py::_units/inspect_script/script_shape` | Primitive shape/coverage observations bila perlu | Tidak mengeluarkan raw tail, offsets atau menambah punctuation; no parser policy change dalam diagnostic phase |
| `backend/app/services/generation_format.py::exact_evidence/canonical_candidate` | Side-effect-free mapping result facts/identity comparison | Tidak memperluas normalization atau menerima paraphrase |
| `backend/app/core/listening_generation_diagnostics.py` | Versioned typed projection/call records/stages/evidence categories | No arbitrary kwargs copied; aggregate keys tetap bounded |
| `backend/app/core/generation_diagnostics.py::middleware/_emit` | Consistent context reset/outcome and final safe projection | Tidak menghidupkan deep capture; preserve header/public behavior dan historical sinks |
| `backend/app/core/outbound_transport_diagnostics.py` | Audit correlation/worker writer assumptions | Tetap Supabase transport metadata; jangan menumpangkan provider content/usage pada span yang bukan provider |
| `backend/app/routes/ai.py` | Retain existing persistence reached/succeeded and recovery markers | No new auth/Storage query, session, mutation atau persistence on rejection |
| `backend/app/core/config.py` | Hanya bila B nanti disetujui: new OFF-by-default operator gate | Tidak mengubah `.env`, APP_ENV atau current effective settings dalam pekerjaan desain |

Jika B disetujui, buat module memory-store/accessor terpisah dengan testable clock dan size accounting, bukan memperluas existing disk-backed deep diagnostics. Tidak ada migration database atau perubahan public Generation/Result/History schema yang diperlukan untuk A/B ini. Semua file di tabel tetap **tidak berubah** pada tugas ini.

## 9. Safety dan regression plan — belum dijalankan

Gunakan test support existing `test_listening_script_termination.py`, `test_listening_c2_reliability.py`, native PDF harnesses, CEFR matrix dan audio/saved-review fixtures. Tambahkan diagnostic-focused tests saat implementasi diotorisasi; tidak membuat test files atau mengklaim hasil baru pada tugas desain ini.

| Area | Skenario dan acceptance criteria |
|---|---|
| Completion classification | Synthetic complete, complete-without-terminal, truncated, Unicode closer, ellipsis, numeric/abbreviation dan near/at/over-limit; metadata fact sesuai shape, grammar tidak diubah menjadi claim otomatis |
| Provider metadata | Incomplete + max-output reason, completed JSON + incomplete script, refusal, unknown reason, absent/null/zero/malformed usage, bool-as-int dan extreme counts; unknown strings tidak bocor, reasons tetap terpisah |
| Preservation | Script equality sebelum/sesudah canonicalization/validation/encode; audio source slices dan saved Review/History sama; no auto period/trim/repair |
| Stage attribution | Local failure stop sebelum Verifier; three-call pattern `8e7...` dan two-call `557...`; first failure/tahap/role/ordinal akurat; TOP_LEVEL_PASS bukan LOCAL_PASS |
| Evidence | ASCII/Unicode whitespace map, exact match, missing/overlong/noncontiguous quote, changed number/negation/punctuation/paraphrase; hanya existing exact acceptance yang berlaku |
| Semantic verdict | Global CEFR/distractor/PDF flags, per-item unsupported/audible false, malformed verdict, UNSUPPORTED/UNCERTAIN; no invented per-item reason dan fail-closed tetap |
| Redaction/allowlist | Synthetic JWT/key/cookie/email/PDF/base64/script markers dimasukkan pada arbitrary strings, errors, usage/reason fields dan nested objects; tidak muncul di regular logs/response/evidence; structured metadata tidak memakai content hashes |
| Disabled/enabled parity | Compare HTTP status/body, canonical RPC params, keys, saved score, provider packet arguments/count dan persisted state; hanya expected metadata/header berbeda, tidak ada extra provider/API calls |
| Concurrent requests | Interleave dua Students, beberapa actions/sessions dan roles dengan urutan return berbeda; ContextVar/call records tidak tercampur. B hanya target lease/worker; unrelated request tidak membaca/menimpa capture |
| Retry/recovery/cancellation | Success 2 calls, local two-attempt failure 2, semantic reviewed failure max 4, provider exhaustion tidak diam-diam retry; recovery tanpa provider; invalid tidak persist; reset contexts juga pada cancellation/early auth errors |
| Sink failure | Disk unavailable/rotation/serialization error/oversize projection tidak memunculkan payload traceback, tidak mengubah decision atau memicu fallback/network. Multi-process sink diuji jika didukung, bukan diasumsikan dari thread lock |
| B lifecycle | OFF default, flag tanpa lease tidak cukup, invalid target/worker denied, fake clock expiry/single-use/read-after-expiry, size overflow tanpa truncation, cleanup/cancellation dan no disk writes; no public endpoint/Student frontend access |
| Compatibility | Listening A1–C2, existing 24 skill-level mocked matrix, CRLF/colon/Zs/Unicode-closing regressions, Audio/TTS/STT boundaries bila relevan dan Evaluation/Result/History public shapes tetap |

Semua real HTTP/provider/Supabase transports diblokir di offline harness. Logger tests diarahkan ke temporary/new isolated sink; tidak mengubah historical diagnostics. Mock semantic verdicts hanya membuktikan event/control-flow parity, bukan mutu C2 atau ketepatan judge GPT.

## 10. Implementation plan dan keputusan

1. **Sekarang:** selesai pada desain ini. Production code/config/index/history/diagnostics tidak diubah. Tidak mengaktifkan capture atau mengadakan live test.
2. **Tahap pertama setelah otorisasi implementasi:** metadata-only A; usage/incomplete-reason projection, stage/schema scope dan evidence mapping facts. Terapkan sink allowlist/versioning dan offline tests di atas. Pertahankan model gpt-5.5, SDK retries 0, max 4 Generation calls, token limits, grounding/CEFR/keys/verifier checks.
3. **Gate sebelum membayar test:** pastikan worker memuat kode dan effective diagnostics configuration yang benar. Ini pemeriksaan runtime terpisah; desain/source di disk tidak membuktikannya. Periksa single/multiple-writer policy. Jangan mengubah server atau `.env` otomatis.
4. **Jika exact content diagnosis diperlukan:** putuskan explicit private-inspection authorization dan review B sebelum request baru. Implementasikan/test B secara terpisah; jangan menyelundupkan capture melalui metadata flag. Bila tidak diizinkan, terima keterbatasan metadata-only dan jangan berjanji root cause pasti ditemukan pada next paid attempt.
5. **Observasi yang diotorisasi kelak:** metadata/armed inspection memakai response request yang sama, bukan Generation ulang untuk diagnosis. Baca earliest evidence dan hentikan blind retries. C memerlukan persetujuan terpisah; tidak merupakan default escalation otomatis.

**Keputusan: implementasi A layak dan sebaiknya selesai sebelum paid retest berikutnya. B layak hanya sebagai opsi khusus dengan izin eksplisit; C tidak direkomendasikan sebagai default.** Tidak ada persetujuan private capture atau paid operation yang disimpulkan dari tugas desain ini.

Tanpa API dapat dibuktikan: source flow, titik hilang informasi, conditional metadata projection, privacy controls dan deterministic synthetic parity setelah implementasi. Yang memerlukan future authorized observation: fields usage/reason yang benar-benar dikirim provider untuk workload ini, semantic content candidate berikutnya, model behavior dekat maxLength/budget, dan kualitas CEFR/distractor/grounding nyata. Historical raw candidates yang tidak disimpan tetap tidak dapat direkonstruksi.

**Hasil tugas ini: laporan desain, bukan penemuan penyebab historis dan bukan READY FOR LIVE TEST.**
