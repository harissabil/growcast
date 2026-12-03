# CLAUDE.md

Panduan untuk coding agent di repo Growcast. Baca file ini sampai habis sebelum menulis kode. PRD lengkap: `docs/prd.md`. Pelacak progres: `docs/progress.md`. Parameter komoditas: https://claude.ai/artifact/2AxY2hFfxY4Pk8SvZnSex9.

## Produk dalam 5 kalimat

Pemilik lahan tidur di Jawa Barat menandai batas lahannya di peta satelit, menambahkan foto bila ada, lalu melihat lahannya sebagai simulasi 3D. Mesin simulasi menghitung kesesuaian 25 komoditas, tata letak bedengan, alokasi lahan (LP), jadwal tanam, arus kas untuk 3 model pengelolaan, dan risiko (Monte Carlo). Layar utama: simulasi di kiri, chatbot di kanan. Chatbot mengubah skenario lewat function calling ke mesin simulasi. Demo offline 8 Desember 2026; seluruh alur P0 harus berjalan 6 Desember.

## Aturan yang tidak boleh dilanggar

1. **LLM tidak pernah menghitung angka.** Setiap angka yang tampil di UI atau di jawaban chatbot berasal dari mesin simulasi Python. Gemini hanya memilih tool, mengisi argumen, dan menjelaskan hasil tool. Jangan pernah meminta model memperkirakan hasil panen, biaya, atau laba.
2. **Setiap angka bisa ditelusuri.** Fungsi yang menghasilkan angka untuk UI menyimpan rumus dan sumber datanya (dipakai tool `jelaskan_angka`).
3. **Monte Carlo deterministik per skenario.** Pakai `numpy.random.default_rng(seed)` dengan seed dari ID skenario. Hasil yang sama untuk input yang sama.
4. **Skenario tidak pernah ditimpa.** Setiap perubahan membuat skenario baru dengan `induk_id`. Undo berarti kembali ke induk.
5. **ID bedengan stabil.** Format `B{baris:02d}-{petak}`, baris dihitung dari tepi utara, petak dari barat. Saat tata letak dibuat ulang, cocokkan bedengan lama dan baru dengan luas irisan > 70% dan pertahankan ID, kunci, dan status.
6. **Citra Google tidak boleh dianalisis.** Jangan kirim tile atau screenshot Google Maps ke model mana pun. Analisis satelit memakai Sentinel-2.
7. **Data ThinkFresh tidak dipakai** dalam bentuk apa pun.
8. **Bahasa UI dan chatbot: Bahasa Indonesia.** Format angka id-ID (Rp24,5 juta, 0,49 ha, 4.865 m²), zona waktu Asia/Jakarta.

## Stack

| Lapisan | Pilihan |
| --- | --- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript strict, PWA |
| Peta | Google Maps JavaScript API. Polygon dibuat sendiri dari event klik + `google.maps.Polygon` editable. Drawing Library sudah dihapus Google, jangan dipakai |
| 3D | three.js lewat `@react-three/fiber` v9 + `@react-three/drei`. Tambahkan `three` ke `transpilePackages`. Komponen Canvas client-only (`"use client"` + dynamic import tanpa SSR) |
| Backend | Python 3.12, FastAPI, Uvicorn, Pydantic v2 |
| Hitung | NumPy, SciPy (`linprog` metode HiGHS), Shapely, pyproj, rasterio |
| Laporan PDF | fpdf2, font Plus Jakarta Sans di `services/api/data/font` (lisensi OFL ikut disimpan) |
| Database | Neon Postgres (`psycopg` v3: `DATABASE_URL_UNPOOLED` untuk migrasi DDL, `DATABASE_URL` pooled untuk kueri) |
| File | Neon Object Storage (S3 path-style, bucket `uploads` di `neon.ts`) |
| AI | Gemini lewat Vertex AI (`gemini-3.8-flash` streaming untuk chat function calling, `gemini-3.1-flash-lite` untuk Vision) |
| Login | Google Sign-In. Sesi anonim dulu (`X-Session-Id`), dipindahkan ke akun saat login |
| Hosting | VPS Ubuntu + Nginx (HTTPS) + systemd, auto-deploy lewat GitHub Actions (`.github/workflows/deploy.yml`) |

