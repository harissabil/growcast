"""Tahap 5: RAB dan arus kas mingguan untuk 3 model pengelolaan (FR-407, FR-414).

- kelola_sendiri: pemilik menanggung saprodi dan upah, menerima seluruh penjualan.
- bagi_hasil: pemilik menanggung saprodi. Saprodi dipotong dari penjualan,
  hasil bersih (penjualan - saprodi) dibagi sesuai porsi pemilik. Bila penjualan
  di bawah saprodi, seluruh penjualan kembali ke pemilik.
- sewa: pemilik menerima harga sewa per ha per tahun x luas x horizon/52 di minggu 0.
"""

from __future__ import annotations

import math

import numpy as np
from pydantic import BaseModel

from app.models.sim import Komoditas, ModelPengelolaan, Parameter, Penanaman

SUMBER_BIAYA = "tabel komoditas (BPS SOUH 2018 Jawa Barat) atau isian user"
SUMBER_HARGA = "tabel komoditas (BPS Harga Produsen Perdesaan Jawa Barat) atau isian user"


class BarisRAB(BaseModel):
    komoditas: str
    luas_m2: float
    siklus: int
    saprodi: float | None  # None bila belum terpisah di tabel komoditas
    tenaga: float | None
    total: float


class Keuangan(BaseModel):
    model: ModelPengelolaan
    tersedia: bool
    alasan_tidak_tersedia: str | None = None
    masuk: list[float]
    keluar: list[float]
    kumulatif: list[float]
    total_masuk: float
    total_keluar: float
    laba: float
    modal_awal: float
    minggu_balik_modal: int | None
    rasio_rc: float | None
    panen_pertama: int | None
    rab: list[BarisRAB]


def harga(k: Komoditas, p: Parameter) -> float:
    v = p.harga_override.get(k.id, k.harga_kg)
    if v is None:
        raise ValueError(f"harga {k.id} tidak tersedia")
    return float(v)


def biaya(k: Komoditas, p: Parameter) -> tuple[float, float | None]:
    """(biaya total, saprodi) per ha per siklus, setelah ditimpa user bila ada.

    Saprodi None bila sheet belum memisahkan saprodi dan tenaga kerja.
    """
    total = k.biaya_ha
    if total is None:
        raise ValueError(f"biaya {k.id} tidak tersedia")
    sap = k.biaya_saprodi_ha if k.biaya_terpisah else None
    if k.id in p.biaya_override:
        baru = p.biaya_override[k.id]
        if sap is not None:
            sap = sap * (baru / total) if total > 0 else 0.0
        total = baru
    return total, sap


class Komponen(BaseModel):
    """Arus kas mentah per penanaman, dipakai keuangan dan Monte Carlo."""

    minggu_tanam: list[int]
    biaya: list[float]  # biaya total
    saprodi: list[float]  # NaN bila saprodi belum terpisah di tabel komoditas
    penjualan: list[float]  # penjualan dasar (sudah dikurangi kerusakan)
    bobot_panen: list[list[tuple[int, float]]]  # per penanaman: (minggu, porsi)
    komoditas: list[str]


def komponen(penanaman: list[Penanaman], komoditas: dict[str, Komoditas], p: Parameter) -> Komponen:
    H = p.horizon_minggu
    mt, by, sap, jual, bobot, kom = [], [], [], [], [], []
    for pn in penanaman:
        k = komoditas[pn.komoditas]
        ha = pn.luas_m2 / 10_000
        total, s = biaya(k, p)
        assert k.produktivitas_t_ha is not None
        kg = k.produktivitas_t_ha * 1000 * ha * (1 - pn.rusak_pct / 100)
        minggu = [w for w in range(pn.panen, pn.panen_akhir + 1)]
        n_total = len(minggu)
        dalam = [w for w in minggu if w <= H]
        mt.append(pn.tanam)
        by.append(total * ha)
        sap.append(s * ha if s is not None else math.nan)
        jual.append(kg * harga(k, p) * pn.harga_faktor)
        bobot.append([(w, 1 / n_total) for w in dalam])
        kom.append(k.id)
    return Komponen(
        minggu_tanam=mt, biaya=by, saprodi=sap, penjualan=jual, bobot_panen=bobot, komoditas=kom
    )


def saprodi_lengkap(km: Komponen) -> bool:
    return not any(math.isnan(v) for v in km.saprodi)


def _ringkas(
    model: ModelPengelolaan,
    masuk: np.ndarray,
    keluar: np.ndarray,
    rab: list[BarisRAB],
    panen_pertama: int | None,
) -> Keuangan:
    bersih = masuk - keluar
    kum = np.cumsum(bersih)
    minimum = float(kum.min()) if len(kum) else 0.0
    balik: int | None = None
    if minimum < 0:
        posisi_min = int(np.argmin(kum))
        sesudah = np.nonzero(kum[posisi_min:] >= 0)[0]
        if len(sesudah):
            balik = posisi_min + int(sesudah[0])
    elif len(kum) and float(kum[-1]) >= 0:
        balik = 0
    tk = float(keluar.sum())
    return Keuangan(
        model=model,
        tersedia=True,
        masuk=[round(float(v), 2) for v in masuk],
        keluar=[round(float(v), 2) for v in keluar],
        kumulatif=[round(float(v), 2) for v in kum],
        total_masuk=round(float(masuk.sum()), 2),
        total_keluar=round(tk, 2),
        laba=round(float(bersih.sum()), 2),
        modal_awal=round(max(0.0, -minimum), 2),
        minggu_balik_modal=balik,
        rasio_rc=round(float(masuk.sum()) / tk, 3) if tk > 0 else None,
        panen_pertama=panen_pertama,
        rab=rab,
    )


