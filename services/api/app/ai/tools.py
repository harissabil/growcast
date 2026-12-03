"""Tool chatbot (PRD bagian Chatbot). Semua angka berasal dari mesin simulasi.

Setiap tool menerima argumen dari model dan konteks giliran, lalu mengembalikan
`HasilTool`: data untuk model, teks ringkas deterministik, bedengan yang disorot,
dan skenario baru bila ada perubahan. Aturan konfirmasi ditegakkan di sini, bukan
diserahkan ke model.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from pydantic import BaseModel, Field

from app import aksi, layanan, store
from app.ai import format as f
from app.ai import pengetahuan
from app.models.sim import JenisKejadian, Komoditas, ModelPengelolaan, StatusBedengan
from app.sim import kesesuaian, keuangan, optimasi

AMBANG_KONFIRMASI = 0.3
LABEL_ANGKA = {
    "modal_awal": "modal awal",
    "panen_pertama": "panen pertama",
    "laba_p50": "laba P50",
    "laba_p10": "laba P10",
    "laba_p90": "laba P90",
    "laba_harapan": "laba harapan",
    "minggu_balik_modal": "balik modal tanpa variasi harga dan hasil",
    "balik_modal_p50": "perkiraan balik modal",
    "balik_modal_p10": "balik modal P10",
    "balik_modal_p90": "balik modal P90",
    "peluang_balik_modal": "peluang modal kembali dalam horizon",
    "modal_tambahan": "modal tambahan",
    "rasio_rc": "rasio penerimaan terhadap biaya",
}
ALIAS_KOMODITAS = {
    "cabai": "cabai_merah_keriting",
    "cabe": "cabai_merah_keriting",
    "cabai merah": "cabai_merah_keriting",
    "cabe merah": "cabai_merah_keriting",
    "cabe rawit": "cabai_rawit",
    "rawit": "cabai_rawit",
    "caisim": "sawi",
    "petsai": "sawi",
    "selada": "selada_keriting",
    "kol": "kubis",
    "kembang kol": "kembang_kol",
    "kacang panjang": "kacang_panjang",
    "padi": "padi_sawah",
    "terong": "terung",
    "timun": "mentimun",
}
MODEL_LABEL = {
    ModelPengelolaan.kelola_sendiri: "kelola sendiri",
    ModelPengelolaan.bagi_hasil: "bagi hasil",
    ModelPengelolaan.sewa: "sewakan",
}


class Konteks(BaseModel):
    lahan_id: str
    skenario_id: str
    minggu: int = 0
    terpilih: list[str] = Field(default_factory=list)


class Konfirmasi(BaseModel):
    pertanyaan: str
    skenario_id: str | None = None  # skenario siap diaktifkan
    tool: str | None = None  # atau tool yang dijalankan ulang dengan argumen berikut
    args: dict[str, Any] = Field(default_factory=dict)
    sorot: list[str] = Field(default_factory=list)


class HasilTool(BaseModel):
    nama: str
    teks: str
    data: dict[str, Any] = Field(default_factory=dict)
    sorot: list[str] = Field(default_factory=list)
    skenario_baru: str | None = None
    konfirmasi: Konfirmasi | None = None
    saran: list[str] = Field(default_factory=list)


# ------------------------------------------------------------------ definisi untuk model

_SELEKSI: dict[str, Any] = {
    "kode": {
        "type": "array",
        "items": {"type": "string"},
        "description": "ID bedengan, contoh B07-2",
    },
    "baris_dari": {"type": "integer", "description": "nomor baris awal (dari utara)"},
    "baris_sampai": {"type": "integer", "description": "nomor baris akhir"},
    "komoditas_sekarang": {
        "type": "string",
        "description": "hanya bedengan yang sedang ditanami komoditas ini",
    },
    "terpilih": {"type": "boolean", "description": "pakai bedengan yang sedang dipilih user di 3D"},
}


def _obj(props: dict[str, Any], wajib: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": wajib or []}


DEFINISI: list[dict[str, Any]] = [
    {
        "name": "pilih_bedengan",
        "description": "Cari dan sorot bedengan di 3D menurut ID, rentang baris, komoditas, atau pilihan user. Hanya membaca.",
        "parameters": _obj(dict(_SELEKSI)),
    },
    {
        "name": "ganti_komoditas",
        "description": (
            "MENGUBAH skenario: ganti komoditas di bedengan tertentu, bedengan yang diubah menjadi terkunci. "
            "Panggil hanya bila user memerintahkan penggantian dengan komoditas tujuan yang jelas. "
            "Komoditas dengan skor kesesuaian rendah otomatis meminta persetujuan user."
        ),
        "parameters": _obj(
            {**_SELEKSI, "komoditas": {"type": "string"}},
            ["komoditas"],
        ),
    },
    {
        "name": "atur_status_bedengan",
        "description": "MENGUBAH skenario: ubah status bedengan untuk rentang minggu: aktif, bera, tidak_bisa_dipakai, dikeluarkan.",
        "parameters": _obj(
            {
                **_SELEKSI,
                "status": {"type": "string", "enum": [s.value for s in StatusBedengan]},
                "dari": {"type": "integer"},
                "sampai": {"type": "integer"},
                "alasan": {"type": "string"},
            },
            ["status", "dari", "sampai"],
        ),
    },
    {
        "name": "ubah_parameter",
        "description": "MENGUBAH skenario: ubah modal, prioritas, model pengelolaan, porsi bagi hasil, harga sewa, atau harga jual, lalu optimasi ulang. Hanya bila user menyebut nilai barunya.",
        "parameters": _obj(
            {
                "modal": {"type": "number", "description": "rupiah"},
                "prioritas": {
                    "type": "string",
                    "enum": ["laba_total", "cepat_balik_modal", "risiko_rendah"],
                },
                "model": {"type": "string", "enum": [m.value for m in ModelPengelolaan]},
                "porsi_pemilik": {"type": "number", "description": "0 sampai 1"},
                "harga_sewa_ha_tahun": {"type": "number"},
                "harga_jual": {
                    "type": "array",
                    "items": _obj(
                        {"komoditas": {"type": "string"}, "harga_kg": {"type": "number"}},
                        ["komoditas", "harga_kg"],
                    ),
                },
            }
        ),
    },
    {
        "name": "suntik_kejadian",
        "description": "MENGUBAH skenario: masukkan kejadian (banjir, kekeringan, hama, penyakit, harga anjlok, lain-lain) di bedengan dan minggu tertentu. Tanyakan minggu dan tingkat kerusakan bila user tidak menyebutnya; jangan menebak.",
        "parameters": _obj(
            {
                **_SELEKSI,
                "jenis": {"type": "string", "enum": [j.value for j in JenisKejadian]},
                "minggu": {"type": "integer"},
                "kerusakan_pct": {"type": "number", "description": "0 sampai 100"},
                "komoditas": {"type": "string", "description": "untuk harga anjlok"},
            },
            ["jenis", "minggu", "kerusakan_pct"],
        ),
    },
    {
        "name": "pilih_pemulihan",
        "description": "MENGUBAH skenario: pilih pemulihan setelah kejadian: tanam_ulang, ganti_cepat, atau bera.",
        "parameters": _obj(
            {
                "kejadian_id": {"type": "string"},
                "pilihan": {"type": "string", "enum": ["tanam_ulang", "ganti_cepat", "bera"]},
            },
            ["pilihan"],
        ),
    },
    {
        "name": "optimasi_ulang",
        "description": "MENGUBAH skenario: hitung ulang alokasi komoditas. Bedengan terkunci dipertahankan bila pertahankan_kunci benar.",
        "parameters": _obj({"pertahankan_kunci": {"type": "boolean"}}),
    },
    {
        "name": "bandingkan_skenario",
        "description": "Bandingkan dua skenario. Kosongkan untuk membandingkan skenario aktif dengan induknya; isi 'awal' untuk skenario pertama.",
        "parameters": _obj({"skenario_a": {"type": "string"}, "skenario_b": {"type": "string"}}),
    },
    {
        "name": "jelaskan_angka",
        "description": "Nilai, rumus, dan sumber data sebuah angka di layar, contoh laba_p50, modal_awal, balik_modal_p50, peluang_balik_modal. Hanya membaca.",
        "parameters": _obj({"nama": {"type": "string"}}, ["nama"]),
    },
    {
        "name": "rekomendasi_komoditas",
        "description": (
            "Daftar komoditas yang cocok di lahan ini, diurutkan menurut prioritas skenario, "
            "dengan skor kesesuaian dan perkiraan laba per 100 m². Pakai untuk pertanyaan seperti "
            "'tanaman apa yang cocok', 'pengganti kentang apa', 'list komoditas selain X'. "
            "Hanya membaca, tidak mengubah skenario."
        ),
        "parameters": _obj(
            {
                "kecuali": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "komoditas yang tidak ikut ditampilkan, contoh komoditas yang mau diganti",
                },
                "jumlah": {"type": "integer", "description": "jumlah maksimal, default 5"},
            }
        ),
    },
    {
        "name": "kesesuaian_komoditas",
        "description": "Skor kesesuaian SATU komoditas di lahan ini beserta faktor pembatasnya. Untuk daftar beberapa komoditas pakai rekomendasi_komoditas.",
        "parameters": _obj({"komoditas": {"type": "string"}}, ["komoditas"]),
    },
    {
        "name": "jadwal_minggu",
        "description": "Daftar pekerjaan per bedengan pada minggu tertentu (default minggu yang sedang dilihat).",
        "parameters": _obj({"minggu": {"type": "integer"}}),
    },
    {
        "name": "cari_pengetahuan",
        "description": "Cari kutipan juknis resmi Kementan untuk pertanyaan budidaya (hama, penyakit, pupuk, cara tanam, panen). Wajib dipakai untuk pertanyaan budidaya; jawab hanya dari kutipan dan sebut sumbernya.",
        "parameters": _obj({"pertanyaan": {"type": "string"}}, ["pertanyaan"]),
    },
    {
        "name": "batalkan_perubahan",
        "description": "MENGUBAH skenario aktif: kembali ke skenario sebelum perubahan terakhir.",
        "parameters": _obj({}),
    },
]

MENGUBAH = {
    "ganti_komoditas",
    "atur_status_bedengan",
    "ubah_parameter",
    "suntik_kejadian",
    "pilih_pemulihan",
    "optimasi_ulang",
}


# ------------------------------------------------------------------ bantuan


class ToolGagalError(Exception):
    """Argumen tidak bisa dijalankan. Pesannya ditampilkan ke user apa adanya."""


def _sk(ctx: Konteks) -> store.Skenario:
    sk = store.SKENARIO.get(ctx.skenario_id)
    if sk is None:
        raise ToolGagalError("Skenario aktif tidak ditemukan.")
    return sk


def cari_komoditas(teks: str | None) -> Komoditas:
    if not teks:
        raise ToolGagalError("Komoditas belum disebut.")
    kat = store.komoditas()
    t = re.sub(r"\s+", " ", teks.strip().lower().replace("_", " "))
    kid = t.replace(" ", "_")
    if kid in kat:
        return kat[kid]
    if t in ALIAS_KOMODITAS:
        return kat[ALIAS_KOMODITAS[t]]
    cocok = [k for k in kat.values() if t in k.nama.lower() or k.nama.lower() in t]
    if len(cocok) == 1:
        return cocok[0]
    if cocok:
        raise ToolGagalError(f"Komoditas mana yang dimaksud: {', '.join(k.nama for k in cocok)}?")
    raise ToolGagalError(f"Komoditas {teks} tidak ada di daftar 25 komoditas.")


def pilih(args: dict[str, Any], ctx: Konteks) -> list[str]:
    sk = _sk(ctx)
    semua = [b.kode for b in sk.hasil.tata_letak.bedengan]
    hasil = set(semua)
    dipakai = False
    if args.get("terpilih"):
        hasil &= set(ctx.terpilih)
        dipakai = True
        if not ctx.terpilih:
            raise ToolGagalError("Belum ada bedengan yang dipilih di 3D.")
    if args.get("kode"):
        hasil &= {k.upper() for k in args["kode"]}
        dipakai = True
    if args.get("baris_dari") is not None:
        a = int(args["baris_dari"])
        b = int(args.get("baris_sampai") or a)
        hasil &= {k for k in semua if a <= int(k[1:3]) <= b}
        dipakai = True
    if args.get("komoditas_sekarang"):
        kom = cari_komoditas(args["komoditas_sekarang"]).id
        alok = sk.hasil.alokasi.alokasi
        hasil &= {k for k in semua if alok.get(k) == kom}
        dipakai = True
    if not dipakai:
        if ctx.terpilih:
            return sorted(set(ctx.terpilih) & set(semua))
        raise ToolGagalError("Bedengan mana yang dimaksud? Sebut baris, ID, atau pilih di 3D.")
    if not hasil:
        if args.get("komoditas_sekarang"):
            nama = cari_komoditas(args["komoditas_sekarang"]).nama
            raise ToolGagalError(f"Tidak ada bedengan yang sedang ditanami {nama} di skenario ini.")
        raise ToolGagalError("Tidak ada bedengan yang cocok dengan kriteria itu.")
    return sorted(hasil)


def kalimat_selisih(sel: list[aksi.Selisih], maks: int = 3) -> str:
    """Maksimal 3 angka paling terdampak, dengan arahnya."""
    calon = []
    for s in sel:
        if s.nama not in (
            "modal_awal",
            "laba_p50",
            "panen_pertama",
            "balik_modal_p50",
            "modal_tambahan",
        ):
            continue
        if s.lama == s.baru:
            continue
        if s.nama in ("panen_pertama", "balik_modal_p50"):
            if s.lama is None or s.baru is None:
                bobot = 1.0
            else:
                bobot = abs(s.baru - s.lama) / max(abs(s.lama), 1)
            calon.append((bobot, s))
        elif s.lama is not None and s.baru is not None:
            calon.append((abs(s.baru - s.lama) / max(abs(s.lama), 1e5), s))
    calon.sort(key=lambda t: -t[0])
    bagian = []
    for _, s in calon[:maks]:
        label = LABEL_ANGKA[s.nama]
        if s.nama in ("panen_pertama", "balik_modal_p50"):
            arah = "mundur" if (s.baru or 999) > (s.lama or 0) else "maju"
            bagian.append(f"{label} {arah} dari {f.minggu(s.lama)} ke {f.minggu(s.baru)}")
        else:
            assert s.lama is not None and s.baru is not None
            arah = "naik" if s.baru > s.lama else "turun"
            bagian.append(
                f"{label} {arah} {f.rupiah(abs(s.baru - s.lama))} jadi {f.rupiah(s.baru)}"
            )
    if not bagian:
        return "Angka ringkasan tidak berubah."
    teks = ", ".join(bagian)
    return teks[0].upper() + teks[1:] + "."


def bedengan_berubah(induk: store.Skenario, anak: store.Skenario) -> list[str]:
    a, b = induk.hasil.alokasi.alokasi, anak.hasil.alokasi.alokasi
    kode = {x.kode for x in anak.hasil.tata_letak.bedengan}
    ubah = {k for k in kode if a.get(k) != b.get(k)}
    lama = {(s.kode, s.status, s.dari, s.sampai) for s in induk.hasil.status}
    ubah |= {s.kode for s in anak.hasil.status if (s.kode, s.status, s.dari, s.sampai) not in lama}
    return sorted(ubah)


def _terapkan(
    ctx: Konteks,
    body: aksi.Aksi,
    judul: str,
    dikonfirmasi: bool,
    paksa_konfirmasi: str | None = None,
) -> HasilTool:
    induk = _sk(ctx)
    try:
        anak, sel, ev, _ = layanan.jalankan_aksi(induk, body)
    except ValueError as e:
        raise ToolGagalError(str(e)) from e
    berubah = bedengan_berubah(induk, anak)
    total = max(1, len(anak.hasil.tata_letak.bedengan))
    teks = f"{judul} {kalimat_selisih(sel)}"
    if anak.hasil.peringatan and anak.hasil.peringatan != induk.hasil.peringatan:
        teks += f" Perhatian: {anak.hasil.peringatan[0]}."
    data: dict[str, Any] = {
        "skenario_baru": anak.id,
        "selisih": [s.model_dump() for s in sel],
        "bedengan_berubah": len(berubah),
        "total_bedengan": total,
    }
    hasil = HasilTool(
        nama=body.tool, teks=teks, data=data, sorot=berubah[:500], skenario_baru=anak.id
    )
    if ev is not None:
        hasil.data["evaluasi_kejadian"] = ev.model_dump()
    alasan = paksa_konfirmasi
    if alasan is None and len(berubah) / total > AMBANG_KONFIRMASI:
        alasan = f"Perubahan ini menyentuh {len(berubah)} dari {total} bedengan ({f.persen(len(berubah) / total)})."
    if alasan and not dikonfirmasi:
        hasil.skenario_baru = None
        hasil.konfirmasi = Konfirmasi(
            pertanyaan=f"{alasan} Hasilnya: {kalimat_selisih(sel)} Terapkan perubahan ini?",
            skenario_id=anak.id,
            sorot=berubah[:500],
        )
        hasil.teks = hasil.konfirmasi.pertanyaan
    return hasil


# ------------------------------------------------------------------ implementasi tool


def t_pilih_bedengan(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    kode = pilih(args, ctx)
    return HasilTool(
        nama="pilih_bedengan",
        teks=f"Bedengan yang dimaksud: {f.daftar_kode(kode)}. Sudah disorot di 3D.",
        data={"kode": kode},
        sorot=kode,
    )


def t_ganti_komoditas(args: dict[str, Any], ctx: Konteks, dikonfirmasi: bool) -> HasilTool:
    k = cari_komoditas(args.get("komoditas"))
    if not k.bisa_dipilih:
        raise ToolGagalError(
            f"{k.nama} belum bisa dipilih: data {', '.join(k.data_kurang)} belum tersedia."
        )
    kode = pilih(args, ctx)
    sk = _sk(ctx)
    ks = sk.hasil.kesesuaian.get(k.id)
    # Model tidak bisa memaksa sendiri: peringatan kesesuaian hanya dilewati setelah user setuju.
    paksa = dikonfirmasi
    if ks is not None and ks.skor is not None and ks.skor < kesesuaian.AMBANG and not paksa:
        pembatas = kesesuaian.NAMA_FAKTOR.get(ks.faktor_pembatas or "", ks.faktor_pembatas)
        return HasilTool(
            nama="ganti_komoditas",
            teks="",
            sorot=kode,
            konfirmasi=Konfirmasi(
                pertanyaan=(
                    f"Skor kesesuaian {k.nama} di lahan ini {f.angka(ks.skor, 2)}, di bawah 0,4, "
                    f"karena {pembatas} tidak cocok. Tetap ganti {f.daftar_kode(kode)} ke {k.nama}?"
                ),
                tool="ganti_komoditas",
                args={**args, "kode": kode, "paksa": True},
                sorot=kode,
            ),
        )
    body = aksi.GantiKomoditas(kode=kode, komoditas=k.id, paksa=paksa)
    return _terapkan(ctx, body, f"{f.daftar_kode(kode)} diganti ke {k.nama}.", dikonfirmasi)


def t_atur_status(args: dict[str, Any], ctx: Konteks, dikonfirmasi: bool) -> HasilTool:
    kode = pilih(args, ctx)
    status = StatusBedengan(args["status"])
    body = aksi.AturStatus(
        kode=kode, status=status, dari=int(args["dari"]), sampai=int(args["sampai"]),
        alasan=str(args.get("alasan") or ""),
    )  # fmt: skip
    judul = (
        f"{f.daftar_kode(kode)} ditandai {status.value.replace('_', ' ')} "
        f"minggu {body.dari} sampai {body.sampai}."
    )
    return _terapkan(ctx, body, judul, dikonfirmasi)


def t_ubah_parameter(args: dict[str, Any], ctx: Konteks, dikonfirmasi: bool) -> HasilTool:
    harga: dict[str, float] = {}
    for h in args.get("harga_jual") or []:
        harga[cari_komoditas(h.get("komoditas")).id] = float(h["harga_kg"])
    body = aksi.UbahParameter(
        modal=args.get("modal"),
        prioritas=args.get("prioritas"),
        model=args.get("model"),
        porsi_pemilik=args.get("porsi_pemilik"),
        harga_sewa_ha_tahun=args.get("harga_sewa_ha_tahun"),
        harga_jual=harga or None,
    )
    bagian = []
    if body.modal is not None:
        bagian.append(f"modal jadi {f.rupiah(body.modal)}")
    if body.prioritas is not None:
        bagian.append(f"prioritas jadi {body.prioritas.value.replace('_', ' ')}")
    if body.model is not None:
        bagian.append(f"model pengelolaan jadi {MODEL_LABEL[body.model]}")
    if body.porsi_pemilik is not None:
        bagian.append(f"porsi pemilik jadi {f.persen(body.porsi_pemilik)}")
    if body.harga_sewa_ha_tahun is not None:
        bagian.append(f"harga sewa jadi {f.rupiah(body.harga_sewa_ha_tahun)} per ha per tahun")
    for kid, v in harga.items():
        bagian.append(f"harga {store.komoditas()[kid].nama} jadi {f.rupiah(v)} per kg")
    if not bagian:
        raise ToolGagalError("Parameter apa yang mau diubah?")
    judul = "Sudah dihitung ulang dengan " + ", ".join(bagian) + "."
    ganti_model = body.model is not None and body.model != _sk(ctx).input.parameter.model
    h = _terapkan(
        ctx, body, judul, dikonfirmasi,
        paksa_konfirmasi="Model pengelolaan akan diganti." if ganti_model else None,
    )  # fmt: skip
    sk_baru = store.SKENARIO.get(
        h.skenario_baru or ((h.konfirmasi.skenario_id or "") if h.konfirmasi else "")
    )
    if (
        sk_baru
        and sk_baru.hasil.alokasi.belum_ditanami
        and sk_baru.hasil.alokasi.modal_tambahan > 0
    ):
        tambahan = (
            f" {len(sk_baru.hasil.alokasi.belum_ditanami)} bedengan belum ditanami; "
            f"butuh tambahan modal sekitar {f.rupiah(sk_baru.hasil.alokasi.modal_tambahan)} untuk menanami semuanya."
        )
        if h.konfirmasi:
            h.konfirmasi.pertanyaan = h.konfirmasi.pertanyaan.replace(
                " Terapkan", tambahan + " Terapkan"
            )
            h.teks = h.konfirmasi.pertanyaan
        else:
            h.teks += tambahan
    if body.modal is not None:
        h.teks += " Angka ini simulasi dari data publik, bukan nasihat keuangan."
    return h


def t_suntik_kejadian(args: dict[str, Any], ctx: Konteks, dikonfirmasi: bool) -> HasilTool:
    jenis = JenisKejadian(args["jenis"])
    kode = (
        [] if jenis == JenisKejadian.harga_anjlok and not _ada_seleksi(args) else pilih(args, ctx)
    )
    kom = cari_komoditas(args["komoditas"]).id if args.get("komoditas") else None
    body = aksi.SuntikKejadian(
        jenis=jenis, kode=kode, komoditas=kom, minggu=int(args["minggu"]),
        kerusakan_pct=float(args["kerusakan_pct"]),
    )  # fmt: skip
    induk = _sk(ctx)
    try:
        anak, sel, ev, _ = layanan.jalankan_aksi(induk, body)
    except ValueError as e:
        raise ToolGagalError(str(e)) from e
    assert ev is not None
    nama = jenis.value.replace("_", " ")
    sasaran = f" di {f.daftar_kode(kode)}" if kode else ""
    teks = (
        f"{nama.capitalize()} minggu {body.minggu}{sasaran} dengan kerusakan "
        f"{f.angka(body.kerusakan_pct, 0)}%: kerugian {f.rupiah(ev.kerugian)}, "
        f"{len(ev.bedengan_terdampak)} bedengan terdampak."
    )
    label = {
        "tanam_ulang": "Tanam ulang",
        "ganti_cepat": "Ganti komoditas cepat",
        "bera": "Istirahatkan (bera)",
    }
    saran = []
    if ev.pilihan:
        teks += " Pilihan pemulihan:"
        for i, p in enumerate(ev.pilihan, 1):
            pengganti = ""
            if p.komoditas_pengganti:
                pengganti = f" dengan {store.komoditas()[p.komoditas_pengganti].nama}"
            arah = "naik" if p.selisih_laba_harapan >= 0 else "turun"
            teks += (
                f" {i}) {label[p.pilihan].lower()}{pengganti}: laba harapan {arah} "
                f"{f.rupiah(abs(p.selisih_laba_harapan))} dibanding dibiarkan, balik modal "
                f"{f.minggu(p.minggu_balik_modal)}."
            )
            saran.append(label[p.pilihan])
    if not any(p.pilihan == "ganti_cepat" for p in ev.pilihan):
        teks += " Ganti komoditas cepat tidak tersedia: belum ada komoditas panen 35 hari atau kurang yang datanya lengkap."
    return HasilTool(
        nama="suntik_kejadian",
        teks=teks,
        data={
            "skenario_baru": anak.id,
            "kejadian_id": anak.input.kejadian[-1].id,
            "evaluasi": ev.model_dump(),
        },
        sorot=ev.bedengan_terdampak,
        skenario_baru=anak.id,
        saran=saran,
    )


def _ada_seleksi(args: dict[str, Any]) -> bool:
    return any(args.get(k) not in (None, [], False) for k in _SELEKSI)


def t_pilih_pemulihan(args: dict[str, Any], ctx: Konteks, dikonfirmasi: bool) -> HasilTool:
    sk = _sk(ctx)
    if not sk.input.kejadian:
        raise ToolGagalError("Belum ada kejadian di skenario ini.")
    kid = args.get("kejadian_id") or sk.input.kejadian[-1].id
    pilihan = str(args["pilihan"])
    body = aksi.PilihPemulihan(kejadian_id=kid, pilihan=pilihan)
    label = {"tanam_ulang": "Tanam ulang", "ganti_cepat": "Ganti komoditas cepat", "bera": "Bera"}[
        pilihan
    ]
    return _terapkan(ctx, body, f"{label} dipilih untuk kejadian {kid}.", dikonfirmasi)


def t_optimasi_ulang(args: dict[str, Any], ctx: Konteks, dikonfirmasi: bool) -> HasilTool:
    tahan = args.get("pertahankan_kunci", True) is not False
    body = aksi.OptimasiUlang(pertahankan_kunci=tahan)
    judul = "Alokasi dihitung ulang" + (", bedengan terkunci dipertahankan." if tahan else ".")
    return _terapkan(ctx, body, judul, dikonfirmasi)


def _cari_skenario(teks: str | None, ctx: Konteks) -> store.Skenario:
    sk = _sk(ctx)
    if not teks or teks in ("induk", "sebelumnya"):
        if sk.induk_id is None:
            raise ToolGagalError("Skenario ini belum punya skenario sebelumnya.")
        return store.SKENARIO[sk.induk_id]
    if teks == "awal":
        while sk.induk_id is not None:
            sk = store.SKENARIO[sk.induk_id]
        return sk
    if teks in ("aktif", "sekarang"):
        return sk
    if teks in store.SKENARIO and store.SKENARIO[teks].lahan_id == ctx.lahan_id:
        return store.SKENARIO[teks]
    raise ToolGagalError(f"Skenario {teks} tidak ditemukan.")


def t_bandingkan(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    a = _cari_skenario(args.get("skenario_a"), ctx)
    b = _cari_skenario(args.get("skenario_b") or "aktif", ctx)
    sel = aksi.selisih(a.hasil.ringkasan, b.hasil.ringkasan)
    baris = []
    for s in sel:
        if s.nama not in ("modal_awal", "laba_p50", "panen_pertama", "balik_modal_p50"):
            continue
        conv = f.minggu if s.satuan == "minggu" else f.rupiah
        if s.lama == s.baru:
            baris.append(f"{LABEL_ANGKA[s.nama]} tetap {conv(s.baru)}")
        else:
            baris.append(f"{LABEL_ANGKA[s.nama]} {conv(s.lama)} menjadi {conv(s.baru)}")
    teks = f"Dari {a.nama} ke {b.nama}: " + "; ".join(baris) + "."
    return HasilTool(
        nama="bandingkan_skenario", teks=teks,
        data={"a": a.id, "b": b.id, "selisih": [s.model_dump() for s in sel]},
    )  # fmt: skip


SINONIM_ANGKA = [
    (r"p10", "laba_p10"),
    (r"p90", "laba_p90"),
    (r"peluang", "peluang_balik_modal"),
    (r"balik modal|modal\w* (?:saya )?kembali|kapan.*kembali", "balik_modal_p50"),
    (r"modal tambahan|tambahan modal", "modal_tambahan"),
    (r"modal", "modal_awal"),
    (r"panen", "panen_pertama"),
    (r"r/?c|rasio", "rasio_rc"),
    (r"harapan", "laba_harapan"),
    (r"laba|untung|p50", "laba_p50"),
]


def t_jelaskan(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    sk = _sk(ctx)
    nama = str(args.get("nama", "")).lower().strip()
    peta = {a.nama: a for a in sk.hasil.ringkasan}
    if nama not in peta:
        nama = next((k for pola, k in SINONIM_ANGKA if re.search(pola, nama)), nama)
    a = peta.get(nama)
    if a is None:
        raise ToolGagalError(
            "Angka mana yang mau dijelaskan? Contoh: laba P50, modal awal, balik modal."
        )
    if a.satuan == "Rp":
        nilai = f.rupiah(a.nilai)
    elif a.satuan == "minggu":
        nilai = f.minggu(a.nilai)
    elif a.satuan == "porsi":
        nilai = f.persen(a.nilai)
    else:
        nilai = "tidak tersedia" if a.nilai is None else f.angka(a.nilai, 2)
    teks = f"{LABEL_ANGKA.get(a.nama, a.nama).capitalize()} {nilai}. Cara hitung: {a.rumus}."
    if a.nama == "balik_modal_p50":
        p10, p90, peluang = (
            peta[k].nilai if k in peta else None
            for k in ("balik_modal_p10", "balik_modal_p90", "peluang_balik_modal")
        )
        teks += (
            f" Rentang P10 sampai P90: {f.minggu(p10)} sampai {f.minggu(p90)}."
            f" Peluang modal kembali dalam horizon: {f.persen(peluang)}."
        )
    if a.sumber:
        teks += f" Sumber: {'; '.join(a.sumber)}."
    if a.asumsi:
        teks += " Sebaran hasil, harga, dan kejadian di Monte Carlo masih asumsi yang belum dikalibrasi."
    return HasilTool(nama="jelaskan_angka", teks=teks, data=a.model_dump())


def t_kesesuaian(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    k = cari_komoditas(args.get("komoditas"))
    sk = _sk(ctx)
    h = sk.hasil.kesesuaian.get(k.id)
    if h is None or h.skor is None:
        teks = f"Kesesuaian {k.nama} belum bisa dihitung: data lingkungan lahan belum lengkap."
    else:
        pembatas = kesesuaian.NAMA_FAKTOR.get(h.faktor_pembatas or "", h.faktor_pembatas)
        status = "cocok" if h.skor >= kesesuaian.AMBANG else "kurang cocok"
        teks = f"Skor kesesuaian {k.nama} {f.angka(h.skor, 2)} ({status}). Faktor pembatas: {pembatas}."
        if h.faktor_tidak_tersedia:
            teks += f" Belum dinilai: {', '.join(h.faktor_tidak_tersedia)}."
    if not k.bisa_dipilih:
        teks += f" Komoditas ini belum bisa dipilih karena data {', '.join(k.data_kurang)} belum tersedia."
    return HasilTool(
        nama="kesesuaian_komoditas", teks=teks,
        data=h.model_dump() if h else {"komoditas": k.id, "skor": None},
    )  # fmt: skip


def _daftar_teks(args: dict[str, Any], kunci: str) -> list[str]:
    v = args.get(kunci)
    if v is None:
        return []
    return [v] if isinstance(v, str) else [str(x) for x in v]


def t_rekomendasi(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    """Komoditas yang lolos kesesuaian, urut menurut bobot optimasi (prioritas skenario)."""
    sk = _sk(ctx)
    p = sk.input.parameter
    kat = store.komoditas()
    kecuali = {cari_komoditas(t).id for t in _daftar_teks(args, "kecuali")}
    jumlah = max(1, min(int(args.get("jumlah") or 5), 10))
    cocok: list[tuple[float, Komoditas, float, float]] = []
    kurang: list[tuple[float, str, str]] = []  # (skor, nama, faktor pembatas)
    tanpa_data: list[str] = []
    for k in kat.values():
        if k.id in kecuali:
            continue
        h = sk.hasil.kesesuaian.get(k.id)
        if not k.bisa_dipilih:
            tanpa_data.append(k.nama)
            continue
        if h is None or h.skor is None or not h.lolos:
            pembatas = ""
            if h is not None and h.faktor_pembatas:
                pembatas = str(kesesuaian.NAMA_FAKTOR.get(h.faktor_pembatas, h.faktor_pembatas))
            kurang.append((h.skor if h and h.skor is not None else -1.0, k.nama, pembatas))
            continue
        laba = keuangan.per_m2(k, p, p.model)[0]
        w = optimasi.bobot(k, p).w_per_m2
        cocok.append((w, k, h.skor, laba))
    cocok.sort(key=lambda x: -x[0])
    pilihan = cocok[:jumlah]
    prioritas = p.prioritas.value.replace("_", " ")
    nama_kecuali = ", ".join(kat[c].nama for c in sorted(kecuali))
    awal = f"Komoditas yang cocok di lahan ini{f' selain {nama_kecuali}' if kecuali else ''}"
    if not pilihan:
        teks = f"{awal}: tidak ada yang lolos skor kesesuaian 0,4 dengan data lengkap."
    else:
        baris = [
            f"{i}) {k.nama}: skor kesesuaian {f.angka(s, 2)}, perkiraan laba "
            f"{f.rupiah(laba * 100)} per 100 m² selama {p.horizon_minggu} minggu"
            + (f", umur panen {k.umur_hari} hari" if k.umur_hari else "")
            for i, (_, k, s, laba) in enumerate(pilihan, 1)
        ]
        teks = f"{awal}, urut menurut prioritas {prioritas}: " + "; ".join(baris) + "."
    if kurang:
        # Skor dan faktor pembatas ikut disebut supaya model tidak mengarang alasannya.
        kurang.sort(key=lambda x: (-x[0], x[1]))
        rinci = [
            f"{nama} {f.angka(max(skor, 0), 2)}" + (f" (pembatas: {pembatas})" if pembatas else "")
            for skor, nama, pembatas in kurang[:5]
        ]
        sisa = len(kurang) - len(rinci)
        teks += f" Kurang cocok (skor di bawah 0,4), yang paling mendekati: {'; '.join(rinci)}"
        teks += f"; dan {sisa} komoditas lain." if sisa > 0 else "."
    if tanpa_data:
        teks += f" Belum bisa dipilih karena data harga atau biaya belum lengkap: {', '.join(sorted(tanpa_data))}."
    saran = []
    if kecuali and pilihan:
        asal = kat[sorted(kecuali)[0]].nama.lower()
        saran = [f"Ganti {asal} dengan {k.nama.lower()}" for _, k, _, _ in pilihan[:2]]
    return HasilTool(
        nama="rekomendasi_komoditas",
        teks=teks,
        data={
            "prioritas": p.prioritas.value,
            "rumus_urutan": optimasi.bobot(pilihan[0][1], p).rumus if pilihan else None,
            "rumus_laba": "laba harapan per m² selama horizon (keuangan.per_m2) dikali 100",
            "komoditas": [
                {"id": k.id, "nama": k.nama, "skor": s, "laba_per_100m2": laba * 100}
                for _, k, s, laba in pilihan
            ],
            "kurang_cocok": [
                {"nama": nama, "skor": max(skor, 0), "faktor_pembatas": pembatas or None}
                for skor, nama, pembatas in kurang
            ],
            "belum_bisa_dipilih": sorted(tanpa_data),
        },
        saran=saran,
    )


def t_jadwal(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    sk = _sk(ctx)
    m = int(args["minggu"]) if args.get("minggu") is not None else ctx.minggu
    kat = store.komoditas()
    kerja: dict[str, list[str]] = {}
    for p in sk.hasil.penanaman:
        nama = kat[p.komoditas].nama
        if p.tanam == m:
            kerja.setdefault(f"tanam {nama}", []).append(p.kode)
        if p.panen <= m <= p.panen_akhir and p.rusak_pct < 100:
            kerja.setdefault(f"panen {nama}", []).append(p.kode)
        if p.selesai == m:
            kerja.setdefault("bongkar sisa tanaman dan olah ulang bedengan", []).append(p.kode)
    for s in sk.hasil.status:
        if s.dari <= m <= s.sampai and s.status.value != "aktif":
            kerja.setdefault(
                f"bedengan {s.status.value.replace('_', ' ')}, tidak ditanami", []
            ).append(s.kode)
    tanggal = sk.input.parameter.tanggal_mulai + timedelta(weeks=m)
    if not kerja:
        teks = f"Minggu ke-{m} ({tanggal:%d-%m-%Y}): tidak ada tanam, panen, atau olah ulang terjadwal."
    else:
        teks = (
            f"Minggu ke-{m} ({tanggal:%d-%m-%Y}): "
            + "; ".join(f"{t} di {f.daftar_kode(k)}" for t, k in kerja.items())
            + "."
        )
    sorot = sorted({k for v in kerja.values() for k in v})
    return HasilTool(
        nama="jadwal_minggu", teks=teks, data={"minggu": m, "pekerjaan": kerja}, sorot=sorot
    )


def t_cari_pengetahuan(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    """Potongan juknis resmi Kementan yang paling relevan, selalu dengan sumbernya (FR-605)."""
    temuan = pengetahuan.cari(str(args.get("pertanyaan") or ""))
    if not temuan:
        return HasilTool(
            nama="cari_pengetahuan",
            teks=(
                "Saya belum punya rujukan juknis untuk pertanyaan itu. "
                "Sebaiknya tanyakan ke penyuluh pertanian setempat."
            ),
            data={"ditemukan": False},
        )
    bagian = [
        f"{i}. {pengetahuan.kutipan(t.teks)}\n   Sumber: [{pengetahuan.label_sumber(t.dokumen)}]({t.dokumen.url})"
        for i, t in enumerate(temuan, 1)
    ]
    teks = (
        "Dari juknis Kementerian Pertanian yang tersedia:\n\n"
        + "\n\n".join(bagian)
        + "\n\nKondisi lahan bisa berbeda; untuk kepastian, konsultasikan dengan penyuluh pertanian setempat."
    )
    return HasilTool(
        nama="cari_pengetahuan",
        teks=teks,
        data={
            "ditemukan": True,
            "petunjuk": "Jawab hanya dari kutipan ini dan sebut judul sumbernya. Jangan menambah dosis atau angka lain.",
            "kutipan": [
                {
                    "teks": t.teks,
                    "judul": t.dokumen.judul,
                    "penerbit": t.dokumen.penerbit,
                    "tahun": t.dokumen.tahun,
                    "url": t.dokumen.url,
                }
                for t in temuan
            ],
        },
    )


def t_batalkan(args: dict[str, Any], ctx: Konteks, _: bool) -> HasilTool:
    sk = _sk(ctx)
    if sk.induk_id is None:
        raise ToolGagalError("Ini sudah skenario paling awal.")
    induk = store.SKENARIO[sk.induk_id]
    sel = aksi.selisih(sk.hasil.ringkasan, induk.hasil.ringkasan)
    return HasilTool(
        nama="batalkan_perubahan",
        teks=f"Kembali ke {induk.nama}. {kalimat_selisih(sel)}",
        data={"skenario_baru": induk.id},
        skenario_baru=induk.id,
    )


PELAKSANA: dict[str, Callable[[dict[str, Any], Konteks, bool], HasilTool]] = {
    "pilih_bedengan": t_pilih_bedengan,
    "ganti_komoditas": t_ganti_komoditas,
    "atur_status_bedengan": t_atur_status,
    "ubah_parameter": t_ubah_parameter,
    "suntik_kejadian": t_suntik_kejadian,
    "pilih_pemulihan": t_pilih_pemulihan,
    "optimasi_ulang": t_optimasi_ulang,
    "bandingkan_skenario": t_bandingkan,
    "jelaskan_angka": t_jelaskan,
    "kesesuaian_komoditas": t_kesesuaian,
    "rekomendasi_komoditas": t_rekomendasi,
    "jadwal_minggu": t_jadwal,
    "cari_pengetahuan": t_cari_pengetahuan,
    "batalkan_perubahan": t_batalkan,
}


def jalankan(
    nama: str, args: dict[str, Any], ctx: Konteks, dikonfirmasi: bool = False
) -> HasilTool:
    if nama not in PELAKSANA:
        return HasilTool(nama=nama, teks=f"Tool {nama} tidak dikenal.", data={"galat": True})
    try:
        return PELAKSANA[nama](args, ctx, dikonfirmasi)
    except ToolGagalError as e:
        return HasilTool(nama=nama, teks=str(e), data={"galat": str(e)})
    except (KeyError, TypeError, ValueError) as e:
        # Jangan kirim detail exception ke model atau user.
        return HasilTool(
            nama=nama,
            teks="Permintaan itu belum bisa saya jalankan.",
            data={"galat": type(e).__name__},
        )
