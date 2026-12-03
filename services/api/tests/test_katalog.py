import json
import math

import pytest

from app import katalog
from app.models.sim import Lingkungan, ModelPengelolaan, Template, Volatilitas
from app.sim import kesesuaian, keuangan, pipeline


def test_csv_produk_terbaca():
    k = katalog.muat()
    assert len(k) == 25
    assert {"pakcoy", "bayam", "kangkung", "cabai_rawit", "padi_sawah"} <= set(k)
    assert k["padi_sawah"].template == Template.petak_sawah
    assert k["buncis"].template == Template.bedengan


SIAP = {
    "kubis", "cabai_merah_keriting", "cabai_rawit", "tomat", "terung", "buncis",
    "bawang_merah", "kentang",
}  # fmt: skip


def test_csv_produk_yang_bisa_dipilih():
    k = katalog.muat()
    # Semua komoditas bisa dipilih. Yang diisi dari kajian lokal atau proksi berstatus
    # "Perlu verifikasi" dan wajib punya catatan internal.
    assert all(x.bisa_dipilih for x in k.values()), [c for c, x in k.items() if not x.bisa_dipilih]
    assert all(x.biaya_terpisah for c, x in k.items() if c in SIAP)
    assert k["cabai_merah_keriting"].jendela_panen_minggu == 12
    for x in k.values():
        if x.status_data == "Perlu verifikasi":
            assert x.catatan_verifikasi, x.id
    assert "PROKSI" in k["pakcoy"].catatan_verifikasi


def test_catatan_verifikasi_tidak_dikirim_ke_web(client):
    k = katalog.muat()["pakcoy"]
    assert "catatan_verifikasi" not in k.model_dump()
    assert "catatan_verifikasi" not in k.model_dump_json()
    r = client.get("/komoditas").json()
    assert all("catatan_verifikasi" not in x for x in r)


def test_kurva_ecocrop_dilengkapi():
    k = katalog.muat()
    t = k["tomat"]
    assert t.kurva["suhu"] == (7, 20, 27, 35)
    assert t.kurva["hujan_tahunan"] == (400, 600, 1300, 1800)
    assert t.kurva["ph"] == (5.0, 5.5, 6.8, 7.5)
    assert "kurva hujan tahunan & pH: FAO ECOCROP (Tomato)" in t.sumber
    # tanpa ecocrop.json hanya kurva CSV (suhu) dan rentang tinggi
    polos = katalog.muat(ecocrop=None)["tomat"]
    assert set(polos.kurva) == {"suhu", "tinggi"}


def test_biaya_tidak_cocok_ditolak(tmp_path):
    src = katalog.DATA.read_text(encoding="utf-8")
    salah = src.replace("29504900,14988000,14516900", "29504900,14988000,1")
    p = tmp_path / "k.csv"
    p.write_text(salah, encoding="utf-8")
    with pytest.raises(ValueError, match="kubis"):
        katalog.muat(p)


def test_hujan_tahunan_dari_bulanan():
    k = katalog.muat()
    # Bawang merah 63 hari = 3 bulan. Ambang ECOCROP (300, 450, 600, 1000) / 4
    # = (75, 112,5, 150, 250) mm per bulan. Hujan 250 mm/bulan tepat di batas maks.
    ling = Lingkungan(hujan_bulanan_mm=[250.0] * 12)
    h = kesesuaian.hitung(k["bawang_merah"], ling, 1)
    assert h.nilai_lahan["hujan_tahunan"] == 250
    assert h.nilai_faktor["hujan_tahunan"] == 0
    assert h.faktor_pembatas == "hujan_tahunan" and not h.lolos


def test_jarak_dan_tinggi():
    k = katalog.muat()
    cabai = k["cabai_merah_keriting"]
    assert (cabai.jarak_baris_cm, cabai.jarak_tanam_cm) == (55, 45)
    assert cabai.kurva["tinggi"] == (0, 0, 1400, 1400)
    wortel = k["wortel"]  # tinggi_max kosong: tanpa batas atas
    assert wortel.kurva["tinggi"][0] == 1000 and math.isinf(wortel.kurva["tinggi"][3])


def test_volatilitas_dari_prd():
    k = katalog.muat()
    assert k["bawang_merah"].volatilitas == Volatilitas.tinggi
    assert k["sawi"].volatilitas is None


