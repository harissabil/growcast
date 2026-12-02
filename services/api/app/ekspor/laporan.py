"""Laporan PDF studi kelayakan (FR-901).

Fungsi murni: data lahan dan skenario masuk, bytes PDF keluar. Tidak ada hitungan baru,
semua angka diambil dari HasilSimulasi, Rincian, dan pengayaan. Gaya mengikuti token UI:
Plus Jakarta Sans Regular dan Bold, 4 ukuran huruf, 2 warna, tabel tanpa garis.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path

from fpdf import FPDF, FontFace
from fpdf.enums import TableCellFillMode, XPos, YPos
from PIL import Image

from app.ai import format as f
from app.enrich.lingkungan import HasilPengayaan
from app.models.sim import Bedengan, Komoditas, Lingkungan, Titik, Zona
from app.sim import kesesuaian, rincian
from app.sim.pipeline import HasilSimulasi
from app.sim.tata_letak import TataLetak, urai_kode

FONT = Path(__file__).resolve().parents[2] / "data" / "font"

# Token warna (apps/web/styles/tokens.css).
NEUTRAL_900 = (0x1C, 0x21, 0x1E)
NEUTRAL_500 = (0x6A, 0x71, 0x6C)
NEUTRAL_100 = (0xEE, 0xEF, 0xEA)
GREEN_700 = (0x2F, 0x6B, 0x3A)
GREEN_500 = (0x6E, 0x9F, 0x6A)
GREEN_100 = (0xE2, 0xED, 0xDF)
PUTIH = (0xFF, 0xFF, 0xFF)

# Empat ukuran huruf (pt).
UK_JUDUL, UK_BAGIAN, UK_TEKS, UK_KECIL = 18, 12, 9.5, 8
BARIS = 5.0  # tinggi baris teks (mm)
MARGIN = 16.0

NAMA_MODEL = {"kelola_sendiri": "Kelola sendiri", "bagi_hasil": "Bagi hasil", "sewa": "Sewa"}
BULAN_PENDEK = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")
PENAFIAN = (
    "Laporan ini hasil simulasi Growcast berdasarkan data publik dan asumsi yang disebut di "
    "bagian Sumber data. Bukan nasihat keuangan atau jaminan hasil. Periksa ulang biaya dan "
    "harga setempat sebelum mengambil keputusan."
)


@dataclass
class DataLaporan:
    nama_lahan: str
    asal: Titik  # lon, lat centroid
    luas_m2: float
    batas_lokal: list[Titik]
    zona: list[Zona]
    lingkungan: Lingkungan
    pengayaan: HasilPengayaan | None
    nama_skenario: str
    hasil: HasilSimulasi
    rincian: rincian.Rincian
    komoditas: dict[str, Komoditas]
    dicetak: datetime  # Asia/Jakarta
    gambar_3d: bytes | None = None  # PNG atau JPEG dari kanvas 3D


def tanpa_dash(teks: str) -> str:
    """Aturan anti-slop: tidak ada em dash di teks. Data dari luar (catatan sumber, nama lahan)
    bisa membawanya, jadi diganti di satu titik keluaran PDF. En dash jadi tanda hubung."""
    teks = re.sub(r"\s*\u2014\s*", ", ", teks)
    return teks.replace("\u2013", "-")


def tanggal_pendek(d: date) -> str:
    return f"{d.day} {BULAN_PENDEK[d.month - 1]} {d.year}"


def rp_tanda(n: float | None) -> str:
    """Kas kumulatif boleh negatif tanpa berarti rugi: pakai tanda minus saja."""
    if n is None:
        return "tidak tersedia"
    return f"-{f.rupiah(-n)}" if n < 0 else f.rupiah(n)


def _nilai(h: HasilSimulasi, nama: str) -> float | None:
    return next((a.nilai for a in h.ringkasan if a.nama == nama), None)


class _Pdf(FPDF):
    def __init__(self, judul_kaki: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.judul_kaki = judul_kaki
        self.set_margins(MARGIN, MARGIN, MARGIN)
        self.set_auto_page_break(auto=True, margin=MARGIN + 6)
        self.add_font("jakarta", "", str(FONT / "PlusJakartaSans-Regular.ttf"))
        self.add_font("jakarta", "B", str(FONT / "PlusJakartaSans-Bold.ttf"))
        self.set_text_color(*NEUTRAL_900)
        self.set_font("jakarta", "", UK_TEKS)
        self.alias_nb_pages()
        self.set_creator("Growcast")
        self.set_lang("id")

    def normalize_text(self, text: str) -> str:
        # Dipanggil fpdf2 untuk semua teks (cell, multi_cell, text, tabel).
        return super().normalize_text(tanpa_dash(text))

    def footer(self) -> None:
        self.set_y(-MARGIN)
        self.set_font("jakarta", "", UK_KECIL)
        self.set_text_color(*NEUTRAL_500)
        self.cell(0, BARIS, self.judul_kaki, align="L")
        self.set_x(MARGIN)
        self.cell(0, BARIS, f"Halaman {self.page_no()} dari {{nb}}", align="R")
        self.set_text_color(*NEUTRAL_900)

    @property
    def lebar(self) -> float:
        return float(self.epw)

    def sisa(self) -> float:
        return float(self.page_break_trigger - self.get_y())

    def pastikan(self, mm: float) -> None:
        if self.sisa() < mm:
            self.add_page()

    def bagian(self, teks: str, butuh: float = 40) -> None:
        self.pastikan(butuh)
        self.ln(4)
        self.set_font("jakarta", "B", UK_BAGIAN)
        self.cell(0, 8, teks, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font("jakarta", "", UK_TEKS)
        self.ln(1)

    def paragraf(
        self, teks: str, ukuran: float = UK_TEKS, warna: tuple[int, int, int] = NEUTRAL_900
    ) -> None:
        self.set_font("jakarta", "", ukuran)
        self.set_text_color(*warna)
        self.multi_cell(0, BARIS, teks, markdown=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(*NEUTRAL_900)
        self.set_font("jakarta", "", UK_TEKS)

    def tabel(
        self,
        kepala: list[str],
        baris: list[list[str]],
        lebar: list[float],
        angka: set[int] | None = None,
        markdown: bool = False,
    ) -> None:
        """Tabel tanpa garis, baris genap neutral-100, kolom angka rata kanan."""
        angka = angka or set()
        rata = tuple("RIGHT" if i in angka else "LEFT" for i in range(len(kepala)))
        self.set_font("jakarta", "", UK_KECIL)
        # Sel yang tidak diisi memakai warna isi aktif: pastikan putih.
        self.set_fill_color(*PUTIH)
        with self.table(
            col_widths=tuple(lebar),
            text_align=rata,
            borders_layout="NONE",
            cell_fill_color=NEUTRAL_100,
            cell_fill_mode=TableCellFillMode.EVEN_ROWS,
            headings_style=FontFace(emphasis="BOLD", fill_color=PUTIH),
            line_height=BARIS,
            padding=(1, 1.5),
            width=self.lebar,
            markdown=markdown,
        ) as t:
            r = t.row()
            for k in kepala:
                r.cell(k)
            for b in baris:
                r = t.row()
                for isi in b:
                    r.cell(isi)
        self.set_font("jakarta", "", UK_TEKS)
        self.ln(2)


# ------------------------------------------------------------------ bagian laporan


def _sampul(pdf: _Pdf, d: DataLaporan) -> None:
    h, p = d.hasil, d.rincian
    pdf.add_page()
    pdf.set_font("jakarta", "B", UK_JUDUL)
    pdf.multi_cell(0, 9, f"Studi kelayakan {d.nama_lahan}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("jakarta", "", UK_TEKS)
    pdf.set_text_color(*NEUTRAL_500)
    lon, lat = d.asal
    mulai = date.fromisoformat(p.tanggal_mulai)
    pdf.multi_cell(
        0,
        BARIS,
        f"{d.nama_skenario}, model {NAMA_MODEL[p.model_aktif].lower()}. "
        f"Luas {f.luas(d.luas_m2)} ({f.angka(d.luas_m2 / 10_000, 2)} ha), "
        f"titik tengah {f.angka(lat, 5)}, {f.angka(lon, 5)}. "
        f"Mulai {f.tanggal(mulai)}, horizon {p.horizon_minggu} minggu. "
        f"Dicetak {f.tanggal(d.dicetak.date())} pukul {d.dicetak:%H.%M} WIB.",
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_text_color(*NEUTRAL_900)
    pdf.ln(4)

    balik = _nilai(h, "balik_modal_p50")
    b10, b90 = _nilai(h, "balik_modal_p10"), _nilai(h, "balik_modal_p90")
    peluang = _nilai(h, "peluang_balik_modal")
    H = p.horizon_minggu
    rentang = ""
    if b10 is not None:
        ujung = f"lebih dari {H} minggu" if b90 is None else f"ke-{int(b90)}"
        rentang = f", rentang minggu ke-{int(b10)} sampai {ujung}"
    item = [
        ("Modal awal", f.rupiah(_nilai(h, "modal_awal"))),
        ("Panen pertama", f.minggu(_nilai(h, "panen_pertama"))),
        (
            f"Laba P50 (P10 {f.rupiah(_nilai(h, 'laba_p10'))} sampai P90 {f.rupiah(_nilai(h, 'laba_p90'))})",
            f.rupiah(_nilai(h, "laba_p50")),
        ),
        (
            f"Balik modal, peluang {f.persen(peluang)} dalam {H} minggu{rentang}",
            f"belum dalam {H} minggu" if balik is None else f.minggu(balik),
        ),
        ("Risiko", h.risiko.kelas_risiko),
    ]
    kolom = pdf.lebar / 2
    for i, (label, isi) in enumerate(item):
        x = MARGIN + (i % 2) * kolom
        if i % 2 == 0:
            y = pdf.get_y()
        pdf.set_xy(x, y)
        pdf.set_font("jakarta", "", UK_KECIL)
        pdf.set_text_color(*NEUTRAL_500)
        pdf.multi_cell(kolom - 4, 4, label, new_x=XPos.LEFT, new_y=YPos.NEXT)
        pdf.set_text_color(*NEUTRAL_900)
        pdf.set_font("jakarta", "B", UK_JUDUL)
        pdf.cell(kolom - 4, 9, isi, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if i % 2 == 0:
            y_kiri = pdf.get_y()
        else:
            pdf.set_y(max(pdf.get_y(), y_kiri) + 3)
    if len(item) % 2:
        pdf.set_y(y_kiri + 3)
    pdf.set_font("jakarta", "", UK_TEKS)

    if h.peringatan:
        pdf.ln(2)
        pdf.set_fill_color(*GREEN_100)
        pdf.set_font("jakarta", "", UK_KECIL)
        pdf.multi_cell(
            0,
            4.5,
            "**Perhatian:** " + ". ".join(h.peringatan) + ".",
            fill=True,
            markdown=True,
            padding=2,
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.set_font("jakarta", "", UK_TEKS)
    pdf.ln(3)
    pdf.paragraf(PENAFIAN, UK_KECIL, NEUTRAL_500)


def _peta(pdf: _Pdf, d: DataLaporan) -> None:
    """Denah lahan dari koordinat lokal: batas, zona, bedengan bernomor per komoditas."""
    tl: TataLetak = d.hasil.tata_letak
    pdf.bagian("Denah lahan dan tata letak", butuh=110)
    xs = [x for x, _ in d.batas_lokal]
    ys = [y for _, y in d.batas_lokal]
    lebar_m, tinggi_m = max(xs) - min(xs), max(ys) - min(ys)
    kotak_w, kotak_h = pdf.lebar * 0.68, 105.0
    skala = min(kotak_w / max(lebar_m, 1), kotak_h / max(tinggi_m, 1))
    x0, y0 = MARGIN, pdf.get_y() + 2
    ox = x0 + (kotak_w - lebar_m * skala) / 2
    oy = y0 + (kotak_h - tinggi_m * skala) / 2

    def ke(p: Titik) -> tuple[float, float]:
        return ox + (p[0] - min(xs)) * skala, oy + (max(ys) - p[1]) * skala

    urutan = [g.komoditas for g in d.rincian.gantt]
    nomor = {c: i + 1 for i, c in enumerate(urutan)}

    pdf.set_draw_color(*GREEN_700)
    pdf.set_line_width(0.4)
    pdf.set_fill_color(*PUTIH)
    pdf.polygon([ke(p) for p in d.batas_lokal], style="D")
    pdf.set_fill_color(*NEUTRAL_100)
    for z in d.zona:
        if z.batas:
            pdf.polygon([ke(p) for p in z.batas], style="F")
        elif z.pusat is not None and z.r:
            cx, cy = ke(z.pusat)
            pdf.circle(x=cx, y=cy, radius=z.r * skala, style="F")
    alok = d.hasil.alokasi.alokasi
    for b in tl.bedengan:
        pdf.set_fill_color(*(GREEN_500 if b.kode in alok else NEUTRAL_100))
        pdf.polygon([ke(p) for p in b.poligon], style="F")
    _label_bedengan(pdf, tl, alok, nomor, ke, skala)
    pdf.set_text_color(*NEUTRAL_900)

    # Arah utara dan skala batang.
    pdf.set_font("jakarta", "B", UK_KECIL)
    pdf.text(x0 + 1, y0 + 4, "U")
    pdf.set_draw_color(*NEUTRAL_900)
    pdf.set_line_width(0.3)
    pdf.line(x0 + 2.2, y0 + 5, x0 + 2.2, y0 + 12)
    pdf.line(x0 + 2.2, y0 + 5, x0 + 1.2, y0 + 7)
    pdf.line(x0 + 2.2, y0 + 5, x0 + 3.2, y0 + 7)
    panjang_m = _skala_bulat(lebar_m / 4)
    pdf.line(x0, y0 + kotak_h + 2, x0 + panjang_m * skala, y0 + kotak_h + 2)
    pdf.set_font("jakarta", "", UK_KECIL)
    pdf.text(x0, y0 + kotak_h + 6, f"{f.angka(panjang_m, 0)} m")

    # Legenda di kanan denah.
    lx = x0 + kotak_w + 6
    pdf.set_xy(lx, y0)
    for c in urutan:
        nama = d.komoditas[c].nama if c in d.komoditas else c
        pdf.set_x(lx)
        pdf.multi_cell(pdf.lebar - kotak_w - 6, 4.5, f"**{nomor[c]}** {nama}", markdown=True,
                       new_x=XPos.LEFT, new_y=YPos.NEXT)  # fmt: skip
    pdf.set_x(lx)
    pdf.set_text_color(*NEUTRAL_500)
    pdf.multi_cell(
        pdf.lebar - kotak_w - 6,
        4.5,
        f"{len(tl.bedengan)} bedengan, {f.luas(tl.luas_bedengan_m2)} bedengan dari "
        f"{f.luas(tl.luas_lahan_m2)} lahan. Hijau: ditanami, nomor sesuai daftar di atas. "
        "Abu-abu muda: zona dikeluarkan atau belum ditanami.",
        new_x=XPos.LEFT,
        new_y=YPos.NEXT,
    )
    pdf.set_text_color(*NEUTRAL_900)
    pdf.set_y(y0 + kotak_h + 9)
    pdf.set_font("jakarta", "", UK_TEKS)


def _label_bedengan(
    pdf: _Pdf,
    tl: TataLetak,
    alok: dict[str, str],
    nomor: dict[str, int],
    ke: Callable[[Titik], tuple[float, float]],
    skala: float,
) -> None:
    """Nomor komoditas di tengah deret bedengan sekomoditas dalam satu baris. Baris diberi
    label berselang, dan label komoditas yang sama minimal berjarak 20 mm, supaya teks
    (tinggi sekitar 3 mm) tidak bertumpuk."""
    per_baris: dict[int, list[Bedengan]] = {}
    for b in tl.bedengan:
        per_baris.setdefault(urai_kode(b.kode)[0], []).append(b)
    if not per_baris:
        return
    ys = sorted({min(x.y for x in bb) for bb in per_baris.values()})
    jarak = min((b - a for a, b in zip(ys, ys[1:], strict=False)), default=1.0) * skala
    langkah = max(1, math.ceil(3.6 / max(jarak, 0.1)))
    pdf.set_font("jakarta", "B", UK_KECIL)
    pdf.set_text_color(*NEUTRAL_900)
    dipasang: list[tuple[float, float, str]] = []
    for i, nb in enumerate(sorted(per_baris)):
        if i % langkah:
            continue
        deret: list[list[Bedengan]] = []
        for b in sorted(per_baris[nb], key=lambda x: urai_kode(x.kode)[1]):
            if deret and alok.get(deret[-1][-1].kode) == alok.get(b.kode):
                deret[-1].append(b)
            else:
                deret.append([b])
        for dr in deret:
            c = alok.get(dr[0].kode)
            panjang = sum(x.x1 - x.x0 for x in dr) * skala
            if c is None or panjang < 8:
                continue
            titik = [ke(p) for x in dr for p in x.poligon]
            cx = (min(t[0] for t in titik) + max(t[0] for t in titik)) / 2
            cy = (min(t[1] for t in titik) + max(t[1] for t in titik)) / 2
            if any(c2 == c and math.hypot(cx - x2, cy - y2) < 20 for x2, y2, c2 in dipasang):
                continue
            dipasang.append((cx, cy, c))
            teks = str(nomor.get(c, ""))
            lebar = pdf.get_string_width(teks) + 1.6
            pdf.set_fill_color(*PUTIH)
            pdf.rect(cx - lebar / 2, cy - 1.9, lebar, 3.8, style="F")
            pdf.text(cx - lebar / 2 + 0.8, cy + 1.1, teks)
    pdf.set_font("jakarta", "", UK_TEKS)


def _skala_bulat(m: float) -> float:
    if m <= 0:
        return 1.0
    e = 10 ** math.floor(math.log10(m))
    return float(next(k * e for k in (5, 2, 1) if k * e <= m))


def _gambar(pdf: _Pdf, d: DataLaporan) -> None:
    """Gambar kanvas 3D selebar halaman, tinggi mengikuti rasio gambar (maks 110 mm)."""
    if not d.gambar_3d:
        return
    with Image.open(BytesIO(d.gambar_3d)) as im:
        w_px, h_px = im.size
    tinggi = min(110.0, pdf.lebar * h_px / max(w_px, 1))
    lebar = tinggi * w_px / max(h_px, 1)
    pdf.bagian("Gambar 3D", butuh=tinggi + 16)
    # Gambar tegak (dari HP) di tengah halaman.
    pdf.image(BytesIO(d.gambar_3d), x=MARGIN + (pdf.lebar - lebar) / 2, w=lebar, h=tinggi)
    pdf.ln(2)


def _lingkungan(pdf: _Pdf, d: DataLaporan) -> None:
    pdf.bagian("Kondisi lahan")
    L = d.lingkungan
    baris: list[list[str]] = []

    def isi(label: str, nilai: float | None, teks: str) -> None:
        baris.append([label, "tidak tersedia" if nilai is None else teks])

    isi("Ketinggian rata-rata", L.tinggi_m, f"{f.angka(L.tinggi_m or 0, 0)} m dpl")
    isi("Lereng rata-rata", L.lereng_pct, f"{f.angka(L.lereng_pct or 0, 1)}%")
    if d.pengayaan:
        k = d.pengayaan.kemiringan
        baris.append(["Lereng maksimum", f"{f.angka(k.lereng_maks_pct, 1)}%"])
    if L.suhu_bulanan_c:
        s = L.suhu_bulanan_c
        baris.append(["Suhu bulanan", f"{f.angka(min(s), 1)} sampai {f.angka(max(s), 1)} °C"])
    if L.hujan_bulanan_mm:
        hj = L.hujan_bulanan_mm
        baris.append(["Hujan tahunan", f"{f.angka(sum(hj), 0)} mm"])
        kering = [BULAN_PENDEK[i] for i, v in enumerate(hj) if v < 60]
        baris.append(["Bulan kering (< 60 mm)", ", ".join(kering) if kering else "tidak ada"])
    isi("pH tanah", L.ph, f.angka(L.ph or 0, 1))
    pdf.tabel(["Faktor", "Nilai"], baris, [0.45 * pdf.lebar, 0.55 * pdf.lebar])
    if d.pengayaan and d.pengayaan.belum_tersedia:
        pdf.paragraf(
            "Belum tersedia: " + ", ".join(d.pengayaan.belum_tersedia) + ".", UK_KECIL, NEUTRAL_500
        )


def _kesesuaian(pdf: _Pdf, d: DataLaporan) -> None:
    pdf.bagian("Kesesuaian komoditas")
    dipakai = {g.komoditas for g in d.rincian.gantt}
    dikeluarkan = d.hasil.alokasi.dikeluarkan
    data = sorted(
        d.hasil.kesesuaian.values(), key=lambda h: -(h.skor if h.skor is not None else -1)
    )
    baris = []
    for h in data:
        k = d.komoditas.get(h.komoditas)
        if k is None:
            continue
        if h.komoditas in dipakai:
            ket = "**dipakai**"
        elif not k.bisa_dipilih:
            ket = "data kurang: " + ", ".join(k.data_kurang)
        elif h.komoditas in dikeluarkan:
            ket = dikeluarkan[h.komoditas]
        elif not h.lolos:
            ket = "skor di bawah 0,4"
        else:
            ket = "tidak terpilih optimasi"
        pembatas = kesesuaian.NAMA_FAKTOR.get(h.faktor_pembatas or "", h.faktor_pembatas or "")
        pembatas = pembatas.split(" (")[0]  # tanpa keterangan metode di dalam kurung
        baris.append(
            [
                k.nama,
                "tidak tersedia" if h.skor is None else f"{h.skor:.2f}".replace(".", ","),
                pembatas or "",
                ket,
                k.status_data,
            ]
        )
    w = pdf.lebar
    pdf.tabel(["Komoditas", "Skor", "Faktor pembatas", "Keterangan", "Status data"],
              baris, [0.2 * w, 0.08 * w, 0.2 * w, 0.34 * w, 0.18 * w], {1}, markdown=True)  # fmt: skip


def _alokasi(pdf: _Pdf, d: DataLaporan) -> None:
    pdf.bagian("Alokasi lahan")
    tl = d.hasil.tata_letak
    luas_bed = {b.kode: b.luas_m2 for b in tl.bedengan}
    per: dict[str, list[str]] = {}
    for kd, c in d.hasil.alokasi.alokasi.items():
        per.setdefault(c, []).append(kd)
    baris = []
    for g in d.rincian.gantt:
        kode = per.get(g.komoditas, [])
        luas = sum(luas_bed.get(k, 0) for k in kode)
        kelas = d.hasil.risiko.kelas_per_komoditas.get(g.komoditas, "tidak tersedia")
        baris.append(
            [g.nama, str(len(kode)), f.luas(luas), f.persen(luas / tl.luas_lahan_m2), kelas]
        )
    kosong = d.hasil.alokasi.belum_ditanami
    if kosong:
        luas = sum(luas_bed.get(k, 0) for k in kosong)
        baris.append(
            [
                "Belum ditanami",
                str(len(kosong)),
                f.luas(luas),
                f.persen(luas / tl.luas_lahan_m2),
                "",
            ]
        )
    w = pdf.lebar
    pdf.tabel(["Komoditas", "Bedengan", "Luas", "Porsi lahan", "Risiko"], baris,
              [0.34 * w, 0.14 * w, 0.18 * w, 0.16 * w, 0.18 * w], {1, 2, 3})  # fmt: skip
    if d.hasil.alokasi.modal_tambahan > 0:
        pdf.paragraf(
            f"Modal yang diisi belum cukup untuk menanami seluruh bedengan. Tambahan modal "
            f"{f.rupiah(d.hasil.alokasi.modal_tambahan)} diperlukan untuk menanami semuanya."
        )


def _jadwal(pdf: _Pdf, d: DataLaporan) -> None:
    pdf.bagian("Jadwal tanam")
    mulai = date.fromisoformat(d.rincian.tanggal_mulai)

    def tgl(m: int) -> str:
        return f"mg {m}, {tanggal_pendek(mulai + timedelta(weeks=m))}"

    baris = []
    for g in d.rincian.gantt:
        for b in g.balok:
            panen = tgl(b.panen) + (
                f" sampai mg {b.panen_akhir}" if b.panen_akhir > b.panen else ""
            )
            baris.append(
                [
                    g.nama,
                    str(b.siklus),
                    str(b.gelombang),
                    tgl(b.tanam),
                    panen,
                    str(b.jumlah_bedengan),
                    f.luas(b.luas_m2),
                ]  # fmt: skip
            )
    w = pdf.lebar
    pdf.tabel(
        ["Komoditas", "Siklus", "Gel.", "Tanam", "Panen", "Bedengan", "Luas"],
        baris,
        [0.2 * w, 0.07 * w, 0.06 * w, 0.2 * w, 0.27 * w, 0.1 * w, 0.1 * w],
        {1, 2, 5, 6},
    )


def _rab(pdf: _Pdf, d: DataLaporan) -> None:
    m = d.rincian.model_aktif
    k = d.hasil.keuangan[m]
    pdf.bagian(f"Rencana anggaran biaya ({NAMA_MODEL[m].lower()})")
    if not k.tersedia:
        pdf.paragraf(f"**Tidak tersedia:** {k.alasan_tidak_tersedia}.")
        return
    baris = []
    for r in k.rab:
        nama = d.komoditas[r.komoditas].nama if r.komoditas in d.komoditas else r.komoditas
        baris.append(
            [
                nama,
                str(r.siklus),
                f.luas(r.luas_m2),
                f.rupiah(r.saprodi),
                f.rupiah(r.tenaga),
                f.rupiah(r.total),
            ]
        )
    baris.append(["**Jumlah**", "", "", "", "", f"**{f.rupiah(sum(r.total for r in k.rab))}**"])
    w = pdf.lebar
    pdf.tabel(["Komoditas", "Siklus", "Luas tanam", "Saprodi", "Tenaga kerja", "Total"],
              baris, [0.24 * w, 0.08 * w, 0.16 * w, 0.17 * w, 0.17 * w, 0.18 * w], {1, 2, 3, 4, 5},
              markdown=True)  # fmt: skip


def _arus_kas(pdf: _Pdf, d: DataLaporan) -> None:
    pdf.bagian("Arus kas", butuh=90)
    garis = [(NAMA_MODEL[m.model], m.kumulatif, m.aktif) for m in d.rincian.model if m.tersedia]
    if garis:
        _grafik(pdf, garis, d.rincian.horizon_minggu)
    m = d.rincian.model_aktif
    k = d.hasil.keuangan[m]
    if not k.tersedia:
        return
    mulai = date.fromisoformat(d.rincian.tanggal_mulai)
    per_bulan: dict[tuple[int, int], list[float]] = {}
    for mg, (masuk, keluar, kum) in enumerate(zip(k.masuk, k.keluar, k.kumulatif, strict=True)):
        t = mulai + timedelta(weeks=mg)
        isi = per_bulan.setdefault((t.year, t.month), [0.0, 0.0, 0.0])
        isi[0] += masuk
        isi[1] += keluar
        isi[2] = kum
    baris = [
        [f"{BULAN_PENDEK[bl - 1]} {th}", f.rupiah(v[0]), f.rupiah(v[1]), rp_tanda(v[2])]
        for (th, bl), v in per_bulan.items()
    ]
    pdf.pastikan(30)
    pdf.paragraf(f"Kas per bulan, model {NAMA_MODEL[m].lower()}:")
    w = pdf.lebar
    pdf.tabel(["Bulan", "Masuk", "Keluar", "Kas kumulatif"], baris,
              [0.25 * w, 0.25 * w, 0.25 * w, 0.25 * w], {1, 2, 3})  # fmt: skip

    pdf.pastikan(40)
    pdf.paragraf("Perbandingan tiga model pengelolaan:")
    model = d.rincian.model
    kepala = [
        "Angka untuk pemilik",
        *[NAMA_MODEL[x.model] + (" (aktif)" if x.aktif else "") for x in model],
    ]

    def baris_model(label: str, fn: Callable[[rincian.RingkasModel], str]) -> list[str]:
        return [label, *[fn(x) if x.tersedia else "tidak tersedia" for x in model]]

    isi_model = [
        baris_model("Laba harapan", lambda x: f.rupiah(x.laba)),
        baris_model("Modal awal", lambda x: f.rupiah(x.modal_awal)),
        baris_model(
            "Balik modal tanpa variasi", lambda x: _balik_tetap(x, d.rincian.horizon_minggu)
        ),
        baris_model(
            "Rasio R/C",
            lambda x: "tidak tersedia" if x.rasio_rc is None else f.angka(x.rasio_rc, 2),
        ),
    ]
    pdf.tabel(kepala, isi_model, [0.31 * w, 0.23 * w, 0.23 * w, 0.23 * w], {1, 2, 3})
    for x in model:
        teks = x.rumus if x.tersedia else f"tidak tersedia, {x.alasan_tidak_tersedia}"
        pdf.paragraf(f"**{NAMA_MODEL[x.model]}:** {teks}.", UK_KECIL)


def _balik_tetap(x: rincian.RingkasModel, H: int) -> str:
    """Minggu balik modal pada hasil dan harga nilai tengah (bukan P50 Monte Carlo)."""
    if not x.modal_awal:
        return "tanpa modal"
    return (
        f"belum dalam {H} minggu"
        if x.minggu_balik_modal is None
        else f.minggu(x.minggu_balik_modal)
    )


def _grafik(pdf: _Pdf, garis: list[tuple[str, list[float], bool]], H: int) -> None:
    """Kas kumulatif: aktif green-700, pembanding neutral-500, tanpa gridline, label di ujung."""
    tinggi, ruang_label = 62.0, 46.0
    x0, y0 = MARGIN + 10, pdf.get_y() + 2
    x1 = MARGIN + pdf.lebar - ruang_label
    semua = [v for _, n, _ in garis for v in n]
    lo, hi = min(0.0, *semua), max(0.0, *semua)
    if hi == lo:
        hi = lo + 1

    def px(i: int) -> float:
        return x0 + (x1 - x0) * i / max(H, 1)

    def py(v: float) -> float:
        return y0 + tinggi - (v - lo) / (hi - lo) * tinggi

    pdf.set_draw_color(*NEUTRAL_500)
    pdf.set_line_width(0.2)
    pdf.line(x0, py(0), x1, py(0))
    pdf.set_font("jakarta", "", UK_KECIL)
    pdf.set_text_color(*NEUTRAL_500)
    pdf.text(MARGIN, py(0) + 1.2, "Rp0")
    pdf.text(x0, y0 + tinggi + 5, "Minggu 0")
    pdf.text(x1 - pdf.get_string_width(f"Minggu {H}"), y0 + tinggi + 5, f"Minggu {H}")

    ujung = sorted(
        ((py(n[-1]), nama, n[-1], aktif) for nama, n, aktif in garis), key=lambda t: t[0]
    )
    pos: list[float] = []
    for y, *_ in ujung:
        pos.append(max(y, pos[-1] + 4.5) if pos else y)
    for _nama, n, aktif in sorted(garis, key=lambda g: g[2]):
        pdf.set_draw_color(*(GREEN_700 if aktif else NEUTRAL_500))
        pdf.set_line_width(0.6 if aktif else 0.35)
        pdf.polyline([(px(i), py(v)) for i, v in enumerate(n)])
    for (_, nama, nilai, aktif), y in zip(ujung, pos, strict=True):
        pdf.set_font("jakarta", "B" if aktif else "", UK_KECIL)
        pdf.set_text_color(*(GREEN_700 if aktif else NEUTRAL_500))
        pdf.text(x1 + 2, y + 1.2, f"{nama}: {rp_tanda(nilai)}")
    pdf.set_text_color(*NEUTRAL_900)
    pdf.set_font("jakarta", "", UK_TEKS)
    pdf.set_y(y0 + tinggi + 9)


def _risiko(pdf: _Pdf, d: DataLaporan) -> None:
    r = d.hasil.risiko
    pdf.bagian(f"Risiko ({r.putaran} putaran Monte Carlo)")
    if not r.tersedia:
        pdf.paragraf(f"**Tidak tersedia:** {r.alasan_tidak_tersedia}.")
        return
    H = r.minggu_target
    baris = [
        [
            "Laba P10, P50, P90",
            f"{f.rupiah(r.laba_p10)}, {f.rupiah(r.laba_p50)}, {f.rupiah(r.laba_p90)}",
        ],
        ["Peluang rugi", f.persen(r.peluang_rugi)],
        [
            "Peluang modal kembali dalam horizon",
            f"{f.persen(r.peluang_balik_modal)} dalam {H} minggu",
        ],
        [
            "Minggu balik modal P10, P50, P90",
            ", ".join(
                f"lebih dari {H} minggu" if v is None else f"ke-{v}"
                for v in (r.balik_p10, r.balik_p50, r.balik_p90)
            ),
        ],
        ["Kelas risiko skenario", f"**{r.kelas_risiko}**"],
        ["Seed (hasil sama untuk skenario yang sama)", str(r.seed)],
    ]
    w = pdf.lebar
    pdf.tabel(["Angka", "Nilai"], baris, [0.45 * w, 0.55 * w], markdown=True)
    pdf.paragraf("**Asumsi** (belum dikalibrasi, ditandai sesuai PRD):", UK_KECIL)
    for a in r.asumsi:
        pdf.paragraf(f"- {a}", UK_KECIL)


def _sumber(pdf: _Pdf, d: DataLaporan) -> None:
    pdf.bagian("Sumber data")
    dipakai = [g.komoditas for g in d.rincian.gantt]
    baris = []
    for c in dipakai:
        k = d.komoditas.get(c)
        if k is None:
            continue
        baris.append([k.nama, k.status_data, k.sumber or "tidak disebut"])
    w = pdf.lebar
    if baris:
        pdf.tabel(["Komoditas", "Status data", "Sumber"], baris, [0.2 * w, 0.18 * w, 0.62 * w])
    lain = []
    if d.pengayaan:
        lain += d.pengayaan.sumber
    sumber_angka = sorted({s for a in d.hasil.ringkasan for s in a.sumber})
    for s in [*lain, *sumber_angka]:
        pdf.paragraf(f"- {s}", UK_KECIL)
    pdf.ln(2)
    pdf.paragraf(PENAFIAN, UK_KECIL, NEUTRAL_500)


def buat(d: DataLaporan, kompres: bool = True) -> bytes:
    """`kompres=False` hanya untuk test (isi halaman bisa dibaca sebagai teks)."""
    pdf = _Pdf(f"Growcast, {d.nama_lahan}, {d.nama_skenario}")
    pdf.set_compression(kompres)
    _sampul(pdf, d)
    _peta(pdf, d)
    _gambar(pdf, d)
    _lingkungan(pdf, d)
    _alokasi(pdf, d)
    _kesesuaian(pdf, d)
    _jadwal(pdf, d)
    _rab(pdf, d)
    _arus_kas(pdf, d)
    _risiko(pdf, d)
    _sumber(pdf, d)
    return bytes(pdf.output())
