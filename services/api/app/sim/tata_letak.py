"""Tahap 2: tata letak bedengan (FR-403, FR-404).

Scanline per baris: jarak aman dari batas, zona dipotong, petak maksimal 14 m
dengan jeda 0,6 m, petak < 3 m dibuang. Bila lereng > 8%, baris mengikuti kontur.
ID bedengan B{baris:02d}-{petak}: baris dari tepi utara, petak dari barat.
"""

from __future__ import annotations

import math
import re

from pydantic import BaseModel
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union
from shapely.strtree import STRtree

from app.models.sim import Bedengan, Template, Titik, Zona

JARAK_AMAN_M = 1.2
PETAK_MAKS_M = 14.0
JEDA_PETAK_M = 0.6
PETAK_MIN_M = 3.0
LERENG_KONTUR_PCT = 8.0
AMBANG_COCOK = 0.7

# lebar bedengan, lebar parit (m). Sumber: PRD bagian Tata letak.
UKURAN_TEMPLATE: dict[Template, tuple[float, float]] = {
    Template.bedengan: (1.0, 0.5),
    Template.bedengan_mulsa: (1.1, 0.5),
    Template.guludan: (0.7, 0.4),
    Template.petak_sawah: (20.0, 0.3),
}
PANJANG_MAKS: dict[Template, float] = {Template.petak_sawah: 20.0}
JEDA: dict[Template, float] = {Template.petak_sawah: 0.3}


class TataLetak(BaseModel):
    template: Template
    sudut_deg: float
    bedengan: list[Bedengan]
    luas_lahan_m2: float
    luas_efektif_m2: float
    luas_bedengan_m2: float
    peta_kode: dict[str, str] = {}  # kode lama -> kode baru (hasil pencocokan)


def kode_bedengan(baris: int, petak: int) -> str:
    return f"B{baris:02d}-{petak}"


def urai_kode(kode: str) -> tuple[int, int]:
    m = re.fullmatch(r"B(\d{2,})-(\d+)", kode)
    if not m:
        raise ValueError(f"kode bedengan tidak valid: {kode}")
    return int(m.group(1)), int(m.group(2))


def geometri_zona(zona: list[Zona]) -> BaseGeometry | None:
    bentuk: list[BaseGeometry] = []
    for z in zona:
        if z.batas and len(z.batas) >= 3:
            bentuk.append(Polygon(z.batas))
        elif z.pusat is not None and z.r is not None and z.r > 0:
            bentuk.append(Point(z.pusat).buffer(z.r, quad_segs=16))
    return unary_union(bentuk) if bentuk else None


def sudut_baris(lereng_pct: float | None, arah_lereng_deg: float | None) -> float:
    """Sudut baris (derajat, berlawanan jarum jam dari arah timur).

    0 berarti barat ke timur. Bila lereng > 8%, baris tegak lurus arah turun lereng.
    """
    if lereng_pct is None or arah_lereng_deg is None or lereng_pct <= LERENG_KONTUR_PCT:
        return 0.0
    sudut = -arah_lereng_deg  # azimut kontur = arah + 90, sudut matematis = 90 - azimut
    sudut = ((sudut + 90.0) % 180.0) - 90.0
    return round(sudut, 3)


def _interval(geom: BaseGeometry) -> list[tuple[float, float]]:
    if geom.is_empty:
        return []
    garis = list(geom.geoms) if isinstance(geom, MultiLineString) else [geom]
    hasil = []
    for g in garis:
        if isinstance(g, LineString) and g.length > 0:
            xs = [c[0] for c in g.coords]
            hasil.append((min(xs), max(xs)))
    return sorted(hasil)


