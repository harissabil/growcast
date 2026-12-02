"""Menjalankan seluruh tahap simulasi untuk satu skenario.

Fungsi murni: tidak ada akses database atau API luar.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.sim import (
    Angka,
    Bedengan,
    Kejadian,
    Komoditas,
    Lingkungan,
    ModelPengelolaan,
    Parameter,
    Penanaman,
    RentangStatus,
    StatusBedengan,
    Template,
    Titik,
    Zona,
)
from app.sim import jadwal, kejadian, kesesuaian, keuangan, optimasi, risiko, tata_letak
from app.sim.kesesuaian import HasilKesesuaian


class InputSkenario(BaseModel):
    id: str
    batas: list[Titik]  # koordinat lokal (m)
    lingkungan: Lingkungan
    zona: list[Zona] = Field(default_factory=list)
    template: Template = Template.bedengan_mulsa
    parameter: Parameter = Field(default_factory=Parameter)
    bedengan_lama: list[Bedengan] = Field(default_factory=list)
    status: list[RentangStatus] = Field(default_factory=list)
    kejadian: list[Kejadian] = Field(default_factory=list)
    alokasi_tetap: dict[str, str] | None = (
        None  # lewati optimasi bila diisi (mis. hasil ganti_komoditas)
    )


class HasilSimulasi(BaseModel):
    skenario_id: str
    tata_letak: tata_letak.TataLetak
    kesesuaian: dict[str, HasilKesesuaian]
    alokasi: optimasi.Alokasi
    penanaman: list[Penanaman]
    keuangan: dict[ModelPengelolaan, keuangan.Keuangan]
    risiko: risiko.Risiko
    ringkasan: list[Angka]
    peringatan: list[str]
    status: list[RentangStatus]


def ringkasan(
    p: Parameter, k: keuangan.Keuangan, r: risiko.Risiko, alok: optimasi.Alokasi
) -> list[Angka]:
    sb, sh = keuangan.SUMBER_BIAYA, keuangan.SUMBER_HARGA
    return [
        Angka(
            nama="modal_awal",
            nilai=k.modal_awal if k.tersedia else None,
            satuan="Rp",
            rumus="defisit kas kumulatif terdalam selama horizon (biaya keluar sebelum panen masuk)",
            sumber=[sb],
        ),
        Angka(
            nama="panen_pertama",
            nilai=k.panen_pertama,
            satuan="minggu",
            rumus="minggu tanam + ceil(umur panen / 7), paling awal di antara penanaman",
            sumber=["tabel komoditas: umur panen"],
        ),
        Angka(
            nama="laba_p50",
            nilai=r.laba_p50,
            satuan="Rp",
            rumus=f"median laba horizon dari {r.putaran} putaran Monte Carlo (seed {r.seed})",
            sumber=[sb, sh],
            asumsi=True,
        ),
        Angka(
            nama="laba_p10",
            nilai=r.laba_p10,
            satuan="Rp",
            rumus="persentil 10 laba Monte Carlo",
            sumber=[sb, sh],
            asumsi=True,
        ),
        Angka(
            nama="laba_p90",
            nilai=r.laba_p90,
            satuan="Rp",
            rumus="persentil 90 laba Monte Carlo",
            sumber=[sb, sh],
            asumsi=True,
        ),
        Angka(
            nama="laba_harapan",
            nilai=k.laba if k.tersedia else None,
            satuan="Rp",
            rumus="jumlah (penjualan - biaya) seluruh minggu, hasil dan harga pada nilai tengah",
            sumber=[sb, sh],
        ),
        Angka(
            nama="minggu_balik_modal",
            nilai=k.minggu_balik_modal,
            satuan="minggu",
            rumus="minggu pertama kas kumulatif kembali >= 0 setelah titik terendahnya",
            sumber=[sb, sh],
        ),
        Angka(
            nama="peluang_balik_modal",
            nilai=r.peluang_balik_modal,
            satuan="porsi",
            rumus=f"porsi putaran Monte Carlo yang balik modal dalam horizon {r.minggu_target} minggu",
            sumber=[sb, sh],
            asumsi=True,
        ),
        *(
            Angka(
                nama=f"balik_modal_{nama}",
                nilai=nilai,
                satuan="minggu",
                rumus=(
                    f"persentil {nama[1:]} minggu balik modal dari {r.putaran} putaran Monte Carlo; "
                    f"kosong bila pada persentil ini modal belum kembali dalam {r.minggu_target} minggu"
                ),
                sumber=[sb, sh],
                asumsi=True,
            )
            for nama, nilai in (("p50", r.balik_p50), ("p10", r.balik_p10), ("p90", r.balik_p90))
        ),
        Angka(
            nama="modal_tambahan",
            nilai=alok.modal_tambahan,
            satuan="Rp",
            rumus="modal untuk alokasi tanpa batas modal - modal user, 0 bila semua bedengan tertanam (koefisien: biaya siklus pertama per m²)",
            sumber=[sb],
        ),
        Angka(
            nama="rasio_rc",
            nilai=k.rasio_rc,
            satuan="rasio",
            rumus="total penerimaan / total biaya",
            sumber=[sb, sh],
        ),
    ]


def jalankan(inp: InputSkenario, komoditas: dict[str, Komoditas]) -> HasilSimulasi:
    p = inp.parameter
    bulan_mulai = p.tanggal_mulai.month
    ks = kesesuaian.hitung_semua(list(komoditas.values()), inp.lingkungan, bulan_mulai, p.dipaksa)

    tl = tata_letak.buat(
        inp.batas, inp.zona, inp.template, inp.lingkungan.lereng_pct, inp.lingkungan.arah_lereng_deg
    )
    tl = tata_letak.cocokkan(inp.bedengan_lama, tl)
    status = kejadian.petakan_status(inp.status, {b.kode for b in tl.bedengan})

    if inp.alokasi_tetap is not None:
        ada = {b.kode for b in tl.bedengan}
        tetap = {kd: c for kd, c in inp.alokasi_tetap.items() if kd in ada}
        alok = optimasi.Alokasi(
            alokasi=tetap,
            target_m2={},
            luas_m2={},
            modal_terpakai=0.0,
            belum_ditanami=[b.kode for b in tl.bedengan if b.kode not in tetap],
            modal_dibutuhkan_penuh=0.0,
            modal_tambahan=0.0,
            bobot=[],
            dikeluarkan={},
            peringatan=[],
            status_lp="tetap",
        )
    else:
        alok = optimasi.hitung(tl.bedengan, komoditas, ks, p, status)

    pn = jadwal.buat(
        alok.alokasi, tl.bedengan, komoditas, status, p.horizon_minggu, p.minggu_tanam_awal
    )
    pn, status = terapkan_kejadian(pn, inp, tl.bedengan, komoditas, ks, status)

    keu = {m: keuangan.hitung(pn, komoditas, p, m, tl.luas_lahan_m2) for m in ModelPengelolaan}
    km = keuangan.komponen(pn, komoditas, p)
    rs = risiko.simulasi(km, pn, komoditas, p, p.model, inp.id, tl.luas_lahan_m2)
    aktif = keu[p.model]
    return HasilSimulasi(
        skenario_id=inp.id,
        tata_letak=tl,
        kesesuaian=ks,
        alokasi=alok,
        penanaman=pn,
        keuangan=keu,
        risiko=rs,
        ringkasan=ringkasan(p, aktif, rs, alok),
        peringatan=alok.peringatan + peringatan_data(pn, komoditas),
        status=status,
    )


def peringatan_data(pn: list[Penanaman], komoditas: dict[str, Komoditas]) -> list[str]:
    """Satu kalimat per jenis peringatan, dengan daftar komoditas yang terkena."""
    per_teks: dict[str, list[str]] = {}
    for c in sorted({x.komoditas for x in pn}):
        for teks in komoditas[c].peringatan_data:
            per_teks.setdefault(teks, []).append(komoditas[c].nama)
    return [f"{', '.join(nama)}: {teks}" for teks, nama in per_teks.items()]


def terapkan_kejadian(
    pn: list[Penanaman],
    inp: InputSkenario,
    bedengan: list[Bedengan],
    komoditas: dict[str, Komoditas],
    ks: dict[str, HasilKesesuaian],
    status: list[RentangStatus],
) -> tuple[list[Penanaman], list[RentangStatus]]:
    p = inp.parameter
    status = list(status)
    for ev in sorted(inp.kejadian, key=lambda e: e.minggu):
        if ev.pemulihan is None:
            pn = kejadian.terapkan(pn, [ev])
            continue
        pilihan = kejadian.Pemulihan(ev.pemulihan)
        cepat = None
        if pilihan == kejadian.Pemulihan.ganti_cepat:
            boleh = {c for c, h in ks.items() if h.lolos}
            skor = {
                k.id: optimasi.bobot(k, p).w_per_m2
                for k in komoditas.values()
                if k.bisa_dipilih and k.id in boleh
            }
            cepat = kejadian.pilih_ganti_cepat(komoditas, boleh, skor)
        if pilihan == kejadian.Pemulihan.bera:
            for x in pn:
                if kejadian.terdampak(x, ev):
                    status.append(
                        RentangStatus(
                            kode=x.kode,
                            status=StatusBedengan.bera,
                            dari=ev.minggu,
                            sampai=x.selesai,
                            alasan=f"bera setelah {ev.jenis.value}",
                        )
                    )
        pn = kejadian.pulihkan(pn, ev, pilihan, bedengan, komoditas, status, p, cepat)
    return pn, status


class DampakPemulihan(BaseModel):
    pilihan: str
    komoditas_pengganti: str | None
    laba_harapan: float
    laba_p50: float | None
    minggu_balik_modal: int | None
    selisih_laba_harapan: float


class EvaluasiKejadian(BaseModel):
    kejadian_id: str
    kerugian: float
    laba_tanpa_kejadian: float
    laba_dengan_kejadian: float
    bedengan_terdampak: list[str]
    pilihan: list[DampakPemulihan]


def evaluasi_kejadian(
    inp: InputSkenario, ev: Kejadian, komoditas: dict[str, Komoditas]
) -> EvaluasiKejadian:
    """Hitung kerugian dan dampak tiap pilihan pemulihan sebelum user memilih."""
    m = inp.parameter.model
    dasar = jalankan(inp, komoditas)
    kena = inp.model_copy(update={"kejadian": [*inp.kejadian, ev]})
    hasil_kena = jalankan(kena, komoditas)
    terdampak = sorted({x.kode for x in dasar.penanaman if kejadian.terdampak(x, ev)})
    laba_dasar = dasar.keuangan[m].laba
    laba_kena = hasil_kena.keuangan[m].laba
    pilihan: list[DampakPemulihan] = []
    for opsi in kejadian.Pemulihan:
        ev2 = ev.model_copy(update={"pemulihan": opsi.value})
        h = jalankan(inp.model_copy(update={"kejadian": [*inp.kejadian, ev2]}), komoditas)
        pengganti = None
        if opsi == kejadian.Pemulihan.ganti_cepat:
            kom_baru = {
                x.komoditas for x in h.penanaman if x.kode in terdampak and x.tanam > ev.minggu
            }
            pengganti = next(iter(sorted(kom_baru)), None)
            if pengganti is None:
                continue
        pilihan.append(
            DampakPemulihan(
                pilihan=opsi.value,
                komoditas_pengganti=pengganti,
                laba_harapan=h.keuangan[m].laba,
                laba_p50=h.risiko.laba_p50,
                minggu_balik_modal=h.keuangan[m].minggu_balik_modal,
                selisih_laba_harapan=round(h.keuangan[m].laba - laba_kena, 2),
            )
        )
    return EvaluasiKejadian(
        kejadian_id=ev.id,
        kerugian=round(laba_dasar - laba_kena, 2),
        laba_tanpa_kejadian=laba_dasar,
        laba_dengan_kejadian=laba_kena,
        bedengan_terdampak=terdampak,
        pilihan=pilihan,
    )
