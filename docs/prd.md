# PRD Growcast

Dec 2, 2026 · @Fayn

## Ringkasan produk

Growcast membantu pemilik lahan tidur di Jawa Barat mengetahui lahannya layak ditanami apa, butuh modal berapa, kapan balik modal, dan seberapa besar risikonya, sebelum mengeluarkan uang. User menandai batas lahan di peta satelit, menambahkan foto bila ada, lalu melihat lahannya sebagai simulasi 3D yang bisa diubah lewat chatbot.

**Masalah.** Pemilik lahan tidur umumnya bukan petani. Mereka tidak tahu komoditas yang cocok, berapa modalnya, dan apakah lebih untung dikelola sendiri, dibagihasilkan, atau disewakan. Akibatnya lahan dibiarkan kosong atau keputusan diambil berdasarkan kata orang.

**Solusi.** Kembaran virtual lahan yang dibangun dari tiga sumber: batas lahan dari peta, data lingkungan otomatis (iklim, tanah, elevasi), dan pembacaan foto oleh AI. Mesin simulasi menghitung kesesuaian, tata letak bedengan, alokasi komoditas, jadwal, arus kas, dan risiko. Chatbot menjadi cara utama user bertanya dan menguji skenario.

**Prinsip inti.** Semua angka berasal dari mesin simulasi yang bisa diaudit. LLM hanya menerjemahkan permintaan menjadi pemanggilan fungsi dan menjelaskan hasilnya. LLM tidak pernah mengarang angka.

### Tujuan

1. User bisa mendapat rencana tanam lengkap untuk lahannya dalam kurang dari 5 menit sejak membuka aplikasi.
2. Setiap angka di layar bisa ditelusuri ke sumber data atau rumusnya.
3. User bisa menguji minimal 3 skenario dan membandingkannya berdampingan.
4. Risiko ditampilkan sebagai rentang, bukan satu angka.

### Bukan tujuan versi pertama

- Wilayah di luar Jawa Barat.
- Sensor IoT, pemantauan satelit berkala, atau marketplace hasil panen.
- Pencocokan pemilik lahan dengan penggarap.
- Model bisnis (dibahas di materi presentasi, bukan di PRD).

### Metrik sukses

| Metrik | Target demo | Cara ukur |
| --- | --- | --- |
| Waktu dari buka aplikasi sampai simulasi pertama | < 5 menit | uji dengan 5 orang |
| Waktu hitung ulang simulasi setelah perintah chat | < 3 detik | log backend |
| Waktu Monte Carlo 500 putaran | < 5 detik | log backend |
| Perintah chat yang dijalankan dengan benar | ≥ 90% dari 30 perintah uji | skrip uji |
| Angka di layar yang punya sumber atau rumus | 100% | audit manual |

### Pemetaan ke kriteria penilaian

| Kriteria | Yang menjawabnya |
| --- | --- |
| Problem: kebutuhan nyata | Persona pemilik lahan tidur, data pendukung kebutuhan (lihat pertanyaan terbuka) |
| Solution: AI yang bermakna | Vision AI membaca foto lahan, chatbot dengan function calling, optimasi LP, Monte Carlo |
| Readiness: bukti dan demo | Demo web langsung, data 25 komoditas bersumber resmi, skrip demo teruji |
| Potential: pasar dan dampak | Dibahas di materi presentasi |

## Persona dan alur pengguna

User utama adalah pemilik lahan tidur yang bukan petani. Semua keputusan desain mengutamakan dia.

### Persona utama: pemilik lahan tidur

- Punya lahan 100 m² sampai 5 ha di Jawa Barat, biasanya warisan atau investasi, sering tinggal jauh dari lahannya.
- Tidak paham istilah agronomi seperti pH, jarak tanam, atau HST.
- Pertanyaannya: layak ditanam apa, modal berapa, untung berapa, kapan balik modal, risikonya apa, lebih baik dikelola sendiri, bagi hasil, atau disewakan.
- Memakai HP untuk sebagian besar aktivitas, laptop untuk keputusan besar.

### Persona kedua: penggarap atau calon pengelola

- Petani atau pemuda desa yang akan menggarap lahan milik orang lain.
- Butuh jadwal kerja mingguan dan panduan budidaya, bukan analisis kelayakan.

### Alur utama

1. **Buka aplikasi tanpa akun.** User langsung masuk ke peta. Login baru diminta saat menyimpan.
2. **Cari lokasi.** Ketik alamat atau desa, atau pakai lokasi HP.
3. **Tandai batas lahan.** Ketuk titik-titik sudut lahan di peta satelit. Luas tampil dan diperbarui setiap titik ditambah. Alternatif: mode GPS, user berjalan ke tiap sudut lalu menekan Tandai titik.
4. **Tambah foto (opsional).** Ambil 4 sampai 8 foto mengikuti panduan. Sistem membaca lokasi dan arah foto.
5. **Konfirmasi temuan AI.** AI menampilkan temuan di peta, misalnya 3 pohon di sudut timur laut. User menggeser atau menghapus yang salah.
6. **Isi preferensi.** Modal yang tersedia, prioritas (laba total, cepat balik modal, atau risiko rendah), dan model pengelolaan (kelola sendiri dengan upah, bagi hasil, atau sewakan).
7. **Lihat simulasi.** Layar utama terbuka: simulasi 3D di kiri, chatbot di kanan, ringkasan angka di atas simulasi.
8. **Uji skenario lewat chat atau klik.** Ganti komoditas di bedengan tertentu, tandai bedengan rusak, ubah modal, masukkan kejadian seperti banjir. Setiap perubahan membuat skenario baru.
9. **Bandingkan skenario.** Pilih dua skenario, lihat tabel selisih dan grafik arus kas berdampingan.
10. **Simpan dan bagikan.** Login dengan Google, lalu ekspor laporan PDF, bagikan link, atau kirim jadwal kerja ke kalender dan WhatsApp.

### Alur lanjutan

- **Kembali ke lahan.** User membuka daftar lahan, memilih satu, dan melanjutkan dari skenario terakhir.
- **Melaporkan kejadian nyata.** User menulis di chat, misalnya lahan kebanjiran minggu lalu di baris 1 sampai 5. Sistem menandai penanaman gagal, menghitung kerugian, dan menawarkan pemulihan.
- **Panduan mingguan.** User bertanya apa yang harus dikerjakan minggu ini. Chatbot menjawab dari jadwal skenario aktif.

## Cakupan dan keputusan

MVP mencakup seluruh alur utama untuk Jawa Barat dan 25 komoditas, dengan satu wilayah data yang bisa divalidasi. Fitur di kolom Nanti tidak dibangun sebelum demo.

