"""Bangun basis pengetahuan budidaya (FR-605) dari juknis resmi Kementan.

Sumber: Repositori Publikasi Kementerian Pertanian (repository.pertanian.go.id). Teks yang
dipakai adalah hasil ekstraksi repositori sendiri (bundle TEXT), tidak diringkas atau diubah,
hanya dibersihkan spasinya lalu dipotong per paragraf. Setiap potongan menyimpan dokumen
asalnya sehingga jawaban chatbot selalu bisa menyebut sumber.

Jalankan dari services/api:
    uv run python -m scripts.bangun_pengetahuan

Keluaran: data/pengetahuan.json.gz
"""

from __future__ import annotations

import gzip
import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Any

API = "https://repository.pertanian.go.id/server/api"
KELUAR = Path(__file__).resolve().parents[1] / "data" / "pengetahuan.json.gz"
PANJANG = 800  # target karakter per potongan

# Dokumen terpilih: juknis, SOP, dan monografi resmi Kementan / Balitbangtan / BPTP / Ditjen
# Hortikultura. Urut menurut komoditas. UUID dari API repositori.
DOKUMEN: list[str] = [
    # kentang
    "cb098fd1-4e74-44d3-a7b3-7818eb092485",  # Petunjuk teknis budidaya kentang, BPTP Jawa Barat 2015
    "8884c610-393d-474f-ae24-204144c2eed5",  # Petunjuk Teknis Budidaya Tanaman Kentang, 2021
    "20db4c3e-5e6e-4e71-9873-85022204fc6d",  # Buku Saku Budidaya Kentang, 2021
    "ac88ccd0-34fd-499f-91f6-b4b0ee376fb4",  # Teknologi Budidaya Kentang di Dataran Medium, Balitsa 2014
    "9f249299-80ba-4656-afe3-183bca508af8",  # Penerapan Teknologi PHT pada Tanaman Kentang, Balitsa
    "77a0de06-8982-409b-b755-6de75ddff249",  # Juknis Ganyong, Garut, Singkong, Ubi Jalar, Kentang, BPTP Jabar
    # cabai dan tomat
    "b0665b8f-4a66-4ed5-b3d2-baa71908d504",  # Juknis Pengendalian Hama dan Penyakit Cabai Merah dan Tomat, BPTP Jabar 2014
    "a2237331-c45b-43fc-a985-791b7fc1ba79",  # Budidaya Tanaman Cabai Merah, Balitsa 2005
    "d3d1fa69-0e5f-4863-aa48-7186fcab28ea",  # Pengenalan dan Pengendalian Hama Penting Cabai Merah, Balitsa
    "4d501114-fd56-40de-af30-914978600881",  # Penyakit Penting pada Tanaman Cabai, Balitsa 2007
    "fa385794-44f4-423a-9d20-d9687babee4d",  # Bertanam Cabai di Daerah Endemik Penyakit Kuning
    "b00400e8-68ff-453f-8eac-d3d9ee0bffd8",  # Hama dan Penyakit Tanaman Cabai, BPTP Jambi 2014
    "738258a9-6696-42ab-bb6f-c0abeace31ec",  # Teknologi Budidaya Cabai Rawit
    "94370125-ee5e-422f-825e-2535bee3e119",  # Budidaya Cabai Merah dan Bawang Merah, 2021
    "38bc2cc1-7fc8-47c8-8e87-a4f24d33db45",  # SOP Budidaya Tomat, Ditjen Hortikultura 2021
    "c01eecd0-10a8-43c9-bd94-e80b02f97cf5",  # SOP Budidaya Tomat, Ditjen Hortikultura 2021
    "961ff774-385f-45be-8291-06f39c6aea66",  # Penerapan Teknologi PHT pada Tanaman Tomat, Balitsa
    # kubis dan sayuran daun
    "a308eb97-a89c-4637-b2eb-71f077440633",  # Penerapan Teknologi PHT pada Tanaman Kubis, Balitsa
    "7daa37d8-c348-4c59-b952-c330ce7d0fc3",  # Budidaya Sayuran Daun dan Tunas, Ditjen 2004
    "88aa8553-5424-4a4b-944c-9e11fadf1c4e",  # SOP Budidaya Kangkung Darat
    "54f4c003-0eb7-42fb-a4d9-448c1d0bb183",  # Juknis Budidaya dan Produksi Benih Sayuran Indigenous, Balitsa
    "f9918770-ea8f-4e06-8c19-f2d939af4181",  # Petunjuk Teknis Budidaya Tanaman Sayuran, Balitsa 2007
    "81308a81-5ca3-4b85-8243-c38bdc046210",  # Juknis Budidaya Tanaman Hortikultura (FMA), BPTP 2009
    # umbi, bumbu, kacang
    "897e6ecc-065e-4f5d-b393-c2a35dcb438a",  # SOP Budidaya Wortel Kabupaten Cianjur
    "e6ddcd7d-1e2c-409d-b288-c88fd0585141",  # Teknologi Budidaya Tanaman Bawang Merah, Ditjen 2005
    "7238b29f-90f0-4449-9c27-2fced5d20f13",  # Juknis Budidaya Bawang Merah, BPTP 2016
    "35d95052-38c2-4291-85df-14192b359289",  # Pengenalan Hama dan Penyakit Bawang Merah, Balitsa
    "b347acf3-7645-48dd-a219-059c52d0fe90",  # Teknologi Inovatif Budidaya Bawang Putih, Balitsa 2019
    "baa96cdc-a196-4b61-9b50-88fd0aea90f5",  # Panduan Budidaya Bawang Putih, BPTP 2018
    "05114a21-bad8-401c-b67b-0887a764bbc3",  # Teknologi Budidaya Jahe, 2008
    "5b92f813-5165-4691-b26e-7c0531a83d0d",  # Standar Operasional Budidaya Buncis, Ditjen 2021
    "4c5d6f75-bcb7-45ff-b45f-1d8441fd1485",  # Pedoman Umum SOP Budidaya Mentimun, Ditjen 2008
    # buah semusim
    "0533edb0-c912-4a68-ab76-9526fc800e33",  # Petunjuk Teknis Budidaya Semangka, Balitbu 2006
    "3cf788bd-c840-499e-b764-83ed3acf5a70",  # Buku Pedoman Budidaya Semangka, Kementan 2022
    "70b0a932-22fc-4db4-b41b-ff7f19b21ccf",  # Budidaya Semangka Lahan Kering Dataran Rendah, BPTP Kalteng
    # pangan
    "e9031af2-cb56-4217-a712-5d9c66e37a3c",  # Juknis Budidaya Padi Jajar Legowo Super, 2016
    "98b131c1-42fe-4419-9802-c1df34076276",  # Juknis Budidaya Padi Gogo Largo Super, 2021
    "bede0c55-c64d-4bc5-b455-fb92fd1795d3",  # SOP Jagung Manis, Ditjen 2010
    "7eb4246a-7119-4b6b-ae5b-65a425b68393",  # Teknologi Budidaya Kedelai Spesifik Lokasi DIY, 2012
    "3c29f4ee-eb2d-48a3-847e-fca130562a35",  # Teknologi Budidaya Kedelai Mendukung SL-PTT, 2010
    "f87dc990-ce7d-4f4c-8123-f699c170a142",  # Teknologi Budidaya Kedelai, BPTP Sumut 2015
    "16b8a090-9bc8-4cf5-8eea-b3cac44fd853",  # Teknologi Produksi Kedelai, Kacang Tanah, ..., Balitkabi 2015
    # umum: hara, PHT, musuh alami, pestisida nabati
    "96ce6438-b5e4-46c5-b5a5-6220250610b8",  # Menakar Kebutuhan Hara Tanaman Sayuran, Balitbangtan 2009
    "caaa180a-9d8f-4320-a408-c0c0214bccc0",  # Teknologi Inovatif Budi Daya Sayuran Lahan Kering Berbasis Hara
    "17eeb504-dd97-4653-8402-a87e4c095a3d",  # Teknologi Pengendalian Hama Sayuran Dataran Rendah Ramah Lingkungan
    "ad03e9ac-bcf6-4a61-80c8-067126c11688",  # Pemanfaatan Musuh Alami Hama Sayuran, Balitsa 2004
    "17554e42-87af-430f-b73e-9af38a4c8dd6",  # Ulat Grayak Spodoptera spp., IAARD Press 2021
    "9b39f12b-3809-45f7-b21a-2e91ffe5fde5",  # Juknis Pembuatan Pestisida Nabati, Balingtan 2019
]


