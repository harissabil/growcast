"""Router foto lahan dan temuan Vision AI (FR-201 sampai FR-206)."""

from __future__ import annotations

import base64
import io

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from app import geo, storage, store
from app.ai import vision
from app.models.sim import Zona

router = APIRouter(tags=["foto"])

MAKS_BYTES = 10 * 1024 * 1024  # 10 MB
MIME_DIIZINKAN = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
JARAK_LUAR_LAHAN_M = 30.0


class FotoMasuk(BaseModel):
    data_url: str = Field(min_length=20)
    nama_berkas: str = Field(default="foto.jpg", max_length=120)
    label: str = Field(default="", max_length=80)
    lat: float | None = None
    lon: float | None = None
    arah: float | None = Field(default=None, ge=0.0, le=360.0)
    diambil: str | None = None


class TemuanKeluar(BaseModel):
    id: str
    foto_id: str
    lahan_id: str
    jenis: str
    x: float
    y: float
    r: float
    keyakinan: float
    dikonfirmasi: bool
    atribut: dict[str, object] = Field(default_factory=dict)


class FotoKeluar(BaseModel):
    id: str
    lahan_id: str
    nama_berkas: str
    mime_type: str
    url: str
    object_key: str | None = None
    label: str
    lat: float | None
    lon: float | None
    arah: float | None
    diambil: str | None
    di_dalam_lahan: bool | None
    jarak_lahan_m: float | None
    hasil_vision: vision.HasilVision | None
    sumber_analisis: str | None
    temuan: list[TemuanKeluar] = Field(default_factory=list)


class TemuanUbah(BaseModel):
    dikonfirmasi: bool | None = None
    x: float | None = None
    y: float | None = None
    r: float | None = Field(default=None, ge=0.5, le=50.0)
    hapus: bool = False


def _urai_gambar(data_url: str) -> tuple[bytes, str]:
    isi = data_url.split(",", 1)[1] if "," in data_url else data_url
    try:
        mentah = base64.b64decode(isi, validate=True)
    except Exception as e:
        raise HTTPException(status_code=422, detail="Format gambar tidak valid.") from e
    if len(mentah) > MAKS_BYTES:
        raise HTTPException(status_code=422, detail="Ukuran foto maksimal 10 MB.")
    try:
        with Image.open(io.BytesIO(mentah)) as img:
            fmt = (img.format or "").upper()
            if fmt not in MIME_DIIZINKAN:
                raise HTTPException(
                    status_code=422, detail="Foto harus berformat JPEG, PNG, atau WEBP."
                )
            return mentah, MIME_DIIZINKAN[fmt]
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError) as e:
        raise HTTPException(status_code=422, detail="Berkas bukan gambar yang valid.") from e


def _temuan_keluar(t: store.Temuan) -> TemuanKeluar:
    return TemuanKeluar(**t.model_dump())


def _foto_keluar(f: store.Foto) -> FotoKeluar:
    temuan = [_temuan_keluar(t) for t in store.TEMUAN.values() if t.foto_id == f.id]
    return FotoKeluar(
        id=f.id,
        lahan_id=f.lahan_id,
        nama_berkas=f.nama_berkas,
        mime_type=f.mime_type,
        url=f.url,
        object_key=f.object_key,
        label=f.label,
        lat=f.lat,
        lon=f.lon,
        arah=f.arah,
        diambil=f.diambil,
        di_dalam_lahan=f.di_dalam_lahan,
        jarak_lahan_m=f.jarak_lahan_m,
        hasil_vision=f.hasil_vision,
        sumber_analisis=f.sumber_analisis,
        temuan=temuan,
    )


def sinkron_zona_lahan(lahan_id: str) -> None:
    """Bangun ulang zona lahan dari semua temuan yang sudah dikonfirmasi user."""
    lh = store.LAHAN.get(lahan_id)
    if lh is None:
        return
    dikonfirmasi = [t for t in store.TEMUAN.values() if t.lahan_id == lahan_id and t.dikonfirmasi]
    lh.zona = [Zona(jenis=t.jenis, pusat=(t.x, t.y), r=t.r) for t in dikonfirmasi]
    store.simpan_lahan(lh)


@router.post("/lahan/{lahan_id}/foto", response_model=FotoKeluar)
def unggah_foto(lahan_id: str, body: FotoMasuk) -> FotoKeluar:
    lh = store.LAHAN.get(lahan_id)
    if lh is None:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")
    mentah, mime = _urai_gambar(body.data_url)

    di_dalam: bool | None = None
    jarak: float | None = None
    if body.lat is not None and body.lon is not None:
        lok = geo.titik_ke_lokal(lh.lokal.asal, body.lon, body.lat)
        jarak = geo.jarak_ke_lahan_m(lh.lokal.batas, lok)
        di_dalam = jarak <= JARAK_LUAR_LAHAN_M

    fid = store.id_baru()
    eks = mime.split("/")[-1].replace("jpeg", "jpg")
    kunci_objek = f"lahan/{lahan_id}/{fid}.{eks}"
    disimpan_s3 = storage.simpan_objek(kunci_objek, mentah, mime)

    foto = store.Foto(
        id=fid,
        lahan_id=lahan_id,
        nama_berkas=body.nama_berkas,
        mime_type=mime,
        url=f"/foto/{fid}/berkas",
        object_key=kunci_objek if disimpan_s3 else None,
        label=body.label,
        lat=body.lat,
        lon=body.lon,
        arah=body.arah,
        diambil=body.diambil,
        di_dalam_lahan=di_dalam,
        jarak_lahan_m=jarak,
        dibuat=store.sekarang(),
    )
    store.simpan_foto(foto)
    store.FOTO_BYTES[fid] = mentah
    return _foto_keluar(foto)