| Area | MVP (demo 8 Desember) | Nanti |
| --- | --- | --- |
| Wilayah | Jawa Barat | Pulau Jawa, lalu nasional |
| Komoditas | 25 komoditas, 5 kelompok | Lebih banyak, varietas lokal |
| Input lahan | Peta satelit klik titik, mode GPS | Impor KML/SHP, batas dari citra |
| Foto | Vision AI, konfirmasi di peta, tekstur tanah dari foto | Rekonstruksi 3D dari video drone |
| Data lingkungan | Elevasi, iklim, tanah per titik, NDVI opsional | Uji tanah laboratorium terintegrasi |
| Simulasi | Kesesuaian, tata letak, LP, jadwal, arus kas, Monte Carlo | Tumpang sari, rotasi multi-tahun |
| Chatbot | Ubah dan bandingkan skenario, tanya-jawab budidaya, panduan mingguan, bantu input lahan | Suara, bahasa daerah |
| Ekspor | PDF, link berbagi, kalender dan WhatsApp | Integrasi bank atau koperasi |
| Akun | Coba tanpa akun, simpan dengan login Google | Akun tim dan peran |

### Keputusan yang sudah diambil

| Topik | Keputusan |
| --- | --- |
| User utama | Pemilik lahan tidur |
| Wilayah | Jawa Barat saja |
| Komoditas | 25 komoditas: sayur daun, sayur buah, umbi dan bumbu, pangan, buah semusim |
| Sistem budidaya default | Konvensional dengan mulsa plastik untuk hortikultura |
| Tata letak | Template per kelompok: bedengan, bedengan mulsa, guludan, baris, petak sawah |
| Tujuan optimasi | User memilih prioritas: laba total, cepat balik modal, atau risiko rendah |
| Model pengelolaan | User memilih, sistem membandingkan: kelola sendiri dengan upah, bagi hasil, sewakan |
| Harga jual | Default harga tingkat petani, bisa diubah dan diisi manual |
| Risiko | Monte Carlo sejak awal, kejadian nyata dimasukkan lewat chatbot |
| Chatbot | Bahasa Indonesia saja |
| Platform | Web responsif dan PWA |
| Akun | Coba tanpa akun, simpan perlu login |
| Luas lahan | 100 m² sampai 5 ha, beberapa lahan per akun |
| Ekspor | PDF studi kelayakan, link berbagi, jadwal ke kalender dan WhatsApp |
| AI | Google Cloud (diasumsikan Gemini lewat Vertex AI) |
| Tim | 3 orang: frontend dan 3D, backend dan AI, simulasi dan data |
| Data ThinkFresh | Tidak dipakai |

### Asumsi

- Lahan tidur adalah lahan kering atau bekas sawah. Padi hanya ditawarkan bila user menyatakan ada sumber air untuk penggenangan.
- Satu siklus perencanaan default adalah 52 minggu (1 tahun), bisa diperpendek sampai 4 minggu. Satu horizon untuk semua komoditas supaya optimasi adil dan sebanding dengan model Sewakan yang dihitung per tahun.
- Harga dan biaya per komoditas berlaku sama di seluruh Jawa Barat sampai data per kabupaten tersedia.

## Kebutuhan fungsional

Ada 67 kebutuhan di 10 modul. P0 wajib ada saat demo, P1 dikerjakan bila P0 selesai, P2 masuk versi berikutnya.

### M1. Input lahan

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-101 | Peta Google Maps mode hybrid (satelit + nama jalan) dengan kolom cari alamat | P0 |
| FR-102 | User menambah titik batas dengan klik atau ketuk. Polygon terbentuk otomatis | P0 |
| FR-103 | Titik bisa digeser dan dihapus. Ada tombol batalkan titik terakhir | P0 |
| FR-104 | Luas dihitung ulang setiap perubahan, ditampilkan dalam m² dan ha | P0 |
| FR-105 | Validasi: minimal 3 titik, garis tidak saling memotong, luas 100 m² sampai 5 ha | P0 |
| FR-106 | Mode GPS: user berjalan ke tiap sudut dan menekan Tandai titik | P1 |
| FR-107 | Input koordinat manual (lat, lon per baris) | P1 |
| FR-108 | Satu akun bisa menyimpan beberapa lahan dengan nama masing-masing | P0 |

### M2. Foto lahan

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-201 | Ambil foto langsung dari kamera di aplikasi, atau unggah dari galeri | P0 |
| FR-202 | Panduan pengambilan: 4 sisi lahan, permukaan tanah, vegetasi, sumber air | P0 |
| FR-203 | Baca EXIF di browser sebelum unggah: GPS, waktu, arah kamera | P0 |
| FR-204 | Tandai foto yang GPS-nya di luar polygon lebih dari 30 m dan minta konfirmasi | P1 |
| FR-205 | Vision AI mengembalikan temuan terstruktur per foto (skema di bagian Data) | P0 |
| FR-206 | Temuan berposisi (pohon, genangan) ditaruh di peta. User menggeser atau menghapus | P0 |
| FR-207 | Temuan dengan keyakinan < 0,6 ditanyakan ulang ke user dalam bentuk pertanyaan ya/tidak | P1 |
| FR-208 | Tekstur tanah dari foto close-up dijadikan tile untuk permukaan lahan 3D | P1 |

### M3. Pengayaan data lingkungan

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-301 | Grid titik tiap 5 m di dalam polygon, elevasi dari Open-Meteo Elevation API, hasilnya heightmap | P0 |
| FR-302 | Kemiringan rata-rata dan maksimum dihitung dari heightmap | P0 |
| FR-303 | Iklim bulanan (suhu, curah hujan) dari data historis Open-Meteo, disimpan sebagai normal 10 tahun | P0 |
| FR-304 | pH, tekstur, C-organik dari raster SoilGrids yang diunduh sekali untuk Jawa Barat dan disimpan di server | P0 |
| FR-305 | NDVI Sentinel-2 untuk riwayat tutupan vegetasi | P2 |
| FR-306 | Semua hasil pengayaan di-cache per lahan. Hitung ulang hanya bila batas lahan berubah | P0 |

### M4. Simulasi dan skenario

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-401 | Skor kesesuaian 0 sampai 1 per komoditas, dengan faktor pembatas yang bisa dijelaskan | P0 |
| FR-402 | Komoditas dengan skor < 0,4 tidak masuk optimasi, kecuali dipaksa user (dengan peringatan) | P0 |
| FR-403 | Tata letak dibuat otomatis per template kelompok, menghindari zona terlarang | P0 |
| FR-404 | Setiap bedengan punya ID stabil (contoh B07-2) dan label baris dan petak | P0 |
| FR-405 | Optimasi alokasi lahan sesuai prioritas user dan batas modal | P0 |
| FR-406 | Jadwal tanam bergelombang, per bedengan per siklus | P0 |
| FR-407 | RAB dan arus kas mingguan untuk tiga model pengelolaan | P0 |
| FR-408 | Monte Carlo 500 putaran: rentang laba, peluang balik modal | P0 |
| FR-409 | Status bedengan per rentang minggu: aktif, bera, tidak bisa dipakai, dikeluarkan | P0 |
| FR-410 | Bedengan yang diubah user terkunci dan menjadi batasan tetap saat optimasi ulang | P0 |
| FR-411 | Peringatan rotasi: komoditas sekeluarga berturut-turut di bedengan yang sama | P1 |
| FR-412 | Setiap perubahan membuat skenario baru. Skenario bisa diberi nama, dibandingkan, dihapus | P0 |
| FR-413 | Batalkan dan ulangi perubahan dalam satu skenario | P1 |
| FR-414 | Harga jual per komoditas bisa diubah user dan langsung memengaruhi hasil | P0 |

