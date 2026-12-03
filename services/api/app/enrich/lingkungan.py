"""Pengayaan data lingkungan per lahan dengan cache (FR-306).

Hasil disimpan sebagai file JSON dengan kunci hash batas lahan. Hitung ulang
hanya bila batas berubah. Direktori cache bisa diarahkan ke fixtures/demo
supaya lahan demo bisa dimuat tanpa internet.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import httpx
from pydantic import BaseModel

from app.enrich import elevasi, iklim
from app.enrich import tanah as enrich_tanah
from app.enrich.tanah import DataTanah
from app.models.sim import Lingkungan, Titik

CACHE_DEFAULT = Path(__file__).resolve().parents[2] / ".cache" / "lingkungan"


class HasilPengayaan(BaseModel):
    kunci: str
    heightmap: elevasi.Heightmap
    kemiringan: elevasi.Kemiringan
    iklim: iklim.NormalIklim
    tanah: DataTanah | None = None
    sumber: list[str]
    belum_tersedia: list[str]

    def lingkungan(self) -> Lingkungan:
        return Lingkungan(
            suhu_bulanan_c=self.iklim.suhu_bulanan_c,
            hujan_bulanan_mm=self.iklim.hujan_bulanan_mm,
            tinggi_m=self.kemiringan.tinggi_rata_m,
            ph=self.tanah.ph if self.tanah else None,
            lereng_pct=self.kemiringan.lereng_rata_pct,
            arah_lereng_deg=self.kemiringan.arah_lereng_deg,
            drainase=self.tanah.drainase if self.tanah else None,
        )


def kunci(batas_lonlat: list[Titik]) -> str:
    teks = json.dumps([[round(x, 6), round(y, 6)] for x, y in batas_lonlat])
    return hashlib.sha256(teks.encode()).hexdigest()[:20]


def direktori_cache() -> Path:
    return Path(os.environ.get("GROWCAST_CACHE_DIR", CACHE_DEFAULT))


def baca_cache(k: str) -> HasilPengayaan | None:
    for d in (direktori_cache(), *_cadangan()):
        f = d / f"{k}.json"
        if f.exists():
            return HasilPengayaan.model_validate_json(f.read_text(encoding="utf-8"))
    return None


def _cadangan() -> list[Path]:
    v = os.environ.get("GROWCAST_CACHE_CADANGAN")
    return [Path(p) for p in v.split(os.pathsep)] if v else []


def tulis_cache(h: HasilPengayaan) -> None:
    d = direktori_cache()
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{h.kunci}.json").write_text(h.model_dump_json(), encoding="utf-8")


def perkaya(
    batas_lonlat: list[Titik],
    asal: Titik,
    batas_lokal: list[Titik],
    klien: httpx.Client | None = None,
    paksa: bool = False,
) -> HasilPengayaan:
    k = kunci(batas_lonlat)
    if not paksa and (ada := baca_cache(k)) is not None:
        return ada
    tutup = klien is None
    klien = klien or httpx.Client(timeout=30)
    try:
        hm, km = elevasi.hitung(asal, batas_lokal, klien)
        ik = iklim.hitung(asal, klien)
        tn = enrich_tanah.hitung(asal, klien)
    finally:
        if tutup:
            klien.close()
    sumber = [elevasi.SUMBER, ik.sumber]
    belum: list[str] = []
    if tn is not None:
        sumber.append(tn.sumber)
        if tn.ph is None:
            belum.append("pH tanah")
        if tn.drainase is None:
            belum.append("drainase")
    else:
        belum.extend(["pH tanah", "drainase"])
    hasil = HasilPengayaan(
        kunci=k,
        heightmap=hm,
        kemiringan=km,
        iklim=ik,
        tanah=tn,
        sumber=sumber,
        belum_tersedia=belum,
    )
    tulis_cache(hasil)
    return hasil
