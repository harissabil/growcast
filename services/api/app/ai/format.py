"""Format angka id-ID untuk teks chatbot (sama dengan apps/web/lib/format.ts)."""

from __future__ import annotations

from datetime import date

BULAN = (
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
)  # fmt: skip


def tanggal(d: date) -> str:
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def angka(n: float, desimal: int = 1) -> str:
    teks = f"{n:,.{desimal}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    if desimal and "," in teks:
        teks = teks.rstrip("0").rstrip(",")
    return teks


def rupiah(n: float | None) -> str:
    if n is None:
        return "tidak tersedia"
    m = abs(n)
    if m >= 1e9:
        t = f"Rp{angka(m / 1e9)} miliar"
    elif m >= 1e6:
        t = f"Rp{angka(m / 1e6)} juta"
    elif m >= 1e3:
        t = f"Rp{angka(m / 1e3)} ribu"
    else:
        t = f"Rp{angka(m, 0)}"
    return f"minus {t} (rugi)" if n < 0 else t


def luas(m2: float) -> str:
    return f"{angka(m2, 0)} m²"


def persen(porsi: float | None) -> str:
    return "tidak tersedia" if porsi is None else f"{angka(porsi * 100, 0)}%"


def minggu(m: float | None) -> str:
    return "belum dalam horizon" if m is None else f"minggu ke-{int(m)}"


def daftar_kode(kode: list[str], maks: int = 4) -> str:
    """B03-1, B03-2, ... ringkas untuk teks."""
    k = sorted(kode)
    if len(k) <= maks:
        return ", ".join(k)
    return f"{len(k)} bedengan ({k[0]} sampai {k[-1]})"