def _iris(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> list[tuple[float, float]]:
    hasil = []
    i = j = 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if hi > lo:
            hasil.append((lo, hi))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return hasil


def _potong(x0: float, x1: float, maks: float, jeda: float) -> list[tuple[float, float]]:
    panjang = x1 - x0
    n = max(1, math.ceil((panjang + jeda) / (maks + jeda) - 1e-9))
    seg = (panjang - jeda * (n - 1)) / n
    return [(x0 + i * (seg + jeda), x0 + i * (seg + jeda) + seg) for i in range(n)]


def buat(
    batas: list[Titik],
    zona: list[Zona] | None = None,
    template: Template = Template.bedengan_mulsa,
    lereng_pct: float | None = None,
    arah_lereng_deg: float | None = None,
    jarak_baris_m: float | None = None,
) -> TataLetak:
    lahan = Polygon(batas)
    if not lahan.is_valid:
        raise ValueError("batas lahan tidak valid")
    if template == Template.baris:
        if jarak_baris_m is None:
            raise ValueError("template baris butuh jarak antarbaris dari tabel komoditas")
        lebar, parit = jarak_baris_m / 2, jarak_baris_m / 2
    else:
        lebar, parit = UKURAN_TEMPLATE[template]
    maks = PANJANG_MAKS.get(template, PETAK_MAKS_M)
    jeda = JEDA.get(template, JEDA_PETAK_M)

    sudut = sudut_baris(lereng_pct, arah_lereng_deg)
    asal = (0.0, 0.0)
    efektif = lahan.buffer(-JARAK_AMAN_M, join_style="mitre")
    zg = geometri_zona(zona or [])
    if zg is not None:
        efektif = efektif.difference(zg)
    if efektif.is_empty:
        return TataLetak(
            template=template,
            sudut_deg=sudut,
            bedengan=[],
            luas_lahan_m2=lahan.area,
            luas_efektif_m2=0.0,
            luas_bedengan_m2=0.0,
        )

    # Kerangka putar: baris jadi horizontal. Acuan baris memakai batas lahan (bukan zona)
    # supaya nomor baris tidak bergeser saat zona berubah.
    putar_lahan = affinity.rotate(
        lahan.buffer(-JARAK_AMAN_M, join_style="mitre"), -sudut, origin=asal
    )
    putar = affinity.rotate(efektif, -sudut, origin=asal)
    minx, miny, maxx, maxy = putar_lahan.bounds
    eps = 1e-6

    bedengan: list[Bedengan] = []
    i = 0
    y_atas = maxy
    while y_atas - lebar >= miny - eps:
        y_bawah = y_atas - lebar
        garis = [
            LineString([(minx - 1, y), (maxx + 1, y)])
            for y in (y_atas - eps, (y_atas + y_bawah) / 2, y_bawah + eps)
        ]
        iv = _interval(putar.intersection(garis[0]))
        for g in garis[1:]:
            iv = _iris(iv, _interval(putar.intersection(g)))
        segmen: list[tuple[float, float]] = []
        for x0, x1 in iv:
            segmen.extend(s for s in _potong(x0, x1, maks, jeda) if s[1] - s[0] >= PETAK_MIN_M)
        for petak, (x0, x1) in enumerate(sorted(segmen), start=1):
            persegi = Polygon([(x0, y_bawah), (x1, y_bawah), (x1, y_atas), (x0, y_atas)])
            asli = affinity.rotate(persegi, sudut, origin=asal)
            bedengan.append(
                Bedengan(
                    kode=kode_bedengan(i + 1, petak),
                    template=template,
                    x0=round(x0, 3),
                    x1=round(x1, 3),
                    y=round((y_atas + y_bawah) / 2, 3),
                    lebar=lebar,
                    sudut_deg=sudut,
                    poligon=[(round(x, 3), round(y, 3)) for x, y in asli.exterior.coords[:-1]],
                    luas_m2=round(persegi.area, 3),
                )
            )
        i += 1
        y_atas -= lebar + parit

    return TataLetak(
        template=template,
        sudut_deg=sudut,
        bedengan=bedengan,
        luas_lahan_m2=round(lahan.area, 3),
        luas_efektif_m2=round(efektif.area, 3),
        luas_bedengan_m2=round(sum(b.luas_m2 for b in bedengan), 3),
    )


def cocokkan(lama: list[Bedengan], baru: TataLetak) -> TataLetak:
    """Pertahankan kode, kunci, dan komoditas kunci bila luas irisan > 70%."""
    if not lama or not baru.bedengan:
        return baru
    poly_lama = [Polygon(b.poligon) for b in lama]
    pohon = STRtree(poly_lama)
    kandidat: list[tuple[float, int, int]] = []
    for j, b in enumerate(baru.bedengan):
        pb = Polygon(b.poligon)
        for i in pohon.query(pb):
            pl = poly_lama[int(i)]
            rasio = pl.intersection(pb).area / max(pl.area, pb.area)
            if rasio > AMBANG_COCOK:
                kandidat.append((rasio, int(i), j))
    kandidat.sort(reverse=True)
    dipakai_lama: set[int] = set()
    cocok: dict[int, int] = {}
    for _, i, j in kandidat:
        if i in dipakai_lama or j in cocok:
            continue
        dipakai_lama.add(i)
        cocok[j] = i

    kode_terpakai = {lama[i].kode for i in cocok.values()}
    maks_petak: dict[int, int] = {}
    for k in kode_terpakai:
        r, p = urai_kode(k)
        maks_petak[r] = max(maks_petak.get(r, 0), p)

    hasil: list[Bedengan] = []
    peta: dict[str, str] = {}
    for j, b in enumerate(baru.bedengan):
        if j in cocok:
            asal = lama[cocok[j]]
            peta[asal.kode] = asal.kode
            hasil.append(
                b.model_copy(
                    update={
                        "kode": asal.kode,
                        "dikunci": asal.dikunci,
                        "komoditas_kunci": asal.komoditas_kunci,
                    }
                )
            )
        else:
            kode = b.kode
            r, _ = urai_kode(kode)
            while kode in kode_terpakai:
                maks_petak[r] = maks_petak.get(r, 0) + 1
                kode = kode_bedengan(r, maks_petak[r])
            kode_terpakai.add(kode)
            hasil.append(b.model_copy(update={"kode": kode}))
    return baru.model_copy(update={"bedengan": hasil, "peta_kode": peta})
