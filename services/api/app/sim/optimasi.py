"""Tahap 3: optimasi alokasi lahan dengan LP HiGHS (FR-405, FR-410).

max sum(w_c x_c)  s.t.  sum(x_c) <= A,  sum(m_c x_c) <= M,  L_c <= x_c <= alpha A
Hasil LP dibulatkan ke bedengan utuh secara greedy, bedengan terkunci lebih dulu.
"""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel
from scipy.optimize import linprog

from app.models.sim import (
    Bedengan,
    Komoditas,
    ModelPengelolaan,
    Parameter,
    Prioritas,
    RentangStatus,
    StatusBedengan,
)
from app.sim import keuangan, risiko
from app.sim.jadwal import satu_siklus
from app.sim.kesesuaian import HasilKesesuaian

ALPHA = {Prioritas.risiko_rendah: 0.25}
ALPHA_DEFAULT = 0.4
LAMBDA_RISIKO = 1.0


class Bobot(BaseModel):
    komoditas: str
    w_per_m2: float
    modal_per_m2: float
    rumus: str


class Alokasi(BaseModel):
    alokasi: dict[str, str]  # kode bedengan -> komoditas
    target_m2: dict[str, float]
    luas_m2: dict[str, float]
    modal_terpakai: float
    belum_ditanami: list[str]
    modal_dibutuhkan_penuh: float
    modal_tambahan: float
    bobot: list[Bobot]
    dikeluarkan: dict[str, str]  # komoditas -> alasan
    peringatan: list[str]
    status_lp: str


def jumlah_siklus(k: Komoditas, p: Parameter) -> int:
    n, t = 0, p.minggu_tanam_awal
    while True:
        pn = satu_siklus(k, "B00-0", t, 1, n + 1, 1.0)
        if pn.panen > p.horizon_minggu:
            return n
        n, t = n + 1, pn.selesai + 1


def bobot(k: Komoditas, p: Parameter) -> Bobot:
    laba, laba_per_minggu, modal = keuangan.per_m2(k, p, p.model)
    if p.prioritas == Prioritas.laba_total:
        w, rumus = laba, "laba harapan per m² selama horizon"
    elif p.prioritas == Prioritas.cepat_balik_modal:
        w, rumus = (
            laba_per_minggu,
            "laba siklus pertama per m² dibagi lama siklus pertama (minggu tanam sampai selesai)",
        )
    else:
        p10, p50 = risiko.kuantil_per_m2(k, p, risiko.seed_dari(k.id))
        w = jumlah_siklus(k, p) * (p50 - LAMBDA_RISIKO * (p50 - p10))
        rumus = "laba P50 dikurangi 1 x (P50 - P10) per m², dikali jumlah siklus"
    return Bobot(komoditas=k.id, w_per_m2=w, modal_per_m2=modal, rumus=rumus)


def bedengan_bisa_dipakai(
    bedengan: list[Bedengan], status: list[RentangStatus], horizon: int
) -> list[Bedengan]:
    """Buang bedengan yang dikeluarkan atau tidak bisa dipakai sepanjang horizon."""
    mati: set[str] = set()
    for s in status:
        if s.status == StatusBedengan.dikeluarkan or (
            s.status == StatusBedengan.tidak_bisa_dipakai and s.dari <= 0 and s.sampai >= horizon
        ):
            mati.add(s.kode)
    return [b for b in bedengan if b.kode not in mati]