def _tidak_tersedia(model: ModelPengelolaan, H: int, alasan: str) -> Keuangan:
    nol = [0.0] * (H + 1)
    return Keuangan(
        model=model,
        tersedia=False,
        alasan_tidak_tersedia=alasan,
        masuk=nol,
        keluar=nol,
        kumulatif=nol,
        total_masuk=0.0,
        total_keluar=0.0,
        laba=0.0,
        modal_awal=0.0,
        minggu_balik_modal=None,
        rasio_rc=None,
        panen_pertama=None,
        rab=[],
    )


def arus_kas_mingguan(
    km: Komponen, model: ModelPengelolaan, p: Parameter, penjualan: np.ndarray | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """(masuk, keluar) per minggu 0..H. `penjualan` bisa diganti untuk Monte Carlo."""
    H = p.horizon_minggu
    masuk = np.zeros(H + 1)
    keluar = np.zeros(H + 1)
    jual = np.asarray(km.penjualan if penjualan is None else penjualan, dtype=float)
    for i, t in enumerate(km.minggu_tanam):
        if t > H:
            continue
        if model == ModelPengelolaan.kelola_sendiri:
            keluar[t] += km.biaya[i]
            terima = jual[i]
        else:
            keluar[t] += km.saprodi[i]
            bersih = jual[i] - km.saprodi[i]
            terima = km.saprodi[i] + p.porsi_pemilik * bersih if bersih > 0 else jual[i]
        for w, porsi in km.bobot_panen[i]:
            masuk[w] += terima * porsi
    return masuk, keluar


def hitung(
    penanaman: list[Penanaman],
    komoditas: dict[str, Komoditas],
    p: Parameter,
    model: ModelPengelolaan,
    luas_lahan_m2: float,
) -> Keuangan:
    H = p.horizon_minggu
    if model == ModelPengelolaan.sewa:
        if p.harga_sewa_ha_tahun is None:
            return _tidak_tersedia(model, H, "harga sewa per ha per tahun belum diisi")
        masuk = np.zeros(H + 1)
        masuk[0] = p.harga_sewa_ha_tahun * luas_lahan_m2 / 10_000 * H / 52
        return _ringkas(model, masuk, np.zeros(H + 1), [], None)

    km = komponen(penanaman, komoditas, p)
    if model == ModelPengelolaan.bagi_hasil and not saprodi_lengkap(km):
        return _tidak_tersedia(
            model, H, "biaya saprodi dan tenaga kerja belum dipisah di tabel komoditas"
        )
    masuk, keluar = arus_kas_mingguan(km, model, p)

    # Per komoditas: [luas siklus 1, siklus maks, saprodi, tenaga, total]. NaN menandai
    # saprodi atau tenaga yang belum terpisah di tabel komoditas.
    sendiri = model == ModelPengelolaan.kelola_sendiri
    acc: dict[str, list[float]] = {}
    for i, pn in enumerate(penanaman):
        if pn.tanam > H:
            continue
        a = acc.setdefault(pn.komoditas, [0.0, 0.0, 0.0, 0.0, 0.0])
        if pn.siklus == 1:
            a[0] += pn.luas_m2
        a[1] = max(a[1], pn.siklus)
        a[2] += km.saprodi[i]
        a[3] += (km.biaya[i] - km.saprodi[i]) if sendiri else 0.0
        a[4] += km.biaya[i] if sendiri else km.saprodi[i]

    def bulat(v: float) -> float | None:
        return None if math.isnan(v) else round(v, 2)

    rab = sorted(
        (
            BarisRAB(
                komoditas=c,
                luas_m2=round(a[0], 2),
                siklus=int(a[1]),
                saprodi=bulat(a[2]),
                tenaga=bulat(a[3]),
                total=round(a[4], 2),
            )
            for c, a in acc.items()
        ),
        key=lambda r: -r.total,
    )
    panen = [pn.panen for pn in penanaman if pn.panen <= H]
    return _ringkas(model, masuk, keluar, rab, min(panen) if panen else None)


def per_m2(k: Komoditas, p: Parameter, model: ModelPengelolaan) -> tuple[float, float, float]:
    """(laba horizon, laba siklus pertama per minggu, modal awal) untuk 1 m² komoditas k.

    Dipakai sebagai bobot dan koefisien modal di optimasi. Siklus diulang selama horizon.
    Laba per minggu = laba siklus pertama / lama siklus pertama (tanam sampai selesai, minggu).
    Tanpa minggu patokan, supaya komoditas yang panen lambat tidak otomatis bernilai nol.
    """
    from app.sim.jadwal import satu_siklus

    if model == ModelPengelolaan.sewa:
        model = ModelPengelolaan.kelola_sendiri
    daftar: list[Penanaman] = []
    t, s = p.minggu_tanam_awal, 1
    while True:
        pn = satu_siklus(k, "B00-0", t, 1, s, 1.0)
        if pn.panen > p.horizon_minggu:
            break
        daftar.append(pn)
        t, s = pn.selesai + 1, s + 1
    if not daftar:
        return 0.0, 0.0, 0.0
    km = komponen(daftar, {k.id: k}, p)
    masuk, keluar = arus_kas_mingguan(km, model, p)
    laba = float((masuk - keluar).sum())
    pertama = daftar[0]
    km1 = komponen([pertama], {k.id: k}, p)
    m1, k1 = arus_kas_mingguan(km1, model, p)
    lama = pertama.selesai - pertama.tanam + 1
    per_minggu = float((m1 - k1).sum()) / lama
    modal = km.biaya[0] if model == ModelPengelolaan.kelola_sendiri else km.saprodi[0]
    return laba, per_minggu, modal