## Struktur repo

```
apps/web/                 Next.js
  app/                    route: / (peta), /lahan/[id] (layar utama), /bagikan/[token]
  components/peta/        input polygon, mode GPS, kamera
  components/scene/       R3F: Lahan, Bedengan, Tanaman, Objek, Kamera
  components/chat/        panel chat, tombol saran
  components/ringkasan/   strip angka, tabel, grafik, Gantt
  lib/api.ts              klien API bertipe, dibangkitkan dari OpenAPI backend
  lib/format.ts           format angka, tanggal, mata uang id-ID
  styles/tokens.css       satu-satunya tempat nilai warna, ukuran huruf, jarak
services/api/             FastAPI
  app/routers/            lahan, foto, skenario, chat, ekspor
  app/ekspor/             laporan.py (PDF studi kelayakan, fungsi murni)
  app/sim/                kesesuaian.py, tata_letak.py, optimasi.py, jadwal.py, keuangan.py, risiko.py, kejadian.py
  app/enrich/             elevasi.py, iklim.py, tanah.py
  app/ai/                 vision.py, chat.py, tools.py, pengetahuan.py
  app/models/             SQLAlchemy + Pydantic
  data/komoditas.csv      ekspor dari sheet parameter
  tests/
infra/                    Dockerfile, cloudbuild, migrasi
```

## Perintah

Isi bagian ini saat scaffolding dan jaga tetap benar.

```
# frontend
pnpm --dir apps/web dev
pnpm --dir apps/web lint && pnpm --dir apps/web typecheck && pnpm --dir apps/web test

# backend
cd services/api && uv run uvicorn app.main:app --reload
cd services/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest

# mock scene untuk frontend (komoditas sintetis), menulis fixtures/demo dan apps/web/public/mock
cd services/api && uv run python -m scripts.buat_mock_scene

# bangun ulang basis pengetahuan juknis (FR-605), menulis services/api/data/pengetahuan.json.gz
cd services/api && uv run python -m scripts.bangun_pengetahuan

# image Cloud Run, dari root repo
docker build -f infra/api.Dockerfile .
docker build -f infra/web.Dockerfile --build-arg NEXT_PUBLIC_API_URL=<url api> .
```

Variabel lingkungan:

| Nama | Dipakai | Isi |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | web | URL backend, default `http://localhost:8000` |
| `NEXT_PUBLIC_MAPS_KEY` | web | kunci Maps yang dibatasi referrer. Kosong: halaman input memakai koordinat manual |
| `GROWCAST_CORS` | api | origin frontend, dipisah koma |
| `GROWCAST_CACHE_DIR` | api | cache pengayaan per lahan, default `services/api/.cache/lingkungan` |
| `GROWCAST_CACHE_CADANGAN` | api | direktori cache tambahan yang hanya dibaca (isi dengan `fixtures/demo/lingkungan` untuk demo offline) |
| `GROWCAST_KOMODITAS_CSV` | api | ganti tabel komoditas (dipakai test dan mock) |

`pnpm --dir apps/web lint` menjalankan ESLint dan stylelint. Aturan anti-slop (warna hex, border, transition, keyframes, font-weight, font-size, radius) ada di `apps/web/.stylelintrc.json`.

Jalankan lint, typecheck, dan test yang relevan sebelum menyatakan tugas selesai.

## Domain: konsep inti

