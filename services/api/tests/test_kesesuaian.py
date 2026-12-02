import numpy as np

from app.models.sim import Lingkungan
from app.sim import kesesuaian


def test_trapesium():
    k = (10, 20, 30, 40)
    x = np.array([5, 10, 15, 20, 25, 30, 35, 40, 45])
    assert kesesuaian.trapesium(x, k).tolist() == [0, 0, 0.5, 1, 1, 1, 0.5, 0, 0]


def test_skor_minimum_dan_pembatas(komoditas, lingkungan):
    h = kesesuaian.hitung(komoditas["buah_b"], lingkungan, 12)
    # hujan 200 pada kurva (50, 60, 150, 200) bernilai 0, jadi pembatasnya hujan
    assert h.skor == 0.0
    assert h.faktor_pembatas == "hujan"
    assert not h.lolos


def test_dipaksa_lolos_dengan_tanda(komoditas, lingkungan):
    h = kesesuaian.hitung(komoditas["buah_b"], lingkungan, 12, dipaksa=True)
    assert h.lolos and h.dipaksa


def test_data_tidak_ada(komoditas):
    h = kesesuaian.hitung(komoditas["kosong_d"], Lingkungan(), 1)
    assert h.skor is None
    assert "suhu" not in h.nilai_faktor


def test_ambang(komoditas, lingkungan):
    h = kesesuaian.hitung(komoditas["daun_a"], lingkungan, 1)
    assert h.skor is not None and h.skor >= kesesuaian.AMBANG and h.lolos
