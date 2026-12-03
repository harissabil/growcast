"""Analisis foto lahan menggunakan Gemini Vision lewat Vertex AI (FR-205).

Keluaran wajib mengikuti skema JSON terstruktur dengan nilai enum dari PRD.
Bila output model tidak valid, coba ulang sekali lalu tolak.
"""

from __future__ import annotations

import math
import os
from enum import StrEnum

from pydantic import BaseModel, Field, ValidationError

from app.ai import gemini


class TutupanLahan(StrEnum):
    tanah_terbuka = "tanah terbuka"
    rumput = "rumput"
    alang_alang = "alang-alang"
    semak = "semak"
    bekas_sawah = "bekas sawah"
    kebun = "kebun"


class KategoriKemiringan(StrEnum):
    datar = "datar"
    landai = "landai"
    sedang = "sedang"
    curam = "curam"


class JenisObjek(StrEnum):
    pohon = "pohon"
    bangunan = "bangunan"
    batu = "batu"
    saluran_air = "saluran air"
    genangan = "genangan"
    sumur = "sumur"


class ArahRelatif(StrEnum):
    kiri = "kiri"
    tengah = "tengah"
    kanan = "kanan"
    belakang = "belakang"


class ObjekFoto(BaseModel):
    jenis: JenisObjek
    jumlah: int = Field(default=1, ge=1, le=50)
    arah_relatif: ArahRelatif = ArahRelatif.tengah
    jarak_m: float = Field(default=10.0, ge=1.0, le=150.0)


class HasilVision(BaseModel):
    """Skema temuan terstruktur per foto (PRD bagian Data)."""

    tutupan: TutupanLahan
    tinggi_vegetasi_cm: int = Field(ge=0, le=500)
    objek: list[ObjekFoto] = Field(default_factory=list)
    genangan: bool = False
    kemiringan: KategoriKemiringan
    warna_tanah: str = Field(min_length=1, max_length=60)
    keyakinan: float = Field(ge=0.0, le=1.0)


RADIUS_DEFAULT: dict[JenisObjek, float] = {
    JenisObjek.pohon: 4.5,
    JenisObjek.bangunan: 5.0,
    JenisObjek.batu: 2.0,
    JenisObjek.saluran_air: 2.5,
    JenisObjek.genangan: 6.0,
    JenisObjek.sumur: 2.5,
}

SUDUT_RELATIF_DEG: dict[ArahRelatif, float] = {
    ArahRelatif.kiri: -35.0,
    ArahRelatif.tengah: 0.0,
    ArahRelatif.kanan: 35.0,
    ArahRelatif.belakang: 180.0,
}

PROMPT_VISION = (
    "Analisis foto lahan pertanian/lahan tidur di Jawa Barat ini untuk studi kelayakan.\n"
    "Kembalikan HANYA JSON valid sesuai skema berikut:\n"
    "- tutupan: salah satu dari [tanah terbuka, rumput, alang-alang, semak, bekas sawah, kebun]\n"
    "- tinggi_vegetasi_cm: perkiraan tinggi vegetasi dalam cm (0 bila tanah terbuka)\n"
    "- objek: daftar objek yang terlihat (pohon, bangunan, batu, saluran air, genangan, sumur), "
    "masing-masing dengan jumlah, arah_relatif (kiri, tengah, kanan, belakang), dan jarak_m\n"
    "- genangan: true bila terlihat genangan air atau tanah sangat becek\n"
    "- kemiringan: salah satu dari [datar, landai, sedang, curam]\n"
    "- warna_tanah: deskripsi singkat warna tanah dalam Bahasa Indonesia (misal coklat gelap)\n"
    "- keyakinan: angka 0 sampai 1 untuk tingkat keyakinan pembacaan foto.\n"
    "Jangan menebak objek yang tidak terlihat di foto."
)


