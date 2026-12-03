# progress.md

Pelacak progres dan alur pengembangan Growcast untuk demo Jakarta AI Connect, 8 Desember 2026.

- PRD: https://claude.ai/artifact/FxEBEY7kJW4KMfT41gngwA
- Parameter komoditas: https://claude.ai/artifact/2AxY2hFfxY4Pk8SvZnSex9
- Aturan coding agent: `CLAUDE.md`

Status yang dipakai di seluruh file: **Belum**, **Jalan**, **Review**, **Selesai**, **Terblokir**.
Peran: **FE** (frontend dan 3D), **BE** (backend dan AI), **SIM** (simulasi dan data).

## 1. Status hari ini

Perbarui bagian ini setiap malam setelah sync.

| Hal | Isi |
| --- | --- |
| Tanggal | 3 Desember 2026 |
| Fase | 2. Integrasi ujung ke ujung & persiapan demo |
| Tonggak berikutnya | Kontrak beku (4 Des) & gladi demo (7 Des) |
| P0 selesai | 48 dari 50 (2 Jalan: FR-704 tarik kotak, FR-1002 tombol Login Google FE) |
| P1 selesai | 2 dari 16 (3 Jalan: FR-413, FR-606, FR-1004) |
| Blocker aktif | Data biaya/harga sisa komoditas (termasuk 1 komoditas cepat ≤ 35 hari), indeks IB/IT 2018, dan pemilihan lahan demo tetap |

## 2. Tonggak

| Tanggal | Tonggak | Syarat lulus | Status |
| --- | --- | --- | --- |
| 2 Des | PRD dan CLAUDE.md final | PRD disetujui tim | Selesai |
| 3 Des | Submission dikirim | Deskripsi 300 sampai 500 kata, 5 poin terisi | Belum |
| 3 Des | Kerangka berjalan | Repo, CI, FastAPI dan Next.js ter-deploy (VPS HTTPS), database Neon terhubung | Selesai |
| 4 Des | Kontrak beku | Skema scene spec, API, dan komoditas.csv tidak berubah lagi tanpa persetujuan 3 orang | Jalan |
| 5 Des | Simulasi tanpa chat | Polygon contoh menghasilkan bedengan, alokasi, jadwal, arus kas | Selesai |
| 6 Des | Alur utuh berjalan | Skrip demo langkah 1 sampai 8 jalan dari ujung ke ujung, boleh masih kasar | Selesai |
| 7 Des | Siap demo | Gladi 3 kali tanpa error, cadangan offline siap | Belum |
| 8 Des | Demo offline | | Belum |

Aturan: bila tonggak 6 Desember belum tercapai pada 6 Desember pukul 20.00, semua pekerjaan P1 dihentikan dan tim fokus ke alur demo.

## 3. Alur pengembangan

### Urutan kerja

1. **Kontrak dulu.** Skema scene spec, skema API (OpenAPI dari Pydantic), dan `komoditas.csv` disepakati sebelum logika dibuat.
2. **Mock dulu.** FE memakai scene spec contoh (`fixtures/demo/scene.json`) sambil BE dan SIM membangun yang asli.
3. **Mesin simulasi tanpa database.** Fungsi murni di `app/sim`, diuji dengan lahan contoh, baru disambung ke API.
4. **Chat terakhir.** Tool chatbot hanya membungkus endpoint `/skenario/{id}/aksi` yang sudah berjalan.
5. **Rapikan di akhir.** Polesan UI hanya setelah alur utuh berjalan.

### Branch dan PR

- `main` selalu bisa di-deploy dan dipakai demo.
- Branch: `fe/<topik>`, `be/<topik>`, `sim/<topik>`. Contoh `sim/tata-letak`.
- Satu PR untuk satu atau beberapa FR yang berhubungan. Judul PR menyebut ID FR, contoh `FR-403 FR-404 tata letak dan ID bedengan`.
- Minimal satu anggota lain me-review. Perubahan kontrak bersama butuh review dua anggota.
- Merge dengan squash.

### Definisi selesai

Sebuah FR boleh ditandai **Selesai** bila:

- [ ] Fungsinya berjalan di lingkungan deploy, bukan hanya di laptop.
- [ ] Lint, typecheck, dan test lulus.
- [ ] Test baru ditambahkan untuk logika simulasi atau tool chatbot.
- [ ] UI lolos cek anti-slop di `CLAUDE.md`.
- [ ] Angka yang ditampilkan bisa dijelaskan oleh tool `jelaskan_angka`.
- [ ] Baris FR di file ini diperbarui.

### Ritme harian

| Waktu | Kegiatan |
| --- | --- |
| 09.00 | Standup 10 menit: kemarin, hari ini, blocker |
| 13.00 | Cek integrasi: tarik `main`, jalankan alur demo sejauh yang sudah ada |
| 20.00 | Sync 20 menit: perbarui file ini, putuskan prioritas besok |

### Cara memperbarui file ini

