"""Model cadangan berbasis aturan untuk chatbot.

Dipakai bila Gemini belum dikonfigurasi atau tidak bisa dihubungi (demo offline).
Hanya mengenali pola perintah yang umum; selebihnya menjawab bahwa perintah belum
dipahami. Tidak pernah menghasilkan angka sendiri: teks jawaban diambil dari hasil tool.
"""

from __future__ import annotations

import re
from typing import Any

from app.ai.model import KeluaranModel, Konten, PanggilanTool

NAMA = "aturan"

_ANGKA = r"(\d+(?:[.,]\d+)*)"
_KEJADIAN = {
    r"harga\s+(?:[a-z]+\s+){0,3}?(?:anjlok|jatuh)": "harga_anjlok",
    r"banjir|kebanjiran|tergenang": "banjir",
    r"kekeringan|\bkering\b": "kekeringan",
    r"\bhama\b": "hama",
    r"penyakit": "penyakit",
}


def rupiah(teks: str) -> float | None:
    """'20 juta', '20jt', 'Rp20.000.000', '1,5 juta', '500 ribu' -> rupiah."""
    m = re.search(rf"(?:rp\.?\s*)?{_ANGKA}\s*(miliar|milyar|juta|jt|ribu|rb|k)?\b", teks)
    if not m:
        return None
    angka, satuan = m.group(1), (m.group(2) or "")
    if satuan and angka.count(".") <= 1 and "," not in angka:
        nilai = float(angka)  # "1.5 juta"
    else:
        # Format Indonesia: titik pemisah ribuan, koma desimal ("20.000.000", "1,5 juta").
        nilai = float(angka.replace(".", "").replace(",", "."))
    kali = {"miliar": 1e9, "milyar": 1e9, "juta": 1e6, "jt": 1e6, "ribu": 1e3, "rb": 1e3, "k": 1e3}
    return nilai * kali.get(satuan, 1)


def baris(teks: str) -> dict[str, int]:
    m = re.search(
        r"baris\s*(?:ke-?)?\s*(\d+)\s*(?:sampai|hingga|s\.?d\.?|-|–)\s*(?:baris\s*)?(\d+)", teks
    )
    if m:
        return {"baris_dari": int(m.group(1)), "baris_sampai": int(m.group(2))}
    m = re.search(r"baris\s*(?:ke-?)?\s*(\d+)", teks)
    if m:
        return {"baris_dari": int(m.group(1)), "baris_sampai": int(m.group(1))}
    return {}


def kode(teks: str) -> list[str]:
    return [k.upper() for k in re.findall(r"\bb\d{2,}-\d+\b", teks)]


def seleksi(teks: str) -> dict[str, Any]:
    s: dict[str, Any] = {}
    s.update(baris(teks))
    if k := kode(teks):
        s["kode"] = k
    if re.search(r"(bedengan|yang) (ter)?pilih|dipilih|terpilih", teks):
        s["terpilih"] = True
    return s


def minggu(teks: str, sekarang: int) -> int | None:
    if "minggu ini" in teks:
        return sekarang
    if "minggu lalu" in teks:
        return max(0, sekarang - 1)
    m = re.search(r"minggu\s*(?:ke-?\s*)?(\d+)", teks)
    return int(m.group(1)) if m else None


def persen(teks: str) -> float | None:
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:%|persen)", teks)
    if m:
        return float(m.group(1).replace(",", "."))
    if re.search(r"rusak total|habis|gagal total|mati semua", teks):
        return 100.0
    return None


_REKOMENDASI = re.compile(
    r"rekomendasi|alternatif|pengganti|menggantikan|gantikan|\bselain\b"
    r"|(?:list|daftar|sebutkan)\s+(?:\w+\s+){0,2}(?:komoditas|tanaman)"
    r"|(?:komoditas|tanaman|tanam)\s+(?:\w+\s+){0,2}(?:apa|lain)\b.*(?:cocok|sesuai|bisa|bagus|untung)"
    r"|(?:apa|mana)\s+(?:saja\s+)?yang\s+(?:cocok|sesuai|bagus)"
)
_KECUALI = re.compile(
    r"(?:selain|menggantikan|gantikan|pengganti|ganti)\s+(?:tanaman\s+|komoditas\s+)?([a-z]+(?:\s+[a-z]+)?)"
)
_BUKAN_KOMODITAS = {"tanaman", "komoditas", "yang", "apa", "itu", "ini", "lain", "dengan", "saya"}


