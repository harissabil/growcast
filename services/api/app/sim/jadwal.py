"""Tahap 4: jadwal tanam bergelombang (FR-406, FR-409).

Siklus = umur panen + 7 hari olah ulang. Dua gelombang selang 1 minggu.
Bedengan berstatus selain aktif tidak dijadwalkan; penanaman yang bentrok
digeser ke minggu tersedia berikutnya.
"""

from __future__ import annotations

import math
from collections import defaultdict

from app.models.sim import Bedengan, Komoditas, Penanaman, RentangStatus, StatusBedengan


def minggu_ke_panen(k: Komoditas) -> int:
    if k.umur_hari is None:
        raise ValueError(f"umur panen {k.id} tidak tersedia")
    return math.ceil(k.umur_hari / 7)


def panjang_siklus(k: Komoditas) -> int:
    """Jumlah minggu satu siklus, termasuk 1 minggu olah ulang."""
    if k.umur_hari is None:
        raise ValueError(f"umur panen {k.id} tidak tersedia")
    if k.panen_berulang and k.jendela_panen_minggu:
        return minggu_ke_panen(k) + k.jendela_panen_minggu + 1
    return math.ceil((k.umur_hari + 7) / 7)


def satu_siklus(
    k: Komoditas, kode: str, tanam: int, gelombang: int, siklus: int, luas: float
) -> Penanaman:
    panen = tanam + minggu_ke_panen(k)
    akhir = panen + (
        k.jendela_panen_minggu - 1 if k.panen_berulang and k.jendela_panen_minggu else 0
    )
    return Penanaman(
        kode=kode,
        komoditas=k.id,
        tanam=tanam,
        panen=panen,
        panen_akhir=akhir,
        selesai=tanam + panjang_siklus(k) - 1,
        gelombang=1 if gelombang == 1 else 2,
        siklus=siklus,
        luas_m2=luas,
    )


def _blokir(status: list[RentangStatus]) -> dict[str, list[tuple[int, int]]]:
    hasil: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for s in status:
        if s.status != StatusBedengan.aktif:
            hasil[s.kode].append((s.dari, s.sampai))
    for v in hasil.values():
        v.sort()
    return hasil


def buat(
    alokasi: dict[str, str],
    bedengan: list[Bedengan],
    komoditas: dict[str, Komoditas],
    status: list[RentangStatus],
    horizon: int,
    minggu_awal: int,
    mulai_per_kode: dict[str, int] | None = None,
) -> list[Penanaman]:
    """Jadwalkan semua siklus yang panen pertamanya masih di dalam horizon."""
    luas = {b.kode: b.luas_m2 for b in bedengan}
    blokir = _blokir(status)
    per_kom: dict[str, list[str]] = defaultdict(list)
    for kode in sorted(alokasi):
        per_kom[alokasi[kode]].append(kode)

    hasil: list[Penanaman] = []
    for kid, kodes in per_kom.items():
        k = komoditas[kid]
        batas_gel1 = math.ceil(len(kodes) / 2)
        for idx, kode in enumerate(kodes):
            gel = 1 if idx < batas_gel1 else 2
            t = (mulai_per_kode or {}).get(kode, minggu_awal + (gel - 1))
            siklus = 1
            while True:
                p = satu_siklus(k, kode, t, gel, siklus, luas[kode])
                if p.panen > horizon:
                    break
                bentrok = [r for r in blokir.get(kode, []) if r[0] <= p.selesai and r[1] >= p.tanam]
                if bentrok:
                    t = max(r[1] for r in bentrok) + 1
                    continue
                hasil.append(p)
                t = p.selesai + 1
                siklus += 1
    hasil.sort(key=lambda p: (p.tanam, p.kode))
    return hasil


def kapasitas_mingguan(penanaman: list[Penanaman], horizon: int) -> list[float]:
    """Luas tertanam (m²) per minggu, untuk cek kapasitas dan Gantt."""
    luas = [0.0] * (horizon + 1)
    for p in penanaman:
        for w in range(max(p.tanam, 0), min(p.selesai, horizon) + 1):
            luas[w] += p.luas_m2
    return luas