### M5. Kejadian

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-501 | Jenis kejadian: banjir, kekeringan, hama, penyakit, harga anjlok, lain-lain | P0 |
| FR-502 | Kejadian punya bedengan terdampak, minggu, dan tingkat kerusakan 0 sampai 100% | P0 |
| FR-503 | Sistem menghitung kerugian dan menawarkan 2 sampai 3 pilihan pemulihan | P0 |
| FR-504 | Setelah kejadian, Monte Carlo dihitung ulang untuk sisa musim | P1 |

### M6. Chatbot

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-601 | Chat di panel kanan, Bahasa Indonesia, riwayat per lahan | P0 |
| FR-602 | Function calling ke mesin simulasi (daftar tool di bagian Chatbot) | P0 |
| FR-603 | Bedengan yang dipilih di 3D menjadi konteks chat | P0 |
| FR-604 | Bedengan yang disebut chatbot disorot di 3D | P0 |
| FR-605 | Tanya-jawab budidaya dengan rujukan sumber dari basis pengetahuan juknis | P1 |
| FR-606 | Panduan kerja minggu ini dari jadwal skenario aktif | P1 |
| FR-607 | Memandu input lahan dan pengambilan foto | P1 |
| FR-608 | Tombol saran perintah di atas kolom ketik, berubah sesuai konteks | P0 |

### M7. Visualisasi 3D

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-701 | Lahan 3D dari polygon dan heightmap, bedengan, tanaman per tahap tumbuh | P0 |
| FR-702 | Slider minggu menggerakkan seluruh scene | P0 |
| FR-703 | Dua tampilan: Realistis dan Data (aturan warna di bagian Desain) | P0 |
| FR-704 | Klik bedengan memilih, shift+klik memilih banyak, tarik kotak di tampilan atas | P0 |
| FR-705 | Label blok saat jauh, nomor baris saat dekat, label lengkap saat dipilih | P1 |
| FR-706 | Sudut pandang: perspektif, dekat, atas | P0 |
| FR-707 | Perangkat lemah otomatis memakai tampilan Data | P0 |

### M8. Perbandingan dan ringkasan

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-801 | Strip ringkasan di atas 3D: modal, panen pertama, laba P50, balik modal, risiko | P0 |
| FR-802 | Perbandingan 2 skenario: tabel selisih dan grafik arus kas | P0 |
| FR-803 | Perbandingan 3 model pengelolaan untuk skenario yang sama | P0 |
| FR-804 | Jadwal tanam dalam tampilan Gantt per komoditas | P0 |

### M9. Ekspor

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-901 | Laporan PDF studi kelayakan: peta lahan, gambar 3D, alokasi, jadwal, RAB, arus kas, risiko, sumber data | P0 |
| FR-902 | Link berbagi baca-saja untuk satu skenario | P1 |
| FR-903 | Jadwal kerja sebagai file kalender .ics | P1 |
| FR-904 | Ringkasan jadwal minggu ini sebagai teks siap kirim lewat tautan WhatsApp | P1 |

### M10. Akun dan penyimpanan

| ID | Kebutuhan | Prioritas |
| --- | --- | --- |
| FR-1001 | Sesi anonim langsung aktif saat aplikasi dibuka | P0 |
| FR-1002 | Login Google saat menyimpan. Data sesi anonim dipindahkan ke akun | P0 |
| FR-1003 | Daftar lahan dan skenario milik user | P0 |
| FR-1004 | Hapus lahan beserta foto dan datanya | P1 |

## Logika simulasi

Mesin simulasi berjalan dalam tujuh tahap berurutan. Setiap tahap deterministik kecuali Monte Carlo, yang memakai seed tetap per skenario agar hasilnya bisa diulang.

1. Kesesuaian per komoditas
2. Tata letak bedengan
3. Optimasi alokasi
4. Jadwal tanam
5. Keuangan per model pengelolaan
6. Risiko (Monte Carlo)
7. Kejadian dan pemulihan (bila ada)

### 1. Kesesuaian

Setiap faktor lingkungan diberi kurva trapesium dengan empat batas: minimum, optimum bawah, optimum atas, maksimum. Nilainya 0 di luar minimum dan maksimum, 1 di antara kedua optimum, dan linear di antaranya. Skor akhir adalah faktor paling membatasi.

```latex
S_c = \min\left( f_{suhu},\ f_{hujan},\ f_{tinggi},\ f_{pH},\ f_{lereng},\ f_{drainase},\ f_{cahaya} \right)
```

| Faktor | Sumber nilai lahan | Diperbarui oleh foto |
| --- | --- | --- |
| Suhu rata-rata selama siklus | Open-Meteo, normal 10 tahun | Tidak |
| Curah hujan bulanan | Open-Meteo, normal 10 tahun | Tidak |
| Ketinggian | Elevasi rata-rata lahan | Tidak |
| pH tanah | SoilGrids 0 sampai 30 cm | Ya, bila user mengisi hasil uji |
| Kemiringan | Heightmap | Ya, kategori kemiringan dari foto |
| Drainase | Tekstur tanah SoilGrids | Ya, genangan dari foto |
| Cahaya | Penuh secara default | Ya, area naungan pohon |

Penjelasan ke user selalu menyebut faktor pembatas, misalnya: skor cabai 0,13 karena curah hujan terlalu tinggi.

### 2. Tata letak

| Template | Dipakai untuk | Ukuran default |
| --- | --- | --- |
| Bedengan | Sayur daun, bawang merah, bawang putih, wortel | Lebar 100 cm, parit 50 cm, tinggi 25 cm |
| Bedengan mulsa | Sayur buah, kubis, kembang kol, semangka, melon | Lebar 110 sampai 120 cm, parit 50 cm, mulsa plastik |
| Guludan | Kentang, jahe | Lebar 70 cm, parit 40 cm |
| Baris | Jagung, kedelai | Jarak antarbaris sesuai komoditas, tanpa bedengan |
| Petak sawah | Padi | Petak maksimal 20 × 20 m dengan pematang 30 cm |

Aturan pembuatan:

- Jarak aman dari batas lahan 1,2 m.
- Arah bedengan mengikuti kontur bila kemiringan > 8%, selain itu barat ke timur.
- Zona terlarang (naungan, genangan, objek) dipotong dari bedengan.
- Bedengan panjang dipotong menjadi petak maksimal 14 m dengan jeda 0,6 m.
- Petak < 3 m dibuang.

ID bedengan stabil: nomor baris dihitung dari tepi utara, nomor petak dari barat. Contoh B07-2 berarti baris 7, petak 2. Saat tata letak dibuat ulang, bedengan lama dan baru dicocokkan dengan luas irisan > 70%. Bedengan yang cocok mempertahankan ID, kunci, dan status dari user.

