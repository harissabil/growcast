from pathlib import Path
from typing import Any

import pytest
import yaml

from app import store
from app.ai import aturan, chat, gemini
from app.ai.model import KeluaranModel, Konten, PanggilanTool

KASUS = yaml.safe_load((Path(__file__).parent / "chat_cases.yaml").read_text(encoding="utf-8"))


def _cocok(kasus: dict[str, Any], hasil: list[PanggilanTool] | str) -> bool:
    if kasus.get("tanya"):
        return isinstance(hasil, str)
    if isinstance(hasil, str) or len(hasil) != 1 or hasil[0].nama != kasus["tool"]:
        return False
    return all(hasil[0].args.get(k) == v for k, v in (kasus.get("args") or {}).items())


def test_jumlah_kasus():
    assert len(KASUS) >= 30


def test_model_aturan_minimal_90_persen():
    salah = [
        k["pesan"] for k in KASUS if not _cocok(k, aturan.tafsir(k["pesan"], k.get("minggu", 0)))
    ]
    assert len(salah) <= len(KASUS) // 10, f"gagal: {salah}"


@pytest.mark.skipif(not gemini.dikonfigurasi(), reason="Gemini belum dikonfigurasi")
def test_model_gemini_minimal_90_persen():  # pragma: no cover - butuh kredensial
    m = gemini.ModelGemini()
    benar = 0
    for k in KASUS:
        k_ = Konten(peran="user", teks=f"[Pesan] {k['pesan']}", minggu=k.get("minggu", 0))
        out = m.giliran(
            chat.SISTEM, [k_], __import__("app.ai.tools", fromlist=["DEFINISI"]).DEFINISI
        )
        benar += _cocok(k, out.panggilan if out.panggilan else (out.teks or ""))
    assert benar >= 27


# ---------------------------------------------------------------- alur demo lewat orkestrator


@pytest.fixture
def lahan(client, batas_lonlat, lingkungan):
    chat.PERCAKAPAN.clear()
    lh = client.post("/lahan", json={"nama": "Uji chat", "batas": batas_lonlat}).json()
    sk = client.post(
        f"/lahan/{lh['id']}/skenario",
        json={"parameter": {"modal": 150_000_000}, "lingkungan": lingkungan.model_dump()},
    ).json()
    return lh["id"], sk["id"]