def _rekomendasi(teks: str) -> dict[str, Any]:
    """Argumen rekomendasi_komoditas; komoditas yang mau diganti ikut dikecualikan."""
    kecuali: list[str] = []
    for m in _KECUALI.finditer(teks):
        kata = m.group(1).split()
        while kata and kata[-1] in _BUKAN_KOMODITAS | {"berikan", "untuk", "di", "mungkin"}:
            kata.pop()
        if kata and kata[0] not in _BUKAN_KOMODITAS and " ".join(kata) not in kecuali:
            kecuali.append(" ".join(kata))
    return {"kecuali": kecuali} if kecuali else {}


def _ganti(teks: str) -> dict[str, Any] | None:
    # "coba ganti tanam kentang jadi tanam terong, apakah bisa?" -> buang awalan dan ekor tanya.
    teks = re.sub(r"^(?:coba|tolong|mohon|saya mau|saya ingin|aku mau)\s+", "", teks)
    teks = re.sub(r"\s*[,;]\s*(?:apakah|apa|bisa|bisakah|boleh|gimana|bagaimana)\b.*$", "", teks)
    teks = re.sub(r"\b(?:tanam|tanaman)\s+", "", teks)
    m = re.search(
        r"(?:ganti|ubah|tukar)\s+(.*?)\s+(?:dengan|jadi|menjadi|ke)\s+([a-z ]+?)(?:\s+mulai.*)?[.!?]?$",
        teks,
    )
    if not m:
        return None
    asal, tujuan = m.group(1), m.group(2).strip()
    args: dict[str, Any] = {"komoditas": tujuan, **seleksi(asal)}
    asal_kom = re.sub(r"\b(di|pada)\b.*$", "", asal).strip()
    asal_kom = re.sub(r"^(semua|bedengan|tanaman)\s*", "", asal_kom).strip()
    if asal_kom and not re.match(r"^(baris|b\d|yang|ter)", asal_kom):
        args["komoditas_sekarang"] = asal_kom
    return args