### 3. Optimasi alokasi

Variabel x\_c adalah luas tanam komoditas c dalam m². Solver HiGHS.

```latex
\max \sum_c w_c \, x_c \quad \text{s.t.} \quad \sum_c x_c \le A,\ \ \sum_c m_c \, x_c \le M,\ \ L_c \le x_c \le \alpha A
```

| Prioritas user | Bobot w\_c per m² |
| --- | --- |
| Laba total | Laba harapan selama horizon perencanaan |
| Cepat balik modal | Laba siklus pertama per m² dibagi lama siklus pertama dalam minggu (tanpa minggu patokan) |
| Risiko rendah | Laba P50 dikurangi λ × (P50 − P10), λ = 1 |

Keterangan: A luas tanam efektif, M modal user, m\_c modal awal per m², L\_c luas bedengan yang dikunci user, α porsi maksimum satu komoditas (default 0,4; risiko rendah 0,25). Hasil LP dibulatkan ke bedengan utuh dengan cara greedy, bedengan terkunci lebih dulu.

Bila modal tidak cukup untuk seluruh lahan, sisa lahan ditandai belum ditanami dan chatbot menjelaskan berapa modal tambahan yang dibutuhkan.

### 4. Jadwal tanam

- Satu siklus = umur panen + 7 hari olah ulang bedengan.
- Setiap komoditas ditanam dalam 2 gelombang, gelombang kedua 1 minggu setelah yang pertama.
- Komoditas panen berulang (cabai, tomat, terung, mentimun, buncis, kacang panjang) punya jendela panen, bukan satu tanggal.
- Kapasitas lahan dihitung per minggu. Bedengan berstatus selain aktif tidak dijadwalkan pada minggu itu, dan penanaman yang bentrok digeser ke minggu tersedia berikutnya.
- Horizon default 52 minggu, sama untuk seluruh skenario.

### 5. Keuangan

| Model | Siapa menanggung biaya | Pendapatan pemilik |
| --- | --- | --- |
| Kelola sendiri | Pemilik: saprodi, upah harian, alat | Seluruh hasil penjualan |
| Bagi hasil | Pemilik: saprodi. Penggarap: tenaga kerja | Hasil bersih × porsi pemilik (default 50%, bisa diubah) |
| Sewakan | Penyewa | Harga sewa per ha per tahun (diisi user) |

Keluaran: RAB modal awal, arus kas mingguan, laba horizon, minggu balik modal, rasio penerimaan terhadap biaya. Biaya produksi dan harga jual berasal dari tabel komoditas dan bisa ditimpa user. Biaya dan harga bersumber BPS SOUH 2018 dikalikan indeks BPS 2018=100 (IB untuk biaya, IT untuk harga) dari `data/penyesuaian_2018.json`; selama indeks belum diisi, komoditas itu tetap bisa dipilih dengan peringatan.

### 6. Risiko dengan Monte Carlo

Setiap skenario dijalankan 500 kali. Pada setiap putaran, faktor tidak pasti diundi:

| Faktor | Sebaran awal | Catatan |
| --- | --- | --- |
| Hasil panen | Segitiga 0,6 / 1,0 / 1,2 × produktivitas | Per komoditas per siklus |
| Harga jual | Lognormal, simpangan per kelas volatilitas | Cabai, bawang merah, tomat masuk kelas tinggi |
| Kejadian | Peluang per bulan per jenis | Musim hujan November sampai Maret menaikkan peluang banjir dan penyakit |

Keluaran: laba P10, P50, P90; peluang modal kembali dalam horizon; minggu balik modal P50 dengan rentang P10 sampai P90 (contoh: "biasanya minggu ke-20, rentang ke-17 sampai ke-26; peluang 78% dalam 52 minggu"). Bila persentil belum balik modal dalam horizon, tampil "lebih dari 52 minggu". Tidak memakai minggu patokan tetap, karena komoditas yang panen pertamanya setelah patokan selalu bernilai 0%; kelas risiko per komoditas (rendah, sedang, tinggi). Semua sebaran awal adalah asumsi yang ditandai di laporan dan wajib dikalibrasi.

### 7. Kejadian dan pemulihan

Kejadian yang dimasukkan user mengubah penanaman di bedengan terdampak sesuai tingkat kerusakan. Sistem lalu menawarkan pilihan:

1. Tanam ulang komoditas yang sama.
2. Ganti dengan komoditas yang panen ≤ 35 hari.
3. Istirahatkan bedengan sampai siklus berikutnya.

Setiap pilihan dihitung dampaknya terhadap laba dan minggu balik modal sebelum user memilih.

## Chatbot

Chatbot adalah cara utama user mengubah simulasi, tetapi tidak pernah menghitung sendiri. Setiap angka dalam jawabannya berasal dari hasil tool.

### Empat kemampuan

| Kemampuan | Contoh permintaan | Sumber jawaban |
| --- | --- | --- |
| Ubah dan bandingkan skenario | Ganti tomat di baris 3 sampai 5 dengan cabai | Tool simulasi |
| Tanya-jawab budidaya | Kenapa daun pakcoy saya berlubang? | Basis pengetahuan juknis, dengan rujukan |
| Panduan kerja harian | Minggu ini saya harus ngapain? | Jadwal skenario aktif |
| Bantu input lahan | Bagaimana cara menandai lahan yang tertutup pohon? | Panduan aplikasi |

### Daftar tool

| Tool | Masukan | Hasil |
| --- | --- | --- |
| pilih\_bedengan | kriteria: ID, rentang baris, komoditas, dekat objek, terpilih di 3D | daftar ID bedengan, disorot di 3D |
| ganti\_komoditas | ID bedengan, komoditas, minggu mulai, mode siklus\_berikut atau bongkar | skenario baru + selisih angka |
| atur\_status\_bedengan | ID bedengan, status, minggu dari, minggu sampai, alasan | skenario baru + selisih angka |
| ubah\_parameter | modal, prioritas, model pengelolaan, porsi bagi hasil, harga sewa, harga jual per komoditas | skenario baru + selisih angka |
| suntik\_kejadian | jenis, ID bedengan, minggu, tingkat kerusakan | kerugian + pilihan pemulihan |
| pilih\_pemulihan | ID kejadian, pilihan | skenario baru + selisih angka |
| optimasi\_ulang | pertahankan\_kunci (ya/tidak) | skenario baru + selisih angka |
| bandingkan\_skenario | dua ID skenario | tabel selisih |
| jelaskan\_angka | nama angka di layar | rumus dan sumber datanya |
| kesesuaian\_komoditas | komoditas | skor + faktor pembatas |
| rekomendasi\_komoditas | kecuali (daftar), jumlah | komoditas yang lolos kesesuaian, urut menurut prioritas skenario, dengan skor dan laba per 100 m² |
| jadwal\_minggu | nomor minggu | daftar pekerjaan per bedengan |
| cari\_pengetahuan | pertanyaan | potongan juknis + rujukan |