- Ubah kolom Status saat mulai (**Jalan**), saat PR dibuka (**Review**), dan saat merge (**Selesai**).
- Tambahkan nama di kolom Pemegang saat mengambil FR.
- Tulis satu entri di Log harian setiap sync malam.
- Keputusan baru masuk ke Log keputusan, bukan hanya di chat grup.
- Coding agent ikut memperbarui baris FR yang ia kerjakan.

## 4. Kontrak bersama

| Kontrak | Lokasi | Pemilik | Status |
| --- | --- | --- | --- |
| Skema scene spec | `services/api/app/models/scene.py` + `fixtures/demo/scene.json` | BE | Selesai |
| Skema API | OpenAPI dari FastAPI, klien di `apps/web/lib/api.ts` | BE | Selesai |
| Tabel komoditas | `services/api/data/komoditas.csv` | SIM | Jalan |
| Skema temuan foto | `services/api/app/ai/vision.py` | BE | Selesai |
| Daftar tool chatbot | `services/api/app/ai/tools.py` | BE + SIM | Selesai |
| Token desain | `apps/web/styles/tokens.css` | FE | Selesai |

## 5. Backlog per modul

Target adalah tanggal paling lambat. Prioritas mengikuti PRD.

### M0. Fondasi

| ID | Pekerjaan | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- |
| F-01 | Repo monorepo, lint, typecheck, CI | BE | 3 Des | Agent | Selesai |
| F-02 | Next.js 16 + token desain + font Plus Jakarta Sans | FE | 3 Des | Agent | Selesai |
| F-03 | FastAPI + Neon Postgres + Object Storage + migrasi awal | BE | 3 Des | Agent | Selesai |
| F-04 | Deploy VPS HTTPS frontend & backend + CI/CD auto-deploy | BE | 3 Des | Agent | Selesai |
| F-05 | Kunci Maps, Vertex AI SA, budget alert | BE | 3 Des | Agent | Selesai |
| F-06 | Lahan contoh dan scene spec contoh untuk mock | SIM | 3 Des | Agent | Selesai |

### M1. Input lahan

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-101 | Peta hybrid + cari alamat | P0 | FE | 4 Des | Agent | Selesai |
| FR-102 | Klik titik membentuk polygon | P0 | FE | 4 Des | Agent | Selesai |
| FR-103 | Geser, hapus, batalkan titik | P0 | FE | 4 Des | Agent | Selesai |
| FR-104 | Luas real-time m² dan ha | P0 | FE | 4 Des | Agent | Selesai |
| FR-105 | Validasi titik, perpotongan, luas | P0 | FE | 4 Des | Agent | Selesai |
| FR-106 | Mode GPS berjalan | P1 | FE | 7 Des | | Belum |
| FR-107 | Input koordinat manual | P1 | FE | 7 Des | Agent | Selesai |
| FR-108 | Beberapa lahan per akun | P0 | FE + BE | 5 Des | Agent | Selesai |

### M2. Foto lahan

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-201 | Kamera di aplikasi dan unggah galeri | P0 | FE | 4 Des | Agent | Selesai |
| FR-202 | Panduan pengambilan foto | P0 | FE | 4 Des | Agent | Selesai |
| FR-203 | Baca EXIF di browser | P0 | FE | 4 Des | Agent | Selesai |
| FR-204 | Tandai foto di luar lahan | P1 | FE | 7 Des | Agent | Selesai |
| FR-205 | Vision AI keluaran terstruktur | P0 | BE | 5 Des | Agent | Selesai |
| FR-206 | Temuan di peta, geser atau hapus, tampil di 3D | P0 | FE + BE | 5 Des | Agent | Selesai |
| FR-207 | Tanya ulang temuan keyakinan rendah | P1 | FE + BE | 7 Des | | Belum |
| FR-208 | Tekstur tanah dari foto | P1 | FE | 7 Des | | Belum |

### M3. Pengayaan data lingkungan

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-301 | Heightmap dari Open-Meteo Elevation | P0 | BE | 4 Des | Agent | Selesai |
| FR-302 | Kemiringan rata-rata dan maksimum | P0 | BE | 4 Des | Agent | Selesai |
| FR-303 | Normal iklim bulanan 10 tahun | P0 | BE | 4 Des | Agent | Selesai |
| FR-304 | Raster SoilGrids Jawa Barat lewat WCS | P0 | BE | 5 Des | Agent | Selesai |
| FR-305 | NDVI Sentinel-2 | P2 | BE | | | Belum |
| FR-306 | Cache pengayaan per lahan | P0 | BE | 5 Des | Agent | Selesai |

