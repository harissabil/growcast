"""Aksi yang mengubah skenario (dipakai endpoint /skenario/{id}/aksi dan tool chatbot).

Setiap aksi menerima input skenario induk dan mengembalikan input skenario anak.
Angka tidak pernah dihitung di sini: semua lewat pipeline simulasi.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.models.sim import (
    Angka,
    JenisKejadian,
    Kejadian,
    ModelPengelolaan,
    Prioritas,
    RentangStatus,
    StatusBedengan,
)
from app.sim.pipeline import HasilSimulasi, InputSkenario


class UbahParameter(BaseModel):
    tool: Literal["ubah_parameter"] = "ubah_parameter"
    modal: float | None = None
    prioritas: Prioritas | None = None
    model: ModelPengelolaan | None = None
    porsi_pemilik: float | None = Field(default=None, ge=0, le=1)
    harga_sewa_ha_tahun: float | None = None
    harga_jual: dict[str, float] | None = None


class GantiKomoditas(BaseModel):
    tool: Literal["ganti_komoditas"] = "ganti_komoditas"
    kode: list[str] = Field(min_length=1)
    komoditas: str
    paksa: bool = False


class AturStatus(BaseModel):
    tool: Literal["atur_status_bedengan"] = "atur_status_bedengan"
    kode: list[str] = Field(min_length=1)
    status: StatusBedengan
    dari: int
    sampai: int
    alasan: str = ""


class SuntikKejadian(BaseModel):
    tool: Literal["suntik_kejadian"] = "suntik_kejadian"
    jenis: JenisKejadian
    kode: list[str] = Field(default_factory=list)
    komoditas: str | None = None
    minggu: int
    kerusakan_pct: float = Field(ge=0, le=100)


class PilihPemulihan(BaseModel):
    tool: Literal["pilih_pemulihan"] = "pilih_pemulihan"
    kejadian_id: str
    pilihan: Literal["tanam_ulang", "ganti_cepat", "bera"]


class OptimasiUlang(BaseModel):
    tool: Literal["optimasi_ulang"] = "optimasi_ulang"
    pertahankan_kunci: bool = True


Aksi = Annotated[
    UbahParameter | GantiKomoditas | AturStatus | SuntikKejadian | PilihPemulihan | OptimasiUlang,
    Field(discriminator="tool"),
]


class Selisih(BaseModel):
    nama: str
    satuan: str
    lama: float | None
    baru: float | None
    selisih: float | None


def selisih(lama: list[Angka], baru: list[Angka]) -> list[Selisih]:
    peta = {a.nama: a for a in lama}
    hasil = []
    for b in baru:
        a = peta.get(b.nama)
        nilai_lama = a.nilai if a else None
        d = b.nilai - nilai_lama if (b.nilai is not None and nilai_lama is not None) else None
        hasil.append(
            Selisih(nama=b.nama, satuan=b.satuan, lama=nilai_lama, baru=b.nilai, selisih=d)
        )
    return hasil


def _alokasi_induk(h: HasilSimulasi) -> dict[str, str]:
    return dict(h.alokasi.alokasi)


def terapkan(inp: InputSkenario, hasil: HasilSimulasi, aksi: Aksi, id_anak: str) -> InputSkenario:
    bedengan = list(hasil.tata_letak.bedengan)
    base = inp.model_copy(update={"id": id_anak, "bedengan_lama": bedengan})

    if isinstance(aksi, UbahParameter):
        upd: dict[str, object] = {
            k: v
            for k, v in aksi.model_dump(exclude={"tool", "harga_jual"}).items()
            if v is not None
        }
        if aksi.harga_jual:
            upd["harga_override"] = {**inp.parameter.harga_override, **aksi.harga_jual}
        # Parameter baru berarti optimasi ulang; bedengan terkunci tetap jadi batasan.
        return base.model_copy(
            update={"parameter": inp.parameter.model_copy(update=upd), "alokasi_tetap": None}
        )

    if isinstance(aksi, GantiKomoditas):
        ada = {b.kode for b in bedengan}
        salah = [k for k in aksi.kode if k not in ada]
        if salah:
            raise ValueError(f"bedengan tidak ditemukan: {', '.join(salah)}")
        target = set(aksi.kode)
        beds = [
            b.model_copy(update={"dikunci": True, "komoditas_kunci": aksi.komoditas})
            if b.kode in target
            else b
            for b in bedengan
        ]
        alok = _alokasi_induk(hasil)
        for k in aksi.kode:
            alok[k] = aksi.komoditas
        p = inp.parameter
        if aksi.paksa and aksi.komoditas not in p.dipaksa:
            p = p.model_copy(update={"dipaksa": [*p.dipaksa, aksi.komoditas]})
        return base.model_copy(
            update={"bedengan_lama": beds, "alokasi_tetap": alok, "parameter": p}
        )

    if isinstance(aksi, AturStatus):
        baru = [
            RentangStatus(
                kode=k, status=aksi.status, dari=aksi.dari, sampai=aksi.sampai, alasan=aksi.alasan
            )
            for k in aksi.kode
        ]
        return base.model_copy(
            update={"status": [*inp.status, *baru], "alokasi_tetap": _alokasi_induk(hasil)}
        )

    if isinstance(aksi, SuntikKejadian):
        ev = Kejadian(
            id=f"K{len(inp.kejadian) + 1}",
            jenis=aksi.jenis,
            kode=aksi.kode,
            komoditas=aksi.komoditas,
            minggu=aksi.minggu,
            kerusakan_pct=aksi.kerusakan_pct,
        )
        return base.model_copy(
            update={"kejadian": [*inp.kejadian, ev], "alokasi_tetap": _alokasi_induk(hasil)}
        )

    if isinstance(aksi, PilihPemulihan):
        evs = []
        ketemu = False
        for ev in inp.kejadian:
            if ev.id == aksi.kejadian_id:
                ev = ev.model_copy(update={"pemulihan": aksi.pilihan})
                ketemu = True
            evs.append(ev)
        if not ketemu:
            raise ValueError(f"kejadian {aksi.kejadian_id} tidak ditemukan")
        return base.model_copy(update={"kejadian": evs, "alokasi_tetap": _alokasi_induk(hasil)})

    # OptimasiUlang
    beds = bedengan
    if not aksi.pertahankan_kunci:
        beds = [b.model_copy(update={"dikunci": False, "komoditas_kunci": None}) for b in bedengan]
    return base.model_copy(update={"bedengan_lama": beds, "alokasi_tetap": None})