- **Lahan**: polygon 100 m² sampai 5 ha (EPSG:4326). Koordinat lokal dalam meter terhadap centroid: x ke timur, y ke utara. Di three.js: `x -> x`, `y -> -z`.
- **Lingkungan**: heightmap grid 5 m, normal iklim bulanan 10 tahun, sifat tanah 0 sampai 30 cm. Di-cache per lahan, hitung ulang hanya bila batas berubah.
- **Temuan**: hasil vision per foto (skema di PRD bagian Data). Temuan berposisi wajib dikonfirmasi user sebelum dipakai sebagai zona.
- **Zona**: area yang dikeluarkan dari tata letak (naungan, genangan, objek).
- **Bedengan**: petak tanam dengan template (`bedengan`, `bedengan_mulsa`, `guludan`, `baris`, `petak_sawah`), kode stabil, dan flag `dikunci`.
- **Penanaman**: komoditas di satu bedengan untuk satu siklus (minggu tanam, minggu panen, gelombang 1 atau 2).
- **Status bedengan**: `aktif`, `bera`, `tidak_bisa_dipakai`, `dikeluarkan`, berlaku untuk rentang minggu.
- **Skenario**: snapshot parameter + bedengan + penanaman + status + kejadian. Punya `induk_id`.
- **Kejadian**: banjir, kekeringan, hama, penyakit, harga anjlok. Mengubah penanaman terdampak sesuai `kerusakan_pct`.

## Mesin simulasi (services/api/app/sim)

Urutan: kesesuaian, tata letak, optimasi, jadwal, keuangan, risiko, kejadian. Setiap tahap fungsi murni: input Pydantic, output Pydantic, tanpa akses database.

- **Kesesuaian**: kurva trapesium per faktor (min, opt bawah, opt atas, maks). Skor = minimum semua faktor. Kembalikan juga nama faktor pembatas. Skor < 0,4 dikeluarkan dari optimasi kecuali dipaksa user.
- **Tata letak**: scanline per baris bedengan, jarak aman 1,2 m dari batas, potong zona, petak maks 14 m dengan jeda 0,6 m, buang petak < 3 m. Arah mengikuti kontur bila lereng > 8%.
- **Optimasi**: `max Σ w_c x_c` dengan batasan luas, modal, porsi maks per komoditas (0,4; risiko rendah 0,25), dan luas terkunci sebagai batas bawah. Bobot sesuai prioritas user (PRD bagian Logika). Bulatkan ke bedengan utuh secara greedy, bedengan terkunci dulu.
- **Jadwal**: siklus = umur panen + 7 hari. Dua gelombang selang 1 minggu. Kapasitas dicek per minggu terhadap status bedengan. Komoditas panen berulang memakai jendela panen.
- **Keuangan**: arus kas mingguan untuk `kelola_sendiri`, `bagi_hasil` (porsi pemilik default 0,5), `sewa` (harga sewa dari user). Harga dan biaya bisa ditimpa user per skenario.
- **Risiko**: 500 putaran. Hasil panen segitiga (0,6; 1,0; 1,2), harga lognormal per kelas volatilitas, kejadian per bulan (musim hujan November sampai Maret lebih tinggi). Keluaran P10, P50, P90 laba; peluang balik modal dalam horizon; minggu balik modal P10, P50, P90 (putaran yang belum balik modal dalam horizon dihitung tak hingga, persentil tanpa interpolasi). Tidak ada minggu patokan tetap. Tandai semua sebaran sebagai asumsi di keluaran.
- **Kejadian**: hitung kerugian, tawarkan tanam ulang, ganti komoditas panen ≤ 35 hari, atau bera. Hitung dampak tiap pilihan sebelum dipilih.

Target waktu: simulasi ulang < 3 detik, Monte Carlo < 5 detik untuk lahan 5 ha. Vektorisasi dengan NumPy, jangan loop Python per tanaman.

## Chatbot (services/api/app/ai)

