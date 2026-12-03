def _nilai(ringkasan, nama):
    return next(a["nilai"] for a in ringkasan if a["nama"] == nama)


def test_alur_demo(client, batas_lonlat, lingkungan):
    r = client.post("/lahan", json={"nama": "Uji", "batas": batas_lonlat})
    assert r.status_code == 200, r.text
    lahan = r.json()
    assert 5500 < lahan["luas_m2"] < 6500
    assert client.get(f"/lahan/{lahan['id']}").json()["nama"] == "Uji"
    assert client.get("/lahan/tidak-ada").status_code == 404

    r = client.post(
        f"/lahan/{lahan['id']}/skenario",
        json={
            "parameter": {"modal": 150_000_000},
            "lingkungan": lingkungan.model_dump(),
            "zona": [{"jenis": "genangan", "pusat": [-10, -15], "r": 5}],
        },
    )
    assert r.status_code == 200, r.text
    awal = r.json()

    scene = client.get(f"/skenario/{awal['id']}/scene").json()
    assert scene["bedengan"] and scene["penanaman"]
    assert scene["horizon_minggu"] == 52

    # Chat 1: modal 20 juta
    r = client.post(f"/skenario/{awal['id']}/aksi", json={"tool": "ubah_parameter", "modal": 5e6})
    assert r.status_code == 200, r.text
    s1 = r.json()["skenario"]
    assert s1["induk_id"] == awal["id"]
    assert _nilai(s1["ringkasan"], "modal_tambahan") > 0

    # Chat 2: ganti bedengan baris 3 sampai 5 dengan komoditas lain (dipaksa)
    kode = [b["kode"] for b in scene["bedengan"] if b["kode"][:3] in {"B03", "B04", "B05"}]
    r = client.post(
        f"/skenario/{s1['id']}/aksi",
        json={"tool": "ganti_komoditas", "kode": kode, "komoditas": "buah_b", "paksa": True},
    )
    assert r.status_code == 200, r.text
    s2 = r.json()["skenario"]
    sc2 = client.get(f"/skenario/{s2['id']}/scene").json()
    assert {p["komoditas"] for p in sc2["penanaman"] if p["kode"] in kode} == {"buah_b"}
    assert all(b["dikunci"] for b in sc2["bedengan"] if b["kode"] in kode)

    # Chat 3: banjir minggu 6 di baris 1 sampai 4
    kode_banjir = [
        b["kode"] for b in sc2["bedengan"] if b["kode"][:3] in {"B01", "B02", "B03", "B04"}
    ]
    r = client.post(
        f"/skenario/{s2['id']}/aksi",
        json={
            "tool": "suntik_kejadian",
            "jenis": "banjir",
            "kode": kode_banjir,
            "minggu": 6,
            "kerusakan_pct": 70,
        },
    )
    assert r.status_code == 200, r.text
    ev = r.json()["evaluasi_kejadian"]
    assert ev["kerugian"] > 0
    assert len(ev["pilihan"]) >= 2

    s3 = r.json()["skenario"]
    r = client.post(
        f"/skenario/{s3['id']}/aksi",
        json={"tool": "pilih_pemulihan", "kejadian_id": "K1", "pilihan": "tanam_ulang"},
    )
    assert r.status_code == 200, r.text

    # Bandingkan awal dan terakhir
    r = client.get("/skenario/bandingkan", params={"a": awal["id"], "b": s3["id"]})
    assert r.status_code == 200
    assert any(b["nama"] == "laba_p50" for b in r.json())

    # Skenario induk tidak berubah
    assert client.get(f"/skenario/{awal['id']}/scene").json() == scene


def test_validasi_lahan(client):
    r = client.post("/lahan", json={"nama": "x", "batas": [[107, -6.7], [107.0001, -6.7]]})
    assert r.status_code == 422
    assert "minimal 3 titik" in r.json()["detail"]


def test_ganti_komoditas_tanpa_bedengan_ditolak(client, batas_lonlat):
    lahan = client.post("/lahan", json={"nama": "Uji", "batas": batas_lonlat}).json()
    sk = client.post(f"/lahan/{lahan['id']}/skenario", json={}).json()
    r = client.post(
        f"/skenario/{sk['id']}/aksi",
        json={"tool": "ganti_komoditas", "kode": [], "komoditas": "daun_a"},
    )
    assert r.status_code == 422


def test_rincian(client, batas_lonlat, lingkungan):
    lahan = client.post("/lahan", json={"nama": "Rincian", "batas": batas_lonlat}).json()
    sk = client.post(
        f"/lahan/{lahan['id']}/skenario",
        json={"parameter": {"modal": 150_000_000}, "lingkungan": lingkungan.model_dump()},
    ).json()
    r = client.get(f"/skenario/{sk['id']}/rincian")
    assert r.status_code == 200, r.text
    d = r.json()
    assert [m["model"] for m in d["model"]] == ["kelola_sendiri", "bagi_hasil", "sewa"]
    aktif = [m for m in d["model"] if m["aktif"]]
    assert len(aktif) == 1 and aktif[0]["model"] == "kelola_sendiri"
    ks = aktif[0]
    assert len(ks["kumulatif"]) == d["horizon_minggu"] + 1
    assert ks["laba"] == _nilai(sk["ringkasan"], "laba_harapan")
    for m in d["model"]:
        if not m["tersedia"]:
            assert m["alasan_tidak_tersedia"] and m["laba"] is None and m["kumulatif"] == []
    scene = client.get(f"/skenario/{sk['id']}/scene").json()
    total_gantt = sum(b["jumlah_bedengan"] for g in d["gantt"] for b in g["balok"])
    assert total_gantt == len(scene["penanaman"])
    for g in d["gantt"]:
        for b in g["balok"]:
            assert b["tanam"] < b["panen"] <= b["panen_akhir"] <= b["selesai"]
    assert client.get("/skenario/tidak-ada/rincian").status_code == 404


def test_skenario_hasil_aksi_ikut_disimpan_ke_database(
    client, batas_lonlat, lingkungan, monkeypatch
):
    """Skenario anak (dari chat atau /aksi) wajib lewat simpan_skenario, bukan hanya memori."""
    from app import db, store

    tersimpan: list[str] = []
    monkeypatch.setattr(db, "simpan_skenario_db", lambda sid, *a: tersimpan.append(sid))
    lh = client.post("/lahan", json={"nama": "Persisten", "batas": batas_lonlat}).json()
    sk = client.post(
        f"/lahan/{lh['id']}/skenario",
        json={"parameter": {"modal": 50_000_000}, "lingkungan": lingkungan.model_dump()},
    ).json()
    r = client.post(f"/skenario/{sk['id']}/aksi", json={"tool": "optimasi_ulang"})
    assert r.status_code == 200, r.text
    anak = r.json()["skenario"]["id"]
    assert sk["id"] in tersimpan and anak in tersimpan
    assert store.SKENARIO[anak].induk_id == sk["id"]


def test_skenario_aktif_yang_hilang_dipulihkan(client, batas_lonlat, lingkungan):
    from app import store

    lh = client.post("/lahan", json={"nama": "Pulih", "batas": batas_lonlat}).json()
    sk = client.post(
        f"/lahan/{lh['id']}/skenario",
        json={"parameter": {"modal": 50_000_000}, "lingkungan": lingkungan.model_dump()},
    ).json()
    store.LAHAN[lh["id"]].skenario_aktif = "tidakada0000"
    assert lh["id"] in store.pulihkan_skenario_aktif()
    assert client.get(f"/lahan/{lh['id']}").json()["skenario_aktif"] == sk["id"]