def hitung(
    bedengan: list[Bedengan],
    komoditas: dict[str, Komoditas],
    kesesuaian: dict[str, HasilKesesuaian],
    p: Parameter,
    status: list[RentangStatus] | None = None,
) -> Alokasi:
    peringatan: list[str] = []
    dikeluarkan: dict[str, str] = {}
    pakai = bedengan_bisa_dipakai(bedengan, status or [], p.horizon_minggu)
    A = sum(b.luas_m2 for b in pakai)

    kunci: dict[str, str] = {
        b.kode: b.komoditas_kunci for b in pakai if b.dikunci and b.komoditas_kunci
    }
    L: dict[str, float] = {}
    for b in pakai:
        if b.kode in kunci:
            L[kunci[b.kode]] = L.get(kunci[b.kode], 0.0) + b.luas_m2

    calon: list[Komoditas] = []
    for k in komoditas.values():
        if not k.bisa_dipilih:
            dikeluarkan[k.id] = f"data belum tersedia: {', '.join(k.data_kurang)}"
            continue
        if p.model == ModelPengelolaan.bagi_hasil and not k.biaya_terpisah:
            dikeluarkan[k.id] = (
                "biaya saprodi dan tenaga kerja belum dipisah (perlu untuk bagi hasil)"
            )
            continue
        ks = kesesuaian.get(k.id)
        if ks is not None and not ks.lolos and k.id not in L:
            dikeluarkan[k.id] = f"skor kesesuaian {ks.skor:.2f} di bawah 0,4 ({ks.faktor_pembatas})"
            continue
        if ks is not None and ks.dipaksa:
            peringatan.append(f"{k.nama} dipaksa walau skor kesesuaian {ks.skor:.2f}")
        calon.append(k)
    for kid in L:
        if kid not in {k.id for k in calon}:
            peringatan.append(f"bedengan terkunci memakai {kid} yang datanya belum lengkap")

    if not calon or A <= 0:
        return Alokasi(
            alokasi={},
            target_m2={},
            luas_m2={},
            modal_terpakai=0.0,
            belum_ditanami=[b.kode for b in pakai],
            modal_dibutuhkan_penuh=0.0,
            modal_tambahan=0.0,
            bobot=[],
            dikeluarkan=dikeluarkan,
            peringatan=peringatan + ["tidak ada komoditas yang bisa dioptimasi"],
            status_lp="kosong",
        )

    bb = [bobot(k, p) for k in calon]
    ids = [k.id for k in calon]
    w = np.array([b.w_per_m2 for b in bb])
    m = np.array([b.modal_per_m2 for b in bb])
    alpha = ALPHA.get(p.prioritas, ALPHA_DEFAULT)
    batas = [(L.get(c, 0.0), max(alpha * A, L.get(c, 0.0))) for c in ids]

    def lp(dengan_modal: bool) -> np.ndarray | None:
        a_ub = [np.ones(len(ids))]
        b_ub = [A]
        if dengan_modal and p.modal is not None:
            a_ub.append(m)
            b_ub.append(p.modal)
        r = linprog(-w, A_ub=np.array(a_ub), b_ub=np.array(b_ub), bounds=batas, method="highs")
        return np.asarray(r.x) if r.status == 0 else None

    x_penuh = lp(dengan_modal=False)
    modal_penuh = float(m @ x_penuh) if x_penuh is not None else 0.0
    x = lp(dengan_modal=True)
    status_lp = "optimal"
    if x is None:
        peringatan.append("modal tidak cukup untuk bedengan terkunci, batas modal diabaikan")
        x = x_penuh
        status_lp = "modal_dilonggarkan"
    if x is None:
        raise RuntimeError("LP tidak menemukan solusi")
    target = {c: float(v) for c, v in zip(ids, x, strict=True)}
    modal_c = dict(zip(ids, m, strict=True))

    # Pembulatan greedy: bedengan terkunci dulu, lalu komoditas dengan target terbesar
    # mengambil bedengan berurutan kode supaya satu komoditas mengumpul.
    alokasi: dict[str, str] = dict(kunci)
    luas: dict[str, float] = {c: 0.0 for c in ids}
    luas_bed = {b.kode: b.luas_m2 for b in pakai}
    modal_pakai = 0.0
    for kode, c in kunci.items():
        luas[c] = luas.get(c, 0.0) + luas_bed[kode]
        modal_pakai += modal_c.get(c, 0.0) * luas_bed[kode]
    bebas = [b.kode for b in sorted(pakai, key=lambda b: b.kode) if b.kode not in alokasi]
    batas_modal = p.modal if (p.modal is not None and status_lp == "optimal") else float("inf")
    for c in sorted(ids, key=lambda c: -target[c]):
        if target[c] - luas[c] <= 0:
            continue
        for kode in bebas:
            if kode in alokasi:
                continue
            a = luas_bed[kode]
            if luas[c] + a / 2 > target[c]:
                break
            if modal_pakai + modal_c[c] * a > batas_modal + 1e-6:
                break
            alokasi[kode] = c
            luas[c] += a
            modal_pakai += modal_c[c] * a

    belum = [b.kode for b in pakai if b.kode not in alokasi]
    # Modal tambahan hanya bermakna bila ada bedengan yang belum ditanami karena modal.
    tambahan = max(0.0, modal_penuh - p.modal) if (p.modal is not None and belum) else 0.0
    if belum and tambahan > 0:
        peringatan.append("modal tidak cukup untuk seluruh lahan, sebagian bedengan belum ditanami")
    return Alokasi(
        alokasi=alokasi,
        target_m2={c: round(v, 2) for c, v in target.items()},
        luas_m2={c: round(v, 2) for c, v in luas.items() if v > 0},
        modal_terpakai=round(modal_pakai, 2),
        belum_ditanami=belum,
        modal_dibutuhkan_penuh=round(modal_penuh, 2),
        modal_tambahan=round(tambahan, 2),
        bobot=bb,
        dikeluarkan=dikeluarkan,
        peringatan=peringatan,
        status_lp=status_lp,
    )