- Tool yang tersedia: `pilih_bedengan`, `ganti_komoditas`, `atur_status_bedengan`, `ubah_parameter`, `suntik_kejadian`, `pilih_pemulihan`, `optimasi_ulang`, `bandingkan_skenario`, `jelaskan_angka`, `kesesuaian_komoditas`, `rekomendasi_komoditas`, `jadwal_minggu`, `cari_pengetahuan`. Skema argumen di PRD bagian Chatbot.
- Setiap tool yang mengubah skenario mengembalikan skenario baru + selisih angka. Jawaban chatbot dibentuk dari selisih itu.
- Konteks per giliran: ringkasan lahan, skenario aktif, minggu yang dilihat, bedengan terpilih di 3D, 10 pesan terakhir (yang lebih lama diringkas).
- Konfirmasi dulu bila perubahan menyentuh > 30% bedengan atau mengganti model pengelolaan, dan selalu bila pesan user berbentuk pertanyaan (`chat.bertanya`).
- Jawaban budidaya hanya dari `cari_pengetahuan` dan wajib menyebut sumber. Tidak ada di basis pengetahuan: katakan tidak tahu.
- Output vision memakai schema JSON terstruktur dengan nilai enum (PRD bagian Data). Tolak dan minta ulang bila tidak valid.

## Desain UI: anti-slop (wajib)

Larangan:

- Jangan pakai Inter, Instrument Serif, Geist, atau huruf monospace.
- Jangan pakai em dash di teks UI.
- Jangan buat pill: tidak ada tombol, tag, atau label berbentuk kapsul.
- Jangan taruh border di mana-mana. Pisahkan area dengan jarak dan warna latar.
- Jangan animasikan apa pun: tidak ada transition, animation, keyframes, transisi kamera, atau angka bergulir.
- Jangan buat ilustrasi atau line art yang rumit.
- Jangan tambahkan teks kecil di bawah komponen (helper text, caption).
- Hanya ketebalan Regular (400) dan Bold (700).
- Maksimal 4 ukuran huruf.
- Maksimal 2 warna dan 3 shade per warna.
- Jangan pakai divider (hr, garis pemisah, border-top atau border-bottom sebagai pemisah).

Token (`apps/web/styles/tokens.css`, satu-satunya sumber nilai):

```css
:root {
  --font: "Plus Jakarta Sans", system-ui, sans-serif;
  --size-1: 14px; --lh-1: 20px;   /* label di atas field, tabel padat */
  --size-2: 16px; --lh-2: 24px;   /* teks utama, chat, tombol */
  --size-3: 20px; --lh-3: 28px;   /* judul bagian */
  --size-4: 28px; --lh-4: 34px;   /* angka di strip ringkasan */
  --neutral-900: #1C211E;  /* teks utama */
  --neutral-500: #6A716C;  /* teks sekunder, ikon */
  --neutral-100: #EEEFEA;  /* latar panel, field, baris genap, hover */
  --green-700: #2F6B3A;    /* tombol utama, sorotan, fokus, bedengan terpilih */
  --green-500: #6E9F6A;    /* komoditas disorot di tampilan Data, garis grafik */
  --green-100: #E2EDDF;    /* latar sorotan, pita P10 sampai P90 */
  --canvas: #FFFFFF;
  --radius: 6px;
  --space-1: 4px; --space-2: 8px; --space-3: 16px; --space-4: 24px; --space-5: 32px; --space-6: 48px;
}
* { transition: none !important; animation: none !important; }
```

Pola komponen:

- Tombol utama: latar `--green-700`, teks putih Bold `--size-2`, tinggi 44 px, sudut `--radius`.
- Tombol sekunder: latar `--neutral-100`, teks `--neutral-900`.
- Pilihan opsi (Realistis / Data, Perspektif / Dekat / Atas): tombol sekunder berjajar dengan jarak 4 px, yang aktif berlatar `--green-700`. Bukan segmented pill.
- Field: latar `--neutral-100`, tanpa border, label `--size-1` di atas. Fokus: `outline: 2px solid var(--green-700)`.
- Kesalahan: satu area pesan di atas formulir, `--size-2` Bold. Tidak di bawah field.
- Status dan risiko: teks biasa, kata kuncinya Bold. Tidak ada badge, tidak ada merah. Angka negatif: tanda minus + kata rugi.
- Tabel: tanpa garis, baris genap `--neutral-100`, angka rata kanan, `font-variant-numeric: tabular-nums`.
- Grafik: skenario aktif `--green-700`, pembanding `--neutral-500`, rentang `--green-100`. Tanpa gridline. Label langsung di ujung garis.
- Ikon: satu set sederhana, maksimal 8 (kirim, tutup, sebelumnya, berikutnya, kamera, lokasi, unduh, bagikan), selalu dengan label atau aria-label.
- Target sentuh minimal 44 px. Kontras WCAG AA.