def kirim(client, lahan_id, sid, pesan, **kw):
    r = client.post(f"/lahan/{lahan_id}/chat", json={"pesan": pesan, "skenario_id": sid, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_alur_demo_chat(client, lahan):
    lid, sid = lahan
    # Chat 1: modal kecil mengubah banyak bedengan -> konfirmasi dulu, skenario aktif belum berubah
    b = kirim(client, lid, sid, "modal saya cuma 5 juta")
    assert b["konfirmasi"] and b["skenario_id"] == sid
    assert "Terapkan" in b["balasan"] and b["saran"] == ["Ya, terapkan", "Batal"]
    assert client.get(f"/lahan/{lid}").json()["skenario_aktif"] == sid  # belum diterapkan
    b = kirim(client, lid, sid, "ya")
    assert b["skenario_id"] != sid and b["balasan"].startswith("Sudah diterapkan")
    assert "Rp" in b["balasan"]
    s1 = b["skenario_id"]
    assert client.get(f"/lahan/{lid}").json()["skenario_aktif"] == s1

    # Chat 2: ganti ke komoditas yang tidak cocok -> peringatan kesesuaian, lalu dipaksa
    scene = client.get(f"/skenario/{s1}/scene").json()
    baris3 = [x["kode"] for x in scene["bedengan"] if x["kode"].startswith("B03")]
    b = kirim(client, lid, s1, "ganti bedengan di baris 3 dengan buah b")
    assert b["konfirmasi"] and "di bawah 0,4" in b["balasan"]
    assert set(b["sorot"]) == set(baris3)
    b = kirim(client, lid, s1, "ya")
    s2 = b["skenario_id"]
    assert s2 != s1
    scene2 = client.get(f"/skenario/{s2}/scene").json()
    assert {p["komoditas"] for p in scene2["penanaman"] if p["kode"] in baris3} == {"buah_b"}

    # Chat 3: banjir tanpa tingkat kerusakan -> ditanya dulu
    b = kirim(client, lid, s2, "lahan kebanjiran minggu 6 di baris 1 sampai 4")
    assert "parah" in b["balasan"] and b["tool"] == [] and b["skenario_id"] == s2
    b = kirim(client, lid, s2, "banjir minggu 6 di baris 1 sampai 4 rusak 70%")
    assert "kerugian Rp" in b["balasan"] and "Tanam ulang" in b["saran"]
    s3 = b["skenario_id"]
    assert b["sorot"]
    b = kirim(client, lid, s3, "Tanam ulang")
    assert b["tool"] == ["pilih_pemulihan"]
    s4 = b["skenario_id"]

    # Bandingkan, jelaskan angka, budidaya tanpa sumber, batalkan
    b = kirim(client, lid, s4, "bandingkan dengan skenario awal")
    assert "menjadi" in b["balasan"]
    b = kirim(client, lid, s4, "kenapa laba P50 segini?")
    assert "Monte Carlo" in b["balasan"] and "asumsi" in b["balasan"]
    b = kirim(client, lid, s4, "kenapa daun saya berlubang?")
    assert "penyuluh" in b["balasan"]
    b = kirim(client, lid, s4, "batalkan perubahan terakhir")
    assert b["skenario_id"] == s3

    riwayat = client.get(f"/lahan/{lid}/chat").json()
    assert len(riwayat) >= 20 and riwayat[0]["peran"] == "user"


def test_tolak_konfirmasi(client, lahan):
    lid, sid = lahan
    b = kirim(client, lid, sid, "modal saya cuma 5 juta")
    assert b["konfirmasi"]
    b = kirim(client, lid, sid, "batal")
    assert b["skenario_id"] == sid and "dibatalkan" in b["balasan"]


def test_komoditas_tanpa_data_ditolak(client, lahan):
    lid, sid = lahan
    b = kirim(client, lid, sid, "ganti baris 2 dengan kosong d")
    assert "belum bisa dipilih" in b["balasan"] and b["skenario_id"] == sid


def test_skenario_lahan_lain_ditolak(client, lahan, batas_lonlat):
    lid, sid = lahan
    lain = client.post("/lahan", json={"nama": "Lain", "batas": batas_lonlat}).json()
    r = client.post(f"/lahan/{lain['id']}/chat", json={"pesan": "halo", "skenario_id": sid})
    assert r.status_code == 422


class ModelPalsu:
    """Meniru model yang memanggil tool lalu menjelaskan hasilnya."""

    nama = "gemini"

    def __init__(self) -> None:
        self.dilihat: list[list[Konten]] = []

    def giliran(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> KeluaranModel:
        self.dilihat.append(list(konten))
        if konten[-1].peran == "tool":
            return KeluaranModel(teks=f"Penjelasan: {konten[-1].teks}")
        return KeluaranModel(
            panggilan=[PanggilanTool(nama="jelaskan_angka", args={"nama": "modal_awal"})]
        )


def test_loop_tool_dengan_model(lahan):
    lid, sid = lahan
    m = ModelPalsu()
    b = chat.giliran(lid, chat.Masuk(pesan="modal awal dari mana?", skenario_id=sid), model=m)
    assert b.balasan.startswith("Penjelasan: Modal awal Rp")
    assert b.tool == ["jelaskan_angka"] and b.model == "gemini"
    # konteks lahan dan skenario ikut dikirim ke model
    assert "[Konteks]" in (m.dilihat[0][-1].teks or "") and "Skenario aktif" in (
        m.dilihat[0][-1].teks or ""
    )


class ModelRusak:
    nama = "gemini"

    def giliran(self, *a: Any) -> KeluaranModel:
        raise RuntimeError("jaringan putus")


def test_model_gagal_jatuh_ke_aturan(lahan):
    lid, sid = lahan
    b = chat.giliran(lid, chat.Masuk(pesan="minggu ini saya harus ngapain?", skenario_id=sid, minggu=3),
                     model=ModelRusak())  # fmt: skip
    assert b.model == "aturan" and b.tool == ["jadwal_minggu"] and "Minggu ke-3" in b.balasan


def test_tanpa_konfigurasi_pakai_aturan(monkeypatch):
    monkeypatch.delenv("GROWCAST_GEMINI_MODEL", raising=False)
    assert chat.pilih_model(chat.Percakapan()).nama == "aturan"
    assert store.komoditas  # store tetap bisa dipakai


# ---------------------------------------------------------------- perilaku agen (pertanyaan vs perintah)


def test_rekomendasi_komoditas_tidak_mengubah_skenario(client, lahan):
    lid, sid = lahan
    sk = store.SKENARIO[sid]
    ditanam = next(iter(sk.hasil.alokasi.luas_m2))
    nama = store.komoditas()[ditanam].nama.lower()
    b = kirim(client, lid, sid, f"tanaman lain apa yang cocok untuk menggantikan {nama}?")
    assert b["tool"] == ["rekomendasi_komoditas"] and not b["konfirmasi"]
    assert b["skenario_id"] == sid and "per 100 m²" in b["balasan"]
    assert f"selain {store.komoditas()[ditanam].nama}" in b["balasan"]
    # Daftar berasal dari mesin simulasi dan bisa ditelusuri.
    h = chat.tools.jalankan(
        "rekomendasi_komoditas",
        {"kecuali": [ditanam]},
        chat.tools.Konteks(lahan_id=lid, skenario_id=sid),
    )
    assert h.data["rumus_laba"] and all(k["id"] != ditanam for k in h.data["komoditas"])
    assert all(k["skor"] >= 0.4 for k in h.data["komoditas"])


class ModelGegabah:
    """Meniru model yang langsung memanggil tool pengubah untuk sebuah pertanyaan."""

    nama = "gemini"

    def __init__(self, kode: str, komoditas: str) -> None:
        self.kode = kode
        self.komoditas = komoditas
        self.dilihat: list[list[Konten]] = []

    def giliran(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> KeluaranModel:
        self.dilihat.append(list(konten))
        if konten[-1].peran == "tool":
            return KeluaranModel(teks="Sudah.")
        return KeluaranModel(
            panggilan=[
                PanggilanTool(
                    nama="ganti_komoditas",
                    args={
                        "kode": [self.kode],
                        "komoditas": self.komoditas,
                        "paksa": True,
                    },  # diabaikan
                )
            ]
        )


def _bedengan_dan_pengganti(sid: str, cocok: bool = True) -> tuple[str, str]:
    """Bedengan pertama dan komoditas pengganti yang lolos (atau tidak lolos) kesesuaian."""
    sk = store.SKENARIO[sid]
    kode = sk.hasil.tata_letak.bedengan[0].kode
    kat = store.komoditas()
    tujuan = next(
        c
        for c, h in sk.hasil.kesesuaian.items()
        if h.lolos == cocok and kat[c].bisa_dipilih and c != sk.hasil.alokasi.alokasi.get(kode)
    )
    return kode, tujuan


def test_pertanyaan_tidak_langsung_mengubah_skenario(client, lahan):
    lid, sid = lahan
    kode, tujuan = _bedengan_dan_pengganti(sid)
    m = ModelGegabah(kode, tujuan)
    b = chat.giliran(
        lid, chat.Masuk(pesan=f"bisakah {kode} ditanami {tujuan}?", skenario_id=sid), model=m
    )
    # Satu bedengan saja (di bawah ambang 30%), tetapi karena pesannya pertanyaan, tetap ditahan.
    assert b.konfirmasi and b.skenario_id == sid and "Terapkan" in b.balasan
    assert client.get(f"/lahan/{lid}").json()["skenario_aktif"] == sid

    # User tidak menjawab dan bertanya hal lain: konfirmasi dianggap batal, dan model diberi tahu.
    m2 = ModelPalsu()
    b = chat.giliran(lid, chat.Masuk(pesan="modal awal dari mana?", skenario_id=sid), model=m2)
    assert not b.konfirmasi and b.skenario_id == sid
    assert chat.PERCAKAPAN[lid].tertunda is None
    riwayat = "\n".join(k.teks or "" for k in m2.dilihat[0])
    assert "[Catatan sistem]" in riwayat and chat.CATATAN_ABAI in riwayat
    assert "ganti_komoditas" in riwayat


def test_perintah_tegas_tetap_langsung_diterapkan(client, lahan):
    lid, sid = lahan
    kode, tujuan = _bedengan_dan_pengganti(sid)
    b = chat.giliran(
        lid,
        chat.Masuk(pesan=f"ganti {kode} dengan {tujuan}", skenario_id=sid),
        model=ModelGegabah(kode, tujuan),
    )
    assert not b.konfirmasi and b.skenario_id != sid


def test_batal_tercatat_di_riwayat(client, lahan):
    lid, sid = lahan
    kirim(client, lid, sid, "modal saya cuma 5 juta")
    kirim(client, lid, sid, "batal")
    p = chat.PERCAKAPAN[lid]
    p.pesan.append(p.pesan[-1].model_copy(update={"peran": "user", "isi": "halo"}))
    teks = "\n".join(k.teks or "" for k in chat._riwayat(p))
    assert chat.CATATAN_TOLAK in teks


def test_jendela_riwayat_dimulai_dari_user():
    p = chat.Percakapan()
    for i in range(15):
        p.pesan.append(
            chat.PesanChat(
                peran="user" if i % 2 == 0 else "asisten", isi=str(i), dibuat=store.sekarang()
            )
        )
    k = chat._riwayat(p)
    assert k[0].teks and k[0].teks.startswith("[Ringkasan]")
    peran = [x.peran for x in k]
    assert all(a != b for a, b in zip(peran, peran[1:], strict=False))


def test_penanda_internal_dibuang():
    teks = "Kubis cocok.\n[Catatan sistem] tool dipanggil: x.\n[Konteks] Lahan A"
    assert chat.bersihkan(teks) == "Kubis cocok."


def test_model_tidak_bisa_memaksa_komoditas_tidak_cocok(client, lahan):
    lid, sid = lahan
    kode, tujuan = _bedengan_dan_pengganti(sid, cocok=False)
    b = chat.giliran(
        lid,
        chat.Masuk(pesan=f"ganti {kode} dengan {tujuan}", skenario_id=sid),
        model=ModelGegabah(kode, tujuan),
    )
    # paksa=true dari model diabaikan: peringatan kesesuaian tetap muncul.
    assert b.konfirmasi and "di bawah 0,4" in b.balasan and b.skenario_id == sid


@pytest.mark.parametrize(
    ("pesan", "harapan"),
    [
        ("ya", True),
        ("Ya, terapkan", True),
        ("oke terapkan saja", True),
        ("ya tapi hanya baris 3", False),
        ("ya ganti semua kentang dengan kubis", False),
        ("tanaman lain apa yang cocok?", False),
    ],
)
def test_persetujuan_polos(pesan, harapan):
    assert chat.setuju(pesan) is harapan


class GeminiStreamPalsu(gemini.ModelGemini):
    """Model stream yang menulis kalimat dulu lalu memanggil tool pengubah."""

    def __init__(self, kode: str, komoditas: str) -> None:  # tanpa klien Vertex
        self.kode = kode
        self.komoditas = komoditas

    def giliran_stream(self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]):  # type: ignore[override]
        yield ("delta", "Baik, saya ganti sekarang.")
        yield (
            "done",
            KeluaranModel(
                teks="Baik, saya ganti sekarang.",
                panggilan=[
                    PanggilanTool(
                        nama="ganti_komoditas",
                        args={"kode": [self.kode], "komoditas": self.komoditas},
                    )
                ],
            ),
        )


def test_stream_menghapus_teks_sebelum_tool(client, lahan):
    lid, sid = lahan
    kode, tujuan = _bedengan_dan_pengganti(sid)
    keluaran = list(
        chat.giliran_stream(
            lid,
            chat.Masuk(pesan=f"apakah {kode} bisa diganti {tujuan}?", skenario_id=sid),
            model=GeminiStreamPalsu(kode, tujuan),
        )
    )
    jenis = [t for t, _ in keluaran]
    # Teks awal dikirim, lalu dihapus sebelum konfirmasi tampil.
    assert jenis[0] == "delta" and "reset" in jenis
    assert jenis.index("reset") < len(jenis) - 2
    akhir = keluaran[-1][1]
    assert isinstance(akhir, chat.Balasan) and akhir.konfirmasi
    assert "Baik, saya ganti" not in akhir.balasan


def test_sse_reset_dikirim(client, lahan, monkeypatch):
    lid, sid = lahan
    kode, tujuan = _bedengan_dan_pengganti(sid)
    monkeypatch.setattr(chat, "pilih_model", lambda p: GeminiStreamPalsu(kode, tujuan))
    r = client.post(
        f"/lahan/{lid}/chat/stream",
        json={"pesan": f"bisakah {kode} ditanami {tujuan}?", "skenario_id": sid},
    )
    assert r.status_code == 200
    assert "event: reset" in r.text and "event: done" in r.text


def test_tanda_pisah_panjang_dibuang():
    assert chat.bersihkan("umur 100–120 hari") == "umur 100 sampai 120 hari"
    assert chat.bersihkan("kubis — cocok") == "kubis, cocok"


def test_rekomendasi_menyebut_skor_dan_pembatas_yang_kurang_cocok(client, lahan):
    lid, sid = lahan
    h = chat.tools.jalankan(
        "rekomendasi_komoditas", {}, chat.tools.Konteks(lahan_id=lid, skenario_id=sid)
    )
    for k in h.data["kurang_cocok"]:
        assert k["skor"] < 0.4 and "nama" in k
    if h.data["kurang_cocok"]:
        assert "paling mendekati" in h.teks