### Aturan perilaku

1. **Angka hanya dari tool.** Bila tool belum dipanggil, chatbot tidak menyebut angka.
2. **Tanya bila ambigu.** Contoh: ganti jadi sayur yang laku. Chatbot menawarkan 2 sampai 3 pilihan dengan alasannya, tidak menebak.
3. **Peringatkan, jangan diam-diam menolak.** Komoditas dengan skor rendah tetap bisa dipaksa user. Chatbot menjelaskan faktor pembatasnya sebelum menjalankan.
4. **Konfirmasi perubahan besar.** Perubahan yang menyentuh lebih dari 30% bedengan atau mengubah model pengelolaan ditampilkan dulu sebagai ringkasan, lalu dijalankan setelah user setuju.
5. **Sorot sebelum ubah.** Bedengan target disorot di 3D sebelum perubahan dijalankan.
6. **Jawaban budidaya wajib bersumber.** Bila basis pengetahuan tidak punya jawaban, chatbot mengatakan tidak tahu dan menyarankan bertanya ke penyuluh pertanian setempat.
7. **Bukan nasihat keuangan.** Laporan dan jawaban tentang modal menyebut bahwa angka adalah simulasi berdasarkan data publik.
8. **Bahasa sederhana.** Hindari istilah teknis. Bila perlu, jelaskan dalam satu kalimat (contoh: HST artinya hari setelah tanam).
9. **Pertanyaan bukan perintah.** Pertanyaan dan permintaan daftar dijawab dengan tool baca. Bila model memanggil tool pengubah untuk pesan berbentuk pertanyaan, hasilnya selalu ditahan sebagai konfirmasi.
10. **Riwayat membawa status.** Riwayat yang dikirim ke model mencatat tool yang dipanggil dan status konfirmasi (disetujui, dibatalkan, atau ditinggalkan), supaya perubahan yang dibatalkan tidak dijalankan lagi.

### Format jawaban setelah perubahan

Satu kalimat apa yang berubah, lalu maksimal 3 angka yang paling terdampak dengan arahnya, lalu satu kalimat alasan. Contoh:

> Selada di baris 3 sampai 5 sudah diganti cabai mulai siklus berikutnya. Modal awal naik Rp3,2 juta, panen pertama mundur dari minggu ke-8 ke minggu ke-14, laba P50 naik Rp6,1 juta. Cabai lebih lama panen tetapi harganya lebih tinggi.

Angka dalam contoh hanya ilustrasi format.

### Konteks yang dikirim ke model setiap giliran

- Ringkasan lahan: luas, ketinggian, kemiringan, temuan foto.
- Skenario aktif: alokasi per komoditas, angka ringkasan, minggu yang sedang dilihat.
- Bedengan terpilih di 3D (ID dan komoditasnya).
- 10 pesan terakhir. Pesan lebih lama diringkas.

### Basis pengetahuan

Petunjuk teknis budidaya dari Kementan dan Balitbangtan untuk 25 komoditas, dipotong per bagian (persiapan, tanam, pemupukan, hama penyakit, panen) dan diindeks untuk pencarian vektor. Setiap potongan menyimpan judul dokumen dan tautannya.

## Layar utama dan visualisasi 3D

Layar utama dibagi dua: simulasi di kiri (sekitar 62% lebar), chatbot di kanan (400 px). Di layar < 900 px, chatbot menjadi lembar bawah yang bisa ditarik ke atas di atas simulasi.

### Susunan layar utama (desktop)

| Area | Posisi | Isi |
| --- | --- | --- |
| Bilah atas | Atas, penuh | Nama lahan, pemilih skenario, tombol Bandingkan, Ekspor, Simpan |
| Strip ringkasan | Atas panel kiri | Modal awal, panen pertama, laba P50 (P10 sampai P90), minggu balik modal, kelas risiko |
| Scene 3D | Tengah panel kiri | Lahan, bedengan, tanaman, objek dari foto |
| Kontrol scene | Di dalam scene, sudut kiri atas | Realistis / Data, Perspektif / Dekat / Atas |
| Kontrol waktu | Bawah scene | Minggu sebelumnya, slider minggu 0 sampai 52, minggu berikutnya, tanggal |
| Panel detail | Kanan scene, muncul saat ada pilihan | Bedengan atau temuan foto yang dipilih, dengan aksi ganti komoditas dan ubah status |
| Laci bawah | Bawah panel kiri, bisa dibuka | Jadwal (Gantt), Arus kas, RAB, Kesesuaian |
| Chat | Panel kanan | Riwayat, tombol saran, kolom ketik |

### Aturan scene 3D

- **Tidak ada animasi.** Scene berubah hanya saat user menggeser slider atau menekan minggu sebelumnya dan berikutnya. Tidak ada transisi kamera, tidak ada tombol putar otomatis, tidak ada angka yang bergulir.
- **Tampilan Realistis.** Langit fisik, bayangan matahari, mulsa, tekstur tanah dan rumput, tanaman per helai daun. Warna di dalam scene adalah gambar dunia nyata dan tidak termasuk palet UI.
- **Tampilan Data.** Bedengan netral. Satu komoditas yang dipilih di legenda disorot dengan warna aksen. Bedengan terpilih memakai aksen paling gelap. Bedengan bermasalah memakai pola arsir netral, bukan warna tambahan. Dengan cara ini 25 komoditas tetap bisa dibaca tanpa melanggar batas 2 warna.
- **Tanaman.** Ukuran mengikuti umur: 15% saat tanam, 100% saat panen. Tanaman hilang setelah panen sampai siklus berikutnya.
- **Label.** Jarak jauh: nama blok. Jarak dekat: nomor baris di ujung baris. Saat dipilih: label lengkap di panel detail, bukan teks melayang di scene.
- **Pemilihan.** Klik satu bedengan, shift+klik untuk banyak, tarik kotak di tampilan Atas.

### Anggaran performa

| Perangkat | Target | Bila tidak tercapai |
| --- | --- | --- |
| Laptop dengan GPU terintegrasi | Realistis ≥ 30 fps untuk lahan 0,5 ha | Turunkan resolusi bayangan, lalu pindah ke Data |
| HP kelas menengah | Data ≥ 30 fps untuk lahan 0,5 ha | Satu blok per bedengan, tanpa tanaman per helai |
| Lahan > 1 ha | Tanaman per bedengan sebagai satu blok tumbuh | Tanaman per helai hanya saat zoom dekat |

Scene hanya digambar ulang saat ada perubahan (kamera, slider, pilihan, skenario). Tidak ada loop render terus-menerus saat diam.

## Desain UI anti-slop

Antarmuka memakai 1 jenis huruf, 2 ketebalan, 4 ukuran, 2 warna dengan masing-masing 3 shade, dan tanpa garis pemisah. Aturan ini berlaku untuk seluruh UI. Gambar dunia nyata di dalam scene 3D Realistis tidak termasuk.

### Larangan