def _ambil(url: str, mentah: bool = False) -> Any:
    galat: Exception | None = None
    for _ in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "growcast-pengetahuan"})
            with urllib.request.urlopen(req, timeout=90) as r:
                b = r.read()
                return b if mentah else json.loads(b)
        except Exception as e:  # jaringan putus sesaat
            galat = e
            time.sleep(3)
    assert galat is not None
    raise galat


def _meta(uuid: str) -> dict[str, Any]:
    m = _ambil(f"{API}/core/items/{uuid}")["metadata"]

    def g(k: str) -> str:
        return str((m.get(k) or [{}])[0].get("value", "")).strip()

    return {
        "judul": re.sub(r"\s+", " ", g("dc.title")),
        "penerbit": g("dc.publisher"),
        "tahun": g("dc.date.issued")[:4],
        "url": f"https://repository.pertanian.go.id/items/{uuid}",
    }


def _teks(uuid: str) -> str:
    for b in _ambil(f"{API}/core/items/{uuid}/bundles")["_embedded"]["bundles"]:
        if b["name"] == "TEXT":
            bs = _ambil(b["_links"]["bitstreams"]["href"])["_embedded"]["bitstreams"]
            if bs:
                return bytes(_ambil(bs[0]["_links"]["content"]["href"], mentah=True)).decode(
                    "utf-8", "replace"
                )
    return ""