def proyeksikan_posisi(
    kamera_lokal: tuple[float, float],
    arah_kamera_deg: float | None,
    arah_relatif: ArahRelatif,
    jarak_m: float,
    indeks: int = 0,
    total: int = 1,
) -> tuple[float, float]:
    """Hitung posisi lokal (x timur, y utara) objek dari posisi dan arah kamera."""
    dasar = arah_kamera_deg if arah_kamera_deg is not None else 0.0
    sebaran = (indeks - (total - 1) / 2.0) * 10.0 if total > 1 else 0.0
    azimuth_deg = (dasar + SUDUT_RELATIF_DEG[arah_relatif] + sebaran) % 360.0
    rad = math.radians(azimuth_deg)
    # Azimuth 0 = utara (+y), 90 = timur (+x)
    x = kamera_lokal[0] + jarak_m * math.sin(rad)
    y = kamera_lokal[1] + jarak_m * math.cos(rad)
    return (round(x, 2), round(y, 2))


def analisis_dengan_gemini(data_gambar: bytes, mime_type: str = "image/jpeg") -> HasilVision:
    """Panggil Gemini Vision via Vertex AI dengan structured JSON output dan validasi ulang."""
    from google import genai
    from google.genai import types

    model = os.environ.get("GROWCAST_VISION_MODEL") or os.environ["GROWCAST_GEMINI_MODEL"]
    klien = genai.Client(
        vertexai=True,
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
    )
    bagian = [
        types.Part.from_bytes(data=data_gambar, mime_type=mime_type),
        types.Part.from_text(text=PROMPT_VISION),
    ]
    cfg = types.GenerateContentConfig(
        temperature=0.1,
        response_mime_type="application/json",
        response_schema=HasilVision,
    )
    galat_terakhir: Exception | None = None
    isi = types.Content(role="user", parts=bagian)
    for _ in range(2):
        gemini.catat_dan_cek_kuota()
        respons = klien.models.generate_content(model=model, contents=isi, config=cfg)
        teks = respons.text or ""
        try:
            return HasilVision.model_validate_json(teks)
        except ValidationError as err:
            galat_terakhir = err
    raise ValueError("Keluaran Vision AI tidak valid setelah percobaan ulang.") from galat_terakhir


def analisis_fallback(label: str = "") -> HasilVision:
    """Fallback deterministik saat Vertex AI belum aktif atau offline."""
    teks = label.lower()
    objek: list[ObjekFoto] = []
    genangan = False
    tutupan = TutupanLahan.alang_alang
    tinggi = 55

    if "air" in teks or "genang" in teks or "sumber" in teks:
        genangan = True
        objek.append(
            ObjekFoto(
                jenis=JenisObjek.genangan,
                jumlah=1,
                arah_relatif=ArahRelatif.tengah,
                jarak_m=12.0,
            )
        )
    if "tanah" in teks:
        tutupan = TutupanLahan.tanah_terbuka
        tinggi = 5
    elif "utara" in teks or "timur" in teks or "sisi" in teks or not objek:
        objek.append(
            ObjekFoto(
                jenis=JenisObjek.pohon,
                jumlah=2,
                arah_relatif=ArahRelatif.kanan,
                jarak_m=14.0,
            )
        )

    return HasilVision(
        tutupan=tutupan,
        tinggi_vegetasi_cm=tinggi,
        objek=objek,
        genangan=genangan,
        kemiringan=KategoriKemiringan.landai,
        warna_tanah="coklat gelap",
        keyakinan=0.55,
    )


def analisis_foto(
    data_gambar: bytes,
    mime_type: str = "image/jpeg",
    label: str = "",
) -> tuple[HasilVision, str]:
    """Analisis foto: pakai Vertex AI bila dikonfigurasi, fallback bila offline/gagal."""
    if gemini.dikonfigurasi():
        try:
            return analisis_dengan_gemini(data_gambar, mime_type), "vertex_ai"
        except Exception:
            # Fallback aman agar demo tetap berjalan bila ADC/jaringan bermasalah.
            return analisis_fallback(label), "fallback"
    return analisis_fallback(label), "fallback"
