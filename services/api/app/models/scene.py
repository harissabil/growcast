"""Kontrak scene spec yang dikirim ke frontend (PRD bagian Data).

Koordinat x, y dalam meter lokal terhadap `lahan.asal` (centroid): x ke timur, y ke utara.
Di three.js: x -> x, y -> -z.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.sim import StatusBedengan, Template, Titik


class LahanScene(BaseModel):
    batas: list[Titik]  # lon, lat
    batas_lokal: list[Titik]
    luas_m2: float
    asal: Titik


class Terrain(BaseModel):
    """Heightmap. Sel (baris r, kolom c) berpusat di (x0 + c*grid_m, y0 - r*grid_m).

    Baris 0 di utara. Elevasi dalam meter di atas permukaan laut, baris demi baris.
    Kosong bila pengayaan belum dijalankan.
    """

    grid_m: float = 5
    x0: float = 0
    y0: float = 0
    lebar: int = 0
    tinggi: int = 0
    elevasi: list[float] = Field(default_factory=list)


class ObjekScene(BaseModel):
    jenis: str
    pos: Titik
    tinggi_m: float | None = None


class ZonaScene(BaseModel):
    jenis: str
    pusat: Titik | None = None
    r: float | None = None
    batas: list[Titik] | None = None


class BedenganScene(BaseModel):
    kode: str
    template: Template
    x0: float
    x1: float
    y: float
    lebar: float
    sudut_deg: float = 0.0
    dikunci: bool = False


class PenanamanScene(BaseModel):
    kode: str
    komoditas: str
    tanam: int
    panen: int
    panen_akhir: int
    selesai: int
    rusak_pct: float = 0.0


class StatusScene(BaseModel):
    kode: str
    status: StatusBedengan
    dari: int
    sampai: int


class SceneSpec(BaseModel):
    skenario_id: str
    lahan: LahanScene
    terrain: Terrain
    tutupan_awal: str | None = None
    tekstur_tanah: str | None = None
    objek: list[ObjekScene] = Field(default_factory=list)
    zona: list[ZonaScene] = Field(default_factory=list)
    bedengan: list[BedenganScene]
    penanaman: list[PenanamanScene]
    status: list[StatusScene]
    horizon_minggu: int
    tanggal_mulai: str  # ISO, minggu 0
