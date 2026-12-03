"""Konversi koordinat dan validasi polygon lahan (FR-104, FR-105)."""

from __future__ import annotations

from pydantic import BaseModel
from pyproj import Transformer
from shapely.geometry import Point, Polygon

from app.models.sim import Titik

LUAS_MIN_M2 = 100.0
LUAS_MAKS_M2 = 50_000.0


class Lokal(BaseModel):
    asal: Titik  # lon, lat centroid
    batas: list[Titik]  # meter lokal: x timur, y utara
    luas_m2: float


def ke_lokal(batas_lonlat: list[Titik]) -> Lokal:
    """Proyeksi azimuthal equidistant berpusat di centroid lahan."""
    pts = list(batas_lonlat)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    c = Polygon(pts).centroid
    t = Transformer.from_crs(
        "EPSG:4326", f"+proj=aeqd +lat_0={c.y} +lon_0={c.x} +datum=WGS84 +units=m", always_xy=True
    )
    lokal = [(round(x, 3), round(y, 3)) for x, y in (t.transform(lon, lat) for lon, lat in pts)]
    # Pusatkan ulang pada centroid planar agar asal (0, 0) tepat di tengah.
    poly = Polygon(lokal)
    cx, cy = poly.centroid.x, poly.centroid.y
    lokal = [(round(x - cx, 3), round(y - cy, 3)) for x, y in lokal]
    asal_lon, asal_lat = Transformer.from_crs(
        f"+proj=aeqd +lat_0={c.y} +lon_0={c.x} +datum=WGS84 +units=m", "EPSG:4326", always_xy=True
    ).transform(cx, cy)
    return Lokal(asal=(asal_lon, asal_lat), batas=lokal, luas_m2=round(abs(poly.area), 2))


def validasi(batas_lonlat: list[Titik]) -> list[str]:
    """Kembalikan daftar kesalahan dalam Bahasa Indonesia. Kosong berarti valid."""
    pts = list(batas_lonlat)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return ["Batas lahan butuh minimal 3 titik."]
    if not Polygon(pts).is_valid:
        return ["Garis batas lahan saling memotong."]
    luas = ke_lokal(pts).luas_m2
    if luas < LUAS_MIN_M2:
        return ["Luas lahan kurang dari 100 m²."]
    if luas > LUAS_MAKS_M2:
        return ["Luas lahan lebih dari 5 ha."]
    return []


def titik_ke_lokal(asal: Titik, lon: float, lat: float) -> Titik:
    """Konversi satu koordinat (lon, lat) ke meter lokal terhadap asal (lon, lat)."""
    t = Transformer.from_crs(
        "EPSG:4326",
        f"+proj=aeqd +lat_0={asal[1]} +lon_0={asal[0]} +datum=WGS84 +units=m",
        always_xy=True,
    )
    x, y = t.transform(lon, lat)
    return (round(float(x), 3), round(float(y), 3))


def jarak_ke_lahan_m(batas_lokal: list[Titik], titik: Titik) -> float:
    """Jarak dari titik lokal (meter) ke poligon lahan (0 jika di dalam)."""
    return round(float(Polygon(batas_lokal).distance(Point(titik))), 2)
