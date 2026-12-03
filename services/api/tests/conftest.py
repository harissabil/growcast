import json
import os
from pathlib import Path

os.environ.setdefault("GROWCAST_NO_DB", "1")
os.environ.setdefault("GROWCAST_NO_STORAGE", "1")
if os.environ.get("GROWCAST_TEST_LIVE_GEMINI") != "1":
    os.environ["GROWCAST_GEMINI_MODEL"] = ""

import pytest
from fastapi.testclient import TestClient

from app import geo, katalog, store
from app.main import app
from app.models.sim import Komoditas, Lingkungan, Parameter, Zona
from app.sim.pipeline import InputSkenario

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def komoditas() -> dict[str, Komoditas]:
    return katalog.muat(FIX / "komoditas_uji.csv", ecocrop=None)


@pytest.fixture(scope="session")
def batas_lonlat() -> list[tuple[float, float]]:
    gj = json.loads((FIX / "lahan_contoh.geojson").read_text(encoding="utf-8"))
    return [tuple(c) for c in gj["features"][0]["geometry"]["coordinates"][0]]


@pytest.fixture(scope="session")
def batas(batas_lonlat) -> list[tuple[float, float]]:
    return geo.ke_lokal(batas_lonlat).batas


@pytest.fixture
def lingkungan() -> Lingkungan:
    return Lingkungan(
        suhu_bulanan_c=[22.0] * 12,
        hujan_bulanan_mm=[200.0] * 12,
        tinggi_m=900.0,
        ph=6.0,
        lereng_pct=3.0,
        arah_lereng_deg=180.0,
        drainase=0.8,
    )


@pytest.fixture
def zona() -> list[Zona]:
    return [Zona(jenis="genangan", pusat=(-10.0, -15.0), r=5.0)]


@pytest.fixture
def inp(batas, lingkungan, zona) -> InputSkenario:
    return InputSkenario(
        id="skenario-uji-1",
        batas=batas,
        lingkungan=lingkungan,
        zona=zona,
        parameter=Parameter(modal=150_000_000, harga_sewa_ha_tahun=10_000_000),
    )


@pytest.fixture
def client(monkeypatch, lingkungan):
    monkeypatch.setenv("GROWCAST_KOMODITAS_CSV", str(FIX / "komoditas_uji.csv"))
    store.komoditas.cache_clear()
    yield TestClient(app)
    store.komoditas.cache_clear()