def test_bagi_hasil_butuh_biaya_terpisah(inp, komoditas):
    assert komoditas["total_e"].bisa_dipilih and not komoditas["total_e"].biaya_terpisah
    h = pipeline.jalankan(inp, komoditas)
    assert any(p.komoditas == "total_e" for p in h.penanaman)
    assert h.keuangan[ModelPengelolaan.kelola_sendiri].tersedia
    bh = h.keuangan[ModelPengelolaan.bagi_hasil]
    assert not bh.tersedia and "saprodi" in (bh.alasan_tidak_tersedia or "")
    rab = h.keuangan[ModelPengelolaan.kelola_sendiri].rab
    assert next(r for r in rab if r.komoditas == "total_e").saprodi is None

    p = inp.parameter.model_copy(update={"model": ModelPengelolaan.bagi_hasil})
    h2 = pipeline.jalankan(inp.model_copy(update={"parameter": p}), komoditas)
    assert "total_e" in h2.alokasi.dikeluarkan
    assert h2.keuangan[ModelPengelolaan.bagi_hasil].tersedia
    assert h2.risiko.tersedia


def test_biaya_override_tanpa_pemisahan(komoditas, inp):
    p = inp.parameter.model_copy(update={"biaya_override": {"total_e": 50_000_000}})
    total, sap = keuangan.biaya(komoditas["total_e"], p)
    assert total == 50_000_000 and sap is None


def test_penyesuaian_2018_belum_diisi():
    k = katalog.muat()
    assert k["kubis"].biaya_ha == 29_504_900 and k["kubis"].harga_kg == 2154
    assert k["kubis"].peringatan_data == [
        "biaya dan harga masih rupiah 2018, belum disesuaikan indeks BPS"
    ]
    assert k["tomat"].peringatan_data == []  # AUT 2024, bukan SOUH 2018


def test_penyesuaian_2018_diterapkan(tmp_path):
    p = tmp_path / "p.json"
    isi = json.loads(katalog.PENYESUAIAN.read_text(encoding="utf-8"))
    isi["biaya"].update(nilai=120.0, periode="uji", sumber="uji")
    isi["harga"].update(nilai=110.0, periode="uji", sumber="uji")
    p.write_text(json.dumps(isi), encoding="utf-8")
    kubis = katalog.muat(penyesuaian=p)["kubis"]
    assert kubis.biaya_ha == pytest.approx(29_504_900 * 1.2)
    assert kubis.biaya_saprodi_ha == pytest.approx(14_988_000 * 1.2)
    assert kubis.harga_kg == pytest.approx(2154 * 1.1)
    assert kubis.peringatan_data == []
    assert "x 1.2000" in kubis.sumber and "x 1.1000" in kubis.sumber


def test_penyesuaian_wajib_bersumber(tmp_path):
    p = tmp_path / "p.json"
    isi = json.loads(katalog.PENYESUAIAN.read_text(encoding="utf-8"))
    isi["biaya"]["nilai"] = 120.0
    p.write_text(json.dumps(isi), encoding="utf-8")
    with pytest.raises(ValueError, match="periode dan sumber"):
        katalog.muat(penyesuaian=p)


def test_hujan_dinilai_per_bulan_ambil_terendah():
    k = katalog.muat()
    # Kubis 77 hari = 3 bulan, ambang (300, 500, 1000, 2500) / 4 = (75, 125, 250, 625).
    hujan = [150.0] * 12  # optimum
    hujan[1] = 500.0  # Februari: (625 - 500) / (625 - 250) = 0,3333
    h = kesesuaian.hitung(k["kubis"], Lingkungan(hujan_bulanan_mm=hujan), 1)
    assert h.nilai_faktor["hujan_tahunan"] == pytest.approx(0.3333, abs=1e-4)
    assert h.nilai_lahan["hujan_tahunan"] == 500
    assert not h.lolos
    # Musim Juni sampai Agustus tidak melewati Februari
    h2 = kesesuaian.hitung(k["kubis"], Lingkungan(hujan_bulanan_mm=hujan), 6)
    assert h2.nilai_faktor["hujan_tahunan"] == 1.0


def test_suhu_bulan_terdingin_membatasi():
    k = katalog.muat()
    suhu = [20.0] * 12
    suhu[0] = 9.0  # Januari: kurva kubis (7, 15, 24, 32) -> 0,25
    h = kesesuaian.hitung(k["kubis"], Lingkungan(suhu_bulanan_c=suhu), 12)
    assert h.nilai_faktor["suhu"] == 0.25 and h.faktor_pembatas == "suhu"
