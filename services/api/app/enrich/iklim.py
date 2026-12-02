"""Normal iklim bulanan 10 tahun (FR-303).

Data harian Open-Meteo Historical Weather (ERA5) untuk titik tengah lahan,
diringkas jadi 12 nilai: suhu rata-rata harian per bulan dan rata-rata jumlah
hujan per bulan selama 10 tahun kalender penuh.
"""

from __future__ import annotations

import httpx
import numpy as np
from pydantic import BaseModel

from app.models.sim import Titik

URL = "https://archive-api.open-meteo.com/v1/archive"
TAHUN_AWAL = 2015
TAHUN_AKHIR = 2024
SUMBER = f"Open-Meteo Historical Weather API (ERA5), normal {TAHUN_AWAL} sampai {TAHUN_AKHIR}"


class NormalIklim(BaseModel):
    suhu_bulanan_c: list[float]
    hujan_bulanan_mm: list[float]
    hujan_tahunan_mm: float
    periode: str
    sumber: str = SUMBER


def ringkas(tanggal: list[str], suhu: list[float | None], hujan: list[float | None]) -> NormalIklim:
    bulan = np.array([int(t[5:7]) for t in tanggal])
    tahun = np.array([int(t[:4]) for t in tanggal])
    s = np.array([np.nan if v is None else v for v in suhu], dtype=float)
    h = np.array([np.nan if v is None else v for v in hujan], dtype=float)
    suhu_bln, hujan_bln = [], []
    for b in range(1, 13):
        m = bulan == b
        if not m.any() or np.isnan(s[m]).all():
            raise ValueError(f"data suhu bulan {b} kosong")
        suhu_bln.append(round(float(np.nanmean(s[m])), 2))
        per_tahun = [np.nansum(h[m & (tahun == y)]) for y in np.unique(tahun[m])]
        hujan_bln.append(round(float(np.mean(per_tahun)), 1))
    return NormalIklim(
        suhu_bulanan_c=suhu_bln,
        hujan_bulanan_mm=hujan_bln,
        hujan_tahunan_mm=round(sum(hujan_bln), 1),
        periode=f"{tahun.min()} sampai {tahun.max()}",
    )


def hitung(asal: Titik, klien: httpx.Client) -> NormalIklim:
    r = klien.get(
        URL,
        params={
            "latitude": f"{asal[1]:.5f}",
            "longitude": f"{asal[0]:.5f}",
            "start_date": f"{TAHUN_AWAL}-01-01",
            "end_date": f"{TAHUN_AKHIR}-12-31",
            "daily": "temperature_2m_mean,precipitation_sum",
            "timezone": "Asia/Jakarta",
        },
        timeout=60,
    )
    r.raise_for_status()
    d = r.json()["daily"]
    return ringkas(d["time"], d["temperature_2m_mean"], d["precipitation_sum"])