### M4. Simulasi dan skenario

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-401 | Skor kesesuaian + faktor pembatas | P0 | SIM | 4 Des | Agent | Selesai |
| FR-402 | Ambang kesesuaian 0,4 | P0 | SIM | 4 Des | Agent | Selesai |
| FR-403 | Tata letak per template, potong zona | P0 | SIM | 5 Des | Agent | Selesai |
| FR-404 | ID bedengan stabil + pencocokan ulang | P0 | SIM | 5 Des | Agent | Selesai |
| FR-405 | Optimasi LP sesuai prioritas dan modal | P0 | SIM | 5 Des | Agent | Selesai |
| FR-406 | Jadwal tanam bergelombang | P0 | SIM | 6 Des | Agent | Selesai |
| FR-407 | RAB dan arus kas 3 model pengelolaan | P0 | SIM | 6 Des | Agent | Selesai |
| FR-408 | Monte Carlo 500 putaran | P0 | SIM | 6 Des | Agent | Selesai |
| FR-409 | Status bedengan per rentang minggu | P0 | SIM | 6 Des | Agent | Selesai |
| FR-410 | Bedengan terkunci sebagai batasan | P0 | SIM | 6 Des | Agent | Selesai |
| FR-411 | Peringatan rotasi sekeluarga | P1 | SIM | 7 Des | | Belum |
| FR-412 | Skenario bercabang, nama, banding, hapus | P0 | BE + SIM | 6 Des | Agent | Selesai |
| FR-413 | Batalkan dan ulangi | P1 | BE | 7 Des | Agent | Jalan |
| FR-414 | Harga jual bisa diubah user | P0 | SIM + FE | 6 Des | Agent | Selesai |

### M5. Kejadian

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-501 | Jenis kejadian | P0 | SIM | 6 Des | Agent | Selesai |
| FR-502 | Bedengan, minggu, tingkat kerusakan | P0 | SIM | 6 Des | Agent | Selesai |
| FR-503 | Hitung kerugian + pilihan pemulihan | P0 | SIM | 6 Des | Agent | Selesai |
| FR-504 | Monte Carlo ulang setelah kejadian | P1 | SIM | 7 Des | | Belum |

### M6. Chatbot

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-601 | Panel chat + riwayat per lahan + streaming + Markdown | P0 | FE + BE | 5 Des | Agent | Selesai |
| FR-602 | Function calling ke mesin simulasi | P0 | BE | 6 Des | Agent | Selesai |
| FR-603 | Bedengan terpilih jadi konteks chat | P0 | FE + BE | 6 Des | Agent | Selesai |
| FR-604 | Bedengan yang disebut chat disorot di 3D | P0 | FE | 6 Des | Agent | Selesai |
| FR-605 | Tanya-jawab budidaya bersumber | P1 | BE | 7 Des | Agent | Jalan |
| FR-606 | Panduan kerja minggu ini | P1 | BE | 7 Des | Agent | Jalan |
| FR-607 | Bantu input lahan dan foto | P1 | BE | 7 Des | | Belum |
| FR-608 | Tombol saran perintah | P0 | FE | 6 Des | Agent | Selesai |

### M7. Visualisasi 3D

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-701 | Lahan, bedengan, tanaman per fase, objek foto dari scene spec | P0 | FE | 5 Des | Agent | Selesai |
| FR-702 | Slider minggu + minggu sebelumnya dan berikutnya | P0 | FE | 5 Des | Agent | Selesai |
| FR-703 | Tampilan Realistis dan Data | P0 | FE | 6 Des | Agent | Selesai |
| FR-704 | Pilih satu, banyak, dan tarik kotak | P0 | FE | 6 Des | Agent | Jalan |
| FR-705 | Label bertingkat | P1 | FE | 7 Des | | Belum |
| FR-706 | Sudut pandang Perspektif, Dekat, Atas | P0 | FE | 5 Des | Agent | Selesai |
| FR-707 | Perangkat lemah otomatis tampilan Data | P0 | FE | 6 Des | Agent | Selesai |

### M8. Perbandingan dan ringkasan

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-801 | Strip ringkasan di atas 3D | P0 | FE | 5 Des | Agent | Selesai |
| FR-802 | Bandingkan 2 skenario | P0 | FE + SIM | 6 Des | Agent | Selesai |
| FR-803 | Bandingkan 3 model pengelolaan | P0 | FE + SIM | 6 Des | Agent | Selesai |
| FR-804 | Gantt jadwal tanam | P0 | FE | 6 Des | Agent | Selesai |

### M9. Ekspor

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-901 | Laporan PDF studi kelayakan | P0 | BE | 7 Des | Agent | Selesai |
| FR-902 | Link berbagi baca-saja | P1 | BE + FE | 7 Des | | Belum |
| FR-903 | Kalender .ics | P1 | BE | 7 Des | | Belum |
| FR-904 | Teks jadwal untuk WhatsApp | P1 | BE | 7 Des | | Belum |

### M10. Akun dan penyimpanan

| ID | Pekerjaan | Prioritas | Peran | Target | Pemegang | Status |
| --- | --- | --- | --- | --- | --- | --- |
| FR-1001 | Sesi anonim | P0 | BE + FE | 4 Des | Agent | Selesai |
| FR-1002 | Login Google + pindah data anonim | P0 | BE + FE | 6 Des | Agent | Jalan |
| FR-1003 | Daftar lahan dan skenario | P0 | FE | 6 Des | Agent | Selesai |
| FR-1004 | Hapus lahan beserta foto | P1 | BE + FE | 7 Des | Agent | Jalan |

