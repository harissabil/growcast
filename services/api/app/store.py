"""Penyimpanan sementara di memori.

Dipakai sampai Cloud SQL (F-03) tersambung. Skenario tidak pernah ditimpa:
setiap perubahan membuat entri baru dengan induk_id.
"""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

from app import katalog
from app.ai.vision import HasilVision
from app.enrich.lingkungan import HasilPengayaan
from app.geo import Lokal
from app.models.sim import Komoditas, Lingkungan, Zona
from app.sim.pipeline import HasilSimulasi, InputSkenario


class Lahan(BaseModel):
    id: str
    nama: str
    batas: list[tuple[float, float]]
    lokal: Lokal
    lingkungan: Lingkungan = Field(default_factory=Lingkungan)
    zona: list[Zona] = Field(default_factory=list)
    pengayaan: HasilPengayaan | None = None
    skenario_aktif: str | None = None
    tutupan_awal: str | None = None
    session_id: str | None = None
    user_id: str | None = None
    dibuat: datetime


class Foto(BaseModel):
    id: str
    lahan_id: str
    nama_berkas: str
    mime_type: str
    url: str
    object_key: str | None = None
    label: str = ""
    lat: float | None = None
    lon: float | None = None
    arah: float | None = None
    diambil: str | None = None
    di_dalam_lahan: bool | None = None
    jarak_lahan_m: float | None = None
    hasil_vision: HasilVision | None = None
    sumber_analisis: str | None = None
    dibuat: datetime


class Temuan(BaseModel):
    id: str
    foto_id: str
    lahan_id: str
    jenis: str
    x: float
    y: float
    r: float
    keyakinan: float
    dikonfirmasi: bool = False
    atribut: dict[str, object] = Field(default_factory=dict)


class Skenario(BaseModel):
    id: str
    lahan_id: str
    induk_id: str | None
    nama: str
    input: InputSkenario
    hasil: HasilSimulasi
    dibuat: datetime


LAHAN: dict[str, Lahan] = {}
SKENARIO: dict[str, Skenario] = {}
FOTO: dict[str, Foto] = {}
FOTO_BYTES: dict[str, bytes] = {}
TEMUAN: dict[str, Temuan] = {}


def id_baru() -> str:
    return uuid.uuid4().hex[:12]


def sekarang() -> datetime:
    return datetime.now(UTC)


@lru_cache(maxsize=1)
def komoditas() -> dict[str, Komoditas]:
    path = os.environ.get("GROWCAST_KOMODITAS_CSV")
    return katalog.muat(Path(path)) if path else katalog.muat()


def simpan_lahan(lh: Lahan) -> None:
    from app import db

    LAHAN[lh.id] = lh
    db.simpan_lahan_db(lh.id, lh.nama, lh.session_id, lh.user_id, lh.model_dump_json())


def simpan_skenario(sk: Skenario) -> None:
    from app import db

    SKENARIO[sk.id] = sk
    db.simpan_skenario_db(sk.id, sk.lahan_id, sk.induk_id, sk.nama, sk.model_dump_json())


def simpan_foto(f: Foto) -> None:
    from app import db

    FOTO[f.id] = f
    db.simpan_foto_db(f.id, f.lahan_id, f.object_key, f.model_dump_json())


def simpan_temuan(t: Temuan) -> None:
    from app import db

    TEMUAN[t.id] = t
    db.simpan_temuan_db(t.id, t.foto_id, t.lahan_id, t.model_dump_json())


def hapus_temuan(tid: str) -> None:
    from app import db

    TEMUAN.pop(tid, None)
    db.hapus_temuan_db(tid)


def hapus_lahan(lahan_id: str) -> int:
    """Hapus lahan beserta skenario, foto (termasuk berkas di storage), dan temuan (FR-1004).

    Mengembalikan jumlah foto yang dihapus.
    """
    from app import db, storage

    foto_ids = [fid for fid, f in FOTO.items() if f.lahan_id == lahan_id]
    for fid in foto_ids:
        foto = FOTO.pop(fid)
        FOTO_BYTES.pop(fid, None)
        if foto.object_key:
            storage.hapus_objek(foto.object_key)
    for tid in [tid for tid, t in TEMUAN.items() if t.lahan_id == lahan_id]:
        TEMUAN.pop(tid, None)
    for sid in [sid for sid, s in SKENARIO.items() if s.lahan_id == lahan_id]:
        SKENARIO.pop(sid, None)
    LAHAN.pop(lahan_id, None)
    db.hapus_lahan_db(lahan_id)
    return len(foto_ids)


def inisialisasi_db() -> bool:
    """Pastikan skema Neon Postgres ada dan muat data yang tersimpan ke cache memori."""
    from app import db

    if not db.aktif():
        return False
    db.pastikan_skema()
    semua = db.muat_semua()
    for row in semua["lahan"]:
        lh = Lahan.model_validate(row)
        LAHAN[lh.id] = lh
    for row in semua["skenario"]:
        sk = Skenario.model_validate(row)
        SKENARIO[sk.id] = sk
    for row in semua["foto"]:
        f = Foto.model_validate(row)
        FOTO[f.id] = f
    for row in semua["temuan"]:
        t = Temuan.model_validate(row)
        TEMUAN[t.id] = t
    pulihkan_skenario_aktif()
    return True


def pulihkan_skenario_aktif() -> list[str]:
    """Arahkan lahan yang skenario aktifnya hilang ke skenario terbaru yang masih ada.

    Data lama bisa menunjuk ke skenario yang tidak pernah tersimpan (sebelum perbaikan
    layanan.jalankan_aksi). Tanpa ini halaman lahan kosong. Mengembalikan id lahan yang dipulihkan.
    """
    dipulihkan = []
    for lh in LAHAN.values():
        if lh.skenario_aktif is None or lh.skenario_aktif in SKENARIO:
            continue
        milik = [s for s in SKENARIO.values() if s.lahan_id == lh.id]
        lh.skenario_aktif = max(milik, key=lambda s: s.dibuat).id if milik else None
        simpan_lahan(lh)
        dipulihkan.append(lh.id)
    return dipulihkan
