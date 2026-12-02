"""Data siap tampil untuk laci bawah: model pengelolaan, arus kas, Gantt (FR-802 sampai FR-804).

Fungsi murni. Semua angka diambil dari HasilSimulasi, tidak ada hitungan baru selain
pengelompokan penanaman untuk Gantt.
"""

from __future__ import annotations

from pydantic import BaseModel

from app.models.sim import Komoditas, ModelPengelolaan, Parameter
from app.sim.pipeline import HasilSimulasi


class RingkasModel(BaseModel):
    model: ModelPengelolaan
    aktif: bool
    tersedia: bool
    alasan_tidak_tersedia: str | None
    total_masuk: float | None
    total_keluar: float | None
    laba: float | None
    modal_awal: float | None
    minggu_balik_modal: int | None
    rasio_rc: float | None
    kumulatif: list[float]
    rumus: str


class BalokGantt(BaseModel):
    tanam: int
    panen: int
    panen_akhir: int
    selesai: int
    gelombang: int
    siklus: int
    jumlah_bedengan: int
    luas_m2: float
    rusak_pct: float


class BarisGantt(BaseModel):
    komoditas: str
    nama: str
    balok: list[BalokGantt]


class Rincian(BaseModel):
    skenario_id: str
    horizon_minggu: int
    tanggal_mulai: str
    model_aktif: ModelPengelolaan
    model: list[RingkasModel]
    gantt: list[BarisGantt]


RUMUS_MODEL = {
    ModelPengelolaan.kelola_sendiri: (
        "pemilik menanggung seluruh biaya dan menerima seluruh penjualan"
    ),
    ModelPengelolaan.bagi_hasil: (
        "pemilik menanggung saprodi; penjualan dikurangi saprodi dibagi dengan porsi pemilik {porsi}"
    ),
    ModelPengelolaan.sewa: "pemilik menerima sewa {sewa} per ha per tahun, tanpa biaya tanam",
}


def _rumus(m: ModelPengelolaan, p: Parameter) -> str:
    porsi = f"{p.porsi_pemilik:.2f}".replace(".", ",")
    sewa = "dari user" if p.harga_sewa_ha_tahun is None else f"Rp{p.harga_sewa_ha_tahun:,.0f}"
    return RUMUS_MODEL[m].format(porsi=porsi, sewa=sewa.replace(",", "."))


def bangun(h: HasilSimulasi, p: Parameter, komoditas: dict[str, Komoditas]) -> Rincian:
    model = []
    for m in ModelPengelolaan:
        k = h.keuangan[m]
        ada = k.tersedia
        model.append(
            RingkasModel(
                model=m,
                aktif=m == p.model,
                tersedia=ada,
                alasan_tidak_tersedia=k.alasan_tidak_tersedia,
                total_masuk=k.total_masuk if ada else None,
                total_keluar=k.total_keluar if ada else None,
                laba=k.laba if ada else None,
                modal_awal=k.modal_awal if ada else None,
                minggu_balik_modal=k.minggu_balik_modal if ada else None,
                rasio_rc=k.rasio_rc if ada else None,
                kumulatif=k.kumulatif if ada else [],
                rumus=_rumus(m, p),
            )
        )

    kelompok: dict[str, dict[tuple[int, int, int, int, int, int], list[tuple[float, float]]]] = {}
    for x in h.penanaman:
        kunci = (x.tanam, x.panen, x.panen_akhir, x.selesai, x.gelombang, x.siklus)
        kelompok.setdefault(x.komoditas, {}).setdefault(kunci, []).append((x.luas_m2, x.rusak_pct))
    gantt = []
    for c in sorted(kelompok, key=lambda c: min(k[0] for k in kelompok[c])):
        balok = []
        for (tanam, panen, akhir, selesai, gel, sik), isi in sorted(kelompok[c].items()):
            luas = sum(a for a, _ in isi)
            rusak = sum(a * r for a, r in isi) / luas if luas else 0.0
            balok.append(
                BalokGantt(
                    tanam=tanam,
                    panen=panen,
                    panen_akhir=akhir,
                    selesai=selesai,
                    gelombang=gel,
                    siklus=sik,
                    jumlah_bedengan=len(isi),
                    luas_m2=round(luas, 1),
                    rusak_pct=round(rusak, 1),
                )
            )
        nama = komoditas[c].nama if c in komoditas else c
        gantt.append(BarisGantt(komoditas=c, nama=nama, balok=balok))

    return Rincian(
        skenario_id=h.skenario_id,
        horizon_minggu=p.horizon_minggu,
        tanggal_mulai=p.tanggal_mulai.isoformat(),
        model_aktif=p.model,
        model=model,
        gantt=gantt,
    )
