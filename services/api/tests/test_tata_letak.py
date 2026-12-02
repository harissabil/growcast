from shapely.geometry import Polygon
from shapely.ops import unary_union

from app.models.sim import Template, Zona
from app.sim import tata_letak


def test_kode_dan_batas(batas, zona):
    tl = tata_letak.buat(batas, zona)
    assert tl.bedengan
    kodes = [b.kode for b in tl.bedengan]
    assert len(kodes) == len(set(kodes))
    aman = Polygon(batas).buffer(-tata_letak.JARAK_AMAN_M + 1e-3)
    zg = tata_letak.geometri_zona(zona)
    for b in tl.bedengan:
        p = Polygon(b.poligon)
        assert aman.contains(p)
        assert p.intersection(zg).area < 1e-6
        assert b.x1 - b.x0 >= tata_letak.PETAK_MIN_M
        assert b.x1 - b.x0 <= tata_letak.PETAK_MAKS_M + 1e-9


def test_properti_luas(batas, zona):
    tl = tata_letak.buat(batas, zona)
    lahan = Polygon(batas)
    zg = tata_letak.geometri_zona(zona)
    assert tl.luas_bedengan_m2 <= lahan.area - lahan.intersection(zg).area
    gabung = unary_union([Polygon(b.poligon) for b in tl.bedengan])
    assert abs(gabung.area - tl.luas_bedengan_m2) < 1e-2  # tidak tumpang tindih


def test_urutan_baris_utara_petak_barat(batas):
    tl = tata_letak.buat(batas, [])
    per_baris: dict[int, list] = {}
    for b in tl.bedengan:
        r, p = tata_letak.urai_kode(b.kode)
        per_baris.setdefault(r, []).append((p, b))
    rows = sorted(per_baris)
    ys = [per_baris[r][0][1].y for r in rows]
    assert ys == sorted(ys, reverse=True)
    for r in rows:
        xs = [b.x0 for _, b in sorted(per_baris[r], key=lambda t: t[0])]
        assert xs == sorted(xs)


def test_id_stabil_tanpa_perubahan_zona(batas, zona):
    a = tata_letak.buat(batas, zona)
    kunci = a.bedengan[3].kode
    lama = [b.model_copy(update={"dikunci": b.kode == kunci}) for b in a.bedengan]
    b = tata_letak.cocokkan(lama, tata_letak.buat(batas, zona))
    assert [x.kode for x in b.bedengan] == [x.kode for x in a.bedengan]
    assert b.bedengan[3].dikunci


def test_id_unik_saat_zona_ditambah(batas, zona):
    a = tata_letak.buat(batas, zona)
    pohon = Zona(jenis="pohon", pusat=(10.0, 10.0), r=4.0)
    baru = tata_letak.cocokkan(a.bedengan, tata_letak.buat(batas, [*zona, pohon]))
    kode_baru = [x.kode for x in baru.bedengan]
    assert len(kode_baru) == len(set(kode_baru))
    # bedengan jauh dari pohon mempertahankan kode
    lama = {x.kode: x for x in a.bedengan}
    jauh = [x for x in baru.bedengan if abs(x.y - 10.0) > 8]
    assert jauh and all(x.kode in lama and lama[x.kode].x0 == x.x0 for x in jauh)


def test_kontur_saat_curam(batas):
    tl = tata_letak.buat(batas, [], Template.bedengan, lereng_pct=15, arah_lereng_deg=45)
    assert tl.sudut_deg == -45.0
    assert tl.bedengan
    aman = Polygon(batas).buffer(-tata_letak.JARAK_AMAN_M + 1e-3)
    assert all(aman.contains(Polygon(b.poligon)) for b in tl.bedengan)