1. Tidak memakai Inter, Instrument Serif, Geist, atau huruf monospace.
2. Tidak memakai tanda pisah panjang (em dash) di teks UI.
3. Tidak ada pill: tidak ada tombol, tag, atau label berbentuk kapsul.
4. Tidak ada border di mana-mana. Area dipisahkan dengan jarak dan warna latar.
5. Tidak ada animasi atau transisi.
6. Tidak ada ilustrasi atau line art yang rumit.
7. Tidak ada teks kecil di bawah komponen (helper text, caption, keterangan mini).
8. Hanya ketebalan Regular dan Bold.
9. Maksimal 4 ukuran huruf.
10. Maksimal 2 warna dan 3 shade per warna.
11. Tidak ada divider (garis horizontal atau vertikal pemisah).

### Token

| Token | Nilai | Dipakai untuk |
| --- | --- | --- |
| Huruf | Plus Jakarta Sans, cadangan system-ui, sans-serif | Semua teks |
| Ketebalan | 400, 700 | Teks biasa, judul dan angka penting |
| size-1 | 14 px / 20 | Label di atas field, isi tabel padat |
| size-2 | 16 px / 24 | Teks utama, chat, tombol |
| size-3 | 20 px / 28 | Judul bagian, nama lahan |
| size-4 | 28 px / 34 | Angka di strip ringkasan |
| neutral-900 | #1C211E | Teks utama |
| neutral-500 | #6A716C | Teks sekunder, ikon |
| neutral-100 | #EEEFEA | Latar panel, field, baris tabel genap, hover |
| green-700 | #2F6B3A | Tombol utama, sorotan, fokus, bedengan terpilih |
| green-500 | #6E9F6A | Komoditas yang disorot di tampilan Data, garis grafik |
| green-100 | #E2EDDF | Latar sorotan, pita P10 sampai P90 di grafik |
| Kanvas | #FFFFFF | Latar halaman (kanvas, tidak dihitung sebagai shade) |
| Jarak | 4, 8, 16, 24, 32, 48 px | Semua spasi |
| Sudut | 6 px | Tombol, field, panel. Tidak pernah setengah tinggi elemen |

### Pola komponen

- **Tombol utama:** latar green-700, teks putih Bold size-2, sudut 6 px, tinggi 44 px.
- **Tombol sekunder:** latar neutral-100, teks neutral-900.
- **Pilihan beberapa opsi (Realistis / Data):** tombol sekunder berjajar dengan jarak 4 px. Yang aktif berlatar green-700. Bukan segmented pill.
- **Field:** latar neutral-100, tanpa border. Label size-1 di atas field. Fokus: outline 2 px green-700.
- **Pesan kesalahan:** satu area di atas formulir, size-2, teks neutral-900 Bold. Tidak di bawah field.
- **Status dan kelas risiko:** teks biasa, contoh Risiko tinggi dalam Bold. Tidak ada badge atau warna merah.
- **Angka negatif:** tanda minus dan kata rugi. Tidak memakai warna merah.
- **Tabel:** tanpa garis. Baris genap berlatar neutral-100. Angka rata kanan.
- **Grafik:** satu garis green-700 untuk skenario aktif, neutral-500 untuk pembanding, pita green-100 untuk rentang. Tanpa gridline. Label langsung di ujung garis, bukan legenda terpisah.
- **Chat:** pesan user berlatar neutral-100, pesan chatbot tanpa latar. Tombol saran adalah tombol sekunder biasa.
- **Ikon:** satu set sederhana, maksimal 8 ikon (kirim, tutup, sebelumnya, berikutnya, kamera, lokasi, unduh, bagikan). Setiap ikon punya label teks atau aria-label.

### Penulisan

- Bahasa Indonesia sederhana, kalimat biasa, bukan huruf kapital semua.
- Angka memakai format Indonesia: Rp24,5 juta, 0,49 ha, 4.865 m².
- Tidak ada tanda pisah panjang. Pakai titik atau koma.

### Pemeriksaan sebelum merge

- [ ] Tidak ada nilai warna di luar 6 token dan putih.
- [ ] Tidak ada font-weight selain 400 dan 700.
- [ ] Tidak ada font-size selain 14, 16, 20, 28.
- [ ] Tidak ada properti border kecuali outline fokus.
- [ ] Tidak ada transition, animation, atau keyframes.
- [ ] Tidak ada border-radius ≥ setengah tinggi elemen.
- [ ] Tidak ada elemen hr atau garis pemisah.
- [ ] Tidak ada teks di bawah komponen input.

## Data, model data, dan API

