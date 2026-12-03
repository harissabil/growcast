"""Uji pengayaan tanah SoilGrids WCS (FR-304)."""

from __future__ import annotations

import io

import httpx
import numpy as np
from PIL import Image

from app.enrich import tanah


def _tiff_bytes(nilai: int) -> bytes:
    buf = io.BytesIO()
    arr = np.full((4, 4), nilai, dtype=np.uint16)
    Image.fromarray(arr).save(buf, format="TIFF")
    return buf.getvalue()


def test_klasifikasi_tekstur_dan_drainase() -> None:
    assert tanah.klasifikasi_tekstur(40.0, 40.0, 20.0) == "lempung"
    assert tanah.klasifikasi_tekstur(15.0, 35.0, 50.0) == "liat"
    assert tanah.klasifikasi_tekstur(80.0, 10.0, 10.0) == "berpasir"
    assert tanah.hitung_drainase(40.0, 40.0, 20.0) > tanah.hitung_drainase(15.0, 35.0, 50.0)


def test_hitung_dari_wcs_mock() -> None:
    peta_nilai = {
        "/map/phh2o.map": 62,  # pH 6.2
        "/map/soc.map": 250,  # 25.0 g/kg
        "/map/sand.map": 350,  # 35.0%
        "/map/silt.map": 400,  # 40.0%
        "/map/clay.map": 250,  # 25.0%
    }

    def handler(req: httpx.Request) -> httpx.Response:
        m = req.url.params.get("map", "")
        val = peta_nilai.get(m, 0)
        return httpx.Response(200, content=_tiff_bytes(val))

    klien = httpx.Client(transport=httpx.MockTransport(handler))
    hasil = tanah.hitung((107.0, -6.76), klien)
    assert hasil is not None
    assert hasil.ph == 6.2
    assert hasil.c_organik_g_kg == 25.0
    assert hasil.tekstur == "lempung"
    assert hasil.drainase is not None and 0.7 <= hasil.drainase <= 1.0


def test_hitung_gagal_wcs_mengembalikan_none() -> None:
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    klien = httpx.Client(transport=httpx.MockTransport(handler))
    assert tanah.hitung((107.0, -6.76), klien) is None
