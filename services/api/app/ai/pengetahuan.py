"""Basis pengetahuan budidaya (FR-605): pencarian BM25 atas potongan juknis resmi Kementan.

Data dibangun oleh scripts/bangun_pengetahuan.py ke data/pengetahuan.json.gz. Setiap potongan
adalah teks asli juknis (tanpa diringkas) dan menyimpan dokumen asalnya, sehingga jawaban selalu
menyebut sumber. Bila tidak ada potongan yang cukup relevan, kembalikan kosong: chatbot wajib
menjawab tidak tahu (CLAUDE.md, bagian Chatbot).
"""

from __future__ import annotations

import gzip
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "pengetahuan.json.gz"

K1 = 1.4
B = 0.75
SKOR_MIN = 6.0  # di bawah ini dianggap tidak ditemukan (dikalibrasi di tests/test_pengetahuan.py)
MAKS_HASIL = 3

STOP = set(
    [
        "yang",
        "dan",
        "di",
        "ke",
        "dari",
        "untuk",
        "pada",
        "dengan",
        "dalam",
        "atau",
        "ini",
        "itu",
        "adalah",
        "akan",
        "oleh",
        "juga",
        "agar",
        "bila",
        "jika",
        "karena",
        "sehingga",
        "saat",
        "setelah",
        "sebelum",
        "sudah",
        "belum",
        "tidak",
        "bisa",
        "dapat",
        "harus",
        "perlu",
        "ada",
        "saya",
        "kami",
        "kita",
        "apa",
        "apakah",
        "bagaimana",
        "gimana",
        "kenapa",
        "mengapa",
        "berapa",
        "kapan",
        "mana",
        "cara",
        "caranya",
        "tolong",
        "mohon",
        "dong",
        "ya",
        "nya",
        "lah",
        "kah",
        "pun",
        "lagi",
        "masih",
        "sangat",
        "lebih",
        "kurang",
        "banyak",
        "sedikit",
        "sekitar",
        "hari",
        "minggu",
        "bulan",
        "tahun",
        "tanaman",
        "tanam",
        "menanam",
        "ditanam",
        "budidaya",
        "petani",
        "lahan",
        "kebun",
    ]
)

# Sinonim sederhana supaya bahasa sehari-hari cocok dengan istilah juknis.
SINONIM = {
    "cabe": "cabai",
    "kol": "kubis",
    "terong": "terung",
    "timun": "mentimun",
    "caisim": "sawi",
    "caisin": "sawi",
    "pakchoy": "pakcoy",
    "ulat": "ulat",
    "kutu": "kutu",
    "busuk": "busuk",
    "kuning": "kuning",
    "menguning": "kuning",
    "layu": "layu",
    "bolong": "berlubang",
    "lubang": "berlubang",
    "pupuknya": "pupuk",
    "pemupukan": "pupuk",
    "dipupuk": "pupuk",
    "disiram": "siram",
    "penyiraman": "siram",
    "menyiram": "siram",
    "hama": "hama",
    "penyakit": "penyakit",
    "obat": "pestisida",
    "racun": "pestisida",
    "semprot": "pestisida",
    "menyemprot": "pestisida",
    "kapur": "kapur",
    "dolomit": "dolomit",
    "panen": "panen",
    "dipanen": "panen",
}


# Pertanyaan harus memuat setidaknya satu istilah budidaya. Tanpa ini, pertanyaan di luar topik
# ("siapa presiden") bisa cocok dengan kata kebetulan di juknis (mis. "Peraturan Presiden").
DOMAIN = set(
    [
        "pakcoy",
        "sawi",
        "selada",
        "bayam",
        "kangkung",
        "bawang",
        "daun",
        "kubis",
        "kembang",
        "kol",
        "brokoli",
        "cabai",
        "rawit",
        "tomat",
        "terung",
        "mentimun",
        "buncis",
        "kacang",
        "panjang",
        "merah",
        "putih",
        "kentang",
        "wortel",
        "jahe",
        "padi",
        "jagung",
        "kedelai",
        "semangka",
        "melon",
        "sayur",
        "sayuran",
        "hortikultura",
        "hama",
        "penyakit",
        "pupuk",
        "akar",
        "batang",
        "buah",
        "bunga",
        "umbi",
        "panen",
        "tanah",
        "siram",
        "air",
        "bibit",
        "benih",
        "semai",
        "persemaian",
        "gulma",
        "pestisida",
        "ulat",
        "kutu",
        "virus",
        "jamur",
        "cendawan",
        "bakteri",
        "layu",
        "busuk",
        "kuning",
        "keriting",
        "berlubang",
        "bercak",
        "kapur",
        "dolomit",
        "mulsa",
        "bedengan",
        "guludan",
        "jarak",
        "organik",
        "kompos",
        "kandang",
        "urea",
        "npk",
        "kcl",
        "tsp",
        "za",
        "nematoda",
        "trips",
        "thrips",
        "lalat",
        "kumbang",
        "tikus",
        "keong",
        "wereng",
        "pengairan",
        "drainase",
        "genangan",
        "kekeringan",
        "banjir",
        "pangkas",
        "ajir",
        "varietas",
        "pht",
        "hayati",
        "musuh",
        "alami",
        "perangkap",
        "feromon",
        "pascapanen",
        "sortasi",
        "tunas",
        "krop",
        "polong",
        "gabah",
        "pengapuran",
        "insektisida",
        "fungisida",
        "bakterisida",
        "nabati",
        "rotasi",
        "pergiliran",
        "dosis",
        "takaran",
        "pemeliharaan",
        "penyiangan",
        "pembumbunan",
        "pengolahan",
        "antraknosa",
        "embun",
        "tepung",
        "kerdil",
        "rontok",
        "kering",
    ]
)


