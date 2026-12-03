"""Memuat tabel komoditas dari data/komoditas.csv (ekspor sheet parameter).

Kolom wajib mengikuti sheet:
id, nama, kelompok, template, umur_hari, jarak_cm, tinggi_min, tinggi_max,
produktivitas_t_ha, biaya_ha, harga_kg, kurva_kesesuaian, keluarga, panen_berulang,
sumber, status_data

Kolom opsional (belum ada di sheet, dibaca bila ditambahkan):
biaya_saprodi_ha, biaya_tenaga_ha, jendela_panen_minggu, volatilitas,
catatan_verifikasi (catatan internal tim data, tidak pernah dikirim ke web)

kurva_kesesuaian berisi JSON {"faktor": [min, opt_bawah, opt_atas, maks], ...}
dengan faktor: suhu, hujan, hujan_tahunan, tinggi, ph, lereng, drainase, cahaya.

data/ecocrop.json (FAO ECOCROP) melengkapi faktor suhu, hujan_tahunan, dan ph yang tidak
ada di kurva_kesesuaian. Kurva di CSV selalu menang.
"""

from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

from app.models.sim import Komoditas, Kurva, Template, Volatilitas

DATA = Path(__file__).resolve().parent.parent / "data" / "komoditas.csv"
ECOCROP = DATA.parent / "ecocrop.json"
PENYESUAIAN = DATA.parent / "penyesuaian_2018.json"
FAKTOR = ("suhu", "hujan", "hujan_tahunan", "tinggi", "ph", "lereng", "drainase", "cahaya")
# kunci ecocrop.json -> faktor kesesuaian
FAKTOR_ECOCROP = {"suhu": "suhu", "hujan_tahunan_mm": "hujan_tahunan", "ph": "ph"}
TOLERANSI_BIAYA = 1.0  # Rp
WAJIB = (
    "id", "nama", "kelompok", "template", "umur_hari", "jarak_cm", "tinggi_min", "tinggi_max",
    "produktivitas_t_ha", "biaya_ha", "harga_kg", "kurva_kesesuaian", "keluarga",
    "panen_berulang", "sumber", "status_data",
)  # fmt: skip

# PRD bagian Risiko: cabai, bawang merah, dan tomat masuk kelas volatilitas harga tinggi.
# Dipakai hanya bila kolom volatilitas kosong.
VOLATILITAS_TINGGI_PRD = {"cabai_merah_keriting", "cabai_rawit", "bawang_merah", "tomat"}


def _angka(v: str | None) -> float | None:
    v = (v or "").strip().replace(",", ".")
    return float(v) if v else None


def _jarak(v: str | None) -> tuple[float | None, float | None]:
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*[xX×]\s*(\d+(?:[.,]\d+)?)\s*", v or "")
    if not m:
        return None, None
    return float(m.group(1).replace(",", ".")), float(m.group(2).replace(",", "."))


def _cek_kurva(nama: str, nilai: list[float]) -> Kurva:
    if len(nilai) != 4:
        raise ValueError(f"kurva {nama} harus 4 angka")
    a, b, c, d = (float(x) for x in nilai)
    if not a <= b <= c <= d:
        raise ValueError(f"kurva {nama} tidak urut: {nilai}")
    return (a, b, c, d)


def _kurva(teks: str, tinggi_min: float | None, tinggi_max: float | None) -> dict[str, Kurva]:
    kurva: dict[str, Kurva] = {}
    teks = (teks or "").strip()
    if teks:
        isi = json.loads(teks)
        for faktor, nilai in isi.items():
            if faktor not in FAKTOR:
                raise ValueError(f"faktor kurva tidak dikenal: {faktor}")
            kurva[faktor] = _cek_kurva(faktor, nilai)
    if "tinggi" not in kurva and tinggi_min is not None:
        # Rentang ketinggian sheet dipakai sebagai batas keras (tanpa zona transisi).
        atas = tinggi_max if tinggi_max is not None else math.inf
        kurva["tinggi"] = (tinggi_min, tinggi_min, atas, atas)
    return kurva


def muat_ecocrop(path: Path = ECOCROP) -> dict[str, tuple[str, dict[str, Kurva]]]:
    """id komoditas -> (nama ECOCROP, kurva per faktor)."""
    if not path.exists():
        return {}
    isi = json.loads(path.read_text(encoding="utf-8"))
    hasil: dict[str, tuple[str, dict[str, Kurva]]] = {}
    for kid, v in isi.items():
        kurva = {
            faktor: _cek_kurva(f"{kid}.{kunci}", v[kunci])
            for kunci, faktor in FAKTOR_ECOCROP.items()
            if kunci in v
        }
        hasil[kid] = (str(v.get("ecocrop", kid)), kurva)
    return hasil


def _lengkapi(
    kid: str, kurva: dict[str, Kurva], sumber: str, eco: dict[str, tuple[str, dict[str, Kurva]]]
) -> tuple[dict[str, Kurva], str]:
    if kid not in eco:
        return kurva, sumber
    nama_eco, kurva_eco = eco[kid]
    tambah = [f for f in kurva_eco if f not in kurva]
    if not tambah:
        return kurva, sumber
    label = {"suhu": "suhu", "hujan_tahunan": "hujan tahunan", "ph": "pH"}
    teks = " & ".join(label[f] for f in tambah)
    return {**kurva, **{f: kurva_eco[f] for f in tambah}}, (
        f"{sumber}; kurva {teks}: FAO ECOCROP ({nama_eco})"
    )