## 6. Data komoditas

Isi biaya produksi (BPS SOUH 2018 Jawa Barat) dan harga petani (BPS Statistik Harga Produsen Perdesaan Jawa Barat) di sheet parameter, lalu ekspor ke `komoditas.csv`. Prioritaskan 10 komoditas demo.

Status 3 Desember: semua 25 komoditas bisa dipilih. 17 komoditas yang sebelumnya kosong diisi dengan status `Perlu verifikasi`, dan asal tiap angka dicatat di kolom `catatan_verifikasi` (hanya backend, tidak dikirim ke web).

| Sumber | Komoditas | Catatan |
| --- | --- | --- |
| AUT 2024 Ditjen Hortikultura | Cabai merah keriting, cabai rawit, tomat, terung, buncis | Sudah ada sebelumnya |
| BPS SOUH 2018 nasional (booklet) | Kubis, kentang, bawang merah, bawang daun, bayam, jahe, kacang panjang, kangkung, sawi, semangka, wortel | Rupiah 2018; tunggu indeks IB/IT untuk penyesuaian |
| Proksi SOUH 2018 Petsai/Sawi | Pakcoy, selada keriting | Belum ada data sendiri, wajib diganti |
| BPS SOUT 2017 Jawa Tengah | Padi sawah, jagung, kedelai | Rupiah 2017, bukan Jawa Barat |
| Kajian lokal (jurnal) | Mentimun (Ciamis), kembang kol (Kaltim), bawang putih (Karanganyar), melon (Blitar) | Biaya total saja, tanpa rincian saprodi dan tenaga kerja |

Kurva suhu ada di CSV. Kurva hujan tahunan dan pH diambil dari `ecocrop.json` bila CSV tidak punya. Semua angka biaya dan harga di atas perlu diverifikasi dan disesuaikan ke harga terbaru sebelum dipakai untuk keputusan nyata.

## 7. Kesiapan demo

- [ ] Submission terkirim (3 Des).
- [ ] Lahan demo dipilih dan polygon-nya tersimpan.
- [ ] 4 foto lahan demo tersedia dan terbaca AI dengan benar.
- [ ] Tiga perintah chat demo berjalan: modal 20 juta, ganti [komoditas baris 3 sampai 5] jadi cabai, banjir minggu 6.
- [ ] Perbandingan skenario awal dan akhir tampil benar.
- [ ] PDF terunduh dan semua angkanya cocok dengan layar.
- [ ] Lahan cadangan bisa dimuat tanpa internet.
- [ ] Diuji di laptop tanpa GPU khusus.
- [ ] Diuji di satu HP Android kelas menengah.
- [ ] Gladi 1 tanpa error.
- [ ] Gladi 2 tanpa error.
- [ ] Gladi 3 tanpa error.
- [ ] Data pendukung kebutuhan (Problem) siap di slide.
- [ ] Unduh PDF dari HP asli (Safari iOS dan Chrome Android), pastikan halaman 2 berisi gambar 3D

## 8. Blocker dan risiko aktif

| Tanggal masuk | Blocker | Dampak | Pemegang | Rencana | Status |
| --- | --- | --- | --- | --- | --- |
| 2 Des | Biaya produksi dan harga petani belum diisi | Laba dan balik modal belum bisa dipercaya | SIM | Isi 10 komoditas demo dari BPS sebelum 5 Des | Jalan |
| 2 Des | Produktivitas pakcoy, selada, jahe tidak ada di statistik resmi | Hasil panen tanpa sumber | SIM | Rentang literatur atau keluarkan dari demo | Belum |
| 2 Des | Data pendukung kebutuhan untuk Problem belum ada | Kriteria Problem lemah | Semua | Cari data lahan tidur Jawa Barat | Belum |
| 2 Des | Belum ada komoditas lengkap dengan umur panen <= 35 hari | Pilihan pemulihan ganti cepat di Chat 3 tidak muncul (hanya tanam ulang dan bera) | SIM | Isi satu komoditas cepat (sawi atau pakcoy) dari satu referensi jelas, status_data Perlu verifikasi | Belum |
| 2 Des | Indeks IB dan IT hortikultura (2018=100) belum diisi di `data/penyesuaian_2018.json` | Kubis, bawang merah, kentang memakai rupiah 2018 dengan peringatan | SIM | Ambil dari tabel BPS NTP subsektor hortikultura (Jawa Barat bila ada), isi nilai, periode, wilayah, sumber | Belum |
| 2 Des | Skrip demo bergantung pada lahan demo: kubis tidak pernah terpilih LP, dan di lahan 0,49 ha modal 20 juta sudah cukup untuk semua bedengan | Chat 1 dan Chat 2 tidak menunjukkan perubahan yang dijanjikan | Semua | Pilih lahan demo >= 0,7 ha, lalu tetapkan komoditas Chat 2 dari alokasi nyata | Belum |
| 2 Des | 7 komoditas panen berulang (cabai merah, cabai rawit, tomat, terung, mentimun, buncis, kacang panjang) belum punya jendela panen | Tidak bisa dijadwalkan, otomatis tidak bisa dipilih | SIM | Tambah kolom `jendela_panen_minggu` di sheet | Selesai |
| 2 Des | Biaya belum dipisah saprodi dan tenaga kerja | Model bagi hasil tampil tidak tersedia | SIM | Tambah kolom `biaya_saprodi_ha` dan `biaya_tenaga_ha`, atau putuskan bagi hasil memakai biaya total | Selesai |
| 2 Des | PRD menyebut 22 komoditas dengan nama, 3 lainnya hanya ada di sheet | `komoditas.csv` baru berisi 22 baris | SIM | Tambahkan dari sheet saat ekspor | Selesai |