Parameter 25 komoditas ada di sheet [Parameter Komoditas Jawa Barat](https://claude.ai/artifact/2AxY2hFfxY4Pk8SvZnSex9). Produktivitas bersumber dari statistik resmi 2024. Biaya produksi dan harga petani masih kosong dan harus diisi dari publikasi BPS sebelum demo.

### Sumber data

| Data | Sumber | Cara akses | Catatan |
| --- | --- | --- | --- |
| Batas lahan | Input user di Google Maps | Klik titik, GeoJSON | Citra Google hanya untuk tampilan, tidak dianalisis AI |
| Elevasi | Open-Meteo Elevation API (DEM 90 m) | API, tanpa kunci | Gratis untuk non-komersial |
| Iklim | Open-Meteo Historical Weather API | API, tanpa kunci | Diringkas jadi normal bulanan 10 tahun |
| Tanah | SoilGrids 250 m | Raster diunduh sekali lewat WCS untuk Jawa Barat | REST API SoilGrids sedang dihentikan sementara |
| Vegetasi | Sentinel-2 lewat Copernicus Data Space | API dengan akun gratis | P2 |
| Komoditas | Sheet parameter (ATAP Kementan 2024, BPS, juknis) | Diimpor ke tabel komoditas | Kolom status data per baris |
| Biaya produksi | BPS SOUH 2018 Jawa Barat | Manual dari PDF | Belum diisi |
| Harga petani | BPS Statistik Harga Produsen Perdesaan Jawa Barat | Manual dari PDF | Belum diisi |
| Pengetahuan budidaya | Juknis Kementan dan Balitbangtan | PDF, dipotong dan diindeks | Untuk tanya-jawab chatbot |

### Tabel utama (PostgreSQL + PostGIS)

| Tabel | Kolom penting |
| --- | --- |
| users | id, google\_sub, nama, email, dibuat |
| lahan | id, user\_id atau session\_id, nama, geom (Polygon 4326), luas\_m2, dibuat |
| lingkungan | lahan\_id, heightmap (json), lereng\_rata, lereng\_maks, iklim\_bulanan (json), tanah (json), dihitung |
| foto | id, lahan\_id, url, lat, lon, arah, diambil, di\_dalam\_lahan |
| temuan | id, foto\_id, jenis, geom, atribut (json), keyakinan, dikonfirmasi |
| komoditas | id, nama, kelompok, template, umur\_hari, jarak\_cm, tinggi\_min, tinggi\_max, produktivitas\_t\_ha, biaya\_ha, harga\_kg, kurva\_kesesuaian (json), keluarga, panen\_berulang, sumber, status\_data |
| skenario | id, lahan\_id, induk\_id, nama, parameter (json), dibuat |
| bedengan | id, skenario\_id, kode (B07-2), template, geom, luas\_m2, dikunci |
| penanaman | id, bedengan\_id, komoditas\_id, minggu\_tanam, minggu\_panen, gelombang, status |
| status\_bedengan | id, bedengan\_id, status, dari\_minggu, sampai\_minggu, alasan |
| kejadian | id, skenario\_id, jenis, bedengan\_ids, minggu, kerusakan\_pct, pemulihan |
| hasil | skenario\_id, ringkasan (json), arus\_kas (json), monte\_carlo (json), dihitung |
| pesan | id, lahan\_id, peran, isi, tool\_calls (json), dibuat |

### Keluaran vision AI per foto

```json
{
  "tutupan": "alang-alang",
  "tinggi_vegetasi_cm": 60,
  "objek": [
    {"jenis": "pohon", "jumlah": 3, "arah_relatif": "kanan", "jarak_m": 15}
  ],
  "genangan": false,
  "kemiringan": "landai",
  "warna_tanah": "coklat gelap",
  "keyakinan": 0.74
}
```

Nilai yang diizinkan: tutupan (tanah terbuka, rumput, alang-alang, semak, bekas sawah, kebun), kemiringan (datar, landai, sedang, curam), jenis objek (pohon, bangunan, batu, saluran air, genangan, sumur).

### Scene spec yang dikirim ke frontend

```json
{
  "lahan": {"batas": [[107.0001, -6.7601]], "luas_m2": 4865, "asal": [107.0004, -6.7604]},
  "terrain": {"grid_m": 5, "lebar": 18, "tinggi": 17, "elevasi": [1102.4]},
  "tutupan_awal": "alang-alang",
  "tekstur_tanah": "https://storage/lahan/123/tanah.jpg",
  "objek": [{"jenis": "pohon", "pos": [24, 34], "tinggi_m": 9}],
  "zona": [{"jenis": "genangan", "pusat": [-18, -21], "r": 7}],
  "bedengan": [{"kode": "B07-2", "template": "bedengan_mulsa", "x0": -30.1, "x1": -16.2, "y": 33.5, "lebar": 1.1}],
  "penanaman": [{"kode": "B07-2", "komoditas": "pakcoy", "tanam": 2, "panen": 7}],
  "status": [{"kode": "B03-1", "status": "tidak_bisa_dipakai", "dari": 6, "sampai": 9}],
  "horizon_minggu": 52
}
```

Koordinat x dan y dalam meter lokal terhadap titik asal (centroid lahan), x ke timur, y ke utara.

### API backend

| Metode | Path | Fungsi |
| --- | --- | --- |
| POST | /lahan | Simpan polygon, kembalikan luas dan validasi |
| POST | /lahan/{id}/lingkungan | Jalankan pengayaan data |
| POST | /lahan/{id}/foto | Unggah foto dan metadata EXIF |
| POST | /foto/{id}/analisis | Jalankan vision AI |
| PATCH | /temuan/{id} | Konfirmasi, geser, atau hapus temuan |
| POST | /lahan/{id}/skenario | Buat skenario dari preferensi |
| POST | /skenario/{id}/aksi | Jalankan satu tool simulasi, kembalikan skenario baru dan selisih |
| GET | /skenario/{id}/scene | Scene spec |
| GET | /skenario/{id}/hasil | Ringkasan, arus kas, Monte Carlo |
| GET | /skenario/bandingkan?a=&b= | Tabel selisih |
| POST | /lahan/{id}/chat | Satu giliran chat, streaming |
| GET, POST | /skenario/{id}/ekspor.pdf | Laporan PDF. POST menerima `gambar_3d` (data URL PNG atau JPEG dari kanvas 3D, maks 4096 px per sisi) |
| GET | /skenario/{id}/jadwal.ics | Kalender |
| POST | /skenario/{id}/bagikan | Buat link baca-saja |

## Arsitektur dan kebutuhan non-fungsional

Aplikasi web Next.js memanggil satu backend FastAPI di Cloud Run. Backend memegang mesin simulasi, memanggil Gemini lewat Vertex AI, dan menyimpan data di Cloud SQL (PostgreSQL + PostGIS). Kunci API pihak ketiga hanya ada di backend, kecuali kunci Maps yang dibatasi per domain.

&#91;embedded content: arsitektur · browser, backend, layanan Google Cloud dan data luar\]

Orkestrator chat meneruskan pemanggilan tool dari Gemini ke mesin simulasi, lalu mengembalikan hasil hitungan ke Gemini untuk dijelaskan.

### Stack

| Lapisan | Pilihan |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript, PWA |
| Peta | Google Maps JavaScript API, polygon dibuat sendiri dari event klik (Drawing Library sudah dihapus Google) |
| 3D | three.js lewat React Three Fiber v9 dan drei |
| Backend | Python 3.12, FastAPI, Uvicorn, Pydantic v2 |
| Optimasi dan statistik | SciPy (HiGHS), NumPy |
| Geometri | Shapely, pyproj, rasterio (SoilGrids) |
| Database | Cloud SQL PostgreSQL 15 + PostGIS + pgvector |
| File | Cloud Storage (foto, tekstur, PDF) |
| AI | Gemini lewat Vertex AI: vision, function calling, output JSON. Embedding untuk basis pengetahuan |
| PDF | Digambar di backend dengan fpdf2 (Python murni) dan font Plus Jakarta Sans (OFL). Bukan dari HTML: WeasyPrint butuh pustaka Pango/GTK di image Cloud Run, Chrome headless terlalu berat |
| Login | Google Sign-In |
| Hosting | Cloud Run untuk frontend dan backend |

### Kebutuhan non-fungsional

| Aspek | Kebutuhan |
| --- | --- |
| Kecepatan | Simulasi ulang < 3 detik, Monte Carlo 500 putaran < 5 detik, pengayaan data < 15 detik, analisis foto < 10 detik per foto |
| Ketersediaan demo | Satu lahan contoh lengkap disimpan sebagai cadangan yang bisa dimuat tanpa memanggil API luar |
| Biaya | Hasil API luar di-cache per lahan. Panggilan Gemini dibatasi 60 per lahan per jam |
| Keamanan | Kunci API di Secret Manager. Kunci Maps dibatasi HTTP referrer. Link berbagi memakai token acak, baca-saja |
| Privasi | Lokasi dan foto milik user. User bisa menghapus lahan beserta foto. Foto tidak dipakai untuk melatih model |
| Aksesibilitas | Kontras teks memenuhi WCAG AA. Semua kontrol bisa dipakai dengan keyboard. Target sentuh 44 px |
| Bahasa dan format | Bahasa Indonesia, format angka dan tanggal id-ID, zona waktu Asia/Jakarta |
| Keterlacakan | Setiap angka di hasil menyimpan rumus dan sumber datanya untuk tool jelaskan\_angka |

### Batasan pihak ketiga yang mengikat

- Drawing Library di Maps JavaScript API sudah tidak tersedia sejak versi Mei 2026. Polygon dibuat dari event klik dan kelas Polygon yang bisa diedit.
- Kebijakan Map Tiles API melarang citra Google dipakai untuk analisis gambar, interpretasi mesin, atau deteksi objek. Analisis satelit memakai Sentinel-2.
- Google Maps Platform memberi kuota gratis bulanan per SKU (10.000 untuk Essentials), perlu akun billing.
- Open-Meteo gratis tanpa kunci untuk penggunaan non-komersial. Penggunaan komersial butuh paket berbayar.
- REST API SoilGrids sedang dihentikan sementara. Data diambil lewat WCS dan disimpan di server.

## Rencana kerja dan skrip demo

Seluruh alur P0 harus berjalan dari ujung ke ujung pada 6 Desember. 7 Desember hanya untuk merapikan, mengisi cadangan, dan gladi.

&#91;embedded content: rencana kerja 3 jalur, 2 sampai 8 Desember 2026\]

Ketiga jalur bekerja paralel sejak 3 Desember dan bertemu di skema scene spec dan API yang sudah ditetapkan di PRD ini.

### Pembagian peran

| Peran | Tanggung jawab | Modul |
| --- | --- | --- |
| Frontend dan 3D | Peta dan polygon, kamera dan foto, layar utama, scene 3D, panel chat, tabel dan grafik | M1, M2 (UI), M7, M8 |
| Backend dan AI | FastAPI, database, Cloud Run, pengayaan data, vision AI, chatbot dan tool, PDF, link berbagi, login | M2 (analisis), M3, M6, M9, M10 |
| Simulasi dan data | Tabel komoditas, kesesuaian, tata letak, LP, jadwal, keuangan, Monte Carlo, kejadian, uji angka | M4, M5 |

### Skrip demo 5 menit

1. **Masalah (30 detik).** Satu kalimat tentang pemilik lahan tidur dan satu data pendukung.
2. **Input lahan (45 detik).** Cari desa, ketuk 5 titik di peta satelit, luas muncul.
3. **Foto (45 detik).** Unggah 4 foto. AI menemukan alang-alang, 3 pohon, dan genangan. Geser satu pohon untuk menunjukkan konfirmasi.
4. **Simulasi (60 detik).** Layar utama terbuka. Geser slider dari minggu 0 ke minggu 12: alang-alang dibersihkan, bedengan muncul, tanaman tumbuh. Tunjukkan strip ringkasan dan rentang laba.
5. **Chat 1 (30 detik).** Ketik: modal saya cuma 20 juta. Alokasi menyusut, sisa lahan ditandai belum ditanami.
6. **Chat 2 (30 detik).** Ketik: ganti [komoditas di baris 3 sampai 5 pada skenario demo] dengan cabai. Komoditas asal dipilih setelah lahan demo ditetapkan dan harus komoditas yang datanya lengkap. Bedengan disorot, peringatan kesesuaian muncul bila skor cabai rendah, angka berubah.
7. **Chat 3 (30 detik).** Ketik: lahan kebanjiran minggu 6 di baris 1 sampai 4. Kerugian dan 3 pilihan pemulihan muncul.
8. **Bandingkan dan ekspor (30 detik).** Bandingkan skenario awal dan terakhir, unduh PDF.

### Gladi

- [ ] Skrip demo dijalankan 3 kali berturut-turut tanpa error.
- [ ] Diuji di laptop tanpa GPU khusus dan di satu HP Android kelas menengah.
- [ ] Lahan cadangan bisa dimuat tanpa internet.
- [ ] Semua angka di layar demo dicek ke sheet parameter.

## Risiko dan pertanyaan terbuka

Risiko terbesar adalah data biaya dan harga yang belum lengkap: tanpa itu, angka laba dan balik modal belum bisa dipercaya.

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| Biaya produksi dan harga petani belum terisi | Laba dan balik modal salah | Isi dari BPS sebelum 6 Desember. Tandai komoditas tanpa data sebagai tidak bisa dipilih |
| Parameter agronomi bertanda acuan umum belum terverifikasi | Jadwal dan kesesuaian keliru | Verifikasi 10 komoditas yang dipakai di demo lebih dulu |
| Sebaran Monte Carlo masih asumsi | Rentang risiko menyesatkan | Tampilkan label asumsi di laporan dan jelaskan saat demo |
| Vision AI salah membaca foto | Zona terlarang keliru | Konfirmasi user wajib untuk temuan berposisi |
| Scene 3D berat di laptop juri | Demo tersendat | Tampilan Data sebagai cadangan, uji di laptop tanpa GPU khusus |
| Internet di lokasi demo lambat | API luar gagal | Lahan contoh cadangan yang tersimpan lengkap |
| Chatbot menjalankan perintah yang salah | Skenario berubah tanpa sengaja | Sorot sebelum ubah, konfirmasi perubahan besar, setiap perubahan bisa dibatalkan |
| Tim 3 orang, waktu 6 hari | Fitur P1 tidak selesai | Kunci P0 dulu, P1 hanya setelah alur demo berjalan utuh |

### Pertanyaan terbuka

- [ ] Nama produk: sudah diputuskan Growcast.
- [ ] Data pendukung kebutuhan (luas lahan tidur di Jawa Barat, jumlah pemilik lahan yang tidak menggarap) dan sumbernya untuk bagian Problem.
- [ ] Model Gemini yang dipakai: konfirmasi bahwa Google Cloud berarti Gemini lewat Vertex AI.
- [ ] Harga sewa lahan default per ha per tahun di Jawa Barat, atau selalu diisi user.
- [ ] Porsi bagi hasil default: 50:50 atau aturan lain yang umum di lokasi target.
- [ ] Produktivitas pakcoy, selada, dan jahe yang tidak ada di statistik resmi: pakai rentang literatur atau keluarkan dari demo.
- [ ] Apakah putih sebagai kanvas halaman diterima sebagai di luar batas 3 shade.
- [ ] Lokasi lahan contoh untuk demo.

### Sumber

- [Statistik Hortikultura (ATAP) 2024, Kementan](https://hortikultura.pertanian.go.id/wp-content/uploads/2025/08/buku_ATAP_2024.pdf)
- [Deprecations, Google Maps Platform](https://developers.google.com/maps/deprecations?hl=id)
- [Map Tiles API Policies](https://developers.google.com/maps/documentation/tile/policies?authuser=1)
- [Pricing categories, Google Maps Platform](https://developers.google.com/maps/billing-and-pricing/pricing-categories)
- [SoilGrids, ISRIC](https://docs.isric.org/globaldata/soilgrids/)
- [Open-Meteo Elevation API](https://open-meteo.com/en/docs/elevation-api)
- [React Three Fiber installation](https://r3f.docs.pmnd.rs/getting-started/installation)
- [Recocrop (model ecocrop)](https://cran.r-project.org/web/packages/Recocrop/refman/Recocrop.html)
