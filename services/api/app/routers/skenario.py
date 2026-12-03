from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import aksi, layanan, scene, store
from app.models.scene import SceneSpec
from app.models.sim import Angka, Parameter, Template
from app.sim import pipeline, rincian

router = APIRouter(prefix="/skenario", tags=["skenario"])


class SkenarioRingkas(BaseModel):
    id: str
    lahan_id: str
    induk_id: str | None
    nama: str
    ringkasan: list[Angka]
    kelas_risiko: str
    peringatan: list[str]
    durasi_detik: float


class HasilAksi(BaseModel):
    skenario: SkenarioRingkas
    selisih: list[aksi.Selisih]
    evaluasi_kejadian: pipeline.EvaluasiKejadian | None = None


class BarisBanding(BaseModel):
    nama: str
    satuan: str
    a: float | None
    b: float | None
    selisih: float | None


def _ringkas(sk: store.Skenario, durasi: float) -> SkenarioRingkas:
    return SkenarioRingkas(
        id=sk.id,
        lahan_id=sk.lahan_id,
        induk_id=sk.induk_id,
        nama=sk.nama,
        ringkasan=sk.hasil.ringkasan,
        kelas_risiko=sk.hasil.risiko.kelas_risiko,
        peringatan=sk.hasil.peringatan,
        durasi_detik=round(durasi, 3),
    )


def _jalankan(inp: pipeline.InputSkenario) -> tuple[pipeline.HasilSimulasi, float]:
    t = time.perf_counter()
    h = pipeline.jalankan(inp, store.komoditas())
    return h, time.perf_counter() - t


def buat_skenario(
    lh: store.Lahan, nama: str, parameter: Parameter, template: Template
) -> SkenarioRingkas:
    sid = store.id_baru()
    inp = pipeline.InputSkenario(
        id=sid,
        batas=lh.lokal.batas,
        lingkungan=lh.lingkungan,
        zona=lh.zona,
        template=template,
        parameter=parameter,
    )
    h, durasi = _jalankan(inp)
    sk = store.Skenario(
        id=sid,
        lahan_id=lh.id,
        induk_id=None,
        nama=nama,
        input=inp,
        hasil=h,
        dibuat=store.sekarang(),
    )
    store.simpan_skenario(sk)
    return _ringkas(sk, durasi)


def _ambil(sid: str) -> store.Skenario:
    sk = store.SKENARIO.get(sid)
    if sk is None:
        raise HTTPException(status_code=404, detail="Skenario tidak ditemukan.")
    return sk


@router.get("/bandingkan", response_model=list[BarisBanding])
def bandingkan(a: str, b: str) -> list[BarisBanding]:
    sa, sb = _ambil(a), _ambil(b)
    return [
        BarisBanding(nama=s.nama, satuan=s.satuan, a=s.lama, b=s.baru, selisih=s.selisih)
        for s in aksi.selisih(sa.hasil.ringkasan, sb.hasil.ringkasan)
    ]


def ringkas_skenario(sk: store.Skenario) -> SkenarioRingkas:
    return _ringkas(sk, 0.0)


@router.get("/{sid}", response_model=SkenarioRingkas)
def ambil_skenario(sid: str) -> SkenarioRingkas:
    return ringkas_skenario(_ambil(sid))


@router.get("/{sid}/scene", response_model=SceneSpec)
def ambil_scene(sid: str) -> SceneSpec:
    sk = _ambil(sid)
    return scene.bangun(store.LAHAN[sk.lahan_id], sk)


@router.get("/{sid}/hasil", response_model=pipeline.HasilSimulasi)
def ambil_hasil(sid: str) -> pipeline.HasilSimulasi:
    return _ambil(sid).hasil


@router.get("/{sid}/rincian", response_model=rincian.Rincian)
def ambil_rincian(sid: str) -> rincian.Rincian:
    sk = _ambil(sid)
    return rincian.bangun(sk.hasil, sk.input.parameter, store.komoditas())


@router.post("/{sid}/aksi", response_model=HasilAksi)
def jalankan_aksi(sid: str, body: aksi.Aksi) -> HasilAksi:
    try:
        sk, selisih, evaluasi, durasi = layanan.jalankan_aksi(_ambil(sid), body)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    store.LAHAN[sk.lahan_id].skenario_aktif = sk.id
    return HasilAksi(skenario=_ringkas(sk, durasi), selisih=selisih, evaluasi_kejadian=evaluasi)
