# P2 — Listening Generation safety gate

Checkpoint lokal pada `feature/exercise-feedback-improvement` dari `e98d5a1dc599e42b5e5892d8fb4ca73f0dbb1418`. Target akses panelis Selasa, 10 November 2026.

## Cakupan

Listening V3 tetap **BLOCKED**. Perubahan ini membatasi akses ke Generation di server tanpa mengubah validator, scoring, evidence, audio, atau History. Flag `LISTENING_NEW_GENERATION_DISABLED` default `false`. Jika diaktifkan untuk semua worker, `POST /api/ai/exercise` dengan `skill=listening` mengembalikan 503 `generation_unavailable` setelah authorization existing dan sebelum context load, claim, RPC, PDF, provider, atau write. Joint dan Hybrid terblokir baik saat Generation Singleflight ON maupun OFF. Reading, Speaking, dan Writing tetap melewati alur existing.

Gate juga menutup replay lewat endpoint Generation, termasuk action yang sudah tersimpan. Recovery via claim 012 bisa menulis state. Recovery 006 tanpa claim tidak membawa seluruh binding class dan locator dari 012. Audio, Evaluation, Result, dan History sesi tersimpan tetap memakai endpoint owner-scoped existing. Akses lewat sesi tersimpan perlu smoke test production terpisah, termasuk memastikan panelis dapat membuka sesi yang ditetapkan melalui UI.

## Bukti offline

- Empat tes gate lulus, termasuk default, kombinasi Joint/Hybrid dan Singleflight ON/OFF, isolasi non-owner, sesi tersimpan dan tiga skill lainnya. Dua proses ASGI terpisah melayani 48 request dari dua Student enrolled dan satu non-member. Hasilnya 32 respons 503, 16 respons 403, tanpa claim, RPC, PDF fetch, provider, atau write. Seluruh identitas dan provider sintetis.
- Backend terarah 151 PASS dan tiga FAIL preservation baseline. Backend luas 467 PASS, 26 FAIL dan 4 SKIP baseline dari 497. ID kegagalan dan skip tidak berubah. Matriks Generation 696 skenario identik.
- P1A 99 request identik, P1B 34 kelompok PASS dan P1C 295 pemeriksaan PASS pada PostgreSQL disposable. Migration 012–014 dan SQL Reading V2 `NONDEPLOYABLE` tetap utuh.

## Aktivasi dan batas demo

Listening Generation baru **NO-GO** untuk panelis. V3 menolak beberapa script English yang valid. Joint membutuhkan dua panggilan saat sukses dan dapat mencapai empat. Hybrid membutuhkan minimal tiga dan dapat mencapai empat. Batas maksimum dua panggilan belum dipenuhi oleh kedua jalur. Model, retry dan token budget tetap sama. Bukti offline tidak menetapkan kesiapan production Listening Audio, Evaluation, Result atau History.

Aktivasi memerlukan persetujuan dan rollout terpisah. Pastikan nilai flag pada setiap worker, drain worker lama dan permintaan in-flight, lalu verifikasi respons 503 serta nol aktivitas provider melalui observasi yang diizinkan. Pemeriksaan harus mencapai semua worker, termasuk jika instance lama masih dapat menerima traffic. `false` membuka kembali Generation dan karenanya hanya sesuai setelah blocker V3 terselesaikan dan disetujui. Alternatif untuk panelis adalah sesi tersimpan yang dibuktikan dapat dibuka oleh akun yang berhak.