class Penyesuaian:
    """Faktor indeks BPS (2018=100) untuk biaya dan harga bersumber SOUH 2018."""

    def __init__(self, path: Path | None) -> None:
        isi = json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else {}
        self.penanda: str | None = isi.get("berlaku_bila_sumber_memuat")
        self.biaya: dict[str, object] = isi.get("biaya", {})
        self.harga: dict[str, object] = isi.get("harga", {})

    def berlaku(self, sumber: str) -> bool:
        return bool(self.penanda) and str(self.penanda) in sumber

    @staticmethod
    def faktor(bagian: dict[str, object]) -> float | None:
        v = bagian.get("nilai")
        if v is None:
            return None
        if not isinstance(v, int | float) or v <= 0:
            raise ValueError("nilai indeks penyesuaian harus angka positif")
        if not bagian.get("periode") or not bagian.get("sumber"):
            raise ValueError("nilai indeks penyesuaian wajib disertai periode dan sumber")
        return float(v) / 100

    @staticmethod
    def label(bagian: dict[str, object], faktor: float) -> str:
        return (
            f"x {faktor:.4f} ({bagian.get('indeks')}, {bagian.get('wilayah') or 'nasional'}, "
            f"{bagian.get('periode')}, {bagian.get('sumber')})"
        )


def muat(
    path: Path = DATA,
    ecocrop: Path | None = ECOCROP,
    penyesuaian: Path | None = PENYESUAIAN,
) -> dict[str, Komoditas]:
    eco = muat_ecocrop(ecocrop) if ecocrop is not None else {}
    pny = Penyesuaian(penyesuaian)
    hasil: dict[str, Komoditas] = {}
    with path.open(encoding="utf-8") as f:
        pembaca = csv.DictReader(f)
        kurang = [k for k in WAJIB if k not in (pembaca.fieldnames or [])]
        if kurang:
            raise ValueError(f"kolom komoditas.csv kurang: {', '.join(kurang)}")
        for r in pembaca:
            kid = r["id"].strip()
            umur = _angka(r["umur_hari"])
            jendela = _angka(r.get("jendela_panen_minggu"))
            baris, tanam = _jarak(r["jarak_cm"])
            tmin, tmax = _angka(r["tinggi_min"]), _angka(r["tinggi_max"])
            vol_teks = (r.get("volatilitas") or "").strip().lower()
            vol = (
                Volatilitas(vol_teks)
                if vol_teks
                else (Volatilitas.tinggi if kid in VOLATILITAS_TINGGI_PRD else None)
            )
            if kid in hasil:
                raise ValueError(f"id komoditas ganda: {kid}")
            total = _angka(r["biaya_ha"])
            sap, ten = _angka(r.get("biaya_saprodi_ha")), _angka(r.get("biaya_tenaga_ha"))
            if (
                total is not None
                and sap is not None
                and ten is not None
                and abs(sap + ten - total) > TOLERANSI_BIAYA
            ):
                raise ValueError(
                    f"{kid}: biaya_saprodi_ha + biaya_tenaga_ha tidak sama dengan biaya_ha"
                )
            kurva, sumber = _lengkapi(
                kid, _kurva(r["kurva_kesesuaian"], tmin, tmax), r["sumber"].strip(), eco
            )
            harga_kg = _angka(r["harga_kg"])
            peringatan: list[str] = []
            if pny.berlaku(r["sumber"]):
                fb, fh = pny.faktor(pny.biaya), pny.faktor(pny.harga)
                belum = [
                    nama
                    for nama, nilai, f in (("biaya", total, fb), ("harga", harga_kg, fh))
                    if nilai is not None and f is None
                ]
                if belum:
                    peringatan.append(
                        f"{' dan '.join(belum)} masih rupiah 2018, belum disesuaikan indeks BPS"
                    )
                if total is not None and fb is not None:
                    total = total * fb
                    sap = sap * fb if sap is not None else None
                    ten = ten * fb if ten is not None else None
                    sumber += f"; biaya {pny.label(pny.biaya, fb)}"
                if harga_kg is not None and fh is not None:
                    harga_kg = harga_kg * fh
                    sumber += f"; harga {pny.label(pny.harga, fh)}"
            hasil[kid] = Komoditas(
                id=kid,
                nama=r["nama"].strip(),
                kelompok=r["kelompok"].strip(),
                template=Template(r["template"].strip()),
                umur_hari=int(umur) if umur is not None else None,
                jendela_panen_minggu=int(jendela) if jendela is not None else None,
                panen_berulang=r["panen_berulang"].strip().lower() == "true",
                jarak_baris_cm=baris,
                jarak_tanam_cm=tanam,
                tinggi_min=tmin,
                tinggi_max=tmax,
                produktivitas_t_ha=_angka(r["produktivitas_t_ha"]),
                biaya_ha_total=total,
                biaya_saprodi_ha=sap,
                biaya_tenaga_ha=ten,
                harga_kg=harga_kg,
                volatilitas=vol,
                keluarga=r["keluarga"].strip() or None,
                kurva=kurva,
                sumber=sumber,
                status_data=r["status_data"].strip(),
                peringatan_data=peringatan,
                catatan_verifikasi=(r.get("catatan_verifikasi") or "").strip(),
            )
    return hasil
