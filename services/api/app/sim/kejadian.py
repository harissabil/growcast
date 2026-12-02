"""Tahap 7: kejadian dan pemulihan (FR-501 sampai FR-503).

Kejadian mengubah penanaman terdampak sesuai kerusakan_pct. Pilihan pemulihan:
tanam_ulang (komoditas sama), ganti_cepat (komoditas panen <= 35 hari), bera.
Semua fungsi murni atas daftar penanaman.
"""

from __future__ import annotations

from enum import StrEnum

from app.models.sim import (
    Bedengan,
    JenisKejadian,
    Kejadian,
    Komoditas,
    Parameter,
    Penanaman,
    RentangStatus,
)
from app.sim import jadwal

UMUR_GANTI_CEPAT_HARI = 35


class Pemulihan(StrEnum):
    tanam_ulang = "tanam_ulang"
    ganti_cepat = "ganti_cepat"
    bera = "bera"


def petakan_status(status: list[RentangStatus], kode_ada: set[str]) -> list[RentangStatus]:
    """Status bedengan yang kodenya hilang setelah tata letak ulang ikut dibuang."""
    return [s for s in status if s.kode in kode_ada]


def terdampak(pn: Penanaman, ev: Kejadian) -> bool:
    if ev.jenis == JenisKejadian.harga_anjlok:
        cocok_kom = ev.komoditas is None or pn.komoditas == ev.komoditas
        cocok_kode = not ev.kode or pn.kode in ev.kode
        return cocok_kom and cocok_kode and pn.panen_akhir >= ev.minggu
    if ev.kode and pn.kode not in ev.kode:
        return False
    return pn.tanam <= ev.minggu <= pn.panen_akhir


def terapkan(penanaman: list[Penanaman], daftar: list[Kejadian]) -> list[Penanaman]:
    hasil = list(penanaman)
    for ev in sorted(daftar, key=lambda e: e.minggu):
        r = ev.kerusakan_pct / 100
        baru = []
        for pn in hasil:
            if not terdampak(pn, ev):
                baru.append(pn)
            elif ev.jenis == JenisKejadian.harga_anjlok:
                baru.append(pn.model_copy(update={"harga_faktor": pn.harga_faktor * (1 - r)}))
            else:
                sisa = (1 - pn.rusak_pct / 100) * (1 - r)
                baru.append(pn.model_copy(update={"rusak_pct": round(100 * (1 - sisa), 4)}))
        hasil = baru
    return hasil


def pilih_ganti_cepat(
    komoditas: dict[str, Komoditas], boleh: set[str], skor: dict[str, float]
) -> str | None:
    """Komoditas siap pilih dengan umur <= 35 hari dan bobot tertinggi."""
    calon = [
        k.id
        for k in komoditas.values()
        if k.bisa_dipilih and k.id in boleh and (k.umur_hari or 999) <= UMUR_GANTI_CEPAT_HARI
    ]
    return max(calon, key=lambda c: skor.get(c, 0.0)) if calon else None


def pulihkan(
    penanaman: list[Penanaman],
    ev: Kejadian,
    pilihan: Pemulihan,
    bedengan: list[Bedengan],
    komoditas: dict[str, Komoditas],
    status: list[RentangStatus],
    p: Parameter,
    komoditas_cepat: str | None,
) -> list[Penanaman]:
    """Bongkar penanaman terdampak di minggu kejadian, lalu jalankan pilihan pemulihan."""
    if ev.jenis == JenisKejadian.harga_anjlok:
        return penanaman
    kena = [pn for pn in penanaman if terdampak(pn, ev)]
    kode_kena = {pn.kode for pn in kena}
    tetap: list[Penanaman] = []
    for pn in penanaman:
        if pn.kode not in kode_kena:
            tetap.append(pn)
        elif pn in kena:
            # Dibongkar: biaya tetap keluar, panen hilang.
            tetap.append(pn.model_copy(update={"rusak_pct": 100.0, "selesai": ev.minggu}))
        elif pn.tanam < ev.minggu:
            tetap.append(pn)

    awal = ev.minggu + 1
    alok: dict[str, str] = {}
    mulai: dict[str, int] = {}
    asal = {pn.kode: pn.komoditas for pn in kena}
    for kode, kom in asal.items():
        if pilihan == Pemulihan.tanam_ulang:
            alok[kode] = kom
            mulai[kode] = awal
        elif pilihan == Pemulihan.ganti_cepat and komoditas_cepat is not None:
            alok[kode] = komoditas_cepat
            mulai[kode] = awal
        elif pilihan == Pemulihan.bera:
            akhir_asli = max(pn.selesai for pn in kena if pn.kode == kode)
            alok[kode] = kom
            mulai[kode] = akhir_asli + 1
    if not alok:
        return tetap
    baru = jadwal.buat(
        alok,
        [b for b in bedengan if b.kode in alok],
        komoditas,
        status,
        p.horizon_minggu,
        awal,
        mulai_per_kode=mulai,
    )
    hasil = tetap + baru
    hasil.sort(key=lambda x: (x.tanam, x.kode))
    return hasil
