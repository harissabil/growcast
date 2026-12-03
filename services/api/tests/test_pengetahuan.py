"""Basis pengetahuan budidaya (FR-605): jawaban selalu bersumber, di luar topik tidak dijawab."""

import pytest

from app.ai import pengetahuan, tools


@pytest.mark.parametrize(
    ("pertanyaan", "kata_judul"),
    [
        ("kenapa daun cabai saya keriting dan menguning?", "cabai"),
        ("berapa dosis pupuk untuk kentang?", "kentang"),
        ("kapan wortel dipanen?", "wortel"),
        ("bagaimana cara membuat pestisida nabati", "pestisida nabati"),
        ("jarak tanam padi jajar legowo", "padi"),
    ],
)
def test_pertanyaan_budidaya_menemukan_juknis_yang_sesuai(pertanyaan, kata_judul):
    hasil = pengetahuan.cari(pertanyaan)
    assert hasil, pertanyaan
    assert kata_judul in hasil[0].dokumen.judul.lower()
    assert hasil[0].dokumen.url.startswith("https://repository.pertanian.go.id/items/")


@pytest.mark.parametrize(
    "pertanyaan", ["siapa presiden indonesia?", "harga emas hari ini", "resep rendang", ""]
)
def test_di_luar_topik_tidak_dijawab(pertanyaan):
    assert pengetahuan.cari(pertanyaan) == []


def test_komoditas_disebut_hanya_dari_potongan_komoditas_itu():
    for t in pengetahuan.cari("cara mengendalikan ulat pada kubis"):
        assert "kubis" in (t.teks + t.dokumen.judul).lower()


def test_sumber_beragam_dan_dibatasi():
    hasil = pengetahuan.cari("penyakit layu pada tomat", maks=3)
    assert len(hasil) <= 3
    assert len({t.dokumen.judul for t in hasil}) == len(hasil)


def test_tool_menyebut_sumber():
    ctx = tools.Konteks(lahan_id="x", skenario_id="y")
    h = tools.jalankan("cari_pengetahuan", {"pertanyaan": "dosis pupuk kentang"}, ctx)
    assert h.data["ditemukan"] and "Sumber:" in h.teks and "repository.pertanian.go.id" in h.teks
    assert all(k["judul"] and k["url"] for k in h.data["kutipan"])
    h = tools.jalankan("cari_pengetahuan", {"pertanyaan": "siapa presiden"}, ctx)
    assert not h.data["ditemukan"] and "penyuluh" in h.teks


def test_kutipan_dipotong_di_akhir_kalimat():
    teks = "Kalimat satu cukup panjang untuk diuji. " * 30
    k = pengetahuan.kutipan(teks, 200)
    assert len(k) <= 205 and k.endswith("...")