KOMODITAS = set(
    [
        "pakcoy",
        "sawi",
        "selada",
        "bayam",
        "kangkung",
        "kubis",
        "kembang",
        "brokoli",
        "cabai",
        "rawit",
        "tomat",
        "terung",
        "mentimun",
        "buncis",
        "kacang",
        "kentang",
        "wortel",
        "jahe",
        "padi",
        "jagung",
        "kedelai",
        "semangka",
        "melon",
        "bawang",
    ]
)


@dataclass(frozen=True)
class Dokumen:
    judul: str
    penerbit: str
    tahun: str
    url: str


@dataclass(frozen=True)
class Temuan:
    teks: str
    dokumen: Dokumen
    skor: float


def token(teks: str) -> list[str]:
    kata = re.findall(r"[a-z]{3,}", teks.lower())
    return [SINONIM.get(k, k) for k in kata if k not in STOP]


class Indeks:
    def __init__(self, dokumen: list[Dokumen], potongan: list[tuple[int, str]]) -> None:
        self.dokumen = dokumen
        self.potongan = potongan
        self.tf: list[Counter[str]] = [Counter(token(t)) for _, t in potongan]
        self.panjang = [sum(c.values()) for c in self.tf]
        self.rata = sum(self.panjang) / max(1, len(self.panjang))
        df: Counter[str] = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(potongan)
        self.idf = {k: math.log(1 + (n - v + 0.5) / (v + 0.5)) for k, v in df.items()}
        self.balik: dict[str, list[int]] = {}
        for i, c in enumerate(self.tf):
            for k in c:
                self.balik.setdefault(k, []).append(i)
        self.judul = [set(token(d.judul)) for d in dokumen]

    def cari(self, pertanyaan: str, maks: int = MAKS_HASIL) -> list[Temuan]:
        q = list(dict.fromkeys(token(pertanyaan)))
        if not q or not set(q) & DOMAIN:
            return []
        skor: dict[int, float] = {}
        for k in q:
            idf = self.idf.get(k)
            if idf is None:
                continue
            for i in self.balik[k]:
                f = self.tf[i][k]
                bagi = f + K1 * (1 - B + B * self.panjang[i] / self.rata)
                skor[i] = skor.get(i, 0.0) + idf * f * (K1 + 1) / bagi
        # Dokumen yang judulnya memuat kata kunci (mis. nama komoditas) lebih diutamakan, dan
        # potongan yang memuat lebih banyak kata kunci pertanyaan lebih diutamakan.
        for i in skor:
            cocok = len(self.judul[self.potongan[i][0]] & set(q))
            cakup = sum(1 for k in q if k in self.tf[i]) / len(q)
            skor[i] *= (1 + 0.25 * cocok) * (0.5 + 0.5 * cakup)
        # Pertanyaan yang menyebut komoditas hanya dijawab dari potongan tentang komoditas itu
        # (di teks atau judul dokumen), supaya penyakit bawang tidak dipakai untuk menjawab melon.
        kom = set(q) & KOMODITAS
        if kom:
            skor = {
                i: s
                for i, s in skor.items()
                if kom & (set(self.tf[i]) | self.judul[self.potongan[i][0]])
            }
        urut = sorted(skor.items(), key=lambda x: -x[1])
        hasil: list[Temuan] = []
        dipakai: set[int] = set()
        for i, s in urut:
            if s < SKOR_MIN or len(hasil) >= maks:
                break
            d = self.potongan[i][0]
            if d in dipakai:  # satu potongan per dokumen supaya sumbernya beragam
                continue
            dipakai.add(d)
            hasil.append(Temuan(teks=self.potongan[i][1], dokumen=self.dokumen[d], skor=s))
        return hasil


@lru_cache(maxsize=1)
def indeks(path: Path = DATA) -> Indeks:
    if not path.exists():
        return Indeks([], [])
    data = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
    dokumen = [Dokumen(**d) for d in data["dokumen"]]
    return Indeks(dokumen, [(p["d"], p["t"]) for p in data["potongan"]])


def cari(pertanyaan: str, maks: int = MAKS_HASIL) -> list[Temuan]:
    return indeks().cari(pertanyaan, maks)


def label_sumber(d: Dokumen) -> str:
    bagian = [d.judul]
    if d.penerbit:
        bagian.append(d.penerbit)
    if d.tahun:
        bagian.append(d.tahun)
    return ", ".join(bagian)


def kutipan(teks: str, maks: int = 600) -> str:
    if len(teks) <= maks:
        return teks
    potong = teks[:maks]
    titik = potong.rfind(". ")
    return (potong[: titik + 1] if titik > maks // 2 else potong.rstrip()) + " ..."
