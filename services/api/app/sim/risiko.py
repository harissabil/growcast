"""Tahap 6: risiko dengan Monte Carlo 500 putaran (FR-408).

Seluruh sebaran di file ini adalah ASUMSI yang belum dikalibrasi dan wajib
ditandai sebagai asumsi di setiap keluaran.
Deterministik: generator numpy.random.default_rng(seed), seed dari ID skenario.
"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

import numpy as np
from pydantic import BaseModel

from app.models.sim import Komoditas, ModelPengelolaan, Parameter, Penanaman, Volatilitas
from app.sim.keuangan import Komponen, arus_kas_mingguan, biaya, harga, saprodi_lengkap

PUTARAN = 500
HASIL_SEGITIGA = (0.6, 1.0, 1.2)
# Simpangan baku log-harga per kelas volatilitas. ASUMSI.
SIGMA_HARGA: dict[Volatilitas, float] = {
    Volatilitas.rendah: 0.15,
    Volatilitas.sedang: 0.30,
    Volatilitas.tinggi: 0.50,
}
SIGMA_DEFAULT = SIGMA_HARGA[Volatilitas.sedang]
BULAN_HUJAN = {11, 12, 1, 2, 3}
# Peluang kejadian per bulan (musim hujan, musim kemarau) dan rentang kerusakan. ASUMSI.
PELUANG_KEJADIAN: dict[str, tuple[float, float]] = {
    "banjir": (0.06, 0.01),
    "penyakit": (0.08, 0.03),
    "hama": (0.04, 0.04),
    "kekeringan": (0.0, 0.03),
}
KERUSAKAN_KEJADIAN = (0.2, 0.6)

DAFTAR_ASUMSI = [
    "Hasil panen menyebar segitiga 0,6 / 1,0 / 1,2 x produktivitas.",
    "Harga jual lognormal dengan rata-rata tetap, simpangan log 0,15 / 0,30 / 0,50 "
    "untuk volatilitas rendah / sedang / tinggi.",
    "Peluang banjir per bulan 6% di musim hujan (November sampai Maret) dan 1% di luar itu; "
    "penyakit 8% dan 3%; hama 4%; kekeringan 3% di luar musim hujan.",
    "Kejadian merusak 20% sampai 60% penanaman yang panen di bulan itu.",
]


def seed_dari(skenario_id: str) -> int:
    return int(hashlib.sha256(skenario_id.encode()).hexdigest()[:16], 16)


class Risiko(BaseModel):
    model: ModelPengelolaan
    putaran: int
    seed: int
    tersedia: bool = True
    alasan_tidak_tersedia: str | None = None
    laba_p10: float | None
    laba_p50: float | None
    laba_p90: float | None
    peluang_balik_modal: float | None  # porsi putaran yang balik modal dalam horizon
    minggu_target: int  # = horizon
    # Minggu balik modal per persentil putaran. None: belum balik modal dalam horizon.
    balik_p10: int | None = None
    balik_p50: int | None = None
    balik_p90: int | None = None
    peluang_rugi: float | None
    kelas_risiko: str
    kelas_per_komoditas: dict[str, str]
    asumsi: list[str]


def minggu_balik(kum: np.ndarray) -> np.ndarray:
    """Minggu balik modal per putaran (inf bila tidak balik). Definisi sama dengan keuangan."""
    minggu = np.arange(kum.shape[1])
    minimum = kum.min(axis=1)
    posisi_min = kum.argmin(axis=1)
    pulih = (kum >= 0) & (minggu[None, :] >= posisi_min[:, None])
    ada = pulih.any(axis=1)
    pertama = pulih.argmax(axis=1).astype(float)
    tidak_pernah_rugi = (minimum >= 0) & (kum[:, -1] >= 0)
    return np.where(tidak_pernah_rugi, 0.0, np.where(ada & (minimum < 0), pertama, np.inf))


def persentil_balik(mb: np.ndarray) -> tuple[int | None, int | None, int | None]:
    """P10, P50, P90 minggu balik modal. Nilai sampel asli (tanpa interpolasi) supaya putaran
    yang tidak balik modal (inf) tidak menghasilkan NaN. inf menjadi None."""
    q = np.percentile(mb, [10, 50, 90], method="inverted_cdf")
    a, b, c = (None if not np.isfinite(v) else int(v) for v in q)
    return a, b, c


def _bulan_minggu(mulai: date, H: int) -> np.ndarray:
    return np.array([(mulai + timedelta(weeks=w)).month for w in range(H + 1)])


def _kelas(p10: float, p50: float) -> str:
    if p50 <= 0:
        return "tinggi"
    rasio = (p50 - p10) / abs(p50)
    if p10 < 0 or rasio > 0.6:
        return "tinggi"
    if rasio > 0.3:
        return "sedang"
    return "rendah"


def _sigma(k: Komoditas) -> float:
    return SIGMA_HARGA.get(k.volatilitas, SIGMA_DEFAULT) if k.volatilitas else SIGMA_DEFAULT


def _faktor_kejadian(rng: np.random.Generator, bulan: np.ndarray, n: int) -> np.ndarray:
    """Matriks (putaran, bulan 1..12) porsi hasil yang tersisa setelah kejadian."""
    sisa = np.ones((n, 13))
    hujan = np.array([b in BULAN_HUJAN for b in range(13)])
    for p_hujan, p_kemarau in PELUANG_KEJADIAN.values():
        p = np.where(hujan, p_hujan, p_kemarau)
        terjadi = rng.random((n, 13)) < p
        rusak = rng.uniform(*KERUSAKAN_KEJADIAN, size=(n, 13))
        sisa *= np.where(terjadi, 1 - rusak, 1.0)
    return sisa


def simulasi(
    km: Komponen,
    penanaman: list[Penanaman],
    komoditas: dict[str, Komoditas],
    p: Parameter,
    model: ModelPengelolaan,
    skenario_id: str,
    luas_lahan_m2: float,
) -> Risiko:
    seed = seed_dari(skenario_id)
    rng = np.random.default_rng(seed)
    H = p.horizon_minggu
    target = H
    n = PUTARAN

    def kosong(alasan: str) -> Risiko:
        return Risiko(
            model=model, putaran=n, seed=seed, tersedia=False, alasan_tidak_tersedia=alasan,
            laba_p10=None, laba_p50=None, laba_p90=None, peluang_balik_modal=None,
            minggu_target=target, peluang_rugi=None, kelas_risiko="tidak tersedia",
            kelas_per_komoditas={}, asumsi=DAFTAR_ASUMSI,
        )  # fmt: skip

    if model == ModelPengelolaan.sewa:
        if p.harga_sewa_ha_tahun is None:
            return kosong("harga sewa per ha per tahun belum diisi")
        laba = p.harga_sewa_ha_tahun * luas_lahan_m2 / 10_000 * H / 52
        return Risiko(
            model=model,
            putaran=n,
            seed=seed,
            laba_p10=laba,
            laba_p50=laba,
            laba_p90=laba,
            peluang_balik_modal=1.0,
            minggu_target=target,
            balik_p10=0,
            balik_p50=0,
            balik_p90=0,
            peluang_rugi=0.0,
            kelas_risiko="rendah",
            kelas_per_komoditas={},
            asumsi=DAFTAR_ASUMSI,
        )
    if not penanaman:
        return kosong("belum ada penanaman")
    if model == ModelPengelolaan.bagi_hasil and not saprodi_lengkap(km):
        return kosong("biaya saprodi dan tenaga kerja belum dipisah di tabel komoditas")

    kom_ids = sorted(set(km.komoditas))
    idx_kom = np.array([kom_ids.index(c) for c in km.komoditas])
    sigma = np.array([_sigma(komoditas[c]) for c in kom_ids])
    log_harga = rng.normal(-(sigma**2) / 2, sigma, size=(n, len(kom_ids)))
    faktor_harga = np.exp(log_harga)[:, idx_kom]
    a, m, b = HASIL_SEGITIGA
    faktor_hasil = rng.triangular(a, m, b, size=(n, len(km.penjualan)))
    bulan = _bulan_minggu(p.tanggal_mulai, H)
    sisa = _faktor_kejadian(rng, bulan, n)
    bulan_panen = np.array([bulan[min(pn.panen, H)] for pn in penanaman])
    faktor_kejadian = sisa[:, bulan_panen]

    jual = np.asarray(km.penjualan) * faktor_hasil * faktor_harga * faktor_kejadian  # (n, P)

    # Matriks porsi panen (P, H+1) dan biaya (H+1,) supaya bisa dihitung sekaligus.
    P = len(km.penjualan)
    porsi = np.zeros((P, H + 1))
    for i, daftar in enumerate(km.bobot_panen):
        for w, v in daftar:
            porsi[i, w] += v
    sap = np.asarray(km.saprodi)
    _, keluar = arus_kas_mingguan(km, model, p, penjualan=np.zeros(P))
    if model == ModelPengelolaan.kelola_sendiri:
        terima = jual
    else:
        bersih = jual - sap
        terima = np.where(bersih > 0, sap + p.porsi_pemilik * bersih, jual)
    dalam = np.asarray(km.minggu_tanam) <= H
    terima = terima * dalam
    masuk = terima @ porsi  # (n, H+1)
    kum = np.cumsum(masuk - keluar, axis=1)
    laba = kum[:, -1]
    p10, p50, p90 = (float(v) for v in np.percentile(laba, [10, 50, 90]))
    mb = minggu_balik(kum)
    b10, b50, b90 = persentil_balik(mb)

    # Kelas risiko per komoditas dari laba komoditas itu saja.
    biaya_kom = np.zeros(len(kom_ids))
    for i, c in enumerate(km.komoditas):
        if dalam[i]:
            biaya_kom[kom_ids.index(c)] += (
                km.biaya[i] if model == ModelPengelolaan.kelola_sendiri else sap[i]
            )
    terima_kom = np.zeros((n, len(kom_ids)))
    np.add.at(terima_kom.T, idx_kom, (terima * porsi.sum(axis=1)).T)
    laba_kom = terima_kom - biaya_kom
    kelas_kom = {
        c: _kelas(
            float(np.percentile(laba_kom[:, j], 10)), float(np.percentile(laba_kom[:, j], 50))
        )
        for j, c in enumerate(kom_ids)
    }

    return Risiko(
        model=model,
        putaran=n,
        seed=seed,
        laba_p10=round(p10, 2),
        laba_p50=round(p50, 2),
        laba_p90=round(p90, 2),
        peluang_balik_modal=round(float(np.mean(mb <= target)), 4),
        minggu_target=target,
        balik_p10=b10,
        balik_p50=b50,
        balik_p90=b90,
        peluang_rugi=round(float(np.mean(laba < 0)), 4),
        kelas_risiko=_kelas(p10, p50),
        kelas_per_komoditas=kelas_kom,
        asumsi=DAFTAR_ASUMSI,
    )


def kuantil_per_m2(k: Komoditas, p: Parameter, seed: int) -> tuple[float, float]:
    """(P10, P50) laba 1 m² satu siklus, untuk bobot prioritas risiko rendah."""
    rng = np.random.default_rng(seed)
    total, _ = biaya(k, p)
    assert k.produktivitas_t_ha is not None
    jual = k.produktivitas_t_ha * 1000 / 10_000 * harga(k, p)
    sg = _sigma(k)
    hasil = rng.triangular(*HASIL_SEGITIGA, size=PUTARAN)
    hrg = np.exp(rng.normal(-(sg**2) / 2, sg, size=PUTARAN))
    laba = jual * hasil * hrg - total / 10_000
    p10, p50 = np.percentile(laba, [10, 50])
    return float(p10), float(p50)
