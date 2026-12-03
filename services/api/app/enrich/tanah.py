"""Pengayaan sifat tanah 0 sampai 30 cm dari SoilGrids 250m WCS (FR-304).

REST API SoilGrids sedang dihentikan, sehingga pembacaan dilakukan dari:
1. Raster lokal Jawa Barat (GeoTIFF di GROWCAST_SOILGRIDS_DIR atau data/soilgrids), atau
2. Kueri WCS langsung untuk bounding box kecil di sekitar centroid lahan.
Bila keduanya tidak tersedia, kembalikan None (tidak menebak angka).
"""

from __future__ import annotations

import io
import os
from pathlib import Path

import httpx
import numpy as np
from PIL import Image
from pydantic import BaseModel
from pyproj import Transformer

from app.models.sim import Titik

SUMBER = "SoilGrids 250m (ISRIC WCS), kedalaman 0-30 cm"
WCS_URL = "https://maps.isric.org/mapserv"
DIR_DEFAULT = Path(__file__).resolve().parents[2] / "data" / "soilgrids"

# Kedalaman 0-30 cm berbobot ketebalan lapisan (5 + 10 + 15 = 30 cm)
LAPISAN = (("0-5cm", 5.0 / 30.0), ("5-15cm", 10.0 / 30.0), ("15-30cm", 15.0 / 30.0))

# Proyeksi Goode Homolosine yang dipakai SoilGrids WCS
PROJ_HOMOLOSINE = "+proj=igh +lat_0=0 +lon_0=0 +datum=WGS84 +units=m +no_defs"


class DataTanah(BaseModel):
    ph: float | None = None
    c_organik_g_kg: float | None = None
    pasir_pct: float | None = None
    debu_pct: float | None = None
    liat_pct: float | None = None
    tekstur: str | None = None
    drainase: float | None = None  # 0 (buruk) sampai 1 (baik)
    sumber: str = SUMBER


def klasifikasi_tekstur(pasir: float, debu: float, liat: float) -> str:
    """Klasifikasi tekstur tanah USDA sederhana dalam Bahasa Indonesia."""
    if liat >= 40.0:
        return "liat"
    if liat >= 27.0:
        return "lempung berliat"
    if pasir >= 70.0 and liat < 15.0:
        return "berpasir"
    if debu >= 50.0 and liat < 27.0:
        return "lempung berdebu"
    return "lempung"


def hitung_drainase(pasir: float, debu: float, liat: float) -> float:
    """Skor drainase 0..1 diturunkan dari fraksi tekstur (liat tinggi = drainase lambat)."""
    # Lempung/berpasir: ~0.85-0.95; lempung berliat: ~0.65; liat berat (>50%): ~0.35
    skor = 0.92 - max(0.0, liat - 20.0) * 0.012 + max(0.0, pasir - 50.0) * 0.002
    _ = debu
    return round(float(min(1.0, max(0.2, skor))), 2)


def _baca_tiff_tengah(mentah: bytes) -> float | None:
    """Ambil nilai rata-rata piksel valid (non-nodata, > 0) dari GeoTIFF WCS."""
    try:
        with Image.open(io.BytesIO(mentah)) as img:
            arr = np.asarray(img, dtype=np.float64)
    except Exception:
        return None
    valid = arr[(arr > 0) & np.isfinite(arr)]
    if valid.size == 0:
        return None
    return float(np.median(valid))


def _ambil_wcs(
    properti: str,
    kedalaman: str,
    lon: float,
    lat: float,
    klien: httpx.Client,
) -> float | None:
    t = Transformer.from_crs("EPSG:4326", PROJ_HOMOLOSINE, always_xy=True)
    x, y = t.transform(lon, lat)
    half = 250.0  # 500 m kotak di sekitar centroid
    params = (
        ("map", f"/map/{properti}.map"),
        ("SERVICE", "WCS"),
        ("VERSION", "2.0.1"),
        ("REQUEST", "GetCoverage"),
        ("COVERAGEID", f"{properti}_{kedalaman}_mean"),
        ("FORMAT", "image/tiff"),
        ("SUBSET", f"X({x - half:.1f},{x + half:.1f})"),
        ("SUBSET", f"Y({y - half:.1f},{y + half:.1f})"),
    )
    r = klien.get(WCS_URL, params=params, timeout=15.0)
    if r.status_code != 200 or not r.content:
        return None
    return _baca_tiff_tengah(r.content)


def _baca_lokal(properti: str, kedalaman: str, lon: float, lat: float) -> float | None:
    """Baca dari raster lokal bila tersedia (memakai rasterio bila terpasang)."""
    folder = Path(os.environ.get("GROWCAST_SOILGRIDS_DIR", DIR_DEFAULT))
    berkas = folder / f"{properti}_{kedalaman}_mean.tif"
    if not berkas.exists():
        return None
    try:
        import rasterio  # type: ignore[import-not-found]

        with rasterio.open(berkas) as src:
            t = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
            x, y = t.transform(lon, lat)
            sampel = next(src.sample([(x, y)]))
            val = float(sampel[0])
            if src.nodata is not None and val == src.nodata:
                return None
            return val if val > 0 else None
    except Exception:
        return None


def _rata_0_30(
    properti: str,
    lon: float,
    lat: float,
    klien: httpx.Client | None,
) -> float | None:
    total = 0.0
    bobot = 0.0
    for kedalaman, w in LAPISAN:
        val = _baca_lokal(properti, kedalaman, lon, lat)
        if val is None and klien is not None:
            try:
                val = _ambil_wcs(properti, kedalaman, lon, lat, klien)
            except httpx.HTTPError:
                val = None
        if val is not None:
            total += val * w
            bobot += w
    if bobot <= 0:
        return None
    return total / bobot


def hitung(asal: Titik, klien: httpx.Client | None = None) -> DataTanah | None:
    """Ambil pH, C-organik, dan tekstur tanah 0-30 cm untuk titik centroid (lon, lat)."""
    lon, lat = asal
    ph_raw = _rata_0_30("phh2o", lon, lat, klien)
    soc_raw = _rata_0_30("soc", lon, lat, klien)
    sand_raw = _rata_0_30("sand", lon, lat, klien)
    silt_raw = _rata_0_30("silt", lon, lat, klien)
    clay_raw = _rata_0_30("clay", lon, lat, klien)

    if all(v is None for v in (ph_raw, soc_raw, sand_raw, silt_raw, clay_raw)):
        return None

    # Satuan SoilGrids: phh2o = pH * 10, soc = dg/kg (÷10 -> g/kg), sand/silt/clay = g/kg (÷10 -> %)
    ph = round(ph_raw / 10.0, 2) if ph_raw is not None else None
    c_org = round(soc_raw / 10.0, 2) if soc_raw is not None else None
    pasir = round(sand_raw / 10.0, 1) if sand_raw is not None else None
    debu = round(silt_raw / 10.0, 1) if silt_raw is not None else None
    liat = round(clay_raw / 10.0, 1) if clay_raw is not None else None

    tekstur: str | None = None
    drainase: float | None = None
    if pasir is not None and debu is not None and liat is not None:
        tekstur = klasifikasi_tekstur(pasir, debu, liat)
        drainase = hitung_drainase(pasir, debu, liat)

    return DataTanah(
        ph=ph,
        c_organik_g_kg=c_org,
        pasir_pct=pasir,
        debu_pct=debu,
        liat_pct=liat,
        tekstur=tekstur,
        drainase=drainase,
    )
