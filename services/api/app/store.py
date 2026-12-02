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
    dibuat: datetime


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


def id_baru() -> str:
    return uuid.uuid4().hex[:12]


def sekarang() -> datetime:
    return datetime.now(UTC)


@lru_cache(maxsize=1)
def komoditas() -> dict[str, Komoditas]:
    path = os.environ.get("GROWCAST_KOMODITAS_CSV")
    return katalog.muat(Path(path)) if path else katalog.muat()
