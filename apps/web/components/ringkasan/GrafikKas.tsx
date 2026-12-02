"use client";

// Grafik kas kumulatif mingguan (FR-802, FR-803). Skenario aktif green-700, pembanding neutral-500,
// tanpa gridline, label langsung di ujung garis.

import { rupiah } from "@/lib/format";
import { jalur, pisahkanLabel, skalaX, skalaY } from "@/lib/grafik";
import css from "./laci.module.css";
import { useLebar } from "./useLebar";

export interface Garis {
  label: string;
  nilai: number[];
  aktif: boolean;
}

const TINGGI = 240;
const ATAS = 12;
const BAWAH = TINGGI - 28;
const KIRI = 40;
const JARAK_SATU_BARIS = 20;
const JARAK_DUA_BARIS = 40;

export function GrafikKas({ garis, judul }: { garis: Garis[]; judul: string }) {
  const [ref, lebar] = useLebar<HTMLDivElement>();
  const ada = garis.filter((g) => g.nilai.length > 0);
  if (ada.length === 0) return null;
  const H = Math.max(...ada.map((g) => g.nilai.length - 1));
  // Layar sempit: nama dan nilai di dua baris supaya label tidak terpotong.
  const sempit = lebar < 600;
  const ruangLabel = sempit ? 112 : Math.min(220, Math.floor(lebar * 0.4));
  const kanan = lebar - ruangLabel - 8;
  const x = skalaX(H, KIRI, kanan);
  const sy = skalaY(
    ada.flatMap((g) => g.nilai),
    ATAS,
    BAWAH,
  );
  const ujung = ada.map((g) => sy.ke(g.nilai[g.nilai.length - 1]));
  const posLabel = pisahkanLabel(ujung, sempit ? JARAK_DUA_BARIS : JARAK_SATU_BARIS, ATAS + 6, BAWAH - (sempit ? 20 : 0));
  // Pembanding digambar dulu supaya garis aktif di atas.
  const urut = ada.map((g, i) => ({ g, i })).sort((a, b) => Number(a.g.aktif) - Number(b.g.aktif));
  const nol = sy.ke(0);

  return (
    <div ref={ref} className={css.grafik}>
      <svg width={lebar} height={TINGGI} role="img" aria-label={judul}>
        <line x1={KIRI} x2={kanan} y1={nol} y2={nol} className={css.sumbu} />
        <text x={0} y={nol + 5} className={css.teksSekunder}>
          Rp0
        </text>
        {urut.map(({ g, i }) => (
          <g key={g.label}>
            <path d={jalur(g.nilai, x, sy.ke)} className={g.aktif ? css.garisAktif : css.garisBanding} />
            <text
              x={kanan + 8}
              y={posLabel[i] + 5}
              className={g.aktif ? css.teksAktif : css.teksSekunder}
            >
              {sempit ? (
                <>
                  <tspan>{g.label}</tspan>
                  <tspan x={kanan + 8} dy={18}>
                    {rupiah(g.nilai[g.nilai.length - 1])}
                  </tspan>
                </>
              ) : (
                `${g.label}: ${rupiah(g.nilai[g.nilai.length - 1])}`
              )}
            </text>
          </g>
        ))}
        <text x={KIRI} y={TINGGI - 6} className={css.teksSekunder}>
          Minggu 0
        </text>
        <text x={kanan} y={TINGGI - 6} textAnchor="end" className={css.teksSekunder}>
          Minggu {H}
        </text>
      </svg>
    </div>
  );
}
