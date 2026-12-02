"""Laporan PDF studi kelayakan (FR-901)."""

import base64
import re
from io import BytesIO

import pytest
from PIL import Image

from app.ekspor.laporan import rp_tanda, tanggal_pendek


@pytest.fixture
def skenario(client, batas_lonlat, lingkungan):
    lahan = client.post("/lahan", json={"nama": "Lahan Uji PDF", "batas": batas_lonlat}).json()
    return client.post(
        f"/lahan/{lahan['id']}/skenario",
        json={
            "parameter": {"modal": 30_000_000, "harga_sewa_ha_tahun": 12_000_000},
            "lingkungan": lingkungan.model_dump(),
            "zona": [{"jenis": "genangan", "pusat": [-10, -15], "r": 5}],
        },
    ).json()


def _png(w: int = 64, h: int = 48) -> str:
    buf = BytesIO()
    Image.new("RGB", (w, h), (110, 159, 106)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _halaman(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page\b", pdf))


def test_pdf_tanpa_gambar(client, skenario):
    r = client.get(f"/skenario/{skenario['id']}/ekspor.pdf")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"] == 'attachment; filename="growcast-lahan-uji-pdf.pdf"'
    assert r.content.startswith(b"%PDF-")
    assert _halaman(r.content) >= 4


def test_pdf_dengan_gambar_3d(client, skenario):
    tanpa = client.get(f"/skenario/{skenario['id']}/ekspor.pdf").content
    r = client.post(f"/skenario/{skenario['id']}/ekspor.pdf", json={"gambar_3d": _png()})
    assert r.status_code == 200
    assert b"/Subtype /Image" in r.content
    assert b"/Subtype /Image" not in tanpa


@pytest.mark.parametrize(
    "gambar",
    [
        "data:image/png;base64,AAAA",  # bukan PNG
        "data:image/gif;base64,R0lGODlhAQABAAAAACw=",  # format tidak diizinkan
        "data:image/png;base64,@@@",  # base64 rusak
        "https://contoh.invalid/gambar.png",  # bukan data URL
    ],
)
def test_pdf_gambar_tidak_valid(client, skenario, gambar):
    r = client.post(f"/skenario/{skenario['id']}/ekspor.pdf", json={"gambar_3d": gambar})
    assert r.status_code == 422
    assert "Traceback" not in r.text


def test_pdf_gambar_terlalu_besar(client, skenario):
    r = client.post(f"/skenario/{skenario['id']}/ekspor.pdf", json={"gambar_3d": _png(5000, 10)})
    assert r.status_code == 422


def test_pdf_skenario_tidak_ada(client):
    assert client.get("/skenario/tidak-ada/ekspor.pdf").status_code == 404


def test_format_laporan():
    from datetime import date

    assert tanggal_pendek(date(2026, 12, 21)) == "21 Des 2026"
    assert rp_tanda(-9_600_000) == "-Rp9,6 juta"
    assert rp_tanda(1_300_000) == "Rp1,3 juta"


def test_tanpa_dash():
    from app.ekspor.laporan import tanpa_dash

    em, en = "—", "–"
    assert tanpa_dash(f"ATAP 2024 {em} tabel 2.51") == "ATAP 2024, tabel 2.51"
    assert tanpa_dash(f"baris 2{en}3") == "baris 2-3"


def test_pdf_anti_slop(client, batas_lonlat, lingkungan):
    """Maksimal 4 ukuran huruf, hanya Regular dan Bold, em dash dari data tidak lolos."""
    from app.ekspor import laporan
    from app.routers.ekspor import data_laporan

    lahan = client.post(
        "/lahan", json={"nama": "Lahan Uji — blok 2–3", "batas": batas_lonlat}
    ).json()
    sk = client.post(
        f"/lahan/{lahan['id']}/skenario",
        json={"parameter": {"modal": 30_000_000}, "lingkungan": lingkungan.model_dump()},
    ).json()
    d = data_laporan(sk["id"], None)
    teks_masuk: list[str] = []
    asli = laporan._Pdf.normalize_text

    def rekam(self, text):  # type: ignore[no-untyped-def]
        hasil = asli(self, text)
        teks_masuk.append(hasil)
        return hasil

    laporan._Pdf.normalize_text = rekam  # type: ignore[method-assign]
    try:
        isi = laporan.buat(d, kompres=False)
    finally:
        laporan._Pdf.normalize_text = asli  # type: ignore[method-assign]
    ukuran = {float(u) for u in re.findall(rb"/F\d+\s+([\d.]+)\s+Tf", isi)}
    assert 2 <= len(ukuran) <= 4, ukuran
    font = set(re.findall(rb"/BaseFont\s*/[A-Z]+\+([A-Za-z-]+)", isi))
    assert font == {b"PlusJakartaSans", b"PlusJakartaSansBold"}, font
    semua = "".join(teks_masuk)
    assert "Lahan Uji, blok 2-3" in semua
    assert "—" not in semua and "–" not in semua


def test_data_tanpa_em_dash():
    """Data yang bisa tampil di UI dan laporan tidak membawa em dash atau en dash."""
    from pathlib import Path

    data = Path(__file__).resolve().parents[1] / "data"
    for p in data.glob("*"):
        if p.suffix in {".csv", ".json"}:
            teks = p.read_text(encoding="utf-8")
            assert "—" not in teks and "–" not in teks, p.name
