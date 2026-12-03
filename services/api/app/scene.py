"""Membangun scene spec dari hasil simulasi."""

from __future__ import annotations

from app.models.scene import (
    BedenganScene,
    LahanScene,
    ObjekScene,
    PenanamanScene,
    SceneSpec,
    StatusScene,
    Terrain,
    ZonaScene,
)
from app.store import Lahan, Skenario

JENIS_OBJEK_3D = {"pohon", "bangunan", "batu", "sumur"}


def _tinggi_objek(jenis: str, r: float | None) -> float:
    if jenis == "pohon":
        return round(max(4.0, (r or 4.5) * 1.35), 2)
    if jenis == "bangunan":
        return round(max(3.0, (r or 5.0) * 0.7), 2)
    if jenis == "batu":
        return round(max(1.2, (r or 2.0) * 0.65), 2)
    if jenis == "sumur":
        return 0.9
    return 4.0


def bangun(lahan: Lahan, sk: Skenario) -> SceneSpec:
    h = sk.hasil
    objek: list[ObjekScene] = []
    zona: list[ZonaScene] = []
    for z in sk.input.zona:
        jenis = z.jenis.strip().lower()
        if jenis in JENIS_OBJEK_3D and z.pusat is not None:
            objek.append(
                ObjekScene(
                    jenis=jenis,
                    pos=z.pusat,
                    tinggi_m=_tinggi_objek(jenis, z.r),
                )
            )
        else:
            zona.append(ZonaScene(**z.model_dump()))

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
        tutupan_awal=lahan.tutupan_awal,
        tekstur_tanah=(
            lahan.pengayaan.tanah.tekstur
            if lahan.pengayaan and lahan.pengayaan.tanah
            else None
        ),
        objek=objek,
        zona=zona,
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