Scene 3D:

- Tampilan Realistis: langit fisik (`Sky`), bayangan matahari, mulsa perak, tanaman per helai daun lewat InstancedMesh. Warna scene adalah gambar dunia nyata, bukan bagian palet UI.
- Tampilan Data: bedengan netral, satu komoditas terpilih di legenda memakai `--green-500`, bedengan terpilih `--green-700`, bedengan bermasalah memakai pola arsir netral.
- Scene berubah hanya karena slider minggu, tombol minggu sebelumnya dan berikutnya, tombol Putar, kamera, pilihan, atau skenario. Tombol Putar hanya berjalan setelah ditekan user, maju satu minggu per langkah tanpa animasi di antaranya, dan berhenti sendiri di minggu terakhir atau saat slider dan tombol minggu disentuh. Render on-demand (`frameloop="demand"`), bukan loop terus-menerus.
- Label melayang di scene tidak dipakai untuk detail. Detail bedengan tampil di panel detail.
- Perangkat lemah (layar < 600 px atau `hardwareConcurrency` < 4) mulai di tampilan Data.

Sebelum PR, cek: tidak ada nilai warna, ukuran huruf, atau font-weight di luar token; tidak ada `border` selain outline fokus; tidak ada `transition`, `animation`, `@keyframes`; tidak ada `border-radius` ≥ setengah tinggi elemen; tidak ada `<hr>`; tidak ada teks di bawah input. Tambahkan aturan stylelint atau ESLint untuk hal-hal ini bila memungkinkan.

## Data dan pihak ketiga

- **Komoditas**: `services/api/data/komoditas.csv` diekspor dari sheet parameter. Baris dengan biaya atau harga kosong tidak bisa dipilih di UI. Kolom `status_data` (Terverifikasi, Sebagian, Perlu verifikasi) ikut ditampilkan di laporan PDF. Kolom `catatan_verifikasi` adalah catatan internal tim data (asal angka, proksi) dan tidak pernah dikirim ke web.
- **Basis pengetahuan**: `services/api/data/pengetahuan.json.gz`, potongan teks asli juknis resmi Kementan (repository.pertanian.go.id). Tambah dokumen lewat daftar UUID di `scripts/bangun_pengetahuan.py`, jangan menulis isi juknis sendiri.
- **Elevasi dan iklim**: Open-Meteo (tanpa kunci, gratis non-komersial). Cache hasil per lahan.
- **Tanah**: REST API SoilGrids sedang dihentikan. Unduh raster pH, tekstur, C-organik untuk bounding box Jawa Barat lewat WCS sekali, simpan di Cloud Storage, baca dengan rasterio.
- **Google Maps**: kunci frontend dibatasi HTTP referrer. Kuota gratis per SKU per bulan, perlu akun billing.
- **Foto**: baca EXIF (GPS, waktu, `GPSImgDirection`) di browser sebelum unggah. Foto dari WhatsApp biasanya kehilangan EXIF, jadi sediakan pengambilan langsung dari kamera.
- **Rahasia**: semua kunci di Secret Manager, tidak pernah di repo atau di bundle frontend (kecuali kunci Maps yang dibatasi).

## Keamanan repo publik

Repo ini publik. Aturan:

