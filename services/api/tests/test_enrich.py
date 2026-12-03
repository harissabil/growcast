import math

import httpx
import pytest
from pyproj import Transformer

from app import geo
from app.enrich import elevasi, iklim
from app.enrich import lingkungan as enrich

# Bidang miring: naik 10% ke timur dan 5% ke selatan.
GRAD_TIMUR, GRAD_UTARA = 0.10, -0.05


def transport_bidang(asal):
    ke_lokal = Transformer.from_crs(
        "EPSG:4326",
        f"+proj=aeqd +lat_0={asal[1]} +lon_0={asal[0]} +datum=WGS84 +units=m",
        always_xy=True,
    )
    hitungan = {"elevasi": 0, "iklim": 0}

    def tangani(req: httpx.Request) -> httpx.Response:
        if req.url.host == "maps.isric.org":
            return httpx.Response(503)
        if req.url.host == "api.open-meteo.com":
            hitungan["elevasi"] += 1
            lat = [float(v) for v in req.url.params["latitude"].split(",")]
            lon = [float(v) for v in req.url.params["longitude"].split(",")]
            assert len(lat) <= elevasi.MAKS_TITIK
            x, y = ke_lokal.transform(lon, lat)
            z = [1000 + GRAD_TIMUR * a + GRAD_UTARA * b for a, b in zip(x, y, strict=True)]
            return httpx.Response(200, json={"elevation": z})
        hitungan["iklim"] += 1
        tanggal, suhu, hujan = [], [], []
        for th in (2023, 2024):
            for bl in range(1, 13):
                for hr in (1, 15):
                    tanggal.append(f"{th}-{bl:02d}-{hr:02d}")
                    suhu.append(20.0 + bl * 0.1)
                    hujan.append(10.0 * bl)
        return httpx.Response(
            200,
            json={
                "daily": {
                    "time": tanggal,
                    "temperature_2m_mean": suhu,
                    "precipitation_sum": hujan,
                }
            },
        )

    return httpx.MockTransport(tangani), hitungan


@pytest.fixture
def lokal(batas_lonlat):
    return geo.ke_lokal(batas_lonlat)


def test_lereng_bidang_miring(lokal):
    transport, _ = transport_bidang(lokal.asal)
    with httpx.Client(transport=transport) as k:
        hm, km = elevasi.hitung(lokal.asal, lokal.batas, k)
    assert hm.lebar * hm.tinggi == len(hm.elevasi)
    assert km.lereng_rata_pct == pytest.approx(math.hypot(10, 5), abs=0.05)
    # koordinat dibulatkan 6 desimal (sekitar 11 cm) menambah derau kecil di sel tepi
    assert km.lereng_maks_pct == pytest.approx(math.hypot(10, 5), abs=0.2)
    # arah turun: ke barat dan utara, azimut 360 - atan(10/5)
    assert km.arah_lereng_deg == pytest.approx(360 - math.degrees(math.atan2(10, 5)), abs=0.5)
    assert km.tinggi_rata_m == pytest.approx(1000, abs=3)
    # baris 0 di utara: elevasi naik ke selatan
    assert hm.elevasi[hm.lebar * (hm.tinggi - 1)] > hm.elevasi[0]


def test_normal_iklim():
    tanggal = [f"{th}-{bl:02d}-01" for th in (2023, 2024) for bl in range(1, 13)]
    suhu = [25.0] * 24
    hujan = [100.0 if th == 2023 else 300.0 for th in (2023, 2024) for _ in range(12)]
    n = iklim.ringkas(tanggal, suhu, hujan)
    assert n.suhu_bulanan_c == [25.0] * 12
    assert n.hujan_bulanan_mm == [200.0] * 12
    assert n.hujan_tahunan_mm == 2400.0


def test_cache_tidak_memanggil_ulang(lokal, batas_lonlat, tmp_path, monkeypatch):
    monkeypatch.setenv("GROWCAST_CACHE_DIR", str(tmp_path))
    transport, hit = transport_bidang(lokal.asal)
    with httpx.Client(transport=transport) as k:
        a = enrich.perkaya(batas_lonlat, lokal.asal, lokal.batas, k)
        n_elev = hit["elevasi"]
        b = enrich.perkaya(batas_lonlat, lokal.asal, lokal.batas, k)
    assert hit["elevasi"] == n_elev and hit["iklim"] == 1
    assert a == b
    ling = a.lingkungan()
    assert ling.lereng_pct == a.kemiringan.lereng_rata_pct
    assert ling.ph is None and "pH tanah" in a.belum_tersedia
    # batas berubah: hitung ulang
    geser = [(x + 0.0001, y) for x, y in batas_lonlat]
    assert enrich.kunci(geser) != a.kunci


def test_endpoint_lingkungan_dan_terrain(client, batas_lonlat, tmp_path, monkeypatch):
    monkeypatch.setenv("GROWCAST_CACHE_DIR", str(tmp_path))
    lahan = client.post("/lahan", json={"nama": "Uji", "batas": batas_lonlat}).json()
    transport, _ = transport_bidang(tuple(lahan["asal"]))
    asli = httpx.Client

    def klien_palsu(*a, **kw):
        kw["transport"] = transport
        return asli(*a, **kw)

    monkeypatch.setattr(enrich.httpx, "Client", klien_palsu)
    r = client.post(f"/lahan/{lahan['id']}/lingkungan")
    assert r.status_code == 200, r.text
    assert r.json()["lereng_rata_pct"] > 8
    sk = client.post(f"/lahan/{lahan['id']}/skenario", json={}).json()
    scene = client.get(f"/skenario/{sk['id']}/scene").json()
    assert scene["terrain"]["lebar"] > 0 and len(scene["terrain"]["elevasi"]) > 0
    # lereng > 8%: bedengan mengikuti kontur
    assert scene["bedengan"][0]["sudut_deg"] != 0
    daftar = client.get(f"/lahan/{lahan['id']}/skenario").json()
    assert [s["id"] for s in daftar] == [sk["id"]]
    assert client.get(f"/skenario/{sk['id']}").json()["id"] == sk["id"]


def test_anak_tangga_dem_dihaluskan():
    import numpy as np

    # Bidang 10% ke timur yang dikuantisasi per 90 m (anak tangga 9 m).
    xs, ys = np.meshgrid(np.arange(40) * 5.0, -np.arange(30) * 5.0)
    tangga = 1000 + 0.10 * (np.floor(xs / 90) * 90)
    batas = [(10, -10), (180, -10), (180, -135), (10, -135)]
    mentah = elevasi.kemiringan(tangga, xs, ys, batas, 5.0)
    halus = elevasi.kemiringan(elevasi.haluskan(tangga, 5.0), xs, ys, batas, 5.0)
    assert mentah.lereng_maks_pct > 80  # artefak anak tangga
    assert halus.lereng_maks_pct < 20
    assert halus.lereng_rata_pct == pytest.approx(10, abs=2)
