"""Ekspor laporan PDF studi kelayakan (FR-901)."""

from __future__ import annotations

import base64
import binascii
import re
from datetime import datetime, timedelta, timezone
from io import BytesIO

from fastapi import APIRouter, HTTPException, Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from app import store
from app.ekspor import laporan
from app.sim import rincian

router = APIRouter(prefix="/skenario", tags=["ekspor"])

WIB = timezone(timedelta(hours=7), "WIB")  # Asia/Jakarta, tanpa musim panas
MAKS_GAMBAR = 6_000_000  # karakter data URL
MAKS_SISI = 4096  # piksel
DATA_URL = re.compile(r"^data:image/(png|jpeg);base64,(.+)$", re.S)


class MintaLaporan(BaseModel):
    gambar_3d: str | None = Field(default=None, max_length=MAKS_GAMBAR)


def _gambar(data_url: str | None) -> bytes | None:
    """Data URL PNG/JPEG dari kanvas 3D. Diperiksa dengan Pillow sebelum masuk PDF."""
    if not data_url:
        return None
    m = DATA_URL.match(data_url)
    if not m:
        raise HTTPException(status_code=422, detail="Gambar 3D harus PNG atau JPEG.")
    try:
        mentah = base64.b64decode(m.group(2), validate=True)
        with Image.open(BytesIO(mentah)) as im:
            if im.format not in ("PNG", "JPEG") or max(im.size) > MAKS_SISI:
                raise HTTPException(status_code=422, detail="Gambar 3D tidak valid.")
            im.verify()
    except (binascii.Error, UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise HTTPException(status_code=422, detail="Gambar 3D tidak valid.") from e
    return mentah


def _nama_berkas(nama: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", nama.lower()).strip("-") or "lahan"
    return f"growcast-{slug[:40]}.pdf"


def data_laporan(sid: str, gambar: bytes | None) -> laporan.DataLaporan:
    sk = store.SKENARIO.get(sid)
    if sk is None:
        raise HTTPException(status_code=404, detail="Skenario tidak ditemukan.")
    lh = store.LAHAN[sk.lahan_id]
    kom = store.komoditas()
    return laporan.DataLaporan(
        nama_lahan=lh.nama,
        asal=lh.lokal.asal,
        luas_m2=lh.lokal.luas_m2,
        batas_lokal=lh.lokal.batas,
        zona=sk.input.zona,
        lingkungan=sk.input.lingkungan,
        pengayaan=lh.pengayaan,
        nama_skenario=sk.nama,
        hasil=sk.hasil,
        rincian=rincian.bangun(sk.hasil, sk.input.parameter, kom),
        komoditas=kom,
        dicetak=datetime.now(WIB),
        gambar_3d=gambar,
    )


def _pdf(sid: str, gambar: bytes | None) -> Response:
    data = data_laporan(sid, gambar)
    return Response(
        content=laporan.buat(data),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{_nama_berkas(data.nama_lahan)}"'},
    )


@router.get("/{sid}/ekspor.pdf", response_class=Response)
def ekspor_tanpa_gambar(sid: str) -> Response:
    return _pdf(sid, None)


@router.post("/{sid}/ekspor.pdf", response_class=Response)
def ekspor(sid: str, body: MintaLaporan) -> Response:
    return _pdf(sid, _gambar(body.gambar_3d))
