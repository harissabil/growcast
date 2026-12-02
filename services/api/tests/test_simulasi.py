import time

import numpy as np
import pytest

from app.models.sim import (
    JenisKejadian,
    Kejadian,
    ModelPengelolaan,
    Parameter,
    Prioritas,
    RentangStatus,
    StatusBedengan,
)
from app.sim import jadwal, keuangan, pipeline, risiko


def test_pipeline_lengkap(inp, komoditas):
    h = pipeline.jalankan(inp, komoditas)
    assert h.penanaman
    assert "kosong_d" in h.alokasi.dikeluarkan
    assert "buah_b" in h.alokasi.dikeluarkan  # skor < 0,4
    assert {p.komoditas for p in h.penanaman} <= {"daun_a", "umbi_c", "total_e"}
    assert {a.nama for a in h.ringkasan} >= {"modal_awal", "laba_p50", "minggu_balik_modal"}
    assert all(a.rumus for a in h.ringkasan)


def test_modal_tidak_terlampaui(inp, komoditas):
    p = inp.parameter.model_copy(update={"modal": 2_000_000})
    h = pipeline.jalankan(inp.model_copy(update={"parameter": p}), komoditas)
    assert h.alokasi.modal_terpakai <= 2_000_000 + 1e-6
    assert h.alokasi.belum_ditanami
    assert h.alokasi.modal_tambahan > 0


def test_porsi_maks(inp, komoditas):
    h = pipeline.jalankan(inp, komoditas)
    luas = h.tata_letak.luas_bedengan_m2
    for v in h.alokasi.target_m2.values():
        assert v <= 0.4 * luas + 1e-6


def test_bedengan_terkunci_tetap(inp, komoditas):
    h = pipeline.jalankan(inp, komoditas)
    beds = [
        b.model_copy(update={"dikunci": True, "komoditas_kunci": "umbi_c"}) if i < 3 else b
        for i, b in enumerate(h.tata_letak.bedengan)
    ]
    p = inp.parameter.model_copy(update={"prioritas": Prioritas.cepat_balik_modal})
    h2 = pipeline.jalankan(
        inp.model_copy(update={"bedengan_lama": beds, "parameter": p}), komoditas
    )
    for b in beds[:3]:
        assert h2.alokasi.alokasi[b.kode] == "umbi_c"


def test_jadwal_gelombang_dan_status(inp, komoditas):
    h = pipeline.jalankan(inp, komoditas)
    kode = next(k for k, c in h.alokasi.alokasi.items() if c == "daun_a")
    st = [RentangStatus(kode=kode, status=StatusBedengan.tidak_bisa_dipakai, dari=0, sampai=8)]
    pn = jadwal.buat({kode: "daun_a"}, h.tata_letak.bedengan, komoditas, st, 24, 2)
    assert pn and min(p.tanam for p in pn) == 9
    gel = {p.gelombang for p in h.penanaman if p.komoditas == "daun_a" and p.siklus == 1}
    assert gel == {1, 2}


def test_keuangan_model(inp, komoditas):
    h = pipeline.jalankan(inp, komoditas)
    ks = h.keuangan[ModelPengelolaan.kelola_sendiri]
    bh = h.keuangan[ModelPengelolaan.bagi_hasil]
    sw = h.keuangan[ModelPengelolaan.sewa]
    assert ks.total_keluar > bh.total_keluar
    assert sw.tersedia and sw.total_keluar == 0
    H = inp.parameter.horizon_minggu
    harapan = 10_000_000 * h.tata_letak.luas_lahan_m2 / 10_000 * H / 52
    assert sw.laba == pytest.approx(harapan, rel=1e-6)
    tanpa_sewa = inp.parameter.model_copy(update={"harga_sewa_ha_tahun": None})
    assert not keuangan.hitung(
        h.penanaman, komoditas, tanpa_sewa, ModelPengelolaan.sewa, 1
    ).tersedia


