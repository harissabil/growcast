"""Tahap 1: kesesuaian lahan per komoditas (FR-401, FR-402).

Setiap faktor memakai kurva trapesium (min, opt bawah, opt atas, maks).
Suhu dan hujan dinilai per bulan selama musim tanam dan diambil nilai terendah;
ambang hujan ECOCROP (tahunan) dibagi (durasi bulan + 1), mengikuti paket Recocrop.
Skor = minimum nilai semua faktor yang datanya tersedia (hukum minimum Liebig).
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel

from app.models.sim import Komoditas, Kurva, Lingkungan

AMBANG = 0.4

NAMA_FAKTOR = {
    "suhu": "suhu rata-rata",
    "hujan": "curah hujan bulanan",
    "hujan_tahunan": "curah hujan bulanan selama musim tanam (ambang ECOCROP tahunan dibagi durasi + 1)",
    "tinggi": "ketinggian",
    "ph": "pH tanah",
    "lereng": "kemiringan",
    "drainase": "drainase",
    "cahaya": "cahaya",
}

SUMBER_FAKTOR = {
    "suhu": "Open-Meteo, normal 10 tahun",
    "hujan": "Open-Meteo, normal 10 tahun",
    "hujan_tahunan": "Open-Meteo, normal 10 tahun; metode Recocrop (Hijmans)",
    "tinggi": "Open-Meteo Elevation, rata-rata lahan",
    "ph": "SoilGrids 0 sampai 30 cm",
    "lereng": "heightmap lahan",
    "drainase": "tekstur tanah SoilGrids dan temuan genangan",
    "cahaya": "temuan naungan dari foto",
}


class HasilKesesuaian(BaseModel):
    komoditas: str
    skor: float | None
    faktor_pembatas: str | None
    nilai_faktor: dict[str, float]
    nilai_lahan: dict[str, float]
    faktor_tidak_tersedia: list[str]
    lolos: bool
    dipaksa: bool = False


def trapesium(x: np.ndarray, kurva: Kurva) -> np.ndarray:
    """Nilai 0 di luar [min, maks], 1 di antara optimum, linear di antaranya."""
    a, b, c, d = kurva
    x = np.asarray(x, dtype=float)
    naik = np.where(b > a, (x - a) / max(b - a, 1e-12), 1.0)
    turun = np.where(d > c, (d - x) / max(d - c, 1e-12), 1.0)
    y = np.minimum(np.minimum(naik, turun), 1.0)
    y = np.where((x < a) | (x > d), 0.0, y)
    return np.clip(y, 0.0, 1.0)


def durasi_hari(k: Komoditas) -> int:
    """Lama musim tanam: umur panen, ditambah jendela panen untuk panen berulang."""
    umur = k.umur_hari or 30
    if k.panen_berulang and k.jendela_panen_minggu:
        umur += k.jendela_panen_minggu * 7
    return umur


def bulan_musim(bulan_mulai: int, hari: int) -> list[int]:
    """Indeks bulan (0 = Januari) yang dilalui musim tanam."""
    n = max(1, int(np.ceil(hari / 30)))
    return [(bulan_mulai - 1 + i) % 12 for i in range(n)]


# Faktor yang dinilai per bulan selama musim tanam, lalu diambil nilai terendah (Recocrop).
FAKTOR_MUSIMAN = ("suhu", "hujan", "hujan_tahunan")


def kurva_hujan_bulanan(kurva_tahunan: Kurva, n_bulan: int) -> Kurva:
    """Ambang hujan ECOCROP tahunan dibagi (durasi dalam bulan + 1), sesuai Recocrop."""
    a, b, c, d = (v / (n_bulan + 1) for v in kurva_tahunan)
    return (a, b, c, d)


def deret_bulanan(lingkungan: Lingkungan, faktor: str) -> list[float] | None:
    if faktor == "suhu":
        return lingkungan.suhu_bulanan_c
    return lingkungan.hujan_bulanan_mm


def nilai_lahan(lingkungan: Lingkungan) -> dict[str, float]:
    """Nilai faktor yang tidak bergantung musim."""
    nilai: dict[str, float] = {"cahaya": lingkungan.cahaya}
    for kunci in ("tinggi", "ph", "drainase"):
        v = getattr(lingkungan, f"{kunci}_m" if kunci == "tinggi" else kunci)
        if v is not None:
            nilai[kunci] = float(v)
    if lingkungan.lereng_pct is not None:
        nilai["lereng"] = float(lingkungan.lereng_pct)
    return nilai


def hitung(
    komoditas: Komoditas,
    lingkungan: Lingkungan,
    bulan_mulai: int,
    dipaksa: bool = False,
) -> HasilKesesuaian:
    lahan = nilai_lahan(lingkungan)
    bulan = bulan_musim(bulan_mulai, durasi_hari(komoditas))
    nilai_faktor: dict[str, float] = {}
    tidak_ada: list[str] = []
    for faktor in NAMA_FAKTOR:
        kurva = komoditas.kurva.get(faktor)
        if faktor in FAKTOR_MUSIMAN:
            deret = deret_bulanan(lingkungan, faktor)
            if kurva is None or deret is None:
                if kurva is not None:
                    tidak_ada.append(faktor)
                continue
            if faktor == "hujan_tahunan":
                kurva = kurva_hujan_bulanan(kurva, len(bulan))
            nilai = np.array([deret[i] for i in bulan])
            skor_bulan = trapesium(nilai, kurva)
            j = int(np.argmin(skor_bulan))
            nilai_faktor[faktor] = round(float(skor_bulan[j]), 4)
            lahan[faktor] = float(nilai[j])  # nilai pada bulan paling membatasi
            continue
        if kurva is None or faktor not in lahan:
            if faktor != "cahaya" or kurva is not None:
                tidak_ada.append(faktor)
            continue
        nilai_faktor[faktor] = round(float(trapesium(np.array(lahan[faktor]), kurva)), 4)

    if not nilai_faktor:
        return HasilKesesuaian(
            komoditas=komoditas.id,
            skor=None,
            faktor_pembatas=None,
            nilai_faktor={},
            nilai_lahan=lahan,
            faktor_tidak_tersedia=tidak_ada,
            # Skor tidak diketahui bukan skor < 0,4. Komoditas tetap ikut optimasi,
            # dan UI menampilkan kesesuaiannya sebagai tidak tersedia.
            lolos=True,
            dipaksa=False,
        )
    pembatas = min(nilai_faktor, key=lambda k: nilai_faktor[k])
    skor = nilai_faktor[pembatas]
    return HasilKesesuaian(
        komoditas=komoditas.id,
        skor=skor,
        faktor_pembatas=pembatas,
        nilai_faktor=nilai_faktor,
        nilai_lahan=lahan,
        faktor_tidak_tersedia=tidak_ada,
        lolos=skor >= AMBANG or dipaksa,
        dipaksa=dipaksa and skor < AMBANG,
    )


def hitung_semua(
    daftar: list[Komoditas],
    lingkungan: Lingkungan,
    bulan_mulai: int,
    dipaksa: list[str] | None = None,
) -> dict[str, HasilKesesuaian]:
    paksa = set(dipaksa or [])
    return {k.id: hitung(k, lingkungan, bulan_mulai, k.id in paksa) for k in daftar}
