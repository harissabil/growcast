"""Heightmap dan kemiringan lahan (FR-301, FR-302).

Grid titik tiap 5 m di kotak batas lahan (koordinat lokal), elevasi dari
Open-Meteo Elevation API (Copernicus DEM 90 m), maksimal 100 titik per permintaan.
Resolusi DEM 90 m, jadi sampel tiap 5 m berbentuk anak tangga. Sebelum lereng
dihitung, permukaan dihaluskan: bidang miring hasil kuadrat terkecil ditambah sisa
yang dihaluskan Gaussian (sigma 45 m, setengah resolusi DEM). Lereng dihitung hanya
dari sel di dalam polygon.
"""

from __future__ import annotations

import math

import httpx
import numpy as np
from pydantic import BaseModel, Field
from pyproj import Transformer
from scipy.ndimage import gaussian_filter
from shapely import contains_xy
from shapely.geometry import Polygon

from app.models.sim import Titik

URL = "https://api.open-meteo.com/v1/elevation"
GRID_M = 5.0
MAKS_TITIK = 100
SUMBER = "Open-Meteo Elevation API (Copernicus DEM GLO-90)"
RESOLUSI_DEM_M = 90.0


class Heightmap(BaseModel):
    grid_m: float
    x0: float  # pojok barat (m lokal)
    y0: float  # pojok utara (m lokal); baris 0 di utara
    lebar: int  # jumlah kolom (barat ke timur)
    tinggi: int  # jumlah baris (utara ke selatan)
    elevasi: list[float]  # mentah dari sumber, baris demi baris dari utara
    elevasi_halus: list[float] = Field(default_factory=list)  # dipakai lereng dan scene 3D
    sumber: str = SUMBER


class Kemiringan(BaseModel):
    tinggi_rata_m: float
    lereng_rata_pct: float
    lereng_maks_pct: float
    arah_lereng_deg: float | None  # arah turun rata-rata, 0 = utara, searah jarum jam


def grid(batas_lokal: list[Titik], grid_m: float = GRID_M) -> tuple[np.ndarray, np.ndarray]:
    """Koordinat pusat sel (xs, ys) berbentuk (tinggi, lebar), baris 0 di utara."""
    minx, miny, maxx, maxy = Polygon(batas_lokal).bounds
    nx = max(2, math.ceil((maxx - minx) / grid_m) + 1)
    ny = max(2, math.ceil((maxy - miny) / grid_m) + 1)
    xs = minx + np.arange(nx) * grid_m
    ys = maxy - np.arange(ny) * grid_m
    return np.meshgrid(xs, ys)


def ke_lonlat(asal: Titik, xs: np.ndarray, ys: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    t = Transformer.from_crs(
        f"+proj=aeqd +lat_0={asal[1]} +lon_0={asal[0]} +datum=WGS84 +units=m",
        "EPSG:4326",
        always_xy=True,
    )
    lon, lat = t.transform(xs, ys)
    return np.asarray(lon), np.asarray(lat)


def ambil_elevasi(lon: np.ndarray, lat: np.ndarray, klien: httpx.Client) -> np.ndarray:
    datar_lon, datar_lat = lon.ravel(), lat.ravel()
    hasil = np.empty(datar_lon.size)
    for i in range(0, datar_lon.size, MAKS_TITIK):
        bag = slice(i, i + MAKS_TITIK)
        r = klien.get(
            URL,
            params={
                "latitude": ",".join(f"{v:.6f}" for v in datar_lat[bag]),
                "longitude": ",".join(f"{v:.6f}" for v in datar_lon[bag]),
            },
        )
        r.raise_for_status()
        nilai = r.json()["elevation"]
        if len(nilai) != len(datar_lon[bag]):
            raise ValueError("jumlah elevasi dari Open-Meteo tidak sesuai jumlah titik")
        hasil[bag] = nilai
    return hasil.reshape(lon.shape)


def haluskan(elev: np.ndarray, grid_m: float) -> np.ndarray:
    """Bidang kuadrat terkecil + sisa yang dihaluskan Gaussian (sigma setengah resolusi DEM)."""
    ny, nx = elev.shape
    kol, bar = np.meshgrid(np.arange(nx, dtype=float), np.arange(ny, dtype=float))
    a = np.column_stack([kol.ravel(), bar.ravel(), np.ones(kol.size)])
    koef, *_ = np.linalg.lstsq(a, elev.ravel(), rcond=None)
    bidang = (a @ koef).reshape(elev.shape)
    sigma = RESOLUSI_DEM_M / 2 / grid_m
    return np.asarray(bidang + gaussian_filter(elev - bidang, sigma=sigma, mode="nearest"))


def kemiringan(
    elev: np.ndarray, xs: np.ndarray, ys: np.ndarray, batas_lokal: list[Titik], grid_m: float
) -> Kemiringan:
    # Baris bertambah ke selatan, jadi turunan ke utara = -d/drow.
    d_baris, d_kolom = np.gradient(elev, grid_m)
    dz_timur, dz_utara = d_kolom, -d_baris
    lereng = np.hypot(dz_timur, dz_utara) * 100
    dalam = contains_xy(Polygon(batas_lokal), xs, ys)
    if not dalam.any():
        dalam = np.ones_like(elev, dtype=bool)
    ge, gn = float(dz_timur[dalam].mean()), float(dz_utara[dalam].mean())
    arah = None
    if math.hypot(ge, gn) > 1e-9:
        # Arah turun = lawan gradien naik; azimut dari utara searah jarum jam.
        arah = round(math.degrees(math.atan2(-ge, -gn)) % 360, 1)
    return Kemiringan(
        tinggi_rata_m=round(float(elev[dalam].mean()), 1),
        lereng_rata_pct=round(float(lereng[dalam].mean()), 2),
        lereng_maks_pct=round(float(lereng[dalam].max()), 2),
        arah_lereng_deg=arah,
    )


def hitung(
    asal: Titik, batas_lokal: list[Titik], klien: httpx.Client, grid_m: float = GRID_M
) -> tuple[Heightmap, Kemiringan]:
    xs, ys = grid(batas_lokal, grid_m)
    lon, lat = ke_lonlat(asal, xs, ys)
    elev = ambil_elevasi(lon, lat, klien)
    halus = haluskan(elev, grid_m)
    hm = Heightmap(
        grid_m=grid_m,
        x0=round(float(xs[0, 0]), 3),
        y0=round(float(ys[0, 0]), 3),
        lebar=xs.shape[1],
        tinggi=xs.shape[0],
        elevasi=[round(float(v), 2) for v in elev.ravel()],
        elevasi_halus=[round(float(v), 2) for v in halus.ravel()],
    )
    return hm, kemiringan(halus, xs, ys, batas_lokal, grid_m)