## 9. Log keputusan

| Tanggal | Keputusan | Alasan |
| --- | --- | --- |
| 2 Des | Nama produk Growcast | Dipilih tim dari 5 usulan bergaya startup |
| 2 Des | User utama pemilik lahan tidur | Masalah studi kelayakan paling terasa untuk mereka |
| 2 Des | Jawa Barat, 25 komoditas, template tata letak per kelompok | Bisa divalidasi, cakupan cukup luas |
| 2 Des | Optimasi memakai prioritas pilihan user | Pemilik lahan punya tujuan berbeda |
| 2 Des | Model pengelolaan dibandingkan: kelola sendiri, bagi hasil, sewa | Pertanyaan utama pemilik lahan tidur |
| 2 Des | Harga default tingkat petani, bisa diubah | Konservatif tapi fleksibel |
| 2 Des | Risiko: Monte Carlo sejak awal + kejadian lewat chat | Rentang lebih jujur daripada satu angka |
| 2 Des | Web responsif + PWA, coba tanpa akun | Hambatan awal rendah |
| 2 Des | AI lewat Google Cloud (Gemini di Vertex AI) | Pilihan tim, satu ekosistem dengan Maps |
| 2 Des | Desain anti-slop, tanpa animasi, tanpa tombol putar otomatis | Arahan tim |
| 2 Des | Data ThinkFresh tidak dipakai | Milik proyek lain |
| 2 Des | Model bisnis hanya di presentasi | Bukan bagian PRD |
| 2 Des | Bagi hasil: saprodi dipotong dari penjualan, sisanya dibagi sesuai porsi pemilik (perlu konfirmasi tim) | Tafsiran "hasil bersih" di PRD |
| 2 Des | Komoditas dengan skor kesesuaian tidak diketahui (data lingkungan belum ada) tetap ikut optimasi, kesesuaiannya ditampilkan tidak tersedia | Skor tidak diketahui bukan skor < 0,4 |
| 2 Des | Tanam pertama default minggu 2 (minggu 0 sampai 1 untuk pembersihan dan olah lahan), bisa diubah di parameter | Sesuai skrip demo: alang-alang dibersihkan dulu |
| 2 Des | Sebaran Monte Carlo awal: harga lognormal simpangan 0,15 / 0,30 / 0,50, kejadian per bulan di `app/sim/risiko.py`, semua bertanda asumsi | PRD meminta asumsi ditandai dan dikalibrasi |
| 2 Des | Penyimpanan sementara di memori sampai Cloud SQL tersambung | Mesin simulasi dan API bisa diuji tanpa database |
| 2 Des | Rentang `tinggi_min` sampai `tinggi_max` dipakai sebagai batas keras faktor ketinggian; `tinggi_max` kosong berarti tanpa batas atas | Sheet hanya memberi rentang, tanpa zona optimum |
| 2 Des | Komoditas panen berulang tanpa jendela panen tidak bisa dipilih | Lebih jujur daripada menghitung satu kali panen |
| 2 Des | Horizon default 52 minggu untuk seluruh skenario (sebelumnya 24) | Panen cabai tidak terpotong, LP adil antarkomoditas, sejajar dengan sewa per tahun. 5 ha tetap 0,7 detik |
| 2 Des | Chat 2 demo tidak memakai selada; komoditas asal dipilih dari alokasi lahan demo yang datanya lengkap | Selada tanpa produktivitas, biaya, harga; menebak angka dilarang |
| 2 Des | Kesesuaian suhu dan hujan dinilai per bulan selama musim tanam, diambil nilai terendah; ambang hujan ECOCROP (tahunan) dibagi (durasi bulan + 1) | Metode paket Recocrop. Membandingkan dengan hujan tahunan membuat hampir semua komoditas gugur di Jawa Barat (2.000 sampai 3.500 mm) |
| 2 Des | Lereng dihitung dari heightmap yang dihaluskan: bidang kuadrat terkecil + sisa Gaussian sigma 45 m | DEM 90 m yang disampel tiap 5 m berbentuk anak tangga; lereng maks mentah 386% di lahan uji |
| 2 Des | Luas di browser memakai proyeksi lokal elipsoid WGS84, bukan computeArea Google | Sama dengan backend dalam 0,1%; rumus bola Google 0,65% lebih besar |
| 2 Des | Chatbot memakai Gemini (Vertex AI, kredensial ADC) bila `GROWCAST_GEMINI_MODEL` diisi; selain itu, atau bila Gemini gagal, memakai model aturan yang memahami perintah demo | Demo tetap jalan tanpa internet atau kunci; aturan konfirmasi dan peringatan ditegakkan di tool, bukan di model |
| 2 Des | Perubahan yang menyentuh > 30% bedengan dihitung dulu sebagai skenario kandidat, baru aktif setelah user setuju | PRD: tampilkan ringkasan dulu, jalankan setelah setuju; skenario tidak pernah ditimpa |
| 2 Des | "cabai" tanpa keterangan dibaca sebagai cabai merah keriting | Pemakaian umum; cabai rawit selalu disebut rawit |
| 2 Des | Repo publik: pemindai rahasia `infra/cek_rahasia.py` di CI dan hook pre-commit, `.env.example` tanpa nilai | Mencegah kunci dan data lahan user bocor |
| 2 Des | Biaya dan harga SOUH 2018 disesuaikan dengan indeks BPS 2018=100: IB untuk biaya, IT untuk harga, keduanya wajib bersumber | Harga di SOUH juga tahun 2018; menyesuaikan biaya saja akan menekan laba |
| 2 Des | Kurva hujan ECOCROP adalah curah hujan tahunan, dibandingkan dengan jumlah normal 12 bulan lahan (faktor `hujan_tahunan`) | Satuan ECOCROP per tahun, bukan per bulan |
| 2 Des | Volatilitas harga tinggi untuk cabai merah, cabai rawit, bawang merah, tomat (dari PRD); lainnya sedang sampai kolom volatilitas diisi | Sheet belum punya kolom volatilitas |
| 2 Des | Balik modal tanpa minggu patokan: peluang dalam horizon + minggu P10, P50, P90 | Pemilik lahan bertanya "kapan modal kembali", dan patokan tetap membuat komoditas panen lambat selalu 0% |
| 2 Des | Bobot cepat balik modal = laba siklus pertama per m² per minggu siklus | Alasan sama, tanpa minggu patokan |