def test_harga_override(inp, komoditas):
    h = pipeline.jalankan(inp, komoditas)
    p = inp.parameter.model_copy(update={"harga_override": {"daun_a": 6000}})
    k = keuangan.hitung(h.penanaman, komoditas, p, ModelPengelolaan.kelola_sendiri, 1)
    assert k.total_masuk > h.keuangan[ModelPengelolaan.kelola_sendiri].total_masuk


def test_monte_carlo_deterministik(inp, komoditas):
    a = pipeline.jalankan(inp, komoditas).risiko
    b = pipeline.jalankan(inp, komoditas).risiko
    assert a == b
    c = pipeline.jalankan(inp.model_copy(update={"id": "lain"}), komoditas).risiko
    assert c.seed != a.seed
    assert a.laba_p10 <= a.laba_p50 <= a.laba_p90
    assert a.asumsi


def test_kejadian_dan_pemulihan(inp, komoditas):
    dasar = pipeline.jalankan(inp, komoditas)
    kodes = sorted({p.kode for p in dasar.penanaman if p.tanam <= 6 <= p.panen_akhir})[:10]
    ev = Kejadian(id="k1", jenis=JenisKejadian.banjir, kode=kodes, minggu=6, kerusakan_pct=80)
    e = pipeline.evaluasi_kejadian(inp, ev, komoditas)
    assert e.kerugian > 0
    assert e.bedengan_terdampak == kodes
    assert {p.pilihan for p in e.pilihan} >= {"tanam_ulang", "bera"}


def test_kecepatan_5_ha(komoditas, lingkungan):
    sisi = 223.6
    batas = [
        (-sisi / 2, -sisi / 2),
        (sisi / 2, -sisi / 2),
        (sisi / 2, sisi / 2),
        (-sisi / 2, sisi / 2),
    ]
    inp = pipeline.InputSkenario(
        id="besar", batas=batas, lingkungan=lingkungan, parameter=Parameter(modal=5e9)
    )
    t = time.perf_counter()
    h = pipeline.jalankan(inp, komoditas)
    durasi = time.perf_counter() - t
    assert h.penanaman
    assert durasi < 3.0, f"simulasi 5 ha {durasi:.2f} detik"


def test_seed_dari_id():
    assert risiko.seed_dari("a") == risiko.seed_dari("a")


def test_balik_modal_persentil_dan_horizon(inp, komoditas):
    h = pipeline.jalankan(inp, komoditas)
    r = h.risiko
    H = inp.parameter.horizon_minggu
    assert r.minggu_target == H
    nilai = {a.nama: a.nilai for a in h.ringkasan}
    assert nilai["balik_modal_p50"] == r.balik_p50
    ada = [v for v in (r.balik_p10, r.balik_p50, r.balik_p90) if v is not None]
    assert ada == sorted(ada) and all(0 <= v <= H for v in ada)
    # Putaran yang balik modal dalam horizon konsisten dengan persentil.
    assert r.peluang_balik_modal is not None
    if r.peluang_balik_modal >= 0.9:
        assert r.balik_p90 is not None
    if r.peluang_balik_modal < 0.5:
        assert r.balik_p50 is None


def test_persentil_balik_tanpa_nan():
    inf = float("inf")
    assert risiko.persentil_balik(np.array([17.0, 18, 19, 20, 21, 22, 23, 24, inf, inf])) == (
        17,
        21,
        None,
    )
    assert risiko.persentil_balik(np.full(10, inf)) == (None, None, None)


def test_bobot_cepat_balik_modal_tanpa_minggu_patokan(komoditas):
    # umbi_c panen sekitar minggu ke-17. Dengan patokan minggu ke-12 bobotnya dulu negatif.
    from app.sim import optimasi

    p = Parameter(prioritas=Prioritas.cepat_balik_modal)
    for c in ("daun_a", "umbi_c"):
        b = optimasi.bobot(komoditas[c], p)
        assert b.w_per_m2 > 0, c
        assert "per m² dibagi lama siklus" in b.rumus