def tafsir(pesan: str, minggu_lihat: int) -> list[PanggilanTool] | str:
    """Kembalikan daftar panggilan tool, atau teks pertanyaan balik."""
    t = pesan.lower().strip()

    if re.search(
        r"\b(batalkan|undo|kembalikan)\b.*\b(perubahan|tadi|terakhir)\b|^batalkan$|^undo$", t
    ):
        return [PanggilanTool(nama="batalkan_perubahan", args={})]

    if re.search(r"bandingkan|perbandingan", t):
        a = "awal" if re.search(r"awal|pertama", t) else None
        return [PanggilanTool(nama="bandingkan_skenario", args={"skenario_a": a} if a else {})]

    if re.search(r"optimasi ulang|hitung ulang alokasi|atur ulang", t):
        return [
            PanggilanTool(nama="optimasi_ulang", args={"pertahankan_kunci": "tanpa kunci" not in t})
        ]

    # Pertanyaan "kapan modal saya kembali?" dijawab dari Monte Carlo, bukan diubah jadi perintah.
    if re.search(r"kapan.*(?:kembali|balik)|peluang", t) and re.search(r"modal|balik", t):
        return [PanggilanTool(nama="jelaskan_angka", args={"nama": t})]

    # Batas kata: "berapa" tidak boleh terbaca sebagai "bera".
    for kata, pilihan in ((r"\btanam ulang\b", "tanam_ulang"), (r"\bganti cepat\b", "ganti_cepat"),
                          (r"\bganti komoditas cepat\b", "ganti_cepat"), (r"\bbera\b", "bera"),
                          (r"\bistirahat", "bera")):  # fmt: skip
        if re.search(kata, t) and not re.search(r"\bganti\b.*\bdengan\b", t):
            return [PanggilanTool(nama="pilih_pemulihan", args={"pilihan": pilihan})]

    jenis = next((v for k, v in _KEJADIAN.items() if re.search(k, t)), None)
    tanya_budidaya = re.search(
        r"^(kenapa|mengapa|bagaimana|gimana|apa|cara)\b", t
    ) and not re.search(r"minggu|rusak|persen|%", t)
    if jenis and tanya_budidaya:
        return [PanggilanTool(nama="cari_pengetahuan", args={"pertanyaan": pesan})]
    if jenis:
        mg = minggu(t, minggu_lihat)
        if mg is None:
            return "Kejadiannya di minggu ke berapa?"
        p = persen(t)
        if p is None:
            return "Seberapa parah kerusakannya? Misalnya 25%, 50%, 75%, atau 100%."
        args: dict[str, Any] = {"jenis": jenis, "minggu": mg, "kerusakan_pct": p, **seleksi(t)}
        if jenis == "harga_anjlok":
            mk = re.search(r"harga\s+([a-z ]+?)\s+(?:anjlok|jatuh)", t)
            if mk:
                args["komoditas"] = mk.group(1)
        return [PanggilanTool(nama="suntik_kejadian", args=args)]

    # Permintaan daftar atau saran komoditas dibaca dulu sebelum perintah ganti, supaya
    # "tanaman apa yang cocok untuk menggantikan kentang?" tidak terbaca sebagai perintah.
    if _REKOMENDASI.search(t) and not re.search(r"\b(dengan|jadi|menjadi)\b", t):
        return [PanggilanTool(nama="rekomendasi_komoditas", args=_rekomendasi(t))]

    if re.match(
        r"^(?:(?:coba|tolong|mohon|saya mau|saya ingin|aku mau)\s+)?(ganti|ubah|tukar)\b", t
    ) and (g := _ganti(t)):
        return [PanggilanTool(nama="ganti_komoditas", args=g)]

    status = None
    if re.search(r"tidak bisa dipakai|rusak|tidak dipakai", t):
        status = "tidak_bisa_dipakai"
    elif re.search(r"\bkeluarkan\b|dikeluarkan", t):
        status = "dikeluarkan"
    if status and re.search(r"tandai|jadikan|set|bedengan|baris", t):
        m = re.search(r"minggu\s*(\d+)\s*(?:sampai|hingga|-)\s*(\d+)", t)
        dari, sampai = (int(m.group(1)), int(m.group(2))) if m else (minggu_lihat, 52)
        return [PanggilanTool(nama="atur_status_bedengan",
                              args={"status": status, "dari": dari, "sampai": sampai, **seleksi(t)})]  # fmt: skip

    if re.search(r"\bmodal(nya)?\b", t) and not re.search(
        r"kenapa|jelaskan|apa itu|dari mana|hitung", t
    ):
        v = rupiah(t)
        if v is not None:
            return [PanggilanTool(nama="ubah_parameter", args={"modal": v})]

    m = re.search(r"harga\s+([a-z ]+?)\s+(?:jadi|menjadi|=)?\s*(?:rp\.?\s*)?\d", t)
    if m and not re.search(r"anjlok|jatuh", t):
        v = rupiah(t[m.end() - 1 :])
        if v is not None:
            return [PanggilanTool(nama="ubah_parameter",
                                  args={"harga_jual": [{"komoditas": m.group(1), "harga_kg": v}]})]  # fmt: skip

    if re.search(r"bagi hasil", t):
        args = {"model": "bagi_hasil"}
        if p := persen(t):
            args["porsi_pemilik"] = p / 100
        return [PanggilanTool(nama="ubah_parameter", args=args)]
    if re.search(r"\b(sewakan|disewakan|sewa)\b", t):
        args2: dict[str, Any] = {"model": "sewa"}
        if (v := rupiah(t)) is not None and v >= 1000:
            args2["harga_sewa_ha_tahun"] = v
        return [PanggilanTool(nama="ubah_parameter", args=args2)]
    if re.search(r"kelola sendiri", t):
        return [PanggilanTool(nama="ubah_parameter", args={"model": "kelola_sendiri"})]
    for pola, nilai in ((r"cepat balik modal", "cepat_balik_modal"), (r"risiko rendah|aman", "risiko_rendah"),
                        (r"laba (total|maksimal|terbesar)", "laba_total")):  # fmt: skip
        if re.search(rf"prioritas|utamakan|pilih.*{pola}|{pola} saja", t) and re.search(pola, t):
            return [PanggilanTool(nama="ubah_parameter", args={"prioritas": nilai})]

    if re.search(r"ngapain|harus apa|kerjakan|pekerjaan|jadwal", t):
        m2 = minggu(t, minggu_lihat)
        return [
            PanggilanTool(
                nama="jadwal_minggu", args={"minggu": m2 if m2 is not None else minggu_lihat}
            )
        ]

    # "apakah kubis cocok di lahan ini?": komoditas sebelum kata cocok.
    mk = re.search(r"^(?:apakah|apa)\s+([a-z ]+?)\s+(?:cocok|sesuai)\b", t)
    mk = mk or re.search(
        r"(?:cocok|kesesuaian|sesuai)\s+(?:untuk\s+|tidak\s+)?([a-z ]+?)(?:\s+(?:di|untuk|tidak)\b.*)?[?.!]*$",
        t,
    )
    mk = mk or re.search(r"(?:bisa|boleh)\s+tanam\s+([a-z ]+?)(?:\s+(?:di|tidak)\b.*)?[?.!]*$", t)
    if mk:
        return [PanggilanTool(nama="kesesuaian_komoditas", args={"komoditas": mk.group(1).strip()})]

    if re.search(r"kenapa|jelaskan|dari mana|bagaimana (cara )?hitung|apa itu|^berapa", t):
        if re.search(r"laba|modal|panen|balik|peluang|p10|p50|p90|rasio|untung", t):
            return [PanggilanTool(nama="jelaskan_angka", args={"nama": t})]
        return [PanggilanTool(nama="cari_pengetahuan", args={"pertanyaan": pesan})]

    if re.search(r"tunjukkan|sorot|lihat|mana saja|pilih", t) and (s := seleksi(t)):
        return [PanggilanTool(nama="pilih_bedengan", args=s)]

    if re.search(
        r"daun|hama|penyakit|pupuk|siram|semprot|bibit|benih|busuk|kuning|layu|berlubang", t
    ):
        return [PanggilanTool(nama="cari_pengetahuan", args={"pertanyaan": pesan})]

    return (
        "Maaf, perintah itu belum saya pahami. Contoh yang bisa saya jalankan: "
        "modal saya 20 juta; ganti kubis di baris 3 sampai 5 dengan cabai; "
        "banjir minggu 6 di baris 1 sampai 4 rusak 70%; minggu ini saya harus ngapain."
    )


class ModelAturan:
    nama = NAMA

    def giliran(
        self, sistem: str, konten: list[Konten], tools: list[dict[str, Any]]
    ) -> KeluaranModel:
        terakhir = konten[-1]
        if terakhir.peran == "tool":
            # Setelah tool dijalankan, jawaban adalah teks ringkas dari hasil tool.
            teks = [k.teks for k in reversed(konten) if k.peran == "tool" and k.teks]
            jumlah = 0
            for k in reversed(konten):
                if k.peran != "tool":
                    break
                jumlah += 1
            return KeluaranModel(teks=" ".join(reversed(teks[:jumlah])))
        user = next(k for k in reversed(konten) if k.peran == "user")
        hasil = tafsir(user.teks or "", user.minggu or 0)
        if isinstance(hasil, str):
            return KeluaranModel(teks=hasil)
        return KeluaranModel(panggilan=hasil)