## 10. Log harian

Satu entri per sync malam, terbaru di atas.

### 3 Desember 2026 (agent, chatbot dan data komoditas)

- Chatbot membedakan pertanyaan dan perintah; tool baru `rekomendasi_komoditas`; `paksa` tidak lagi terbuka untuk model; riwayat membawa status konfirmasi (PR #8).
- Basis pengetahuan FR-605: 48 juknis resmi Kementan dari repository.pertanian.go.id, 2.740 potongan, pencarian BM25 (`app/ai/pengetahuan.py`, dibangun `scripts/bangun_pengetahuan.py`). Jawaban budidaya selalu menyebut judul dan tautan juknis.
- Stream chat mengirim event `reset` supaya kalimat model sebelum memanggil tool tidak tampil bersama konfirmasi.
- 17 komoditas dilengkapi dengan status Perlu verifikasi (lihat bagian 6).

### 3 Desember 2026 (agent & tim, deploy HTTPS VPS, Vision 3D, aset tanaman, CI gate)

- **Selesai:**
  - Foto lahan & Vision AI (`FR-201..206`) + EXIF browser + Neon Object Storage + proyeksi temuan ke objek 3D (`pohon`, `bangunan`, `batu`, `sumur`, `genangan`) & tutupan awal di `Lahan3D.tsx` (PR #1, #5).
  - Pengayaan SoilGrids (`FR-304`), Neon Postgres (`F-03`), sesi anonim (`FR-1001`), dan streaming chat Markdown (`FR-601`, PR #4).
  - Deploy HTTPS VPS (`https://43.133.133.39.sslip.io`) + auto-deploy GitHub Actions + CI gate & pre-commit ruff (PR #2, #3, #7).
  - Aset tanaman per fase tumbuh & optimasi scene Realistis (`FR-701`, PR #6).
- **Belum / sisa ringan:** tombol hapus lahan di UI (`FR-1004`), ekspor teks WhatsApp & kalender `.ics` (`FR-903`, `FR-904`), peringatan rotasi sekeluarga (`FR-411`), tarik kotak pilih bedengan di tampilan Atas (`FR-704`), dan tombol Login Google di FE (`FR-1002`).
- **Blocker data:** lengkapi 1 komoditas cepat (≤ 35 hari), indeks IB/IT 2018, dan pilih lahan demo tetap + 4 foto asli.

### 2 Desember 2026 (agent, laporan PDF)

- **Selesai:** laporan PDF studi kelayakan (FR-901), 6 halaman A4:
  - ringkasan dan penafian;
  - denah lahan dengan nomor komoditas, arah utara, dan skala;
  - gambar 3D dari kanvas;
  - kondisi lahan, alokasi, kesesuaian 25 komoditas dengan status data, jadwal tanam bertanggal, RAB;
  - arus kas: grafik tiga model, tabel per bulan, dan perbandingan model;
  - risiko dengan daftar asumsi, dan sumber data per komoditas.

  Tombol "Unduh PDF" di layar utama mengirim gambar kanvas 3D. Gambar diperiksa dengan Pillow: hanya PNG atau JPEG, maks 4096 px per sisi. Laporan 0,6 ha dibuat dalam sekitar 1,7 detik. Diuji ujung ke ujung di Chrome: unduhan berisi gambar 3D. Perbaikan: tabel aksesibilitas Gantt memanjangkan halaman layar utama; baris "Balik modal" di tabel model diganti "Balik modal tanpa variasi", dan sewa tampil "tanpa modal".
- **Cek anti-slop PDF:** laporan diperiksa langsung dari berkasnya: 4 ukuran huruf (8; 9,5; 12; 18 pt), hanya Plus Jakarta Sans Regular dan Bold, tanpa em dash. Pengaman: semua teks PDF lewat `tanpa_dash` (em dash jadi koma, en dash jadi tanda hubung), plus test untuk ukuran huruf, font, nama lahan ber-em dash, dan isi `data/*.csv|json`. Catatan: karakter yang tidak ada di font (misalnya emoji di nama lahan) dibuang fpdf2.
- **Gambar 3D:** penangkapan diganti menjadi render satu frame lalu baca kanvas di tugas yang sama; `preserveDrawingBuffer` dilepas. Tangkapan kosong atau seragam tidak dikirim, dan PDF dibuat tanpa bagian Gambar 3D. Lolos di Chrome desktop dan emulasi HP 390 px. **Belum diuji di HP asli (Safari iOS, Chrome Android): wajib sebelum demo**, lihat bagian 7.
- **Dependensi baru:** `fpdf2` (Python murni, menarik Pillow dan fontTools). Alasan: WeasyPrint butuh Pango/GTK di image Cloud Run.
- **Belum:** foto dan vision (FR-201 sampai FR-206), database dan login, SoilGrids.

### 2 Desember 2026 (agent, balik modal tanpa patokan)

- **Selesai:** peluang balik modal tidak lagi memakai minggu ke-12. Monte Carlo sekarang mengeluarkan peluang modal kembali dalam horizon dan minggu balik modal P10, P50, P90. Strip ringkasan menampilkan P50 sebagai angka utama dengan peluang dan rentang di labelnya. Chatbot menjawab "kapan modal saya kembali?" dan "berapa peluang balik modal" lewat `jelaskan_angka` dengan rentang dan peluang. Bug parser: "berapa" terbaca sebagai pilihan "bera", sudah diperbaiki dengan batas kata. 33 perintah uji chat, semua benar.
- **Keputusan:** bobot prioritas `cepat_balik_modal` diganti dari kas kumulatif per m² di minggu ke-12 menjadi laba siklus pertama per m² dibagi lama siklus (minggu). Parameter `minggu_balik_modal_target` dihapus. Bobot 8 komoditas sekarang positif semua (Rp142 sampai Rp661 per m² per minggu); kubis dan kentang tidak lagi otomatis kalah.

### 2 Desember 2026 (agent, laci rincian)

- **Selesai:** laci bawah layar utama dengan empat tab: Jadwal (Gantt per komoditas, gelombang 1 dan 2, arsir untuk bedengan rusak, penanda minggu aktif), Arus kas (kas kumulatif model aktif), Model pengelolaan (tabel dan grafik tiga model, alasan bila tidak tersedia, tombol pakai model), Bandingkan (pilih skenario lain, tabel selisih, dua garis kas). Endpoint baru `GET /skenario/{id}/rincian`, mock `rincian.mock.json` untuk lahan contoh. Aksi langsung dari UI ikut memperbarui skenario aktif lahan. Dicek di Chrome 1360 px dan 390 px. Baris waktu di layar sempit tidak lagi terpotong. Git lokal memakai email noreply GitHub, hook pre-commit aktif.
- **Perlu keputusan:** target peluang balik modal default minggu ke-12 (`minggu_balik_modal_target`). Dengan panen pertama minggu ke-12, peluangnya selalu 0%. Usul: 26 minggu atau ikut horizon/2.
- **Belum:** laporan PDF (FR-901), foto dan vision (FR-201 sampai FR-206), database dan login (F-03, FR-1001, FR-1002), SoilGrids (FR-304).

### 2 Desember 2026 (agent, chatbot dan keamanan repo)

- **Selesai:** 13 tool chatbot di `app/ai/tools.py` (12 dari PRD + batalkan perubahan), orkestrator dengan konteks per giliran, konfirmasi perubahan besar, peringatan kesesuaian, riwayat per lahan, batas Gemini 60 per lahan per jam, adapter Gemini Vertex AI, model aturan cadangan. `tests/chat_cases.yaml` 30 perintah: model aturan 30/30. Panel chat di layar utama dengan tombol saran, Ya/Batal, sorot bedengan di 3D, dan pemuatan ulang skenario. Skenario aktif disimpan per lahan. Diuji di Chrome lewat CDP. 53 test backend, 17 test frontend.
- **Belum:** uji Gemini sungguhan (butuh project dan kredensial), streaming jawaban, basis pengetahuan juknis (FR-605), mode siklus berikut atau bongkar di ganti komoditas.
- **Keamanan:** pemindai rahasia lulus untuk semua berkas yang akan di-commit.

### 2 Desember 2026 (agent, pengayaan dan input lahan)

- **Selesai:** pengayaan Open-Meteo (heightmap 5 m, lereng, arah lereng, normal iklim 2015 sampai 2024) dengan cache file per lahan, `POST /lahan/{id}/lingkungan`, terrain di scene spec. Halaman input: peta hybrid Google (klik titik, geser, klik kanan hapus, batalkan, cari alamat, lokasi saya), koordinat manual bila kunci Maps kosong, luas real-time, validasi, preferensi, lalu buat lahan, pengayaan, skenario. Layar utama memuat lahan nyata dari API, permukaan 3D dari heightmap. 44 test backend, 17 test frontend.
- **Uji nyata (lahan uji Puncak, 1.710 m, hujan 3.215 mm):** pengayaan 2,8 detik. Tanam Desember: hanya kubis lolos. Tanam Mei: kubis dan kentang, laba P50 Rp34,9 juta di modal 50 juta. Cabai dan tomat gugur karena ketinggian dan hujan.
- **Belum diuji:** peta Google sungguhan (butuh kunci). Ukuran kanvas 3D diverifikasi lewat Chrome DevTools Protocol di 1.360 dan 390 px.
- **Blocker:** kunci Maps dan Vertex AI (F-05), SoilGrids (FR-304) untuk pH dan drainase.

### 2 Desember 2026 (agent, keputusan horizon dan data 2018)

- **Selesai:** horizon default 52 minggu, mekanisme penyesuaian indeks 2018 (`data/penyesuaian_2018.json`, nilai masih kosong), peringatan data per komoditas di hasil simulasi, validasi daftar bedengan kosong. PRD diperbarui (horizon, slider 0 sampai 52, Chat 2). 37 test lulus.
- **Temuan uji alur demo di 1.200 m:** kubis tidak terpilih LP, Chat 1 tidak memotong alokasi di lahan 0,49 ha, Chat 3 hanya punya 2 pilihan pemulihan.
- **Blocker:** indeks IB dan IT, satu komoditas cepat, lahan demo.

### 2 Desember 2026 (agent, larut)

- **Selesai:** ekspor sheet kedua dan `ecocrop.json` masuk. 8 komoditas bisa dipilih. Loader memeriksa saprodi + tenaga = biaya total. Uji kewarasan di lahan 0,49 ha, modal 20 juta: alokasi cabai merah, terung, bawang merah (900 m) dan cabai merah, tomat, buncis, kentang (1.200 m), laba P50 sekitar Rp16 sampai 18 juta. Data iklim dan tanah lahan belum ada, jadi kesesuaian baru dari ketinggian. 33 test lulus.
- **Blocker:** biaya dan harga 5 komoditas demo, pengayaan iklim dan tanah (FR-301 sampai FR-304).

### 2 Desember 2026 (agent, malam)

- **Selesai:** `komoditas.csv` diganti dengan ekspor sheet (25 komoditas). Loader membaca skema sheet, jarak tanam, rentang ketinggian, dan kolom opsional. Model bagi hasil dan Monte Carlo menandai tidak tersedia bila data kurang. 30 test backend lulus.
- **Blocker:** biaya, harga, kurva kesesuaian, jendela panen.

### 2 Desember 2026 (agent, sore)

- **Selesai:** kerangka `services/api` (FastAPI, uv, ruff, mypy strict, 24 test lulus) dengan 7 tahap mesin simulasi di `app/sim`, endpoint lahan, skenario, aksi, scene, hasil, bandingkan. Kerangka `apps/web` (Next.js 16, token, Plus Jakarta Sans, stylelint anti-slop, format id-ID) dengan layar `/lahan/contoh`: strip ringkasan, scene 3D Realistis dan Data, slider minggu, pilih bedengan, sudut pandang. Mock scene di `fixtures/demo/scene.mock.json` dari komoditas sintetis. CI GitHub Actions dan Dockerfile Cloud Run ditulis.
- **Belum:** peta dan polygon (FR-101 sampai FR-105 di UI), chat, database, deploy, tarik kotak di tampilan Atas, tanaman per helai daun, Gantt dan arus kas.
- **Blocker:** `komoditas.csv` tanpa angka. Docker daemon di laptop tidak berjalan, image belum diuji build.

### 2 Desember 2026

- **Selesai:** ide, PRD, CLAUDE.md, tabel parameter 25 komoditas, nama produk Growcast, demo 3D awal sebagai referensi visual.
- **Besok:** kirim submission, bangun kerangka repo dan deploy, mulai isi biaya dan harga 10 komoditas demo, bekukan skema scene spec.
- **Blocker:** data biaya dan harga.

<!-- Salin template ini untuk entri baru:
### <tanggal>
- **Selesai:**
- **Besok:**
- **Blocker:**
-->
