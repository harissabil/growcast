"""Model Pydantic untuk mesin simulasi.

Semua tahap di app/sim menerima dan mengembalikan model dari file ini.
Koordinat lokal dalam meter terhadap centroid lahan: x ke timur, y ke utara.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

Titik = tuple[float, float]


class Template(StrEnum):
    bedengan = "bedengan"
    bedengan_mulsa = "bedengan_mulsa"
    guludan = "guludan"
    baris = "baris"
    petak_sawah = "petak_sawah"


class StatusBedengan(StrEnum):
    aktif = "aktif"
    bera = "bera"
    tidak_bisa_dipakai = "tidak_bisa_dipakai"
    dikeluarkan = "dikeluarkan"


class Prioritas(StrEnum):
    laba_total = "laba_total"
    cepat_balik_modal = "cepat_balik_modal"
    risiko_rendah = "risiko_rendah"


class ModelPengelolaan(StrEnum):
    kelola_sendiri = "kelola_sendiri"
    bagi_hasil = "bagi_hasil"
    sewa = "sewa"


class Volatilitas(StrEnum):
    rendah = "rendah"
    sedang = "sedang"
    tinggi = "tinggi"


class JenisKejadian(StrEnum):
    banjir = "banjir"
    kekeringan = "kekeringan"
    hama = "hama"
    penyakit = "penyakit"
    harga_anjlok = "harga_anjlok"
    lain_lain = "lain_lain"


class Angka(BaseModel):
    """Angka yang tampil di UI, lengkap dengan rumus dan sumbernya (untuk jelaskan_angka)."""

    nama: str
    nilai: float | None
    satuan: str
    rumus: str
    sumber: list[str] = Field(default_factory=list)
    asumsi: bool = False


# ---------------------------------------------------------------- komoditas

Kurva = tuple[float, float, float, float]  # min, optimum bawah, optimum atas, maks


class Komoditas(BaseModel):
    id: str
    nama: str
    kelompok: str
    template: Template
    umur_hari: int | None = None
    jendela_panen_minggu: int | None = None
    panen_berulang: bool = False
    jarak_baris_cm: float | None = None  # angka pertama kolom jarak_cm ("55x45")
    jarak_tanam_cm: float | None = None  # angka kedua
    tinggi_min: float | None = None
    tinggi_max: float | None = None
    produktivitas_t_ha: float | None = None
    biaya_ha_total: float | None = None  # kolom biaya_ha sheet: biaya produksi per ha per siklus
    # Pemisahan biaya untuk model bagi hasil (pemilik menanggung saprodi). Opsional.
    biaya_saprodi_ha: float | None = None
    biaya_tenaga_ha: float | None = None
    harga_kg: float | None = None
    volatilitas: Volatilitas | None = None
    keluarga: str | None = None
    kurva: dict[str, Kurva] = Field(default_factory=dict)
    sumber: str = ""
    status_data: str = "Perlu verifikasi"
    peringatan_data: list[str] = Field(default_factory=list)  # ditampilkan bila komoditas dipakai
    # Catatan internal untuk tim data (asal angka, proksi, yang perlu dicek). Tidak pernah dikirim
    # ke web: dikecualikan dari serialisasi dan tidak ada di respons API.
    catatan_verifikasi: str = Field(default="", exclude=True)

    @property
    def biaya_ha(self) -> float | None:
        if self.biaya_ha_total is not None:
            return self.biaya_ha_total
        if self.biaya_saprodi_ha is None or self.biaya_tenaga_ha is None:
            return None
        return self.biaya_saprodi_ha + self.biaya_tenaga_ha

    @property
    def biaya_terpisah(self) -> bool:
        """Saprodi dan tenaga kerja tersedia terpisah (syarat model bagi hasil)."""
        return self.biaya_saprodi_ha is not None and self.biaya_tenaga_ha is not None

    @property
    def data_kurang(self) -> list[str]:
        """Nama data yang kosong sehingga komoditas belum bisa dipilih."""
        kurang = []
        if self.umur_hari is None:
            kurang.append("umur panen")
        if self.produktivitas_t_ha is None:
            kurang.append("produktivitas")
        if self.biaya_ha is None:
            kurang.append("biaya produksi")
        if self.harga_kg is None:
            kurang.append("harga jual")
        if self.panen_berulang and self.jendela_panen_minggu is None:
            kurang.append("jendela panen")
        return kurang

    @property
    def bisa_dipilih(self) -> bool:
        """Baris dengan biaya, harga, produktivitas, umur, atau jendela panen kosong tidak bisa dipilih."""
        return not self.data_kurang


# ---------------------------------------------------------------- lingkungan dan lahan


class Lingkungan(BaseModel):
    """Nilai faktor lahan. None berarti data belum tersedia."""

    suhu_bulanan_c: list[float] | None = None  # 12 nilai, Januari sampai Desember
    hujan_bulanan_mm: list[float] | None = None  # 12 nilai
    tinggi_m: float | None = None
    ph: float | None = None
    lereng_pct: float | None = None
    arah_lereng_deg: float | None = None  # arah turun, 0 = utara, searah jarum jam
    drainase: float | None = None  # 0 (buruk) sampai 1 (baik)
    cahaya: float = 1.0  # porsi cahaya penuh


class Zona(BaseModel):
    jenis: str
    pusat: Titik | None = None
    r: float | None = None
    batas: list[Titik] | None = None


class Bedengan(BaseModel):
    kode: str
    template: Template
    x0: float
    x1: float
    y: float  # garis tengah bedengan pada kerangka yang diputar
    lebar: float
    sudut_deg: float = 0.0  # rotasi kerangka bedengan terhadap barat-timur
    poligon: list[Titik]
    luas_m2: float
    dikunci: bool = False
    komoditas_kunci: str | None = None


class RentangStatus(BaseModel):
    kode: str
    status: StatusBedengan
    dari: int
    sampai: int
    alasan: str = ""


class Penanaman(BaseModel):
    kode: str
    komoditas: str
    tanam: int
    panen: int  # minggu panen pertama
    panen_akhir: int  # sama dengan panen bila tidak berulang
    selesai: int  # minggu terakhir siklus termasuk olah ulang
    gelombang: Literal[1, 2]
    siklus: int
    luas_m2: float
    rusak_pct: float = 0.0
    harga_faktor: float = 1.0


class Kejadian(BaseModel):
    id: str
    jenis: JenisKejadian
    kode: list[str] = Field(default_factory=list)
    komoditas: str | None = None
    minggu: int
    kerusakan_pct: float = Field(ge=0, le=100)
    pemulihan: str | None = None


class Parameter(BaseModel):
    modal: float | None = None
    prioritas: Prioritas = Prioritas.laba_total
    model: ModelPengelolaan = ModelPengelolaan.kelola_sendiri
    porsi_pemilik: float = Field(default=0.5, ge=0, le=1)
    harga_sewa_ha_tahun: float | None = None
    harga_override: dict[str, float] = Field(default_factory=dict)
    biaya_override: dict[str, float] = Field(default_factory=dict)  # biaya total per ha
    dipaksa: list[str] = Field(default_factory=list)  # komoditas skor < 0,4 yang dipaksa user
    horizon_minggu: int = Field(default=52, ge=4, le=52)
    minggu_tanam_awal: int = Field(default=2, ge=0)
    tanggal_mulai: date = date(2026, 12, 7)
