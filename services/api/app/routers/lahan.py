from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import geo, store
from app.enrich import lingkungan as enrich
from app.models.sim import Lingkungan, Parameter, Template, Zona
from app.routers.skenario import SkenarioRingkas, buat_skenario, ringkas_skenario

router = APIRouter(prefix="/lahan", tags=["lahan"])


class LahanMasuk(BaseModel):
    nama: str = Field(min_length=1, max_length=80)
    batas: list[tuple[float, float]]  # [lon, lat]


class LahanKeluar(BaseModel):
    id: str
    nama: str
    luas_m2: float
    luas_ha: float
    asal: tuple[float, float]
    batas_lokal: list[tuple[float, float]]
    skenario_aktif: str | None = None


class SkenarioMasuk(BaseModel):
    nama: str = "Skenario awal"
    parameter: Parameter = Field(default_factory=Parameter)
    template: Template = Template.bedengan_mulsa
    lingkungan: Lingkungan | None = None
    zona: list[Zona] | None = None


def _keluar(lh: store.Lahan) -> LahanKeluar:
    return LahanKeluar(
        id=lh.id,
        nama=lh.nama,
        luas_m2=lh.lokal.luas_m2,
        luas_ha=round(lh.lokal.luas_m2 / 10_000, 4),
        asal=lh.lokal.asal,
        batas_lokal=lh.lokal.batas,
        skenario_aktif=lh.skenario_aktif,
    )


@router.post("", response_model=LahanKeluar)
def simpan_lahan(body: LahanMasuk) -> LahanKeluar:
    kesalahan = geo.validasi(body.batas)
    if kesalahan:
        raise HTTPException(status_code=422, detail=kesalahan[0])
    lh = store.Lahan(
        id=store.id_baru(),
        nama=body.nama,
        batas=body.batas,
        lokal=geo.ke_lokal(body.batas),
        dibuat=store.sekarang(),
    )
    store.LAHAN[lh.id] = lh
    return _keluar(lh)


@router.get("", response_model=list[LahanKeluar])
def daftar_lahan() -> list[LahanKeluar]:
    return [_keluar(lh) for lh in store.LAHAN.values()]


@router.post("/{lahan_id}/skenario", response_model=SkenarioRingkas)
def skenario_baru(lahan_id: str, body: SkenarioMasuk) -> SkenarioRingkas:
    lh = _ambil(lahan_id)
    if body.lingkungan is not None:
        lh.lingkungan = body.lingkungan
    if body.zona is not None:
        lh.zona = body.zona
    sk = buat_skenario(lh, body.nama, body.parameter, body.template)
    lh.skenario_aktif = sk.id
    return sk


class LingkunganKeluar(BaseModel):
    tinggi_rata_m: float
    lereng_rata_pct: float
    lereng_maks_pct: float
    arah_lereng_deg: float | None
    suhu_bulanan_c: list[float]
    hujan_bulanan_mm: list[float]
    hujan_tahunan_mm: float
    sumber: list[str]
    belum_tersedia: list[str]


def _ambil(lahan_id: str) -> store.Lahan:
    lh = store.LAHAN.get(lahan_id)
    if lh is None:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")
    return lh


@router.post("/{lahan_id}/lingkungan", response_model=LingkunganKeluar)
def jalankan_pengayaan(lahan_id: str, paksa: bool = False) -> LingkunganKeluar:
    lh = _ambil(lahan_id)
    try:
        h = enrich.perkaya(lh.batas, lh.lokal.asal, lh.lokal.batas, paksa=paksa)
    except (httpx.HTTPError, ValueError) as e:
        raise HTTPException(
            status_code=502, detail="Data elevasi atau iklim belum bisa diambil. Coba lagi."
        ) from e
    lh.pengayaan = h
    lh.lingkungan = h.lingkungan()
    return LingkunganKeluar(
        **h.kemiringan.model_dump(),
        suhu_bulanan_c=h.iklim.suhu_bulanan_c,
        hujan_bulanan_mm=h.iklim.hujan_bulanan_mm,
        hujan_tahunan_mm=h.iklim.hujan_tahunan_mm,
        sumber=h.sumber,
        belum_tersedia=h.belum_tersedia,
    )


@router.get("/{lahan_id}/skenario", response_model=list[SkenarioRingkas])
def daftar_skenario(lahan_id: str) -> list[SkenarioRingkas]:
    _ambil(lahan_id)
    return [ringkas_skenario(s) for s in store.SKENARIO.values() if s.lahan_id == lahan_id]


@router.get("/{lahan_id}", response_model=LahanKeluar)
def ambil_lahan(lahan_id: str) -> LahanKeluar:
    return _keluar(_ambil(lahan_id))