def bersihkan(teks: str) -> str:
    teks = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", teks)  # pemenggalan kata di akhir baris
    teks = re.sub(r"https?://\S+", " ", teks)
    teks = teks.replace("—", ", ").replace("–", "-")
    # Berhenti di daftar pustaka bila muncul di paruh kedua dokumen.
    m = [x.start() for x in re.finditer(r"DAFTAR\s+PUSTAKA", teks)]
    if m and m[-1] > len(teks) / 2:
        teks = teks[: m[-1]]
    return re.sub(r"\s+", " ", teks).strip()


def layak(p: str) -> bool:
    """Buang potongan daftar isi, tabel angka, dan hasil OCR rusak."""
    if len(p) < 200:
        return False
    huruf = sum(c.isalpha() for c in p) / len(p)
    if huruf < 0.65 or p.count("....") > 2 or p.count(". . .") > 2:
        return False
    kata = re.findall(r"[a-zA-Z]+", p)
    umum = sum(
        w.lower() in {"dan", "yang", "dengan", "tanaman", "untuk", "pada", "di"} for w in kata
    )
    return umum >= 4


def potong(teks: str) -> list[str]:
    kalimat = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", teks)
    hasil: list[str] = []
    buf = ""
    for k in kalimat:
        if len(buf) + len(k) > PANJANG and buf:
            hasil.append(buf.strip())
            buf = ""
        buf += k + " "
        while len(buf) > PANJANG * 1.6:  # kalimat sangat panjang (tabel atau OCR tanpa titik)
            hasil.append(buf[:PANJANG].strip())
            buf = buf[PANJANG:]
    if buf.strip():
        hasil.append(buf.strip())
    return [p for p in hasil if layak(p)]


def main() -> None:
    dokumen: list[dict[str, Any]] = []
    potongan: list[dict[str, Any]] = []
    for uuid in DOKUMEN:
        meta = _meta(uuid)
        isi = potong(bersihkan(_teks(uuid)))
        if not isi:
            print("lewati (tanpa teks layak):", meta["judul"])
            continue
        dokumen.append(meta)
        potongan += [{"d": len(dokumen) - 1, "t": p} for p in isi]
        print(f"{len(isi):4} potongan  {meta['tahun']}  {meta['judul'][:70]}")
    data = {
        "keterangan": "Potongan teks juknis resmi dari repository.pertanian.go.id, dibangun oleh scripts/bangun_pengetahuan.py.",
        "dokumen": dokumen,
        "potongan": potongan,
    }
    KELUAR.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode("utf-8"), 9))
    print(
        f"{len(dokumen)} dokumen, {len(potongan)} potongan -> {KELUAR} ({KELUAR.stat().st_size // 1024} KB)"
    )


if __name__ == "__main__":
    main()
