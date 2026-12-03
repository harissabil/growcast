from __future__ import annotations

import httpx
from fastapi import APIRouter, Header, HTTPException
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
def simpan_lahan(
    body: LahanMasuk,
    x_session_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> LahanKeluar:
    kesalahan = geo.validasi(body.batas)
    if kesalahan:
        raise HTTPException(status_code=422, detail=kesalahan[0])
    lh = store.Lahan(
        id=store.id_baru(),
        nama=body.nama,
        batas=body.batas,
        lokal=geo.ke_lokal(body.batas),
        session_id=x_session_id,
        user_id=x_user_id,
        dibuat=store.sekarang(),
    )
    store.simpan_lahan(lh)
    return _keluar(lh)


@router.get("", response_model=list[LahanKeluar])
def daftar_lahan(
    x_session_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> list[LahanKeluar]:
    hasil = []
    for lh in store.LAHAN.values():
        if (
            x_user_id
            and lh.user_id == x_user_id
            or x_session_id
            and lh.session_id == x_session_id
            or not x_user_id
            and not x_session_id
        ):
            hasil.append(_keluar(lh))
    return hasil


@router.post("/demo", response_model=LahanKeluar)
def buat_lahan_demo(
    x_session_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> LahanKeluar:
    """Buat atau buka proyek lahan demo nyata (Cianjur 0,61 ha) lengkap dengan skenario awal."""
    nama_demo = "Kebun Demo Cianjur"
    for lh in store.LAHAN.values():
        if lh.nama == nama_demo and lh.skenario_aktif in store.SKENARIO:
            return _keluar(lh)
    batas = [
        (107.0, -6.76),
        (107.00072, -6.76004),
        (107.00068, -6.76066),
        (107.0003, -6.76078),
        (106.99996, -6.7606),
    ]
    lh = store.Lahan(
        id=store.id_baru(),
        nama=nama_demo,
        batas=batas,
        lokal=geo.ke_lokal(batas),
        lingkungan=Lingkungan(
            suhu_bulanan_c=[21.2, 21.3, 21.6, 21.8, 21.7, 21.2, 20.8, 20.9, 21.4, 21.8, 21.6, 21.3],
            hujan_bulanan_mm=[280, 260, 240, 190, 130, 85, 65, 70, 110, 180, 250, 290],
            tinggi_m=1150.0,
            ph=6.1,
            lereng_pct=4.2,
            arah_lereng_deg=145.0,
            drainase=0.82,
        ),
        zona=[Zona(jenis="genangan", pusat=(-14.0, -16.0), r=5.0)],
        session_id=x_session_id,
        user_id=x_user_id,
        dibuat=store.sekarang(),
    )
    store.simpan_lahan(lh)
    sk = buat_skenario(
        lh,
        "Skenario awal",
        Parameter(modal=50_000_000, harga_sewa_ha_tahun=15_000_000),
        Template.bedengan_mulsa,
    )
    lh.skenario_aktif = sk.id
    store.simpan_lahan(lh)
    return _keluar(lh)


@router.post("/{lahan_id}/skenario", response_model=SkenarioRingkas)
def skenario_baru(lahan_id: str, body: SkenarioMasuk) -> SkenarioRingkas:
    lh = _ambil(lahan_id)
    if body.lingkungan is not None:
        lh.lingkungan = body.lingkungan
    if body.zona is not None:
        lh.zona = body.zona
    sk = buat_skenario(lh, body.nama, body.parameter, body.template)
    lh.skenario_aktif = sk.id
    store.simpan_lahan(lh)
    return sk


class LingkunganKeluar(BaseModel):
    tinggi_rata_m: float
    lereng_rata_pct: float
    lereng_maks_pct: float
    arah_lereng_deg: float | None
    suhu_bulanan_c: list[float]
    hujan_bulanan_mm: list[float]
    hujan_tahunan_mm: float
    ph: float | None = None
    drainase: float | None = None
    c_organik_g_kg: float | None = None
    tekstur_tanah: str | None = None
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
    store.simpan_lahan(lh)
    return LingkunganKeluar(
        **h.kemiringan.model_dump(),
        suhu_bulanan_c=h.iklim.suhu_bulanan_c,
        hujan_bulanan_mm=h.iklim.hujan_bulanan_mm,
        hujan_tahunan_mm=h.iklim.hujan_tahunan_mm,
        ph=h.tanah.ph if h.tanah else None,
        drainase=h.tanah.drainase if h.tanah else None,
        c_organik_g_kg=h.tanah.c_organik_g_kg if h.tanah else None,
        tekstur_tanah=h.tanah.tekstur if h.tanah else None,
        sumber=h.sumber,
        belum_tersedia=h.belum_tersedia,
    )


@router.get("/{lahan_id}/skenario", response_model=list[SkenarioRingkas])
def daftar_skenario(lahan_id: str) -> list[SkenarioRingkas]:
    _ambil(lahan_id)
    return [ringkas_skenario(s) for s in store.SKENARIO.values() if s.lahan_id == lahan_id]


@router.delete("/{lahan_id}")
def hapus_lahan(
    lahan_id: str,
    x_session_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> dict[str, int | bool]:
    lh = _ambil(lahan_id)
    milik_user = bool(x_user_id) and lh.user_id == x_user_id
    milik_sesi = bool(x_session_id) and lh.session_id == x_session_id
    if (lh.user_id or lh.session_id) and not (milik_user or milik_sesi):
        raise HTTPException(status_code=403, detail="Lahan ini bukan milik sesi Anda.")
    jumlah_foto = store.hapus_lahan(lahan_id)
    return {"dihapus": True, "foto": jumlah_foto}


@router.get("/{lahan_id}", response_model=LahanKeluar)
def ambil_lahan(lahan_id: str) -> LahanKeluar:
    return _keluar(_ambil(lahan_id))