- Tidak ada kunci, token, sandi, atau berkas kredensial di repo. `python infra/cek_rahasia.py` wajib lulus; CI menjalankannya, dan hook `.githooks/pre-commit` menjalankannya sebelum commit bersama `ruff check` dan `ruff format --check` bila ada berkas Python yang di-stage (aktifkan dengan `git config core.hooksPath .githooks`).
- Nilai lingkungan diisi di `.env.local` (web) atau konfigurasi Cloud Run / Secret Manager (api). Contohnya di `.env.example`, selalu tanpa nilai rahasia.
- Vertex AI memakai Application Default Credentials. Jangan menambah kunci API Gemini atau berkas JSON service account.
- `NEXT_PUBLIC_*` ikut ke bundle browser. Hanya kunci Maps yang boleh di sana, dan wajib dibatasi HTTP referrer serta API yang diizinkan.
- Cache pengayaan (`.cache/`) berisi koordinat lahan user dan tidak boleh di-commit. Fixture demo hanya memakai lahan contoh.
- Pesan galat ke user dan ke model tidak memuat stack trace atau detail exception.
- Commit memakai email `noreply` GitHub supaya email pribadi tidak tampil.

## Pengujian

- Unit test setiap modul `app/sim` dengan lahan contoh tetap (`tests/fixtures/lahan_contoh.geojson`).
- Test properti: total luas bedengan ≤ luas lahan dikurangi zona; total modal ≤ modal user; bedengan terkunci tidak berubah setelah optimasi ulang; ID bedengan tetap sama setelah tata letak dibuat ulang tanpa perubahan zona.
- Test Monte Carlo: hasil identik untuk seed yang sama.
- Test chatbot: 30 perintah uji di `tests/chat_cases.yaml` dengan tool dan argumen yang diharapkan. Target ≥ 90% benar.
- Test visual frontend untuk layar utama di 1360 px dan 390 px.
- Satu lahan cadangan lengkap (`fixtures/demo/`) harus bisa dimuat tanpa memanggil API luar.

## Alur kerja GitHub Flow & CI/CD (wajib)

Branch `main` dilindungi branch ruleset: **dilarang push langsung ke `main`**.

1. **Selalu buat branch baru dari `main` terbaru:**
   ```bash
   git checkout main && git pull origin main
   git checkout -b feat/<topik>   # atau fix/<topik>, ci/<topik>, docs/<topik>
   ```
2. **Jalankan seluruh pemeriksaan sebelum commit:**
   - Secret scanner: `python infra/cek_rahasia.py`
   - Backend: `cd services/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest`
   - Frontend: `pnpm --dir apps/web lint && pnpm --dir apps/web typecheck && pnpm --dir apps/web test`
3. **Commit, push branch, dan buka Pull Request ke `main`:**
   ```bash
   git push -u origin <nama-branch>
   gh pr create --base main --head <nama-branch> --title "..." --body "..."
   ```
4. **Merge & auto-deploy:**
   - Jangan merge PR yang CI-nya (`.github/workflows/ci.yml`) gagal. Perbaiki dulu di branch yang sama.
   - Merge dengan squash ke `main`. Setelah CI di `main` lulus, workflow **Deploy to VPS** (`.github/workflows/deploy.yml`) otomatis menarik kode terbaru ke VPS, rebuild frontend/backend, dan me-restart layanan di `https://43.133.133.39.sslip.io`.
   - Kredensial produksi (Neon, Vertex AI Service Account, Maps key) hanya disimpan di VPS (`/opt/growcast` & `/etc/growcast`), tidak pernah di repo.

## Cara kerja agent

- Kerjakan P0 dulu (daftar di PRD bagian Kebutuhan fungsional). P1 hanya setelah alur demo berjalan utuh.
- Ubah kontrak API: perbarui skema Pydantic, bangkitkan ulang klien TypeScript, perbarui PRD bila maknanya berubah.
- Jangan menebak parameter agronomi atau ekonomi. Bila data tidak ada, tandai sebagai tidak tersedia dan tampilkan begitu di UI.
- Jangan menambah dependensi besar tanpa alasan yang ditulis di deskripsi PR.
- Pesan commit dan deskripsi PR dalam Bahasa Indonesia, singkat, menyebut ID FR yang dikerjakan.
