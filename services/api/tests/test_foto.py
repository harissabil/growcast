"""Uji Vision AI dan endpoint foto/temuan (FR-201 sampai FR-206)."""

from __future__ import annotations

import base64
import io

from fastapi.testclient import TestClient
from PIL import Image

from app.ai import vision
from app.main import app


def _buat_jpeg_data_url() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(80, 120, 60)).save(buf, format="JPEG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def test_proyeksi_posisi_utara_dan_timur() -> None:
    x, y = vision.proyeksikan_posisi((0.0, 0.0), 0.0, vision.ArahRelatif.tengah, 10.0)
    assert abs(x) < 0.01
    assert abs(y - 10.0) < 0.01

    x2, y2 = vision.proyeksikan_posisi((0.0, 0.0), 90.0, vision.ArahRelatif.tengah, 10.0)
    assert abs(x2 - 10.0) < 0.01
    assert abs(y2) < 0.01


def test_alur_unggah_analisis_konfirmasi_foto() -> None:
    klien = TestClient(app)
    batas = [
        [107.0000, -6.7600],
        [107.0008, -6.7600],
        [107.0008, -6.7607],
        [107.0000, -6.7607],
    ]
    r_lahan = klien.post("/lahan", json={"nama": "Kebun Foto", "batas": batas})
    assert r_lahan.status_code == 200
    lahan_id = r_lahan.json()["id"]

    # Unggah foto dengan EXIF GPS di dalam lahan
    r_foto = klien.post(
        f"/lahan/{lahan_id}/foto",
        json={
            "data_url": _buat_jpeg_data_url(),
            "nama_berkas": "sisi-utara.jpg",
            "label": "Sisi utara",
            "lat": -6.76035,
            "lon": 107.0004,
            "arah": 45.0,
            "diambil": "2026:12:03 08:15:00",
        },
    )
    assert r_foto.status_code == 200
    foto = r_foto.json()
    assert foto["di_dalam_lahan"] is True
    assert foto["jarak_lahan_m"] == 0.0

    # Analisis Vision AI (menggunakan fallback bila Vertex AI tidak tersedia di test)
    r_an = klien.post(f"/foto/{foto['id']}/analisis")
    assert r_an.status_code == 200
    hasil = r_an.json()
    assert hasil["hasil_vision"] is not None
    assert len(hasil["temuan"]) >= 1
    temuan_pertama = hasil["temuan"][0]
    # Wajib belum dikonfirmasi sebelum user setuju
    assert temuan_pertama["dikonfirmasi"] is False

    # Konfirmasi dan geser posisi temuan
    r_patch = klien.patch(
        f"/temuan/{temuan_pertama['id']}",
        json={"dikonfirmasi": True, "x": 12.5, "y": -8.0, "r": 5.0},
    )
    assert r_patch.status_code == 200
    updated = r_patch.json()
    assert updated["dikonfirmasi"] is True
    assert updated["x"] == 12.5
    assert updated["y"] == -8.0

    # Hapus temuan
    r_del = klien.delete(f"/temuan/{temuan_pertama['id']}")
    assert r_del.status_code == 200
    assert r_del.json()["dihapus"] is True


def test_hapus_lahan_menghapus_foto_skenario_dan_temuan() -> None:
    from app import store

    klien = TestClient(app)
    batas = [
        [107.0000, -6.7600],
        [107.0008, -6.7600],
        [107.0008, -6.7607],
        [107.0000, -6.7607],
    ]
    sesi = {"X-Session-Id": "anon_uji_hapus"}
    lahan_id = klien.post(
        "/lahan", json={"nama": "Hapus Saya", "batas": batas}, headers=sesi
    ).json()["id"]
    foto = klien.post(
        f"/lahan/{lahan_id}/foto",
        json={"data_url": _buat_jpeg_data_url(), "nama_berkas": "a.jpg", "label": "Sisi utara"},
        headers=sesi,
    ).json()
    klien.post(f"/foto/{foto['id']}/analisis")

    # Sesi lain tidak boleh menghapus
    r_asing = klien.delete(f"/lahan/{lahan_id}", headers={"X-Session-Id": "anon_lain"})
    assert r_asing.status_code == 403
    assert lahan_id in store.LAHAN

    r = klien.delete(f"/lahan/{lahan_id}", headers=sesi)
    assert r.status_code == 200
    assert r.json() == {"dihapus": True, "foto": 1}
    assert lahan_id not in store.LAHAN
    assert foto["id"] not in store.FOTO
    assert not [t for t in store.TEMUAN.values() if t.lahan_id == lahan_id]
    assert klien.get(f"/lahan/{lahan_id}").status_code == 404


def test_temuan_foto_masuk_ke_scene_spec_sesuai_jenis() -> None:
    from app import store
    from app.models.sim import Zona

    klien = TestClient(app)
    batas = [
        [107.0000, -6.7600],
        [107.0008, -6.7600],
        [107.0008, -6.7607],
        [107.0000, -6.7607],
    ]
    lahan_id = klien.post("/lahan", json={"nama": "Kebun 3D Foto", "batas": batas}).json()["id"]
    lh = store.LAHAN[lahan_id]
    lh.tutupan_awal = "rumput"
    lh.zona = [
        Zona(jenis="pohon", pusat=(5.0, 4.0), r=4.5),
        Zona(jenis="bangunan", pusat=(-10.0, -5.0), r=5.0),
        Zona(jenis="batu", pusat=(12.0, -3.0), r=2.0),
        Zona(jenis="sumur", pusat=(-4.0, 8.0), r=2.5),
        Zona(jenis="genangan", pusat=(0.0, 0.0), r=6.0),
    ]
    sk = klien.post(f"/lahan/{lahan_id}/skenario", json={"nama": "Awal"}).json()
    spec = klien.get(f"/skenario/{sk['id']}/scene").json()

    assert spec["tutupan_awal"] == "rumput"
    jenis_objek = {o["jenis"] for o in spec["objek"]}
    assert jenis_objek == {"pohon", "bangunan", "batu", "sumur"}
    assert len(spec["zona"]) == 1
    assert spec["zona"][0]["jenis"] == "genangan"
