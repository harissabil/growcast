"""Membangun scene spec dari hasil simulasi."""

from __future__ import annotations

from app.models.scene import (
    BedenganScene,
    LahanScene,
    PenanamanScene,
    SceneSpec,
    StatusScene,
    Terrain,
    ZonaScene,
)
from app.store import Lahan, Skenario


def bangun(lahan: Lahan, sk: Skenario) -> SceneSpec:
    h = sk.hasil
    return SceneSpec(
        skenario_id=sk.id,
        lahan=LahanScene(
            batas=lahan.batas,
            batas_lokal=lahan.lokal.batas,
            luas_m2=lahan.lokal.luas_m2,
            asal=lahan.lokal.asal,
        ),
        terrain=(
            Terrain(
                **lahan.pengayaan.heightmap.model_dump(
                    exclude={"sumber", "elevasi", "elevasi_halus"}
                ),
                elevasi=lahan.pengayaan.heightmap.elevasi_halus
                or lahan.pengayaan.heightmap.elevasi,
            )
            if lahan.pengayaan
            else Terrain()
        ),
        zona=[ZonaScene(**z.model_dump()) for z in sk.input.zona],
        bedengan=[
            BedenganScene(
                kode=b.kode,
                template=b.template,
                x0=b.x0,
                x1=b.x1,
                y=b.y,
                lebar=b.lebar,
                sudut_deg=b.sudut_deg,
                dikunci=b.dikunci,
            )
            for b in h.tata_letak.bedengan
        ],
        penanaman=[
            PenanamanScene(
                kode=p.kode,
                komoditas=p.komoditas,
                tanam=p.tanam,
                panen=p.panen,
                panen_akhir=p.panen_akhir,
                selesai=p.selesai,
                rusak_pct=p.rusak_pct,
            )
            for p in h.penanaman
        ],
        status=[
            StatusScene(kode=s.kode, status=s.status, dari=s.dari, sampai=s.sampai)
            for s in h.status
        ],
        horizon_minggu=sk.input.parameter.horizon_minggu,
        tanggal_mulai=sk.input.parameter.tanggal_mulai.isoformat(),
    )