@router.get("/lahan/{lahan_id}/foto", response_model=list[FotoKeluar])
def daftar_foto(lahan_id: str) -> list[FotoKeluar]:
    if lahan_id not in store.LAHAN:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")
    return [_foto_keluar(f) for f in store.FOTO.values() if f.lahan_id == lahan_id]


@router.get("/foto/{foto_id}/berkas")
def ambil_berkas_foto(foto_id: str) -> Response:
    foto = store.FOTO.get(foto_id)
    if foto is None:
        raise HTTPException(status_code=404, detail="Foto tidak ditemukan.")
    mentah = store.FOTO_BYTES.get(foto_id)
    if mentah is None and foto.object_key:
        mentah = storage.ambil_objek(foto.object_key)
        if mentah is not None:
            store.FOTO_BYTES[foto_id] = mentah
    if mentah is None:
        raise HTTPException(status_code=404, detail="Berkas foto tidak ditemukan.")
    return Response(content=mentah, media_type=foto.mime_type)


@router.post("/foto/{foto_id}/analisis", response_model=FotoKeluar)
def jalankan_analisis_foto(foto_id: str) -> FotoKeluar:
    foto = store.FOTO.get(foto_id)
    if foto is None:
        raise HTTPException(status_code=404, detail="Foto tidak ditemukan.")
    mentah = store.FOTO_BYTES.get(foto_id)
    if mentah is None and foto.object_key:
        mentah = storage.ambil_objek(foto.object_key)
    if mentah is None:
        raise HTTPException(status_code=404, detail="Berkas foto tidak ditemukan.")
    lh = store.LAHAN.get(foto.lahan_id)
    if lh is None:
        raise HTTPException(status_code=404, detail="Lahan tidak ditemukan.")

    hasil, sumber = vision.analisis_foto(mentah, foto.mime_type, foto.label)
    foto.hasil_vision = hasil
    foto.sumber_analisis = sumber
    store.simpan_foto(foto)
    lh.tutupan_awal = hasil.tutupan.value

    lama = [tid for tid, t in store.TEMUAN.items() if t.foto_id == foto_id]
    for tid in lama:
        store.hapus_temuan(tid)

    kamera_lokal = (
        geo.titik_ke_lokal(lh.lokal.asal, foto.lon, foto.lat)
        if foto.lat is not None and foto.lon is not None
        else (0.0, 0.0)
    )
    ada_genangan = False
    for obj in hasil.objek:
        if obj.jenis == vision.JenisObjek.genangan:
            ada_genangan = True
        jumlah = min(obj.jumlah, 5)
        for i in range(jumlah):
            x, y = vision.proyeksikan_posisi(
                kamera_lokal, foto.arah, obj.arah_relatif, obj.jarak_m, i, jumlah
            )
            tid = store.id_baru()
            store.simpan_temuan(
                store.Temuan(
                    id=tid,
                    foto_id=foto_id,
                    lahan_id=foto.lahan_id,
                    jenis=obj.jenis.value,
                    x=x,
                    y=y,
                    r=vision.RADIUS_DEFAULT[obj.jenis],
                    keyakinan=hasil.keyakinan,
                    dikonfirmasi=False,
                    atribut={
                        "arah_relatif": obj.arah_relatif.value,
                        "jarak_m": obj.jarak_m,
                        "tutupan": hasil.tutupan.value,
                    },
                )
            )

    if hasil.genangan and not ada_genangan:
        x, y = vision.proyeksikan_posisi(
            kamera_lokal, foto.arah, vision.ArahRelatif.tengah, 10.0, 0, 1
        )
        tid = store.id_baru()
        store.simpan_temuan(
            store.Temuan(
                id=tid,
                foto_id=foto_id,
                lahan_id=foto.lahan_id,
                jenis=vision.JenisObjek.genangan.value,
                x=x,
                y=y,
                r=vision.RADIUS_DEFAULT[vision.JenisObjek.genangan],
                keyakinan=hasil.keyakinan,
                dikonfirmasi=False,
                atribut={"sumber": "bendera_genangan"},
            )
        )

    sinkron_zona_lahan(foto.lahan_id)
    return _foto_keluar(foto)


@router.patch("/temuan/{temuan_id}", response_model=TemuanKeluar | dict[str, bool])
def ubah_temuan(temuan_id: str, body: TemuanUbah) -> TemuanKeluar | dict[str, bool]:
    t = store.TEMUAN.get(temuan_id)
    if t is None:
        raise HTTPException(status_code=404, detail="Temuan tidak ditemukan.")
    lahan_id = t.lahan_id
    if body.hapus:
        store.hapus_temuan(temuan_id)
        sinkron_zona_lahan(lahan_id)
        return {"dihapus": True}
    if body.dikonfirmasi is not None:
        t.dikonfirmasi = body.dikonfirmasi
    if body.x is not None:
        t.x = round(body.x, 2)
    if body.y is not None:
        t.y = round(body.y, 2)
    if body.r is not None:
        t.r = round(body.r, 2)
    store.simpan_temuan(t)
    sinkron_zona_lahan(lahan_id)
    return _temuan_keluar(t)


@router.delete("/temuan/{temuan_id}")
def hapus_temuan(temuan_id: str) -> dict[str, bool]:
    t = store.TEMUAN.get(temuan_id)
    if t is None:
        raise HTTPException(status_code=404, detail="Temuan tidak ditemukan.")
    lahan_id = t.lahan_id
    store.hapus_temuan(temuan_id)
    sinkron_zona_lahan(lahan_id)
    return {"dihapus": True}
